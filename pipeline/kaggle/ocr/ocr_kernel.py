"""Kaggle kernel: re-OCR Lok Sabha debate scans with Surya on the free GPU.

Input: a private Kaggle dataset of PDFs (mounted under /kaggle/input). Output, in
/kaggle/working: one <pdf stem>.jsonl per PDF with {"page_no", "text", "lines"}, and
timing.json. Text is read in column order: full-width lines, then left column, then right.
"""

import glob
import json
import os
import subprocess
import sys
import time

# Local runs (OCR_IN/OCR_OUT set, e.g. on a Mac GPU) bring their own environment.
IN_DIR = os.environ.get("OCR_IN", "/kaggle/input")
OUT_DIR = os.environ.get("OCR_OUT", "/kaggle/working")
if "OCR_IN" not in os.environ:
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "-q", "surya-ocr==0.17.1",
         "transformers>=4.56.1,<5", "pypdfium2"],
        check=True,
    )

import pypdfium2 as pdfium

SCALE = 2.0  # render at 144 dpi; enough for 1960s Hansard type
BATCH = 16


def load_predictors():
    """Pinned to surya-ocr 0.17.1 (0.18+ is a VLM needing vLLM); older API kept as a fallback."""
    from surya.detection import DetectionPredictor
    from surya.recognition import RecognitionPredictor

    try:
        from surya.foundation import FoundationPredictor

        rec = RecognitionPredictor(FoundationPredictor())
        new_api = True
    except ImportError:
        rec = RecognitionPredictor()
        new_api = False
    return rec, DetectionPredictor(), new_api


def ordered_text(result, width: float) -> str:
    lines = [(ln.bbox, ln.text) for ln in result.text_lines if ln.text.strip()]
    full = [l for l in lines if (l[0][2] - l[0][0]) > 0.6 * width]
    narrow = [l for l in lines if l not in full]
    left = [l for l in narrow if (l[0][0] + l[0][2]) / 2 < width / 2]
    right = [l for l in narrow if l not in left]

    def by_y(ls):
        return sorted(ls, key=lambda l: l[0][1])

    return "\n".join(t for _, t in by_y(full) + by_y(left) + by_y(right))


def main() -> None:
    rec, det, new_api = load_predictors()
    pdfs = sorted(glob.glob(f"{IN_DIR}/**/*.pdf", recursive=True))
    timing = {"pdfs": len(pdfs), "pages": 0, "started": time.time()}
    for path in pdfs:
        stem = os.path.splitext(os.path.basename(path))[0]
        doc = pdfium.PdfDocument(path)
        with open(f"{OUT_DIR}/{stem}.jsonl", "w", encoding="utf-8") as out:
            ocr_pdf(doc, out, rec, det, new_api)
        timing["pages"] += len(doc)
        print(
            f"{stem}: {len(doc)} pages, {time.time() - timing['started']:.0f}s so far", flush=True
        )
    timing["seconds"] = round(time.time() - timing["started"], 1)
    with open(f"{OUT_DIR}/timing.json", "w") as fh:
        json.dump(timing, fh)
    print(timing, flush=True)


def ocr_pdf(doc, out, rec, det, new_api) -> None:
    for start in range(0, len(doc), BATCH):
        nums = list(range(start, min(start + BATCH, len(doc))))
        images = [doc[i].render(scale=SCALE).to_pil().convert("RGB") for i in nums]
        if new_api:
            results = rec(images, det_predictor=det)
        else:
            results = rec(images, [["en", "hi"]] * len(images), det)
        for i, img, res in zip(nums, images, results):
            text = ordered_text(res, img.width)
            out.write(
                json.dumps(
                    {"page_no": i + 1, "text": text, "lines": len(res.text_lines)},
                    ensure_ascii=False,
                )
                + "\n"
            )


main()

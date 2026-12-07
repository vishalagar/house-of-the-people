"""Run the Surya re-OCR kernel on Kaggle's free GPU for a set of LS3 scans.

Usage (from pipeline/):
  uv run --extra kaggle python scripts/kaggle_ocr.py --tag test2 --limit 2
  uv run --extra kaggle python scripts/kaggle_ocr.py --tag rest --skip-done

The Kaggle token is read from --env-file (default: the .env beside the repo) into the CLI's
environment only; it is never printed or written anywhere. The dataset is created private.
Results land in data/raw/reocr/ls3/<file_id>.jsonl, logged in data/raw/reocr/runs.jsonl.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from atlas.paths import DATA, RAW

USER = "vishalagar"
KERNEL_DIR = Path(__file__).resolve().parents[1] / "kaggle" / "ocr"
DEFAULT_ENV = Path(__file__).resolve().parents[3] / ".env"
OUT = RAW / "reocr" / "ls3"


def token_env(env_file: Path) -> dict:
    match = re.search(r"KGAT_[A-Za-z0-9]+", env_file.read_text())
    if not match:
        sys.exit(f"No Kaggle token (KGAT_...) found in {env_file}")
    return {**os.environ, "KAGGLE_API_TOKEN": match.group(0)}


def kaggle(env: dict, *args: str, check: bool = True) -> str:
    res = subprocess.run(["kaggle", *args], env=env, capture_output=True, text=True, check=False)
    text = re.sub(r"KGAT_[A-Za-z0-9]+", "<hidden>", res.stdout + res.stderr)
    if check and res.returncode != 0:
        sys.exit(f"kaggle {' '.join(args[:2])} failed: {text.strip()[-400:]}")
    return text


def ls3_files(limit: int | None, skip_done: bool, collection: str = "original",
              part: str | None = None) -> list[dict]:
    rows = [json.loads(l) for l in (RAW / "manifest.jsonl").read_text().splitlines()]
    files = {r["bitstream"]["uuid"]: r for r in rows if r["http_status"] == 200
             and r["item"]["lok_sabha"] == 3 and r["item"]["collection"] == collection
             and Path(r["path"]).exists()}
    chosen = sorted(files.values(), key=lambda r: r["item"]["date"])
    if skip_done:
        chosen = [r for r in chosen if not (OUT / f"{r['bitstream']['uuid']}.jsonl").exists()]
    if limit:  # spread a small test across the term
        step = max(1, len(chosen) // limit)
        chosen = chosen[::step][:limit]
    if part:  # "1/2": every second file from the first, so batches share the eras
        i, n = (int(x) for x in part.split("/"))
        chosen = chosen[i - 1::n]
    return chosen


def stage(tag: str, files: list[dict]) -> tuple[Path, Path]:
    ds = DATA / "kaggle" / f"ls3-scans-{tag}"
    shutil.rmtree(ds, ignore_errors=True)
    ds.mkdir(parents=True)
    for r in files:
        os.link(r["path"], ds / f"{r['bitstream']['uuid']}.pdf")
    slug = f"parliament-atlas-ls3-scans-{tag}"
    (ds / "dataset-metadata.json").write_text(json.dumps({
        "title": f"Parliament Atlas LS3 scans {tag}", "id": f"{USER}/{slug}",
        "licenses": [{"name": "other"}]}))
    kd = DATA / "kaggle" / f"ocr-kernel-{tag}"
    shutil.rmtree(kd, ignore_errors=True)
    kd.mkdir(parents=True)
    shutil.copy(KERNEL_DIR / "ocr_kernel.py", kd / "ocr_kernel.py")
    (kd / "kernel-metadata.json").write_text(json.dumps({
        "id": f"{USER}/parliament-atlas-ocr-{tag}", "title": f"Parliament Atlas OCR {tag}",
        "code_file": "ocr_kernel.py", "language": "python", "kernel_type": "script",
        "is_private": True, "enable_gpu": True, "enable_internet": True,
        "dataset_sources": [f"{USER}/{slug}"], "competition_sources": [], "kernel_sources": []}))
    return ds, kd


def wait(env: dict, kernel: str, poll: int = 60, max_hours: float = 11.5) -> str:
    deadline = time.time() + max_hours * 3600
    while time.time() < deadline:
        status = kaggle(env, "kernels", "status", kernel, check=False)
        state = re.search(r'status "(?:KernelWorkerStatus\.)?(\w+)"', status)
        state = state.group(1).lower() if state else "unknown"
        print(time.strftime("%H:%M:%S"), state, flush=True)
        if state in ("complete", "error", "cancelacknowledged"):
            return state
        time.sleep(poll)
    return "timeout"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--skip-done", action="store_true")
    ap.add_argument("--env-file", type=Path, default=DEFAULT_ENV)
    ap.add_argument("--accelerator", default="NvidiaTeslaT4", help="Kaggle accelerator id")
    ap.add_argument("--resume", action="store_true",
                    help="Kernel already pushed: only wait for it and download the output")
    ap.add_argument("--no-wait", action="store_true",
                    help="Upload and push, then stop; collect later with --resume")
    ap.add_argument("--collection", default="original", choices=["original", "hindi"])
    ap.add_argument("--part", help="Batch i of n, e.g. 1/2")
    args = ap.parse_args()
    env = token_env(args.env_file)
    files = ls3_files(args.limit, args.skip_done, args.collection, args.part)
    if not files:
        sys.exit("Nothing to OCR.")
    kernel = f"{USER}/parliament-atlas-ocr-{args.tag}"
    if not args.resume:
        ds, kd = stage(args.tag, files)
        print(f"{len(files)} PDFs staged; creating private dataset", flush=True)
        kaggle(env, "datasets", "create", "-p", str(ds), "-r", "skip")
        time.sleep(90)  # let Kaggle finish processing the upload before the kernel mounts it
        kaggle(env, "kernels", "push", "-p", str(kd), "--accelerator", args.accelerator)
        if args.no_wait:
            pages = sum(1 for _ in files)
            print(json.dumps({"tag": args.tag, "pushed": kernel, "pdfs": pages}))
            return
    started = time.time()
    state = wait(env, kernel)
    out_dir = DATA / "kaggle" / f"output-{args.tag}"
    shutil.rmtree(out_dir, ignore_errors=True)
    kaggle(env, "kernels", "output", kernel, "-p", str(out_dir), check=False)
    OUT.mkdir(parents=True, exist_ok=True)
    got = 0
    for f in out_dir.glob("*.jsonl"):
        shutil.copy(f, OUT / f.name)
        got += 1
    timing = json.loads((out_dir / "timing.json").read_text()) if (out_dir / "timing.json").exists() else {}
    run = {"tag": args.tag, "state": state, "pdfs": len(files), "outputs": got,
           "wall_hours": round((time.time() - started) / 3600, 2),
           "gpu_seconds": timing.get("seconds"), "pages": timing.get("pages"),
           "file_ids": [r["bitstream"]["uuid"] for r in files]}
    with (RAW / "reocr" / "runs.jsonl").open("a") as fh:
        fh.write(json.dumps(run) + "\n")
    print(json.dumps({k: v for k, v in run.items() if k != "file_ids"}))


if __name__ == "__main__":
    main()

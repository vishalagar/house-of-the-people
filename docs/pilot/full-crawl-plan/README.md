# Full-crawl plan: all 18 Lok Sabhas

Sized on 7 Dec 2026 from elibrary.sansad.in metadata only, with no PDF downloads. For each Lok Sabha I:

- listed every item, at 1 request per second;
- read the file sizes of 8 random sittings per collection;
- read the first 64 KB of each sampled PDF.

Totals are the sample mean times the item count, so expect ±20% per Lok Sabha.

- `inventory.csv`: raw counts and samples (`scripts/inventory_archive.py`).
- `estimates.csv`: disk, pages and GPU hours per Lok Sabha (`scripts/crawl_estimate.py`).

## Decision (19 Dec 2026)

Vishal chose to crawl backwards from 2026 to 1991 (LS18 to LS10), the full main edition, deleting
each PDF once its text is extracted. The separate Hindi edition is dropped: it prints the same
debates again, and the site does not count it. The 1960s and 2014–19 Hindi files already processed
are kept. The crawl (`pipeline/scripts/run_crawl.sh`) stops after LS10. Routes A and B below are
the options as first sized.

## What is there

| LS | Years | Sittings | Original GB | Hindi GB | Original is |
|---|---|---|---|---|---|
| 1–6 | 1952–79 | 3,187 | 248 | 200 | scanned (as in the LS3 pilot) |
| 7–14 | 1980–2009 | 2,384 | 78 | 247 | scanned, 63–192 KB per page |
| 15–18 | 2009–26 | 1,114 | 5 | 47 | born-digital, 5–8 KB per page |
| **All** | 1952–2026 | **6,685** | **332** | **494** | |

- Every Lok Sabha has a Hindi collection with about one file per sitting (the 18th has 13 so far). Hindi files are large: 826 GB for both collections together.
- Hindi scan status is unclear from the headers. The 16th Lok Sabha Hindi set looked like scans by size but was born-digital in a legacy font in the pilot, so each Hindi file gets checked at extract time.
- The 1967–2014 span Vishal asked about is LS4–LS15: 4,090 sittings, about 198 GB original plus 373 GB Hindi.

## Cost of re-OCR

At 3.6 s per page on a Kaggle T4, re-reading every scanned original sitting (LS1–14) takes about **890 GPU hours**, which is 30 weeks of the free 30 h per week. That is not worth it: the LS3 test raised the share of words recognised only from 95.4% to 96.5%. The scans already carry an OCR text layer, which the pipeline reads today.

Plan: use the existing text layer everywhere, and re-OCR only pages that the extractor routes as `scan_no_text` or scores below a quality threshold.

## Route A: full crawl onto an external drive

- **Disk:** about 830 GB of PDFs, so a **1 TB external drive** (an HDD is enough). Kept text and Parquet are about 9 GB and stay on the Mac.
- **Time:** about 830 GB at an assumed 3 MB/s (to be measured on the first Lok Sabha) is about 3 days of continuous download. It can run per Lok Sabha and resume.
- **GPU:** 0 h by default, plus targeted re-OCR of bad pages within the 30 h per week.
- **Gives:** every sitting, so the site can show complete numbers per Lok Sabha.

## Route B: stratified subsample within 8 GB free disk

- **Sample:** 40 random original sittings plus 8 Hindi per Lok Sabha, spread over its sessions: 720 original and 144 Hindi, 864 files in total.
- **Disk:** about 40 GB downloaded in all, but processed one Lok Sabha at a time with the PDFs deleted after extract. The peak is the largest Lok Sabha, LS7 at about **5 GB**, and kept data is about 0.6 GB.
- **Time:** about 4 hours of download at 3 MB/s, plus extract on the Mac.
- **GPU:** 0 h by default. Optional full re-OCR of the sample would take about 96 h, roughly 3 weeks of quota.
- **Gives:** era-level trends (per Lok Sabha shares, word curves, topics) with sampling error bars. It does not give per-MP totals for every MP.

## Recommendation

Start with **Route B**. It fits the Mac today, covers all 18 Lok Sabhas, and tests extraction on every era's format. It does not block Route A later, because the listings are already cached in `data/raw/eparlib/ls*/items_*.jsonl`. Move to Route A once an external drive is available.

## Risks found

- LS1–6 PDFs are not linearized, so their page counts are assumed from the LS3 pilot (117 per sitting).
- LS18 items are often multi-day volumes (median 1,362 pages), so sittings must be split by date inside the file.
- LS9, LS11 and LS12 are short Lok Sabhas (88–125 sittings). For these, a 40-sitting sample is a third or more of all sittings.

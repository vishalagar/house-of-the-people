"""Where each stage reads and writes. DATA_DIR can point at an external drive."""
import os
from pathlib import Path

DATA = Path(os.environ.get("ATLAS_DATA_DIR", Path(__file__).resolve().parents[3] / "data"))
RAW = DATA / "raw"          # immutable fetched files + manifest.jsonl
INTERIM = DATA / "interim"  # one Parquet dataset per stage
PUBLISH = Path(__file__).resolve().parents[3] / "web" / "public" / "data"

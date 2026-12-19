"""Stage: enrich. One row per speech kept for analysis, with member, party and side.

Kept: the original-language collection only (the Hindi collection translates the same
debates), and one file per sitting (the one with most speech words) where a sitting has two.
Party is the one held at the time (TCPD seat data or the Rajya Sabha term); otherwise it is
UNVERIFIED and the speech has no side. LS3 text is OCR and flagged provisional.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from atlas.enrich.parties import UNVERIFIED, canonical, load_status, side_on

PROVISIONAL_LOK_SABHAS = frozenset(range(1, 15))  # scanned volumes read by OCR

SQL = """
WITH words AS (
  SELECT sitting_id, file_id, sum(word_count)
         -- an "_english" file is the translated edition: use it only without a full original
         * (CASE WHEN any_value(file_name) ILIKE '%english%' THEN 0.5 ELSE 1 END) AS w
  FROM read_parquet($speeches) WHERE collection = 'original' GROUP BY ALL
), kept AS (
  SELECT sitting_id, arg_max(file_id, w) AS file_id FROM words GROUP BY sitting_id
)
SELECT s.speech_id, s.sitting_id, s.file_id, s.lok_sabha, s.date, s.role, s.language,
       s.word_count, s.text, s.debate_title, s.source_url, s.speaker_raw,
       l.member_id, l.rs_member_id, l.member_name, l.member_party, l.method,
       m.party AS ls_party, m.source AS ls_party_source
FROM read_parquet($speeches) s
JOIN kept k USING (sitting_id, file_id)
JOIN read_parquet($links) l USING (speech_id)
LEFT JOIN read_parquet($members) m
  ON m.member_id = l.member_id AND m.lok_sabha = s.lok_sabha
ORDER BY s.speech_id
"""


_ASKS = "bepleasedtosta"  # "Will the Minister ... be pleased to state", however OCR spaced it


def printed_roles(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Printed questions and their printed answers, in every era, are not speech: their role
    becomes "question" or "answer". Supplementary questions and replies stay speeches.
    `rows` must be in the order of the record."""
    out, asked = [], False
    for r in rows:
        head = "".join(r["text"][:1200].split()).lower()
        role = r["role"]
        if role in ("member", "minister"):
            if _ASKS in head:
                role, asked = "question", True
            elif head.startswith("(a)") or (asked and role == "minister"):
                role, asked = "answer", False
            elif head:  # several askers are printed as empty labels before the question
                asked = False
        out.append({**r, "role": role})
    return out


def party_of(row: dict[str, Any]) -> tuple[str, str]:
    """(party, source): TCPD seat party for MPs, the term's party for Rajya Sabha ministers."""
    if row["rs_member_id"]:
        return canonical(row["member_party"]), "rajya_sabha_term"
    if row["member_id"] is not None and row["ls_party_source"] in ("tcpd", "sansad_roster"):
        return canonical(row["ls_party"]), row["ls_party_source"]
    if row["member_id"] is not None:
        return UNVERIFIED, "sansad_latest_only"
    return UNVERIFIED, "unlinked"


def enrich_row(row: dict[str, Any], status: list) -> dict[str, Any]:
    party, source = party_of(row)
    if row["role"] not in ("member", "minister"):
        side, side_status = row["role"], "not_a_party_speech"
    else:
        side, side_status = side_on(status, row["lok_sabha"], party, row["date"])
    member_key = (f"RS:{row['rs_member_id']}" if row["rs_member_id"]
                  else f"LS:{row['member_id']}" if row["member_id"] is not None else None)
    keep = ("speech_id", "sitting_id", "file_id", "lok_sabha", "date", "role", "language",
            "word_count", "text", "debate_title", "source_url", "speaker_raw", "member_name")
    return {**{k: row[k] for k in keep}, "member_key": member_key, "party": party,
            "party_source": source, "side": side, "side_status": side_status,
            "provisional": row["lok_sabha"] in PROVISIONAL_LOK_SABHAS}


def run_enrich(interim: Path, party_status: Path) -> dict[str, int]:
    params = {"speeches": str(interim / "speeches.parquet"),
              "links": str(interim / "speech_links.parquet"),
              "members": str(interim / "members_ls.parquet")}
    rows = duckdb.sql(SQL, params=params).to_arrow_table().to_pylist()
    status = load_status(party_status)
    out = [enrich_row(r, status) for r in printed_roles(rows)]
    pq.write_table(pa.Table.from_pylist(out), interim / "speeches_enriched.parquet")
    return {"speeches": len(out), "sittings": len({r["sitting_id"] for r in out}),
            "with_side": sum(r["side"] in ("government", "opposition") for r in out)}

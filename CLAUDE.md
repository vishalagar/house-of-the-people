# Parliament Atlas

A free, non-commercial website on how Lok Sabha debates changed from 1952 to now. Spec: docs/spec.md. Data design: https://claude.ai/artifact/Xpcq3xzt4Le1ypmYv1Tzqf

## Rules that are never broken
- Numbers come only from code (DuckDB over Parquet). An LLM may label topics or explain a passage, never supply a number, and its output is labelled as AI on the site.
- Every chart datum carries the sitting or speech ids it was built from, so any mark can open its transcripts.
- Same method for every party and era. Party metrics are normalised per MP or per minute of speaking time. No adjectives about parties or leaders in site copy; titles state measured findings only.
- Government or opposition is set per sitting date from data/party_status, never per Lok Sabha.
- Speaker matches below 0.85 confidence stay unattributed.
- Never publish bulk full text or the PDFs. Short quotes (under 50 words) with a link to the official page only.
- Source text stays as spoken: no translation of Hindi speeches.
- Non-commercial: TCPD data and Vercel Hobby both require it.

## Budget
About ₹500 a month. Free tiers only: Vercel Hobby or Cloudflare Pages, R2 free tier, Kaggle free GPU for OCR, raw files on local disk (ATLAS_DATA_DIR). No paid database in v1.

## Layout
- pipeline/  Python 3.11+, uv, ruff, pytest. Stages: scrape → extract → segment → link → enrich → aggregate. Each writes Parquet under data/interim.
- web/       Next.js App Router, TypeScript, Tailwind. Reads static JSON from web/public/data.
- data/      gitignored: raw/, interim/.

## Design
Use the original mock look (approved 5 Dec 2026): paper #F6F1E7, ink #1E1B16, accent #C2552B, gov #4B6884, opp #8A762A, Fraunces headings, IBM Plex Sans / Plex Sans Devanagari body. Mock: https://claude.ai/artifact/UavqKqRE9X7MZ2msKtfoZQ

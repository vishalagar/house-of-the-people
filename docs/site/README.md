# The site and how its data is refreshed

`atlas publish-site` rebuilds `web/public/data/site/` from whatever is processed now. Each Lok
Sabha has its own workspace, `data/interim/by_ls/ls{N}/` (segment, link, enrich, aggregate, word
counts). Only a Lok Sabha whose pages or party dates changed is rebuilt, so it is cheap to run.

| Command (from `pipeline/`) | Does |
|---|---|
| `uv run atlas publish-site` | Refresh the site's data |
| `uv run --extra topics atlas topics` | Sort new English speeches into the shared topics (`--refit` finds new ones) |
| `scripts/serve_site.sh` | Serve the built site at http://localhost:3000 (build first: `cd web && npm run build`) |
| `scripts/run_crawl.sh` | Crawl, then refresh after each Lok Sabha and every two hours |

## What counts as a speech

- Only turns by MPs and ministers. The chair, officers and interruptions are left out.
- Printed questions and their printed answers are not speech, in any era. They are recognised by
  "be pleased to state", by an answer starting "(a)", and by a minister's reply straight after a
  printed question. Supplementary questions and replies do count.
- All numbers come from the main edition. Where a sitting has two files, the one with most speech
  is used, and an English translation only when there is no full original.

## Comparing eras

- 1962–66 and 1999–2009 are read from scans, so their counts are provisional.
- The 1999–2009 volumes print many Hindi speeches in English translation; later ones print them in
  Hindi. Word rates count English words against English text and Hindi words against Hindi text.
  The speakers behind each still differ, so compare across 2009 with care.
- "Written answers in the record" also depends on the edition: some years print them separately.

## Who is a minister, and on which side

- The TCPD list of ministers (1990–2021) outranks a fuzzy match to an MP. This keeps, for example,
  Manmohan Singh (Rajya Sabha) apart from the MP Mohan Singh.
- `data/party_status/party_status.csv` gives each party's side by date. Rows marked
  `needs_review` have dates nobody has checked yet; the Coverage page shows how many.
- The 18th Lok Sabha has no TCPD election data yet, so parties come from the sansad.in member list.
- Ministers are ranked by every word they spoke while in office, by TCPD's appointment dates, or,
  where those do not reach, between the first and last day the record gives them the title.

## The home page story (`story.json`, rules in `publish/story.py`)

- One set of topics for all Lok Sabhas (BERTopic, English speeches of 50 words or more), named by
  their most typical words. Topics named mostly by formula words ("substitute", "thereto") are left out.
- Each chapter takes the topic standing furthest above its average across Lok Sabhas.
- The quote is the sentence of 14 to 45 words, with no misread words, that uses most of the topic's
  typical words. Each links to the official record.

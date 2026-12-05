# Docs

- [spec.md](spec.md): product and data spec.
- Sources: below (intended as `sources.md`; a local hook blocks new .md files other than README).

## Sources: Parliament Digital Library (debate PDFs)

Checked 5 Dec 2026.

- **eparlib.sansad.in** resolves (164.100.166.186) but refuses TCP on ports 80 and 443 from an
  Indian IP; **eparlib.nic.in** no longer resolves. Search engines still index old handles there
  (`123456789/6` "Text of Lok Sabha Debates", `2963706` English, `796093` Hindi).
- The same collections live on **elibrary.sansad.in**, DSpace 7.4 ("DSpace 7.4 at Parliament").
  Its UI is an Angular app, so we read the REST API, not HTML.
- No `robots.txt` (the path returns the SPA shell). We crawl at 1 request per second with a
  User-Agent naming the project as non-commercial research.

### Collections

| Key | Name | Handle | Items (all LS) | LS3 | LS16 |
|---|---|---|---|---|---|
| original | Lok Sabha Debates (Text) | 123456789/28106 | 6,692 | 578 | 331 |
| english | Text of Debates (English) | 123456789/28108 | 2,925 | 0 | 331 |
| hindi | Lok Sabha Debates (Hindi) | 123456789/28109 | 6,538 | 578 | 330 |

Collection uuids are in `pipeline/src/atlas/scrape/eparlib.py`. Also present: Lok Sabha Debate
(Uncorrected) `40566`, Indexes to Debates `28095`, Part 2 (other than Q&A) `329993`.
We crawl `original` by default: the debate as spoken. Hindi versions are **separate items**
in their own collection, one per sitting date.

### Item metadata

One item per sitting. Fields: `dc.date.issued` (sitting date), `dc.identifier.loksabhanumber`
(zero-padded, "03"), `dc.identifier.sessionnumber` (Roman), `dc.language.iso`
(Original / English / Hindi), `dc.type` ("Full Text").
Source link for the site: `https://elibrary.sansad.in/handle/<handle>`.

### API calls

- List: `GET /server/api/discover/search/objects?scope=<collection uuid>&dsoType=ITEM`
  `&query=dc.identifier.loksabhanumber:03&size=100&page=N`. `sort` is not honoured reliably,
  so we dedupe by uuid and sort by date locally.
- Files: `GET /server/api/core/items/<uuid>?embed=bundles/bitstreams`, one request per item.
  Bundles: `ORIGINAL` (PDFs with MD5), `TEXT` (DSpace's own extracted text), `THUMBNAIL`.
  An LS16 item can hold two PDFs, e.g. `0406_16_I.pdf` and `lsd_16_01_04-06-2014_english.pdf`.
- Download: `GET /server/api/core/bitstreams/<uuid>/content`; MD5 is checked.

### OAI-PMH

Enabled at `https://elibrary.sansad.in/server/oai/request` (protocol 2.0, identifiers
`oai:elibrary.sansad.in:123456789/<n>`), one set per collection, e.g. `col_123456789_28106`.
Not used: REST gives bitstream links and checksums in one call.

### Pilot findings (first 20 sittings per Lok Sabha)

PILOT_RESULTS

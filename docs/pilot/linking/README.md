# Speaker linking (5 Dec 2026)

`atlas link` writes `data/interim/speech_links.parquet` (member id, confidence, method per
speech) and `ministers_observed.parquet` (minister title and name per sitting date, read from
the speaker labels, so every row points at a speech).

## Rosters

Official sansad.in member API (`/api_ls/member?loksabha=N`): LS3 539 members, LS16 573
(including by-elections). Only id, names, gender, party, state, constituency and terms are
kept; emails, phones, addresses and dates of birth are dropped before saving
(`data/raw/rosters/`). Caveats: constituency and party are the member's latest, not per
Lok Sabha, so constituency only adds a small bonus; there is no Rajya Sabha roster, so
ministers from the Rajya Sabha stay unattributed. TCPD Lok Dhaba (free with citation) can
later add per-election seat and party.

## Method

Names are reduced to phonetic keys (Devanagari romanised, honorifics dropped, spelling
folded). A label links when it matches one member by full name, by initials + surname, or
word for word (every label word in the member's name, e.g. "Shri Nanda"), and no other
member fits as well. Below 0.85 confidence it stays unattributed. "Speaker"/"Deputy
Speaker" labels link to the officer printed in the debates' officers page from the date
they took the chair; panel chairpersons stay unattributed.

## Results

| | LS3 (26,765 speeches) | LS16 (11,978) |
|---|---|---|
| Linked | 82.1% | 82.6% |
| Members + ministers linked | 80.1% | 85.4% |
| Unattributed: low confidence or ambiguous | 15.7% | 9.0% |
| Unattributed: chair panel | 1.1% | 7.4% |
| Unattributed: not a member (Secretary-General, "some hon. members") | 1.0% | 0.7% |

Hand check of 2 x 50 random links per Lok Sabha: LS3 98 of 100 right (one wrong initials
match, since fixed; one label that merged two names); LS16 99 of 100 (one merged label).
Ministers seen in labels: LS3 282 name forms (OCR variants included), 102 not in the LS
roster; LS16 67 names, 18 not in the roster (Jaitley, Goyal, Naidu, Javadekar...).

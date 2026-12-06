# Speaker linking (5 Dec 2026)

`atlas link` writes `data/interim/speech_links.parquet` (member id, confidence, method per
speech) and `ministers_observed.parquet` (minister title and name per sitting date, read from
the speaker labels, so every row points at a speech).

## Rosters

Official sansad.in member API (`/api_ls/member?loksabha=N`): LS3 539 members, LS16 573
(including by-elections). Only id, names, gender, party, state, constituency and terms are
kept; emails, phones, addresses and dates of birth are dropped before saving
(`data/raw/rosters/`). sansad.in gives each member's latest party and seat, so the seat and
party held in that Lok Sabha come from TCPD (below). Ministers from the Rajya Sabha are
linked through TCPD's cabinet and Rajya Sabha data (see "Ministers" below).

## Party and seat in that Lok Sabha: TCPD

Source: Trivedi Centre for Political Data, Ashoka University, Lok Dhaba general election data
(`tcpd/tcpd-ld-data-archive`, "LD data as on June 2023", commit `a194c06`), from Election
Commission of India reports. Free to use with citation; used non-commercially. The Lok Dhaba
website itself was unreachable on 5 Dec 2026 (HTTPS refused), so the official archive was used.
Raw file: `data/raw/tcpd/All_States_GE.csv.gz`. Output: `data/interim/members_ls.parquet`.

Each roster member is matched to a winner of that Lok Sabha by name within the same state
(states mapped to their names at the time: Telangana to Andhra Pradesh, Tamil Nadu to Madras,
Karnataka to Mysore ...), then all-India if unique. Matched: LS3 485 of 539, LS16 550 of 573;
the rest (nominated Anglo-Indian members, J&K members in 1962, some spellings) keep sansad.in.

| | LS3 | LS16 |
|---|---|---|
| Party in that Lok Sabha differs from sansad.in's latest | 74 | 29 |
| Seat differs | 159 | 65 |

Spelling-only differences (Congress/INC, AIADMK/ADMK, YSRCP ...) are not counted as changes.
Typical LS3 changes: Congress then, Janata Party later; CPI in 1962, CPI(M) after the 1964
split. LS16: e.g. BJD in 2014, BJP later. RLSP/BLSP (3 members) is counted as a change
because the two codes could not be confirmed as the same party.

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

## Ministers (TCPD cabinet and Rajya Sabha data)

Sources (non-commercial, cited per TCPD terms): Agrawal, Bhogale, Bose, Kumar, Malik and Mishra
(2021), "TCPD-ICoM: Indian Council of Ministers Dataset 1.1", and TCPD Rajya Sabha Dataset
v1.30 (2022), Trivedi Centre for Political Data, Ashoka University. Raw files in
`data/raw/tcpd/`; the Rajya Sabha file is trimmed to id, name, term dates, party and state
(addresses, emails, family details dropped).

The cabinet data covers 1990-2021, so it checks LS16 only; LS3 ministers stay as read from
the labels (`cabinet_status = not_covered`). For LS16 each minister label (date, title, name)
is checked against who held office that day:

- 233 of 233 distinct label rows agree with the cabinet data once TCPD's short names
  ("MANEKA GANDHI" for "SHRIMATI MANEKA SANJAY GANDHI"), a label typo ("FINANACE") and a
  title with a bracketed "(AYUSH)" are handled. No real conflicts found.
- 15 Rajya Sabha ministers linked (Jaitley, Goyal, Venkaiah Naidu, Javadekar, Sitharaman,
  Prabhu, Irani, Parrikar ...): 130 speeches, in `rs_member_id`.
- The cabinet's seat settles ambiguous Lok Sabha ministers ("Ananthkumar": Ananth Kumar,
  not Anantkumar Hegde): 15 speeches. Two "Dr. Satya Pal Singh" speeches stay unattributed.

Before 1990 there is no cabinet data, so unlinked LS3 minister labels are matched to a Rajya
Sabha member of that name whose term covers the date, accepting only initials or
word-for-word matches (or 95%+ name scores): 16 people, 190 speeches (Hathi, Lakshmi N. Menon,
L. N. Mishra, Sanjiva Reddy, Chagla, Indira Gandhi, P. C. Sethi ...). 3 of the 190 look
doubtful, all from OCR-garbled labels ("Shri 8, B. Bhagat" to Bhagwat Narain Bhargava).

Matching was tightened on 6 Dec after these runs exposed lookalike-surname links
(Bhagavati/Bhagwat, Patole/Patil): a word now needs 88% similarity or a vowel-only
difference at the same length. Hand check after that: 50 of 50 right in each Lok Sabha.

Speeches linked: LS3 83.6%, LS16 83.3%.

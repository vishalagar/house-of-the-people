
# Indian Parliament Atlas — Website Build Spec
 · 
## Vision
Indian Parliament Atlas (working title) turns 170 years of legislative transcripts (1854 to today) into an interactive, data-journalism-grade website. It shows what India's lawmakers talked about, who raised what, how government and opposition differed, and how the institution changed from era to era.
One-line pitch: every debate since 1854, read by a machine and made explorable by anyone.
Audience
Curious citizens and students: scroll the story, explore the eras.
Journalists and researchers: filter, compare, cite, export charts.
Policy people: track a topic or a ministry across decades.
What "top class" means here
Benchmarks for quality: The Pudding, NYT Upshot, FT Visual Journalism, Our World in Data. Narrative first, then free exploration.
Every number links to the source transcript page on eparlib or sansad.in.
Fast: static pages, precomputed data, first chart visible in under 2 seconds on a mid-range Android phone.
Neutral by construction: one method applied to every party and every era, published openly.
Bilingual from day one: English and Hindi interface.
## Site map
The site has ten sections: three to read like a story, five to explore and two that stay live.
 | 
# | 
Page | 
Purpose | 
Key interactions
 | 
1 | 
Home: 170 Years in One Scroll | 
Scrollytelling story from 1854 to today; the topic river forms behind the text | 
Scroll-driven chart transitions, era chapter jumps, "skip to explore"
 | 
2 | 
Eras | 
One page per era with its leaders, defining debates, top topics, signature words | 
Era timeline scrubber, leader cards, compare any two eras side by side
 | 
3 | 
Leaders | 
PMs, Leaders of Opposition, Speakers: what each spoke about, how often, their vocabulary | 
Leader picker, word-fingerprint chart, "speeches on topic X" list linking to transcripts
 | 
4 | 
Government vs Opposition | 
Who raises what; the topic gap in each Lok Sabha | 
Lok Sabha selector, diverging topic bars, ministry heatmap
 | 
5 | 
Topics | 
Any topic's life from first mention to today | 
Search a topic, line over time, split by party and house, top speeches
 | 
6 | 
Words | 
An Ngram-style explorer for any word or phrase in English and Hindi | 
Type up to 5 terms, compare curves, click a peak to open the debates behind it
 | 
7 | 
Laws &amp; Rules | 
Bills, constitutional amendments, procedure changes, no-confidence motions | 
Timeline with filters, "minutes debated before passing" chart, committee referral trend
 | 
8 | 
MPs | 
A profile per MP: terms, party, questions, debates, topics, attendance | 
Search, compare two MPs, constituency map
 | 
9 | 
Live Parliament | 
Updates after every sitting: today's debates, questions asked, bills moved, AI summaries | 
Daily feed, "what changed this week", subscribe to a topic or MP by email or Telegram
 | 
10 | 
Your Voice | 
Citizen opinion on live debates and government questions | 
One-tap reactions, topic polls, "which question should be asked next" upvotes, results split by state
Also on every page: Ask Parliament, a semantic search box that answers with cited transcript passages ("What did Parliament say about dams in 1960 vs 2020?"), plus a language toggle (EN/HI), share-as-image for any chart, and CSV download of the data behind each chart.
Live Parliament: how it stays current
A scheduled job runs each evening on sitting days. It pulls the day's uncorrected debates, starred and unstarred questions with answers, bulletins and bills from sansad.in.
The new text goes through the same pipeline as the archive, so every chart updates the next morning.
Each sitting gets an AI summary: top 5 moments, questions by ministry, bills moved, time lost to adjournments. Each summary item links to its transcript.
When the final edited debates replace the uncorrected ones (usually weeks later), they overwrite the earlier text.
Your Voice: rules that keep it credible
Results are clearly labelled as an opt-in reader poll, not a representative survey, with the sample size shown.
Poll wording is neutral and generated from the question's own text. Each poll offers equal options, including "not sure".
One vote per account (phone OTP or Google sign-in), rate limits and bot checks. No free-text comments at launch, because moderating them is a full-time job.
Reader opinion is kept visually separate from Parliament's data, so nobody confuses the two.
## Eras &amp; leaders
The site splits 1854 to today into ten eras. Each one gets its own page, leader cards and a "what changed" panel computed from the data. This table is the seed content for eras.yaml. Names and dates are from general knowledge: verify each against the official Lok Sabha lists before launch.
 | 
Era | 
Years | 
Body | 
Leaders to profile | 
Defining moments | 
Topics the data should surface
 | 
1. Colonial councils | 
1854–1920 | 
Legislative Council | 
Governors-General and Viceroys presiding | 
Indian Councils Acts 1861 and 1892, Morley–Minto reforms 1909 | 
Revenue, famine, tariffs, railways
 | 
2. Legislative Assembly | 
1921–1947 | 
Central Legislative Assembly | 
Vithalbhai Patel (first elected Indian President, 1925), Motilal Nehru (Swaraj Party) | 
Public Safety Bill, Assembly bombing by Bhagat Singh and B.K. Dutt (1929) | 
Self-rule, civil liberties, tariffs, war finance
 | 
3. Constitution-making | 
1946–1950 | 
Constituent Assembly | 
Rajendra Prasad (President), B.R. Ambedkar (Drafting Committee chair) | 
Constitution adopted 26 Nov 1949 | 
Rights, federalism, language, minorities
 | 
4. Provisional Parliament | 
1950–1952 | 
Provisional Parliament | 
PM Jawaharlal Nehru, Speaker G.V. Mavalankar | 
First Amendment (1951) | 
Land reform, limits on speech
 | 
5. Nehru era | 
1952–1964 | 
1st–3rd Lok Sabha | 
PM Nehru; Speakers Mavalankar, M.A. Ayyangar, Hukam Singh | 
States reorganisation (1956), Hindu Code Bills, 1962 war, first no-confidence motion (1963) | 
Planning, reorganisation, foreign policy
 | 
6. Shastri and Indira | 
1964–1977 | 
3rd–5th | 
PMs Lal Bahadur Shastri, Indira Gandhi; first recognised Leader of Opposition, Ram Subhag Singh (1969) | 
Bank nationalisation (1969), 1971 war, Emergency (1975–77), 42nd Amendment | 
Food, language, poverty, Emergency
 | 
7. Janata and after | 
1977–1989 | 
6th–8th | 
PMs Morarji Desai, Charan Singh, Indira Gandhi, Rajiv Gandhi; Speaker Balram Jakhar | 
44th Amendment, anti-defection law (1985), Shah Bano, Bofors | 
Civil liberties, defection, corruption
 | 
8. Coalition decade | 
1989–1999 | 
9th–12th | 
PMs V.P. Singh, Chandra Shekhar, P.V. Narasimha Rao, H.D. Deve Gowda, I.K. Gujral, A.B. Vajpayee; LoPs L.K. Advani, Vajpayee | 
Mandal (1990), liberalisation (1991), 73rd and 74th Amendments, government lost by one vote (1999) | 
Reservation, economy, local government
 | 
9. Stable coalitions | 
1999–2014 | 
13th–15th | 
PMs Vajpayee, Manmohan Singh; Speakers Somnath Chatterjee, Meira Kumar (first woman Speaker); LoPs Sonia Gandhi, Advani, Sushma Swaraj | 
Parliament attack (2001), RTI and NREGA (2005), nuclear-deal confidence vote (2008), Lokpal (2013) | 
Rights, welfare, security, scams
 | 
10. Majority era | 
2014–now | 
16th–18th | 
PM Narendra Modi; Speakers Sumitra Mahajan, Om Birla; no recognised LoP 2014–2024; Rahul Gandhi LoP from June 2024 | 
GST (2017), Article 370 (2019), farm laws (2020, repealed 2021), new Parliament building and women's reservation (2023), opposition motion to remove the Speaker (2026) | 
Economy, security, welfare, federalism
The "what changed" panel on each era page, computed from the data rather than written by hand:
Sitting days per year, and hours lost to disruption
Share of Hindi, English and regional languages in speeches
Share of women MPs, and their share of speaking time
Bills passed, and the median minutes of debate per bill
Share of bills sent to committees
Top 10 rising and falling words compared with the previous era
Leader cards: words spoken, signature terms (TF-IDF against peers), top topics, and three most-cited speeches with links
## Signature insights &amp; charts
Fourteen charts carry the site. Each answers one question and opens the transcripts behind any point you click. Each chart's title states its finding, computed live from the data (for example, "Food dominated the 1960s; digital overtook it after 2015"), never just a topic label.
 | 
# | 
Chart | 
Question it answers | 
Data | 
Form | 
Interaction
 | 
1 | 
Topic river | 
What did Parliament talk about each year, 1854–now? | 
Topic share of words per year | 
Streamgraph, eras as shaded bands | 
Hover a stream for its label; click to open that topic's page
 | 
2 | 
Opposition gap | 
Which issues does only one side raise? | 
Topic share by government vs opposition per Lok Sabha | 
Diverging bars around zero | 
Lok Sabha slider; click a bar for the top speeches
 | 
3 | 
Ministry heatmap | 
Which ministries get questioned most, and by whom? | 
Question counts by ministry × party × year | 
Heatmap | 
Sort by total or by change; toggle starred/unstarred
 | 
4 | 
Word curves | 
When did an idea appear, peak, fade? | 
Frequency per million words per year | 
Multi-line (Ngram-style) | 
Type up to 5 terms; click a peak to open its debates
 | 
5 | 
Leader fingerprint | 
What made each PM or LoP's language distinct? | 
TF-IDF terms per leader against their contemporaries | 
Ranked bars plus a word list | 
Leader picker; compare two leaders
 | 
6 | 
House at work | 
Is Parliament sitting and debating less than before? | 
Sitting days per year, hours lost to disruption | 
Line with era bands, disruption as bars below | 
Hover a year; annotations on record lows
 | 
7 | 
Bills under the clock | 
How much debate does a law get before it passes? | 
Minutes debated per bill, committee referral flag | 
Dot strip per Lok Sabha, median marked | 
Filter by ministry; click a dot for the bill page
 | 
8 | 
Amendment timeline | 
How has the Constitution changed, and how often? | 
Every constitutional amendment with date and subject | 
Timeline, coloured by subject | 
Click for the debate and the vote
 | 
9 | 
Confidence tests | 
When were governments challenged on the floor? | 
No-confidence and confidence motions, outcomes, vote margins | 
Timeline with margin bars | 
Hover for the vote split
 | 
10 | 
Many tongues | 
Which languages are spoken in the House? | 
Language-ID share of speech per year | 
100% stacked area | 
Toggle to show regional languages only
 | 
11 | 
Women's voice | 
Are women MPs heard in proportion to their seats? | 
Seat share vs speaking-time share per Lok Sabha | 
Paired dots (slope chart) | 
Hover each Lok Sabha
 | 
12 | 
Who talks to whom | 
Which MPs debate the same subjects? | 
Co-participation in debates on a topic | 
Force-directed network, nodes coloured by party | 
Pick a topic; drag nodes; click for the MP profile
 | 
13 | 
State map | 
Which states' MPs raise which issues? | 
Questions per MP by state and topic | 
Choropleth of India | 
Pick a topic; click a state for its MPs
 | 
14 | 
Your Voice vs the House | 
Do readers care about what Parliament debates? | 
Reader poll results beside debate time on the same topics | 
Two bars per topic, kept visually distinct | 
Sample size always shown; opt-in caveat on the chart
Insight cards: one-sentence findings with a mini chart and a share button, generated nightly from the data. For example, "The word 'digital' appeared X times in the 15th Lok Sabha and Y in the 17th." Only facts are templated in. An LLM can phrase a card but never supplies its numbers.
## Data sources
The archive comes from the Parliament Digital Library. Live data comes from sansad.in. Party and election data comes from TCPD and PRS.
 | 
Source | 
What it gives | 
Coverage | 
Licence and notes
 | 
Parliament Digital Library | 
Debate PDFs plus metadata tagged by member, title, ministry and question type | 
1854–2024: historical debates, 1st–17th Lok Sabha | 
Copyright with the Lok Sabha Secretariat. Store full text privately; publish analysis and short excerpts
 | 
sansad.in | 
Uncorrected and final debates, questions and answers, bills, bulletins | 
18th Lok Sabha (2024–now); powers Live Parliament | 
Same as above; scrape politely (1 request per second, off-peak)
 | 
Rajya Sabha debates | 
Upper-house debates | 
1952–now | 
Reproduction needs permission
 | 
TCPD Question Hour dataset | 
Clean question–answer pairs with member, party, ministry | 
1999–2019 (13th–16th Lok Sabha) | 
Non-commercial use, with citation
 | 
TCPD Lokdhaba | 
Election results: each MP's party, constituency and term | 
1952–now | 
Used to map speakers to parties
 | 
PRS India and its derived dataset | 
Bills, attendance, MP activity | 
Recent Lok Sabhas | 
Derived dataset is under the Open Database License; attribute PRS
 | 
Sansad TV (YouTube) | 
Video of sittings | 
Recent years | 
Link out only; can use timestamps to deep-link to moments
 | 
Wikipedia and Wikidata | 
Leader terms, coalition membership by year | 
All eras | 
CC BY-SA; use as seed only and verify against official lists
Scale to plan for: Lok Sabha debates cover about 6,500 sitting days, and the library holds over a million tagged debate and question entries. Hindi versions also exist for the 1st–16th Lok Sabha.
## Data pipeline
The pipeline runs once over the whole archive, then again each evening on new sittings only. Every chart therefore reflects yesterday's Parliament the next morning.
The three hard problems, and how to handle them:
Speaker attribution. Transcripts name speakers in many forms ("SHRI A.B. SINGH", "THE MINISTER OF FINANCE", Hindi names). Fuzzy-match them only against MPs sitting in that Lok Sabha, resolve ministers by date using a ministry roster, and leave low-confidence matches unattributed.
Government or opposition. Assign this by party and date, using coalition records, because alliances change mid-term.
Topics stable across 170 years. Fit BERTopic on a sample balanced across eras, then assign all speeches to those topics. Otherwise the modern era, which has far more text, would dominate the topics. Review the labels by hand once and keep them in topics.yaml.
## Data model
The data model uses one row per speech and one row per question. Everything else is a lookup table or a precomputed aggregate the frontend loads as static JSON.
Core tables (Parquet for analytics, Postgres for the live app)
 | 
Table | 
Key columns
 | 
sitting | 
sitting_id, house, lok_sabha_no, session_no, date, source_url, version (uncorrected or final), sitting_minutes, minutes_lost
 | 
speech | 
speech_id, sitting_id, seq, member_id (nullable), speaker_raw, role (minister, chair, member), language, text, word_count, debate_title, debate_type, page_ref
 | 
question | 
question_id, sitting_id, type (starred, unstarred, short notice), ministry, asked_by (member_ids), title, question_text, answer_text, answered_by
 | 
member | 
member_id, name_en, name_hi, gender, birth_year, wikidata_id
 | 
membership | 
member_id, house, lok_sabha_no, party, constituency, state, start, end
 | 
party_status | 
party, lok_sabha_no, date_from, date_to, side (government or opposition), coalition
 | 
bill | 
bill_id, title, ministry, introduced, passed_ls, passed_rs, minutes_debated, committee_referred, act_no
 | 
event | 
event_id, date, kind (amendment, no-confidence motion, procedure rule change, ordinance), title, outcome, votes_for, votes_against, linked speech_ids
 | 
topic | 
topic_id, label_en, label_hi, parent_topic, keywords
 | 
speech_topic | 
speech_id, topic_id, weight
 | 
embedding | 
chunk_id, speech_id, vector (pgvector, 1024 dimensions)
 | 
poll | 
poll_id, ref (speech, question or bill), question_text, options, opens, closes
 | 
vote | 
poll_id, user_hash, option, state, created_at; user_hash is salted and stores no personal data
Precomputed JSON under /public/data, rebuilt nightly:
topics_by_year.json: year × topic × share
gov_opp_gap/{ls}.json: topic shares by side for each Lok Sabha
ministry_heatmap.json
words/{term}.json: built on demand by an edge function with a 30-day cache
leaders/{id}.json: fingerprint, top topics, cited speeches
eras/{id}.json: everything the "what changed" panel needs
live/{date}.json: daily summary, questions by ministry, bills moved
Government or opposition is decided per sitting date, not per Lok Sabha, because coalitions change mid-term (for example, a party leaving the ruling alliance).
## Tech stack &amp; architecture
The stack splits in two. A Python data pipeline runs offline and nightly. A Next.js site serves mostly static JSON and adds three dynamic features: search, word curves and polls.
 | 
Layer | 
Choice | 
Why
 | 
Pipeline | 
Python 3.11+, httpx, selectolax, pdfplumber, PyMuPDF | 
Fast scraping and PDF text extraction
 | 
OCR (old scans) | 
Surya OCR (Hindi and English), Tesseract as fallback | 
Handles Devanagari; runs on one GPU
 | 
NLP | 
bge-m3 embeddings, BERTopic, fastText language ID | 
Multilingual; topics stay stable over time
 | 
LLM tasks | 
Topic labels, sitting summaries, insight-card wording (via API or a local model) | 
Never the source of a number
 | 
Orchestration | 
Prefect, or plain cron plus Make | 
Nightly live updates, re-runnable stages
 | 
Analytics store | 
Parquet files plus DuckDB | 
Aggregates over a million rows run in seconds on a laptop
 | 
App database | 
Supabase Postgres with pgvector | 
Search vectors, polls, votes, auth
 | 
Frontend | 
Next.js (App Router), TypeScript, Tailwind | 
Static generation plus edge routes
 | 
Charts | 
D3 for the bespoke charts (river, network, map), Observable Plot for standard ones | 
Full control where it matters, speed elsewhere
 | 
Scrollytelling | 
Scrollama plus Framer Motion | 
Scroll-driven chart transitions
 | 
Maps | 
d3-geo with India TopoJSON | 
Lightweight choropleth
 | 
Search UI | 
Hybrid search: Postgres full-text plus vector, LLM answers with citations | 
"Ask Parliament"
 | 
Hosting | 
Vercel for the site, Cloudflare R2 for data files and PDFs | 
Cheap and fast in India
 | 
Alerts | 
Email (Resend) and a Telegram bot | 
Topic and MP subscriptions
Repo layout
## Design direction
The design direction is an archival broadsheet that has come alive. Old-paper calm, editorial type and one strong accent let the charts carry the colour.
Visual identity
Background: warm off-white paper (#F6F1E7) in light mode; deep ink (#14161A) in dark mode.
Accent: one deep saffron-terracotta (#C2552B) for what a chart's title is about. Everything else stays in warm greys.
Party colours: use each party's conventional colour only where the chart is about parties. Keep them muted at 70% saturation so no party looks louder than another.
Era bands: alternating very light tints behind time charts, each labelled with the era name.
Typography
Headlines: a high-contrast serif such as Fraunces or Source Serif 4, at 40–64 px on the story pages.
Body and UI: Inter, or IBM Plex Sans with IBM Plex Sans Devanagari so English and Hindi look the same weight.
Numbers: tabular figures everywhere.
Quotes from debates: set in the serif, with the speaker, date and "open transcript" link underneath.
Motion and scrollytelling
On the home page, one sticky chart morphs as the reader scrolls: river → era zoom → opposition gap → today's live numbers.
Transitions take 400–600 ms, ease-out, and are disabled for readers with prefers-reduced-motion.
No decorative animation. Motion only shows change in the data.
Signature details
A faint scanned-page texture behind era headers, using the real 1854 page as the background for era 1.
Pull-quotes from real speeches between chapters, each linked to its transcript.
Era leader cards look like archive index cards: name, years, three signature words, one quote.
Mobile first
Most Indian readers will be on phones. Every chart has a phone layout: horizontal charts turn vertical, hover becomes tap, legends move under the chart.
Performance budget: under 200 KB of JavaScript on first load, charts load lazily, data is served as gzipped JSON.
Accessibility
WCAG AA contrast, keyboard navigation through chart points, and an aria-label on each chart that states its finding.
A "view as table" toggle on every chart.
## Guardrails
The site's credibility rests on three rules: the same method for every side, every number traceable to its source, and no republishing of the full text without permission.
Neutrality
Compute every metric the same way for every party and era. Party-level metrics are normalised per MP or per minute of speaking time, so bigger parties don't win by size alone.
No adjectives about parties or leaders in site copy. Titles state measured findings only ("Opposition MPs asked X% of questions to the Home Ministry", never "Opposition grilled the government").
Leader pages use one template, one set of charts, and the same number of quotes, chosen by citation count rather than by hand.
Publish methodology.md and a changelog for any method change.
Reader polls are labelled opt-in and kept visually separate from parliamentary data.
Copyright (the author is not a lawyer, so confirm before launch)
Debate copyright vests with the Lok Sabha Secretariat and the Speaker. Publish analysis, statistics and short quotes (under 50 words) with a link to the official page.
Do not host bulk full text or the PDFs publicly unless the Lok Sabha Secretariat's Editorial Branch grants permission. Consider writing to ask: an open, non-commercial civic project is a reasonable request.
Honour each dataset's licence: TCPD data is non-commercial, so if you ever monetise the site, swap it out or license it. PRS-derived data needs attribution under the ODbL.
Accuracy
Every chart mark links to the sitting or speech IDs it is built from.
OCR'd eras show a data-quality badge ("text from scanned pages, about 95% character accuracy") once you have measured it.
LLM output (topic labels, summaries, insight-card wording) is labelled as AI-generated. Numbers always come from code, never from the model.
Speaker-to-MP matching that falls below a confidence threshold is shown as "unattributed" rather than guessed.
Each page shows the date of its data and a "report an error" link.
## Build plan
The build runs in seven phases. Phase 1 puts a real, good-looking site live in about a week, using clean data that already exists. Each phase below has a prompt to paste into Claude Code. Start each session by pointing it at this doc (export it as Markdown to docs/spec.md in the repo). Use Sonnet for the pipeline work and Fable for the design and scrollytelling phases.
Phase 0: Repo and ground rules (about half a day)
Phase 1: MVP on Question Hour data, 1999–2019 (about 1 week)
Phase 2: The full Lok Sabha archive, 1952–2024 (2–3 weeks, mostly compute)
Phase 3: Topics, words and Ask Parliament (about 2 weeks)
Phase 4: Eras, leaders and the scrollytelling home (about 2 weeks, design-heavy) era zoom -> opposition gap -> live numbers, with pull-quotes between chapters. Respect prefers-reduced-motion. JS budget ]]>&lt;
Phase 5: Live Parliament (about 1 week) segment -> enrich -> aggregate on just the new sitting, writes live/{date}.json with an LLM summary (top 5 moments, each linked to a speech id; all counts computed in code), and replaces uncorrected text when the final version appears. Add the Live page, weekly digest, and email/Telegram subscriptions by topic or MP.]]>
Phase 6: Your Voice (about 1 week)
Phase 7: Pre-1952 archive and Rajya Sabha (ongoing)
## Acceptance checklist
The site is ready to launch when every box below is ticked.
The home story loads its first chart in under 2 s on a mid-range Android phone over 4G (Lighthouse mobile performance 90 or above)
All 14 signature charts work on phone and desktop, each with "view as table" and CSV download
Clicking any chart mark opens the transcripts behind it
Segmentation and attribution accuracy are measured on hand-labelled sittings and published in the methodology; attribution precision is 95% or above
Topic labels have been reviewed by a human; none is LLM-only
Era and leader names and dates are verified against official Lok Sabha lists
Every leader page uses the same template, and quotes are chosen by rule rather than by hand
Live Parliament has updated on its own for 10 consecutive sitting days without manual fixes
Your Voice: one vote per account works, the bot check works, the opt-in label and sample size show on every result
Ask Parliament refuses when no passage supports an answer, and every answer cites speech IDs
No bulk full text is publicly downloadable, unless permission from the Lok Sabha Secretariat is on file
Every dataset licence is honoured, with attribution shown in the footer
The interface works in English and Hindi
Accessibility: AA contrast, keyboard navigation, and each chart's aria-label states its finding
methodology.md, the changelog and the "report an error" link are live
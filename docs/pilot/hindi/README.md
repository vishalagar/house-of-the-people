# Hindi text in the pilot

Two different problems, measured on 5 Dec 2026.

## 1. LS16 main collection: legacy font (Aryan2)

Hindi passages in the main ("original") LS16 PDFs are set in Aryan2, a pre-Unicode font, so the
text layer reads as Latin mojibake ("àÉä®ÉÒ ºÉ®BÉEÉ®" for मेरी सरकार). 4,508 of 16,715 LS16 pages
(27%) are routed `legacy_font` and excluded from segmentation.

Converter: [indic2unicode](https://github.com/rohit-gupta/indic2unicode) by Sushant Sinha
(Indian Kanoon), commit `393d6a3` (2017). It was written for the Lok Sabha debates and
supports Aryan2, Divya and Surekh. **Licence: GPLv3** (LICENSE file; the README also says
"CC Share Alike", so the two statements disagree; the LICENSE file is taken as binding).

How we use it, to keep this repo's own licence open:
- Not vendored. `pipeline/scripts/fetch_indic2unicode.py` downloads the pinned commit into
  `data/vendor/` (gitignored) and ports it from Python 2 to 3 there.
- Off by default. `atlas extract --convert-legacy-hindi` runs it as a separate process (no
  GPL import into the pipeline), converts legacy-font spans line by line (English spans are
  kept) and routes those pages `legacy_converted`.
- Owner chose "run locally only" (5 Dec 2026), not vendoring (that would put the pipeline
  under GPLv3). **Not yet run or measured**: executing the downloaded code still needs an
  explicit go-ahead on the machine (a permission rule, or running the command below).
- Run: `nice -n 10 uv run --extra hindi atlas extract --lok-sabha 16 --convert-legacy-hindi`

## 2. LS16 Hindi collection: stray glyphs

The separate Hindi PDFs are Unicode, but the embedded font maps conjunct glyphs to stray
Latin code points ("®ी" for श्री, "ÿĳŌ" for प्रश्नों) and stores the i-matra and reph in visual
order ("िहÆदी" for हिन्दी, "पूवाª" for पूर्व). `atlas/extract/hindi_repair.py` holds our own
40-glyph table, read off the debates, plus the two reorderings. Pages with more than 2%
garbled Hindi words are repaired (`hindi_repaired` column).

| Born-digital pages of the Hindi collection | Before | After repair |
|---|---|---|
| Hindi words with a stray glyph | 27.9% | 1.9% |
| Common-Hindi-word hit rate (88-word list) | 28.5% | 40.0% |
| Speaker labels found | 997 | 1,703 |

The hit rate uses the same method as the English vocabulary check. There is no clean Hindi
reference text in the pilot yet, so it is a relative measure.

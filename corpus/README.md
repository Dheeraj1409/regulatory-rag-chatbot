# Corpus: FSSAI regulations, amendments and notices

56 official documents from fssai.gov.in: 1,955 pages, 67 MB. Downloaded 2026-11-18.

| File | What it is |
|---|---|
| `sources.csv` | The hand-picked list: id, type, parent regulation, title, date shown on the FSSAI site, source URL |
| `download.py` | Fetches every source into `pdfs/`, checks each is a PDF, writes `manifest.csv` |
| `manifest.csv` | Generated. Adds file, bytes, sha256, pages, pages with a text layer, status, fetch time |
| `pdfs/` | The PDFs, named `<doc_id>.pdf`. Not kept in git: rebuild with `python3 download.py` |

Rebuild or refresh: `python3 download.py` (skips files already present; `--force` refetches all).
Needs Python 3.10+ and, for the page columns, poppler (`pdfinfo`, `pdftotext`).

## What's in it

| Regulation | Original | Compendium | Amendments | Notices | FAQ | Pages |
|---|---|---|---|---|---|---|
| FSS Act, 2006 | 1 | | | | | 69 |
| Labelling and Display, 2020 | 1 | 1 | 6 | 3 | 1 | 134 |
| Advertising and Claims, 2018 | 1 | 1 | 3 | 4 | 1 | 89 |
| Food Products Standards and Food Additives, 2011 | 1 | 6 chapters | 4 | | | 953 |
| Packaging, 2018 | 1 | 1 | 4 | | | 46 |
| Licensing and Registration, 2011 | 1 | 1 | 2 | | | 163 |
| Contaminants, Toxins and Residues, 2011 | 1 | | 2 | | | 52 |
| Prohibition and Restrictions on Sales, 2011 | | 1 | | | | 8 |
| Health Supplements and Nutraceuticals, 2016 | 1 | 1 | 1 | | | 404 |
| Fortification of Foods, 2018 | 1 | 1 | | | | 26 |
| Organic Foods, 2017 | | 1 | | | | 3 |
| Vegan Foods, 2022 | 1 | | 1 | | | 8 |

Document types:
- **original**: the regulation as first notified in the Gazette of India.
- **compendium**: FSSAI's consolidated text with amendments folded in. Amended text is marked
  `1[...]`, `2[...]`, and a list at the end maps each number to its amending notification.
- **amendment**: a Gazette notification that changes a regulation.
- **notice**: a direction, order, letter or advisory (for example, the 2025 ban on "100%" claims).
- **faq**: FSSAI's own FAQ on a regulation.

## How the set was chosen

1. The first user is a small packaged-food brand (sattu and similar), so labelling, claims,
   product standards (cereals, proprietary food, additives), packaging and licensing get the
   most documents. Import, alcoholic beverages, infant nutrition, labs and auditing are left out.
2. For the key regulations the set keeps the original, the compendium **and** the amendments,
   so amendment awareness (F3) can be built and tested on real overrides.
3. The latest amendments are included even when no compendium covers them yet (see below).
4. A few scanned notices are included, so OCR and the per-page quality score get real input.
5. The spec's example question is answerable: the nutrition-claims table in
   `claims-compendium` (page 9) and `claims-2018` gives the "Source" and "Rich / High" protein
   thresholds. The "I don't know" example (GST on sattu) is not covered by any document.

## What ingestion (Topic 3) has to handle

Measured on these files, not assumed:

- **Scanned pages.** 8 documents have no text layer at all: the 7 notices and `faq-claims`
  (22 pages). Another 12 pages inside `fpsfa-comp-ch3`, `fpsfa-comp-app-a`,
  `licensing-compendium` and `fortification-compendium` are images. Tesseract is not installed
  on this machine yet.
- **Bilingual Gazette notifications.** Every Gazette PDF has a Hindi half and an English half
  (35–48% of characters are Devanagari). v1 answers in English, so the Hindi half should be
  detected and set aside, not indexed alongside the English.
- **Hindi in a legacy font.** Older Gazette PDFs (2011–2018: `nutra-2016`, `fpsfa-2011`,
  `licensing-2011`, `packaging-2018`, `fortification-2018`, `claims-2018`, `fpsfa-amd-20`,
  `fpsfa-amd-51`) use a non-Unicode Hindi font, so their Hindi comes out as Latin gibberish
  ("Hkkx III—[k.M 4", "izkf/kdj ls izdkf'kr"). A Devanagari check will not catch it; left in,
  it pollutes keyword search and embeddings. In `nutra-2016` it is whole pages.
- **Tables.** Limits live in tables with merged cells (claims "Rich / High" share one cell;
  Appendix A is 361 pages of additive tables; Appendix B is microbiological limits).
- **Page furniture.** Gazette headers on every page ("THE GAZETTE OF INDIA : EXTRAORDINARY",
  "[PART III—SEC. 4]"), compendium version footers ("Version –IV (14.12.2022)").
- **Extra content.** `claims-2018` starts with a press release before the regulation itself.

## Amendments that no compendium covers yet

The labelling compendium (Version VIII, September 2025) lists four amendments (10 Sep 2021,
9 Sep 2022, 11 Oct 2022, 8 Aug 2025). `labelling-amd-5` (24 Mar 2026) and `labelling-amd-6`
(6 Nov 2026) came later, so the compendium alone gives out-of-date answers for anything they
changed. Some amendments also take effect later than they are notified ("This amendment shall
come into force on 1st July, 2026"), so notification date and effective date are different fields.

## Caveats

- `site_date` is the date the FSSAI website shows next to the file (notification date for
  amendments, upload date for notices). It is blank for originals, compendiums and FAQs. The real
  notification and effective dates are read from the documents themselves in Topic 4.
- Amendment titles are generic ("amendment 3"); their subjects are read from the text later.
- fssai.gov.in is a JavaScript app; these URLs come from its page code and can change. The sha256
  in the manifest tells you whether a refetched file is still the same document.

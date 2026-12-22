# loesch-htr

Handwriting recognition (HTR) pilot for August Lösch's own hand, built from the Lösch Briefe edition (david-bieri/loesch-metropolis) and the archive photos.

Design doc: https://claude.ai/artifact/RpewwjZqFQZFC2aS1KLkXk (sections 4 and 6).

| File | What it is |
|---|---|
| `data/edition_letters.csv` | All 482 edition letters (loesch-metropolis @ 458c2cb, 2 Dec 2026) with script class (hand / type / other), author, provenance, word count |
| `edition/text/<letter>.txt` (not committed; rebuild with tex2text.py) | Plain diplomatic-light text per letter (LaTeX stripped, editor's expansions removed, margin notes split off) |
| `data/split.csv` | Every photo of a handwritten Lösch letter matched to the edition: split = test / pilot / reserve, by letter |
| `data/split_unmatched.txt` | Photo names that matched no handwritten edition letter (mostly typescripts or letters not in the edition) |
| `data/titan2_manifest.csv` | The 89 test + pilot pages, input for the Titan II run (step 3) |
| `scripts/` | `tex2text.py` (step 2), `select_pages.py` (step 1), `run_titan.py` (step 3), `make_lines.py` and `train_trocr.py` (step 6b) |

Counts (16 Dec 2026): 76 letters / 199 page images of Lösch's own hand have an edited text.
Test 22 pages (9 letters: Harvard 9, Jena 6, HDH 7 incl. drafts), pilot 67 pages, reserve 110.

## Step 3 — Titan II run (David's PC, PowerShell)

`scripts/run_titan.py` (copy in `Heidenheim_StA-HDH\_derived\htr_gt\`) wraps the project's `htr_transkribus.py`
and builds in the Transkribus API lessons of 21 Dec 2026: it saves each process id before downloading, retries the
PAGE download when the server answers HTTP 500 (never resubmits, so no extra credits), resubmits a FAILED job once
without the layout flags, and is resumable.

```powershell
cd C:\Users\bieri\OneDrive\Archives\10_Persons\Lösch\Heidenheim_StA-HDH\_derived\htr_gt
# TK_CLIENT_ID / TK_CLIENT_SECRET (or TK_USER / TK_PASS) set in this session
python run_titan.py --limit 1     # one page first: check that the printed text looks like Lösch's letter
python run_titan.py               # the remaining 88 pages; rerun the same line after any interruption
python run_titan.py --fetch-only  # only if it reports pages "still no PAGE XML" (no credits)
```
Settings: Text Titan II (579509), built-in language model, `--prep` (red channel, flatten, 2x; right for
monochrome letters, never for the coloured Hartmann cards), layout `numTextRegions -1`, `maxDistForMerging 500`.
89 pages at the API rate of 0.5 credits = about 45 credits, plus 0.5 per fallback page.
PAGE XML coordinates are in the uploaded (prepped, rescaled) image space; make_lines.py rescales via imageWidth/imageHeight.

## Rebuild steps 1–2

```bash
python scripts/tex2text.py <path to loesch-metropolis> edition
python scripts/select_pages.py edition/letters.csv <loesch_hand_images.tsv> data/split.csv
```
`loesch_hand_images.tsv` is the photo inventory (path relative to `Archives\10_Persons`, tab, WxH); it lives in `Heidenheim_StA-HDH\_derived\htr_gt\`.

## Baselines and scoring rules

- **Text Titan II (579509)** — scored on all 22 test pages.
- **AL_kurrent (39911)**, David's private PyLaia model of Feb 2022, trained on 55 pages of Lösch's letters to
  Eucken and Spiethoff. Its reported 0.20% CER is invalid (validation pages were also training pages). Scored only on
  the 16 Harvard and Heidenheim test pages in `data/test_unseen_by_al_kurrent.csv`, because the 6 Jena test pages
  (letters to Eucken) may be in its training set. All models are also reported on that 16-page subset.
- **Hyphens:** ground truth keeps line-end hyphens as written; scoring removes line-end hyphens from reference and
  prediction alike, because AL_kurrent was trained without them.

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
| `scripts/` | `tex2text.py` (step 2), `select_pages.py` (step 1) |

Counts (16 Dec 2026): 76 letters / 199 page images of Lösch's own hand have an edited text.
Test 22 pages (9 letters: Harvard 9, Jena 6, HDH 7 incl. drafts), pilot 67 pages, reserve 110.

## Step 3 — Titan II run (David's PC, PowerShell)

```powershell
cd C:\Users\bieri\OneDrive\Archives\10_Persons\Lösch\Heidenheim_StA-HDH\_catalogue\scripts
# TK_CLIENT_ID / TK_CLIENT_SECRET (or TK_USER / TK_PASS) must already be set in this session
python htr_transkribus.py --manifest ..\..\_derived\htr_gt\titan2_manifest.csv `
  --image-root C:\Users\bieri\OneDrive\Archives\10_Persons `
  --out ..\..\_derived\htr_gt\titan2 --model 579509 `
  --regions one --merge-dist 500 --language-model --prep
```
89 pages at the API rate of 0.5 credits = about 45 credits. Resumable: rerun the same command after an interruption.
PAGE XML coordinates are in the uploaded (prepped, rescaled) image space; align.py rescales via the PAGE imageWidth/imageHeight.

## Rebuild steps 1–2

```bash
python scripts/tex2text.py <path to loesch-metropolis> edition
python scripts/select_pages.py edition/letters.csv <loesch_hand_images.tsv> data/split.csv
```
`loesch_hand_images.tsv` is the photo inventory (path relative to `Archives\10_Persons`, tab, WxH); it lives in `Heidenheim_StA-HDH\_derived\htr_gt\`.

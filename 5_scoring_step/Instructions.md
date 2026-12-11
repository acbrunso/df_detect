# Step 5: Score the Images

This step runs every prepared test image through the three detectors (from `4_detection_step`) and saves each detector's raw score. Nothing is labeled real or AI yet. The cutoffs that turn scores into decisions are set later, at the baseline (round 0).

| Script | What it does |
|---|---|
| `score_images.py` | Scores the prepared images with all three detectors and saves the results |

**Before this step:** run `3_prepare_test_images`. This step reads `images\prepared`. What each score means is explained in `4_detection_step\Instructions.md`.

## Steps

1. **Open PowerShell in `df_detect`.** In File Explorer, go to `Thesis\Testing\df_detect`, click in the address bar, type `powershell` and press Enter.
2. **Try it with one fake and its own real photo.** Prepare the pair first, then score it:
   ```powershell
   .\ThesisData\venv\Scripts\python.exe .\3_prepare_test_images\prepare_images.py --limit 1
   ```
   ```powershell
   .\ThesisData\venv\Scripts\python.exe .\5_scoring_step\score_images.py --limit 1
   ```
   It takes about 15 seconds, mostly loading the detectors. `--limit 1` always picks `fake_00000` and the real photo its caption came from. Running it again scores nothing new, and says so.
3. **Check the result.** Open `images\metadata\detector_scores.csv`. For the fake, all three scores should point to AI: a lower `aeroblade_distance` than the real photo, a `corvi23_logit` above 0, and `stablesig_bits` of 41 or more. For the real photo they should point the other way. If not, stop and look into it before going on.
4. **Run it on everything** (after all images are prepared). Plug in the laptop first:
   ```powershell
   .\ThesisData\venv\Scripts\python.exe .\5_scoring_step\score_images.py
   ```
   It takes about **2 hours** for 10,000 images (about 0.75 seconds each, most of it AEROBLADE). If it stops, run the same command again; it skips images already scored.
5. **Check the last lines.** You should see 5,000 real and 5,000 fake scored, with the median of each score. The fakes' medians should point to AI and the real photos' medians should not. If the counts are short, run it again.

## The results file

Saved to `images\metadata\detector_scores.csv`, one row per image.

| Column | Meaning |
|---|---|
| `file` | Prepared file name |
| `kind` | `real` or `fake` |
| `trial` | Trial number, 1 to 10 |
| `generator` | `sd15` or `sd21base` for fakes, blank for real photos |
| `aeroblade_distance` | AEROBLADE rebuild error (lower = more likely AI) |
| `corvi23_logit` | Corvi23 score (above 0 = AI by the model's own cut) |
| `stablesig_bits` | Watermark bits matched, 0 to 48 |

## Where things go

| Item | Location | In GitHub? |
|---|---|---|
| Script and these instructions | `df_detect\5_scoring_step\` | Yes |
| Scores | `df_detect\images\metadata\detector_scores.csv` | Yes |

## Test run (Dec 10, 2026)

The pair `fake_00000` (SD 2.1 base) and its real photo `3fdbaf37813d143b` (trial 5) were prepared and scored with `--limit 1`. All three detectors called both images correctly:

| Image | `aeroblade_distance` | `corvi23_logit` | `stablesig_bits` |
|---|---|---|---|
| Real photo | 0.058 | -19.6 | 23 |
| Fake | 0.030 | 8.3 | 46 |

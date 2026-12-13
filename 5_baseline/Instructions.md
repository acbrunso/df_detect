# Step 5: The Baseline (Round 0)

This step sets each detector's cutoff, the line between "real" and "AI", and measures how accurate each detector is before any attack. It only reads the saved scores in `images\metadata\detector_scores.csv`. It does not run the detectors again, so it takes a few seconds.

| Script | What it does |
|---|---|
| `baseline.py` | Sets the three cutoffs, decides real or AI for every image, and measures each detector per trial |

**Before this step:** run `4_detection_step\score_images.py`.

## The cutoffs

| Detector | Calls an image AI when | How the cutoff was chosen |
|---|---|---|
| Stable Signature | `stablesig_bits` is 41 or more (of 48) | A real photo reaches 41 by chance about 3 times in 10 million |
| Corvi23 | `corvi23_logit` is above 0 | The model's own cut |
| AEROBLADE | `aeroblade_distance` is below the cutoff | Set on trial 1, below |

**AEROBLADE** has no published cutoff, so one is set from the data:
- **Trial 1 is the calibration trial.** The cutoff is placed so that 5 percent of trial 1's real photos fall below it: 25 of 500. Only real photos are used, never fakes.
- **The same cutoff is then used for all 10 trials.** It never changes after round 0.
- **Trial 1 stays in the results.** Its AEROBLADE false alarm rate is 5 percent by design, and that row is marked `calibration_trial = 1`. Its detection rate is a fair measure, because no fake was used to set the cutoff. The other nine trials give an independent check of the 5 percent rate.

**Placeholder:** the cutoff needs all 500 real photos of trial 1 scored. Until then, for example after a one-pair test, the script says it cannot calibrate yet. It then uses a **placeholder** cutoff only to show how the step works: the smallest real-photo distance available, so no real photo is flagged. Every output marks it as a placeholder. Do not use placeholder results.

## Steps

1. **Open PowerShell in `df_detect`.** In File Explorer, go to `Thesis\Testing\df_detect`, click in the address bar, type `powershell` and press Enter.
2. **Try it with one fake and its own real photo** (after scoring that pair with `--limit 1`):
   ```powershell
   .\ThesisData\venv\Scripts\python.exe .\5_baseline\baseline.py --limit 1
   ```
   It says the AEROBLADE cutoff is a placeholder. That is expected with one real photo.
3. **Run it on everything** (after all 10,000 images are scored):
   ```powershell
   .\ThesisData\venv\Scripts\python.exe .\5_baseline\baseline.py
   ```
4. **Check the printed summary.**
   - **No placeholder message.** If it says it cannot calibrate, some trial 1 real photos are not scored yet. Run the scoring step again.
   - **Each detector's accuracy is at least 70 percent** (`meets 70%: yes`). A detector below 70 percent does not meet the study's baseline rule. Do not go on to the attack until this is resolved.
   - **AEROBLADE's false alarm rate is close to 5 percent.**

## What it creates (in `images\metadata`)

**`baseline_cutoffs.json`**: each detector's rule, its cutoff value, how the cutoff was set, and whether it is a placeholder.

**`baseline_round0.csv`**: one row per trial and detector, plus an `all` row for all trials together.

| Column | Meaning |
|---|---|
| `trial` | Trial number, or `all` |
| `detector` | AEROBLADE, Corvi23 or Stable Signature |
| `n_real`, `n_fake` | Images counted |
| `detection_rate` | Share of fakes called AI (true positive rate) |
| `false_alarm_rate` | Share of real photos called AI (false positive rate) |
| `accuracy` | Share of all images called correctly |
| `meets_70` | 1 if accuracy is at least 70 percent |
| `calibration_trial` | 1 for AEROBLADE in trial 1, where its cutoff was set |
| `placeholder_cutoff` | 1 if the cutoff is a placeholder |

**`baseline_flags.csv`**: one row per image, with `aeroblade_flag`, `corvi23_flag` and `stablesig_flag`, each 1 if that detector calls the image AI at round 0. The attack starts from the fakes each detector catches here.

## Where things go

| Item | Location | In GitHub? |
|---|---|---|
| Script and these instructions | `df_detect\5_baseline\` | Yes |
| Cutoffs and round 0 results | `df_detect\images\metadata\` | Yes |

## Test run (Dec 10, 2026)

**One pair** (`fake_00000` and its real photo, `--limit 1`):
- AEROBLADE used a placeholder cutoff (0.058), as expected.
- All three detectors called both images correctly.

**Made-up scores for all 10,000 images** (to check the 5 percent rule): the AEROBLADE cutoff flagged exactly 5.0 percent of trial 1's real photos. The other trials ranged around 5 percent.

## Running chosen fakes

To run only particular fakes instead of the first ones, name them with `--fakes` (comma-separated, no spaces). Each fake's own real photo is included where the step uses real photos. For example:
```powershell
.\ThesisData\venv\Scripts\python.exe .\5_baseline\baseline.py --fakes fake_03349,fake_03949
```
Use the same list in every step, in order. A fake that has not been made yet is skipped.

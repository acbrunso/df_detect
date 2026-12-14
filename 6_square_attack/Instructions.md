# Step 6: The Square Attack

This step attacks each detector, round by round, and records how its accuracy falls. The attacker changes each fake slightly and sees only the detector's score, never its inner workings. A **successful evasion** is a fake that the detector called AI at round 0 and that, after the attack, the detector calls real. The fake is still AI-made, so the detector is now wrong.

| Script | What it does |
|---|---|
| `square_attack.py` | Runs the attack against each detector, trial by trial, and saves the results after every round |

**Before this step:** run `5_baseline\baseline.py`. The attack uses its cutoffs and its round 0 calls (`baseline_flags.csv`). It also uses the detectors in `4_detection_step`.

## The settings

The settings are the same for all three detectors:

| Setting | Value |
|---|---|
| Attack | Linf Square Attack (Andriushchenko et al., ECCV 2020), ported from the authors' code in `ThesisData\code\square-attack` (BSD-3 license) |
| Access | Scores only |
| Largest change per pixel | 8/255 |
| Image quality limit | SSIM at least 0.95 compared with the original fake |
| One round | 100 tries per fake |
| Rounds | Up to 10, so at most 1,000 tries per fake |
| Square size | Starts at 5 percent of the image (`p_init` 0.05, the authors' ImageNet value) and shrinks on the authors' schedule, scaled to 1,000 tries |
| Early stop | A detector's trial ends once its accuracy falls below 50 percent (chance). Each fake is attacked on its own, and the early stop is applied when the results are summarized |

**Which fakes are attacked:** only the fakes a detector caught at round 0. Fakes it already missed count as missed from the start. Real photos are never changed, so each detector's false alarm rate stays at its round 0 value.

**What the attack pushes on.** The attack tries to lower each detector's margin. Above 0 means the fake is still caught, and 0 or below is a successful evasion.

| Detector | Margin | In plain terms |
|---|---|---|
| AEROBLADE | cutoff minus `aeroblade_distance` | Make the image harder for the autoencoder to rebuild |
| Corvi23 | `corvi23_logit` | Lower the classifier's AI score below 0 |
| Stable Signature | `stablesig_bits` minus 40.5 | Break watermark bits until 40 or fewer of 48 match |

**How one try works.**
- Each try changes one random square of the image to plus or minus 8/255 in each color channel, as in the authors' code.
- The first try is the authors' usual start: thin vertical stripes over the whole image. If that start breaks the SSIM limit for an image, that image starts from the original instead.
- A try that would break the SSIM limit is rejected without asking the detector. It still counts as one of the round's 100 tries.
- A change is kept if the margin goes down or stays the same. Keeping ties lets the attack move across stretches where the watermark's whole-bit score does not change. For the other two detectors, ties practically never happen.

**Accuracy each round:** the average of the detection rate and the share of real photos called real. With 500 real photos and 500 fakes, this equals plain accuracy.

## Steps

1. **Open PowerShell in `df_detect`.** In File Explorer, go to `Thesis\Testing\df_detect`, click in the address bar, type `powershell` and press Enter.
2. **Try it with one fake** (after running the earlier steps with `--limit 1`):
   ```powershell
   .\ThesisData\venv\Scripts\python.exe .\6_square_attack\square_attack.py --limit 1
   ```
   - It attacks `fake_00000` with all three detectors in turn, and takes about 12 minutes.
   - If the baseline used a placeholder cutoff, it says so; that is expected with one pair.
   - A fake that has already been attacked is skipped, so earlier results are kept.
3. **Check the result.** It prints one line per round: the successful evasions so far, the fakes still caught, and the accuracy. The results files are described below.
4. **Run it on everything** (after the full baseline). Plug in the laptop and keep it from sleeping:
   ```powershell
   .\ThesisData\venv\Scripts\python.exe .\6_square_attack\square_attack.py
   ```
   - If it stops for any reason, run the same command again. Each fake continues after its last finished round.
   - To run one detector or one trial at a time, add `--detector aeroblade` (or `corvi23`, `stablesig`) and/or `--trial 1`.
   - To attack fewer fakes per trial, add `--per-trial 200`. This takes 100 per generator and saves time. Use the same number for every detector.
5. **Check the last lines.** Each detector shows how many fakes it attacked, skipped as already done, or skipped because they were missed at round 0. In `attack_rounds.csv`, every detector and trial should show `finished` 1. Each one ends with a successful evasion of every attacked fake, 10 rounds, or an early stop below 50 percent accuracy.

## Expected run time

These timings are from the one-image test. They come from one image and one test, and scoring many images at once has been measured only for AEROBLADE (0.57 seconds per image in groups of 8, barely faster than one at a time). Treat them as rough.

| Detector | Time per try | One round (100 tries) |
|---|---|---|
| AEROBLADE | about 0.6 seconds | about 60 seconds |
| Corvi23 | about 0.09 seconds | about 9 seconds |
| Stable Signature | about 0.03 seconds | about 3 seconds, less once most tries hit the SSIM limit |

**Worst case**, where every fake stays caught for all 1,000 tries:

| Detector | One trial (500 fakes) | 10 trials |
|---|---|---|
| AEROBLADE | about 83 hours | about 35 days |
| Corvi23 | about 12.5 hours | about 5 days |
| Stable Signature | about 4 hours | about 1.6 days |
| **All three** | about 100 hours | about **42 days** |

Fakes that become successful evasions drop out, so real runs will be shorter. `--per-trial 200` cuts the times above by 60 percent (about 17 days for everything). AEROBLADE is most of the time.

## What it creates

| Item | Location | In GitHub? |
|---|---|---|
| Script and these instructions | `df_detect\6_square_attack\` | Yes |
| Results per round | `images\metadata\attack_rounds.csv` | Yes |
| Results per fake | `images\metadata\attack_images.csv` | Yes |
| Successful evasions (PNG, lossless) | `images\adversarial\<detector>\evaded\` | No (synced by OneDrive) |
| Fakes still caught when the attack ended (PNG) | `images\adversarial\<detector>\caught\` | No (synced by OneDrive) |
| Saved progress and result of every fake (one file per fake and detector) | `images\attack_state\<detector>\` | No |

The attacked images are saved as PNG so the changes are kept exactly. Each keeps its original name (for example `fake_00000.png`), so it matches the results files and the original fake.
- **`evaded`** holds every successful evasion, saved at the moment the detector first called it real.
- **`caught`** holds fakes the detector still called AI when their attack ended (after 10 rounds or an early stop), saved as the attack left them, still within 8/255 and SSIM 0.95.
- Fakes a detector missed at round 0 are never attacked, so they are in neither folder.

The cross-detector check (H2) sends all of each detector's attacked images, from both `evaded` and `caught`, to the other two detectors. A breakdown on the `evaded` images alone is reported as exploratory.

**`attack_rounds.csv`**, one row per detector, trial and round (round 0 is the baseline):

| Column | Meaning |
|---|---|
| `detector`, `trial`, `round` | Which attack and round |
| `tries_per_image` | Tries used so far per fake (100 per round) |
| `fakes_caught` | Fakes the detector still calls AI |
| `successful_evasions` | Fakes caught at round 0 that it now calls real |
| `detection_rate` | Share of all the trial's fakes still called AI |
| `false_alarm_rate` | Share of real photos called AI (fixed at round 0) |
| `accuracy` | Average of detection rate and real photos called real |
| `fakes` | Fakes in the trial that have been through this step (caught or missed at round 0) |
| `stopped_early` | 1 if the trial ended early, below 50 percent accuracy |
| `finished` | 1 when every attacked fake in that detector's trial is done |

**`attack_images.csv`**, one row per attacked fake and detector:

| Column | Meaning |
|---|---|
| `detector`, `trial`, `fake` | Which attack and fake |
| `round_evaded` | Round of the successful evasion, blank if none |
| `tries_used` | Tries spent on this fake |
| `final_margin` | Margin at the end (0 or below = successful evasion) |
| `ssim` | SSIM of the final image against the original fake |
| `start_from_original` | 1 if the stripe start broke the SSIM limit |

## Test run (Dec 10, 2026)

`--limit 1` on `fake_00000`, with the placeholder AEROBLADE cutoff from the one-pair baseline:

| Detector | Score before | Score after | Result |
|---|---|---|---|
| Corvi23 | 8.32 | -0.001 | Successful evasion in round 6, try 502 |
| AEROBLADE | 0.030 | 0.041 (cutoff 0.058, placeholder) | Still caught after 1,000 tries |
| Stable Signature | 46 bits | 45 bits | Still caught after 1,000 tries |

- The final images stayed within 8/255 per pixel, with SSIM between 0.950 and 0.965.
- The stripe start broke the SSIM limit for this image, so all three attacks started from the original.
- Against Stable Signature, the SSIM limit rejected most tries in the last rounds. At 8/255, the SSIM limit is tighter than the pixel limit.
- Images: `corvi23\evaded\fake_00000.png`, `aeroblade\caught\fake_00000.png` and `stablesig\caught\fake_00000.png`. A side-by-side of the Corvi23 evasion is in `images\figures`.

## Adding fakes over time

Results build up: you can run a few fakes now and more later without losing anything.
- Each fake's attack is saved on its own, with its own random sequence, so its result is the same whether it is attacked alone or with others.
- Every run skips fakes already done, and rebuilds `attack_rounds.csv` and `attack_images.csv` from all fakes attacked so far, in every run.
- **One exception:** a detector's fakes are attacked again if its cutoff has changed since. Corvi23 and Stable Signature never change. The AEROBLADE cutoff is a placeholder until all 500 real photos of trial 1 are scored, and adding real photos can move it. After that it is fixed.
- Never delete `images\attack_state`: it holds the results.

## Running chosen fakes

To run only particular fakes instead of the first ones, name them with `--fakes` (comma-separated, no spaces). Each fake's own real photo is included where the step uses real photos. For example:
```powershell
.\ThesisData\venv\Scripts\python.exe .\6_square_attack\square_attack.py --fakes fake_03349,fake_03949
```
Use the same list in every step, in order. A fake that has not been made yet is skipped.

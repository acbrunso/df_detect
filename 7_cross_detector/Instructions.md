# Step 7: The Cross-Detector Check (H2)

This step tests H2: does an attack aimed at one detector also fool the other two? Each fake attacked against a detector (the **source**) is shown to the other two detectors (the **targets**). The check compares how they score it with how they scored the same fake before the attack.

| Script | What it does |
|---|---|
| `cross_detector.py` | Scores every attacked fake with the two other detectors, compares with the round 0 calls, and runs the McNemar tests |

**Before this step:** run `6_square_attack\square_attack.py`. This step reads its images and `attack_images.csv`, and the baseline's cutoffs and round 0 calls.

## What is tested

**Main H2 test: all attacked fakes.** For each source detector, every fake attacked against it is checked by each target: both the successful evasions (`images\adversarial\<source>\evaded`) and those the source still caught (`...\caught`).
- Each target uses its own round 0 cutoff, unchanged.
- **Detection rate before and after:** the share of these fakes the target calls AI, on the original fake and then on the attacked fake.
- **Accuracy drop:** the change in accuracy (average of the detection rate and the share of real photos called real). Real photos are not attacked, so the accuracy drop is half the drop in detection rate.
- **McNemar test:** each fake is a before-and-after pair for the target. The test compares fakes that switch from caught to missed with fakes that switch from missed to caught. An exact two-sided p-value is reported. A small p-value with more caught-to-missed switches means the attack carried over to that target.

**Exploratory breakdown: successful evasions only.** The same measures are computed on the fakes that were successful evasions against the source. This shows whether carry-over happens mainly when the attack worked on its own target. It is descriptive only and is not used to decide H2.

Each source and target pair is reported per trial and for all trials together. With three detectors there are six pairs, for example "attacked against Corvi23, checked by Stable Signature".

## Steps

1. **Open PowerShell in `df_detect`.** In File Explorer, go to `Thesis\Testing\df_detect`, click in the address bar, type `powershell` and press Enter.
2. **Try it with one fake** (after the attack has run with `--limit 1`):
   ```powershell
   .\ThesisData\venv\Scripts\python.exe .\7_cross_detector\cross_detector.py --limit 1
   ```
   - It checks the attacked versions of `fake_00000` with the other two detectors: 6 scores in all.
   - It takes under a minute, mostly loading the detectors.
   - If the baseline used a placeholder cutoff, it says so; that is expected with one pair.
3. **Check the printed summary.** One line per source and target pair shows the number of fakes, the detection rate before and after, the switches each way, and the McNemar p-value.
4. **Run it on everything** (after the full attack):
   ```powershell
   .\ThesisData\venv\Scripts\python.exe .\7_cross_detector\cross_detector.py
   ```
   - Each attacked fake is scored twice, once by each other detector. AEROBLADE takes about 0.6 seconds per image and the others are much faster. For example, 1,000 fakes attacked against each detector means about 1,000 AEROBLADE scores, or about 10 minutes.
   - If it stops, run it again. It skips scores already done.
   - Results build up: each run scores only attacked fakes it has not checked yet (or that were attacked again), and the summary always covers every fake attacked so far, with the current cutoffs.
5. **Rebuild the summary without the detectors** (for example after a change to the summary):
   ```powershell
   .\ThesisData\venv\Scripts\python.exe .\7_cross_detector\cross_detector.py --summary-only
   ```

## What it creates (in `images\metadata`)

**`cross_scores.csv`**, one row per source, target and attacked fake:

| Column | Meaning |
|---|---|
| `source` | Detector the attack was aimed at |
| `target` | Detector checking the attacked fake |
| `trial`, `fake` | Which trial and fake |
| `evaded_source` | 1 if the fake was a successful evasion against the source |
| `score_before`, `score_after` | Target's score on the original fake and on the attacked fake |
| `caught_before`, `caught_after` | 1 if the target calls it AI before and after |

**`cross_results.csv`**, the summary:

| Column | Meaning |
|---|---|
| `source`, `target` | The pair |
| `subset` | `all_attacked` (main H2 test) or `evaded_only` (exploratory) |
| `role` | `main H2 test` or `exploratory` |
| `trial` | Trial number, or `all` |
| `n_fakes` | Fakes in this group |
| `detection_rate_before`, `detection_rate_after` | Share called AI by the target |
| `accuracy_before`, `accuracy_after`, `accuracy_drop` | Target's accuracy, as above |
| `caught_to_missed` | Fakes the target caught before and missed after |
| `missed_to_caught` | Fakes the target missed before and caught after |
| `mcnemar_p` | Exact two-sided McNemar p-value |

## Where things go

| Item | Location | In GitHub? |
|---|---|---|
| Script and these instructions | `df_detect\7_cross_detector\` | Yes |
| Scores and results | `df_detect\images\metadata\` | Yes |

## Test (Dec 10, 2026)

The detector run has not been tested yet. Instead, the summary was checked on made-up results: 20 fakes with 7 caught-to-missed and 1 missed-to-caught switches. The counts, rates and exact McNemar p-value (0.070) came out as expected, and the breakdown kept only the successful evasions.

## Running chosen fakes

To run only particular fakes instead of the first ones, name them with `--fakes` (comma-separated, no spaces). Each fake's own real photo is included where the step uses real photos. For example:
```powershell
.\ThesisData\venv\Scripts\python.exe .\7_cross_detector\cross_detector.py --fakes fake_03349,fake_03949
```
Use the same list in every step, in order. A fake that has not been made yet is skipped.

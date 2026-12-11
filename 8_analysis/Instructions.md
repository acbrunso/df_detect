# Step 8: The Analysis

This step turns the results files and attacked images from the earlier steps into the Phase 1 findings: the half-life of each detector, its decay profile, its outcome, the tests of H1 and H2, and Tables 6 and 7 for Chapter 4. It only reads files the earlier steps saved. It runs no detectors and does not use the GPU, and it finishes in seconds.

**Before this step:** run `5_baseline`, `6_square_attack` and `7_cross_detector`. The analysis reads these files in `images\metadata`: `attack_rounds.csv`, `baseline_round0.csv` and `cross_results.csv`.

## The six parts

Each part has its own folder with a script and its own Instructions.md. Run them in this order, because part 5 uses the results of parts 1, 3 and 4. Part 6 only draws figures and can run at any time after the attack.

| Folder | What it does | Chapter 3 |
|---|---|---|
| `1_half_life` | Detection half-life for each detector and trial, the rounds to 90, 80, 70 and 60 percent and to chance, and the log-rank test of H1 | Main measure; figure 6; log-rank test |
| `2_decay_profiles` | Charts of accuracy by round, and of recall and specificity by round | Figures 3 and 6 |
| `3_outcomes` | Which of the three outcomes each detector and trial ended in | Figure 7 |
| `4_h2_cross_detector` | The six McNemar tests of H2, adjusted together with the Holm method, and a heatmap of the cross-detector accuracy loss | McNemar test; Table 7 as a picture |
| `5_tables` | Tables 6 and 7, and one summary file with every number and test result | Tables 6 and 7 |
| `6_image_strips` | Example figures: the original fake, the same fake after its successful evasion, and the brightened difference | Shows the image quality limit (SSIM) at work |

`common.py` holds the pieces the parts share (file locations, the detector types, and how a crossing round is read). It is not run on its own.

## Steps

1. **Open PowerShell in `df_detect`.** In File Explorer, go to `Thesis\Testing\df_detect`, click in the address bar, type `powershell` and press Enter.
2. **Run all six parts in order:**
   ```powershell
   .\ThesisData\venv\Scripts\python.exe .\8_analysis\run_all.py
   ```
   Each part prints what it saved and a short summary. To run one part on its own, see its Instructions.md.
3. **Check the results.** Open `8_analysis\results\5_tables\summary.md` for every number and test result in one place. Each part's own results are in its folder under `8_analysis\results`.

**With the one-pair test,** the analysis runs and fills every table, but the numbers only show the mechanics: there is one trial, two images and a placeholder cutoff.

**To try it on other files** (for example, made-up results), every part takes `--meta <folder with the CSV files>` and `--out <folder for the results>`.

## What it creates

| Item | Location | In GitHub? |
|---|---|---|
| Scripts and instructions | `df_detect\8_analysis\` | Yes |
| Results tables (CSV and Markdown) and charts (PNG) | `df_detect\8_analysis\results\<part>\` | Yes, once the full run is final |

The charts are saved at print resolution (200 dpi) for Chapters 4 and 5.

## Rules used throughout

- **Accuracy** is the average of recall (fakes called AI) and specificity (real photos called real), as in the attack step. With 500 real photos and 500 fakes, this equals plain accuracy.
- **Reading between rounds.** A detector's accuracy is measured at the end of each round. The round at which it crosses a level is read along a straight line between the two rounds on either side. For example, 80 percent reached partway through round 3 is reported as 2.2 rounds, as in Chapter 3, figure 6.
- **Not reached.** A level a detector has not reached by its last round is reported as more than that round (for example `>10`). The log-rank test counts it as lasting at least that long.
- **Medians.** Each value in Tables 6 and 7 is the median across trials, with the range between trials in parentheses.
- **The 5 percent standard.** When a test makes several comparisons, the Holm method adjusts the p-values so the 5 percent standard holds for the set as a whole.

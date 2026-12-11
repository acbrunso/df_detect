# Analysis Part 5: Tables 6 and 7, and the Summary

This part fills in Tables 6 and 7 from Chapter 3 with the actual results. It also writes one summary file that lists every number and test result.

| Script | What it does |
|---|---|
| `make_tables.py` | Builds Tables 6 and 7 and the summary from the results of parts 1, 3 and 4 |

**Before this part:** run parts 1, 3 and 4. Table 7 also needs `images\metadata\cross_results.csv` from `7_cross_detector`. If that file is missing, Table 6 is still made and the summary notes that Table 7 is not.

## How the tables are filled

**Each value** is the median across trials, with the range between trials in parentheses, for example `4.6 (3.9 to 6.1)`. A value that is the same in every trial is shown alone.

**Table 6, Phase 1 results by detector type:**
- **Baseline accuracy:** accuracy at round 0, in percent.
- **Half-life, and rounds to 90, 80, 70 and 60 percent and to chance:** from part 1.
  - A dash marks a level above the detector's starting accuracy.
  - `>10` means not reached by the last round. If more than half the trials did not reach a level, the median is shown as `>10`.
- **Ending condition:** how many trials ended in each outcome from part 3, for example `Half-life reached 1; Defeated 9 (of 10 trials)`.

**Table 7, cross-detector accuracy loss between detector types (H2):**
- **Each cell:** the loss in a target's accuracy, in percentage points, on fakes attacked against the source, using all attacked fakes, per trial.
- **Same type:** the diagonal compares a type with itself, so it is not tested.
- **`*`** marks a pair where the McNemar test from part 4 (Holm-adjusted) shows the attack carried over.

## Steps

1. Open PowerShell in `df_detect` (in File Explorer, type `powershell` in the address bar and press Enter).
2. Run:
   ```powershell
   .\ThesisData\venv\Scripts\python.exe .\8_analysis\5_tables\make_tables.py
   ```
3. Check the two tables printed on screen, then open `summary.md`.

## What it creates (in `8_analysis\results\5_tables`)

| File | What it is |
|---|---|
| `table6.csv`, `table6.md` | Table 6, as a spreadsheet and as a text table ready to copy into Chapter 4 |
| `table7.csv`, `table7.md` | Table 7, the same way |
| `summary.md` | Tables 6 and 7, the H1 log-rank results, the outcome of every trial, and the H2 McNemar results in one file |

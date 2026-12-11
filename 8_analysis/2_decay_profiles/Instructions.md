# Analysis Part 2: Decay Profiles

This part charts how each detector declines over the rounds. The charts show whether a detector declines gradually or collapses suddenly (Chapter 3, figure 6). They also show whether it fails by missing fakes or by flagging real photos (figure 3).

| Script | What it does |
|---|---|
| `decay_profiles.py` | Summarizes accuracy, recall and specificity by round across trials and draws two charts |

**Before this part:** run `6_square_attack`. This part reads `images\metadata\attack_rounds.csv`.

## What it shows

- **Accuracy by round:** one panel per detector.
  - The thick line is the median across trials.
  - The shaded band is the range between trials.
  - The thin grey lines are the single trials.
  - The dashed line is chance (50 percent).
- **Recall and specificity by round:** one panel per detector, again with the median line and the range band.
  - **Recall** is the share of fakes the detector calls AI. It falls as the attack produces more successful evasions.
  - **Specificity** is the share of real photos it calls real. Real photos are not attacked, so specificity stays at its round 0 value.
- **A trial that ended early** keeps its final values for the later rounds. It ended early because its accuracy fell below chance, or because every attacked fake became a successful evasion. Either way, the detector stays where the attack left it.

## Steps

1. Open PowerShell in `df_detect` (in File Explorer, type `powershell` in the address bar and press Enter).
2. Run:
   ```powershell
   .\ThesisData\venv\Scripts\python.exe .\8_analysis\2_decay_profiles\decay_profiles.py
   ```
3. Open the two PNG files and check that each detector has a panel and the lines run from round 0 to round 10.

## What it creates (in `8_analysis\results\2_decay_profiles`)

| File | What it is |
|---|---|
| `decay_profile_accuracy.png` | Accuracy by round, for Chapter 4 (figure 6 with real data) |
| `recall_specificity.png` | Recall and specificity by round (figure 3 measures) |
| `decay_by_round.csv` | One row per detector and round: median, lowest and highest accuracy, recall and specificity across trials (`*_median`, `*_low`, `*_high`), and the number of trials |

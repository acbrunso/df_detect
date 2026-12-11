# Analysis Part 4: The McNemar Tests of H2

This part decides H2: does an attack aimed at one detector type also fool the other types? It takes the McNemar tests from `7_cross_detector` and adjusts them together with the Holm method.

| Script | What it does |
|---|---|
| `h2_mcnemar.py` | Applies the Holm adjustment across the six source and target pairs, marks where the attack carried over, and draws the H2 heatmap |

**Before this part:** run `7_cross_detector`. This part reads `images\metadata\cross_results.csv`.

## What it tests

- **The main H2 test** uses all trials together, for all fakes attacked against each source detector: both the successful evasions and those the source still caught.
  - There are six pairs, such as "attacked against Corvi23, checked by Stable Signature".
  - Each pair has a McNemar test comparing fakes that switched from caught to missed with fakes that switched from missed to caught.
- **The Holm adjustment** keeps the 5 percent standard across all six tests together. The smallest p-value is multiplied by 6, the next by 5, and so on, and testing stops at the first one that is not significant.
- **The attack carried over** to a target when its Holm-adjusted p-value is below 0.05 and more fakes switched from caught to missed than the other way.
- **The breakdown on successful evasions only** is adjusted the same way and reported alongside. It is exploratory and is not used to decide H2.

## The H2 heatmap

`h2_heatmap.png` is the one picture of H2. It is a 3 by 3 grid:
- **Rows** are the detector the attack was aimed at (the source). **Columns** are the detector checking the attacked fakes (the target).
- **Each cell** shows the target's accuracy loss in percentage points, the median across trials, with the range between trials below it. These are the same numbers as Table 7.
- **Color:** red means the target lost accuracy, and the darker the red, the bigger the loss. Blue would mean it gained accuracy. White is no change.
- **The diagonal** is grey and marked "Same detector", because a detector is not checked against its own attack.
- **`*`** marks a pair where the attack carried over (McNemar test, Holm-adjusted, as above).

## Steps

1. Open PowerShell in `df_detect` (in File Explorer, type `powershell` in the address bar and press Enter).
2. Run:
   ```powershell
   .\ThesisData\venv\Scripts\python.exe .\8_analysis\4_h2_cross_detector\h2_mcnemar.py
   ```
3. Check the printed lines: one per pair, with the accuracy loss, the switches each way, the Holm-adjusted p-value, and "(carried over)" where it applies. Then open `h2_heatmap.png`.

## What it creates (in `8_analysis\results\4_h2_cross_detector`)

**`h2_heatmap.png`**: the H2 heatmap described above, at print resolution (200 dpi).

**`h2_mcnemar_holm.csv`**, one row per pair and subset:

| Column | Meaning |
|---|---|
| `source`, `target` | The detector attacked, and the detector checking the attacked fakes |
| `subset`, `role` | `all_attacked` (main H2 test) or `evaded_only` (exploratory) |
| `n_fakes` | Attacked fakes in this group |
| `accuracy_drop_points` | The target's loss in accuracy, in percentage points |
| `caught_to_missed`, `missed_to_caught` | Fakes that switched each way |
| `mcnemar_p` | Exact McNemar p-value before adjustment |
| `p_holm` | Holm-adjusted p-value |
| `attack_carried_over` | 1 if the attack carried over (main test only) |
| `exploratory_flag` | The same rule applied to the exploratory breakdown |

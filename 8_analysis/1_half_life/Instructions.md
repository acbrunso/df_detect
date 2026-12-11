# Analysis Part 1: Detection Half-Life and the Log-Rank Test (H1)

This part measures how many rounds of adversarial adaptation each detector lasts. It then tests H1: does detection half-life differ by detector type?

| Script | What it does |
|---|---|
| `half_life.py` | Finds the half-life and the rounds to each accuracy level for every detector and trial, then runs the log-rank test |

**Before this part:** run `6_square_attack`. This part reads `images\metadata\attack_rounds.csv`.

## What it measures

- **Detection half-life:** the number of rounds it takes for a detector's accuracy to fall halfway from its starting accuracy to chance (50 percent).
  - The halfway point is 50 percent plus half the starting margin over chance. A detector that starts at 90 percent has a halfway point of 70 percent.
  - The crossing round is read along a straight line between the rounds on either side, so a half-life can be a fraction such as 4.6 rounds.
  - A detector still above its halfway point at its last round has not reached its half-life. It is recorded as lasting more than that round (for example `>10`).
- **Rounds to 90, 80, 70 and 60 percent, and to chance:** read the same way. These give the decay profile in Table 6. A level above the detector's starting accuracy is left blank and shown as a dash in Table 6.
- **Log-rank test (H1):**
  - Compares how many rounds each detector type lasts before reaching its half-life, across all trials.
  - A trial that never reaches its half-life counts as lasting at least as long as its last round.
  - A p-value below 0.05 means the half-life differs by detector type, so the null hypothesis is rejected.
  - As a follow-up, each pair of types is also compared, with the Holm adjustment across the three pairs.

## Steps

1. Open PowerShell in `df_detect` (in File Explorer, type `powershell` in the address bar and press Enter).
2. Run:
   ```powershell
   .\ThesisData\venv\Scripts\python.exe .\8_analysis\1_half_life\half_life.py
   ```
3. Check the printed lines: one per detector and trial, with its starting accuracy and half-life, then the log-rank p-value.

## What it creates (in `8_analysis\results\1_half_life`)

**`half_life.csv`**, one row per detector and trial:

| Column | Meaning |
|---|---|
| `detector`, `detector_type`, `trial` | Which detector and trial |
| `start_accuracy` | Accuracy at round 0 |
| `halfway_accuracy` | The halfway point between starting accuracy and chance |
| `last_round`, `last_accuracy` | The last round tested and the accuracy there |
| `half_life` | Rounds to the halfway point (or the last round, if not reached) |
| `half_life_reached` | 1 if reached, 0 if not |
| `rounds_to_90` ... `rounds_to_60`, `rounds_to_chance` | Rounds to each level (blank if the detector started below it) |
| `reached_90` ... `reached_chance` | 1 if that level was reached |

**`h1_logrank.csv`:** the first row is the H1 test across all three types. The next three rows are the follow-up pairs, with Holm-adjusted p-values (`p_holm`). `differs_at_5_percent` is 1 when the difference meets the 5 percent standard.

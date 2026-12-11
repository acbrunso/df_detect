# Analysis Part 3: Success or Failure

This part places each detector and trial in one of the three outcomes in Chapter 3, figure 7. The outcome is set by the detector's accuracy at the last round tested.

| Script | What it does |
|---|---|
| `outcomes.py` | Decides the outcome of every detector and trial and counts them |

**Before this part:** run `5_baseline` and `6_square_attack`. This part reads `images\metadata\attack_rounds.csv` and `baseline_round0.csv`.

## The three outcomes

| Outcome | Rule |
|---|---|
| **Held up** (success) | Accuracy at the last round is still above the halfway point. The half-life lies beyond the rounds tested. |
| **Half-life reached** | Accuracy fell to or below the halfway point and is still above chance. |
| **Defeated** (failure) | Accuracy is no better than guessing. The half-life is still reported, since the detector passed it on the way down. |

**How "no better than guessing" is decided:**
- Count the test images the detector classified correctly at the last round (its accuracy times the number of images in the trial).
- Run an exact one-sided binomial test of that count against 50 percent.
- If the test does not show the count is above 50 percent at the 5 percent level, the detector is defeated.
- With 1,000 images, this means a last-round accuracy of about 52.6 percent or lower.

**The commander's minimum** in figure 7 is not set here. A staff reads it from the decay profile (part 2) for whatever minimum the commander sets.

## Steps

1. Open PowerShell in `df_detect` (in File Explorer, type `powershell` in the address bar and press Enter).
2. Run:
   ```powershell
   .\ThesisData\venv\Scripts\python.exe .\8_analysis\3_outcomes\outcomes.py
   ```
3. Check the printed lines: for each detector, how many trials ended in each outcome.

## What it creates (in `8_analysis\results\3_outcomes`)

**`outcomes.csv`**, one row per detector and trial:

| Column | Meaning |
|---|---|
| `detector`, `detector_type`, `trial` | Which detector and trial |
| `images` | Test images in the trial (real plus fake) |
| `start_accuracy`, `halfway_accuracy` | Accuracy at round 0 and the halfway point |
| `last_round`, `last_accuracy` | The last round tested and the accuracy there |
| `p_above_chance` | One-sided binomial p-value that the last-round accuracy is above 50 percent |
| `outcome` | Held up, Half-life reached, or Defeated |

**`outcome_counts.csv`:** for each detector, the number of trials in each outcome.

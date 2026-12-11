"""Analysis step 3: success or failure (Chapter 3, figure 7).

Each detector and trial ends in one of three outcomes, set by its accuracy at the last
round tested:
    Held up             accuracy is still above the halfway point
    Half-life reached   accuracy fell to or below the halfway point and is still above chance
    Defeated            accuracy is no better than guessing
"No better than guessing" is decided with an exact one-sided binomial test: the number of
test images classified correctly at the last round (accuracy x images in the trial)
against 50 percent. If that count is not above 50 percent at the 5 percent level, the
detector is defeated.

Reads images/metadata/attack_rounds.csv and baseline_round0.csv. Writes to
8_analysis/results/3_outcomes:
    outcomes.csv          one row per detector and trial
    outcome_counts.csv    how many trials of each detector ended in each outcome
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import args, load_rounds, trial_sizes, write_csv, halfway, DETECTORS, ALPHA

OUTCOMES = ("Held up", "Half-life reached", "Defeated")


def above_chance_p(acc, n):
    from scipy.stats import binomtest
    k = round(acc * n)
    return float(binomtest(k, n, 0.5, alternative="greater").pvalue)


def outcome(a0, a_last, n):
    p = above_chance_p(a_last, n)
    if a_last > halfway(a0):
        return "Held up", p
    if p < ALPHA:
        return "Half-life reached", p
    return "Defeated", p


def main():
    a = args("Success or failure of each detector (figure 7)")
    rounds, sizes = load_rounds(a.meta), trial_sizes(a.meta)
    rows = []
    for (det, trial), s in sorted(rounds.items()):
        n = sizes[(det, trial)]
        o, p = outcome(s[0]["accuracy"], s[-1]["accuracy"], n)
        rows.append({"detector": det, "detector_type": DETECTORS[det][1], "trial": trial,
                     "images": n, "start_accuracy": round(s[0]["accuracy"], 4),
                     "halfway_accuracy": round(halfway(s[0]["accuracy"]), 4),
                     "last_round": s[-1]["round"], "last_accuracy": round(s[-1]["accuracy"], 4),
                     "p_above_chance": round(p, 6), "outcome": o})
    out = a.out / "3_outcomes"
    write_csv(out / "outcomes.csv", rows)
    counts = []
    for det in DETECTORS:
        mine = [r for r in rows if r["detector"] == det]
        if mine:
            counts.append({"detector": det, "detector_type": DETECTORS[det][1], "trials": len(mine),
                           **{o: sum(r["outcome"] == o for r in mine) for o in OUTCOMES}})
    write_csv(out / "outcome_counts.csv", counts)
    print(f"saved outcomes.csv and outcome_counts.csv in {out}")
    for c in counts:
        print(f"  {DETECTORS[c['detector']][0]:<17} " + ", ".join(f"{o} {c[o]}" for o in OUTCOMES)
              + f" (of {c['trials']} trials)")


if __name__ == "__main__":
    main()

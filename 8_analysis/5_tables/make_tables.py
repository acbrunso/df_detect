"""Analysis step 5: Tables 6 and 7 for Chapter 4, and one summary file.

Run steps 1, 3 and 4 first. Each Phase 1 value is the median across trials, with the range
between trials in parentheses (Chapter 3).
    Table 6  per detector type: baseline accuracy, half-life, rounds to 90, 80, 70 and 60
             percent, rounds to chance, and the ending condition (figure 7)
    Table 7  cross-detector accuracy loss in points, source type by target type (H2)
Rules for Table 6:
    - A dash marks a level above a detector's starting accuracy.
    - A level not reached by the last round counts as more than that round (">10"). If it
      decides the median, the median is shown as ">10".
    - The ending condition lists how many trials ended in each outcome.
Table 7 marks with * each pair where the McNemar test (Holm-adjusted) shows the attack
carried over.

Writes to 8_analysis/results/5_tables: table6.csv, table6.md, table7.csv, table7.md, summary.md
"""
import math, sys
from pathlib import Path
from statistics import median
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import args, read_csv, write_csv, DETECTORS, LEVELS, ROUNDS


def show(v):
    if v == math.inf:
        return f">{ROUNDS}"
    return f"{v:.1f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)


def med_range(values):
    """'median (low-high)' with inf for not reached. Empty list: dash."""
    if not values:
        return "-"
    m = median(values)
    lo, hi = min(values), max(values)
    if len(values) == 1 or lo == hi:
        return show(m)
    return f"{show(m)} ({show(lo)} to {show(hi)})"


def col(rows, value, reached):
    vals = []
    for r in rows:
        if r[value] == "":
            continue
        vals.append(float(r[value]) if r[reached] == "1" else math.inf)
    return med_range(vals)


def md_table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    return "\n".join(lines)


def table6(res):
    hl = read_csv(res / "1_half_life" / "half_life.csv")
    oc = read_csv(res / "3_outcomes" / "outcome_counts.csv")
    header = ["Detector type", "Baseline accuracy (%)", "Half-life (rounds)"] + \
             [f"Rounds to {int(l * 100)}%" for l in LEVELS] + ["Rounds to chance", "Ending condition"]
    rows = []
    for det, (name, typ) in DETECTORS.items():
        mine = [r for r in hl if r["detector"] == det]
        if not mine:
            rows.append([f"{typ} ({name})"] + ["no data"] * (len(header) - 1))
            continue
        base = med_range([round(float(r["start_accuracy"]) * 100, 1) for r in mine])
        c = next((x for x in oc if x["detector"] == det), None)
        ending = "; ".join(f"{o} {c[o]}" for o in ("Held up", "Half-life reached", "Defeated") if c and c[o] != "0")
        rows.append([f"{typ} ({name})", base, col(mine, "half_life", "half_life_reached")] +
                    [col(mine, f"rounds_to_{int(l * 100)}", f"reached_{int(l * 100)}") for l in LEVELS] +
                    [col(mine, "rounds_to_chance", "reached_chance"), f"{ending} (of {len(mine)} trials)"])
    return header, rows


def table7(meta, res):
    p = meta / "cross_results.csv"
    if not p.exists():
        return None, None
    cr = [r for r in read_csv(p) if r["subset"] == "all_attacked" and r["trial"] != "all"]
    h = res / "4_h2_cross_detector" / "h2_mcnemar_holm.csv"
    carried = {(r["source"], r["target"]) for r in read_csv(h)
               if r["subset"] == "all_attacked" and r["attack_carried_over"] == "1"} if h.exists() else set()
    header = ["Source type (images adapted against)"] + \
             [f"Cross-detector accuracy loss on {typ.lower()} (points)" for _, typ in DETECTORS.values()]
    rows = []
    for s, (sname, styp) in DETECTORS.items():
        row = [f"{styp} ({sname})"]
        for t in DETECTORS:
            if s == t:
                row.append("Same type")
                continue
            v = [round(float(r["accuracy_drop"]) * 100, 1) for r in cr if r["source"] == s and r["target"] == t]
            row.append(med_range(v) + (" *" if (s, t) in carried else ""))
        rows.append(row)
    return header, rows


def main():
    a = args("Tables 6 and 7 and the summary")
    res, out = a.out, a.out / "5_tables"
    need = [res / "1_half_life" / "half_life.csv", res / "3_outcomes" / "outcome_counts.csv"]
    if any(not p.exists() for p in need):
        print("Run analysis steps 1 and 3 first (and 4 for Table 7).")
        return
    h6, r6 = table6(res)
    write_csv(out / "table6.csv", [dict(zip(h6, r)) for r in r6], h6)
    t6 = md_table(h6, r6)
    (out / "table6.md").write_text("Table 6. Phase 1 Results by Detector Type\n\n" + t6 +
                                   "\n\nMedian across trials (range between trials). '-' marks a level above the "
                                   f"starting accuracy; '>{ROUNDS}' means not reached by the last round.\n",
                                   encoding="utf-8")
    h7, r7 = table7(a.meta, res)
    parts = ["# Phase 1 results summary", "", "## Table 6", "", t6, ""]
    if h7:
        write_csv(out / "table7.csv", [dict(zip(h7, r)) for r in r7], h7)
        t7 = md_table(h7, r7)
        (out / "table7.md").write_text("Table 7. Cross-Detector Accuracy Loss Between Detector Types\n\n" + t7 +
                                       "\n\nMedian across trials (range between trials), all attacked fakes. "
                                       "* the McNemar test (Holm-adjusted) shows the attack carried over.\n",
                                       encoding="utf-8")
        parts += ["## Table 7", "", t7, "", "* McNemar test (Holm-adjusted) shows the attack carried over.", ""]
    else:
        parts += ["## Table 7", "", "Not made yet: run 7_cross_detector and analysis step 4.", ""]
    for title, f in (("H1: log-rank test", res / "1_half_life" / "h1_logrank.csv"),
                     ("Outcomes by trial", res / "3_outcomes" / "outcomes.csv"),
                     ("H2: McNemar tests (Holm-adjusted)", res / "4_h2_cross_detector" / "h2_mcnemar_holm.csv")):
        if f.exists():
            rows = read_csv(f)
            parts += [f"## {title}", "", md_table(list(rows[0]), [list(r.values()) for r in rows]), ""]
    (out / "summary.md").write_text("\n".join(parts), encoding="utf-8")
    print(f"saved table6, table7 and summary.md in {out}\n")
    print(t6)
    if h7:
        print("\n" + t7)


if __name__ == "__main__":
    main()

"""Analysis step 1: detection half-life and the log-rank test (H1).

Reads images/metadata/attack_rounds.csv. Writes to 8_analysis/results/1_half_life:
    half_life.csv   one row per detector and trial: starting accuracy, halfway point,
                    half-life, rounds to 90, 80, 70, 60 percent and to chance
    h1_logrank.csv  the log-rank test across the three detector types, then each pair
                    of types with the Holm adjustment
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import (args, load_rounds, write_csv, halfway, rounds_to, DETECTORS, LEVELS,
                    CHANCE, ALPHA)


def half_life_rows(rounds):
    rows = []
    for (det, trial), s in sorted(rounds.items()):
        a0 = s[0]["accuracy"]
        row = {"detector": det, "detector_type": DETECTORS[det][1], "trial": trial,
               "start_accuracy": round(a0, 4), "halfway_accuracy": round(halfway(a0), 4),
               "last_round": s[-1]["round"], "last_accuracy": round(s[-1]["accuracy"], 4)}
        if a0 <= CHANCE:
            row.update(half_life="", half_life_reached="", note="starts at or below chance")
        else:
            hl, ok = rounds_to(s, halfway(a0))
            row.update(half_life=hl, half_life_reached=int(ok), note="")
        for lv in LEVELS + (CHANCE,):
            v, ok = rounds_to(s, lv)
            tag = "chance" if lv == CHANCE else f"{int(lv * 100)}"
            row[f"rounds_to_{tag}"] = "" if v is None else v
            row[f"reached_{tag}"] = "" if v is None else int(ok)
        rows.append(row)
    return rows


def logrank(rows):
    from lifelines.statistics import multivariate_logrank_test, logrank_test
    from statsmodels.stats.multitest import multipletests
    use = [r for r in rows if r["half_life"] != ""]
    out = []
    dets = sorted({r["detector"] for r in use})
    if len(dets) < 2:
        return [{"comparison": "all three types", "note": "needs at least two detectors"}]
    t = [float(r["half_life"]) for r in use]
    e = [int(r["half_life_reached"]) for r in use]
    g = [r["detector"] for r in use]
    if sum(e) == 0:
        res = None
    else:
        res = multivariate_logrank_test(t, g, e)
    out.append({"comparison": "all three types (H1)", "trials": len(use), "half_lives_reached": sum(e),
                "test_statistic": "" if res is None else round(float(res.test_statistic), 4),
                "p_value": 1.0 if res is None else round(float(res.p_value), 6),
                "p_holm": "", "differs_at_5_percent": "" if res is None else int(res.p_value < ALPHA),
                "note": "no detector reached its half-life" if res is None else ""})
    pairs = []
    for i, a in enumerate(dets):
        for b in dets[i + 1:]:
            ta = [(x, y) for x, y, z in zip(t, e, g) if z == a]
            tb = [(x, y) for x, y, z in zip(t, e, g) if z == b]
            if sum(y for _, y in ta + tb) == 0:
                p, stat = 1.0, ""
            else:
                r2 = logrank_test([x for x, _ in ta], [x for x, _ in tb], [y for _, y in ta], [y for _, y in tb])
                p, stat = float(r2.p_value), round(float(r2.test_statistic), 4)
            pairs.append([f"{DETECTORS[a][0]} vs {DETECTORS[b][0]}", len(ta) + len(tb),
                          sum(y for _, y in ta + tb), stat, p])
    adj = multipletests([p[4] for p in pairs], method="holm")[1]
    for p, h in zip(pairs, adj):
        out.append({"comparison": p[0], "trials": p[1], "half_lives_reached": p[2], "test_statistic": p[3],
                    "p_value": round(p[4], 6), "p_holm": round(float(h), 6),
                    "differs_at_5_percent": int(h < ALPHA), "note": "follow-up pair (Holm-adjusted)"})
    return out


def main():
    a = args("Detection half-life and the log-rank test (H1)")
    rows = half_life_rows(load_rounds(a.meta))
    out = a.out / "1_half_life"
    write_csv(out / "half_life.csv", rows)
    lr = logrank(rows)
    write_csv(out / "h1_logrank.csv", lr)
    print(f"saved half_life.csv and h1_logrank.csv in {out}")
    for r in rows:
        hl = r["half_life"] if r["half_life_reached"] == 1 else f">{r['last_round']} (not reached)"
        print(f"  {DETECTORS[r['detector']][0]:<17} trial {r['trial']:>2}: start {r['start_accuracy']:.1%}, "
              f"half-life {hl} rounds")
    m = lr[0]
    print(f"log-rank test across the three types (H1): p = {m.get('p_value', 1):.3g}"
          + (" (differs at the 5 percent level)" if m.get("differs_at_5_percent") == 1 else ""))


if __name__ == "__main__":
    main()

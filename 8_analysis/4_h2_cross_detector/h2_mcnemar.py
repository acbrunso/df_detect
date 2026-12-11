"""Analysis step 4: the McNemar tests for H2, with the Holm adjustment.

Reads images/metadata/cross_results.csv (from 7_cross_detector). The main H2 test uses the
six source and target pairs over all trials, for all attacked fakes. Their McNemar p-values
are adjusted together with the Holm method, so the 5 percent standard holds across all six.
The breakdown on successful evasions only is copied alongside, marked exploratory, and is
not used to decide H2.

Writes to 8_analysis/results/4_h2_cross_detector:
    h2_mcnemar_holm.csv   one row per pair and subset
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import args, read_csv, write_csv, DETECTORS, ALPHA


def main():
    a = args("McNemar tests for H2 with the Holm adjustment")
    p = a.meta / "cross_results.csv"
    if not p.exists():
        print(f"Missing {p}. Run 7_cross_detector first.")
        return
    rows = [r for r in read_csv(p) if r["trial"] == "all"]
    from statsmodels.stats.multitest import multipletests
    out = []
    for subset in ("all_attacked", "evaded_only"):
        g = [r for r in rows if r["subset"] == subset]
        if not g:
            continue
        adj = multipletests([float(r["mcnemar_p"]) for r in g], method="holm")[1]
        for r, h in zip(g, adj):
            b, c = int(r["caught_to_missed"]), int(r["missed_to_caught"])
            sig = h < ALPHA and b > c
            out.append({"source": r["source"], "target": r["target"], "subset": subset,
                        "role": "main H2 test" if subset == "all_attacked" else "exploratory",
                        "n_fakes": r["n_fakes"], "accuracy_drop_points": round(float(r["accuracy_drop"]) * 100, 2),
                        "caught_to_missed": b, "missed_to_caught": c, "mcnemar_p": r["mcnemar_p"],
                        "p_holm": round(float(h), 6),
                        "attack_carried_over": int(sig) if subset == "all_attacked" else "",
                        "exploratory_flag": int(sig) if subset == "evaded_only" else ""})
    out_dir = a.out / "4_h2_cross_detector"
    write_csv(out_dir / "h2_mcnemar_holm.csv", out)
    print(f"saved h2_mcnemar_holm.csv in {out_dir}")
    print("main H2 test (all attacked fakes, Holm-adjusted across the six pairs):")
    for r in out:
        if r["subset"] == "all_attacked":
            print(f"  attacked against {DETECTORS[r['source']][0]}, checked by {DETECTORS[r['target']][0]}: "
                  f"loss {r['accuracy_drop_points']} points, caught->missed {r['caught_to_missed']}, "
                  f"missed->caught {r['missed_to_caught']}, Holm p {r['p_holm']:.3g}"
                  + (" (carried over)" if r["attack_carried_over"] == 1 else ""))


if __name__ == "__main__":
    main()

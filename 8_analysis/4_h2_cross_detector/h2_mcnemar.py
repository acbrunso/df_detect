"""Analysis step 4: the McNemar tests for H2, with the Holm adjustment.

Reads images/metadata/cross_results.csv (from 7_cross_detector). The main H2 test uses the
six source and target pairs over all trials, for all attacked fakes. Their McNemar p-values
are adjusted together with the Holm method, so the 5 percent standard holds across all six.
The breakdown on successful evasions only is copied alongside, marked exploratory, and is
not used to decide H2.

Writes to 8_analysis/results/4_h2_cross_detector:
    h2_mcnemar_holm.csv   one row per pair and subset
    h2_heatmap.png        3x3 grid of the accuracy loss, median across trials (main H2 test)
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import args, read_csv, write_csv, DETECTORS, ALPHA


def heatmap(per_trial, carried, out_path):
    """3x3 grid: rows = detector attacked (source), columns = detector checking (target).
    Each cell is the median accuracy loss in points across trials (range below it);
    * marks pairs where the attack carried over (Holm-adjusted McNemar)."""
    from statistics import median
    import numpy as np
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import TwoSlopeNorm
    keys = list(DETECTORS)
    grid = np.full((3, 3), np.nan)
    text = [["" for _ in keys] for _ in keys]
    for i, s in enumerate(keys):
        for j, t in enumerate(keys):
            if s == t:
                text[i][j] = "Same\ndetector"
                continue
            v = [float(r["accuracy_drop"]) * 100 for r in per_trial if r["source"] == s and r["target"] == t]
            if not v:
                text[i][j] = "no data"
                continue
            grid[i, j] = median(v)
            rng = f"\n({min(v):.1f} to {max(v):.1f})" if len(v) > 1 and min(v) != max(v) else ""
            text[i][j] = f"{median(v):.1f}" + (" *" if (s, t) in carried else "") + rng
    top = max(1.0, float(np.nanmax(np.abs(grid))) if not np.all(np.isnan(grid)) else 1.0)
    fig, ax = plt.subplots(figsize=(6.4, 5.2))
    shown = np.ma.masked_invalid(grid)
    cmap = plt.get_cmap("RdBu_r").copy()
    cmap.set_bad("0.85")
    im = ax.imshow(shown, cmap=cmap, norm=TwoSlopeNorm(vcenter=0, vmin=-top, vmax=top))
    for i in range(3):
        for j in range(3):
            dark = not np.isnan(grid[i, j]) and abs(grid[i, j]) > 0.6 * top
            ax.text(j, i, text[i][j], ha="center", va="center", fontsize=10,
                    color="0.25" if i == j else ("white" if dark else "black"))
    short = {"aeroblade": "forensic", "corvi23": "supervised\nclassifier", "stablesig": "watermark"}
    labels = [f"{DETECTORS[k][0]}\n({short[k]})" for k in keys]
    ax.set_xticks(range(3), labels, fontsize=8)
    ax.set_yticks(range(3), labels, fontsize=8)
    ax.set_xlabel("Detector checking the attacked fakes (target)")
    ax.set_ylabel("Detector the attack was aimed at (source)")
    fig.colorbar(im, ax=ax, label="Accuracy loss (percentage points)", shrink=0.8)
    ax.set_title("Cross-detector accuracy loss (H2)\nmedian across trials (range); "
                 "* attack carried over (McNemar, Holm-adjusted)", fontsize=9)
    fig.tight_layout()
    fig.savefig(out_path, dpi=200)
    plt.close(fig)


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
    per_trial = [r for r in read_csv(p) if r["subset"] == "all_attacked" and r["trial"] != "all"]
    carried = {(r["source"], r["target"]) for r in out if r["attack_carried_over"] == 1}
    heatmap(per_trial, carried, out_dir / "h2_heatmap.png")
    print(f"saved h2_mcnemar_holm.csv and h2_heatmap.png in {out_dir}")
    print("main H2 test (all attacked fakes, Holm-adjusted across the six pairs):")
    for r in out:
        if r["subset"] == "all_attacked":
            print(f"  attacked against {DETECTORS[r['source']][0]}, checked by {DETECTORS[r['target']][0]}: "
                  f"loss {r['accuracy_drop_points']} points, caught->missed {r['caught_to_missed']}, "
                  f"missed->caught {r['missed_to_caught']}, Holm p {r['p_holm']:.3g}"
                  + (" (carried over)" if r["attack_carried_over"] == 1 else ""))


if __name__ == "__main__":
    main()

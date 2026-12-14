"""Analysis step 2: decay profiles (Chapter 3, figure 6) and recall and specificity per
round (figure 3).

Reads images/metadata/attack_rounds.csv. Writes to 8_analysis/results/2_decay_profiles:
    decay_by_round.csv               per detector and round: median, lowest and highest
                                     accuracy, recall and specificity across trials
    decay_profile_accuracy.png       accuracy by round, one panel per detector
    recall_specificity.png           recall and specificity by round, one panel per detector
    figure6_<detector>.png           one chart per detector in the style of Chapter 3, figure 6
                                     (median line, starting accuracy, halfway point and half-life,
                                     open circles at each 10-point drop and at chance)
A trial that ended before the last round keeps its final values for the later rounds
(the detector stays where the attack left it).
"""
import sys
from pathlib import Path
from statistics import median
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import args, load_rounds, write_csv, DETECTORS, ROUNDS, CHANCE

MEASURES = ("accuracy", "recall", "specificity")


def filled(series, last=ROUNDS):
    """Values for rounds 0..last, carrying the final values forward after a trial ends."""
    by = {s["round"]: s for s in series}
    out, cur = [], series[0]
    for r in range(last + 1):
        cur = by.get(r, cur)
        out.append(cur)
    return out


def table(rounds):
    rows = []
    for det in DETECTORS:
        trials = [filled(s) for (d, _), s in rounds.items() if d == det]
        if not trials:
            continue
        for r in range(ROUNDS + 1):
            row = {"detector": det, "round": r, "trials": len(trials)}
            for m in MEASURES:
                v = [t[r][m] for t in trials]
                row.update({f"{m}_median": round(median(v), 4), f"{m}_low": round(min(v), 4),
                            f"{m}_high": round(max(v), 4)})
            rows.append(row)
    return rows


def plots(rounds, rows, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    dets = [d for d in DETECTORS if any(r["detector"] == d for r in rows)]
    x = list(range(ROUNDS + 1))

    fig, axes = plt.subplots(1, len(dets), figsize=(4.2 * len(dets), 3.8), sharey=True, squeeze=False)
    for ax, det in zip(axes[0], dets):
        for (d, _), s in rounds.items():
            if d == det:
                ax.plot(x, [v["accuracy"] * 100 for v in filled(s)], color="0.8", lw=0.8)
        rr = [r for r in rows if r["detector"] == det]
        ax.fill_between(x, [r["accuracy_low"] * 100 for r in rr], [r["accuracy_high"] * 100 for r in rr],
                        color="tab:blue", alpha=0.15, lw=0)
        ax.plot(x, [r["accuracy_median"] * 100 for r in rr], color="tab:blue", lw=2, marker="o", ms=3,
                label="Median across trials")
        ax.axhline(CHANCE * 100, color="0.4", ls="--", lw=1)
        ax.text(0, CHANCE * 100 - 3, "Chance", ha="left", fontsize=8, color="0.3")
        ax.set_title(f"{DETECTORS[det][0]} ({DETECTORS[det][1].lower()})", fontsize=10)
        ax.set_xlabel("Rounds of adversarial adaptation")
        ax.set_xticks(x)
        ax.set_ylim(40, 101)
    axes[0][0].set_ylabel("Accuracy (percent)")
    axes[0][0].legend(fontsize=8, loc="lower left")
    fig.suptitle("Detection decay profile: accuracy by round (band = range across trials)", fontsize=11)
    fig.tight_layout()
    fig.savefig(out / "decay_profile_accuracy.png", dpi=200)
    plt.close(fig)

    fig, axes = plt.subplots(1, len(dets), figsize=(4.2 * len(dets), 3.8), sharey=True, squeeze=False)
    for ax, det in zip(axes[0], dets):
        rr = [r for r in rows if r["detector"] == det]
        for m, c, lab in (("recall", "tab:red", "Recall (fakes caught)"),
                          ("specificity", "tab:green", "Specificity (real photos called real)")):
            ax.fill_between(x, [r[f"{m}_low"] * 100 for r in rr], [r[f"{m}_high"] * 100 for r in rr],
                            color=c, alpha=0.12, lw=0)
            ax.plot(x, [r[f"{m}_median"] * 100 for r in rr], color=c, lw=2, marker="o", ms=3, label=lab)
        ax.set_title(f"{DETECTORS[det][0]} ({DETECTORS[det][1].lower()})", fontsize=10)
        ax.set_xlabel("Rounds of adversarial adaptation")
        ax.set_xticks(x)
        ax.set_ylim(-2, 102)
    axes[0][0].set_ylabel("Percent (median across trials)")
    axes[0][0].legend(fontsize=8, loc="lower left")
    fig.suptitle("Recall and specificity by round (band = range across trials)", fontsize=11)
    fig.tight_layout()
    fig.savefig(out / "recall_specificity.png", dpi=200)
    plt.close(fig)
def figure6_style(rows, out):
    """One chart per detector in the style of Chapter 3, figure 6: the median accuracy by
    round, the starting accuracy, the halfway point (half-life), open circles at each
    10-point drop and at chance, read along a straight line between rounds."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from common import halfway, rounds_to, LEVELS
    grey, blue, dark = "#c8c8be", "#2f7ed8", "#808080"
    made = []
    for det in DETECTORS:
        rr = [r for r in rows if r["detector"] == det]
        if not rr:
            continue
        series = [{"round": r["round"], "accuracy": r["accuracy_median"]} for r in rr]
        x = [r["round"] for r in rr]
        y = [r["accuracy_median"] * 100 for r in rr]
        a0 = y[0]
        half = halfway(a0 / 100) * 100
        fig, ax = plt.subplots(figsize=(9, 5.2))
        for s in ("top", "right", "left"):
            ax.spines[s].set_visible(False)
        ax.grid(axis="y", color="#e6e6e6", lw=0.8)
        ax.plot(x, y, color=grey, lw=2.2, marker="o", ms=5, zorder=2)
        ax.axhline(a0, color=dark, ls="--", lw=1)
        ax.axhline(CHANCE * 100, color=dark, ls="--", lw=1)
        side = [[a0, f"Starting accuracy\n{a0:.0f} percent", False], [CHANCE * 100, "Chance (guessing)\n50 percent", False]]
        # half-life
        if a0 > CHANCE * 100:
            hl, ok = rounds_to(series, half / 100)
            ax.axhline(half, color=blue, ls="--", lw=1.2)
            side.append([half, f"Halfway point\n{half:.1f} percent", True])
            if ok:
                ax.plot([hl], [half], "o", color=blue, ms=10, zorder=4)
                ax.plot([hl, hl], [35, half], color=blue, ls=":", lw=1.2)
                ax.annotate(f"Half-life\n{round(hl, 1):g} round{'' if hl == 1 else 's'}", (hl, half), xytext=(8, 10), textcoords="offset points",
                            fontsize=10, fontweight="bold")
            else:
                ax.text(0.2, half + 1.2, f"Half-life not reached in {ROUNDS} rounds (>{ROUNDS})", fontsize=9,
                        color=blue)
        # open circles: each 10-point level below the start, and chance
        for lv in LEVELS + (CHANCE,):
            if lv * 100 >= a0:
                continue
            v, ok = rounds_to(series, lv)
            if ok and v is not None:
                ax.plot([v], [lv * 100], "o", mfc="white", mec=dark, ms=9, mew=1.5, zorder=3)
                lab = "Chance" if lv == CHANCE else f"{lv * 100:.0f}%"
                ax.annotate(f"{lab}: {round(v, 1):g} round{'' if v == 1 else 's'}", (v, lv * 100), xytext=(-9, -4),
                            textcoords="offset points", fontsize=9, ha="right", va="top")
        # labels on the right, pushed apart so they never overlap
        side.sort(key=lambda s: s[0])
        for i in range(1, len(side)):
            side[i][0] = max(side[i][0], side[i - 1][0] + 7)
        for yy, txt, bold in side:
            ax.text(ROUNDS + 0.25, yy, txt, va="center", fontsize=9, fontweight="bold" if bold else "normal")
        ax.set_xlim(-1.2, ROUNDS + 0.3)
        ax.set_ylim(35, 106)
        ax.set_xticks(range(ROUNDS + 1))
        ax.set_xlabel("Rounds of adversarial adaptation (units of adversary effort)")
        ax.set_ylabel("Accuracy (percent)")
        n = rr[0]["trials"]
        ax.set_title(f"{DETECTORS[det][0]} ({DETECTORS[det][1].lower()}): accuracy by round\n"
                     f"Median across {n} trial{'s' if n != 1 else ''}; open circles mark each 10-point drop",
                     loc="left", fontsize=11)
        fig.subplots_adjust(left=0.08, right=0.8, top=0.86, bottom=0.12)
        f = out / f"figure6_{det}.png"
        fig.savefig(f, dpi=200)
        plt.close(fig)
        made.append(f.name)
    return made


def main():
    a = args("Decay profiles and recall and specificity by round")
    rounds = load_rounds(a.meta)
    rows = table(rounds)
    out = a.out / "2_decay_profiles"
    write_csv(out / "decay_by_round.csv", rows)
    plots(rounds, rows, out)
    made = figure6_style(rows, out)
    print(f"saved decay_by_round.csv, decay_profile_accuracy.png, recall_specificity.png and "
          f"{', '.join(made)} in {out}")


if __name__ == "__main__":
    main()

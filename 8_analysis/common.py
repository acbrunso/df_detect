"""Shared pieces for the analysis steps: where the files are, the detectors, and the
round-by-round accuracy of every detector and trial. No detectors and no GPU are used."""
import argparse, csv
from pathlib import Path

DF = Path(__file__).resolve().parents[1]
META = DF / "images" / "metadata"
RESULTS = Path(__file__).resolve().parent / "results"
ROUNDS = 10          # most rounds a trial can run (6_square_attack)
CHANCE = 0.50
LEVELS = (0.90, 0.80, 0.70, 0.60)   # Table 6 columns "Rounds to 90%" ... "Rounds to 60%"
ALPHA = 0.05

DETECTORS = {  # key: (name, detector type in Chapter 3)
    "aeroblade": ("AEROBLADE", "Forensic"),
    "corvi23": ("Corvi23", "Supervised neural classifier"),
    "stablesig": ("Stable Signature", "Watermark-based"),
}
NAME_TO_KEY = {v[0]: k for k, v in DETECTORS.items()}


def args(desc):
    """Every step takes the same two options, so it can be tried on made-up files."""
    ap = argparse.ArgumentParser(description=desc)
    ap.add_argument("--meta", type=Path, default=META, help="folder with the results files of steps 5 to 7")
    ap.add_argument("--out", type=Path, default=RESULTS, help="folder for the analysis results")
    return ap.parse_args()


def read_csv(path):
    with open(path, encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def write_csv(path, rows, fields=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields or list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def load_rounds(meta):
    """{(detector, trial): [ {round, accuracy, recall, specificity}, ... ]} from attack_rounds.csv.
    Round 0 is the baseline. A trial's list ends at the last round it ran."""
    p = meta / "attack_rounds.csv"
    if not p.exists():
        raise SystemExit(f"Missing {p}. Run 6_square_attack first.")
    out = {}
    for r in read_csv(p):
        out.setdefault((r["detector"], int(r["trial"])), []).append({
            "round": int(r["round"]), "accuracy": float(r["accuracy"]),
            "recall": float(r["detection_rate"]), "specificity": 1 - float(r["false_alarm_rate"]),
            "finished": r["finished"] == "1"})
    for k in out:
        out[k].sort(key=lambda x: x["round"])
    return out


def trial_sizes(meta):
    """{(detector, trial): number of test images (real + fake)} from baseline_round0.csv."""
    out = {}
    for r in read_csv(meta / "baseline_round0.csv"):
        if r["trial"] != "all":
            out[(NAME_TO_KEY[r["detector"]], int(r["trial"]))] = int(r["n_real"]) + int(r["n_fake"])
    return out


def halfway(a0):
    """Accuracy halfway between the starting accuracy and chance."""
    return CHANCE + (a0 - CHANCE) / 2


def rounds_to(series, level):
    """Rounds until accuracy first falls to `level` or below, read between rounds by a
    straight line (as in Chapter 3, figure 6: '80%: 2.2 rounds').
    Returns (rounds, reached). Not reached: (last round tested, False).
    Returns (None, False) when the starting accuracy is already below `level` (a dash in Table 6)."""
    acc = [s["accuracy"] for s in series]
    rnd = [s["round"] for s in series]
    if acc[0] < level:
        return None, False
    if acc[0] == level:
        return 0.0, True
    for i in range(1, len(acc)):
        if acc[i] <= level:
            frac = (acc[i - 1] - level) / (acc[i - 1] - acc[i])
            return round(rnd[i - 1] + frac * (rnd[i] - rnd[i - 1]), 2), True
    return float(rnd[-1]), False


def fmt_rounds(v, reached, last=ROUNDS):
    if v is None:
        return "-"
    return f"{v:g}" if reached else f">{last:g}"

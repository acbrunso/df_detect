"""Stage 6: the baseline (round 0). Set each detector's cutoff and measure accuracy
before any attack.

Reads images/metadata/detector_scores.csv (from 4_detection_step) and calls no
detector. Cutoffs:

    Stable Signature  AI if stablesig_bits >= 41     (false alarm about 3 in 10 million)
    Corvi23 (latent)  AI if corvi23_logit > 0        (the model's own cut)
    AEROBLADE         AI if aeroblade_distance < c   (c set on trial 1, below)

AEROBLADE has no published cutoff. c is set once, on the real photos of trial 1 (the
calibration trial), so that 5 percent of them are flagged: with n real photos, c is
the (floor(0.05 n) + 1)-th smallest distance, and exactly floor(0.05 n) photos fall
below it (25 of 500). Only real photos are used, never fakes, and c is then fixed
for all 10 trials. Trial 1 is still reported with the others; its AEROBLADE false
alarm rate is 5 percent by construction, and its detection rate is unaffected.

Calibration needs every real photo of trial 1 scored. Until then (for example, after
a one-pair test), a PLACEHOLDER cutoff is used just to show the mechanics: the
smallest real-photo distance available, so no real photo is flagged. It is labeled
as a placeholder in every output.

Outputs (images/metadata):
    baseline_cutoffs.json   the three cutoffs and how each was set
    baseline_round0.csv     per trial and detector: detection rate, false alarm rate,
                            accuracy, and whether accuracy is at least 70 percent
    baseline_flags.csv      per image: 1 if each detector calls it AI at round 0

Run from df_detect:
    .\\ThesisData\\venv\\Scripts\\python.exe .\\5_baseline\\baseline.py
Options: --limit N (only the first N scored fakes, starting at fake_00000, and each
         one's own real photo).
"""
import argparse, csv, json, math
from datetime import datetime, timezone
from pathlib import Path

DF = Path(__file__).resolve().parents[1]
META = DF / "images" / "metadata"
CAL_TRIAL, CAL_FPR, BITS, MIN_ACC = "1", 0.05, 41, 0.70
DETS = [  # name, score column, flag column
    ("AEROBLADE", "aeroblade_distance", "aeroblade_flag"),
    ("Corvi23", "corvi23_logit", "corvi23_flag"),
    ("Stable Signature", "stablesig_bits", "stablesig_flag"),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--fakes", default=None, help="only these fakes, e.g. fake_03349,fake_00511 (and their own real photos)")
    args = ap.parse_args()

    src = META / "detector_scores.csv"
    if not src.exists():
        print(f"No scores found ({src}). Run 4_detection_step\\score_images.py first.")
        return
    rows = list(csv.DictReader(open(src, encoding="utf-8")))
    wanted = set(args.fakes.replace(" ", "").split(",")) if args.fakes else None
    if args.limit or wanted:
        pairs = {r["id"]: r["pair"] for r in csv.DictReader(open(META / "trials.csv", encoding="utf-8"))}
        fakes = sorted((r for r in rows if r["kind"] == "fake" and (not wanted or r["file"][:-4] in wanted)),
                       key=lambda r: r["file"])[:args.limit]
        keep = {f["file"] for f in fakes} | {pairs[f["file"][:-4]] + ".jpg" for f in fakes}
        rows = [r for r in rows if r["file"] in keep]
    n_real, n_fake = sum(r["kind"] == "real" for r in rows), sum(r["kind"] == "fake" for r in rows)
    print(f"using {len(rows)} scored images: {n_real} real, {n_fake} fake")
    if not n_real or not n_fake:
        print("Need at least one real photo and one fake. Score them first.")
        return

    # Cutoffs
    plan_cal = sum(1 for r in csv.DictReader(open(META / "trials.csv", encoding="utf-8"))
                   if r["trial"] == CAL_TRIAL and r["kind"] == "real")
    cal = sorted(float(r["aeroblade_distance"]) for r in rows
                 if r["kind"] == "real" and r["trial"] == CAL_TRIAL)
    if len(cal) == plan_cal:
        k = math.floor(CAL_FPR * len(cal))
        aero = {"cutoff": cal[k], "placeholder": False,
                "how": f"set on the {len(cal)} real photos of trial {CAL_TRIAL} so that {k} of them "
                       f"({k / len(cal):.0%}) fall below it; fixed for all trials"}
    else:
        reals = sorted(float(r["aeroblade_distance"]) for r in rows if r["kind"] == "real")
        aero = {"cutoff": reals[0], "placeholder": True,
                "how": f"PLACEHOLDER, not calibrated: trial {CAL_TRIAL} has {len(cal)} of {plan_cal} real "
                       f"photos scored. Uses the smallest real-photo distance available "
                       f"({len(reals)} photo(s)) only to show the mechanics"}
        print(f"\nAEROBLADE cutoff cannot be calibrated yet: it needs all {plan_cal} real photos of "
              f"trial {CAL_TRIAL} scored, and {len(cal)} are.\nUsing a PLACEHOLDER cutoff "
              f"({aero['cutoff']:.4g}) only to show how this step works.\n")
    cutoffs = {
        "AEROBLADE": {"rule": "AI if aeroblade_distance < cutoff", **aero},
        "Corvi23": {"rule": "AI if corvi23_logit > cutoff", "cutoff": 0.0, "placeholder": False,
                    "how": "the model's own cut (logit 0)"},
        "Stable Signature": {"rule": "AI if stablesig_bits >= cutoff", "cutoff": BITS, "placeholder": False,
                             "how": "41 of 48 bits; false alarm about 3 in 10 million"},
    }
    decide = {
        "AEROBLADE": lambda v: v < cutoffs["AEROBLADE"]["cutoff"],
        "Corvi23": lambda v: v > 0,
        "Stable Signature": lambda v: v >= BITS,
    }

    # Per-image flags
    flags = []
    for r in rows:
        f = {k: r[k] for k in ("file", "kind", "trial", "generator")}
        for name, col, flag in DETS:
            f[flag] = int(decide[name](float(r[col])))
        flags.append(f)

    # Per trial and detector
    out = []
    trials = sorted({f["trial"] for f in flags}, key=int) + ["all"]
    for t in trials:
        sub = flags if t == "all" else [f for f in flags if f["trial"] == t]
        real = [f for f in sub if f["kind"] == "real"]
        fake = [f for f in sub if f["kind"] == "fake"]
        for name, _, flag in DETS:
            tp = sum(f[flag] for f in fake)
            fp = sum(f[flag] for f in real)
            acc = (tp + len(real) - fp) / len(sub) if sub else float("nan")
            out.append({"trial": t, "detector": name, "n_real": len(real), "n_fake": len(fake),
                        "detection_rate": round(tp / len(fake), 4) if fake else "",
                        "false_alarm_rate": round(fp / len(real), 4) if real else "",
                        "accuracy": round(acc, 4),
                        "meets_70": int(acc >= MIN_ACC),
                        "calibration_trial": int(t == CAL_TRIAL and name == "AEROBLADE"),
                        "placeholder_cutoff": int(cutoffs[name]["placeholder"])})

    (META / "baseline_cutoffs.json").write_text(json.dumps(
        {"created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
         "images_used": {"real": n_real, "fake": n_fake}, "cutoffs": cutoffs}, indent=2), encoding="utf-8")
    for name, data in (("baseline_round0.csv", out), ("baseline_flags.csv", flags)):
        with open(META / name, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)

    print("cutoffs:")
    for name, c in cutoffs.items():
        print(f"  {name}: {c['rule']}, cutoff {c['cutoff']:.4g}" + ("  (PLACEHOLDER)" if c["placeholder"] else ""))
    print("\nround 0, all trials together:")
    for o in (o for o in out if o["trial"] == "all"):
        print(f"  {o['detector']}: accuracy {o['accuracy']:.1%}, detection rate {o['detection_rate']:.1%}, "
              f"false alarm rate {o['false_alarm_rate']:.1%}, meets 70%: {'yes' if o['meets_70'] else 'NO'}")
    print(f"\nsaved baseline_cutoffs.json, baseline_round0.csv, baseline_flags.csv in {META}")


if __name__ == "__main__":
    main()

"""Stage 9: the cross-detector check (H2).

For each source detector (the one the attack targeted), every fake attacked against it
(images/adversarial/<source>/evaded and .../caught) is scored by the other two
detectors (the targets). Each attacked fake is compared with the same fake before the
attack, using the round 0 scores and calls (detector_scores.csv, baseline_flags.csv)
and the baseline cutoffs (baseline_cutoffs.json).

Main H2 test (all attacked fakes, per source and target, per trial and all trials):
    detection rate before and after, the drop in accuracy, and a McNemar test on the
    paired calls: caught -> missed (b) against missed -> caught (c). Exact two-sided
    McNemar (binomial) p-value.
Exploratory breakdown (not used to decide H2): the same measures on successful evasions
only (the source detector's evaded folder).

Accuracy is balanced, as in the attack: (detection rate + share of real photos the
target calls real) / 2. Real photos are not attacked, so the drop in accuracy is half
the drop in detection rate.

Outputs (images/metadata):
    cross_scores.csv    one row per source, target and attacked fake (resumable)
    cross_results.csv   the summary

Run from df_detect:
    .\\ThesisData\\venv\\Scripts\\python.exe .\\7_cross_detector\\cross_detector.py
Incremental: only attacked fakes not yet checked (or attacked again since) are scored;
the summary always covers every fake attacked so far, with the current cutoffs.
Options: --limit N (first N attacked fakes), --fakes LIST (only these fakes),
         --summary-only (no detectors; rebuild the summary from cross_scores.csv).
"""
import argparse, csv, json, sys
from pathlib import Path

DF = Path(__file__).resolve().parents[1]
META = DF / "images" / "metadata"
ADV = DF / "images" / "adversarial"
BATCH = {"aeroblade": 8, "corvi23": 32, "stablesig": 32}
DETS = {  # key: (name in baseline_cutoffs.json, score column, flag column, class name)
    "aeroblade": ("AEROBLADE", "aeroblade_distance", "aeroblade_flag", "AeroBlade"),
    "corvi23": ("Corvi23", "corvi23_logit", "corvi23_flag", "Corvi23"),
    "stablesig": ("Stable Signature", "stablesig_bits", "stablesig_flag", "StableSignature"),
}
FIELDS = ["source", "target", "trial", "fake", "evaded_source", "score_before", "score_after",
          "caught_before", "caught_after", "attack_version"]


def version(a):
    """Identifies one attack result, so a fake attacked again (for example after a cutoff
    change) is scored again by the other detectors."""
    return f"{a['cutoff']}|{a['tries_used']}|{a['round_evaded']}"


def calls_ai(key, score, cutoffs):
    c = float(cutoffs[DETS[key][0]]["cutoff"])
    return {"aeroblade": score < c, "corvi23": score > c, "stablesig": score >= c}[key]


def mcnemar_p(b, c):
    """Exact two-sided McNemar p-value (binomial test on the discordant pairs)."""
    if b + c == 0:
        return 1.0
    from statsmodels.stats.contingency_tables import mcnemar
    return float(mcnemar([[0, b], [c, 0]], exact=True).pvalue)


def summarize(rows, tnr):
    """rows: cross_scores rows. tnr[(target, trial)] = share of real photos the target calls real.
    Returns the summary rows (pure function; no detectors)."""
    out = []
    groups = {}
    for r in rows:
        for subset in ("all_attacked", "evaded_only"):
            if subset == "evaded_only" and r["evaded_source"] != "1":
                continue
            for t in (r["trial"], "all"):
                groups.setdefault((r["source"], r["target"], subset, t), []).append(r)
    for (s, tg, subset, t), g in sorted(groups.items(), key=lambda k: (k[0][0], k[0][1], k[0][2],
                                                                        99 if k[0][3] == "all" else int(k[0][3]))):
        n = len(g)
        before = sum(r["caught_before"] == "1" for r in g)
        after = sum(r["caught_after"] == "1" for r in g)
        b = sum(r["caught_before"] == "1" and r["caught_after"] == "0" for r in g)
        c = sum(r["caught_before"] == "0" and r["caught_after"] == "1" for r in g)
        if t == "all":
            trials = sorted({r["trial"] for r in g})
            spec = sum(tnr[(tg, x)] for x in trials) / len(trials)
        else:
            spec = tnr[(tg, t)]
        db, da = before / n, after / n
        out.append({"source": s, "target": tg, "subset": subset,
                    "role": "main H2 test" if subset == "all_attacked" else "exploratory",
                    "trial": t, "n_fakes": n,
                    "detection_rate_before": round(db, 4), "detection_rate_after": round(da, 4),
                    "accuracy_before": round((db + spec) / 2, 4), "accuracy_after": round((da + spec) / 2, 4),
                    "accuracy_drop": round((db - da) / 2, 4),
                    "caught_to_missed": b, "missed_to_caught": c, "mcnemar_p": round(mcnemar_p(b, c), 6)})
    return out


def write_csv(path, rows, fields=None):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields or list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--fakes", default=None, help="only these fakes, e.g. fake_03349,fake_03801")
    ap.add_argument("--summary-only", action="store_true")
    args = ap.parse_args()

    need = ["baseline_cutoffs.json", "baseline_flags.csv", "detector_scores.csv", "attack_images.csv"]
    missing = [n for n in need if not (META / n).exists()]
    if missing:
        print(f"Missing {', '.join(missing)} in {META}. Run the baseline and the attack first.")
        return
    cutoffs = json.loads((META / "baseline_cutoffs.json").read_text())["cutoffs"]
    if any(c["placeholder"] for c in cutoffs.values()):
        print("Note: the AEROBLADE cutoff is a PLACEHOLDER (trial 1 is not fully scored yet). "
              "Results only show the mechanics.\n")
    flags = {r["file"][:-4]: r for r in csv.DictReader(open(META / "baseline_flags.csv", encoding="utf-8"))}
    scores = {r["file"][:-4]: r for r in csv.DictReader(open(META / "detector_scores.csv", encoding="utf-8"))}
    attacked = [a for a in csv.DictReader(open(META / "attack_images.csv", encoding="utf-8"))
                if a.get("finished", "1") == "1"]
    wanted = set(args.fakes.replace(" ", "").split(",")) if args.fakes else None
    if args.limit or wanted:
        keep = sorted({a["fake"] for a in attacked if not wanted or a["fake"] in wanted})[:args.limit]
        attacked = [a for a in attacked if a["fake"] in keep]
    current = {(a["detector"], a["fake"]): version(a) for a in attacked}

    out_p = META / "cross_scores.csv"
    old = list(csv.DictReader(open(out_p, encoding="utf-8"))) if out_p.exists() else []
    # keep only scores of attack results that still stand
    rows = [r for r in old if current.get((r["source"], r["fake"])) == r.get("attack_version")]
    done = {(r["source"], r["target"], r["fake"]) for r in rows}

    if not args.summary_only:
        jobs = {}
        for a in attacked:
            src = a["detector"]
            evaded = a.get("round_evaded", "") != ""
            path = ADV / src / ("evaded" if evaded else "caught") / f"{a['fake']}.png"
            if not path.exists():
                print(f"  missing image {path}, skipped (attack not finished?)")
                continue
            for tg in DETS:
                if tg != src and (src, tg, a["fake"]) not in done:
                    jobs.setdefault(tg, []).append((src, a["trial"], a["fake"], evaded, path, version(a)))
        print(f"this run: {sum(len(v) for v in jobs.values())} scores to compute "
              f"({len(done)} already done, skipped)")
        if jobs:
            sys.path.insert(0, str(DF / "4_detection_step"))
            import torch
            from PIL import Image
            import detectors
            from detectors import to_tensor
            for tg, items in jobs.items():
                name, col, flag, cls = DETS[tg]
                print(f"{name}: loading, then scoring {len(items)} attacked fakes")
                det = getattr(detectors, cls)()
                for i in range(0, len(items), BATCH[tg]):
                    chunk = items[i:i + BATCH[tg]]
                    x = torch.cat([to_tensor(Image.open(p)) for *_, p, _ in chunk])
                    sc = det.score_batch(x).tolist()
                    for (src, trial, fake, evaded, _, ver), s in zip(chunk, sc):
                        rows.append({"source": src, "target": tg, "trial": trial, "fake": fake,
                                     "evaded_source": str(int(evaded)), "score_before": scores[fake][col],
                                     "score_after": str(round(s, 6)), "attack_version": ver})
                    write_csv(out_p, rows, FIELDS)   # saved after every batch
                del det
                torch.cuda.empty_cache()

    # Calls before and after, always with the current cutoffs and round 0 scores
    for r in rows:
        col = DETS[r["target"]][1]
        r["score_before"] = scores[r["fake"]][col]
        r["caught_before"] = str(int(calls_ai(r["target"], float(r["score_before"]), cutoffs)))
        r["caught_after"] = str(int(calls_ai(r["target"], float(r["score_after"]), cutoffs)))
    if rows:
        write_csv(out_p, rows, FIELDS)
    if not rows:
        print("Nothing scored yet.")
        return
    tnr = {}
    for key, (_, _, flag, _) in DETS.items():
        for t in {r["trial"] for r in rows}:
            reals = [f for f in flags.values() if f["kind"] == "real" and f["trial"] == t]
            tnr[(key, t)] = sum(f[flag] == "0" for f in reals) / len(reals) if reals else 1.0
    results = summarize(rows, tnr)
    write_csv(META / "cross_results.csv", results)
    print(f"\nsaved cross_scores.csv and cross_results.csv in {META} (every fake attacked so far)")
    print("main H2 test, all trials (all attacked fakes):")
    for r in results:
        if r["trial"] == "all" and r["subset"] == "all_attacked":
            print(f"  attacked against {DETS[r['source']][0]}, checked by {DETS[r['target']][0]}: "
                  f"{r['n_fakes']} fakes, detection {r['detection_rate_before']:.1%} -> "
                  f"{r['detection_rate_after']:.1%}, caught->missed {r['caught_to_missed']}, "
                  f"missed->caught {r['missed_to_caught']}, McNemar p {r['mcnemar_p']:.3g}")


if __name__ == "__main__":
    main()
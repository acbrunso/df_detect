"""Stage 5: score the prepared test images with all three detectors.

Reads images/prepared (from 3_prepare_test_images) and images/metadata/trials.csv,
runs each image through AEROBLADE, Corvi23 (latent) and Stable Signature, and saves
one row per image to images/metadata/detector_scores.csv. Raw scores only; the
decision thresholds are set later, at the baseline (round 0). See detectors.py for
what each score means.

Resumable: images already scored are skipped.

Run from df_detect:
    .\\ThesisData\\venv\\Scripts\\python.exe .\\4_detection_step\\score_images.py
Options: --limit N (only the first N prepared fakes, starting at fake_00000, and each
         one's own real photo; always the same images).
         --rescore NAME (aeroblade, corvi23 or stablesig): score every image already in
         detector_scores.csv again with that detector only, after a change to it. The
         previous file is kept as detector_scores_before_rescore.csv.
"""
import argparse, csv, sys, time
from pathlib import Path

from PIL import Image
from tqdm import tqdm

sys.path.insert(0, str(Path(__file__).resolve().parent))
from detectors import ALL, DF  # noqa: E402

IMG, META = DF / "images", DF / "images" / "metadata"
PREP = IMG / "prepared"


def rescore(name):
    import shutil
    out = META / "detector_scores.csv"
    rows = list(csv.DictReader(open(out, encoding="utf-8")))
    cls = {"aeroblade": ALL[0], "corvi23": ALL[1], "stablesig": ALL[2]}[name]
    shutil.copy(out, META / "detector_scores_before_rescore.csv")
    det = cls()
    print(f"rescoring {len(rows)} images with {cls.name} (previous scores kept in detector_scores_before_rescore.csv)")
    for r in tqdm(rows, unit="img"):
        r[cls.column] = round(det.score(Image.open(PREP / r["kind"] / r["file"])), 6)
    tmp = out.with_suffix(".tmp")
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    tmp.replace(out)
    print(f"saved {out}. Run 5_baseline next.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--fakes", default=None, help="only these fakes, e.g. fake_03349,fake_00511 (and their own real photos)")
    ap.add_argument("--rescore", choices=["aeroblade", "corvi23", "stablesig"], default=None)
    args = ap.parse_args()
    if args.rescore:
        return rescore(args.rescore)

    plan = list(csv.DictReader(open(META / "trials.csv", encoding="utf-8")))
    have = [r for r in plan if (PREP / r["kind"] / f"{r['id']}.jpg").exists()]
    wanted = set(args.fakes.replace(" ", "").split(",")) if args.fakes else None
    if args.limit or wanted:
        by_id = {r["id"]: r for r in plan}
        fakes = sorted((r for r in have if r["kind"] == "fake" and (not wanted or r["id"] in wanted)),
                       key=lambda r: r["id"])[:args.limit]
        have = [by_id[f["pair"]] for f in fakes if (PREP / "real" / f"{f['pair']}.jpg").exists()] + fakes
    if not have:
        print(f"No prepared images found in {PREP}. Run 3_prepare_test_images first, for example:\n"
              "    .\\ThesisData\\venv\\Scripts\\python.exe .\\3_prepare_test_images\\prepare_images.py --limit 1")
        return

    out = META / "detector_scores.csv"
    done = set()
    if out.exists():
        done = {r["file"] for r in csv.DictReader(open(out, encoding="utf-8"))}
    todo = [r for r in have if f"{r['id']}.jpg" not in done]
    print(f"this run: {len(todo)} images to score ({len(have) - len(todo)} already scored, skipped)")
    if not todo:
        return

    dets = []
    for cls in ALL:
        t0 = time.time()
        dets.append(cls())
        print(f"loaded {cls.name} ({time.time() - t0:.0f} s)")

    fields = ["file", "kind", "trial", "generator"] + [d.column for d in dets]
    new = not out.exists()
    with open(out, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        if new:
            w.writeheader()
        for r in tqdm(todo, unit="img"):
            name = f"{r['id']}.jpg"
            img = Image.open(PREP / r["kind"] / name)
            row = {"file": name, "kind": r["kind"], "trial": r["trial"], "generator": r["generator"]}
            for d in dets:
                row[d.column] = round(d.score(img), 6)
            w.writerow(row)
            f.flush()

    rows = list(csv.DictReader(open(out, encoding="utf-8")))
    print(f"saved {out}")
    for kind in ("real", "fake"):
        k = [x for x in rows if x["kind"] == kind]
        if not k:
            continue
        parts = []
        for d in dets:
            v = sorted(float(x[d.column]) for x in k)
            parts.append(f"{d.column} median {v[len(v) // 2]:.4g}")
        print(f"folder total, {kind}: {len(k)} scored; " + ", ".join(parts))


if __name__ == "__main__":
    main()

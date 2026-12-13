"""Stage 4: prepare the test images and assign them to trials.

1. Trials. Every real photo and every fake is assigned to one of 10 trials, with no
   overlap. Each fake stays in the same trial as the real photo whose caption it was
   made from, so each trial's fakes show the same kinds of scenes as its real photos.
   Each trial gets 500 real photos and 500 fakes (250 SD 1.5 + 250 SD 2.1 base).
   The assignment uses a fixed seed (20261210), so it is the same every run, and is
   written to images/metadata/trials.csv for all 10,000 images, made or not.
2. Size. Real photos are resized so the short side is 512 pixels, then the center
   512 x 512 is kept (Lanczos resampling). Fakes are already 512 x 512. The 12
   grayscale real photos are stored as RGB (three equal channels).
3. Format. Real and fake are both saved as JPEG, quality 95 (Pillow, 4:2:0 chroma
   subsampling, its default), to images/prepared/real and images/prepared/fake.
   One row per prepared image goes to images/metadata/prepared_images.csv.

Resumable: images already prepared are skipped. Images not made yet are skipped.

Run from df_detect:
    .\\ThesisData\\venv\\Scripts\\python.exe .\\3_prepare_test_images\\prepare_images.py
Options: --limit N (only the first N fakes made, starting at fake_00000, and each
         one's own real photo; always the same images, so a second run skips them).
"""
import argparse, csv, hashlib, random
from pathlib import Path

from PIL import Image
from tqdm import tqdm

DF = Path(__file__).resolve().parents[1]
IMG, META = DF / "images", DF / "images" / "metadata"
OUT = IMG / "prepared"
SEED, TRIALS, SIZE, QUALITY = 20261210, 10, 512, 95
GENS = ("sd15", "sd21base")
LOG_FIELDS = ["file", "kind", "trial", "source_file", "source_width", "source_height",
              "width", "height", "jpeg_quality", "sha256"]


def assign_trials():
    """Return rows: trial, kind, id, generator, pair (the matching real/fake id)."""
    prompts = list(csv.DictReader(open(META / "prompts.csv", encoding="utf-8")))
    real_ids = {r["ImageID"] for r in csv.DictReader(open(META / "real_images_manifest.csv", encoding="utf-8"))}
    rows = []
    rng = random.Random(SEED)
    for gen in GENS:
        pairs = sorted((p["real_ImageID"], p["fake_id"]) for p in prompts if p["generator"] == gen)
        assert all(r in real_ids for r, _ in pairs), "prompts.csv does not match the manifest"
        per = len(pairs) // TRIALS
        assert per * TRIALS == len(pairs), f"{gen}: {len(pairs)} pairs do not split into {TRIALS} trials"
        rng.shuffle(pairs)
        for i, (rid, fid) in enumerate(pairs):
            t = i // per + 1
            rows.append({"trial": t, "kind": "real", "id": rid, "generator": "", "pair": fid})
            rows.append({"trial": t, "kind": "fake", "id": fid, "generator": gen, "pair": rid})
    rows.sort(key=lambda r: (r["trial"], r["kind"] != "real", r["id"]))
    return rows


def prepare(src):
    im = Image.open(src).convert("RGB")
    w, h = im.size
    if (w, h) != (SIZE, SIZE):
        s = SIZE / min(w, h)
        im = im.resize((max(SIZE, round(w * s)), max(SIZE, round(h * s))), Image.LANCZOS)
        left, top = (im.width - SIZE) // 2, (im.height - SIZE) // 2
        im = im.crop((left, top, left + SIZE, top + SIZE))
    return im, w, h


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--fakes", default=None, help="only these fakes, e.g. fake_03349,fake_00511 (and their own real photos)")
    args = ap.parse_args()

    plan = assign_trials()
    with open(META / "trials.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["trial", "kind", "id", "generator", "pair"])
        w.writeheader()
        w.writerows(plan)
    print(f"trials.csv: {len(plan)} images in {TRIALS} trials (seed {SEED})")

    log = META / "prepared_images.csv"
    done = set()
    if log.exists():
        done = {r["file"] for r in csv.DictReader(open(log, encoding="utf-8"))}
    def src_of(r):
        return IMG / r["kind"] / (f"{r['id']}.jpg" if r["kind"] == "real" else f"{r['id']}.png")

    chosen = [r for r in plan if src_of(r).exists()]
    wanted = set(args.fakes.replace(" ", "").split(",")) if args.fakes else None
    if args.limit or wanted:
        # The first N fakes made (fake_00000 first), or the fakes named, and each one's own real photo.
        by_id = {r["id"]: r for r in plan}
        fakes = sorted((r for r in chosen if r["kind"] == "fake" and (not wanted or r["id"] in wanted)),
                       key=lambda r: r["id"])[:args.limit]
        chosen = [by_id[f["pair"]] for f in fakes] + fakes
    jobs, skipped = [], 0
    for r in chosen:
        name = f"{r['id']}.jpg"
        if name in done and (OUT / r["kind"] / name).exists():
            skipped += 1
        else:
            jobs.append((r, src_of(r), name))
    n_real = sum(r["kind"] == "real" for r, _, _ in jobs)
    print(f"this run: {n_real} real and {len(jobs) - n_real} fake to prepare "
          f"({skipped} already prepared, skipped)")
    if not jobs:
        return

    for k in ("real", "fake"):
        (OUT / k).mkdir(parents=True, exist_ok=True)
    new_log = not log.exists()
    with open(log, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=LOG_FIELDS)
        if new_log:
            w.writeheader()
        for r, src, name in tqdm(jobs, unit="img"):
            im, sw, sh = prepare(src)
            dest = OUT / r["kind"] / name
            im.save(dest, "JPEG", quality=QUALITY)
            w.writerow({"file": name, "kind": r["kind"], "trial": r["trial"], "source_file": src.name,
                        "source_width": sw, "source_height": sh, "width": SIZE, "height": SIZE,
                        "jpeg_quality": QUALITY, "sha256": hashlib.sha256(dest.read_bytes()).hexdigest()})
            f.flush()

    rows = list(csv.DictReader(open(log, encoding="utf-8")))
    for k in ("real", "fake"):
        print(f"folder total, {k}: {sum(r['kind'] == k for r in rows)} prepared in {OUT / k}")


if __name__ == "__main__":
    main()

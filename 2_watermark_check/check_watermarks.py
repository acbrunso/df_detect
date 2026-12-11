"""Stage 3: read the Stable Signature watermark from fake and real images.

For every image, the extractor reads 48 bits and compares them with Meta's
published key. An image is flagged "watermarked" when at least THRESHOLD bits
match. With 48 bits, an image with no watermark matches 41 or more bits by
chance less than once in a million (3.1e-7), the false-alarm level the
Stable Signature paper reports results at.

Fakes should all be flagged; real photos should not be. Real photos are read
as the files are (JPEG, up to 1,024 pixels); stage 4 may later crop them.

Run from df_detect:
    .\\ThesisData\\venv\\Scripts\\python.exe .\\2_watermark_check\\check_watermarks.py
Options: --limit N (only the first N fakes and the first N real photos),
         --only fake|real, --threshold BITS (default 41), --out FILE,
         --prepared (check the stage 4 JPEGs in images/prepared instead; results go
         to watermark_check_prepared.csv).
"""
import argparse, csv, sys
from math import comb
from pathlib import Path

from PIL import Image
from tqdm import tqdm

DF = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DF / "1_create_fake_images"))
from wm_pipeline import WM_KEY, WatermarkReader  # noqa: E402

FIELDS = ["file", "kind", "generator", "bits_matched", "bit_acc", "flagged"]


def false_alarm(bits, n=len(WM_KEY)):
    """Chance an unwatermarked image matches at least `bits` of n by luck."""
    return sum(comb(n, i) for i in range(bits, n + 1)) / 2 ** n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--only", choices=["fake", "real"], default=None)
    ap.add_argument("--threshold", type=int, default=41)
    ap.add_argument("--out", default=None)
    ap.add_argument("--prepared", action="store_true")
    args = ap.parse_args()

    gen = {}
    log = DF / "images" / "metadata" / "fakes.csv"
    if log.exists():
        gen = {r["file"]: r["generator"] for r in csv.DictReader(open(log, encoding="utf-8"))}
    if args.prepared:
        base, fake_glob = DF / "images" / "prepared", "*.jpg"
        gen = {k.replace(".png", ".jpg"): v for k, v in gen.items()}
    else:
        base, fake_glob = DF / "images", "*.png"
    name = "watermark_check_prepared.csv" if args.prepared else "watermark_check.csv"
    args.out = args.out or str(DF / "images" / "metadata" / name)
    sets = {"fake": sorted((base / "fake").glob(fake_glob)),
            "real": sorted((base / "real").glob("*.jpg"))}
    todo = []
    for kind, files in sets.items():
        if args.only in (None, kind):
            todo += [(kind, p) for p in files[:args.limit]]
    n = len(WM_KEY)
    print(f"checking {len(todo)} images; flagged if at least {args.threshold} of {n} bits match "
          f"(false-alarm chance {false_alarm(args.threshold):.1e})")

    reader = WatermarkReader()
    rows = []
    for kind, p in tqdm(todo, unit="img"):
        acc = reader.bit_accuracy(Image.open(p))
        bits = round(acc * n)
        rows.append({"file": p.name, "kind": kind, "generator": gen.get(p.name, "") if kind == "fake" else "",
                     "bits_matched": bits, "bit_acc": round(acc, 4),
                     "flagged": int(bits >= args.threshold)})

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)

    print(f"saved {out}")
    for kind in ("fake", "real"):
        r = [x for x in rows if x["kind"] == kind]
        if not r:
            continue
        b = sorted(x["bits_matched"] for x in r)
        print(f"{kind}: {len(r)} checked, {sum(x['flagged'] for x in r)} flagged as watermarked, "
              f"bits matched median {b[len(b) // 2]}, lowest {b[0]}, highest {b[-1]}")


if __name__ == "__main__":
    main()

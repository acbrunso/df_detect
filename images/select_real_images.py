"""Select authentic photographs from Open Images V7 (validation and test sets).

Rules:
  - License is CC BY 2.0.
  - No human-verified positive label, and no machine label with confidence >= 0.3,
    for any class about people, body parts, faces, text, or non-photographic images.
  - At least 3 human-verified positive labels (so the image content is known).
  - Random sample of N images with a fixed seed; a reserve list is also written.

Inputs (Google source files, in ../ThesisData/source/): class descriptions, human and
machine image labels, and image lists with license for the validation and test sets.
Outputs (in metadata/): real_images_manifest.csv (initial pick; download and finalize
                        then fill in sizes and hashes), reserve_real_images.csv, excluded_classes.csv
Re-running this script overwrites the manifest with the original pick (any later swaps are lost).
Standard library only.
"""
import csv, random, sys
from collections import defaultdict
from pathlib import Path

N, RESERVE, SEED = 5000, 1000, 20261210
MACHINE_CUTOFF = 0.3
M = Path(__file__).parent / "metadata"
SRC = Path(__file__).resolve().parents[1] / "ThesisData" / "source"

EXCLUDE_EXACT = {
    "person", "man", "woman", "boy", "girl", "child", "baby", "toddler", "people",
    "human", "human face", "human body", "human head", "human hand", "human arm",
    "human leg", "human eye", "human ear", "human nose", "human mouth", "human hair",
    "human beard", "human foot", "face", "facial expression", "smile", "selfie",
    "portrait", "crowd", "team", "family", "fun", "skin", "hairstyle", "beard",
    "moustache", "lip", "eyebrow", "forehead", "chin", "cheek", "neck", "finger",
    "thumb", "nail", "tooth", "eyelash", "shoulder", "leg", "arm", "hand", "foot",
    "gesture", "dancer", "musician", "player", "athlete", "soldier", "police officer",
    "bride", "groom", "student", "audience", "pedestrian", "tourism", "fashion",
    "model", "clothing", "dress", "suit", "jeans", "t-shirt", "shorts", "costume",
    # text and non-photographs
    "text", "font", "logo", "brand", "signage", "poster", "advertising", "banner",
    "handwriting", "calligraphy", "document", "paper", "book", "newspaper",
    "screenshot", "illustration", "drawing", "cartoon", "painting", "art",
    "clip art", "graphics", "graphic design", "animation", "sketch", "diagram",
    "map", "comics", "fictional character", "anime", "line art", "pattern",
    "visual arts", "modern art", "watercolor paint", "collage", "monochrome",
    "monochrome photography", "black-and-white", "black and white", "sepia",
}


def main():
    names = {}
    with open(SRC / "oidv7-class-descriptions.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            names[row["LabelName"]] = row["DisplayName"]
    excl = {mid for mid, n in names.items() if n.strip().lower() in EXCLUDE_EXACT}
    found = sorted({names[m].lower() for m in excl})
    missing = sorted(EXCLUDE_EXACT - set(found))
    with open(M / "excluded_classes.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["LabelName", "DisplayName"])
        for mid in sorted(excl): w.writerow([mid, names[mid]])
    print(f"excluded classes matched: {len(excl)}; names not in Open Images: {len(missing)}")

    pos = defaultdict(int)
    bad = set()
    for split in ("val", "test"):
        with open(SRC / f"oidv7-{split}-annotations-human-imagelabels.csv", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if float(r["Confidence"]) >= 0.5:
                    pos[r["ImageID"]] += 1
                    if r["LabelName"] in excl: bad.add(r["ImageID"])
        with open(SRC / f"oidv7-{split}-annotations-machine-imagelabels.csv", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["LabelName"] in excl and float(r["Confidence"]) >= MACHINE_CUTOFF:
                    bad.add(r["ImageID"])

    meta = {}
    for fn in ("validation-images-with-rotation.csv", "test-images-with-rotation.csv"):
        with open(SRC / fn, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                meta[r["ImageID"]] = r

    total = len(meta)
    cc_by = [i for i, r in meta.items() if r["License"].rstrip("/").endswith("licenses/by/2.0")]
    rot_ok = [i for i in cc_by if r_ok(meta[i])]
    labeled = [i for i in rot_ok if pos.get(i, 0) >= 3]
    eligible = sorted(i for i in labeled if i not in bad)
    print(f"images: {total}; CC BY 2.0: {len(cc_by)}; no rotation flag: {len(rot_ok)}; "
          f">=3 labels: {len(labeled)}; eligible after exclusions: {len(eligible)}")
    if len(eligible) < N + RESERVE:
        sys.exit("not enough eligible images")

    rng = random.Random(SEED)
    pick = rng.sample(eligible, N + RESERVE)
    sel, res = pick[:N], pick[N:]
    cols = ["ImageID", "Subset", "License", "Author", "AuthorProfileURL",
            "OriginalLandingURL", "Title", "OriginalMD5"]
    for name, ids in (("real_images_manifest.csv", sel), ("reserve_real_images.csv", res)):
        with open(M / name, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            for i in ids: w.writerow(meta[i])
    print(f"wrote {len(sel)} selected and {len(res)} reserve images")


def r_ok(r):
    return r["Rotation"] in ("", "0", "0.0")


if __name__ == "__main__":
    main()

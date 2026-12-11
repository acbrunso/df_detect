"""Replace real photos whose Localized Narratives caption mentions people with
unused spares whose captions do not (and whose short side is >= 512 px).

Reads:  metadata/real_images_manifest.csv, metadata/reserve_real_images.csv,
        metadata/replaced_small_images.csv, ../ThesisData/source/*_captions.jsonl
Writes: metadata/real_images_manifest.csv (rewritten),
        metadata/replaced_people_captions.csv (removed id, spare id, matched word)
Standard library only. Reuses jpeg_size and the download URL from finalize_real_images.py.
"""
import csv, hashlib, json, urllib.request
from pathlib import Path

from finalize_real_images import URL, MIN_SIDE, jpeg_size

HERE = Path(__file__).parent
M, REAL = HERE / "metadata", HERE / "real"
SRC = HERE.resolve().parent / "ThesisData" / "source"
PEOPLE_WORDS = (" person", " people", " man ", " man,", " man.", " woman", " men ", " women",
                " boy", " girl", " child", " kid", " lady", " guy", " player", " someone",
                " human", " face")


def load_captions():
    caps = {}
    for n in ("open_images_validation_captions.jsonl", "open_images_test_captions.jsonl"):
        for line in open(SRC / n, encoding="utf-8"):
            r = json.loads(line)
            caps.setdefault(r["image_id"], []).append(r["caption"].lower())
    return caps


def people_word(caps, iid):
    for c in caps.get(iid, []):
        for w in PEOPLE_WORDS:
            if w in " " + c:
                return w.strip(" ,.")
    return None


def main():
    caps = load_captions()
    manifest = list(csv.DictReader(open(M / "real_images_manifest.csv", encoding="utf-8")))
    cols = list(manifest[0].keys())
    reserve = {r["ImageID"]: r for r in csv.DictReader(open(M / "reserve_real_images.csv", encoding="utf-8"))}
    used = {r["ImageID"] for r in manifest}
    used |= {r["removed_ImageID"] for r in csv.DictReader(open(M / "replaced_small_images.csv", encoding="utf-8"))}
    spares = iter([i for i in reserve if i not in used and i in caps and not people_word(caps, i)])

    out, swaps = [], []
    for r in manifest:
        w = people_word(caps, r["ImageID"])
        if not w:
            out.append(r); continue
        (REAL / f"{r['ImageID']}.jpg").unlink(missing_ok=True)
        while True:
            s = reserve[next(spares)]
            q = REAL / f"{s['ImageID']}.jpg"
            with urllib.request.urlopen(URL.format(split=s["Subset"], id=s["ImageID"]), timeout=60) as u:
                q.write_bytes(u.read())
            wd, ht = jpeg_size(q)
            if min(wd, ht) >= MIN_SIDE:
                break
            q.unlink()
        out.append({**s, "Width": wd, "Height": ht, "Bytes": q.stat().st_size,
                    "SHA256": hashlib.sha256(q.read_bytes()).hexdigest()})
        swaps.append((r["ImageID"], s["ImageID"], w))

    with open(M / "real_images_manifest.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore"); wr.writeheader(); wr.writerows(out)
    with open(M / "replaced_people_captions.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f); wr.writerow(["removed_ImageID", "spare_ImageID", "matched_word"]); wr.writerows(swaps)
    left = [i for i in out if people_word(caps, i["ImageID"])]
    print(f"swapped {len(swaps)}; manifest {len(out)}; files {len(list(REAL.glob('*.jpg')))}; "
          f"people captions left {len(left)}")


if __name__ == "__main__":
    main()

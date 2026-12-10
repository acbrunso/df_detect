"""Replace downloaded photos whose short side is under 512 px with spares, then
write a manifest with each final file's SHA-256, size and source/attribution.

Note: the CVDF bucket serves re-encoded copies, so Open Images' OriginalMD5
(the Flickr original) does not match; SHA-256 of our copy is recorded instead.
Needs Pillow only for sizes; falls back to System.Drawing values if absent.
"""
import csv, hashlib, struct, sys, urllib.request
from pathlib import Path

HERE = Path(__file__).parent
M, REAL = HERE / "metadata", HERE / "real"
URL = "https://open-images-dataset.s3.amazonaws.com/{split}/{id}.jpg"
MIN_SIDE = 512


def jpeg_size(path):
    with open(path, "rb") as f:
        data = f.read()
    i = 2
    while i < len(data):
        if data[i] != 0xFF:
            i += 1; continue
        marker = data[i + 1]
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            h, w = struct.unpack(">HH", data[i + 5:i + 9]); return w, h
        seg = struct.unpack(">H", data[i + 2:i + 4])[0]
        i += 2 + seg
    raise ValueError(f"no size in {path}")


def main():
    sel = list(csv.DictReader(open(M / "selected_real_images.csv", encoding="utf-8")))
    res = list(csv.DictReader(open(M / "reserve_real_images.csv", encoding="utf-8")))
    final, replaced = [], []
    spares = iter(res)
    for r in sel:
        p = REAL / f"{r['ImageID']}.jpg"
        w, h = jpeg_size(p)
        if min(w, h) >= MIN_SIDE:
            final.append(r); continue
        p.unlink()
        while True:
            s = next(spares)
            q = REAL / f"{s['ImageID']}.jpg"
            with urllib.request.urlopen(URL.format(split=s["Subset"], id=s["ImageID"]), timeout=60) as u:
                q.write_bytes(u.read())
            if min(jpeg_size(q)) >= MIN_SIDE:
                final.append(s); replaced.append((r["ImageID"], s["ImageID"])); break
            q.unlink()
    cols = ["ImageID", "Subset", "Width", "Height", "Bytes", "SHA256", "License",
            "Author", "AuthorProfileURL", "OriginalLandingURL", "Title"]
    with open(M / "real_images_manifest.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore"); wr.writeheader()
        for r in final:
            p = REAL / f"{r['ImageID']}.jpg"
            w, h = jpeg_size(p)
            wr.writerow({**r, "Width": w, "Height": h, "Bytes": p.stat().st_size,
                         "SHA256": hashlib.sha256(p.read_bytes()).hexdigest()})
    with open(M / "replaced_small_images.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f); wr.writerow(["removed_ImageID", "spare_ImageID"]); wr.writerows(replaced)
    print(f"final {len(final)} images; replaced {len(replaced)} under {MIN_SIDE}px; "
          f"files in folder: {len(list(REAL.glob('*.jpg')))}")


if __name__ == "__main__":
    main()

"""Analysis part 6: image strips of successful evasions.

Each strip has three panels side by side: the original fake, the same fake after the
attack achieved a successful evasion, and the difference between them, brightened 32 times
so it can be seen (the attack changes each pixel by at most 8/255).

Examples are chosen from images/metadata/attack_images.csv: for each detector, up to
--per-detector successful evasions spread across the number of tries they needed (the
fewest, the most, and evenly in between). Reads the original fakes from images/prepared/fake
and the evaded fakes from images/adversarial/<detector>/evaded. No detectors, no GPU.

Writes to 8_analysis/results/6_image_strips:
    <detector>_<fake>.png   one strip per example
    strips.csv              which examples were drawn, with their round, tries and SSIM
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import read_csv, write_csv, DETECTORS, META, RESULTS
import argparse

AMPLIFY = 32


def pick(rows, k):
    """Up to k rows spread evenly by tries used (fewest first, most last)."""
    rows = sorted(rows, key=lambda r: (int(r["tries_used"]), r["fake"]))
    if len(rows) <= k:
        return rows
    idx = sorted({round(i * (len(rows) - 1) / (k - 1)) for i in range(k)}) if k > 1 else [0]
    return [rows[i] for i in idx]


def strip(orig_path, adv_path, det, row, out_path):
    import numpy as np
    from PIL import Image
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    a = np.asarray(Image.open(orig_path).convert("RGB"), dtype=np.int16)
    b = np.asarray(Image.open(adv_path).convert("RGB"), dtype=np.int16)
    d = b - a
    linf = int(np.abs(d).max())
    changed = float((np.abs(d).max(axis=2) > 0).mean())
    diff = np.clip(128 + d * AMPLIFY / 2, 0, 255).astype(np.uint8)  # grey = unchanged
    fig, ax = plt.subplots(1, 3, figsize=(12, 4.8))
    name = DETECTORS[det][0]
    for axi, img, title in ((ax[0], a.astype(np.uint8), f"Original fake\n({name} calls it AI)"),
                            (ax[1], b.astype(np.uint8), f"After the attack: successful evasion\n"
                                                        f"({name} calls it real; round {row['round_evaded']}, "
                                                        f"{int(row['tries_used'])} tries)"),
                            (ax[2], diff, f"Difference, brightened {AMPLIFY}x\n(grey = unchanged; "
                                          f"largest change {linf}/255)")):
        axi.imshow(img)
        axi.set_title(title, fontsize=9)
        axi.axis("off")
    fig.text(0.5, 0.02, f"{row['fake']}, attacked against {name}: SSIM {float(row['ssim']):.3f}, "
                        f"{changed:.0%} of pixels changed", ha="center", fontsize=10)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.84, bottom=0.08, wspace=0.04)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=200)
    plt.close(fig)
    return linf, changed


def main():
    ap = argparse.ArgumentParser(description="Image strips of successful evasions")
    ap.add_argument("--meta", type=Path, default=META)
    ap.add_argument("--out", type=Path, default=RESULTS)
    ap.add_argument("--per-detector", type=int, default=3, help="examples per detector (default 3)")
    a = ap.parse_args()
    images = a.meta.parent
    p = a.meta / "attack_images.csv"
    if not p.exists():
        print(f"Missing {p}. Run 6_square_attack first.")
        return
    evaded = [r for r in read_csv(p) if r["round_evaded"] != ""]
    out = a.out / "6_image_strips"
    for old in out.glob("*.png"):   # strips from earlier runs may show images that have since changed
        old.unlink()
    made = []
    for det in DETECTORS:
        mine = pick([r for r in evaded if r["detector"] == det], a.per_detector)
        if not mine:
            print(f"  {DETECTORS[det][0]}: no successful evasions, so no strips")
            continue
        for r in mine:
            orig = images / "prepared" / "fake" / f"{r['fake']}.jpg"
            adv = images / "adversarial" / det / "evaded" / f"{r['fake']}.png"
            if not (orig.exists() and adv.exists()):
                print(f"  missing {orig if not orig.exists() else adv}, skipped")
                continue
            f = out / f"{det}_{r['fake']}.png"
            linf, changed = strip(orig, adv, det, r, f)
            made.append({"detector": det, "trial": r["trial"], "fake": r["fake"], "round_evaded": r["round_evaded"],
                         "tries_used": r["tries_used"], "ssim": r["ssim"], "largest_change_of_255": linf,
                         "share_of_pixels_changed": round(changed, 4), "file": f.name})
            print(f"  {DETECTORS[det][0]}: {f.name}")
    if made:
        write_csv(out / "strips.csv", made)
        print(f"saved {len(made)} image strips and strips.csv in {out}")


if __name__ == "__main__":
    main()

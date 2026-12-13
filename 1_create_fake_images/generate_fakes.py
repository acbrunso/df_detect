"""Generate the watermarked fake images listed in images/metadata/prompts.csv.

Each image: 512 x 512, 30 steps, guidance 7.5, the generator's default scheduler,
its own seed, fp16, and the Stable Signature watermarked decoder. Saved as PNG to
images/fake/<fake_id>.png. One row per image is appended to
images/metadata/fakes.csv (settings, SHA-256, watermark bit accuracy).

Resumable: images already listed in fakes.csv and present on disk are skipped.

Run from df_detect (laptop plugged in):
    .\\ThesisData\\venv\\Scripts\\python.exe .\\1_create_fake_images\\generate_fakes.py
Options: --limit N (only the first N not yet made, for a test), --generator sd15|sd21base,
         --out DIR, --log FILE.
"""
import argparse, csv, hashlib, json, sys, time
from datetime import datetime, timezone
from pathlib import Path

import torch
from tqdm import tqdm

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wm_pipeline import DF, WM_DECODER, WatermarkReader, load_watermarked_pipeline  # noqa: E402

STEPS, GUIDANCE, SIZE = 30, 7.5, 512
FIELDS = ["fake_id", "file", "real_ImageID", "generator", "model_revision", "prompt", "seed",
          "steps", "guidance", "width", "height", "scheduler", "decoder", "dtype",
          "watermark_bit_acc", "sha256", "seconds", "created_utc"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--fakes", default=None, help="only these fakes, e.g. fake_03349,fake_00511 (and their own real photos)")
    ap.add_argument("--generator", choices=["sd15", "sd21base"], default=None)
    ap.add_argument("--out", default=str(DF / "images" / "fake"))
    ap.add_argument("--log", default=str(DF / "images" / "metadata" / "fakes.csv"))
    args = ap.parse_args()
    out, log = Path(args.out), Path(args.log)
    out.mkdir(parents=True, exist_ok=True)

    prompts = list(csv.DictReader(open(DF / "images" / "metadata" / "prompts.csv", encoding="utf-8")))
    done = set()
    if log.exists():
        done = {r["fake_id"] for r in csv.DictReader(open(log, encoding="utf-8"))
                if (out / r["file"]).exists()}
    todo = [r for r in prompts if r["fake_id"] not in done
            and (args.generator is None or r["generator"] == args.generator)]
    if args.fakes:
        wanted = set(args.fakes.replace(" ", "").split(",")) if args.fakes else None
        todo = [r for r in todo if r["fake_id"] in wanted]
    if args.limit:
        todo = todo[:args.limit]
    print(f"{len(prompts)} prompts, {len(done)} already made, {len(todo)} to make now")
    if not todo:
        return

    prov = json.loads((DF / "setup" / "provenance.json").read_text(encoding="utf-8"))
    reader = WatermarkReader()
    new_log = not log.exists()
    with open(log, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new_log:
            w.writeheader()
        bar = tqdm(total=len(todo), unit="img")
        for gen in ("sd15", "sd21base"):
            batch = [r for r in todo if r["generator"] == gen]
            if not batch:
                continue
            bar.set_description(f"loading {gen}")
            pipe = load_watermarked_pipeline(gen)
            pipe.set_progress_bar_config(disable=True)
            bar.set_description(gen)
            for r in batch:
                t0 = time.time()
                g = torch.Generator("cuda").manual_seed(int(r["seed"]))
                img = pipe(r["prompt"], num_inference_steps=STEPS, guidance_scale=GUIDANCE,
                           height=SIZE, width=SIZE, generator=g).images[0]
                name = f"{r['fake_id']}.png"
                img.save(out / name)
                w.writerow({
                    "fake_id": r["fake_id"], "file": name, "real_ImageID": r["real_ImageID"],
                    "generator": gen, "model_revision": prov["models"][gen]["revision"],
                    "prompt": r["prompt"], "seed": r["seed"], "steps": STEPS, "guidance": GUIDANCE,
                    "width": SIZE, "height": SIZE, "scheduler": type(pipe.scheduler).__name__,
                    "decoder": WM_DECODER.name, "dtype": "float16",
                    "watermark_bit_acc": round(reader.bit_accuracy(img), 4),
                    "sha256": hashlib.sha256((out / name).read_bytes()).hexdigest(),
                    "seconds": round(time.time() - t0, 2),
                    "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")})
                f.flush()
                bar.update(1)
            del pipe
            torch.cuda.empty_cache()
        bar.close()

    rows = list(csv.DictReader(open(log, encoding="utf-8")))
    accs = sorted(float(r["watermark_bit_acc"]) for r in rows)
    print(f"finished: {len(rows)} fake images in {out}")
    print(f"watermark bit accuracy: median {accs[len(accs) // 2]:.3f}, lowest {accs[0]:.3f}")


if __name__ == "__main__":
    main()

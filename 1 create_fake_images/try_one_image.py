"""Make ONE test image with Stable Diffusion 1.5 (standard decoder, no watermark).

Run from the df_detect folder with the project environment active:
    .\\ThesisData\\venv\\Scripts\\python.exe ".\\1 create_fake_images\\try_one_image.py"
    .\\ThesisData\\venv\\Scripts\\python.exe ".\\1 create_fake_images\\try_one_image.py" --prompt "a photo of a red barn in a snowy field" --seed 7

The image is saved to images\\fake\\test_sd15_seed<seed>.png and the settings
are printed so the image can be made again.
"""
import argparse
from pathlib import Path

import torch
from diffusers import StableDiffusionPipeline

HERE = Path(__file__).resolve().parents[1]  # df_detect
MODEL = HERE / "ThesisData" / "models" / "sd15"
OUT = HERE / "images" / "fake"

p = argparse.ArgumentParser()
p.add_argument("--prompt", default="a photo of a water buffalo standing in a grassy field")
p.add_argument("--seed", type=int, default=1)
p.add_argument("--steps", type=int, default=30)
args = p.parse_args()

print("Loading Stable Diffusion 1.5 from", MODEL)
pipe = StableDiffusionPipeline.from_pretrained(
    MODEL, torch_dtype=torch.float16, variant="fp16",
    safety_checker=None, requires_safety_checker=False,
).to("cuda")

gen = torch.Generator("cuda").manual_seed(args.seed)
print(f"Generating: prompt={args.prompt!r} seed={args.seed} steps={args.steps}")
image = pipe(args.prompt, num_inference_steps=args.steps, guidance_scale=7.5,
             height=512, width=512, generator=gen).images[0]

OUT.mkdir(parents=True, exist_ok=True)
path = OUT / f"test_sd15_seed{args.seed}.png"
image.save(path)
print("Saved", path)

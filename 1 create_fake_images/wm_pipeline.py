"""Shared helpers: load a Stable Diffusion pipeline whose VAE decoder is replaced
by Meta's Stable Signature watermarked decoder, and read the watermark back.

Stable Signature (Fernandez et al., ICCV 2023) releases one fine-tuned decoder
(sd2_decoder.pth, LDM key names) and a whitened 48-bit extractor. The key below
is the one Meta published for that decoder (README and decoding.ipynb).
"""
from pathlib import Path

import torch
from diffusers import StableDiffusionPipeline
from diffusers.loaders.single_file_utils import convert_ldm_vae_checkpoint

DF = Path(__file__).resolve().parents[1]          # df_detect
MODELS = DF / "ThesisData" / "models"
GENERATORS = {"sd15": MODELS / "sd15", "sd21base": MODELS / "sd21base"}
WM_DECODER = MODELS / "stable_signature" / "sd2_decoder.pth"
WM_EXTRACTOR = MODELS / "stable_signature" / "dec_48b_whit.torchscript.pt"
WM_KEY = "111010110101000001010111010011010100010000100111"
IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD = (0.229, 0.224, 0.225)


def load_watermarked_pipeline(name, device="cuda"):
    """Return the named SD pipeline (fp16) with the Stable Signature decoder."""
    pipe = StableDiffusionPipeline.from_pretrained(
        GENERATORS[name], torch_dtype=torch.float16, variant="fp16",
        safety_checker=None, requires_safety_checker=False)
    ldm = torch.load(WM_DECODER, map_location="cpu", weights_only=True)
    ldm = ldm.get("ldm_decoder", ldm)
    new = convert_ldm_vae_checkpoint(ldm, pipe.vae.config)
    dec_keys = {k for k in pipe.vae.state_dict() if k.startswith("decoder.")}
    missing = dec_keys - set(new)
    unexpected = set(new) - set(pipe.vae.state_dict())
    if missing or unexpected:
        raise RuntimeError(f"watermarked decoder does not fit {name}: "
                           f"missing {sorted(missing)[:5]}, unexpected {sorted(unexpected)[:5]}")
    pipe.vae.load_state_dict({k: v.to(torch.float16) for k, v in new.items()}, strict=False)
    return pipe.to(device)


class WatermarkReader:
    """Reads the 48-bit Stable Signature message from an image."""

    def __init__(self, device="cuda"):
        self.device = device
        self.net = torch.jit.load(str(WM_EXTRACTOR), map_location=device).eval()
        self.key = torch.tensor([c == "1" for c in WM_KEY], device=device)
        self.mean = torch.tensor(IMAGENET_MEAN, device=device).view(1, 3, 1, 1)
        self.std = torch.tensor(IMAGENET_STD, device=device).view(1, 3, 1, 1)

    @torch.no_grad()
    def bit_accuracy(self, pil_image):
        import numpy as np
        x = torch.from_numpy(np.asarray(pil_image.convert("RGB"), dtype="float32") / 255.0)
        x = x.permute(2, 0, 1).unsqueeze(0).to(self.device)
        bits = self.net((x - self.mean) / self.std)[0] > 0
        return float((bits == self.key).float().mean())

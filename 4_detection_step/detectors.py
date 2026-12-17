"""The three detectors, each behind the same small interface.

    det = Corvi23()                      # or AeroBlade(), StableSignature()
    det.score(pil_image)                 # one float for one image
    det.score_batch(x)                   # x: float tensor [B, 3, H, W], values 0..1

Each detector reports a raw score only. Decision thresholds are set later, at the
baseline (round 0). The direction of each score:

    AEROBLADE        aeroblade_distance  lower = more likely AI   (reconstruction error)
    Corvi23 (latent) corvi23_logit       higher = more likely AI  (0 is the model's own cut)
    Stable Signature stablesig_bits      higher = more likely AI  (bits of 48 that match the key)

score_batch works on tensors so the Square Attack (stage 7) can call the same code.

Sources:
- AEROBLADE (Ricker et al., CVPR 2024), ThesisData/code/aeroblade. Re-implemented here
  for one image at a time, following its image.py and distances.py: encode with each
  Stable Diffusion autoencoder (fp32, latent sampled with seed 1), decode, round the
  reconstruction to 8-bit, then the LPIPS VGG distance from the second layer
  ("lpips_vgg_2", the paper's default), averaged over the image. The score is the
  smallest distance over the autoencoders (the paper's "max" of negative distances).
  The paper's defaults use SD 1, SD 2 and Kandinsky 2.1 autoencoders; this study uses
  three: the SD 1.5 and SD 2.1 base autoencoders, and the SD 2.1 encoder with the
  Stable Signature watermarked decoder, which is the decoder that actually made the test
  fakes (added Dec 17: with only the two original decoders AEROBLADE caught about 1 in 10
  fakes and failed the 70 percent baseline rule; with all three it passed).
- Corvi23 (Corvi et al., ICASSP 2023), ThesisData/code/DMimageDetection/test_code,
  model Grag2021_latent: ResNet-50 (stride 1), ImageNet normalization, whole image, no
  crop, output logit (as in its main.py).
- Stable Signature (Fernandez et al., ICCV 2023): 48-bit extractor from
  1_create_fake_images/wm_pipeline.py.
"""
import importlib.util
import os
import sys
import warnings
from pathlib import Path

import numpy as np
import torch

DF = Path(__file__).resolve().parents[1]
MODELS = DF / "ThesisData" / "models"
CODE = DF / "ThesisData" / "code"
os.environ.setdefault("TORCH_HOME", str(MODELS / "torch"))   # LPIPS VGG weights live here
DEVICE = "cuda"
IMAGENET_MEAN = torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1)
IMAGENET_STD = torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1)


def to_tensor(pil_image):
    """PIL image -> float tensor [1, 3, H, W] with values 0..1."""
    a = np.asarray(pil_image.convert("RGB"), dtype=np.float32) / 255.0
    return torch.from_numpy(a).permute(2, 0, 1).unsqueeze(0)


class Detector:
    name = ""
    column = ""

    def score(self, pil_image):
        return float(self.score_batch(to_tensor(pil_image))[0])

    def score_batch(self, x):
        raise NotImplementedError


class AeroBlade(Detector):
    name = "AEROBLADE"
    column = "aeroblade_distance"
    AUTOENCODERS = ("sd15", "sd21base", "sd21base+watermarked decoder")

    def __init__(self, device=DEVICE):
        import lpips
        from diffusers import AutoencoderKL
        self.device = device
        load = lambda m: AutoencoderKL.from_pretrained(MODELS / m, subfolder="vae", variant="fp16",
                                                       torch_dtype=torch.float32)
        self.aes = [load("sd15"), load("sd21base"), self._watermarked(load("sd21base"))]
        self.aes = [ae.to(device).eval() for ae in self.aes]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            self.lpips = lpips.LPIPS(net="vgg", verbose=False).to(device).eval()
        self._normalize = lpips.normalize_tensor

    @staticmethod
    def _watermarked(ae):
        """SD 2.1 autoencoder with its decoder replaced by the Stable Signature watermarked
        decoder (the same swap the generator uses; 1_create_fake_images/wm_pipeline.py)."""
        sys.path.insert(0, str(DF / "1_create_fake_images"))
        from wm_pipeline import WM_DECODER
        from diffusers.loaders.single_file_utils import convert_ldm_vae_checkpoint
        ldm = torch.load(WM_DECODER, map_location="cpu", weights_only=True)
        ldm = ldm.get("ldm_decoder", ldm)
        new = convert_ldm_vae_checkpoint(ldm, ae.config)
        dec = {k for k in ae.state_dict() if k.startswith("decoder.")}
        if dec - set(new):
            raise RuntimeError("watermarked decoder does not fit the SD 2.1 autoencoder")
        ae.load_state_dict({k: v for k, v in new.items() if k in dec}, strict=False)
        return ae

    def _lpips_layer2(self, a, b):
        """Second-layer LPIPS VGG distance, averaged over the image (AEROBLADE's
        _PatchedLPIPS with spatial output, layer index 1, then the mean)."""
        m = self.lpips
        fa = m.net.forward(m.scaling_layer(a * 2 - 1))[1]
        fb = m.net.forward(m.scaling_layer(b * 2 - 1))[1]
        diff = (self._normalize(fa) - self._normalize(fb)) ** 2
        return m.lins[1](diff).mean((1, 2, 3))

    @torch.no_grad()
    def score_batch(self, x):
        x = x.to(self.device, torch.float32)
        best = None
        for ae in self.aes:
            g = torch.Generator(device="cpu").manual_seed(1)
            post = ae.encode(x * 2 - 1).latent_dist
            noise = torch.randn(post.mean.shape, generator=g).to(self.device)
            z = post.mean + post.std * noise
            rec = (ae.decode(z).sample / 2 + 0.5).clamp(0, 1)
            rec = torch.round(rec * 255) / 255                    # saved as 8-bit PNG in AEROBLADE
            d = self._lpips_layer2(x, rec)                        # "lpips_vgg_2"
            best = d if best is None else torch.minimum(best, d)
        return best.float().cpu()


class Corvi23(Detector):
    name = "Corvi23 (latent)"
    column = "corvi23_logit"
    WEIGHTS = MODELS / "corvi23" / "weights" / "Grag2021_latent" / "model_epoch_best.pth"

    def __init__(self, device=DEVICE):
        path = CODE / "DMimageDetection" / "test_code" / "networks" / "resnet_mod.py"
        spec = importlib.util.spec_from_file_location("corvi_resnet_mod", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.device = device
        self.net = mod.resnet50(num_classes=1, gap_size=1, stride0=1)
        state = torch.load(self.WEIGHTS, map_location="cpu", weights_only=True)["model"]
        self.net.load_state_dict(state)
        self.net = self.net.to(device).eval()

    @torch.no_grad()
    def score_batch(self, x):
        x = (x.to(self.device, torch.float32) - IMAGENET_MEAN.to(self.device)) / IMAGENET_STD.to(self.device)
        out = self.net(x)
        if out.ndim > 2:
            out = out.mean((2, 3))
        return out[:, 0].float().cpu()


class StableSignature(Detector):
    name = "Stable Signature"
    column = "stablesig_bits"

    def __init__(self, device=DEVICE):
        sys.path.insert(0, str(DF / "1_create_fake_images"))
        from wm_pipeline import WM_EXTRACTOR, WM_KEY
        self.device = device
        self.net = torch.jit.load(str(WM_EXTRACTOR), map_location=device).eval()
        self.key = torch.tensor([c == "1" for c in WM_KEY], device=device)

    @torch.no_grad()
    def score_batch(self, x):
        x = (x.to(self.device, torch.float32) - IMAGENET_MEAN.to(self.device)) / IMAGENET_STD.to(self.device)
        bits = self.net(x) > 0
        return (bits == self.key).sum(1).float().cpu()


ALL = (AeroBlade, Corvi23, StableSignature)

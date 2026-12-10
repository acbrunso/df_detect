"""Quick environment check: imports, GPU, and that each downloaded model file opens.
Also adds SHA-256 hashes of the unzipped Corvi23 weights to provenance.json.
Run from df_detect: ThesisData\\venv\\Scripts\\python.exe setup\\check_env.py
"""
import hashlib, importlib, json
from pathlib import Path

import torch

M = Path(__file__).resolve().parents[1] / "ThesisData" / "models"
PROV = Path(__file__).parent / "provenance.json"

for mod in ["diffusers", "transformers", "accelerate", "lpips", "skimage", "lifelines",
            "statsmodels", "scipy", "pandas", "safetensors"]:
    m = importlib.import_module(mod)
    print(f"{mod:13s} {getattr(m, '__version__', '?')}")

print("torch", torch.__version__, "CUDA", torch.version.cuda, "GPU:", torch.cuda.get_device_name(0))
x = torch.randn(1024, 1024, device="cuda", dtype=torch.float16)
print("GPU matmul ok:", float((x @ x).float().abs().mean()) > 0)

dec = torch.load(M / "stable_signature/sd2_decoder.pth", map_location="cpu", weights_only=False)
print("Stable Signature decoder keys:", list(dec.keys())[:3])
ext = torch.jit.load(str(M / "stable_signature/dec_48b_whit.torchscript.pt"), map_location="cuda")
print("Stable Signature extractor output shape:", tuple(ext(torch.zeros(1, 3, 256, 256, device="cuda")).shape))

prov = json.loads(PROV.read_text(encoding="utf-8"))
for name in ("Grag2021_latent", "Grag2021_progan"):
    p = M / "corvi23/weights" / name / "model_epoch_best.pth"
    sd = torch.load(p, map_location="cpu", weights_only=False)
    print(f"Corvi23 {name}: top-level keys {list(sd.keys())[:3]}")
    prov["files"][f"corvi23/weights/{name}/model_epoch_best.pth"] = {
        "source": "unzipped from corvi23/weights.zip", "path": str(p),
        "bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
PROV.write_text(json.dumps(prov, indent=2), encoding="utf-8")
print("all checks passed")

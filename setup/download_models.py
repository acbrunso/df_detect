"""Download the Phase 1 models and reference code into df_detect\\ThesisData (git-ignored) and record
provenance (source URL, revision, SHA-256) in setup/provenance.json.

Run from df_detect:  ThesisData\\venv\\Scripts\\python.exe setup\\download_models.py
Safe to re-run: files already present are kept and re-hashed.
"""
import hashlib, json, subprocess, sys, urllib.request
from datetime import datetime, timezone
from pathlib import Path

from huggingface_hub import HfApi, snapshot_download

DATA = Path(__file__).resolve().parents[1] / "ThesisData"
MODELS, CODE = DATA / "models", DATA / "code"
PROV = Path(__file__).parent / "provenance.json"

HF_MODELS = {
    "sd15": ("stable-diffusion-v1-5/stable-diffusion-v1-5", "CreativeML OpenRAIL-M"),
    "sd21base": ("sd2-community/stable-diffusion-2-1-base", "CreativeML Open RAIL++-M"),
}
# Diffusers configs + fp16 UNet/text encoder + both VAE precisions. No safety checker.
HF_PATTERNS = [
    "model_index.json", "*/config.json", "scheduler/*", "tokenizer/*",
    "feature_extractor/*", "unet/diffusion_pytorch_model.fp16.safetensors",
    "text_encoder/model.fp16.safetensors", "vae/diffusion_pytorch_model.safetensors",
    "vae/diffusion_pytorch_model.fp16.safetensors", "README.md",
]
URL_FILES = {
    "stable_signature/sd2_decoder.pth":
        ("https://dl.fbaipublicfiles.com/ssl_watermarking/sd2_decoder.pth", "CC BY-NC 4.0"),
    "stable_signature/dec_48b_whit.torchscript.pt":
        ("https://dl.fbaipublicfiles.com/ssl_watermarking/dec_48b_whit.torchscript.pt", "CC BY-NC 4.0"),
    "corvi23/weights.zip":
        ("https://drive.usercontent.google.com/download?id=1sAoAuOGCWS4dAMBhDkRHgBf4SgBgvkVf&export=download&confirm=t",
         "Apache-2.0"),
}
REPOS = {
    "stable_signature": ("https://github.com/facebookresearch/stable_signature", "CC BY-NC 4.0 (src/ldm, src/taming MIT)"),
    "DMimageDetection": ("https://github.com/grip-unina/DMimageDetection", "Apache-2.0"),
    "aeroblade": ("https://github.com/jonasricker/aeroblade", "no license file"),
    "square-attack": ("https://github.com/max-andr/square-attack", "BSD-3-Clause (LICENSE file)"),
    # Note: square-attack's metrics/ folder has file names Windows cannot hold
    # (colons); its checkout was completed without metrics/ (results logs only).
}


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def main():
    prov = {"recorded_utc": datetime.now(timezone.utc).isoformat(), "models": {}, "files": {}, "code": {}}
    api = HfApi()
    for name, (repo, lic) in HF_MODELS.items():
        rev = api.model_info(repo).sha
        dest = MODELS / name
        snapshot_download(repo, revision=rev, local_dir=dest, allow_patterns=HF_PATTERNS)
        files = {str(p.relative_to(dest)).replace("\\", "/"): sha256(p)
                 for p in sorted(dest.rglob("*")) if p.is_file() and ".cache" not in p.parts}
        prov["models"][name] = {"source": f"https://huggingface.co/{repo}", "revision": rev,
                                "license": lic, "path": str(dest), "sha256": files}
        print("done", name, rev, flush=True)
    for rel, (url, lic) in URL_FILES.items():
        dest = MODELS / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists():
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=600) as r, open(dest, "wb") as f:
                while chunk := r.read(1 << 22):
                    f.write(chunk)
        prov["files"][rel] = {"source": url, "license": lic, "path": str(dest),
                              "bytes": dest.stat().st_size, "sha256": sha256(dest)}
        print("done", rel, dest.stat().st_size, flush=True)
    CODE.mkdir(parents=True, exist_ok=True)
    for name, (url, lic) in REPOS.items():
        dest = CODE / name
        if not dest.exists():
            subprocess.run(["git", "clone", "--quiet", url, str(dest)], check=True)
        commit = subprocess.run(["git", "-C", str(dest), "rev-parse", "HEAD"],
                                capture_output=True, text=True, check=True).stdout.strip()
        prov["code"][name] = {"source": url, "commit": commit, "license": lic, "path": str(dest)}
        print("done", name, commit, flush=True)
    PROV.write_text(json.dumps(prov, indent=2), encoding="utf-8")
    print("wrote", PROV)


if __name__ == "__main__":
    sys.exit(main())

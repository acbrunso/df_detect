"""Read-only check of downloaded model files.

1. Recompute each file's SHA-256 and compare with setup/provenance.json.
2. For Hugging Face files, compare with the SHA-256 the source repo publishes
   (LFS metadata) and with independent copies of the same model.
3. For pickle-based files (.pth, .pt), list the Python globals the pickle
   references and test torch.load(weights_only=True), which refuses code.
Writes setup/hash_check.json and prints a summary.
"""
import hashlib, io, json, pickletools, zipfile
from pathlib import Path

import torch
from huggingface_hub import HfApi

HERE = Path(__file__).parent
prov = json.loads((HERE / "provenance.json").read_text(encoding="utf-8"))
api = HfApi()

CROSS = {  # independent copies to compare against
    "sd15": ["sd-legacy/stable-diffusion-v1-5", "runwayml/stable-diffusion-v1-5",
             "benjamin-paine/stable-diffusion-v1-5", "Jinstudio/stable-diffusion-v1-5",
             "flishh/stable-diffusion-v1-5"],
    "sd21base": ["stabilityai/stable-diffusion-2-1-base", "Manojb/stable-diffusion-2-1-base",
                 "mrvaiper/stable-diffusion-2-1-base", "webui/stable-diffusion-2-1-base"],
}


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def lfs_hashes(repo, rev=None):
    try:
        info = api.model_info(repo, revision=rev, files_metadata=True)
    except Exception as e:  # noqa: BLE001
        return None, type(e).__name__
    return {s.rfilename: (s.lfs.sha256 if s.lfs else None) for s in info.siblings}, info.sha


def pickle_globals(path):
    out = set()
    def scan(data):
        try:
            for op, arg, _ in pickletools.genops(io.BytesIO(data)):
                if op.name in ("GLOBAL", "INST"):
                    out.add(str(arg).replace(" ", "."))
                elif op.name == "STACK_GLOBAL":
                    out.add("STACK_GLOBAL")
        except Exception:  # noqa: BLE001
            pass
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                if n.endswith(".pkl"):
                    scan(z.read(n))
    else:
        scan(Path(path).read_bytes())
    return sorted(out)


report = {"models": {}, "files": {}}
for name, m in prov["models"].items():
    pub, rev = lfs_hashes(m["source"].split("huggingface.co/")[1], m["revision"])
    others = {r: lfs_hashes(r)[0] for r in CROSS[name]}
    rows = {}
    for rel, recorded in m["sha256"].items():
        p = Path(m["path"]) / rel
        now = sha(p)
        pub_h = (pub or {}).get(rel)
        rows[rel] = {
            "format": "safetensors" if rel.endswith(".safetensors") else "text/json",
            "unchanged_since_download": now == recorded,
            "matches_source_repo": None if pub_h is None else pub_h == now,
            "independent_copies_matching": [r for r, h in others.items() if h and h.get(rel) == now],
            "independent_copies_with_file": [r for r, h in others.items() if h and h.get(rel)],
        }
    report["models"][name] = {"source": m["source"], "revision": m["revision"],
                              "unreachable_copies": [r for r, h in others.items() if h is None],
                              "files": rows}

for rel, f in prov["files"].items():
    p = Path(f["path"])
    entry = {"unchanged_since_download": sha(p) == f["sha256"], "published_hash": None}
    if p.suffix in (".pth", ".pt"):
        entry["format"] = "torchscript (zip + pickle)" if "torchscript" in p.name else "pickle (.pth)"
        entry["pickle_globals"] = pickle_globals(p)
        if "torchscript" not in p.name:
            try:
                torch.load(p, map_location="cpu", weights_only=True)
                entry["weights_only_load"] = "ok"
            except Exception as e:  # noqa: BLE001
                entry["weights_only_load"] = f"refused: {str(e).splitlines()[0][:200]}"
    else:
        entry["format"] = "zip archive"
    report["files"][rel] = entry

(HERE / "hash_check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

for name, m in report["models"].items():
    big = {k: v for k, v in m["files"].items() if v["format"] == "safetensors"}
    print(f"\n{name}  (unreachable copies: {m['unreachable_copies']})")
    for k, v in big.items():
        print(f"  {k}: unchanged={v['unchanged_since_download']} source={v['matches_source_repo']} "
              f"copies_match={len(v['independent_copies_matching'])}/{len(v['independent_copies_with_file'])} "
              f"{v['independent_copies_matching']}")
    small = [v for v in m["files"].values() if v["format"] != "safetensors"]
    print(f"  {len(small)} config/text files: all unchanged={all(v['unchanged_since_download'] for v in small)}")
print()
for k, v in report["files"].items():
    print(k, json.dumps(v))

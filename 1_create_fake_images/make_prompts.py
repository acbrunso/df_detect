"""Make one short Stable Diffusion prompt per real photo.

Source: Open Images Localized Narratives captions (Pont-Tuset et al., ECCV 2020,
CC BY 4.0) in ThesisData/source. For each real photo in the manifest:
  1. take its first caption;
  2. remove spoken filler ("In this image I can see", "we can see", ...);
  3. keep whole sentences up to the CLIP limit (75 tokens incl. the prefix);
  4. prefix "A color photograph: " so the generator aims for a color camera photo
     (without "color", subjects such as tanks or old aircraft often came out black and
     white, while the real photos are almost all in color; changed Dec 13).
Each photo is assigned a generator (2,500 SD 1.5, 2,500 SD 2.1 base, shuffled
with a fixed seed) and its own seed.

Run from df_detect:
    .\\ThesisData\\venv\\Scripts\\python.exe .\\1_create_fake_images\\make_prompts.py
Writes images/metadata/prompts.csv.
"""
import csv, json, random, re
from pathlib import Path

from transformers import CLIPTokenizer

DF = Path(__file__).resolve().parents[1]
IMAGES = DF / "images"
OUT = IMAGES / "metadata" / "prompts.csv"
SPLIT_SEED = 20261210
SEED_BASE = 100000
MAX_TOKENS = 75
PREFIX = "A color photograph: "

FILLER = [
    r"^in (this|the) (image|picture|photo|photograph|pic),?\s*",
    r"^(this|it) (is|looks like) (a |an )?(image|picture|photo|photograph) of\s*",
    r"^(i|we) can (see|observe|find|notice)\s*",
    r"^we can see\s*", r"^i can see\s*", r"^we see\s*", r"^i see\s*",
    r"^there (is|are)\s*", r"^(it|this) is\s*", r"^here\s*",
    r"^(i|we) can also see\s*", r"^also\s*", r"^,\s*",
]
MID_FILLER = re.compile(
    r"\b(i|we) (can|could) (also )?(see|observe|find|notice|say)( that)?\b,?\s*"
    r"|\b(this|the) (image|picture|photo|photograph|pic) (consists of|contains|shows|depicts|is about)\b\s*"
    r"|\bas in the (image|picture)\b,?\s*"
    r"|\bof (this|the) (image|picture|photo|pic)\b"
    r"|\bin (this|the) (image|picture|photo|pic)\b,?\s*"
    r"|\bit seems like\b\s*", re.I)


def clean(caption):
    s = " ".join(caption.split())
    sentences = re.split(r"(?<=[.!?])\s+", s)
    out = []
    for sent in sentences:
        t = sent.strip()
        changed = True
        while changed:
            changed = False
            for pat in FILLER:
                new = re.sub(pat, "", t, flags=re.I)
                if new != t:
                    t, changed = new.strip(), True
        t = MID_FILLER.sub("", t)
        t = re.sub(r"\s+([,.])", r"\1", t).strip(" ,")
        t = re.sub(r"\s{2,}", " ", t).strip(" ,")
        if t:
            out.append(t)
    return out


def build_prompt(caption, tok):
    sents = clean(caption)
    if not sents:
        return None
    prompt = ""
    for sent in sents:
        sent = sent[0].lower() + sent[1:]
        trial = (prompt + " " + sent).strip() if prompt else sent
        if len(tok(PREFIX + trial.rstrip(" ,;.") + ".").input_ids) - 2 > MAX_TOKENS:
            break
        prompt = trial
    if not prompt:  # first sentence alone is too long: cut by words
        words = sents[0].split()
        while words and len(tok(PREFIX + " ".join(words) + ".").input_ids) - 2 > MAX_TOKENS:
            words.pop()
        prompt = " ".join(words)
        prompt = prompt[0].lower() + prompt[1:]
    prompt = prompt.rstrip(" ,;")
    if not prompt.endswith("."):
        prompt += "."
    return PREFIX + prompt


def main():
    tok = CLIPTokenizer.from_pretrained(DF / "ThesisData" / "models" / "sd15" / "tokenizer")
    caps = {}
    for n in ("open_images_validation_captions.jsonl", "open_images_test_captions.jsonl"):
        for line in open(DF / "ThesisData" / "source" / n, encoding="utf-8"):
            r = json.loads(line)
            caps.setdefault(r["image_id"], r["caption"])  # first caption only
    real = [r["ImageID"] for r in csv.DictReader(
        open(IMAGES / "metadata" / "real_images_manifest.csv", encoding="utf-8"))]

    gens = ["sd15"] * (len(real) // 2) + ["sd21base"] * (len(real) - len(real) // 2)
    random.Random(SPLIT_SEED).shuffle(gens)

    rows, failed = [], []
    for i, (iid, gen) in enumerate(zip(real, gens)):
        cap = caps.get(iid)
        prompt = build_prompt(cap, tok) if cap else None
        if not prompt:
            failed.append(iid); continue
        seed = SEED_BASE + i
        rows.append({"fake_id": f"fake_{i:05d}", "real_ImageID": iid, "generator": gen,
                     "seed": seed, "prompt": prompt,
                     "prompt_tokens": len(tok(prompt).input_ids) - 2,
                     "caption_words": len(cap.split())})
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    n15 = sum(r["generator"] == "sd15" for r in rows)
    print(f"wrote {len(rows)} prompts to {OUT} (SD 1.5: {n15}, SD 2.1 base: {len(rows) - n15})")
    print(f"longest prompt: {max(r['prompt_tokens'] for r in rows)} tokens; no prompt made for {len(failed)}: {failed[:10]}")
    for r in rows[:5]:
        print(" -", r["prompt"])


if __name__ == "__main__":
    main()

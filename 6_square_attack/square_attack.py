"""Stage 7: the Square Attack, round by round, against each detector.

Method: the Linf Square Attack of Andriushchenko et al. (ECCV 2020), ported from the
authors' code (ThesisData/code/square-attack/attack.py, square_attack_linf, BSD-3) to
work on GPU tensors and on this study's detectors. The attacker sees only each
detector's score (scores-only access through 4_detection_step/detectors.py).

Settings (fixed for all three detectors):
    eps          8/255 per pixel (Linf)
    SSIM         every accepted change must keep SSIM >= 0.95 with the original fake
    round        100 tries per image
    rounds       up to 10 (1,000 tries per image at most)
    p_init       0.05, the authors' ImageNet Linf value, with their schedule scaled to
                 1,000 tries (the square shrinks as the attack goes on)
    early stop   a detector's trial stops once its accuracy falls below 50 percent

Which images: only the fakes a detector caught at round 0 (baseline_flags.csv). A fake
counts as a "successful evasion" once the detector no longer calls it AI; it then drops out
and is saved to images/adversarial/<detector>/evaded at that moment. Fakes still caught when
the attack ends are saved, as the attack left them, to images/adversarial/<detector>/caught.
Fakes a detector missed at round 0 are never attacked and are in neither folder.
Real photos are never changed, so the false alarm rate stays at its round 0 value.

The quantity minimized for each detector (the "margin"; above 0 = still caught):
    AEROBLADE         cutoff - aeroblade_distance     (raise the rebuild error)
    Corvi23           corvi23_logit - 0               (lower the logit)
    Stable Signature  stablesig_bits - 40.5           (break watermark bits)

Each try changes one random square of the image to +eps or -eps per color channel, as
in the authors' code. The first try is the authors' start: vertical stripes of +-eps
over the whole image. If that start breaks the SSIM limit for an image, that image
starts from the original instead. A try whose SSIM would fall below 0.95 is rejected
without asking the detector, and it still counts as one of the round's 100 tries.
A change is kept if the margin goes down or stays equal (equal is allowed so the attack
can move across flat stretches of the watermark's whole-bit score; the authors' code
keeps only strict improvements, which for continuous scores is the same in practice).

Accuracy per round is balanced: (detection rate + (1 - false alarm rate)) / 2. With 500
real and 500 fake images per trial this equals plain accuracy.

Resumable: progress is saved after every round in images/attack_state. Rerun the same
command to continue.

Run from df_detect:
    .\\ThesisData\\venv\\Scripts\\python.exe .\\6_square_attack\\square_attack.py
Options:
    --limit 1          only fake_00000 (and its own real photo, for accuracy)
    --detector NAME    aeroblade, corvi23 or stablesig (default: all three, in turn)
    --trial T          one trial only (default: all trials)
    --per-trial N      attack only N fakes per trial (N/2 per generator), to save time
    --batch N          images scored at once (default: 8 for AEROBLADE, 32 otherwise)
"""
import argparse, csv, json, math, sys, time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image

DF = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DF / "4_detection_step"))
from detectors import AeroBlade, Corvi23, StableSignature, to_tensor  # noqa: E402

META = DF / "images" / "metadata"
PREP = DF / "images" / "prepared"
ADV = DF / "images" / "adversarial"
STATE = DF / "images" / "attack_state"
EPS, SSIM_MIN, QUERIES, ROUNDS, P_INIT, STOP_ACC, SEED = 8 / 255, 0.95, 100, 10, 0.05, 0.50, 20261210

DETS = {  # key: (class, name in baseline_cutoffs.json, flag column, margin(score, cutoff))
    "aeroblade": (AeroBlade, "AEROBLADE", "aeroblade_flag", lambda s, c: c - s),
    "corvi23": (Corvi23, "Corvi23", "corvi23_flag", lambda s, c: s - c),
    "stablesig": (StableSignature, "Stable Signature", "stablesig_flag", lambda s, c: s - (c - 0.5)),
}


def p_selection(p_init, it, n_iters):
    """The authors' schedule for the square size (fraction of the image changed)."""
    it = int(it / n_iters * 10000)
    for lim, div in ((10, 1), (50, 2), (200, 4), (500, 8), (1000, 16), (2000, 32),
                     (4000, 64), (6000, 128), (8000, 256), (10000, 512)):
        if it <= lim:
            return p_init / div
    return p_init


_WIN = None


def ssim(a, b):
    """SSIM (Wang et al. 2004): Gaussian window 11, sigma 1.5, per color channel, then averaged.
    a, b: [B, 3, H, W] tensors 0..1 on the same device. Returns [B]."""
    global _WIN
    if _WIN is None or _WIN.device != a.device:
        g = torch.exp(-((torch.arange(11, device=a.device) - 5.0) ** 2) / (2 * 1.5 ** 2))
        g = (g / g.sum())[:, None] @ (g / g.sum())[None, :]
        _WIN = g.expand(3, 1, 11, 11).contiguous()
    c1, c2 = 0.01 ** 2, 0.03 ** 2
    f = lambda x: F.conv2d(x, _WIN, groups=3)  # noqa: E731
    mu_a, mu_b = f(a), f(b)
    s_aa, s_bb, s_ab = f(a * a) - mu_a ** 2, f(b * b) - mu_b ** 2, f(a * b) - mu_a * mu_b
    m = ((2 * mu_a * mu_b + c1) * (2 * s_ab + c2)) / ((mu_a ** 2 + mu_b ** 2 + c1) * (s_aa + s_bb + c2))
    return m.mean((1, 2, 3))


def load(path):
    return to_tensor(Image.open(path))[0]


def save_png(x, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    a = (x.clamp(0, 1) * 255).round().byte().permute(1, 2, 0).cpu().numpy()
    Image.fromarray(a).save(path)


class Scorer:
    def __init__(self, det, margin_fn, cutoff, batch):
        self.det, self.margin_fn, self.cutoff, self.batch = det, margin_fn, cutoff, batch

    def margins(self, x):
        out = [self.det.score_batch(x[i:i + self.batch]) for i in range(0, len(x), self.batch)]
        return self.margin_fn(torch.cat(out).double(), self.cutoff)


def attack_one(key, trial, fakes, reals_tn, n_real, scorer, scores0, args, log_rows):
    """Attack one detector on one trial. fakes: list of fake ids caught at round 0."""
    sdir = STATE / key / f"trial_{int(trial):02d}"
    sdir.mkdir(parents=True, exist_ok=True)
    meta_p, arr_p = sdir / "log.json", sdir / "state.pt"
    n_fake_total = args.n_fake_in_trial[trial]
    caught0 = len(fakes)

    if meta_p.exists():
        meta = json.loads(meta_p.read_text())
        if meta["finished"]:
            print(f"  trial {trial}: already finished, skipped")
            return
        st = torch.load(arr_p, weights_only=False)  # our own file, written below
        rng = np.random.default_rng()
        rng.bit_generator.state = st["rng"]
        x_best, margin, queries, evaded_round, ssim_now = (st["x_best"].float() / 255, st["margin"],
                                                          st["queries"], st["evaded_round"], st["ssim"])
        print(f"  trial {trial}: resuming after round {meta['round']}")
    else:
        rng = np.random.default_rng([SEED, list(DETS).index(key), int(trial)])
        meta = {"detector": key, "trial": trial, "fakes": fakes, "round": 0, "finished": False,
                "stopped_early": False, "rounds": [], "start_from_original": []}
        x_best = margin = queries = evaded_round = ssim_now = None

    x = torch.stack([load(PREP / "fake" / f"{f}.jpg") for f in fakes])  # originals, CPU
    n, c, h, w = x.shape
    n_iters = ROUNDS * QUERIES
    dev = "cuda"

    def acc_of(still_caught):
        det_rate = still_caught / n_fake_total if n_fake_total else 0.0
        fa = 1 - reals_tn / n_real if n_real else 0.0
        return det_rate, fa, (det_rate + 1 - fa) / 2

    if x_best is None:
        # Round 0 row, then the authors' start: vertical stripes of +-eps.
        d, fa, acc = acc_of(caught0)
        meta["rounds"].append({"round": 0, "tries_per_image": 0, "fakes_caught": caught0,
                               "successful_evasions": 0,
                               "detection_rate": d, "false_alarm_rate": fa, "accuracy": acc, "seconds": 0})
        t0 = time.time()
        init = torch.from_numpy(rng.choice([-EPS, EPS], size=[n, c, 1, w])).float()
        x_init = (x + init).clamp(0, 1)
        s = torch.cat([ssim(x_init[i:i + 32].to(dev), x[i:i + 32].to(dev)).cpu() for i in range(0, n, 32)])
        ok = s >= SSIM_MIN
        x_best = torch.where(ok[:, None, None, None], x_init, x)
        margin = torch.tensor([scores0[f] for f in fakes], dtype=torch.float64)
        if ok.any():
            margin[ok] = scorer.margins(x_init[ok])
        ssim_now = torch.where(ok, s, torch.ones(n))
        meta["start_from_original"] = [f for f, k in zip(fakes, ok) if not k]
        queries = torch.ones(n, dtype=torch.long)
        evaded_round = torch.zeros(n, dtype=torch.long)  # 0 = no successful evasion yet
        first_round_start = 1
        meta["init_seconds"] = time.time() - t0
    else:
        first_round_start = 0

    start_round = meta["round"] + 1
    for rnd in range(start_round, ROUNDS + 1):
        t0 = time.time()
        it_start = (rnd - 1) * QUERIES
        for it in range(it_start + (first_round_start if rnd == start_round else 0), it_start + QUERIES):
            active = (margin > 0).nonzero().flatten()
            if len(active) == 0:
                break
            p = p_selection(P_INIT, it, n_iters)
            s_side = min(max(int(round(math.sqrt(p * h * w))), 1), h - 1)
            xa, xb = x[active], x_best[active]
            deltas = xb - xa
            for j in range(len(active)):
                ch, cw = rng.integers(0, h - s_side), rng.integers(0, w - s_side)
                win_x = xa[j, :, ch:ch + s_side, cw:cw + s_side]
                win_b = xb[j, :, ch:ch + s_side, cw:cw + s_side]
                while True:  # as in the authors' code: make sure the square actually changes something
                    new = torch.from_numpy(rng.choice([-EPS, EPS], size=[c, 1, 1])).float()
                    deltas[j, :, ch:ch + s_side, cw:cw + s_side] = new
                    if not torch.all(((win_x + new).clamp(0, 1) - win_b).abs() < 1e-7):
                        break
            x_new = (xa + deltas).clamp(0, 1)
            s_new = torch.cat([ssim(x_new[i:i + 32].to(dev), xa[i:i + 32].to(dev)).cpu()
                               for i in range(0, len(active), 32)])
            feasible = s_new >= SSIM_MIN
            queries[active] += 1
            if feasible.any():
                m_new = torch.full((len(active),), float("inf"), dtype=torch.float64)
                m_new[feasible] = scorer.margins(x_new[feasible])
                keep = feasible & (m_new <= margin[active])
                idx = active[keep]
                x_best[idx] = x_new[keep]
                margin[idx] = m_new[keep]
                ssim_now[idx] = s_new[keep]
        # End of round: which fakes are now successful evasions?
        newly = (margin <= 0) & (evaded_round == 0)
        evaded_round[newly] = rnd
        for i in newly.nonzero().flatten().tolist():
            save_png(x_best[i], ADV / key / "evaded" / f"{fakes[i]}.png")
        still = int((margin > 0).sum())
        d, fa, acc = acc_of(still)
        secs = time.time() - t0 + (meta.pop("init_seconds", 0) if rnd == 1 else 0)
        meta["rounds"].append({"round": rnd, "tries_per_image": rnd * QUERIES, "fakes_caught": still,
                               "successful_evasions": caught0 - still,
                               "detection_rate": d, "false_alarm_rate": fa, "accuracy": acc,
                               "seconds": round(secs, 1)})
        meta["round"] = rnd
        print(f"  trial {trial} round {rnd}: {caught0 - still} successful evasions so far, "
              f"{still} of {caught0} fakes still caught, "
              f"accuracy {acc:.1%}, {secs:.0f} s")
        done = still == 0 or rnd == ROUNDS or acc < STOP_ACC
        meta["stopped_early"] = bool(acc < STOP_ACC and still > 0 and rnd < ROUNDS)
        if done:
            for i in (margin > 0).nonzero().flatten().tolist():   # final versions of the rest
                save_png(x_best[i], ADV / key / "caught" / f"{fakes[i]}.png")
            meta["finished"] = True
        meta["images"] = [{"fake": f, "round_evaded": int(br) or "", "tries_used": int(q),
                           "final_margin": round(float(m), 6), "ssim": round(float(s), 4),
                           "start_from_original": int(f in meta["start_from_original"])}
                          for f, br, q, m, s in zip(fakes, evaded_round, queries, margin, ssim_now)]
        torch.save({"x_best": (x_best * 255).round().byte(), "margin": margin, "queries": queries,
                    "evaded_round": evaded_round, "ssim": ssim_now, "rng": rng.bit_generator.state}, arr_p)
        meta_p.write_text(json.dumps(meta, indent=1))
        write_logs()
        if done:
            break
        first_round_start = 0


def write_logs():
    """Rebuild attack_rounds.csv and attack_images.csv from every saved log."""
    rounds, images = [], []
    for p in sorted(STATE.glob("*/trial_*/log.json")):
        m = json.loads(p.read_text())
        for r in m["rounds"]:
            rounds.append({"detector": m["detector"], "trial": m["trial"], **r,
                           "stopped_early": int(m["stopped_early"]), "finished": int(m["finished"])})
        for i in m.get("images", []):
            images.append({"detector": m["detector"], "trial": m["trial"], **i})
    for name, data in (("attack_rounds.csv", rounds), ("attack_images.csv", images)):
        if data:
            with open(META / name, "w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=list(data[0]))
                w.writeheader()
                w.writerows(data)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--fakes", default=None, help="only these fakes, e.g. fake_03349,fake_00511 (and their own real photos)")
    ap.add_argument("--detector", choices=list(DETS), default=None)
    ap.add_argument("--trial", default=None)
    ap.add_argument("--per-trial", type=int, default=None)
    ap.add_argument("--batch", type=int, default=None)
    args = ap.parse_args()

    cut_p, flag_p = META / "baseline_cutoffs.json", META / "baseline_flags.csv"
    if not cut_p.exists() or not flag_p.exists():
        print("No baseline found. Run 5_baseline\\baseline.py first.")
        return
    cutoffs = json.loads(cut_p.read_text())["cutoffs"]
    flags = {r["file"][:-4]: r for r in csv.DictReader(open(flag_p, encoding="utf-8"))}
    scores = {r["file"][:-4]: r for r in csv.DictReader(open(META / "detector_scores.csv", encoding="utf-8"))}
    plan = list(csv.DictReader(open(META / "trials.csv", encoding="utf-8")))
    wanted = set(args.fakes.replace(" ", "").split(",")) if args.fakes else None
    if any(c["placeholder"] for c in cutoffs.values()):
        if not (args.limit or wanted):
            print("The baseline used a PLACEHOLDER cutoff. Run the full baseline before the full attack "
                  "(or use --limit 1 or --fakes to test).")
            return
        print("Note: the baseline cutoff is a PLACEHOLDER (one-pair test). Results only show the mechanics.\n")

    fakes_by_trial, reals_by_trial = {}, {}
    for r in plan:
        if r["id"] in flags:
            (fakes_by_trial if r["kind"] == "fake" else reals_by_trial).setdefault(r["trial"], []).append(r)
    if args.limit or wanted:
        chosen = sorted((r for rs in fakes_by_trial.values() for r in rs if not wanted or r["id"] in wanted),
                        key=lambda r: r["id"])[:args.limit]
        pair_ids = {r["pair"] for r in chosen}
        fakes_by_trial = {}
        for r in chosen:
            fakes_by_trial.setdefault(r["trial"], []).append(r)
        reals_by_trial = {t: [r for r in rs if r["id"] in pair_ids] for t, rs in reals_by_trial.items()}
    elif args.per_trial:
        for t, rs in fakes_by_trial.items():
            half = args.per_trial // 2
            fakes_by_trial[t] = [r for g in ("sd15", "sd21base")
                                 for r in sorted((x for x in rs if x["generator"] == g), key=lambda x: x["id"])[:half]]
    if args.trial:
        fakes_by_trial = {t: v for t, v in fakes_by_trial.items() if t == args.trial}
    args.n_fake_in_trial = {t: len(v) for t, v in fakes_by_trial.items()}

    for key in ([args.detector] if args.detector else list(DETS)):
        cls, cname, flag, margin_fn = DETS[key]
        print(f"\n{cname}: loading")
        det = cls()
        scorer = Scorer(det, margin_fn, float(cutoffs[cname]["cutoff"]),
                        args.batch or (8 if key == "aeroblade" else 32))
        col = cls.column
        for t in sorted(fakes_by_trial, key=int):
            caught = [r["id"] for r in fakes_by_trial[t] if flags[r["id"]][flag] == "1"]
            reals = reals_by_trial.get(t, [])
            tn = sum(flags[r["id"]][flag] == "0" for r in reals)
            s0 = {f: float(margin_fn(torch.tensor(float(scores[f][col]), dtype=torch.float64),
                                     float(cutoffs[cname]["cutoff"]))) for f in caught}
            print(f" trial {t}: {len(caught)} of {len(fakes_by_trial[t])} fakes caught at round 0")
            if caught:
                attack_one(key, t, caught, tn, len(reals), scorer, s0, args, None)
        del det, scorer
        torch.cuda.empty_cache()
    write_logs()
    print(f"\nsaved attack_rounds.csv and attack_images.csv in {META}; images in {ADV}")


if __name__ == "__main__":
    main()

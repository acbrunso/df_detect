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
    early stop   a detector's trial ends once its accuracy falls below 50 percent (applied
                 when the results are summarized; each fake is attacked on its own)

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

Incremental and resumable: each fake's attack is saved on its own after every round in
images/attack_state/<detector>/<fake>.json, with its own random stream, so new fakes can be
added in later runs without changing earlier results. Fakes already finished are skipped.
attack_rounds.csv and attack_images.csv are rebuilt every time from all saved fakes, using
the current baseline. If a cutoff changes (the AEROBLADE placeholder can, until trial 1 is
fully scored), that detector's fakes are attacked again with the new cutoff.

Run from df_detect:
    .\\ThesisData\\venv\\Scripts\\python.exe .\\6_square_attack\\square_attack.py
Options:
    --limit N          only the first N fakes in the baseline
    --fakes LIST       only these fakes, e.g. fake_03349,fake_03801
    --detector NAME    aeroblade, corvi23 or stablesig (default: all three, in turn)
    --trial T          one trial only (default: all trials)
    --per-trial N      attack only N fakes per trial (N/2 per generator), to save time
    --batch N          images scored at once (default: 32 for Stable Signature, 8 otherwise;
                       Corvi23 at 32 filled the 16 GB GPU and slowed to a crawl)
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




def fake_paths(key, fake):
    d = STATE / key
    return d / f"{fake}.json", d / f"{fake}.pt"


def read_record(key, fake):
    p = fake_paths(key, fake)[0]
    return json.loads(p.read_text()) if p.exists() else None


def clear_fake(key, fake):
    """Forget one fake's attack against one detector (its record, progress and images)."""
    for p in fake_paths(key, fake) + (ADV / key / "evaded" / f"{fake}.png", ADV / key / "caught" / f"{fake}.png"):
        if p.exists():
            p.unlink()


def fake_rng(key, fake):
    """Each fake has its own random stream, so its attack is the same whichever other fakes
    are attacked alongside it, and new fakes can be added later without changing old results."""
    return np.random.default_rng([SEED, list(DETS).index(key), int(fake.split("_")[1])])


def attack_fakes(key, todo, scorer, cutoff):
    """Attack one detector on a list of fakes (dicts: id, trial, margin0), round by round.
    Each fake runs until its successful evasion or all 10 rounds, and its progress is saved
    after every round in images/attack_state/<detector>/<fake>.json (+ .pt while unfinished)."""
    todo = [t for t in todo if not (read_record(key, t["id"]) or {}).get("finished")]  # finished: skip
    if not todo:
        return
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    n_iters = ROUNDS * QUERIES
    fakes = [t["id"] for t in todo]
    x = torch.stack([load(PREP / "fake" / f"{f}.jpg") for f in fakes])  # originals, CPU
    n, c, h, w = x.shape
    rngs, recs = [], []
    x_best, margin = x.clone(), torch.zeros(n, dtype=torch.float64)
    queries, evaded_round = torch.zeros(n, dtype=torch.long), torch.zeros(n, dtype=torch.long)
    ssim_now, cur = torch.ones(n), torch.zeros(n, dtype=torch.long)
    fresh = []
    for i, t in enumerate(todo):
        rec = read_record(key, t["id"])
        if rec and rec.get("round", 0) > 0:   # resume an unfinished fake
            st = torch.load(fake_paths(key, t["id"])[1], weights_only=False)  # our own file
            r = np.random.default_rng()
            r.bit_generator.state = st["rng"]
            x_best[i], margin[i], queries[i] = st["x_best"].float() / 255, st["margin"], st["queries"]
            ssim_now[i], cur[i] = st["ssim"], rec["round"]
        else:
            r = fake_rng(key, t["id"])
            rec = {"detector": key, "fake": t["id"], "trial": t["trial"], "cutoff": cutoff,
                   "caught_round0": True, "round": 0, "finished": False, "round_evaded": "",
                   "start_from_original": 0}
            fresh.append(i)
        rngs.append(r)
        recs.append(rec)

    if fresh:  # the authors' start: vertical stripes of +-eps, kept only if SSIM allows
        idx = torch.tensor(fresh)
        init = torch.stack([torch.from_numpy(rngs[i].choice([-EPS, EPS], size=[c, 1, w])).float() for i in fresh])
        x_init = (x[idx] + init).clamp(0, 1)
        s = torch.cat([ssim(x_init[i:i + 32].to(dev), x[idx][i:i + 32].to(dev)).cpu() for i in range(0, len(idx), 32)])
        ok = s >= SSIM_MIN
        margin[idx] = torch.tensor([todo[i]["margin0"] for i in fresh], dtype=torch.float64)
        if ok.any():
            margin[idx[ok]] = scorer.margins(x_init[ok])
            x_best[idx[ok]] = x_init[ok]
            ssim_now[idx[ok]] = s[ok]
        queries[idx] = 1
        for j, i in enumerate(fresh):
            recs[i]["start_from_original"] = int(not ok[j])

    for rnd in range(1, ROUNDS + 1):
        group = [i for i in range(n) if not recs[i]["finished"] and cur[i] == rnd - 1]
        if not group:
            continue
        t0 = time.time()
        g = torch.tensor(group)
        for k in range(1 if rnd == 1 else 0, QUERIES):
            active = g[margin[g] > 0]
            if len(active) == 0:
                break
            p = p_selection(P_INIT, (rnd - 1) * QUERIES + k, n_iters)
            s_side = min(max(int(round(math.sqrt(p * h * w))), 1), h - 1)
            xa, xb = x[active], x_best[active]
            deltas = xb - xa
            for j, i in enumerate(active.tolist()):
                rg = rngs[i]
                ch, cw = rg.integers(0, h - s_side), rg.integers(0, w - s_side)
                win_x = xa[j, :, ch:ch + s_side, cw:cw + s_side]
                win_b = xb[j, :, ch:ch + s_side, cw:cw + s_side]
                while True:  # as in the authors' code: make sure the square actually changes something
                    new = torch.from_numpy(rg.choice([-EPS, EPS], size=[c, 1, 1])).float()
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
        # End of round: save every fake in this round
        newly = 0
        for i in group:
            rec = recs[i]
            cur[i] = rnd
            rec["round"] = rnd
            if margin[i] <= 0:
                evaded_round[i] = rnd
                rec["round_evaded"] = rnd
                save_png(x_best[i], ADV / key / "evaded" / f"{fakes[i]}.png")
                newly += 1
            rec["finished"] = bool(margin[i] <= 0 or rnd == ROUNDS)
            if rec["finished"] and margin[i] > 0:
                save_png(x_best[i], ADV / key / "caught" / f"{fakes[i]}.png")
            rec.update({"tries_used": int(queries[i]), "final_margin": round(float(margin[i]), 6),
                        "ssim": round(float(ssim_now[i]), 4)})
            jp, pp = fake_paths(key, fakes[i])
            jp.parent.mkdir(parents=True, exist_ok=True)
            if rec["finished"]:
                if pp.exists():
                    pp.unlink()
            else:
                torch.save({"x_best": (x_best[i] * 255).round().byte(), "margin": margin[i],
                            "queries": queries[i], "ssim": ssim_now[i], "rng": rngs[i].bit_generator.state}, pp)
            jp.write_text(json.dumps(rec, indent=1))
        left = sum(not recs[i]["finished"] for i in group)
        print(f"  round {rnd}: {len(group)} fakes attacked, {newly} new successful evasions, "
              f"{left} still caught and going on, {time.time() - t0:.0f} s")
        write_logs()


def write_logs():
    """Rebuild attack_images.csv and attack_rounds.csv from every saved fake record, using
    the current baseline (baseline_flags.csv, baseline_cutoffs.json). Covers every image
    attacked so far, in all runs. Records made with a different cutoff are left out (the
    attack redoes them on its next run)."""
    if not (META / "baseline_flags.csv").exists():
        return
    cutoffs = json.loads((META / "baseline_cutoffs.json").read_text())["cutoffs"]
    flags = {r["file"][:-4]: r for r in csv.DictReader(open(META / "baseline_flags.csv", encoding="utf-8"))}
    images, rounds, stale = [], [], 0
    for key, (_, cname, flag, _) in DETS.items():
        cut = float(cutoffs[cname]["cutoff"])
        recs = {}
        for p in sorted((STATE / key).glob("fake_*.json")):
            r = json.loads(p.read_text())
            if (r["fake"] not in flags or abs(float(r["cutoff"]) - cut) > 1e-12
                    or r["caught_round0"] != (flags[r["fake"]][flag] == "1")):
                stale += 1
                continue
            recs[r["fake"]] = r
        for f, r in recs.items():
            if r["caught_round0"]:
                images.append({"detector": key, "trial": r["trial"], "fake": f, "round_evaded": r["round_evaded"],
                               "tries_used": r.get("tries_used", 0), "final_margin": r.get("final_margin", ""),
                               "ssim": r.get("ssim", ""), "start_from_original": r["start_from_original"],
                               "rounds_done": r["round"], "finished": int(r["finished"]), "cutoff": r["cutoff"]})
        for t in sorted({r["trial"] for r in recs.values()}, key=int):
            mine = [r for r in recs.values() if r["trial"] == t]
            reals = [v for v in flags.values() if v["kind"] == "real" and v["trial"] == t]
            n_fake, n_real = len(mine), len(reals)
            fa = sum(v[flag] == "1" for v in reals) / n_real if n_real else 0.0
            caught = [r for r in mine if r["caught_round0"]]
            last = min([10 if r["finished"] else r["round"] for r in caught], default=ROUNDS)
            for rnd in range(0, last + 1):
                still = sum(1 for r in caught if not (r["round_evaded"] != "" and int(r["round_evaded"]) <= rnd))
                d = still / n_fake if n_fake else 0.0
                acc = (d + 1 - fa) / 2
                stop = acc < STOP_ACC and still > 0 and rnd < ROUNDS
                done = still == 0 or stop or (rnd == last and last == ROUNDS)
                rounds.append({"detector": key, "trial": t, "round": rnd, "tries_per_image": rnd * QUERIES,
                               "fakes": n_fake, "fakes_caught": still, "successful_evasions": len(caught) - still,
                               "detection_rate": round(d, 6), "false_alarm_rate": round(fa, 6),
                               "accuracy": round(acc, 6), "stopped_early": int(stop), "finished": int(done or stop)})
                if stop or still == 0:
                    break
    for name, data in (("attack_rounds.csv", rounds), ("attack_images.csv", images)):
        p = META / name
        if data:
            with open(p, "w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=list(data[0]))
                w.writeheader()
                w.writerows(data)
        elif p.exists():
            p.unlink()
    if stale:
        print(f"  note: {stale} saved attack record(s) were made with a different cutoff or are not in the "
              "current baseline; they are left out until the attack is run again.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--fakes", default=None, help="only these fakes, e.g. fake_03349,fake_00511")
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
    if any(c["placeholder"] for c in cutoffs.values()):
        print("Note: the AEROBLADE cutoff is a PLACEHOLDER (trial 1 is not fully scored yet). "
              "Results only show the mechanics.\n")

    # Every fake in the current baseline, unless narrowed down by the options
    fakes = sorted((r for r in flags.values() if r["kind"] == "fake"), key=lambda r: r["file"])
    wanted = set(args.fakes.replace(" ", "").split(",")) if args.fakes else None
    if wanted:
        fakes = [r for r in fakes if r["file"][:-4] in wanted]
    if args.trial:
        fakes = [r for r in fakes if r["trial"] == args.trial]
    if args.per_trial:
        keep = []
        for t in sorted({r["trial"] for r in fakes}, key=int):
            for g in ("sd15", "sd21base"):
                keep += [r for r in fakes if r["trial"] == t and r["generator"] == g][:args.per_trial // 2]
        fakes = keep
    if args.limit:
        fakes = fakes[:args.limit]

    for key in ([args.detector] if args.detector else list(DETS)):
        cls, cname, flag, margin_fn = DETS[key]
        cut = float(cutoffs[cname]["cutoff"])
        todo, n_done, n_missed, n_redo = [], 0, 0, 0
        for r in fakes:
            f = r["file"][:-4]
            rec = read_record(key, f)
            if rec and (abs(float(rec["cutoff"]) - cut) > 1e-12 or rec["caught_round0"] != (r[flag] == "1")):
                clear_fake(key, f)          # made with another cutoff or score: start this fake again
                rec, n_redo = None, n_redo + 1
            if rec and rec["finished"]:
                n_done += 1
                continue
            if r[flag] != "1":              # missed at round 0: nothing to attack, just record it
                p = fake_paths(key, f)[0]
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(json.dumps({"detector": key, "fake": f, "trial": r["trial"], "cutoff": cut,
                                         "caught_round0": False, "round": 0, "finished": True,
                                         "round_evaded": "", "start_from_original": 0}, indent=1))
                n_missed += 1
                continue
            m0 = float(margin_fn(torch.tensor(float(scores[f][cls.column]), dtype=torch.float64), cut))
            todo.append({"id": f, "trial": r["trial"], "margin0": m0})
        print(f"\n{cname}: {len(todo)} fakes to attack, {n_done} already done (skipped), "
              f"{n_missed} missed at round 0 (nothing to attack)"
              + (f", {n_redo} redone because the cutoff or score changed" if n_redo else ""))
        if todo:
            det = cls()
            scorer = Scorer(det, margin_fn, cut, args.batch or {"aeroblade": 4, "corvi23": 8}.get(key, 32))
            for t in sorted({x["trial"] for x in todo}, key=int):   # one trial at a time, to limit memory
                part = [x for x in todo if x["trial"] == t]
                print(f" trial {t}: {len(part)} fakes")
                attack_fakes(key, part, scorer, cut)
            del det, scorer
            torch.cuda.empty_cache()
    write_logs()
    print(f"\nsaved attack_rounds.csv and attack_images.csv in {META} (every fake attacked so far); "
          f"images in {ADV}")


if __name__ == "__main__":
    main()

# Phase 1 Flow: Every Stage in Order

This lists each stage of the detector testing in order, with which scripts exist and which still need writing. The plan is to walk the whole flow with one image (or a handful) before any long run.

Status key: **Ready** means the script exists and has been tested. **To build** means it has not been written yet. **Decision** means a choice Anthony needs to make first.

| # | Stage | What happens | Status |
|---|---|---|---|
| 1 | Make prompts | One short prompt per real photo, from its caption | **Ready** (`1_create_fake_images\make_prompts.py`) |
| 2 | Generate fakes | Watermarked images from SD 1.5 and SD 2.1 base | **Ready** (`1_create_fake_images\generate_fakes.py`, use `--limit 1` to test) |
| 3 | Watermark check | Read the watermark from every fake and real photo. Fakes should be flagged (41 or more of 48 bits), real photos should not | **Ready** (`2_watermark_check\check_watermarks.py`, use `--limit 1` to test) |
| 4 | Prepare test images | One script: assign every image to one of 10 trials (500 real plus 500 fake, 250 per generator, each fake kept with its source photo, seed 20261210), center-crop real photos to 512 by 512, and save real and fake as JPEG quality 95. Then re-run the watermark check with `--prepared` | **Ready** (`3_prepare_test_images\prepare_images.py`, use `--limit 1` to test). Decided Dec 10: JPEG quality 95 for both, so the detectors cannot tell them apart by file format |
| 5 | Detector wrappers and scoring | One wrapper per detector with the same `score(image)` call (reused by the attack), and a script that scores every prepared image: AEROBLADE (rebuild error, lower = AI), Corvi23 latent (logit, above 0 = AI), Stable Signature (bits matched). Raw scores only | **Ready** (`4_detection_step\score_images.py`, use `--limit 1` to test). Decided Dec 10: Corvi23 Latent Diffusion model. **Note for stage 7:** AEROBLADE takes about 0.6 seconds per query, so its attack budget sets the run time |
| 6 | Baseline (round 0) | Read the saved scores, set each cutoff, call every image real or AI, and confirm each detector is at least 70 percent accurate per trial. Cutoffs: Stable Signature 41 of 48 bits, Corvi23 logit above 0, AEROBLADE set on trial 1 so 5 percent of its real photos are flagged, then fixed for all trials | **Ready** (`5_baseline\baseline.py`, use `--limit 1` to test; one pair gives only a placeholder AEROBLADE cutoff). Decided Dec 10: the AEROBLADE rule above |
| 7 | Square Attack rounds | Attack each fake a detector caught at round 0 with 100 scores-only tries per round, up to 10 rounds, within 8/255 and SSIM 0.95. A fake the detector then calls real is a successful evasion and drops out. A trial stops below 50 percent accuracy. Each fake is attacked and saved on its own, so fakes can be added in later runs | **Ready** (`6_square_attack\square_attack.py`, use `--limit 1` to test; `--per-trial N` to attack fewer fakes). Decided Dec 10: 100 tries per round, up to 10 rounds, same for all detectors. **Note:** worst case about 42 days for everything, mostly AEROBLADE; a pilot trial will give real timings |
| 8 | Per-round measures | After each round: successful evasions, detection rate, false alarm rate, accuracy and SSIM, saved per detector and trial | **Ready** (part of stage 7: `attack_rounds.csv`, `attack_images.csv`) |
| 9 | Cross-detector check (H2) | For each source detector, send all its attacked fakes (`evaded` and `caught` folders) to the other two detectors. Compare with the same fakes' original scores: accuracy drop, and McNemar tests on caught-to-missed switches. Also a descriptive breakdown on the `evaded` fakes only, reported as exploratory and not used to decide H2 | **Ready** (`7_cross_detector\cross_detector.py`, use `--limit 1` to test; checked on made-up results only so far). Decided Dec 10: H2 uses all attacked fakes |
| 10 | Analysis | Half-life and rounds to 90, 80, 70 and 60 percent and to chance, with the log-rank test (H1); decay profile charts; ending condition (figure 7); McNemar tests with the Holm adjustment (H2); Tables 6 and 7 | **Ready** (`8_analysis`, five parts with their own instructions; `run_all.py` runs them in order). CSV files only, no GPU. Checked on made-up results for 10 trials and run on the pair |

## One-image walkthrough

1. Make one fake: `generate_fakes.py --limit 1` (see `1_create_fake_images\Instructions.md`).
2. Then stages 3 to 9 run on that one fake plus one real photo, step by step, so each output can be inspected.
3. Then the pilot (stage 6 at small scale, about 100 plus 100 images) measures speed and confirms the 70 percent baseline.
4. Only then come the full runs.


## Adding images in batches

Results build up across runs, so images can be added a few at a time without losing earlier work. Name the new fakes in steps 1 to 4 (`NEW` below stands for a list such as `fake_03949,fake_00052`). Run steps 5 to 8 with no options, so they cover every image done so far:

```powershell
.\ThesisData\venv\Scripts\python.exe .\1_create_fake_images\generate_fakes.py --fakes NEW
.\ThesisData\venv\Scripts\python.exe .\2_watermark_check\check_watermarks.py --only fake
.\ThesisData\venv\Scripts\python.exe .\3_prepare_test_images\prepare_images.py --fakes NEW
.\ThesisData\venv\Scripts\python.exe .\4_detection_step\score_images.py --fakes NEW
.\ThesisData\venv\Scripts\python.exe .\5_baseline\baseline.py
.\ThesisData\venv\Scripts\python.exe .\6_square_attack\square_attack.py
.\ThesisData\venv\Scripts\python.exe .\7_cross_detector\cross_detector.py
.\ThesisData\venv\Scripts\python.exe .\8_analysis\run_all.py
```

- Steps 1, 3 and 4 skip images already made, prepared or scored.
- Step 6 attacks only fakes not attacked yet. Each fake has its own saved record and random sequence, so earlier results do not change.
- Step 7 checks only newly attacked fakes.
- If the AEROBLADE placeholder cutoff moves when real photos are added, step 6 redoes AEROBLADE's fakes automatically. Once trial 1 is fully scored, the cutoff is fixed.
- Do not delete `images\attack_state` or the CSV files in `images\metadata`: they hold the results.

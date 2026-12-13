# Step 4: Score the Images with the Three Detectors

This step runs every prepared test image through the three detectors and saves each detector's raw score. Nothing is labeled real or AI yet. The cutoffs that turn scores into decisions are set later, at the baseline (round 0).

| Detector | What it measures | Score column | Which way means AI |
|---|---|---|---|
| **AEROBLADE** (Ricker et al., CVPR 2024) | How well Stable Diffusion's own autoencoder can rebuild the image. AI images from these models rebuild almost perfectly. The score is the rebuild error (LPIPS distance). | `aeroblade_distance` | **Lower** = more likely AI |
| **Corvi23**, Latent Diffusion model (Corvi et al., ICASSP 2023) | A trained classifier's confidence that the image is AI. | `corvi23_logit` | **Higher** = more likely AI. Above 0 is the model's own "AI" call |
| **Stable Signature** (Fernandez et al., ICCV 2023) | How many of the 48 hidden watermark bits match the key. | `stablesig_bits` | **Higher** = more likely AI. About 24 is chance |

| Script | What it does |
|---|---|
| `detectors.py` | The three detectors, each with the same `score(image)` call. The Square Attack will reuse it later. Not run directly |
| `score_images.py` | Scores the prepared images with all three and saves the results |

**Before this step:** run `3_prepare_test_images`. This step reads `images\prepared`.

## Steps

1. **Open PowerShell in `df_detect`.** In File Explorer, go to `Thesis\Testing\df_detect`, click in the address bar, type `powershell` and press Enter.
2. **Try it with one fake and its own real photo.** Prepare the pair first, then score it:
   ```powershell
   .\ThesisData\venv\Scripts\python.exe .\3_prepare_test_images\prepare_images.py --limit 1
   ```
   ```powershell
   .\ThesisData\venv\Scripts\python.exe .\4_detection_step\score_images.py --limit 1
   ```
   It takes about 15 seconds, mostly loading the detectors. `--limit 1` always picks `fake_00000` and the real photo its caption came from. Running it again scores nothing new, and says so.
3. **Check the result.** Open `images\metadata\detector_scores.csv`. For the fake, all three scores should point to AI: a lower `aeroblade_distance` than the real photo, a `corvi23_logit` above 0, and `stablesig_bits` of 41 or more. For the real photo they should point the other way. If not, stop and look into it before going on.
4. **Run it on everything** (after all images are prepared). Plug in the laptop first:
   ```powershell
   .\ThesisData\venv\Scripts\python.exe .\4_detection_step\score_images.py
   ```
   It takes about **2 hours** for 10,000 images (about 0.75 seconds each, most of it AEROBLADE). If it stops, run the same command again; it skips images already scored.
5. **Check the last lines.** You should see 5,000 real and 5,000 fake scored, with the median of each score. The fakes' medians should point to AI and the real photos' medians should not. If the counts are short, run it again.

## The results file

Saved to `images\metadata\detector_scores.csv`, one row per image.

| Column | Meaning |
|---|---|
| `file` | Prepared file name |
| `kind` | `real` or `fake` |
| `trial` | Trial number, 1 to 10 |
| `generator` | `sd15` or `sd21base` for fakes, blank for real photos |
| `aeroblade_distance` | AEROBLADE rebuild error (lower = more likely AI) |
| `corvi23_logit` | Corvi23 score (above 0 = AI by the model's own cut) |
| `stablesig_bits` | Watermark bits matched, 0 to 48 |

## How each detector is set up

- **AEROBLADE** rebuilds the image with the SD 1.5 and SD 2.1 base autoencoders (the two generators tested) and keeps the smaller error. The error is the paper's default: the LPIPS distance from the second layer of a VGG network, averaged over the image. The paper's default set of autoencoders also includes Kandinsky 2.1, which is left out here because no Kandinsky images are tested. The code follows the authors' repository (`ThesisData\code\aeroblade`), one image at a time, and was checked against the authors' own LPIPS code.
- **Corvi23** uses the model trained on Latent Diffusion images (`Grag2021_latent`), chosen because it is closest to the generators tested. It reads the whole 512 by 512 image, as in the authors' test code (`ThesisData\code\DMimageDetection`).
- **Stable Signature** uses the same 48-bit extractor and key as `2_watermark_check`.

AEROBLADE needs a VGG network's weights for its distance: `vgg16-397923af.pth` from PyTorch (528 MB). It is stored in `ThesisData\models\torch` and its fingerprint is recorded in `setup\provenance.json`.

## Where things go

| Item | Location | In GitHub? |
|---|---|---|
| Scripts and these instructions | `df_detect\4_detection_step\` | Yes |
| Scores | `df_detect\images\metadata\detector_scores.csv` | Yes |
| VGG weights | `df_detect\ThesisData\models\torch\` | No |

## Test run (Dec 10, 2026)

The pair `fake_00000` (SD 2.1 base) and its real photo `3fdbaf37813d143b` (trial 5) were prepared and scored with `--limit 1`. All three detectors called both images correctly:

| Image | `aeroblade_distance` | `corvi23_logit` | `stablesig_bits` |
|---|---|---|---|
| Real photo | 0.058 | -19.6 | 23 |
| Fake | 0.030 | 8.3 | 46 |

Speed per image: AEROBLADE 0.62 seconds, Corvi23 0.09 seconds, Stable Signature 0.02 seconds.

## Running chosen fakes

To run only particular fakes instead of the first ones, name them with `--fakes` (comma-separated, no spaces). Each fake's own real photo is included where the step uses real photos. For example:
```powershell
.\ThesisData\venv\Scripts\python.exe .\4_detection_step\score_images.py --fakes fake_03349,fake_03949
```
Use the same list in every step, in order. A fake that has not been made yet is skipped.

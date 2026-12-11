# Step 4: The Three Detectors

This folder holds the three detectors used in the study, each behind the same `score(image)` call. Nothing here is run directly. The scoring step (`5_scoring_step`) uses it to score every test image, and the Square Attack will use it later to query the detectors.

| Detector | What it measures | Score column | Which way means AI |
|---|---|---|---|
| **AEROBLADE** (Ricker et al., CVPR 2024) | How well Stable Diffusion's own autoencoder can rebuild the image. AI images from these models rebuild almost perfectly. The score is the rebuild error (LPIPS distance). | `aeroblade_distance` | **Lower** = more likely AI |
| **Corvi23**, Latent Diffusion model (Corvi et al., ICASSP 2023) | A trained classifier's confidence that the image is AI. | `corvi23_logit` | **Higher** = more likely AI. Above 0 is the model's own "AI" call |
| **Stable Signature** (Fernandez et al., ICCV 2023) | How many of the 48 hidden watermark bits match the key. | `stablesig_bits` | **Higher** = more likely AI. About 24 is chance |

Each detector gives a raw score only. The cutoffs that turn scores into real or AI decisions are set later, at the baseline (round 0).

| Script | What it does |
|---|---|
| `detectors.py` | The three detectors. Each has `score(image)` for one image and `score_batch(images)` for many at once |

## How each detector is set up

- **AEROBLADE** rebuilds the image with the SD 1.5 and SD 2.1 base autoencoders (the two generators tested) and keeps the smaller error. The error is the paper's default: the LPIPS distance from the second layer of a VGG network, averaged over the image. The paper's default set of autoencoders also includes Kandinsky 2.1, which is left out here because no Kandinsky images are tested. The code follows the authors' repository (`ThesisData\code\aeroblade`), one image at a time, and was checked against the authors' own LPIPS code.
- **Corvi23** uses the model trained on Latent Diffusion images (`Grag2021_latent`), chosen because it is closest to the generators tested. It reads the whole 512 by 512 image, as in the authors' test code (`ThesisData\code\DMimageDetection`).
- **Stable Signature** uses the same 48-bit extractor and key as `2_watermark_check`.

AEROBLADE needs a VGG network's weights for its distance: `vgg16-397923af.pth` from PyTorch (528 MB). It is stored in `ThesisData\models\torch` and its fingerprint is recorded in `setup\provenance.json`.

## Speed

Measured per image on the RTX 5080 laptop GPU: AEROBLADE 0.62 seconds, Corvi23 0.09 seconds, Stable Signature 0.02 seconds. Each attack query costs about the same, so AEROBLADE's query budget sets how long its attack runs.

## Where things go

| Item | Location | In GitHub? |
|---|---|---|
| Detector code and these instructions | `df_detect\4_detection_step\` | Yes |
| Model weights the detectors load | `df_detect\ThesisData\models\` | No |

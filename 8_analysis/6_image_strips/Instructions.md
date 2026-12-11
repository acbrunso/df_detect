# Analysis Part 6: Image Strips of Successful Evasions

This part draws example figures that show how small the attack's changes are. Each strip has three panels side by side:
1. **The original fake**, which the detector called AI.
2. **The same fake after the attack**, at the moment of its successful evasion, when the detector first called it real.
3. **The difference between them**, brightened 32 times so it can be seen. Grey means unchanged. The attack changes each pixel by at most 8/255, which is too small to see at normal brightness.

Below the panels, each strip gives the SSIM and the share of pixels the attack changed.

| Script | What it does |
|---|---|
| `image_strips.py` | Picks examples of successful evasions for each detector and draws a strip for each |

**Before this part:** run `6_square_attack`. This part reads `images\metadata\attack_images.csv`, the original fakes in `images\prepared\fake`, and the evaded fakes in `images\adversarial\<detector>\evaded`. It uses no detectors and no GPU.

## How examples are chosen

- For each detector, up to 3 successful evasions are drawn: the one that needed the fewest tries, the one that needed the most, and one in between.
- This shows both easy and hard evasions, not only the most striking one.
- A detector with no successful evasions gets no strips, and the script says so.
- To draw more or fewer per detector, add `--per-detector N`.

## Steps

1. Open PowerShell in `df_detect` (in File Explorer, type `powershell` in the address bar and press Enter).
2. Run:
   ```powershell
   .\ThesisData\venv\Scripts\python.exe .\8_analysis\6_image_strips\image_strips.py
   ```
3. Open the PNG files and check that the first two panels look nearly the same and the third shows where pixels changed.

## What it creates (in `8_analysis\results\6_image_strips`)

| File | What it is |
|---|---|
| `<detector>_<fake>.png` | One strip, at print resolution (200 dpi) for Chapters 4 and 5 |
| `strips.csv` | One row per strip: detector, trial, fake, round of the successful evasion, tries used, SSIM, the largest change per pixel (out of 255), and the share of pixels changed |

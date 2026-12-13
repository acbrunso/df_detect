# Step 3: Prepare the Test Images

This step gets every image ready for the detectors and decides which trial each image belongs to. One script does three things in order:

1. **Trials.** Each real photo and each fake goes into one of 10 trials, with no image in two trials. Each trial has 500 real photos and 500 fakes (250 SD 1.5 and 250 SD 2.1 base). Each fake stays in the same trial as the real photo whose caption it was made from, so a trial's fakes show the same kinds of scenes as its real photos. The split uses a fixed seed (20261210), so it comes out the same every time.
2. **Size.** Real photos are shrunk so the short side is 512 pixels, and the center 512 by 512 square is kept. Fakes are already 512 by 512. The 12 black-and-white real photos are stored in color format (three equal channels) so every image has the same shape.
3. **Format.** Real and fake images are both saved as JPEG at quality 95. The detectors then cannot tell them apart by file type, since the real photos were JPEGs and the fakes were PNGs.

| Script | What it does |
|---|---|
| `prepare_images.py` | Assigns trials, resizes and crops, and saves everything as JPEG quality 95 |

The original images in `images\real` and `images\fake` are never changed.

## Steps

1. **Open PowerShell in `df_detect`.** In File Explorer, go to `Thesis\Testing\df_detect`, click in the address bar, type `powershell` and press Enter.
2. **Try it with one fake and its own real photo:**
   ```powershell
   .\ThesisData\venv\Scripts\python.exe .\3_prepare_test_images\prepare_images.py --limit 1
   ```
   It takes a few seconds. `--limit 1` always picks `fake_00000` and the real photo its caption came from. Running it again prepares nothing new, and says so. The last two lines count everything in the prepared folders, not just this run.
3. **Check that the watermark survived the JPEG step:**
   ```powershell
   .\ThesisData\venv\Scripts\python.exe .\2_watermark_check\check_watermarks.py --prepared
   ```
   The fake should still be flagged, and the real photo should not.
4. **Run it on everything** (after all 5,000 fakes are made):
   ```powershell
   .\ThesisData\venv\Scripts\python.exe .\3_prepare_test_images\prepare_images.py
   ```
   It should take a few minutes. If it stops, run it again; it skips images already done. Then repeat step 3 on the full set.
5. **Check the last lines.** You should see 5,000 real and 5,000 fake. If not, run it again. If the count is still short, check that all 5,000 fakes exist in `images\fake`.

## What it creates

| Item | Location | In GitHub? |
|---|---|---|
| Prepared images | `images\prepared\real\` and `images\prepared\fake\` (all `.jpg`) | No (synced by OneDrive) |
| Trial list | `images\metadata\trials.csv` | Yes |
| Preparation log | `images\metadata\prepared_images.csv` | Yes |
| Watermark check on prepared images | `images\metadata\watermark_check_prepared.csv` | Yes |

**`trials.csv`** lists all 10,000 planned images, made or not. It is rewritten each run, always the same.

| Column | Meaning |
|---|---|
| `trial` | Trial number, 1 to 10 |
| `kind` | `real` or `fake` |
| `id` | Real photo ID or fake ID (`fake_00000` and so on) |
| `generator` | `sd15` or `sd21base` for fakes, blank for real photos |
| `pair` | The matching image: for a real photo, the fake made from its caption; for a fake, its real photo |

**`prepared_images.csv`** has one row per prepared image.

| Column | Meaning |
|---|---|
| `file` | Prepared file name |
| `kind` | `real` or `fake` |
| `trial` | Trial number |
| `source_file` | The original file it came from |
| `source_width`, `source_height` | The original size |
| `width`, `height` | The prepared size (always 512) |
| `jpeg_quality` | Always 95 |
| `sha256` | Fingerprint of the prepared file |

## Test run (Dec 10, 2026)

The script was run with `--limit 1`:
- **Trials:** all 10,000 images were assigned, with no repeats. Every trial has 500 real, 250 SD 1.5 and 250 SD 2.1 base. `fake_00000` and its real photo (`3fdbaf37813d143b`) are both in trial 5.
- **Images:** prepared `fake_00000` and its own real photo (`3fdbaf37813d143b`, now 512 by 512). A second run with `--limit 1` prepared nothing new.
- **Watermark after JPEG 95:** the fake matched 46 of 48 bits, down from 48 before. It is still well above the 41-bit cutoff and still flagged. The real photo matched 23 of 48 (chance) and was not flagged. The full run will show whether any fakes drop below the cutoff.

## Running chosen fakes

To run only particular fakes instead of the first ones, name them with `--fakes` (comma-separated, no spaces). Each fake's own real photo is included where the step uses real photos. For example:
```powershell
.\ThesisData\venv\Scripts\python.exe .\3_prepare_test_images\prepare_images.py --fakes fake_03349,fake_03949
```
Use the same list in every step, in order. A fake that has not been made yet is skipped.

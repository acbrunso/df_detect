# Step 2: Check the Watermarks

This step uses Stable Signature (Fernandez et al., ICCV 2023), the watermark detector in the study. Every fake was stamped with a hidden 48-bit code when it was made. The extractor reads 48 bits back from any image and compares them with Meta's published code.

- **Fakes** should match nearly all 48 bits.
- **Real photos** carry no watermark, so they should match about half (24) by chance.

The check confirms both before any attack begins.

| Script | What it does |
|---|---|
| `check_watermarks.py` | Reads the watermark from each fake and real image, flags the watermarked ones, and saves the results |

It uses the shared helper `1_create_fake_images\wm_pipeline.py` and the extractor in `ThesisData\models\stable_signature`.

## How an image is flagged

An image counts as **watermarked** when at least **41 of 48** bits match.
- An image with no watermark reaches 41 by luck less than once in a million tries (about 3 in 10 million).
- The Stable Signature paper reports its results at that one-in-a-million false-alarm level.
- To try a different cutoff, add `--threshold 40` (or any number).

## Steps

1. **Open PowerShell in `df_detect`.** In File Explorer, go to `Thesis\Testing\df_detect`, click in the address bar, type `powershell` and press Enter.
2. **Try it with one fake and one real photo:**
   ```powershell
   .\ThesisData\venv\Scripts\python.exe .\2_watermark_check\check_watermarks.py --limit 1
   ```
   It takes about 10 seconds and prints one summary line for fakes and one for real photos.
3. **Run it on everything** (after all 5,000 fakes are made):
   ```powershell
   .\ThesisData\venv\Scripts\python.exe .\2_watermark_check\check_watermarks.py
   ```
   It checks 5,000 fakes and 5,000 real photos. It should take a few minutes.
4. **Check the summary lines.** Every fake should be flagged and no real photo should be. If not, open `images\metadata\watermark_check.csv`, sort by `flagged`, and look at the images that came out wrong before going on.

Other options:
- `--only fake` or `--only real` checks one kind.
- `--limit N` checks the first N of each kind.
- `--prepared` checks the stage 4 JPEGs in `images\prepared` instead, and saves to `images\metadata\watermark_check_prepared.csv`.

## The results file

Saved to `images\metadata\watermark_check.csv`, one row per image. Each run replaces the file.

| Column | Meaning |
|---|---|
| `file` | Image file name |
| `kind` | `fake` or `real` |
| `generator` | `sd15` or `sd21base` for fakes, blank for real photos |
| `bits_matched` | How many of the 48 bits match the key (0 to 48) |
| `bit_acc` | The same as a fraction (48 bits = 1.0, 24 bits = 0.5) |
| `flagged` | 1 if watermarked (41 or more bits), 0 if not |

## Note

Real photos are read as the JPEG files they are (up to 1,024 pixels). Stage 4 (`3_prepare_test_images`) crops them to 512 by 512 and saves everything as JPEG quality 95. Run the check again with `--prepared` after that.

## Where things go

| Item | Location | In GitHub? |
|---|---|---|
| Script and these instructions | `df_detect\2_watermark_check\` | Yes |
| Results | `df_detect\images\metadata\watermark_check.csv` | Yes |

## Test run (Dec 10, 2026)

The script was run with `--limit 1` on `fake_00000.png` and the first real photo (`0007ef7b46ad6bb8.jpg`).
- **Fake:** 48 of 48 bits matched, flagged.
- **Real photo:** 24 of 48 bits matched (pure chance), not flagged.

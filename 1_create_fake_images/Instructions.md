# Step 1: Create the Fake Images

How to make the 5,000 AI-generated images for Phase 1. Each fake is made from the caption of one real photo. Half are made with SD 1.5 and half with SD 2.1 base, and every image is finished by Stable Signature's watermarked decoder, so it carries the hidden watermark.

The scripts live in this folder (`df_detect\1_create_fake_images`) and are run from the `df_detect` folder:

| Script | What it does |
|---|---|
| `make_prompts.py` | Turns each real photo's caption into one short prompt, and assigns a generator and a seed |
| `generate_fakes.py` | Makes the images, logs each one, and checks its watermark |
| `wm_pipeline.py` | Shared helper that loads SD with the watermarked decoder (not run directly) |

## Steps

1. **Open PowerShell in `df_detect`.** In File Explorer, go to `Thesis\Testing\df_detect`, click in the address bar, type `powershell` and press Enter.
2. **Make the prompts.** This takes a few seconds. It has already been run once, and running it again gives the same result.
   ```powershell
   .\ThesisData\venv\Scripts\python.exe .\1_create_fake_images\make_prompts.py
   ```
   It writes `images\metadata\prompts.csv`: one prompt per real photo (5,000), split 2,500 for SD 1.5 and 2,500 for SD 2.1 base, each with its own seed.
3. **Check `prompts.csv` in Excel.** Skim it for anything that looks wrong, such as empty, cut-off or garbled prompts. Prompts start with "A photograph:" followed by the cleaned caption. Some mention "text" or "watermark" because the real photo shows one, and SD may draw text for those.
4. **Plug in the laptop, then generate the images:**
   ```powershell
   .\ThesisData\venv\Scripts\python.exe .\1_create_fake_images\generate_fakes.py
   ```
   - The run takes about **4 hours**: roughly 2.7 seconds per image, plus about 20 seconds to load each model.
   - Images are saved to `images\fake` as `fake_00000.png` and so on.
   - Each image gets a row in `images\metadata\fakes.csv` with its prompt, model, seed, settings, file hash and watermark score.
   - If the run stops (sleep, restart, Ctrl+C), run the same command again. It picks up where it left off.
   - Keep the laptop from sleeping: Settings > System > Power > Screen and sleep > "Never" while plugged in.
5. **Check the two lines it prints at the end.** It should report 5,000 fake images, and a watermark bit accuracy with a median near 1.0 and a lowest value of at least 0.85 (41 of 48 bits). If it reports fewer than 5,000, run the same command again; it picks up where it left off. If the lowest value is below 0.85, the watermark check (`2_watermark_check`) shows which images are affected.

## Trying it with one image first

To walk through the whole flow before the long run, make just one watermarked fake:
```powershell
.\ThesisData\venv\Scripts\python.exe .\1_create_fake_images\generate_fakes.py --limit 1
```
- This makes `images\fake\fake_00000.png` (SD 2.1 base, from the first prompt) and one row in `images\metadata\fakes.csv`.
- It takes about 25 seconds, mostly loading the model.
- Add `--generator sd15` to make the first SD 1.5 image instead.
- When you later run the full command, it keeps this image and makes the rest.

## Where things go

| Item | Location | In GitHub? |
|---|---|---|
| Scripts and these instructions | `df_detect\1_create_fake_images\` | Yes |
| Prompts and the image log | `df_detect\images\metadata\prompts.csv`, `fakes.csv` | Yes |
| Fake images | `df_detect\images\fake\` | No (synced by OneDrive) |
| Captions the prompts come from | `df_detect\ThesisData\source\` | No |

## Test run (Dec 10, 2026)

Before the full run, 12 test images were made (8 SD 1.5, 4 SD 2.1 base) outside the project folders, then deleted them.
- **Watermark:** read back correctly from both generators. 10 of 12 images were 100 percent correct, and the other 2 had 47 of 48 bits right. This confirms that SD 1.5 and SD 2.1 share the watermarked decoder.
- **Speed:** about 2.5 to 2.7 seconds per image.
- **Resume:** a stopped run picked up where it left off.

## Running chosen fakes

To run only particular fakes instead of the first ones, name them with `--fakes` (comma-separated, no spaces). Each fake's own real photo is included where the step uses real photos. For example:
```powershell
.\ThesisData\venv\Scripts\python.exe .\1_create_fake_images\generate_fakes.py --fakes fake_03349,fake_03949
```
Use the same list in every step, in order. A fake that has not been made yet is skipped.

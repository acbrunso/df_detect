# Step 1: Create the Fake Images

How to make the 5,000 AI-generated images for Phase 1. Each fake is made from the caption of one real photo. Half are made with SD 1.5 and half with SD 2.1 base, and every image is finished by Stable Signature's watermarked decoder, so it carries the hidden watermark.

Both scripts live in this folder (`df_detect\1 create_fake_images`). They are run from the `df_detect` folder.

## Steps

1. **Tell Claude you're ready.** Claude then writes two scripts in this folder: `make_prompts.py` and `generate_fakes.py`. *They don't exist yet.*
2. **Wait for Claude to confirm** that both scripts are in place and pushed to GitHub.
3. **Open PowerShell in `df_detect`.** In File Explorer, go to `Thesis\Testing\df_detect`, click in the address bar, type `powershell` and press Enter.
4. **Make the prompts.** This takes a few seconds:
   ```powershell
   .\ThesisData\venv\Scripts\python.exe ".\1 create_fake_images\make_prompts.py"
   ```
   It writes `images\metadata\prompts.csv`, with one short prompt per real photo.
5. **Check `prompts.csv` in Excel.** Skim it and tell Claude about anything that looks wrong, such as prompts that are cut off, mention people, or don't match the photo.
6. **Plug in the laptop, then generate the images:**
   ```powershell
   .\ThesisData\venv\Scripts\python.exe ".\1 create_fake_images\generate_fakes.py"
   ```
   - A progress bar shows the run, which takes a few hours.
   - Images are saved to `images\fake`.
   - Each image gets a row in `images\metadata\fakes.csv` with its prompt, model and seed, so it can be made again.
   - If the run stops (sleep, restart, Ctrl+C), run the same command again. It picks up where it left off.
7. **Note the final count it prints and report it to Claude.** The watermark check comes next.

## Where things go

| Item | Location | In GitHub? |
|---|---|---|
| Scripts and these instructions | `df_detect\1 create_fake_images\` | Yes |
| Prompts and the image log | `df_detect\images\metadata\prompts.csv`, `fakes.csv` | Yes |
| Fake images | `df_detect\images\fake\` | No (synced by OneDrive) |
| Captions the prompts come from | `df_detect\images\real\metadata\` | No |

"""Download the selected Open Images V7 photos from the official CVDF bucket
(open-images-dataset, the same source Google's downloader.py uses), over HTTPS,
and check each file's MD5 against Open Images' recorded value.

Usage: python download_real_images.py [list_csv] [out_dir]
Standard library only. Safe to re-run: existing verified files are skipped.
"""
import base64, csv, hashlib, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).parent
LIST = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "metadata" / "selected_real_images.csv"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "real"
URL = "https://open-images-dataset.s3.amazonaws.com/{split}/{id}.jpg"


def md5_b64(data):
    return base64.b64encode(hashlib.md5(data).digest()).decode()


def fetch(row):
    iid, split, want = row["ImageID"], row["Subset"], row["OriginalMD5"]
    dest = OUT / f"{iid}.jpg"
    if dest.exists() and md5_b64(dest.read_bytes()) == want:
        return iid, "skipped", ""
    for attempt in range(4):
        try:
            with urllib.request.urlopen(URL.format(split=split, id=iid), timeout=60) as r:
                data = r.read()
            dest.write_bytes(data)
            return iid, "ok" if md5_b64(data) == want else "md5_mismatch", ""
        except Exception as e:  # noqa: BLE001
            err = str(e)
            time.sleep(2 ** attempt)
    return iid, "failed", err


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(open(LIST, encoding="utf-8")))
    log = HERE / "metadata" / "download_log.csv"
    counts, done = {}, 0
    with ThreadPoolExecutor(16) as ex, open(log, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["ImageID", "status", "error"])
        for fut in as_completed([ex.submit(fetch, r) for r in rows]):
            iid, status, err = fut.result()
            w.writerow([iid, status, err])
            counts[status] = counts.get(status, 0) + 1
            done += 1
            if done % 500 == 0:
                print(f"{done}/{len(rows)} {counts}", flush=True)
    print("finished", counts)


if __name__ == "__main__":
    main()

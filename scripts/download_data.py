"""Download the DBA Stack Exchange dump and extract Posts.xml, PostHistory.xml and Users.xml
into data/raw/.

Usage:
    python scripts/download_data.py
"""

import sys
from pathlib import Path

import py7zr
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from leftopen import config  # noqa: E402

WANTED = ["Posts.xml", "PostHistory.xml", "Users.xml"]


def download(url: str, dest: Path, retries: int = 10) -> None:
    """Download with resume: if the connection drops, continue from the bytes we already have."""
    if dest.exists():
        print(f"already downloaded: {dest}")
        return
    print(f"downloading {url}")
    tmp = dest.with_suffix(".part")
    total = int(requests.head(url, allow_redirects=True, timeout=60).headers["content-length"])
    for attempt in range(1, retries + 1):
        done = tmp.stat().st_size if tmp.exists() else 0
        if done >= total:
            break
        headers = {"Range": f"bytes={done}-"} if done else {}
        try:
            with requests.get(url, stream=True, timeout=60, headers=headers) as r:
                r.raise_for_status()
                mode = "ab" if r.status_code == 206 else "wb"  # 206 = server honoured Range
                if mode == "wb":
                    done = 0
                with open(tmp, mode) as f:
                    for chunk in r.iter_content(chunk_size=1 << 20):
                        f.write(chunk)
                        done += len(chunk)
                        print(f"\r  {done / 1e6:.0f} / {total / 1e6:.0f} MB", end="")
        except requests.RequestException as e:
            print(f"\n  connection problem (attempt {attempt}/{retries}): {e}")
    print()
    if tmp.stat().st_size != total:
        raise RuntimeError(f"download incomplete: {tmp.stat().st_size} of {total} bytes")
    tmp.rename(dest)


def extract(archive: Path, out_dir: Path) -> None:
    missing = [name for name in WANTED if not (out_dir / name).exists()]
    if not missing:
        print("all needed XML files already extracted")
        return
    print(f"extracting {missing}")
    with py7zr.SevenZipFile(archive, "r") as z:
        z.extract(path=out_dir, targets=missing)


def main() -> None:
    config.RAW_DIR.mkdir(parents=True, exist_ok=True)
    archive = config.RAW_DIR / f"{config.SITE}.7z"
    download(config.DUMP_URL, archive)
    extract(archive, config.RAW_DIR)
    for name in WANTED:
        path = config.RAW_DIR / name
        print(f"{path}: {path.stat().st_size / 1e6:.0f} MB")


if __name__ == "__main__":
    main()

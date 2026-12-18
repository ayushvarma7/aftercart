"""Download UCI Online Retail II (CC BY 4.0). Treated as untrusted input.

Checks: https only, size cap, zip magic bytes, exactly one expected .xlsx member,
no path traversal (we never extract by member name; we stream the member to a fixed filename).
"""

from __future__ import annotations

import hashlib
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

URL = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"
LICENSE = "CC BY 4.0"
CITATION = "Chen, D. (2012). Online Retail II [Dataset]. UCI Machine Learning Repository."
MAX_BYTES = 200 * 1024 * 1024
EXPECTED_MEMBER = "online_retail_II.xlsx"
ZIP_NAME = "online_retail_ii.zip"
XLSX_NAME = "online_retail_II.xlsx"


class DownloadError(RuntimeError):
    pass


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download(raw_dir: Path, url: str = URL, force: bool = False) -> dict[str, object]:
    if not url.startswith("https://"):
        raise DownloadError("only https URLs are allowed")
    raw_dir.mkdir(parents=True, exist_ok=True)
    zip_path = raw_dir / ZIP_NAME
    xlsx_path = raw_dir / XLSX_NAME
    if force or not zip_path.exists():
        try:
            with urllib.request.urlopen(url, timeout=60) as resp:  # noqa: S310
                total = 0
                with zip_path.open("wb") as out:
                    while chunk := resp.read(1 << 20):
                        total += len(chunk)
                        if total > MAX_BYTES:
                            raise DownloadError("download exceeds size cap")
                        out.write(chunk)
        except Exception as exc:  # network, DNS, cap
            zip_path.unlink(missing_ok=True)
            raise DownloadError(f"download failed: {exc}") from exc
    if not zipfile.is_zipfile(zip_path):
        raise DownloadError("downloaded file is not a zip archive")
    with zipfile.ZipFile(zip_path) as zf:
        members = [i for i in zf.infolist() if not i.is_dir()]
        if [m.filename for m in members] != [EXPECTED_MEMBER]:
            raise DownloadError(f"unexpected archive members: {[m.filename for m in members]}")
        if members[0].file_size > MAX_BYTES:
            raise DownloadError("archive member too large")
        if force or not xlsx_path.exists():
            with zf.open(members[0]) as src, xlsx_path.open("wb") as dst:
                while chunk := src.read(1 << 20):
                    dst.write(chunk)
    return {
        "source_url": url,
        "license": LICENSE,
        "citation": CITATION,
        "zip_sha256": sha256_of(zip_path),
        "zip_bytes": zip_path.stat().st_size,
    }


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "data/raw")
    print(json.dumps(download(out), indent=2))

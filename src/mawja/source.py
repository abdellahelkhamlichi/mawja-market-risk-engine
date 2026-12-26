"""Download the pinned files. Each one is checked against the fingerprint kept in configs/sources.yaml."""

from __future__ import annotations

import hashlib
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from mawja.config import RAW, sources


def _get(url: str, target: Path, sha: str) -> Path:
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        part = target.with_suffix(target.suffix + ".part")
        with urllib.request.urlopen(url, timeout=180) as answer, open(part, "wb") as out:
            while chunk := answer.read(1 << 20):
                out.write(chunk)
        part.rename(target)
    if hashlib.sha256(target.read_bytes()).hexdigest() != sha:
        raise ValueError(f"{target}: this is not the file used in the study")
    return target


def path(source: str, name: str) -> Path:
    return RAW / source / name


def fetch(names: list[str] | None = None) -> int:
    """All files, 71 MB, or those of a few sources. Returns how many there are."""
    jobs = [(f"{s['url']}/{f['path']}", path(name, Path(f["path"]).name), f["sha256"])
            for name, s in sources().items() if names is None or name in names for f in s["files"]]
    with ThreadPoolExecutor(6) as pool:
        return len(list(pool.map(lambda j: _get(*j), jobs)))

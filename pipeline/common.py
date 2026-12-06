"""Shared helpers for the Pollie Check data pipeline.

Rule for the whole pipeline: every fact that reaches the website carries the
link it came from and the date it was checked. Collectors only fetch and save
raw copies into evidence/. The builder reads evidence/ and writes the site data.
The gatekeeper (check.py) decides whether that data may be published.
"""
from __future__ import annotations

import datetime as dt
import gzip
import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE = ROOT / "evidence"
CONFIG = ROOT / "config"
DATA_OUT = ROOT / "src" / "data"
PUBLIC_OUT = ROOT / "public"

USER_AGENT = (
    "PollieCheck/2.0 (public-interest fact checker; weekly refresh; "
    "contact via the project's GitHub page)"
)


def today() -> str:
    return dt.date.today().isoformat()


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def fetch(url: str, *, binary: bool = False, tries: int = 4, pause: float = 1.0):
    """GET a URL politely, with retries. Returns text (or bytes if binary)."""
    last = None
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=60) as r:
                body = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    body = gzip.decompress(body)
            time.sleep(pause)
            if binary:
                return body
            return body.decode("utf-8", errors="replace")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:  # network hiccup: retry
            last = e
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Could not fetch {url}: {last}")


def save_evidence(source: str, name: str, payload, *, meta: dict | None = None) -> Path:
    """Save a raw copy of what a source said, with when and where it came from.

    Files land in evidence/<source>/<name>.json.gz and are overwritten each run;
    git history keeps every earlier version, so any past answer can be proven.
    """
    folder = EVIDENCE / source
    folder.mkdir(parents=True, exist_ok=True)
    record = {"fetched": now_iso(), **(meta or {}), "data": payload}
    raw = json.dumps(record, ensure_ascii=False, indent=1, sort_keys=True).encode()
    path = folder / f"{name}.json.gz"
    # Fixed mtime keeps the gzip bytes identical when nothing changed (clean git diffs).
    with open(path, "wb") as fh, gzip.GzipFile(fileobj=fh, mode="wb", mtime=0) as gz:
        gz.write(raw)
    return path


def load_evidence(source: str, name: str) -> dict:
    path = EVIDENCE / source / f"{name}.json.gz"
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        return json.load(fh)


def list_evidence(source: str) -> list[str]:
    folder = EVIDENCE / source
    if not folder.exists():
        return []
    return sorted(p.name[: -len(".json.gz")] for p in folder.glob("*.json.gz"))


def load_config(name: str):
    with open(CONFIG / name, encoding="utf-8") as fh:
        return json.load(fh)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def slugify(name: str) -> str:
    import re
    import unicodedata

    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    s = re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower()
    return s


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=1)
        fh.write("\n")

"""Import data captured through a real browser into evidence/.

Used for the first build, where pages were read in a browser rather than by the
scheduled job. The parsed shape is identical to what the collectors save, so the
builder treats both the same way.

usage: python pipeline/import_browser_capture.py <capture.txt> <source> <name> [meta-json]
"""
import json
import sys

from common import save_evidence


def main():
    path, source, name = sys.argv[1:4]
    meta = json.loads(sys.argv[4]) if len(sys.argv) > 4 else {}
    raw = json.load(open(path))
    text = raw[0]["text"] if isinstance(raw, list) else raw
    payload, _ = json.JSONDecoder().raw_decode(text)
    if isinstance(payload, str):
        payload = json.loads(payload)
    meta.setdefault("captured_with", "browser")
    out = save_evidence(source, name, payload, meta=meta)
    print(out)


if __name__ == "__main__":
    main()

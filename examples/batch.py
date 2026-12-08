"""Batch: read every image in a folder and write the key fields to out/documents.csv.
One /document/read call per image (each image is treated as a front side).

Usage: python examples/batch.py [folder] [--concurrency 3]
"""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from _common import OUT, SAMPLES_DIR, client, run
from veristack import VeristackError, parse_read

COLUMNS = ["file", "document", "country", "score", "name", "number", "birth", "expiry", "checks_failed", "error"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", nargs="?", default=str(SAMPLES_DIR))
    ap.add_argument("--concurrency", type=int, default=3)
    args = ap.parse_args()

    vs = client()
    folder = Path(args.folder)
    files = sorted(p for p in folder.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"))
    if not files:
        raise SystemExit(f"No images in {folder}")

    def read_one(path: Path) -> dict:
        try:
            d = parse_read(vs.read_document(path))
            f = d["fields"]
            print(f"OK   {path.name}: {d['document_name'] or 'not recognised'}")
            return {
                "file": path.name,
                "document": d["document_name"] or "",
                "country": d["country"] or "",
                "score": d["score"] if d["score"] is not None else "",
                "name": f.get("surnameAndGivenNames") or " ".join(x for x in (f.get("givenNames"), f.get("surname")) if x),
                "number": f.get("documentNumber", ""),
                "birth": f.get("dateOfBirth", ""),
                "expiry": f.get("dateOfExpiry", ""),
                "checks_failed": " ".join(c["key"] for c in d["checks"] if c["status"] == "fail"),
                "error": "",
            }
        except VeristackError as e:
            print(f"FAIL {path.name}: {e}")
            return {"file": path.name, "error": str(e)}

    with ThreadPoolExecutor(max_workers=max(1, args.concurrency)) as pool:
        rows = list(pool.map(read_one, files))

    OUT.mkdir(exist_ok=True)
    out = OUT / "documents.csv"
    with out.open("w", newline="", encoding="utf-8-sig") as fh:  # BOM so Excel reads UTF-8
        writer = csv.DictWriter(fh, fieldnames=COLUMNS, quoting=csv.QUOTE_ALL)
        writer.writeheader()
        writer.writerows(rows)
    print(f"\n{len(rows)} row(s) -> {out}")


if __name__ == "__main__":
    run(main)

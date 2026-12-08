"""Read an ID: classification, OCR fields, MRZ, barcode, checks and image crops.

Usage: python examples/read.py [front.jpg] [back.jpg] [--json]
Image crops (portrait, signature, ...) are saved to out/<front-name>/.
"""
import argparse
import base64
import re

from _common import OUT, client, image_arg, run, show
from veristack import KEY_FIELDS, humanize, is_past, key_fields_of, parse_read

ICON = {"pass": "OK", "fail": "FAIL", "skip": "-"}


def section(title, rows):
    if not rows:
        return
    print(f"\n{title}")
    w = min(28, max(len(k) for k, _ in rows))
    for k, v in rows:
        print(f"  {k:<{w}}  {v}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("front", nargs="?")
    ap.add_argument("back", nargs="?")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    vs = client()
    front = image_arg(args.front, "doc-nv-license-front.jpg")
    back = image_arg(args.back) if args.front else image_arg(None, "doc-nv-license-back.jpg")

    raw = vs.read_document(front, back)
    if args.json:
        show("POST /document/read", raw)
    doc = parse_read(raw)

    if not doc["recognised"]:
        print("\nDocument not recognised. Try a sharper, straight-on photo.")
        return

    verified = "" if doc["verified"] is None else (" | verified" if doc["verified"] else " | NOT verified")
    print(f"\n{doc['document_name']}\n{doc['country']} | recognition score {doc['score']}{verified}")

    f = doc["fields"]

    def value(k):
        v = f[k].replace("\n", ", ")
        return f"{v}  (EXPIRED)" if k == "dateOfExpiry" and is_past(v) else v

    section("Holder & document", [(humanize(k), value(k)) for k in key_fields_of(f)])
    section("Other printed fields", [(humanize(k), v.replace("\n", ", ")) for k, v in f.items() if k not in KEY_FIELDS])
    section("MRZ", [(humanize(k), v) for k, v in doc["mrz"].items()])
    section("Barcode", [(humanize(k), v) for k, v in doc["barcode"].items()])
    section("Checks", [(f"{ICON[c['status']]} {c['label']}", c["reason"] or c["status"]) for c in doc["checks"]])
    section("Image quality", [(q["label"], "ok" if q["value"] == 1 else str(q["value"])) for q in doc["quality"]])

    if doc["images"]:
        folder = OUT / front.stem
        folder.mkdir(parents=True, exist_ok=True)
        for im in doc["images"]:
            name = re.sub(r"[^\w-]+", "_", im["name"])
            (folder / f"p{im['page']}-{name}.jpg").write_bytes(base64.b64decode(im["b64"]))
        extra = " (portrait included, ready for face matching)" if doc["portrait"] else ""
        print(f"\n{len(doc['images'])} image crop(s) saved to {folder}{extra}")


if __name__ == "__main__":
    run(main)

"""Document liveness: is this a genuine physical document, or a screen, photocopy or edited image?

Usage: python examples/liveness.py [front.jpg] [back.jpg] [--json]
"""
import argparse

from _common import client, image_arg, run, show
from veristack import parse_liveness

ICON = {"pass": "OK", "fail": "FAIL", "skip": "-"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("front", nargs="?")
    ap.add_argument("back", nargs="?")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    vs = client()
    raw = vs.document_liveness(image_arg(args.front, "doc-passport.jpg"), image_arg(args.back))
    if args.json:
        show("POST /document/liveness", raw)
    r = parse_liveness(raw)

    if not r["supported"]:
        print(f"\nNo supported document recognised (overall: {r['overall'] or 'none'}).")
        return
    print(f"\n{r['document_name'] or 'Document'}")
    print(f"Result: {'GENUINE' if r['authentic'] else 'NOT GENUINE'} ({r['label']})")

    for p in r["pages"]:
        print(f"\nPage {p['index']} ({'front' if p['index'] == 0 else 'back'}): {p['overall']}")
        for g in p["groups"]:
            if g["score"] is not None:
                print(f"  % {g['title']}: {g['score']}%")
            else:
                print(f"  {ICON[g['status']]} {g['title']}: {g['status']}")
            for c in g["checks"]:
                print(f"      {ICON[c['status']]} {c['title']}")
    if r["failed"]:
        print(f"\nFailed: {'; '.join(r['failed'])}")


if __name__ == "__main__":
    run(main)

"""Full document check: read + authenticity in parallel, then one decision.

Usage: python examples/verify.py [front.jpg] [back.jpg]
"""
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from _common import client, image_arg, run
from veristack import decide, parse_liveness, parse_read


def main():
    vs = client()
    if len(sys.argv) > 1:
        front = image_arg(sys.argv[1])
        back = image_arg(sys.argv[2]) if len(sys.argv) > 2 else None
    else:
        front, back = image_arg(None, "doc-passport-card-front.jpg"), image_arg(None, "doc-passport-card-back.jpg")

    t = time.time()
    with ThreadPoolExecutor(max_workers=2) as pool:
        f_read = pool.submit(vs.read_document, front, back)
        f_live = pool.submit(vs.document_liveness, front, back)
        read, live = parse_read(f_read.result()), parse_liveness(f_live.result())
    result = decide(read, live)

    f = read["fields"]
    holder = f.get("surnameAndGivenNames") or " ".join(x for x in (f.get("givenNames"), f.get("surname")) if x) or "-"
    genuine = ("yes" if live["authentic"] else "no") if live["supported"] else "not checkable"
    print(f"\nDocument   {read['document_name'] or 'not recognised'}")
    print(f"Holder     {holder}")
    print(f"Number     {f.get('documentNumber', '-')}")
    print(f"Expires    {f.get('dateOfExpiry', '-')}")
    print(f"Genuine    {genuine}")
    print(f"Checks     {'  '.join(c['key'] + ':' + c['status'] for c in read['checks']) or '-'}")
    reasons = f" ({'; '.join(result['reasons'])})" if result["reasons"] else ""
    print(f"\nDecision: {result['decision']}{reasons}")
    print(f"(2 API calls in parallel, {int((time.time() - t) * 1000)} ms)")


if __name__ == "__main__":
    run(main)

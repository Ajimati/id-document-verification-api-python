"""Turns raw /document/read and /document/liveness responses into simple,
display-ready dicts. (The browser page uses the JavaScript twin, web/lib/parse.js.)"""
from __future__ import annotations

import re
from datetime import date

STATUS = {1: "pass", 0: "fail", 2: "skip"}  # /document/read status numbers
STATUS_STR = {"success": "pass", "fail": "fail", "notChecked": "skip"}  # /document/liveness

CHECK_LABELS = {
    "docType": "Document type recognized",
    "expiry": "Document not expired",
    "imageQA": "Image quality",
    "mrz": "MRZ consistent",
    "portrait": "Portrait comparison",
    "security": "Security features",
    "text": "Text fields valid",
    "vds": "Visible digital seal",
}
QUALITY_LABELS = {
    "bounds": "Fully in frame",
    "focus": "In focus",
    "glares": "No glare",
    "occlusion": "Nothing covering",
    "perspective": "Straight-on angle",
    "resolution": "Resolution",
}
# The OCR fields most apps need, in display order.
KEY_FIELDS = [
    "surnameAndGivenNames", "surname", "givenNames", "documentNumber", "dateOfBirth", "sex",
    "nationality", "dateOfIssue", "dateOfExpiry", "issuingStateName", "address", "documentStatus",
]


def humanize(key: str) -> str:
    """"dateOfBirth" -> "Date of birth"."""
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", str(key)).replace("_", " ").lower()
    s = s[:1].upper() + s[1:]
    return re.sub(r"\b(mrz|id|dl|dob)\b", lambda m: m.group(0).upper(), s, flags=re.I)


def key_fields_of(fields: dict) -> list[str]:
    """KEY_FIELDS that are present, minus surname/givenNames when the combined name exists."""
    skip = {"surname", "givenNames"} if fields.get("surnameAndGivenNames") else set()
    return [k for k in KEY_FIELDS if fields.get(k) and k not in skip]


def is_past(value: str | None) -> bool:
    """True when an ISO date (YYYY-MM-DD...) is in the past."""
    try:
        return bool(value) and date.fromisoformat(str(value)[:10]) < date.today()
    except ValueError:
        return False


def _flat(o) -> dict[str, str]:
    if not isinstance(o, dict):
        return {}
    return {
        k: str(v)
        for k, v in o.items()
        if isinstance(v, (str, int, float)) and str(v) != "" and k not in ("mdata", "validState")
    }


def parse_read(res: dict) -> dict:
    v = res.get("verification") or {}
    images = [
        {
            "name": im.get("name", "Image"),
            "b64": im.get("image", ""),
            "page": im.get("pageIndex", 0),
            "type": im.get("type"),
            "rect": im.get("rect"),
        }
        for im in res.get("images") or []
        if im.get("image")
    ]
    iq = res.get("imageQuality") or {}
    return {
        "recognised": bool(res.get("documentName")),
        "document_name": res.get("documentName"),
        "country": res.get("countryName"),
        "score": res.get("score"),
        "error_code": res.get("errorCode"),
        "fields": _flat(res.get("ocr")),
        "mrz": _flat(res.get("mrz")),
        "barcode": _flat(res.get("barcode")),
        "checks": [
            {
                "key": k,
                "label": CHECK_LABELS.get(k, humanize(k)),
                "status": STATUS.get((c or {}).get("result"), "skip"),
                "reason": (c or {}).get("reason"),
            }
            for k, c in (v.get("checks") or {}).items()
        ],
        "verified": None if "result" not in v else v["result"] == 1,
        "quality": [
            {"key": k, "label": QUALITY_LABELS.get(k, humanize(k)), "value": float(val)}
            for k, val in (iq.get("checks") or {}).items()
        ],
        "quality_ok": None if "result" not in iq else iq["result"] == 1,
        "images": images,
        "portrait": next((im["b64"] for im in images if im["name"].lower() == "portrait"), None),
    }


def parse_liveness(res: dict) -> dict:
    sec = res.get("security") or {}
    pages = []
    for p in sec.get("pages") or []:
        groups = []
        for k, g in p.items():
            if k in ("pageIndex", "overall", "label") or not isinstance(g, dict):
                continue
            groups.append({
                "key": k,
                "title": g.get("title") or humanize(k),
                "status": STATUS_STR.get(g.get("result"), "skip"),
                "score": g.get("score") if isinstance(g.get("score"), (int, float)) else None,
                "checks": [
                    {"key": ck, "title": (c or {}).get("title") or humanize(ck),
                     "status": STATUS_STR.get((c or {}).get("result"), "skip")}
                    for ck, c in (g.get("checks") or {}).items()
                ],
            })
        pages.append({"index": p.get("pageIndex", 0), "overall": p.get("overall"), "label": p.get("label"), "groups": groups})

    failed = []
    for p in pages:
        for g in p["groups"]:
            if g["status"] == "fail":
                failed.append(g["title"])
            failed += [f"{g['title']}: {c['title']}" for c in g["checks"] if c["status"] == "fail"]

    return {
        "supported": sec.get("overall") in ("success", "fail"),
        "authentic": sec.get("overall") == "success",
        "overall": sec.get("overall"),
        "label": sec.get("label"),
        "document_name": res.get("documentName"),
        "pages": pages,
        "failed": failed,
    }


def decide(read: dict, live: dict | None) -> dict:
    """Combine both results into one decision. Demo rules; adapt them to your own risk policy.

    APPROVE: recognised, not expired, genuine. REVIEW: unsure. REJECT: clearly fails.
    """
    checks = {c["key"]: c["status"] for c in read["checks"]}
    reasons = []
    if not read["recognised"]:
        reasons.append("document not recognised")
    if checks.get("expiry") == "fail" or is_past(read["fields"].get("dateOfExpiry")):
        reasons.append("document expired")
    mrz_fail = checks.get("mrz") == "fail"
    if mrz_fail:
        reasons.append("MRZ does not match the printed fields")
    if live and live["supported"] and not live["authentic"]:
        reasons.append(f"not genuine ({'; '.join(live['failed']) or live['label']})")
    if live and not live["supported"]:
        reasons.append("authenticity not checkable for this document")
    if read["quality_ok"] is False:
        reasons.append("poor image quality")

    hard = not read["recognised"] or (live and live["supported"] and not live["authentic"]) or mrz_fail
    return {"decision": "REJECT" if hard else "REVIEW" if reasons else "APPROVE", "reasons": reasons}

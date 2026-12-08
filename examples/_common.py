"""Shared setup for the examples: puts the project on sys.path, loads .env,
builds a client, resolves sample images and prints results."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
# Windows consoles may not default to UTF-8 (document text can contain accents).
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from veristack import Veristack, VeristackError  # noqa: E402
from veristack.core import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")
SAMPLES_DIR = ROOT / os.environ.get("VERISTACK_SAMPLES_DIR", "samples")
OUT = ROOT / "out"


def client() -> Veristack:
    key = os.environ.get("VERISTACK_API_KEY")
    if not key:
        sys.exit("Missing VERISTACK_API_KEY. Copy .env.example to .env and add your key.")
    return Veristack(key, base_url=os.environ.get("VERISTACK_BASE_URL") or "https://veristack.id/api/v1")


def image_arg(arg: str | None, fallback: str | None = None) -> Path | None:
    """Resolve an image argument, or fall back to a file in samples/."""
    p = arg or fallback
    if not p:
        return None
    path = Path(p)
    if not path.exists():
        path = SAMPLES_DIR / p
    if not path.exists():
        sys.exit(f"Image not found: {p}")
    return path.resolve()


def _shorten(v, key=None):
    if isinstance(v, str) and len(v) > 120:
        return f"{v[:40]}... ({len(v)} chars)"
    if key == "landmark_68" and isinstance(v, list):
        return f"[{len(v)} points]"
    if isinstance(v, dict):
        return {k: _shorten(x, k) for k, x in v.items()}
    if isinstance(v, list):
        return [_shorten(x) for x in v]
    return v


def show(label: str, data) -> None:
    """Print JSON with long base64 strings and landmark lists shortened."""
    print(f"\n=== {label} ===")
    print(json.dumps(_shorten(data), indent=2, ensure_ascii=False))


def run(main) -> None:
    """Run an example's main(), printing API errors clearly."""
    try:
        main()
    except VeristackError as e:
        print(f"\nAPI error {e.status}{f' ({e.code})' if e.code else ''}: {e}", file=sys.stderr)
        if isinstance(e.body, dict):
            print(json.dumps(e.body, indent=2), file=sys.stderr)
        sys.exit(1)

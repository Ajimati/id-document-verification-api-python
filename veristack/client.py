"""Veristack document APIs.

    POST /document/read      classify an ID, read OCR / MRZ / barcode, crop the portrait
    POST /document/liveness  genuine physical document vs. screen, photocopy or edit

Both take multipart/form-data with the front image in ``images`` and,
optionally, a second ``images`` file for the back.
"""
from __future__ import annotations

from typing import Any

from .core import Image, VeristackCore


class Veristack(VeristackCore):
    def read_document(self, front: Image, back: Image | None = None) -> dict[str, Any]:
        """Raw /document/read response. Use parse_read() for a simpler shape."""
        return self.multipart("/document/read", [("images", front), ("images", back)])

    def document_liveness(self, front: Image, back: Image | None = None) -> dict[str, Any]:
        """Raw /document/liveness response. Use parse_liveness() for a simpler shape."""
        return self.multipart("/document/liveness", [("images", front), ("images", back)])

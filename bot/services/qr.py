"""QR code generation helpers."""

from __future__ import annotations

from io import BytesIO

import qrcode


def build_qr_png(data: str) -> bytes:
    qr = qrcode.QRCode(
        version=None,
        box_size=10,
        border=2,
    )
    qr.add_data(data)
    qr.make(fit=True)
    image = qr.make_image(fill_color="black", back_color="white")
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()

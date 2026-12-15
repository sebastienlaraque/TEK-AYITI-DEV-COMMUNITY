"""Avatar : image décodée, recadrée en carré 256 px et RÉ-ENCODÉE en WebP (aucune donnée d'origine conservée)."""

import base64
import binascii
import io
from uuid import UUID

from django.db.models import F
from PIL import Image, UnidentifiedImageError

from shared.domain.errors import ValidationError

from .models import User

MAX_BYTES = 2 * 1024 * 1024
SIZE = 256
ALLOWED = {"PNG", "JPEG", "WEBP", "GIF"}
# 16 Mpx (4000 × 4000) : ≈ 48 Mo une fois décodée en RVB, sur une instance de 512 Mo partagée (audit F4).
MAX_PIXELS = 16_000_000
Image.MAX_IMAGE_PIXELS = MAX_PIXELS  # au-delà du double, Pillow refuse même d'ouvrir l'image (bombe)


def process(data_url: str) -> bytes:
    payload = data_url.split(",", 1)[-1]
    try:
        raw = base64.b64decode(payload, validate=True)
    except (binascii.Error, ValueError) as e:
        raise ValidationError("Image illisible.", details={"image": ["invalid"]}) from e
    if len(raw) > MAX_BYTES:
        raise ValidationError("Image trop lourde (2 Mo maximum).", details={"image": ["too_large"]})
    try:
        with Image.open(io.BytesIO(raw)) as src:
            if src.format not in ALLOWED:
                raise ValidationError("Format non pris en charge (PNG, JPEG, WebP ou GIF).", details={"image": ["format"]})
            if src.width * src.height > MAX_PIXELS:
                raise ValidationError("Image trop grande.", details={"image": ["too_large"]})
            img = src.convert("RGB")
            side = min(img.size)
            left, top = (img.width - side) // 2, (img.height - side) // 2
            img = img.crop((left, top, left + side, top + side)).resize((SIZE, SIZE), Image.Resampling.LANCZOS)
            out = io.BytesIO()
            img.save(out, format="WEBP", quality=85)
            return out.getvalue()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, Image.DecompressionBombWarning) as e:
        raise ValidationError("Image illisible.", details={"image": ["invalid"]}) from e


def save(user_id: UUID, data_url: str) -> int:
    User.objects.filter(pk=user_id).update(avatar=process(data_url), avatar_mime="image/webp",
                                           avatar_version=F("avatar_version") + 1)
    return int(User.objects.filter(pk=user_id).values_list("avatar_version", flat=True).get())


def remove(user_id: UUID) -> None:
    User.objects.filter(pk=user_id).update(avatar=None, avatar_mime="", avatar_version=F("avatar_version") + 1)


def load(user_id: UUID) -> tuple[bytes, str] | None:
    row = User.objects.filter(pk=user_id).values_list("avatar", "avatar_mime").first()
    if not row or not row[0]:
        return None
    return bytes(row[0]), row[1] or "image/webp"

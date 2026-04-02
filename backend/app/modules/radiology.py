"""Medical image analysis module."""

import base64
import io
from typing import Any

import structlog

logger = structlog.get_logger(__name__)


def validate_medical_image(image_data: str, modality: str) -> dict[str, Any]:
    """Validate and preprocess a base64-encoded medical image.

    Returns metadata about the image. Actual analysis requires the model.
    """
    try:
        raw = base64.b64decode(image_data)
        from PIL import Image

        img = Image.open(io.BytesIO(raw))

        return {
            "valid": True,
            "format": img.format,
            "size": img.size,
            "mode": img.mode,
            "modality": modality,
            "file_size_bytes": len(raw),
        }
    except Exception as e:
        logger.warning("image_validation_failed", error=str(e))
        return {"valid": False, "error": str(e)}


def build_radiology_context(
    image_metadata: dict[str, Any],
    modality: str,
    clinical_indication: str | None = None,
) -> str:
    """Build radiology context for inference prompt."""
    parts = ["Radiology Context:"]
    parts.append(f"Imaging modality: {modality.upper()}")

    if image_metadata.get("valid"):
        parts.append(f"Image dimensions: {image_metadata.get('size', 'unknown')}")

    if clinical_indication:
        parts.append(f"Clinical indication: {clinical_indication}")

    parts.append(
        "Note: Image analysis is performed by the model. "
        "Always recommend official radiologist interpretation for clinical decisions."
    )

    return "\n".join(parts)

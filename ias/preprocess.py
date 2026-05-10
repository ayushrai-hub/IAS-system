"""
preprocess.py — Image preprocessing for scanned PDFs before OCR.
Applies deskew, binarization, contrast enhancement, denoising.
Uses OpenCV and PIL. Graceful fallback if libraries unavailable.
"""
import io, logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# Check available libraries
_HAS_OPENCV = False
_HAS_PIL = False
_HAS_PDF2IMAGE = False
try:
    import cv2
    _HAS_OPENCV = True
except ImportError:
    pass
try:
    from PIL import Image, ImageEnhance, ImageFilter
    _HAS_PIL = True
except ImportError:
    pass
try:
    from pdf2image import convert_from_path
    _HAS_PDF2IMAGE = True
except ImportError:
    pass


def preprocess_and_get_pdf_bytes(pdf_path: str,
                                  dpi: int = 300,
                                  contrast: float = 1.5,
                                  binarize: bool = True,
                                  denoise: bool = True,
                                  deskew: bool = True,
                                  max_pages: int = 50) -> bytes:
    """
    Preprocess scanned PDF pages and return bytes of a new PDF.
    Applies: deskew → contrast enhancement → binarization → denoising.

    Falls back gracefully if preprocessing libraries unavailable.

    Args:
        pdf_path: Path to input PDF
        dpi: Target DPI for conversion
        contrast: Contrast multiplier (>1 = more contrast)
        binarize: Whether to apply threshold binarization
        denoise: Whether to apply median denoising
        deskew: Whether to attempt deskew correction
        max_pages: Max pages to process

    Returns:
        PDF bytes (preprocessed) or original file bytes on fallback
    """
    if not _HAS_PDF2IMAGE or not _HAS_PIL:
        logger.info("Preprocessing unavailable (pdf2image/PIL missing); returning original PDF bytes")
        with open(pdf_path, "rb") as f:
            return f.read()

    try:
        pages = convert_from_path(pdf_path, dpi=dpi, fmt="jpeg")
    except Exception as e:
        logger.warning(f"pdf2image conversion failed: {e}; returning original")
        with open(pdf_path, "rb") as f:
            return f.read()

    pages = pages[:max_pages]
    processed_images = []

    for i, page in enumerate(pages):
        try:
            img = page.convert("RGB")

            if deskew and _HAS_OPENCV:
                img = _deskew_opencv(img)

            if contrast != 1.0:
                enhancer = ImageEnhance.Contrast(img)
                img = enhancer.enhance(contrast)

            if binarize:
                img = _binarize(img)

            if denoise:
                img = img.filter(ImageFilter.MedianFilter(size=3))

            processed_images.append(img)
        except Exception as e:
            logger.warning(f"Page {i+1} preprocessing failed: {e}")
            processed_images.append(page)

    # Write preprocessed pages back to PDF bytes
    pdf_bytes_io = io.BytesIO()
    try:
        first = processed_images[0]
        rest = processed_images[1:] if len(processed_images) > 1 else []
        first.save(pdf_bytes_io, format="PDF", save_all=True, append_images=rest,
                   resolution=dpi)
    except Exception as e:
        logger.warning(f"PDF reconstruction failed: {e}; returning original")
        with open(pdf_path, "rb") as f:
            return f.read()

    logger.info(f"Preprocessed {len(processed_images)} pages → {len(pdf_bytes_io.getvalue())} bytes PDF")
    return pdf_bytes_io.getvalue()


def _deskew_opencv(pil_image) -> "Image":
    """Deskew image using OpenCV. Returns PIL Image."""
    if not _HAS_OPENCV:
        return pil_image
    try:
        import numpy as np
        img_np = np.array(pil_image)
        gray = cv2.cvtColor(img_np, cv2.COLOR_RGB2GRAY)
        coords = np.column_stack(np.where(gray > 0))
        if len(coords) < 10:
            return pil_image
        angle = cv2.minAreaRect(coords)[-1]
        if angle < -45:
            angle = 90 + angle
        if abs(angle) < 0.5:
            return pil_image
        h, w = img_np.shape[:2]
        center = (w // 2, h // 2)
        M = cv2.getRotationMatrix2D(center, angle, 1.0)
        rotated = cv2.warpAffine(img_np, M, (w, h),
                                 flags=cv2.INTER_CUBIC,
                                 borderMode=cv2.BORDER_REPLICATE)
        from PIL import Image as PILImage
        return PILImage.fromarray(rotated)
    except Exception as e:
        logger.debug(f"Deskew failed: {e}")
        return pil_image


def _binarize(pil_image, threshold: int = 200) -> "Image":
    """Apply adaptive binarization. Returns PIL Image."""
    gray = pil_image.convert("L")
    try:
        if _HAS_OPENCV:
            import numpy as np
            import cv2
            img_np = np.array(gray)
            _, binary = cv2.threshold(img_np, threshold, 255, cv2.THRESH_BINARY)
            from PIL import Image as PILImage
            return PILImage.fromarray(binary)
    except Exception:
        pass
    # Fallback: simple threshold via PIL
    return gray.point(lambda x: 255 if x > threshold else 0, mode="L")


def estimate_dpi_from_image(pil_image, reference_width_mm: float = 210.0) -> int:
    """
    Estimate DPI from a PIL image assuming A4 width reference.
    Useful for understanding scan quality.
    """
    width_px = pil_image.width
    width_inches = reference_width_mm / 25.4
    return int(width_px / width_inches) if width_inches > 0 else 72


def quality_check_pdf(pdf_path: str) -> dict:
    """
    Quick quality check on a PDF before preprocessing.
    Returns dict with recommendations.
    """
    if not _HAS_PDF2IMAGE:
        return {"needs_preprocessing": False, "reason": "pdf2image unavailable"}
    try:
        pages = convert_from_path(pdf_path, dpi=150, fmt="jpeg", first_page=1, last_page=1)
        if not pages:
            return {"needs_preprocessing": False, "reason": "no pages"}
        dpi_est = estimate_dpi_from_image(pages[0])
        needs = dpi_est < 200
        return {
            "needs_preprocessing": needs,
            "estimated_dpi": dpi_est,
            "reason": f"Estimated DPI: {dpi_est}" if needs else "Good quality",
        }
    except Exception as e:
        return {"needs_preprocessing": False, "reason": f"Check failed: {e}"}
"""Soft edges for hair and fur: ViTMatte refines the band around SAM's outline.

SAM's masks are hard-edged: a strand of hair is either in or out. ViTMatte
(hustvl/vitmatte-small-composition-1k, Apache-2.0, about 100 MB from
Hugging Face, no sign-in) takes the picture and a trimap (sure-keep,
sure-remove, and an unsure band between) and works out how much of each
unsure pixel is foreground. BBG builds the trimap from the mask it already
has, and runs the model only on the box around the unsure band (scaled down
if large), so the cost goes with the outline, not the whole frame.

It runs on PyTorch (Windows and Linux); the Mac build has MLX and no PyTorch,
so the option is off there for now. It works frame by frame, so fine hair
can shimmer a little in video; edge smoothing helps.
"""

from __future__ import annotations

import importlib.util

import cv2
import numpy as np

MODEL_ID = "hustvl/vitmatte-small-composition-1k"
MODEL_SIZE = "about 100 MB"
LICENSE = "Apache-2.0"
_FILES = ["config.json", "preprocessor_config.json", "model.safetensors"]


def available() -> bool:
    """PyTorch and transformers are installed (Windows and Linux builds)."""
    return all(importlib.util.find_spec(m) is not None for m in ("torch", "transformers"))


def model_cached() -> bool:
    try:
        from huggingface_hub import try_to_load_from_cache

        return all(isinstance(try_to_load_from_cache(MODEL_ID, f), str) for f in _FILES)
    except Exception:
        return False


def download(progress=None) -> str:
    from huggingface_hub import snapshot_download

    return snapshot_download(MODEL_ID, allow_patterns=_FILES)


def band_width(height: int, width: int) -> int:
    """The unsure band's half-width in pixels: wide enough for loose hair."""
    return max(3, int(round(0.008 * max(height, width))))


def trimap(alpha: np.ndarray, band: int) -> np.ndarray:
    """255 sure-keep, 0 sure-remove, 128 unsure: `band` pixels either side of the outline."""
    inside = (alpha > 0.5).astype(np.uint8)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * band + 1, 2 * band + 1))
    sure_fg = cv2.erode(inside, k)
    maybe = cv2.dilate(inside, k)
    out = np.full(alpha.shape, 128, np.uint8)
    out[sure_fg > 0] = 255
    out[maybe == 0] = 0
    return out


def _box(x: np.ndarray, r: int) -> np.ndarray:
    return cv2.blur(x, (2 * r + 1, 2 * r + 1), borderType=cv2.BORDER_REFLECT)


def _blur_fusion(image, fg, bg, alpha, r):
    a = alpha[..., None]
    ba = _box(alpha, r)[..., None]
    blurred_fg = _box(fg * a, r) / (ba + 1e-5)
    blurred_bg = _box(bg * (1 - a), r) / ((1 - ba) + 1e-5)
    fg = blurred_fg + a * (image - a * blurred_fg - (1 - a) * blurred_bg)
    return np.clip(fg, 0.0, 1.0), blurred_bg


def estimate_foreground(rgb: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    """The foreground's own colour where alpha is soft, so the old background
    doesn't show through as a halo (blur fusion: Forte and Pitié, "Approximate
    Fast Foreground Colour Estimation", ICIP 2021). Same dtype as `rgb`."""
    full = 65535.0 if rgb.dtype == np.uint16 else 255.0
    image = rgb.astype(np.float32) / full
    a = alpha.astype(np.float32)
    r1 = max(8, int(round(0.04 * max(a.shape))))  # coarse pass, then a fine one
    fg, bg = _blur_fusion(image, image, image, a, r1)
    fg, _ = _blur_fusion(image, fg, bg, a, 3)
    soft = (a > 0.002) & (a < 0.998)  # outside the edges the picture is kept exactly
    out = rgb.copy()
    out[soft] = np.clip(fg[soft] * full + 0.5, 0, full).astype(rgb.dtype)
    return out


class Matter:
    def __init__(self, device: str | None = None, model=None, processor=None, max_side: int = 1536):
        self.device = device
        self.model = model
        self.processor = processor
        self.max_side = max_side
        self.dtype = None

    def load(self) -> "Matter":
        import torch

        from .backends.sam3_torch import pick_device

        self.device = self.device or pick_device()
        self.dtype = torch.float16 if self.device == "cuda" else torch.float32
        if self.model is None:
            from transformers import VitMatteForImageMatting, VitMatteImageProcessor

            self.model = VitMatteForImageMatting.from_pretrained(MODEL_ID)
            self.processor = VitMatteImageProcessor.from_pretrained(MODEL_ID)
        self.model = self.model.to(self.device, dtype=self.dtype).eval()
        return self

    def refine(self, rgb: np.ndarray, alpha: np.ndarray) -> np.ndarray:
        """rgb (H, W, 3) uint8 and alpha (H, W) 0..1 → alpha with soft edges."""
        import torch

        if rgb.dtype == np.uint16:
            rgb = (rgb >> 8).astype(np.uint8)
        h, w = alpha.shape
        band = band_width(h, w)
        tri = trimap(alpha, band)
        unsure = tri == 128
        if not unsure.any():
            return alpha
        ys, xs = np.nonzero(unsure)
        m = 2 * band
        y0, y1 = max(0, ys.min() - m), min(h, ys.max() + m + 1)
        x0, x1 = max(0, xs.min() - m), min(w, xs.max() + m + 1)
        crop, ctri = rgb[y0:y1, x0:x1], tri[y0:y1, x0:x1]
        ch, cw = crop.shape[:2]
        scale = min(1.0, self.max_side / max(ch, cw))
        if scale < 1.0:
            size = (max(32, int(cw * scale)), max(32, int(ch * scale)))
            crop = cv2.resize(crop, size, interpolation=cv2.INTER_AREA)
            ctri = cv2.resize(ctri, size, interpolation=cv2.INTER_NEAREST)
        inputs = self.processor(images=crop, trimaps=ctri, return_tensors="pt")
        with torch.inference_mode():
            out = self.model(pixel_values=inputs["pixel_values"].to(self.device, dtype=self.dtype)).alphas
        pred = out[0, 0, :crop.shape[0], :crop.shape[1]].float().cpu().numpy()
        if scale < 1.0:
            pred = cv2.resize(pred, (cw, ch), interpolation=cv2.INTER_LINEAR)
        result = alpha.astype(np.float32, copy=True)
        region = result[y0:y1, x0:x1]
        region[unsure[y0:y1, x0:x1]] = pred[unsure[y0:y1, x0:x1]]
        return np.clip(result, 0.0, 1.0)

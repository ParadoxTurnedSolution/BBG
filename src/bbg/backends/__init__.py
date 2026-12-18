"""Segmentation backends.

`sam3` is the platform's SAM: SAM 3.1 on MLX on a Mac (`sam3_mlx`), SAM 3 on
PyTorch everywhere else (`sam3_torch`: NVIDIA or Intel graphics, or the CPU).
`sam3-mlx` and `sam3-torch` pick one explicitly. `synthetic` segments the
synthetic test clips by colour, so the pipeline, GUI and spike harness run
anywhere without model weights.
"""

from __future__ import annotations

import sys

from .base import Detection, ObjectResult, Segmenter, TrackSession

HF_TOKENS_URL = "https://huggingface.co/settings/tokens"


def sam3_module(name: str = "sam3"):
    """The module behind a SAM backend name: MODEL_ID, MODEL_PAGE, GATED,
    SAM_LICENSE_URL, model_cached() and download()."""
    if name == "sam3":
        name = "sam3-mlx" if sys.platform == "darwin" else "sam3-torch"
    if name == "sam3-mlx":
        from . import sam3_mlx as m
    elif name == "sam3-torch":
        from . import sam3_torch as m
    else:
        raise ValueError(f"{name!r} is not a SAM backend")
    return m


def create_backend(name: str, **kwargs) -> Segmenter:
    if name == "sam3":
        name = "sam3-mlx" if sys.platform == "darwin" else "sam3-torch"
    if name == "sam3-mlx":
        from .sam3_mlx import Sam31MlxBackend

        return Sam31MlxBackend(**kwargs)
    if name == "sam3-torch":
        from .sam3_torch import Sam3TorchBackend

        return Sam3TorchBackend(**kwargs)
    if name == "synthetic":
        from .synthetic import SyntheticBackend

        return SyntheticBackend(**kwargs)
    raise ValueError(f"unknown backend {name!r} (expected sam3, sam3-mlx, sam3-torch or synthetic)")


def is_access_error(exc: BaseException) -> bool:
    """A download refused for want of a Hugging Face sign-in, or of access to a
    gated model (Meta's SAM 3 weights need both)."""
    try:
        from huggingface_hub.errors import GatedRepoError

        if isinstance(exc, GatedRepoError):
            return True
    except Exception:
        pass
    status = getattr(getattr(exc, "response", None), "status_code", None)
    text = str(exc).lower()
    return status in (401, 403) or "gated" in text or "401" in text or "403" in text


def hf_login(token: str) -> None:
    """Save a Hugging Face token for downloads (in the user's HF folder)."""
    from huggingface_hub import login

    login(token=token.strip(), add_to_git_credential=False)


__all__ = ["Detection", "ObjectResult", "Segmenter", "TrackSession", "create_backend", "hf_login",
           "is_access_error", "sam3_module"]

"""Choosing where PyTorch computes: a card that says it's available but can't
run this build's code (a build made for newer or older cards) is passed over.

Runs with PyTorch's CPU build (the Linux and Windows CI jobs), which is what
a card failing looks like: "available" patched in, the sum then fails.
"""

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

torch = pytest.importorskip("torch")
ROOT = Path(__file__).resolve().parents[1]


def _torch_check():
    spec = importlib.util.spec_from_file_location("torch_check", ROOT / "windows" / "torch_check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_cpu_only():
    from bbg.backends.sam3_torch import pick_device

    pick_device.cache_clear()
    if torch.cuda.is_available():
        pytest.skip("this machine has a CUDA card")
    assert pick_device() == "cpu"
    out = subprocess.run([sys.executable, str(ROOT / "windows" / "torch_check.py")],
                         capture_output=True, text=True, check=True).stdout.strip()
    assert out.startswith("cpu: this PyTorch") and "found no graphics" in out


def test_card_that_cannot_compute(monkeypatch):
    from bbg.backends.sam3_torch import pick_device

    if torch.cuda.is_available():
        pytest.skip("this machine has a CUDA card")
    monkeypatch.setattr(torch.cuda, "is_available", lambda: True)
    monkeypatch.setattr(torch.cuda, "get_device_name", lambda i=0: "Pretend GPU")
    pick_device.cache_clear()
    try:
        assert pick_device() == "cpu"  # the sum on "cuda" fails: CPU-only PyTorch
    finally:
        pick_device.cache_clear()
    out = _torch_check().main()
    assert out.startswith("cpu: the graphics failed a test"), out

"""Can this PyTorch compute on the graphics? install.ps1 runs it after each PyTorch install.

Prints "cuda: <card>", "xpu: <card>", or "cpu: <why>". A card can be
"available" yet unable to run this build's code (a build made for newer or
older cards), so it does a small sum on it rather than only asking.
"""

import torch


def main() -> str:
    devices = []
    if torch.cuda.is_available():
        devices.append(("cuda", torch.cuda.get_device_name))
    xpu = getattr(torch, "xpu", None)
    if xpu is not None and xpu.is_available():
        devices.append(("xpu", xpu.get_device_name))
    if not devices:
        return f"cpu: this PyTorch ({torch.__version__}) found no graphics it can use"
    why = "a wrong result"
    for device, name in devices:
        try:
            if (torch.ones(64, device=device) * 2).sum().item() == 128:
                return f"{device}: {name(0)}"
        except Exception as e:  # e.g. "no kernel image is available for execution on the device"
            why = str(e).strip().splitlines()[0] if str(e).strip() else type(e).__name__
    return f"cpu: the graphics failed a test ({why})"


if __name__ == "__main__":
    print(main())

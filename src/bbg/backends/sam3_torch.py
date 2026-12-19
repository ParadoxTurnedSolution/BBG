"""SAM 3 on PyTorch, through Hugging Face transformers (pinned: `TRANSFORMERS_VERSION`).

This is the backend for Windows (and Linux). MLX, which runs SAM 3.1 on the
Mac, only uses a GPU on Apple and NVIDIA hardware; PyTorch also drives Intel
Arc / Core Ultra graphics (XPU) and falls back to the CPU. transformers
implements SAM 3, not 3.1: the same detector and tracker, without 3.1's joint
multi-object tracking, so many objects track more slowly.

What this relies on, read from transformers 5.27.1 (internals, hence the pin):

- `Sam3VideoModel` holds `detector_model` (Sam3Model), `tracker_model`
  (Sam3TrackerVideoModel without its own image encoder) and `tracker_neck`;
  `get_vision_features_for_tracker(vision_embeds)` turns the detector's
  backbone output into the tracker's features, so each frame's backbone runs
  once for both.
- `detector_model(vision_embeds=, text_embeds=, attention_mask=,
  input_boxes=)` and the image processor's `post_process_instance_segmentation`.
- A `Sam3TrackerVideoInferenceSession` fed one frame at a time ("streaming"):
  features go into its cache under the frame's index, prompts in through
  `add_mask_inputs` / `add_point_inputs` in model-input pixels (1008²), and
  `pred_masks` / `object_score_logits` come back per object in the order
  objects were added.
- `_run_single_frame_inference(..., prev_sam_mask_logits=)` refines a mask
  with clicks (what the public API does through a session's history).
- The session keeps every frame's outputs; `_Session._prune` drops what the
  tracker's memory can no longer reach.

The weights (`facebook/sam3`) are Meta's, under the SAM License. BBG
downloads them from ModelScope's copy, which needs no account, into its own
folder (`model_dir()`), checking each file's SHA-256 against `WEIGHTS`.
Hugging Face's copy, gated (an account that has accepted Meta's terms), is
the fallback.
"""

from __future__ import annotations

import functools
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

from .base import Detection, ObjectResult

MODEL_ID = "facebook/sam3"
MODEL_PAGE = f"https://huggingface.co/{MODEL_ID}"  # the gated fallback
MODEL_NAME = "SAM 3"
MODEL_SIZE = "about 3.4 GB"
GATED = False  # ModelScope's copy needs no account (Hugging Face's does)

# ModelScope's copy of facebook/sam3: the files transformers needs (not
# Meta's original sam3.pt). Checked 2026-12-19: the same files as Meta's
# repository on Hugging Face (git ids of the small files; sizes), and
# model.safetensors has the same SHA-256 as a second, independent copy.
MODELSCOPE_PAGE = "https://www.modelscope.cn/models/facebook/sam3"
MODELSCOPE_URL = MODELSCOPE_PAGE + "/resolve/master/{name}"
WEIGHTS = {  # name: (bytes, SHA-256)
    "config.json": (25843, "4616385e4b21f2e5e22c875b65679185cbccfa95de42542b9166f7dc3d57160f"),
    "processor_config.json": (1712, "6420cf2671fa9309ea95bc0144a8b9861666d1c5f43c8db09e410dacda974fce"),
    "special_tokens_map.json": (588, "2cdb3b8331a60c92fc1e55a13e9fd61fd2293c5a51275fdcccd62b780052530e"),
    "tokenizer_config.json": (799, "39670ad98457fe8f14ca59f6bb74591e9fc850974380a63993e5b8ffc865baa2"),
    "tokenizer.json": (3642073, "6d9109cc838977f3ca94a379eec36aecc7c807e1785cd729660ca2fc0171fb35"),
    "vocab.json": (862328, "5047b556ce86ccaf6aa22b3ffccfc52d391ea4accdab9c2f2407da5b742d4363"),
    "merges.txt": (524619, "9fd691f7c8039210e0fced15865466c65820d09b63988b0174bfe25de299051a"),
    "model.safetensors": (3439938512, "6d06f0a5f84e435071fe6603e61d0b4cc7b40e0d39d487cfd4d67d8cc11cc14a"),
}
TRANSFORMERS_VERSION = "5.27.1"
SAM_LICENSE_URL = "https://github.com/facebookresearch/sam3/blob/main/LICENSE"


@functools.lru_cache(maxsize=1)
def pick_device() -> str:
    """The best device PyTorch can compute on here: NVIDIA, then Intel, then the CPU.

    A card can be "available" yet unable to run this PyTorch build's code
    (one made for newer or older cards), so each is tried with a small sum.
    """
    import torch

    candidates = []
    if torch.cuda.is_available():
        candidates.append("cuda")
    xpu = getattr(torch, "xpu", None)
    if xpu is not None and xpu.is_available():
        candidates.append("xpu")
    for device in candidates:
        try:
            if (torch.ones(64, device=device) * 2).sum().item() == 128:
                return device
        except Exception as e:
            print(f"BBG: {device} is there but can't compute ({e}); trying the next device", file=sys.stderr)
    return "cpu"


def device_name(device: str) -> str:
    import torch

    try:
        if device == "cuda":
            return torch.cuda.get_device_name(0)
        if device == "xpu":
            return torch.xpu.get_device_name(0)
    except Exception:
        pass
    return "CPU"


def _resize(prob: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    w, h = size
    if prob.shape == (h, w):
        return prob.astype(np.float32)
    interp = cv2.INTER_AREA if prob.shape[1] > w else cv2.INTER_LINEAR
    return cv2.resize(prob.astype(np.float32), (w, h), interpolation=interp)


@dataclass
class TorchFrame:
    rgb: np.ndarray  # work size
    size: tuple[int, int]  # (w, h)
    pixel_values: object  # torch tensor (1, 3, S, S)
    vision: object  # detector backbone output, shared with the tracker
    _tracker: tuple | None = None
    text_cache: dict = field(default_factory=dict)


class _Session:
    def __init__(self, backend: "Sam3TorchBackend"):
        from transformers.models.sam3_tracker_video.modeling_sam3_tracker_video import (
            Sam3TrackerVideoInferenceSession,
        )

        self.b = backend
        S = backend.S
        self.s = Sam3TrackerVideoInferenceSession(
            video_height=S, video_width=S, inference_device=backend.device,
            inference_state_device=backend.device, video_storage_device="cpu",
            dtype=backend.dtype)
        self.object_ids: list = []
        self.t = -1
        tm = backend.model.tracker_model
        # Frames the memory can still reach: the last num_maskmem frames and
        # the object pointers of the last max_object_pointers_in_encoder.
        self.lookback = max(int(tm.config.num_maskmem), int(tm.config.max_object_pointers_in_encoder)) + 1

    def _feed(self, frame: TorchFrame) -> None:
        self.t += 1
        feats, pos = self.b._tracker_features(frame)
        self.s.cache.cache_vision_features(self.t, {"vision_feats": feats, "vision_pos_embeds": pos})

    def _add_masks(self, masks: dict) -> list:
        import torch

        keys = list(masks)
        for k in keys:
            idx = self.s.obj_id_to_idx(k)
            m = torch.from_numpy(self.b._model_mask(masks[k]))[None, None].to(self.b.device)
            self.s.add_mask_inputs(idx, self.t, m)
        self.s.obj_with_new_inputs = list(keys)
        return keys

    def _run(self) -> dict:
        import torch

        with torch.inference_mode():
            out = self.b.model.tracker_model(
                inference_session=self.s, frame_idx=self.t,
                frame=self.b._dummy_frame, run_mem_encoder=True)
        self._prune()
        return self._results(out)

    def start(self, frame: TorchFrame, masks: dict) -> dict:
        self._feed(frame)
        self.object_ids = self._add_masks(masks)
        return self._results_for(self._run(), self.object_ids)

    def step(self, frame: TorchFrame) -> dict:
        self._feed(frame)
        return self._run()

    def add_objects(self, frame: TorchFrame, masks: dict) -> dict:
        keys = self._add_masks(masks)
        self.object_ids = self.object_ids + keys
        return self._results_for(self._run(), keys)

    def _results(self, out) -> dict:
        import torch

        logits = out.pred_masks[:, 0].float().sigmoid().cpu().numpy()
        scores = torch.sigmoid(out.object_score_logits.float()).reshape(-1).cpu().numpy()
        ids = list(out.object_ids)
        size = self.b._size
        return {ids[i]: ObjectResult(_resize(logits[i], size), float(scores[i]))
                for i in range(min(len(ids), logits.shape[0]))}

    @staticmethod
    def _results_for(results: dict, keys: list) -> dict:
        return {k: results[k] for k in keys if k in results}

    def _prune(self) -> None:
        cutoff = self.t - self.lookback
        s = self.s
        if s.processed_frames:
            for f in [f for f in s.processed_frames if f < self.t]:
                del s.processed_frames[f]
        for per_obj in s.output_dict_per_obj.values():
            old = per_obj["non_cond_frame_outputs"]
            for f in [f for f in old if f < cutoff]:
                del old[f]

    def close(self) -> None:
        self.s = None


class Sam3TorchBackend:
    name = "sam3"

    def __init__(self, model_id: str = MODEL_ID, threshold: float = 0.4, device: str | None = None,
                 model=None, processor=None, **_):
        self.model_id = model_id
        self.threshold = threshold
        self.device = device
        self.model = model
        self.processor = processor
        self.S = 1008
        self.dtype = None
        self._size = (0, 0)

    # -- lifecycle ------------------------------------------------------------

    def load(self) -> None:
        import torch

        self.device = self.device or pick_device()
        # bfloat16 where the GPU has it; float32 on the CPU (bf16 there is slow).
        self.dtype = torch.bfloat16 if self.device in ("cuda", "xpu") else torch.float32
        if self.model is None:
            from transformers import Sam3VideoModel, Sam3VideoProcessor

            source = model_source(self.model_id)
            self.model = Sam3VideoModel.from_pretrained(source, dtype=self.dtype)
            self.processor = Sam3VideoProcessor.from_pretrained(source)
        self.model = self.model.to(self.device, dtype=self.dtype).eval()
        self.S = int(self.model.tracker_model.config.image_size)
        self._dummy_frame = torch.zeros(1, 3, 1, 1, dtype=self.dtype)

    def unload(self) -> None:
        import torch

        self.model = self.processor = None
        if self.device == "cuda":
            torch.cuda.empty_cache()

    # -- frames ---------------------------------------------------------------

    def encode(self, frame_rgb: np.ndarray) -> TorchFrame:
        import torch

        self._size = (frame_rgb.shape[1], frame_rgb.shape[0])
        pv = self.processor.image_processor(images=frame_rgb, return_tensors="pt")["pixel_values"]
        pv = pv.to(self.device, dtype=self.dtype)
        with torch.inference_mode():
            vision = self.model.detector_model.get_vision_features(pixel_values=pv)
        return TorchFrame(frame_rgb, self._size, pv, vision)

    def _tracker_features(self, frame: TorchFrame):
        import torch

        if frame._tracker is None:
            with torch.inference_mode():
                frame._tracker = self.model.get_vision_features_for_tracker(frame.vision)
        return frame._tracker

    def _model_mask(self, prob: np.ndarray) -> np.ndarray:
        """A work-size mask as the tracker's S×S binary mask input."""
        m = cv2.resize(prob.astype(np.float32), (self.S, self.S), interpolation=cv2.INTER_LINEAR)
        return (m > 0.5).astype(np.float32)

    # -- prompts --------------------------------------------------------------

    def _text(self, frame: TorchFrame, phrase: str):
        import torch

        if phrase not in frame.text_cache:
            # As transformers' SAM 3 processors do: 32 tokens, padded.
            t = self.processor.tokenizer(phrase, return_tensors="pt", padding="max_length", max_length=32)
            ids = t["input_ids"].to(self.device)
            mask = t["attention_mask"].to(self.device)
            with torch.inference_mode():
                emb = self.model.detector_model.get_text_features(input_ids=ids, attention_mask=mask,
                                                                  return_dict=True)
            frame.text_cache[phrase] = (emb, mask)
        return frame.text_cache[phrase]

    def _detect(self, frame: TorchFrame, phrase: str, threshold: float | None, boxes=None,
                label: str = "") -> Detection:
        import torch

        thr = self.threshold if threshold is None else threshold
        emb, mask = self._text(frame, phrase)
        kwargs = {}
        if boxes is not None:
            kwargs = {"input_boxes": boxes.to(self.device, dtype=self.dtype),
                      "input_boxes_labels": torch.ones(boxes.shape[:2], dtype=torch.long, device=self.device)}
        with torch.inference_mode():
            out = self.model.detector_model(vision_embeds=frame.vision, text_embeds=emb,
                                            attention_mask=mask, **kwargs)
            w, h = frame.size
            res = self.processor.image_processor.post_process_instance_segmentation(
                out, threshold=thr, mask_threshold=0.5, target_sizes=[(h, w)])[0]
        scores = res["scores"].float().cpu().numpy()
        if len(scores) == 0:
            return Detection.empty(frame.size, label or phrase)
        masks = res["masks"].float().cpu().numpy().reshape(len(scores), h, w)
        return Detection(masks.astype(np.float32), scores.astype(np.float32),
                         res["boxes"].float().cpu().numpy().reshape(-1, 4).astype(np.float32),
                         label or phrase)

    def detect_text(self, frame: TorchFrame, phrase: str, threshold: float | None = None) -> Detection:
        return self._detect(frame, phrase, threshold)

    def detect_exemplar(self, frame: TorchFrame, box, threshold: float | None = None) -> Detection:
        import torch

        w, h = frame.size
        x1, y1, x2, y2 = (float(v) for v in box)
        cxcywh = torch.tensor([[[(x1 + x2) / 2 / w, (y1 + y2) / 2 / h, (x2 - x1) / w, (y2 - y1) / h]]])
        # Box-only prompts use SAM 3's "visual" text placeholder.
        return self._detect(frame, "visual", threshold, boxes=cxcywh, label="similar")

    def segment_points(self, frame: TorchFrame, points, labels, prev=None) -> ObjectResult:
        import torch
        from transformers.models.sam3_tracker_video.modeling_sam3_tracker_video import (
            Sam3TrackerVideoInferenceSession,
        )

        w, h = frame.size
        s = Sam3TrackerVideoInferenceSession(video_height=self.S, video_width=self.S,
                                             inference_device=self.device,
                                             inference_state_device=self.device, dtype=self.dtype)
        obj_idx = s.obj_id_to_idx(0)
        feats, pos = self._tracker_features(frame)
        s.cache.cache_vision_features(0, {"vision_feats": feats, "vision_pos_embeds": pos})
        pts = np.asarray(points, np.float32).reshape(-1, 2) * np.array([self.S / w, self.S / h], np.float32)
        inputs = {"point_coords": torch.from_numpy(pts)[None, None].to(self.device),
                  "point_labels": torch.from_numpy(np.asarray(labels, np.int32).reshape(1, 1, -1)).to(self.device)}
        prev_logits = None
        if prev is not None:
            p = prev.astype(np.float32) / (255.0 if prev.dtype == np.uint8 else 1.0)
            n = 4 * int(self.model.tracker_model.prompt_encoder.image_embedding_size[0])
            m = (cv2.resize(p, (n, n), interpolation=cv2.INTER_LINEAR) > 0.5).astype(np.float32)
            prev_logits = torch.from_numpy(20.0 * m - 10.0)[None, None].to(self.device, dtype=self.dtype)
        with torch.inference_mode():
            out = self.model.tracker_model._run_single_frame_inference(
                inference_session=s, frame_idx=0, obj_idx=obj_idx, batch_size=1,
                is_init_cond_frame=True, point_inputs=inputs, mask_inputs=None, reverse=False,
                prev_sam_mask_logits=prev_logits, streaming=True)
        prob = out["pred_masks"][0, 0].float().sigmoid().cpu().numpy()
        score = float(torch.sigmoid(out["object_score_logits"].float()).reshape(-1)[0])
        return ObjectResult(_resize(prob, frame.size), score)

    def start_session(self, frame: TorchFrame, masks: dict):
        s = _Session(self)
        return s, s.start(frame, masks)

    # -- memory ---------------------------------------------------------------

    def memory_stats(self) -> dict:
        import torch

        from ..memory import process_footprint

        stats = {"device": self.device, "device_name": device_name(self.device or "cpu"),
                 "footprint_bytes": process_footprint()}
        if self.device == "cuda":
            stats["gpu_peak_bytes"] = int(torch.cuda.max_memory_allocated())
        elif self.device == "xpu":
            stats["gpu_peak_bytes"] = int(torch.xpu.max_memory_allocated())
        return stats


# The repository also holds Meta's original checkpoint (sam3.pt, another
# 3.4 GB); transformers needs only these.
_FILES = ["*.json", "*.txt", "model.safetensors"]


def model_dir() -> Path:
    """BBG's own copy of the weights (BBG_MODEL_DIR overrides, for tests)."""
    if os.environ.get("BBG_MODEL_DIR"):
        return Path(os.environ["BBG_MODEL_DIR"])
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "BBG"
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "bbg"
    return base / "models" / "sam3"


def model_source(model_id: str = MODEL_ID) -> str:
    """What from_pretrained loads: BBG's own copy if complete, else the Hub id."""
    from ..download import is_complete

    if model_id == MODEL_ID and is_complete(model_dir(), WEIGHTS):
        return str(model_dir())
    return model_id


def model_cached(model_id: str = MODEL_ID) -> bool:
    """Whether the weights are fully downloaded (no network access)."""
    if model_source(model_id) != model_id:
        return True
    try:
        from huggingface_hub import try_to_load_from_cache

        return all(isinstance(try_to_load_from_cache(model_id, f), str)
                   for f in ("config.json", "model.safetensors", "tokenizer.json"))
    except Exception:
        return False


def download(model_id: str = MODEL_ID, progress=None) -> str:
    """ModelScope's copy (no account needed); Hugging Face's if that fails.

    `progress(bytes_done, bytes_total)` is called as ModelScope's files arrive.
    """
    if model_id == MODEL_ID:
        from ..download import fetch_all

        try:
            return str(fetch_all(MODELSCOPE_URL, WEIGHTS, model_dir(), progress))
        except Exception as e:
            print(f"BBG: downloading {MODEL_NAME} from ModelScope failed ({type(e).__name__}: {e}); "
                  "trying Hugging Face", file=sys.stderr)
    from huggingface_hub import snapshot_download

    return snapshot_download(model_id, allow_patterns=_FILES)

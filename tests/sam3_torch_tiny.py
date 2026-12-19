"""A small, random-weight SAM 3 (transformers) for testing the PyTorch backend.

Same architecture as the real model, and the same tensor shapes wherever the
backend touches it (1008² input; 72², 144² and 288² features of 256 channels;
the tracker's memory), with one layer per stack and a narrow backbone and
text encoder, so it runs on a CPU in seconds. Outputs are meaningless except
where SAM passes masks through unchanged (a session's conditioning frame),
which the tests use to check object order.
"""

import numpy as np


class _StubTokenizer:
    """No tokenizer download: every phrase is the same 4 tokens, padded to 32."""

    def __call__(self, text, return_tensors="pt", padding=None, max_length=32, **_):
        import torch

        ids = torch.zeros((1, max_length), dtype=torch.long)
        ids[0, :4] = torch.tensor([49406, 320, 1929, 49407])
        mask = torch.zeros((1, max_length), dtype=torch.long)
        mask[0, :4] = 1
        return {"input_ids": ids, "attention_mask": mask}


class _TinyProcessor:
    """What the backend uses of Sam3VideoProcessor: its image processor and tokenizer."""

    def __init__(self):
        from transformers.models.sam3.image_processing_sam3 import Sam3ImageProcessor

        self.image_processor = Sam3ImageProcessor()
        self.tokenizer = _StubTokenizer()


def tiny_backend():
    import torch
    from transformers import Sam3VideoConfig, Sam3VideoModel

    from bbg.backends.sam3_torch import Sam3TorchBackend

    torch.manual_seed(0)
    cfg = Sam3VideoConfig().to_dict()
    narrow = {"hidden_size": 256, "num_attention_heads": 4, "intermediate_size": 512,
              "num_hidden_layers": 1, "global_attn_indexes": [0]}
    det = cfg["detector_config"]
    det["vision_config"]["backbone_config"].update(narrow)
    det["text_config"].update({"hidden_size": 256, "num_attention_heads": 4, "intermediate_size": 512,
                               "num_hidden_layers": 1})
    for k in ("detr_encoder_config", "detr_decoder_config", "geometry_encoder_config"):
        det[k]["num_layers"] = 1
    trk = cfg["tracker_config"]
    trk.update({"memory_attention_num_layers": 1, "num_maskmem": 3, "max_object_pointers_in_encoder": 4})
    if trk.get("vision_config"):
        trk["vision_config"]["backbone_config"].update(narrow)
    cfg = Sam3VideoConfig.from_dict(cfg)
    model = Sam3VideoModel(cfg).eval()
    backend = Sam3TorchBackend(model=model, processor=_TinyProcessor(), device="cpu")
    backend.load()
    return backend

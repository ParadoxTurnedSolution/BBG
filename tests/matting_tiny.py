"""A tiny random ViTMatte for tests (the real one is about 100 MB)."""


def make_tiny_matter():
    import torch
    import transformers as tf

    from bbg import matting

    torch.manual_seed(0)
    b = tf.VitDetConfig(hidden_size=32, num_hidden_layers=2, num_attention_heads=2, mlp_ratio=2, patch_size=16,
                        num_channels=4, image_size=224, pretrain_image_size=224, window_block_indices=[0],
                        residual_block_indices=[], use_relative_position_embeddings=True, window_size=7,
                        out_features=["stage2"])
    cfg = tf.VitMatteConfig(backbone_config=b, hidden_size=32, convstream_hidden_sizes=[8, 16, 16],
                            fusion_hidden_sizes=[16, 16, 8, 8])
    return matting.Matter(device="cpu", model=tf.VitMatteForImageMatting(cfg),
                          processor=tf.VitMatteImageProcessor(), max_side=96).load()

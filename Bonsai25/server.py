#!/usr/bin/env python3
"""OpenAI-compatible server for Ternary Bonsai 2.5 27B (MLX 2-bit) on 127.0.0.1 (2026-12-11).

mlx-vlm 0.6.3's stock server is used as is; only its model loader is replaced, because the pack's
weights need the pack's own loader (runtime/vision_artifact.load_vl_model applies the Hadamard
transforms that stock loaders do not). Tool-call parsing, streaming and /v1/models are mlx-vlm's.
Run through server.sh. Stop: kill the process.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PACK = (HERE / "model").resolve()
sys.path.insert(0, str(PACK / "runtime"))

import mlx_vlm.server.generation as gen  # noqa: E402
from vision_artifact import load_vl_model  # noqa: E402

_stock_load = gen.load


def _load(model_path, adapter_path=None, **kwargs):
    if Path(model_path).resolve() != PACK:
        raise ValueError(f"this server only serves {PACK}")
    if adapter_path:
        raise ValueError("adapters are not supported for the Bonsai 2.5 pack")
    model, processor, _config = load_vl_model(PACK)
    return model, processor


gen.load = _load

if __name__ == "__main__":
    from mlx_vlm.server.cli import main
    main()

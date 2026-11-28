"""Checkpoint-backed single-fabric prediction for CPU or CUDA."""
from pathlib import Path
from time import perf_counter

import torch

from ai_engine.data.preprocessing import Transform
from ai_engine.data.supervised import TensorTransform
from ai_engine.inference.response import CLASSIFIER, response
from ai_engine.training.supervised import load_checkpoint


class FabricPredictor:
    def __init__(self, checkpoint, *, device="cpu", state=None):
        self.checkpoint = Path(checkpoint)
        self.device = torch.device(device)
        self.model, self.metadata = load_checkpoint(self.checkpoint, device=self.device, state=state)
        self.transform = TensorTransform(Transform(**self.metadata["preprocessing"]))

    @torch.inference_mode()
    def predict(self, image, *, render=False, timings=False):
        start = perf_counter()
        tensor = self.transform(image).unsqueeze(0).to(self.device)
        preprocessed = perf_counter()
        logits = self.model(tensor)
        if timings and self.device.type == "cuda":
            torch.cuda.synchronize(self.device)
        scored = perf_counter()
        defective = float(logits.sigmoid().item())
        threshold = self.metadata["decision_threshold"]
        result = response(self.metadata["architecture"], self.checkpoint.name, CLASSIFIER,
                          defective, threshold)
        result.update({
            "normal_probability": 1.0 - defective,
            "defective_probability": defective,
            "inference_seconds": perf_counter() - start,
        })
        if timings:
            result["timings"] = {"preprocess_seconds": preprocessed - start,
                                 "model_seconds": scored - preprocessed,
                                 "postprocess_seconds": perf_counter() - scored}
        return result

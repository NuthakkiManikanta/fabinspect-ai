"""Reload and render an exploratory anomaly model without fitting it again."""
from pathlib import Path
from time import perf_counter

import matplotlib
import numpy as np
from PIL import Image, ImageDraw, ImageOps
from scipy.ndimage import find_objects, label
import torch
import torch.nn.functional as F

from ai_engine.data.preprocessing import Transform, load_rgb
from ai_engine.data.supervised import TensorTransform
from ai_engine.inference.supervised import FabricPredictor
from ai_engine.inference.response import ANOMALY_SCORE, response
from ai_engine.models.anomaly import SpatialBackbone, score_maps, smooth_maps
from ai_engine.models.enhanced import enhanced_maps


class AnomalyPredictor:
    def __init__(self, checkpoint, *, state=None):
        self.checkpoint = Path(checkpoint)
        self.state = state if state is not None else torch.load(
            self.checkpoint, map_location="cpu", weights_only=True)
        self.name = self.state.get("anomaly_model")
        if self.name not in ("patchcore", "padim", "enhanced_patchcore") or self.state.get("format_version") != 1:
            raise ValueError("Unrecognised anomaly artifact")
        self.backbone = SpatialBackbone(None)
        self.backbone.load_state_dict(self.state["backbone_weights"], strict=True)
        self.transform = TensorTransform(Transform(**self.state["preprocessing"]))

    @torch.inference_mode()
    def predict(self, image_path, *, render=True, timings=False):
        start = perf_counter()
        original = load_rgb(image_path)
        target = tuple(self.transform.transform.size)
        resized = ImageOps.contain(original, target, Image.Resampling.BILINEAR)
        left = (target[0] - resized.width) // 2
        top = (target[1] - resized.height) // 2
        padded = Image.new("RGB", target, (124, 116, 104))
        padded.paste(resized, (left, top))
        tensor = self.transform.from_rgb(padded).unsqueeze(0)
        preprocessed = perf_counter()
        features = self.backbone(tensor)
        parameters = self.state["parameters"]
        config = self.state["scoring_config"]
        if self.name == "enhanced_patchcore":
            scores, maps = enhanced_maps(features, tensor, parameters, config)
        else:
            scores, maps = score_maps(self.name, features, parameters, config)
        scored = perf_counter()
        score = float(scores[0])
        if not np.isfinite(score):
            raise ValueError("Anomaly model produced a nonfinite score")
        threshold = self.state["decision_threshold"]
        defective = score >= threshold
        result = response(self.name, self.checkpoint.name, ANOMALY_SCORE, score, threshold)
        result["raw_anomaly_score"] = score
        calibration = self.state.get("calibration")
        if calibration:
            standard = (score - calibration["mean"]) / calibration["scale"]
            logits = standard * calibration["coefficient"] + calibration["intercept"]
            result["calibrated_defective_probability"] = float(1 / (1 + np.exp(-np.clip(logits, -80, 80))))
        if render:
            def restore(grid):
                scaled = F.interpolate(grid[:, None], size=target[::-1], mode="bilinear",
                                       align_corners=False)[0, 0]
                cropped = scaled[top:top + resized.height, left:left + resized.width]
                return F.interpolate(cropped[None, None], size=original.size[::-1],
                                     mode="bilinear", align_corners=False)[0, 0].numpy()

            raw = restore(maps)
            display = restore(smooth_maps(maps, config["sigma"]))
            low, high = self.state["display_range"]
            scaled = np.clip((display - low) / max(high - low, 1e-7), 0, 1)
            heatmap = Image.fromarray(matplotlib.colormaps["turbo"](scaled, bytes=True)[..., :3])
            overlay = Image.blend(original, heatmap, 0.42)
            regions = []
            if defective and np.ptp(display) > 0:
                components, _ = label(display >= np.quantile(display, .98))
                candidates = []
                for i, slices in enumerate(find_objects(components), 1):
                    if slices is None:
                        continue
                    y, x = slices
                    area = int(np.count_nonzero(components[slices] == i))
                    if area >= max(4, display.size // 10000):
                        candidates.append((area, (x.start, y.start, x.stop - 1, y.stop - 1)))
                draw = ImageDraw.Draw(overlay)
                for area, region in sorted(candidates, reverse=True)[:5]:
                    regions.append({"xyxy": region, "pixels": area})
                    draw.rectangle(region, outline="white", width=max(1, original.width // 230))
            result.update(original_image=original, raw_spatial_map=raw, spatial_grid=maps[0].numpy(),
                          heatmap=heatmap, overlay=overlay, candidate_regions=regions)
        result["inference_seconds"] = perf_counter() - start
        if timings:
            result["timings"] = {"preprocess_seconds": preprocessed - start,
                                 "model_seconds": scored - preprocessed,
                                 "postprocess_seconds": perf_counter() - scored}
        return result


def open_predictor(checkpoint):
    state = torch.load(checkpoint, map_location="cpu", weights_only=True)
    if "anomaly_model" in state:
        return AnomalyPredictor(checkpoint, state=state)
    return FabricPredictor(checkpoint, state=state)


def scalar_result(result):
    return {key: value for key, value in result.items()
            if key not in {"original_image", "raw_spatial_map", "spatial_grid", "heatmap", "overlay"}}


def save_visuals(result, output):
    if "heatmap" not in result:
        raise ValueError("Only anomaly artifacts produce spatial heatmaps")
    output.mkdir(parents=True, exist_ok=True)
    for key in ("original_image", "heatmap", "overlay"):
        result[key].save(output / f"{key}.png")
    np.save(output / "raw_spatial_map.npy", result["raw_spatial_map"], allow_pickle=False)
    np.save(output / "spatial_grid.npy", result["spatial_grid"], allow_pickle=False)

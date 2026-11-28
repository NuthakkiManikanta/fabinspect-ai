"""Prepare localisation evidence only with a caller-supplied mask protocol."""
from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass(frozen=True)
class DecodedMask:
    foreground: np.ndarray
    valid: np.ndarray
    protocol_id: str


def align_for_evaluation(score_map, mask_path, decode_mask, *, approved_protocol_id):
    """Return aligned valid pixels. The decoder is supplied after annotation approval."""
    if not approved_protocol_id or not callable(decode_mask):
        raise ValueError("An approved, versioned mask decoding protocol is required")
    mask = decode_mask(Path(mask_path))
    scores = np.asarray(score_map)
    if (not isinstance(mask, DecodedMask) or mask.protocol_id != approved_protocol_id or
            scores.ndim != 2 or mask.foreground.shape != scores.shape or
            mask.valid.shape != scores.shape or mask.foreground.dtype != bool or
            mask.valid.dtype != bool or not mask.valid.any() or not np.isfinite(scores).all()):
        raise ValueError("Mask protocol, alignment or validity check failed")
    return mask.foreground[mask.valid], scores[mask.valid]

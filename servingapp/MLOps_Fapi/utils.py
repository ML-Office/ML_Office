from typing import Callable, Dict, List, Optional, Tuple

def validate_and_prepare_features(
    features, *, required_len: Optional[int] = None, apply_scaling: Optional[Callable] = None
) -> Tuple[List[float], Dict]:
    """Validate features is a list of numeric values and return cleaned list and summary.

    Returns (clean_list, {"mean":..., "count":...})
    Raises ValueError on invalid input.
    """
    if not isinstance(features, (list, tuple)):
        raise ValueError("features must be a list or tuple")

    clean: List[float] = []
    for i, v in enumerate(features):
        try:
            f = float(v)
        except Exception:
            raise ValueError(f"feature[{i}] is not numeric: {v}")
        if f != f:  # NaN
            raise ValueError(f"feature[{i}] is NaN")
        if f in (float("inf"), -float("inf")):
            raise ValueError(f"feature[{i}] is infinite")
        clean.append(f)

    if required_len is not None and len(clean) != required_len:
        raise ValueError(f"expected {required_len} features, got {len(clean)}")

    if apply_scaling is not None:
        clean = apply_scaling(clean)

    mean = sum(clean) / len(clean) if len(clean) else None
    return clean, {"mean": mean, "count": len(clean)}

"""Image preprocessing and disease classification (FR2, FR3, UC02, UC03).

The system is built around a transfer-learned EfficientNet-B0 model. If the
trained artefact (``models/plantcare_efficientnetb0.keras`` plus
``models/class_indices.json``) is not present, the module falls back to a
deterministic, explainable colour/texture symptom analyser so the prototype is
fully usable before training finishes. The active engine is always reported to
the user rather than silently presenting heuristic output as model output.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageOps

import config

CLASS_LABELS = [
    "HEALTHY",
    "FUNGAL_LEAF_SPOT",
    "POWDERY_MILDEW",
    "BACTERIAL_BLIGHT",
    "PEST_DAMAGE",
    "NUTRIENT_DEFICIENCY",
    "OVERWATERING",
    "VIRAL_MOSAIC",
    "ENVIRONMENTAL_STRESS",
]

DISPLAY_NAMES = {
    "HEALTHY": "Healthy Plant",
    "FUNGAL_LEAF_SPOT": "Fungal Leaf Spot",
    "POWDERY_MILDEW": "Powdery Mildew",
    "BACTERIAL_BLIGHT": "Bacterial Leaf Blight",
    "PEST_DAMAGE": "Pest Infestation",
    "NUTRIENT_DEFICIENCY": "Nutrient Deficiency",
    "OVERWATERING": "Overwatering / Root Stress",
    "VIRAL_MOSAIC": "Viral Mosaic Infection",
    "ENVIRONMENTAL_STRESS": "Environmental Stress",
}

HEURISTIC_ENGINE = "Symptom analyser (heuristic fallback)"
MODEL_ENGINE = "EfficientNet-B0 (TensorFlow/Keras)"


class ImageValidationError(Exception):
    """Raised when an upload cannot be accepted (UC01 exceptions)."""


@dataclass
class Prediction:
    label: str
    confidence: float
    scores: dict[str, float]
    engine: str
    processing_ms: int
    low_confidence: bool


def prepare_image(image: Image.Image) -> tuple[np.ndarray, Image.Image]:
    """Resize to 224x224 and normalise pixels to [0, 1] (UC02 steps 2-3).

    Very small images are padded onto a square canvas before resizing so the
    aspect ratio is preserved and no information is crushed (UC02 exception 2).
    """
    rgb = ImageOps.exif_transpose(image).convert("RGB")
    width, height = rgb.size
    if width < 32 or height < 32:
        side = max(width, height, 32)
        canvas = Image.new("RGB", (side, side), (250, 250, 250))
        canvas.paste(rgb, ((side - width) // 2, (side - height) // 2))
        rgb = canvas
    resized = rgb.resize(config.IMAGE_SIZE, Image.LANCZOS)
    array = np.asarray(resized, dtype=np.float32) / 255.0
    return array, resized


def _leaf_mask(array: np.ndarray) -> np.ndarray:
    """Segment the specimen from the background.

    The background colour is estimated from the image border, then pixels close
    to that colour are excluded. This keeps a pale wall or sheet behind the leaf
    from being counted as powdery mildew, which colour ratios alone would do.
    """
    border = np.concatenate([array[0, :, :], array[-1, :, :], array[:, 0, :], array[:, -1, :]], axis=0)
    background = np.median(border, axis=0)
    distance = np.sqrt(((array - background) ** 2).sum(axis=2))
    brightness = array.mean(axis=2)
    mask = (distance > 0.12) & (brightness > 0.08)
    if float(mask.mean()) < 0.08:
        # Uniform or tightly cropped image: fall back to a brightness window.
        mask = (brightness > 0.10) & (brightness < 0.96)
    return mask


def _saturate(value: float, gain: float) -> float:
    """Boost small but genuine evidence into the 0-1 range."""
    return float(min(1.0, max(0.0, value * gain)))


def _heuristic_scores(array: np.ndarray) -> dict[str, float]:
    """Colour and texture heuristics for the main symptom groups.

    This is a transparent baseline, not a trained classifier: it measures
    chlorosis (yellowing), necrosis (brown/dark lesions), powdery deposits,
    chlorotic mottling and leaf-edge texture, then scores each condition.
    """
    red = array[..., 0]
    green = array[..., 1]
    blue = array[..., 2]
    brightness = array.mean(axis=2)
    max_channel = array.max(axis=2)
    min_channel = array.min(axis=2)
    saturation = np.where(
        max_channel > 1e-6,
        (max_channel - min_channel) / np.maximum(max_channel, 1e-6),
        0.0,
    )

    leaf = _leaf_mask(array)
    leaf_count = float(np.count_nonzero(leaf)) or 1.0

    def ratio(mask: np.ndarray) -> float:
        return float(np.count_nonzero(mask & leaf)) / leaf_count

    green_ratio = ratio((green > red + 0.02) & (green > blue + 0.02))
    yellow_ratio = ratio((red > 0.42) & (green > 0.34) & (blue < 0.34) & (np.abs(red - green) < 0.20))
    brown_ratio = ratio((red > 0.20) & (blue < 0.26) & (red > green + 0.04) & (green >= blue - 0.02))
    dark_ratio = ratio(brightness < 0.20)
    pale_ratio = ratio((brightness > 0.62) & (saturation < 0.16))

    gray = array.mean(axis=2)
    dy = float(np.abs(np.diff(gray, axis=0)).mean()) if gray.shape[0] > 1 else 0.0
    dx = float(np.abs(np.diff(gray, axis=1)).mean()) if gray.shape[1] > 1 else 0.0
    texture = float(min(1.0, (dx + dy) * 14.0))

    mean_saturation = (
        float(saturation[leaf].mean()) if np.count_nonzero(leaf) else float(saturation.mean())
    )

    necrosis = _saturate(brown_ratio + 0.7 * dark_ratio, 3.0)
    chlorosis = _saturate(yellow_ratio, 3.0)
    powdery = _saturate(pale_ratio, 3.0)
    spotting = _saturate(dark_ratio, 4.0)

    scores = {
        "HEALTHY": (
            2.6 * green_ratio + 0.35 - 2.8 * necrosis - 2.4 * chlorosis - 3.2 * powdery
        ),
        "FUNGAL_LEAF_SPOT": (
            3.1 * necrosis + 0.5 * texture + 0.3 * chlorosis - 0.5 * green_ratio
        ),
        "POWDERY_MILDEW": 2.9 * powdery + 0.4 * necrosis - 0.6 * green_ratio,
        "BACTERIAL_BLIGHT": (
            1.9 * necrosis
            + 0.9 * spotting
            + 0.3 * chlorosis
            + 0.3 * texture
            - 0.4 * green_ratio
        ),
        "PEST_DAMAGE": (
            1.8 * texture + 1.3 * necrosis + 0.8 * chlorosis - 0.3 * green_ratio
        ),
        "NUTRIENT_DEFICIENCY": (
            2.7 * chlorosis - 1.1 * necrosis - 0.3 * green_ratio
        ),
        "OVERWATERING": (
            2.1 * chlorosis
            + 0.9 * powdery
            + 0.3 * (1.0 - texture)
            - 1.0 * necrosis
            - 0.2 * green_ratio
        ),
        "VIRAL_MOSAIC": 2.0 * chlorosis + 1.3 * texture - 0.3 * green_ratio,
        "ENVIRONMENTAL_STRESS": (
            1.2 * powdery + 1.1 * necrosis * (1.0 - green_ratio) + 0.3 * chlorosis
        ),
    }
    # Low saturation with otherwise healthy foliage hints at overwatering stress.
    scores["OVERWATERING"] += 0.6 * max(0.0, 0.45 - mean_saturation)
    return scores


def _softmax(scores: dict[str, float], temperature: float = 0.35) -> dict[str, float]:
    labels = list(scores)
    values = np.clip(np.array([scores[label] for label in labels], dtype=np.float64), 0.05, None)
    shifted = np.exp((values - values.max()) / temperature)
    probabilities = shifted / shifted.sum()
    return {label: float(probability) for label, probability in zip(labels, probabilities)}


class PlantDiseaseClassifier:
    """Loads the trained model lazily and exposes a single ``predict`` call."""

    def __init__(self) -> None:
        self._model = None
        self._index_to_label: dict[int, str] = {}
        self._load_attempted = False
        self._load_error: str | None = None

    @property
    def engine(self) -> str:
        self._try_load()
        return MODEL_ENGINE if self._model is not None else HEURISTIC_ENGINE

    def _try_load(self) -> None:
        if self._load_attempted:
            return
        self._load_attempted = True
        if not config.MODEL_PATH.exists() or not config.CLASS_INDEX_PATH.exists():
            self._load_error = (
                "No trained model found at models/plantcare_efficientnetb0.keras. "
                "Run training/train_efficientnet_b0.py to create it."
            )
            return
        try:
            from tensorflow import keras  # imported lazily: optional dependency

            model = keras.models.load_model(config.MODEL_PATH)
            raw = json.loads(config.CLASS_INDEX_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                mapping = {index: str(label) for index, label in enumerate(raw)}
            elif isinstance(raw, dict) and "class_indices" in raw:
                mapping = {int(index): str(label) for label, index in raw["class_indices"].items()}
            else:
                mapping = {int(index): str(label) for index, label in raw.items()}
            if not mapping:
                raise ValueError("class_indices.json contains no labels")
            self._model = model
            self._index_to_label = mapping
        except Exception as exc:  # pragma: no cover - depends on optional runtime
            self._load_error = f"{type(exc).__name__}: {exc}"
            self._model = None

    def predict(self, array: np.ndarray) -> Prediction:
        started = time.perf_counter()
        self._try_load()
        if self._model is not None:
            probabilities = self._model.predict(np.expand_dims(array, axis=0), verbose=0)[0]
            scores = {
                self._index_to_label.get(index, f"CLASS_{index}"): float(value)
                for index, value in enumerate(np.asarray(probabilities).ravel())
            }
            engine = MODEL_ENGINE
            ordered = dict(sorted(scores.items(), key=lambda item: item[1], reverse=True))
        else:
            engine = HEURISTIC_ENGINE
            ordered = dict(
                sorted(_softmax(_heuristic_scores(array)).items(), key=lambda item: item[1], reverse=True)
            )

        label = next(iter(ordered))
        confidence = float(ordered[label])
        elapsed_ms = int(round((time.perf_counter() - started) * 1000))
        return Prediction(
            label=label,
            confidence=confidence,
            scores=ordered,
            engine=engine,
            processing_ms=elapsed_ms,
            low_confidence=confidence < config.CONFIDENCE_THRESHOLD,
        )

    def info(self) -> dict:
        self._try_load()
        metrics = {}
        if config.METRICS_PATH.exists():
            try:
                metrics = json.loads(config.METRICS_PATH.read_text(encoding="utf-8"))
            except (ValueError, OSError):
                metrics = {}
        try:
            # Paths outside the project (for example a candidate model in a temp
            # folder) cannot be shown relative to it, so show them in full.
            model_path = str(config.MODEL_PATH.relative_to(config.BASE_DIR))
        except ValueError:
            model_path = str(config.MODEL_PATH)
        return {
            "engine": MODEL_ENGINE if self._model is not None else HEURISTIC_ENGINE,
            "model_loaded": self._model is not None,
            "model_path": model_path,
            "load_error": self._load_error,
            "input_size": f"{config.IMAGE_SIZE[0]}x{config.IMAGE_SIZE[1]}",
            "classes": len(self._index_to_label) if self._model is not None else len(CLASS_LABELS),
            "confidence_threshold": config.CONFIDENCE_THRESHOLD,
            "performance_target": config.PERFORMANCE_TARGET_SECONDS,
            "metrics": metrics,
        }


classifier = PlantDiseaseClassifier()

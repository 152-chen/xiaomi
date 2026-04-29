"""Base predictor abstract class and shared data types for forecasting."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

import numpy as np


@dataclass
class PredictionResult:
    """Unified prediction result container.

    Attributes:
        values: Predicted values array (e.g., 24-hour load/PV forecast).
        upper_bound: Upper confidence bound (for uncertainty quantification).
        lower_bound: Lower confidence bound.
        timestamps: Corresponding datetime for each predicted step.
        confidence: Average confidence score in [0,1].
        is_quantized: Whether the model was quantized (INT8).
        inference_time_ms: Wall-clock inference time in milliseconds.
        model_name: Name/version of the model used.
        metadata: Additional diagnostic info (e.g., date features used).
    """

    values: np.ndarray
    upper_bound: Optional[np.ndarray] = None
    lower_bound: Optional[np.ndarray] = None
    timestamps: list[datetime] = field(default_factory=list)
    confidence: float = 0.95
    is_quantized: bool = False
    inference_time_ms: float = 0.0
    model_name: str = "unknown"
    metadata: dict[str, Any] = field(default_factory=dict)

    def mean_absolute_error(self, true: np.ndarray) -> float:
        """Calculate MAE against ground truth."""
        return float(np.mean(np.abs(self.values - true)))

    def mean_absolute_percentage_error(self, true: np.ndarray) -> float:
        """Calculate MAPE, handling zero ground truth safely."""
        mask = np.abs(true) > 1e-9
        if not mask.any():
            return 0.0
        return float(np.mean(np.abs((self.values[mask] - true[mask]) / true[mask])) * 100.0)

    def pinball_loss(self, true: np.ndarray, quantile: float = 0.5) -> float:
        """Quantile / pinball loss for probabilistic forecast evaluation."""
        error = true - self.values
        return float(np.mean(np.maximum(quantile * error, (quantile - 1.0) * error)))


@dataclass
class TrainingConfig:
    """Hyper-parameters for model training."""

    seq_length: int = 24  # look-back window
    forecast_horizon: int = 24  # predict ahead steps
    batch_size: int = 32
    learning_rate: float = 1e-3
    epochs: int = 100
    early_stop_patience: int = 10
    validation_split: float = 0.2
    test_split: float = 0.1
    use_quantization: bool = False  # INT8 quantization after training
    loss_function: str = "huber"  # "mse" | "mae" | "huber"


class BasePredictor(ABC):
    """Abstract base for all forecasting models.

    Subclasses must implement:
      - build_model()
      - train(train_data, val_data)
      - predict(context_features) → PredictionResult
      - save(path) / load(path)
    """

    def __init__(self, name: str = "base_predictor", config: Optional[TrainingConfig] = None):
        self.name = name
        self.config = config or TrainingConfig()
        self._model: Any = None
        self._is_trained: bool = False
        self._feature_engineer: Any = None

    @property
    def is_trained(self) -> bool:
        return self._is_trained

    @abstractmethod
    def build_model(self) -> None:
        """Build / instantiate the underlying model architecture."""
        ...

    @abstractmethod
    def train(self, train_data: dict, val_data: dict) -> dict[str, list[float]]:
        """Train the model; return training history (loss per epoch)."""
        ...

    @abstractmethod
    def predict(self, context_features: np.ndarray) -> PredictionResult:
        """Run inference and return prediction with uncertainty bounds."""
        ...

    @abstractmethod
    def save(self, path: str) -> str:
        """Serialize model to disk; return saved path."""
        ...

    @abstractmethod
    def load(self, path: str) -> None:
        """Deserialize model from disk."""
        ...

    def quantize(self) -> None:
        """Apply post-training INT8 quantization (optional)."""
        raise NotImplementedError("Quantization not implemented for this predictor.")

    def evaluate(
        self,
        test_features: np.ndarray,
        test_targets: np.ndarray,
    ) -> dict[str, float]:
        """Evaluate model on a held-out test set.

        Returns a dict of metrics: MAE, RMSE, MAPE, pinball_loss.
        """
        pred = self.predict(test_features)
        mae = pred.mean_absolute_error(test_targets)
        mape = pred.mean_absolute_percentage_error(test_targets)
        rmse = float(np.sqrt(np.mean((pred.values - test_targets) ** 2)))
        pb_loss = pred.pinball_loss(test_targets, quantile=0.5)

        return {
            "mae": mae,
            "rmse": rmse,
            "mape": mape,
            "pinball_loss_0.5": pb_loss,
            "inference_time_ms": pred.inference_time_ms,
        }

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(name='{self.name}', trained={self._is_trained})"

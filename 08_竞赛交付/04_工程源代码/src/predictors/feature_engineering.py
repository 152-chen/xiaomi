"""Unified feature engineering pipeline for HEMS forecasting tasks.

Constructs features from raw time-series data, supporting:
  - Temporal features (hour-of-day, day-of-week, holiday flags)
  - Statistical features (rolling mean, std, min/max)
  - Lag features for autoregressive patterns
  - Weather features (temperature, irradiance from external sources)
  - One-hot / cyclical encoding for categorical time variables

References the data contract mappings defined in
04_预测学习算法集成设计方案.md.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

import numpy as np
import pandas as pd


@dataclass
class FeatureConfig:
    """Configuration for feature generation."""

    window_sizes: list[int] = field(default_factory=lambda: [6, 12, 24])
    lag_steps: list[int] = field(default_factory=lambda: [1, 2, 3, 6, 12, 24, 48])
    use_cyclic_time: bool = True
    use_rolling_stats: bool = True
    use_lag_features: bool = True
    use_weather: bool = True
    max_na_fraction: float = 0.2  # drop features exceeding this NA ratio


class FeatureEngineer:
    """Pipeline: raw DataFrame → engineered feature matrix.

    Typical usage::

        fe = FeatureEngineer(cfg)
        X = fe.fit_transform(df_raw)
    """

    def __init__(self, config: Optional[FeatureConfig] = None):
        self.config = config or FeatureConfig()
        self._fitted: bool = False
        self._feature_names: list[str] = []
        self._scalers: dict[str, tuple[float, float]] = {}  # (mean, std)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def fit_transform(self, df: pd.DataFrame, target_col: str = "load_power") -> np.ndarray:
        """Fit preprocessing params and return transformed features."""
        df = df.copy()
        self._validate_columns(df)

        # 1. temporal features
        temporal = self._build_temporal_features(df)

        # 2. rolling statistics
        rolling = self._build_rolling_features(df, target_col) if self.config.use_rolling_stats else pd.DataFrame(index=df.index)

        # 3. lag features
        lag = self._build_lag_features(df, target_col) if self.config.use_lag_features else pd.DataFrame(index=df.index)

        # 4. weather features (if available)
        weather = self._build_weather_features(df) if self.config.use_weather else pd.DataFrame(index=df.index)

        # assemble
        X = pd.concat([temporal, rolling, lag, weather], axis=1).fillna(0.0)
        self._feature_names = list(X.columns)

        # drop high-NA features
        na_frac = X.isna().mean()
        keep_cols = na_frac[na_frac <= self.config.max_na_fraction].index
        X = X[keep_cols]
        self._feature_names = list(X.columns)

        # store scaling params
        for col in X.columns:
            self._scalers[col] = (float(X[col].mean()), float(X[col].std()))

        self._fitted = True
        return X.values.astype(np.float32)

    def transform(self, df: pd.DataFrame) -> np.ndarray:
        """Apply fitted transform to new data (must call fit_transform first)."""
        if not self._fitted:
            raise RuntimeError("fit_transform() must be called before transform().")

        df = df.copy()
        temporal = self._build_temporal_features(df)
        rolling = self._build_rolling_features(df, target_col="load_power") if self.config.use_rolling_stats else pd.DataFrame(index=df.index)
        lag = self._build_lag_features(df, target_col="load_power") if self.config.use_lag_features else pd.DataFrame(index=df.index)
        weather = self._build_weather_features(df) if self.config.use_weather else pd.DataFrame(index=df.index)

        X = pd.concat([temporal, rolling, lag, weather], axis=1).fillna(0.0)
        # align to known feature names
        X = X.reindex(columns=self._feature_names, fill_value=0.0)
        return X.values.astype(np.float32)

    def get_feature_names(self) -> list[str]:
        """Return feature names in the order they appear in the matrix."""
        return list(self._feature_names)

    def get_feature_dim(self) -> int:
        """Total number of features after transformation."""
        return len(self._feature_names)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _validate_columns(df: pd.DataFrame) -> None:
        """Ensure required columns exist."""
        if "timestamp" not in df.columns:
            raise ValueError("DataFrame must contain a 'timestamp' column.")

    def _build_temporal_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Generate cyclic and indicator time features."""
        ts = pd.to_datetime(df["timestamp"])
        feat = pd.DataFrame(index=df.index)

        if self.config.use_cyclic_time:
            # hour-of-day: sin/cos encoding
            hour = ts.dt.hour.values + ts.dt.minute.values / 60.0
            feat["hour_sin"] = np.sin(2 * np.pi * hour / 24.0)
            feat["hour_cos"] = np.cos(2 * np.pi * hour / 24.0)

            # day-of-week
            dow = ts.dt.dayofweek.values
            feat["dow_sin"] = np.sin(2 * np.pi * dow / 7.0)
            feat["dow_cos"] = np.cos(2 * np.pi * dow / 7.0)

            # month
            month = ts.dt.month.values
            feat["month_sin"] = np.sin(2 * np.pi * (month - 1) / 12.0)
            feat["month_cos"] = np.cos(2 * np.pi * (month - 1) / 12.0)

        # binary indicators
        feat["is_weekend"] = (ts.dt.dayofweek >= 5).astype(np.float32)
        feat["is_night"] = ((ts.dt.hour < 6) | (ts.dt.hour >= 22)).astype(np.float32)
        # quarter-of-day: 0=00-05, 1=06-11, 2=12-17, 3=18-23
        feat["quarter"] = (ts.dt.hour.values // 6).astype(np.float32)

        return feat

    def _build_rolling_features(self, df: pd.DataFrame, target: str) -> pd.DataFrame:
        """Compute rolling window statistics for the target column."""
        if target not in df.columns:
            return pd.DataFrame(index=df.index)

        values = df[target].values
        feat = pd.DataFrame(index=df.index)

        for w in self.config.window_sizes:
            if len(values) < w:
                continue
            series = pd.Series(values)
            feat[f"roll_mean_{w}"] = series.rolling(w, min_periods=1).mean().values
            feat[f"roll_std_{w}"] = series.rolling(w, min_periods=1).std().fillna(0).values
            feat[f"roll_min_{w}"] = series.rolling(w, min_periods=1).min().values
            feat[f"roll_max_{w}"] = series.rolling(w, min_periods=1).max().values

        return feat

    def _build_lag_features(self, df: pd.DataFrame, target: str) -> pd.DataFrame:
        """Create lagged versions of the target."""
        if target not in df.columns:
            return pd.DataFrame(index=df.index)

        values = df[target].values
        feat = pd.DataFrame(index=df.index)

        for lag in self.config.lag_steps:
            if lag >= len(values):
                continue
            shifted = np.full_like(values, np.nan, dtype=np.float32)
            shifted[lag:] = values[:-lag]
            feat[f"lag_{lag}"] = shifted

        return feat

    def _build_weather_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Extract weather columns if present; otherwise return empty."""
        weather_cols = [c for c in df.columns if c.startswith(("temp", "irradiance", "humidity", "cloud_cover", "wind_speed"))]
        if not weather_cols:
            return pd.DataFrame(index=df.index)
        return df[weather_cols].astype(np.float32)

    def __repr__(self) -> str:
        return (
            f"FeatureEngineer(fitted={self._fitted}, "
            f"features={len(self._feature_names)}, "
            f"config=window={self.config.window_sizes}, lag={self.config.lag_steps})"
        )

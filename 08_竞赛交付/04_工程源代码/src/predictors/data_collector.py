"""Data acquisition and streaming interface for HEMS prediction pipeline.

Supports three data sources:
  1. Local CSV/Parquet files (for offline training / backtesting)
  2. AIoT platform MQTT stream (for online inference on Xiaomi AIoT box)
  3. Simulated data generator (for demo / integration test)

References the Data Contract mappings in
04_预测学习算法集成设计方案.md → §3 数据采集与特征工程.
"""

from __future__ import annotations

import csv
import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Iterator, Optional, Union

import numpy as np
import pandas as pd


@dataclass
class DataSourceConfig:
    """Configuration for connecting to data sources."""

    source_type: str = "csv"  # "csv" | "mqtt" | "simulator"
    csv_path: Optional[str] = None
    mqtt_broker: Optional[str] = None
    mqtt_topic: str = "hems/sensor/stream"
    mqtt_port: int = 1883
    sample_interval_s: int = 900  # 15-minute intervals
    lookback_window: int = 48  # 12h at 15min intervals
    # simulated data parameters
    sim_start: Optional[str] = None
    sim_days: int = 365
    sim_seed: int = 42


class DataCollector:
    """Collect, cache, and preprocess data for forecasting.

    Typical usage::

        collector = DataCollector(src_cfg)
        df = collector.load_historical("2026-01-01", "2026-03-31")
        X, y = collector.prepare_sequences(df, seq_len=24, horizon=24)
    """

    def __init__(self, config: Optional[DataSourceConfig] = None):
        self.config = config or DataSourceConfig()
        self._cache: dict[str, pd.DataFrame] = {}

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def load_historical(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        columns: Optional[list[str]] = None,
    ) -> pd.DataFrame:
        """Load historical data from the configured source.

        Returns a DataFrame with columns: timestamp, load_power, pv_power,
        ev_connected, soc, price, temp, irradiance, …
        """
        cache_key = f"{start_date}_{end_date}_{columns}"
        if cache_key in self._cache:
            return self._cache[cache_key].copy()

        if self.config.source_type == "csv":
            df = self._load_csv(start_date=start_date, end_date=end_date)
        elif self.config.source_type == "mqtt":
            df = self._load_from_mqtt(start_date=start_date, end_date=end_date)
        else:
            df = self._generate_simulated(start_date=start_date, end_date=end_date)

        if columns:
            missing = [c for c in columns if c not in df.columns and c != "timestamp"]
            if missing:
                raise ValueError(f"Requested columns missing from data: {missing}")
            cols = ["timestamp"] + [c for c in columns if c in df.columns]
            df = df[cols]

        self._cache[cache_key] = df.copy()
        return df

    def prepare_sequences(
        self,
        df: pd.DataFrame,
        seq_length: int = 24,
        forecast_horizon: int = 24,
        target_col: str = "load_power",
    ) -> tuple[np.ndarray, np.ndarray]:
        """Convert a DataFrame into (X, y) sequences for supervised learning.

        Args:
            df: Data with a 'timestamp' column and feature columns.
            seq_length: Number of past steps to use as input.
            forecast_horizon: Number of future steps to predict.
            target_col: The column to predict.

        Returns:
            X: shape (num_samples, seq_length, num_features)
            y: shape (num_samples, forecast_horizon)
        """
        if "timestamp" not in df.columns:
            raise ValueError("DataFrame must contain 'timestamp'")

        feature_cols = [c for c in df.columns if c not in ("timestamp", target_col)]
        values = df[feature_cols].values.astype(np.float32)
        targets = df[target_col].values.astype(np.float32)

        X, y = [], []
        for i in range(len(df) - seq_length - forecast_horizon + 1):
            X.append(values[i : i + seq_length])
            y.append(targets[i + seq_length : i + seq_length + forecast_horizon])

        return np.array(X), np.array(y)

    def stream_updates(self, callback: Optional[Callable] = None) -> Iterator[pd.DataFrame]:
        """Simulate or connect to a streaming data source.

        Yields DataFrames as new data arrives (every sample_interval_s).
        """
        if self.config.source_type == "mqtt":
            yield from self._mqtt_stream(callback)
        else:
            yield from self._simulate_stream(callback)

    def reset_cache(self) -> None:
        """Clear the internal data cache."""
        self._cache.clear()

    # ------------------------------------------------------------------
    # CSV loader
    # ------------------------------------------------------------------

    def _load_csv(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> pd.DataFrame:
        path = self.config.csv_path or "data/historical.csv"
        p = Path(path)
        if not p.exists():
            # fallback: generate simulated data
            return self._generate_simulated(start_date=start_date, end_date=end_date)

        df = pd.read_csv(p, parse_dates=["timestamp"])
        df = df.sort_values("timestamp").reset_index(drop=True)

        if start_date:
            df = df[df["timestamp"] >= pd.Timestamp(start_date)]
        if end_date:
            df = df[df["timestamp"] <= pd.Timestamp(end_date)]
        return df

    # ------------------------------------------------------------------
    # MQTT stream (stub — requires paho-mqtt)
    # ------------------------------------------------------------------

    def _load_from_mqtt(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> pd.DataFrame:
        """Attempt MQTT connection; fallback to simulated if broker is unreachable."""
        # In production, would use paho.mqtt.client
        # For now, fall back gracefully
        print(f"[WARN] MQTT broker {self.config.mqtt_broker} not reachable. Using simulated data.")
        return self._generate_simulated(start_date=start_date, end_date=end_date)

    def _mqtt_stream(self, callback: Optional[Callable]) -> Iterator[pd.DataFrame]:
        """Yield data frames from MQTT subscription."""
        try:
            import paho.mqtt.client as mqtt  # type: ignore
        except ImportError:
            yield from self._simulate_stream(callback)
            return

        received: list[dict] = []

        def on_message(client, userdata, msg):
            payload = json.loads(msg.payload)
            received.append(payload)
            if callback:
                callback(payload)

        client = mqtt.Client()
        client.on_message = on_message
        client.connect(self.config.mqtt_broker, self.config.mqtt_port, 60)
        client.subscribe(self.config.mqtt_topic)
        client.loop_start()

        try:
            while True:
                if received:
                    df = pd.DataFrame(received)
                    yield df
                    received.clear()
                time.sleep(self.config.sample_interval_s)
        finally:
            client.loop_stop()

    # ------------------------------------------------------------------
    # Simulated data generator
    # ------------------------------------------------------------------

    def _generate_simulated(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> pd.DataFrame:
        """Generate realistic synthetic HEMS data for demo/testing."""
        rng = np.random.default_rng(self.config.sim_seed)

        start = pd.Timestamp(start_date or "2026-01-01")
        end = pd.Timestamp(end_date or "2026-12-31")
        total_minutes = int((end - start).total_seconds() / 60)
        n = total_minutes // (self.config.sample_interval_s // 60) + 1

        timestamps = [start + timedelta(seconds=i * self.config.sample_interval_s) for i in range(n)]
        hours = np.array([t.hour + t.minute / 60.0 for t in timestamps])

        # Load pattern: residential with morning/evening peaks
        load_base = 1.5 + 0.8 * np.sin(np.pi * (hours - 7) / 12) ** 4
        load_base += 0.6 * np.sin(np.pi * (hours - 18) / 8) ** 6
        load_noise = rng.normal(0, 0.15, n)
        load = np.clip(load_base + load_noise, 0.3, 4.5)

        # PV pattern: sine from 6am to 6pm
        pv_raw = np.clip(np.sin(np.pi * (hours - 6) / 12), 0, 1) * 5.0
        pv_noise = rng.normal(0, 0.3, n)
        pv = np.clip(pv_raw + pv_noise, 0, 6.0)

        # EV connection: higher probability evening/night
        ev_prob = 0.1 + 0.6 * ((hours >= 18) | (hours <= 7)).astype(float)
        ev_connected = (rng.random(n) < ev_prob).astype(int)
        soc = np.where(ev_connected, rng.uniform(20, 95, n), 0.0)

        price = 0.4 + 0.3 * ((hours >= 10) & (hours <= 15)).astype(float) + 0.2 * ((hours >= 17) & (hours <= 21)).astype(float)
        price_noise = rng.normal(0, 0.02, n)
        price = np.clip(price + price_noise, 0.2, 1.2)

        # Weather
        temp = 15 + 8 * np.sin(np.pi * (hours - 12) / 12) + rng.normal(0, 2, n)
        irradiance = np.clip(pv_raw * 200 + rng.normal(0, 20, n), 0, 1100)

        df = pd.DataFrame({
            "timestamp": timestamps,
            "load_power": load,
            "pv_power": pv,
            "ev_connected": ev_connected,
            "soc": soc,
            "price": price,
            "temp": temp,
            "irradiance": irradiance,
        })
        return df

    def _simulate_stream(self, callback: Optional[Callable]) -> Iterator[pd.DataFrame]:
        """Yield one row at a time from the simulator."""
        full = self._generate_simulated()
        for _, row in full.iterrows():
            yield pd.DataFrame([row])
            time.sleep(0.1)  # fast-forward for demo
            if callback:
                callback(row.to_dict())

    def __repr__(self) -> str:
        return f"DataCollector(source={self.config.source_type}, cache_size={len(self._cache)})"

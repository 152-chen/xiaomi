"""Predictive learning algorithm integration for HEMS scheduling.

This package implements the AI/ML forecasting pipeline described in
04_预测学习算法集成设计方案.md, referencing methods from
energies-19-00641-v2 (User Activity Detection and Identification
of Energy Habits in HEMS Using AI and ML).

Exposed public API:
  - LoadPredictor      → EMD-BiLSTM for short-term load forecasting
  - PVPredictor        → CNN-LSTM Hybrid for PV generation forecasting
  - EVBehaviorPredictor → Transformer + GBDT for EV availability prediction
  - FeatureEngineer    → unified feature engineering pipeline
  - DataCollector      → data acquisition from AIoT platform or CSV
  - export_to_onnx     → model export utility
"""

from .base_predictor import BasePredictor, PredictionResult
from .feature_engineering import FeatureEngineer
from .data_collector import DataCollector
from .load_predictor import LoadPredictor, EMD_BiLSTM
from .pv_predictor import PVPredictor, CNN_LSTM_PV
from .ev_behavior_predictor import EVBehaviorPredictor
from .return_home_predictor import ReturnHomePredictor
from .model_export import export_to_onnx, export_to_torchscript

__all__ = [
    "BasePredictor",
    "PredictionResult",
    "FeatureEngineer",
    "DataCollector",
    "LoadPredictor",
    "EMD_BiLSTM",
    "PVPredictor",
    "CNN_LSTM_PV",
    "EVBehaviorPredictor",
    "ReturnHomePredictor",
    "export_to_onnx",
    "export_to_torchscript",
]

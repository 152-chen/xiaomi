"""UCI 数据集特征提取与负载分类逻辑。

功能：
- 提取基础负荷（Baseload）
- 识别弹性负荷（Flexible Load）
- 统计回家时间分布（用于行为预测器）
- 计算室内温度随功率变化的斜率（提前预热持续性评估）
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd


@dataclass
class UCIExtractionResult:
    baseload_kw: float
    flexible_kw_series: pd.Series
    return_home_prob_by_hour: np.ndarray
    temp_power_slope_c_per_kw: Optional[float]


def _safe_hour_index(index: pd.DatetimeIndex) -> pd.Series:
    return index.hour + index.minute / 60.0


def extract_baseload_kw(df: pd.DataFrame) -> float:
    """从深夜最低稳定功率提取基础负荷（kW）。"""
    if "Global_active_power" not in df.columns:
        raise ValueError("缺少 Global_active_power 列，无法计算基础负荷。")

    power = df["Global_active_power"].astype(float)
    night_mask = (df.index.hour >= 0) & (df.index.hour <= 5)
    night_power = power[night_mask]
    if night_power.empty:
        return float(power.quantile(0.05))

    # 平滑后取夜间最低10%均值作为基荷
    smooth = night_power.rolling(15, min_periods=1).median()
    return float(smooth.quantile(0.10))


def extract_flexible_load_kw(df: pd.DataFrame, baseload_kw: float) -> pd.Series:
    """从 Sub_metering_1 或功率峰值中识别弹性负荷（kW）。"""
    if "Sub_metering_1" in df.columns:
        # Sub_metering_1 单位为 Wh/分钟，换算为 kW
        flex_kw = df["Sub_metering_1"].astype(float) * 60.0 / 1000.0
        return flex_kw.fillna(0.0)

    # 回退：用总功率中超过基荷的部分作为弹性负荷近似
    total_kw = df["Global_active_power"].astype(float)
    flex_kw = (total_kw - baseload_kw).clip(lower=0.0)
    # 过滤微小波动
    return flex_kw.where(flex_kw >= 0.15, 0.0)


def estimate_return_home_distribution(df: pd.DataFrame, baseload_kw: float) -> np.ndarray:
    """统计每天“功率明显上升”的时间分布（24小时概率）。"""
    power = df["Global_active_power"].astype(float)
    # 标记功率上升：超过基荷 + 阈值，并持续 20 分钟
    threshold = baseload_kw + 0.35
    above = power >= threshold
    # 连续满足 20min（假设 1min 采样）
    window = above.rolling(20, min_periods=1).mean() >= 0.8

    return_hours = []
    filtered = df[window]
    for day, day_df in filtered.groupby(filtered.index.date):
        if day_df.empty:
            continue
        # 优先选择下午/傍晚第一次上升
        candidates = day_df.between_time("14:00", "23:59")
        if candidates.empty:
            candidates = day_df
        first_ts = candidates.index[0]
        return_hours.append(first_ts.hour + first_ts.minute / 60.0)

    hist = np.zeros(24, dtype=np.float32)
    if not return_hours:
        hist[18] = 1.0
        return hist

    for h in return_hours:
        hist[int(h) % 24] += 1.0

    hist = hist / max(hist.sum(), 1.0)
    return hist


def estimate_temp_power_slope(energy_df: pd.DataFrame) -> Optional[float]:
    """估算室内温度随功率变化的斜率（°C/kW）。"""
    if energy_df is None or energy_df.empty:
        return None

    indoor_cols = [c for c in energy_df.columns if c.startswith("T") and c[1:].isdigit()]
    if "Appliances" not in energy_df.columns or not indoor_cols:
        return None

    temp = energy_df[indoor_cols].astype(float).mean(axis=1)
    power = energy_df["Appliances"].astype(float) / 1000.0  # W -> kW
    temp_delta = temp.diff().fillna(0.0)

    valid = (power > 0.2) & (temp_delta.abs() < 2.0)
    if valid.sum() < 10:
        return None

    x = power[valid].values
    y = temp_delta[valid].values
    # 线性拟合：dT = slope * P + b
    slope, _ = np.polyfit(x, y, 1)
    return float(slope)


def run_uci_extraction(
    household_cleaned: Path,
    energy_cleaned: Optional[Path] = None,
) -> UCIExtractionResult:
    """读取清洗数据并提取特征。"""
    df = pd.read_csv(household_cleaned, parse_dates=["Datetime"]).set_index("Datetime")
    df = df.sort_index()

    baseload_kw = extract_baseload_kw(df)
    flexible_kw = extract_flexible_load_kw(df, baseload_kw)
    return_probs = estimate_return_home_distribution(df, baseload_kw)

    temp_slope = None
    if energy_cleaned and energy_cleaned.exists():
        energy_df = pd.read_csv(energy_cleaned, parse_dates=["date"]).set_index("date")
        energy_df = energy_df.sort_index()
        temp_slope = estimate_temp_power_slope(energy_df)

    return UCIExtractionResult(
        baseload_kw=baseload_kw,
        flexible_kw_series=flexible_kw,
        return_home_prob_by_hour=return_probs,
        temp_power_slope_c_per_kw=temp_slope,
    )

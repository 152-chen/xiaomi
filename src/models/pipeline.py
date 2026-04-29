"""UCI 清洗数据 → 负载分类 → 时序构造 → DP 输入。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

from src.data_processing.feature_extractor import run_uci_extraction
from src.models.return_home_predictor import ReturnHomePredictor


@dataclass
class UCITimeseriesBundle:
    timeseries: pd.DataFrame
    baseload_kw: float
    temp_power_slope: Optional[float]
    return_home_prob_by_hour: np.ndarray


def _tou_price(hour: int) -> float:
    """
    分时电价（TOU）。
    0-8点: 0.45元/kWh（谷价）
    8-11点: 1.00元/kWh（峰价）
    11-19点: 0.75元/kWh（平价）
    19-22点: 1.20元/kWh（尖峰价）
    22-24点: 0.45元/kWh（谷价）
    """
    if 0 <= hour < 8 or 22 <= hour < 24:
        return 0.45
    elif 8 <= hour < 11:
        return 1.00
    elif 11 <= hour < 19:
        return 0.75
    elif 19 <= hour < 22:
        return 1.20
    return 0.45


def _synthetic_pv_profile() -> list[float]:
    """简易 PV 曲线（kW），用于缺失 PV 数据时的补位。"""
    return [
        0.0, 0.0, 0.0, 0.0, 0.0, 0.1, 0.4, 0.8,
        1.2, 1.8, 2.4, 2.8, 3.0, 2.6, 2.0, 1.3,
        0.7, 0.3, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    ]


def _default_gps_distance() -> list[float]:
    """模拟 GPS 距离（km）：下午开始逐渐靠近。"""
    return [
        20, 20, 20, 20, 20, 20, 18, 15,
        12, 10, 9, 8, 7, 6, 6, 5,
        4.5, 4.0, 3.0, 2.0, 2.0, 4.0, 8.0, 12.0,
    ]


def build_uci_hourly_timeseries(
    household_cleaned: Path,
    energy_cleaned: Optional[Path] = None,
    target_date: Optional[str] = None,
    leave_command_hour: Optional[int] = 9,
) -> UCITimeseriesBundle:
    """构造 24h 时序数据，包含 baseload、flexible 与预热信号。"""
    extraction = run_uci_extraction(household_cleaned, energy_cleaned)
    baseload_kw = extraction.baseload_kw
    return_probs = extraction.return_home_prob_by_hour

    household_path = household_cleaned
    if not household_path.exists() and household_path.suffix == ".csv":
        gz_path = household_path.with_suffix(household_path.suffix + ".gz")
        if gz_path.exists():
            household_path = gz_path

    df = pd.read_csv(household_path, parse_dates=["Datetime"]).set_index("Datetime")
    df = df.sort_index()

    # 选择一个完整日期（24小时）
    if target_date is None:
        # 取记录最多的一天
        counts = df.groupby(df.index.date).size()
        target_date = str(counts.idxmax())

    day_df = df.loc[target_date]
    if day_df.empty:
        raise ValueError("未找到可用的完整日期，请检查数据。")

    # 1min → hourly 平均负载
    load_kw = day_df["Global_active_power"].astype(float).resample("1h").mean()
    flex_kw = extraction.flexible_kw_series.loc[day_df.index].resample("1h").mean()

    hours = list(range(24))
    price = [_tou_price(h) for h in hours]
    pv = _synthetic_pv_profile()
    gps_distance = _default_gps_distance()

    predictor = ReturnHomePredictor.from_distribution(return_probs)
    preheat_signal = [
        predictor.predict_preheat_signal(h, gps_distance[h]) and pv[h] >= 0.5
        for h in hours
    ]

    flex_weight = np.ones(24, dtype=np.float32)
    if leave_command_hour is not None:
        flex_weight = predictor.apply_leave_command(leave_command_hour, flex_weight, hours=12)

    timeseries = pd.DataFrame(
        {
            "hour": hours,
            "load_kw": load_kw.values[:24],
            "flex_kw": flex_kw.values[:24],
            "baseload_kw": baseload_kw,
            "price": price,
            "pv_kw": pv,
            "gps_distance_km": gps_distance,
            "preheat_signal": preheat_signal,
            "flex_weight": flex_weight,
        }
    )

    # 语义提示
    timeseries["semantic"] = np.where(timeseries["preheat_signal"], "智能预热中", "空闲")
    timeseries["led_color"] = np.where(timeseries["preheat_signal"], "orange", "white")

    return UCITimeseriesBundle(
        timeseries=timeseries,
        baseload_kw=baseload_kw,
        temp_power_slope=extraction.temp_power_slope_c_per_kw,
        return_home_prob_by_hour=return_probs,
    )


def build_dp_data_from_timeseries(
    timeseries: pd.DataFrame,
    scenario_id: str,
    preheat_mode: bool = False,
) -> tuple[dict, pd.DataFrame]:
    """构建 DP 所需 data dict，并生成用于导出的时序表。"""
    ts = timeseries.copy()
    load = ts["load_kw"].astype(float).values
    flex = ts["flex_kw"].astype(float).values * ts["flex_weight"].astype(float).values

    if preheat_mode:
        # 预热脉冲：在预热小时增加半小时等效功率
        preheat_kw = np.where(ts["preheat_signal"], 0.8, 0.0)
        load = load + preheat_kw * 0.5

        # 把下一小时的弹性负荷向前移动（近似 30min 提前）
        for i in range(23):
            if ts["preheat_signal"].iloc[i]:
                shift = min(flex[i + 1], 0.6)
                flex[i] += shift
                flex[i + 1] -= shift

        ts["preheat_kw"] = preheat_kw
        ts["semantic"] = np.where(ts["preheat_signal"], "智能预热中", ts["semantic"])
        ts["led_color"] = np.where(ts["preheat_signal"], "orange", ts["led_color"])
    else:
        ts["preheat_kw"] = 0.0

    load = load + flex
    pv = ts["pv_kw"].astype(float).values
    price = ts["price"].astype(float).values

    ev_available = [1] * 8 + [0] * 11 + [1] * 5

    data = {
        "scenario_id": scenario_id,
        "load": list(load[:24]),
        "pv": list(pv[:24]),
        "price": list(price[:24]),
        "ev_available": ev_available,
        "ev_departure_hour": 8,
        "ev_target_soc_at_departure": 0.70,
        "home_soc_init": 0.45,
        "ev_soc_init": 0.42,
    }

    ts["scenario_id"] = scenario_id
    return data, ts

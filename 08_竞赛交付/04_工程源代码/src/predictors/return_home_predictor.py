"""行为预测器：预测回家时段并触发智能预热信号。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np


@dataclass
class ReturnHomePredictor:
    """基于回家时间分布的轻量预测器。"""

    return_home_prob_by_hour: np.ndarray
    high_prob_threshold: float = 0.15

    @classmethod
    def from_distribution(cls, prob_by_hour: np.ndarray) -> "ReturnHomePredictor":
        probs = np.array(prob_by_hour, dtype=np.float32)
        if probs.sum() <= 0:
            probs = np.zeros(24, dtype=np.float32)
            probs[18] = 1.0
        probs = probs / probs.sum()
        return cls(return_home_prob_by_hour=probs)

    def is_return_time_high(self, hour: int) -> bool:
        return float(self.return_home_prob_by_hour[hour % 24]) >= self.high_prob_threshold

    def predict_preheat_signal(self, hour: int, gps_distance_km: float) -> bool:
        """当 GPS 距离小于 5km 且处于高频回家时段时触发预热。"""
        return gps_distance_km < 5.0 and self.is_return_time_high(hour)

    def apply_leave_command(
        self,
        current_hour: int,
        flex_weight: np.ndarray,
        hours: int = 12,
    ) -> np.ndarray:
        """收到离家指令：未来 N 小时弹性负荷权重强制置零。"""
        flex_weight = np.array(flex_weight, dtype=np.float32)
        for i in range(1, hours + 1):
            idx = (current_hour + i) % len(flex_weight)
            flex_weight[idx] = 0.0
        return flex_weight

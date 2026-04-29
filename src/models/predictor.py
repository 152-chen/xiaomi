"""
behavior_predictor.py — 用户行为预测模型
核心创新：加权历史均值 + 扰动记忆机制
"""

from datetime import datetime, timedelta
from src.utils.database import (
    get_history_by_weekday, get_override_count,
    get_last_override_value, init_db
)


OVERRIDE_THRESHOLD = 2   # 扰动次数 >= 此值 → 视为习惯改变，采用新值
HISTORY_WEEKS = 4        # 参考最近几周的数据
# 最近4周的权重（越近权重越大）
WEEK_WEIGHTS = [0.4, 0.3, 0.2, 0.1]


def _weighted_average(values: list, weights: list) -> float:
    """加权平均，长度不足时截断权重"""
    n = min(len(values), len(weights))
    if n == 0:
        return 0.0
    v = values[-n:]
    w = weights[:n]
    total_w = sum(w)
    return sum(vi * wi for vi, wi in zip(v, w)) / total_w


def predict_next_day(target_date: str = None) -> dict:
    """
    预测指定日期（默认明天）的逐小时总负荷 (kW)
    返回 {0: 1.2, 1: 0.3, ..., 23: 0.5}

    核心逻辑：
      1. 取过去4周同星期的历史数据做加权平均
      2. 对每个小时检查扰动次数：
         - 次数 < OVERRIDE_THRESHOLD → 视为偶发，保留原预测
         - 次数 >= OVERRIDE_THRESHOLD → 视为习惯，采用最近扰动值
    """
    if target_date is None:
        target_date = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")

    target_weekday = datetime.strptime(target_date, "%Y-%m-%d").weekday()
    day_label = ["周一","周二","周三","周四","周五","周六","周日"][target_weekday]
    print(f"\n[预测] 目标日期: {target_date} ({day_label})")

    # 获取历史同星期的逐天数据
    history_days = get_history_by_weekday(target_weekday, weeks=HISTORY_WEEKS)

    prediction = {}
    override_applied = []

    for hour in range(24):
        # 每天该小时的用电量列表（按时间升序）
        hour_values = [day.get(hour, 0.0) for day in history_days]

        base_pred = _weighted_average(hour_values, WEEK_WEIGHTS)

        # 检查扰动次数
        oc = get_override_count(hour, recent_weeks=HISTORY_WEEKS)
        if oc >= OVERRIDE_THRESHOLD:
            override_val = get_last_override_value(hour)
            prediction[hour] = round(override_val, 3)
            override_applied.append(hour)
        else:
            prediction[hour] = round(base_pred, 3)

    if override_applied:
        print(f"[预测] 以下时段已根据习惯更新(扰动≥{OVERRIDE_THRESHOLD}次): "
              f"{[f'{h:02d}:00' for h in override_applied]}")
    else:
        print("[预测] 无习惯改变，全部使用历史均值预测")

    return prediction


def predict_week(start_date: str = None) -> dict:
    """
    预测未来7天的计划
    返回 {'2025-01-02': {0: 1.2, ...}, '2025-01-03': {...}, ...}
    """
    if start_date is None:
        start_date = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")

    start_dt = datetime.strptime(start_date, "%Y-%m-%d")
    week_plan = {}
    for i in range(7):
        d = (start_dt + timedelta(days=i)).strftime("%Y-%m-%d")
        week_plan[d] = predict_next_day(d)
    return week_plan


def format_plan_table(plan: dict, date: str = "") -> str:
    """将预测计划格式化为可读表格"""
    lines = [f"\n{'='*48}",
             f"  📅 {date} 用电预测计划",
             f"{'='*48}",
             f"  时段    预测负荷(kW)  状态"]
    for hour in range(24):
        kw = plan.get(hour, 0.0)
        bar = "█" * int(kw * 5)
        lines.append(f"  {hour:02d}:00   {kw:6.2f} kW    {bar}")
    lines.append(f"{'='*48}")
    lines.append(f"  日均用电: {sum(plan.values()):.2f} kWh")
    return "\n".join(lines)


if __name__ == "__main__":
    init_db()
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
    plan = predict_next_day(tomorrow)
    print(format_plan_table(plan, tomorrow))

"""
nightly_confirm.py — 每晚确认系统
功能：每晚22:00推送明日预测计划，等待用户确认/修改，记录扰动
用法：python nightly_confirm.py            # 立即运行一次（演示用）
      python nightly_confirm.py --schedule  # 每晚22:00自动运行
"""

import sys
import signal
import threading
from datetime import datetime, timedelta

from src.utils.database import (
    init_db, save_confirmed_plan,
    insert_override, seed_demo_data
)
from src.models.predictor import predict_next_day, format_plan_table


# ─── 超时输入（30秒无操作 = 默认确认）─────────────────────────────────────────

def input_with_timeout(prompt: str, timeout: int = 30) -> str | None:
    """带超时的输入，超时返回None"""
    result = [None]

    def _ask():
        try:
            result[0] = input(prompt)
        except EOFError:
            pass

    t = threading.Thread(target=_ask, daemon=True)
    t.start()
    t.join(timeout=timeout)
    return result[0]


# ─── 修改解析 ──────────────────────────────────────────────────────────────────

def parse_modification(raw: str, current_plan: dict) -> dict:
    """
    解析用户输入的修改指令
    格式示例:
      "20=3.5"         → 把20点改为3.5kW
      "20=3.5,21=2.0"  → 多时段修改
    """
    modified = dict(current_plan)
    overrides = {}
    parts = raw.strip().split(",")
    for part in parts:
        part = part.strip()
        if "=" in part:
            try:
                h_str, v_str = part.split("=", 1)
                hour = int(h_str.strip())
                value = float(v_str.strip())
                if 0 <= hour <= 23 and value >= 0:
                    overrides[hour] = value
                    modified[hour] = round(value, 3)
            except ValueError:
                print(f"  ⚠️  无法解析: '{part}'，已跳过")
    return modified, overrides


# ─── 核心：每晚确认流程 ────────────────────────────────────────────────────────

def run_nightly_confirm(target_date: str = None, timeout: int = 30):
    """执行一次每晚确认"""
    if target_date is None:
        target_date = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")

    print("\n" + "="*52)
    print("  🌙  每晚用电计划确认")
    print("="*52)
    print(f"  正在为您预测 {target_date} 的用电计划...")

    plan = predict_next_day(target_date)
    print(format_plan_table(plan, target_date))

    print(f"\n  请确认明日计划（{timeout}秒无操作=自动确认）：")
    print("  ✅ 直接回车         → 确认执行")
    print("  ✏️  输入 '20=3.5'   → 修改20点为3.5kW")
    print("  ✏️  多个修改: '19=2.0,20=3.5,22=1.0'")

    user_input = input_with_timeout("\n  > 您的选择: ", timeout=timeout)

    if user_input is None:
        # 超时 = 自动确认
        print("\n  ⏰ 超时，自动确认执行原计划。")
        save_confirmed_plan(target_date, plan, is_override=False)
        _send_to_hardware(plan, is_override=False, date=target_date)
    elif user_input.strip() == "":
        # 回车确认
        print("\n  ✅ 已确认，明日将自动执行AI预测计划。")
        save_confirmed_plan(target_date, plan, is_override=False)
        _send_to_hardware(plan, is_override=False, date=target_date)
    else:
        # 用户有修改
        modified_plan, overrides = parse_modification(user_input, plan)
        if not overrides:
            print("\n  ⚠️  修改格式不正确，保留原计划并确认。")
            save_confirmed_plan(target_date, plan, is_override=False)
        else:
            print(f"\n  已修改 {len(overrides)} 个时段:")
            for h, v in overrides.items():
                orig = plan.get(h, 0.0)
                print(f"    {h:02d}:00  {orig:.2f} kW → {v:.2f} kW")
                insert_override(target_date, h, "total", orig, v)

            save_confirmed_plan(target_date, modified_plan, is_override=True)
            _send_to_hardware(modified_plan, is_override=True, date=target_date)
            print("\n  🔄 修改已记录，预测模型下次将参考此次修改。")
            _check_override_habit(overrides, plan)

    print("\n  明日计划已保存。晚安！🌟")
    print("="*52 + "\n")


def _check_override_habit(overrides: dict, plan: dict):
    """检查扰动是否已成为习惯并给出提示"""
    from behavior_db import get_override_count
    habits = []
    for hour in overrides:
        count = get_override_count(hour)
        if count >= 2:
            habits.append(hour)
    if habits:
        print(f"\n  💡 提示：{[f'{h:02d}:00' for h in habits]} 已多次修改")
        print("     预测模型已将此时段更新为您的新习惯！")


def _send_to_hardware(plan: dict, is_override: bool, date: str):
    """
    向实训箱发送确认状态指令（可选，需连接串口）
    如果没有连接实训箱，此函数静默跳过
    """
    try:
        import serial
        import serial.tools.list_ports
        ports = list(serial.tools.list_ports.comports())
        if not ports:
            return  # 无串口设备，跳过

        # 尝试自动寻找实训箱串口（实际使用时手动指定端口）
        port_name = ports[0].device
        with serial.Serial(port_name, 115200, timeout=1) as ser:
            override_flag = "1" if is_override else "0"
            ser.write(f"@PREDICT:confirmed\n".encode())
            ser.write(f"@OVERRIDE:{override_flag}\n".encode())
            ser.write(f"@END\n".encode())
        print(f"  📡 已向实训箱发送计划确认指令 (override={override_flag})")
    except Exception:
        pass  # 无串口时静默跳过


# ─── 定时调度 ──────────────────────────────────────────────────────────────────

def start_scheduler():
    """每晚22:00自动运行（需要 pip install schedule）"""
    try:
        import schedule
        import time
        print("[调度器] 已启动，将在每晚 22:00 推送计划确认...")
        print("[调度器] 按 Ctrl+C 停止\n")
        schedule.every().day.at("22:00").do(run_nightly_confirm)
        while True:
            schedule.run_pending()
            time.sleep(30)
    except ImportError:
        print("提示：安装 schedule 库后可启用定时功能: pip install schedule")
        print("现在立即运行一次...")
        run_nightly_confirm()


# ─── 入口 ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    init_db()

    # 如果数据库为空，自动生成演示数据
    from behavior_db import get_connection
    with get_connection() as conn:
        count = conn.execute("SELECT COUNT(*) FROM user_behavior").fetchone()[0]
    if count == 0:
        seed_demo_data()

    if "--schedule" in sys.argv:
        start_scheduler()
    else:
        # 直接运行一次（演示用）
        run_nightly_confirm(timeout=30)

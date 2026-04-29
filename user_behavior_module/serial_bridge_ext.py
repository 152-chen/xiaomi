"""
serial_bridge_ext.py — 串口桥接扩展
在原 serial_bridge.py 基础上，加入行为预测数据的发送
用法: python serial_bridge_ext.py --port COM3 --date 2025-01-02
"""

import sys
import os
import time
import argparse
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(__file__))

from behavior_db import init_db, get_confirmed_plan, get_connection
from behavior_predictor import predict_next_day


# ─── 串口封装 ──────────────────────────────────────────────────────────────────

class HardwareBridge:
    def __init__(self, port: str, baudrate: int = 115200, dry_run: bool = False):
        self.dry_run = dry_run
        self.port = port
        self._ser = None
        if not dry_run:
            try:
                import serial
                self._ser = serial.Serial(port, baudrate, timeout=2)
                print(f"[串口] 已连接 {port} @ {baudrate}bps")
            except Exception as e:
                print(f"[串口] ⚠️  连接失败: {e}，切换为 dry-run 模式")
                self.dry_run = True
        else:
            print("[串口] dry-run 模式（不发送真实串口）")

    def send(self, cmd: str) -> str:
        """发送一条指令，返回回复"""
        line = cmd if cmd.endswith("\n") else cmd + "\n"
        if self.dry_run:
            print(f"  → {line.strip()}")
            return "OK"
        try:
            self._ser.write(line.encode())
            resp = self._ser.readline().decode().strip()
            print(f"  → {line.strip()}   ← {resp}")
            return resp
        except Exception as e:
            print(f"  [串口错误] {e}")
            return "ERROR"

    def send_hour_data(self, hour: int, pv_kw: float, soc_home: float,
                       soc_ev: float, cost: float, led_color: str,
                       strategy: str, is_override: bool = False,
                       predict_confirmed: bool = True):
        """发送一个小时的完整数据帧"""
        self.send(f"@HOUR:{hour}")
        self.send(f"@PV:{pv_kw:.2f}")
        self.send(f"@SOC_HOME:{soc_home:.2f}")
        self.send(f"@SOC_EV:{soc_ev:.2f}")
        self.send(f"@COST:{cost:.2f}")
        self.send(f"@LED:{led_color}")
        self.send(f"@STRATEGY:{strategy}")
        # 新增：行为预测状态指令
        self.send(f"@PREDICT:{'confirmed' if predict_confirmed else 'pending'}")
        self.send(f"@OVERRIDE:{'1' if is_override else '0'}")
        resp = self.send("@END")
        return resp

    def reset(self):
        self.send("@RESET")

    def close(self):
        if self._ser and self._ser.is_open:
            self._ser.close()


# ─── LED颜色决策 ───────────────────────────────────────────────────────────────

def decide_led_color(pv_kw, grid_kw, soc_home, unmet_load=0.0) -> str:
    if unmet_load > 0:
        return "red"
    if pv_kw >= 1.0 and soc_home < 0.95:
        return "green"     # 光伏充电
    if grid_kw < -0.5:
        return "orange"    # 储能放电
    if grid_kw > 0.5:
        return "blue"      # 电网供电
    return "white"


# ─── 播放一天的仿真数据 ────────────────────────────────────────────────────────

def replay_day(bridge: HardwareBridge, date: str, speed: float = 1.0):
    """
    读取该日的确认计划并逐小时发送到实训箱
    speed: 每小时间隔秒数（默认1秒/小时）
    """
    plan = get_confirmed_plan(date)
    if not plan:
        print(f"[播放] {date} 无已确认计划，使用AI预测值...")
        plan = predict_next_day(date)

    # 检查是否有扰动
    with get_connection() as conn:
        ov = conn.execute(
            "SELECT COUNT(*) FROM confirmed_plan WHERE date=? AND is_override=1",
            (date,)
        ).fetchone()[0]
    is_override_day = ov > 0

    print(f"\n[播放] 开始播放 {date} 的调度数据 (speed={speed}s/hour)")
    print(f"[播放] 今日状态: {'🔄 含用户修改' if is_override_day else '✅ AI预测执行'}")
    print("-" * 52)

    # 简单模拟光伏曲线 (kW)
    pv_curve = [0,0,0,0,0,0.1,0.5,1.2,2.5,3.5,4.0,4.2,
                4.0,3.8,3.0,2.0,1.0,0.3,0.1,0,0,0,0,0]

    cumulative_cost = 0.0

    for hour in range(24):
        user_load = plan.get(hour, 0.5)
        pv_kw = pv_curve[hour]
        grid_kw = user_load - pv_kw           # 正=从电网取，负=卖电
        soc_home = min(1.0, 0.5 + hour * 0.01)
        soc_ev = max(0.2, 0.8 - hour * 0.01)

        # 分时电价（简化）
        if 8 <= hour < 12 or 17 <= hour < 21:
            price = 1.2   # 峰价
        elif 0 <= hour < 7:
            price = 0.4   # 谷价
        else:
            price = 0.8   # 平价

        cumulative_cost += max(0, grid_kw) * price
        color = decide_led_color(pv_kw, grid_kw, soc_home)

        bridge.send_hour_data(
            hour=hour,
            pv_kw=pv_kw,
            soc_home=soc_home,
            soc_ev=soc_ev,
            cost=round(cumulative_cost, 2),
            led_color=color,
            strategy="behavior_adaptive_dp",
            is_override=is_override_day,
            predict_confirmed=True
        )

        print(f"  {hour:02d}:00  负荷={user_load:.2f}kW  PV={pv_kw:.1f}kW  "
              f"电网={grid_kw:+.2f}kW  累计={cumulative_cost:.2f}元  LED={color}")
        time.sleep(speed)

    print("-" * 52)
    print(f"[播放] 今日完成！累计电费: {cumulative_cost:.2f} 元")
    bridge.reset()


# ─── 入口 ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="行为预测串口桥接扩展")
    parser.add_argument("--port", default="DRY", help="串口号，如 COM3；填 DRY 为测试模式")
    parser.add_argument("--date", default=None, help="播放日期 YYYY-MM-DD，默认明天")
    parser.add_argument("--speed", type=float, default=0.3, help="每小时间隔秒数，默认0.3")
    args = parser.parse_args()

    if args.date is None:
        args.date = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")

    init_db()
    dry = (args.port.upper() == "DRY")
    bridge = HardwareBridge(args.port, dry_run=dry)

    try:
        replay_day(bridge, args.date, speed=args.speed)
    finally:
        bridge.close()


if __name__ == "__main__":
    main()

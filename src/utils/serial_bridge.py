"""
serial_bridge.py - PC端串口桥接程序

功能：读取仿真结果CSV，通过串口发送到小米AIoT实训箱
支持实时回放24小时能量调度数据

用法：
  # 列出可用串口
  python serial_bridge.py --list
  
  # 正常回放（每1秒模拟1小时）
  python serial_bridge.py --port COM3 --speed 1
  
  # 快速回放
  python serial_bridge.py --port COM3 --speed 0.2

通信协议：
  @SCENE:scene_id\n              - 设置场景
  @HOUR:hour,price,load,pv,home_soc,ev_soc,strategy\n  - 发送逐时数据
  @LED:color,semantic\n          - 设置LED状态
  @STRATEGY:name\n               - 切换策略
  @RESET\n                       - 重置
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from pathlib import Path
from typing import Optional

try:
    import serial
    import serial.tools.list_ports
    SERIAL_AVAILABLE = True
except ImportError:
    SERIAL_AVAILABLE = False
    print("警告: pyserial 未安装，请运行: pip install pyserial")


# ── 颜色到LED状态的映射 ──────────────────────────────────────────
LED_COLOR_MAP = {
    "green":  "光伏供电 - 清洁能源",
    "blue":   "电网充电 - 储能",
    "orange": "电池放电 - 支撑负载",
    "red":    "高峰告警 - 负载未满足",
    "white":  "平衡状态 - 空闲",
}


def list_ports() -> None:
    """列出所有可用的串口设备"""
    if not SERIAL_AVAILABLE:
        print("请先安装 pyserial: pip install pyserial")
        return
    ports = serial.tools.list_ports.comports()
    if not ports:
        print("未检测到串口设备")
        return
    print("可用的串口:")
    for p in ports:
        print(f"  {p.device} - {p.description}")


def send_command(ser: serial.Serial, cmd: str) -> None:
    """发送指令到串口，并等待ACK"""
    full_cmd = (cmd + "\n").encode("utf-8")
    ser.write(full_cmd)
    print(f"[SEND] {cmd}")
    # 等待响应（超时0.5秒）
    try:
        resp = ser.read_until(b"\n", timeout=0.5).decode("utf-8").strip()
        if resp:
            print(f"[RECV] {resp}")
    except:
        pass


def play_timeseries(
    csv_path: Path,
    port: str,
    baud: int = 115200,
    speed: float = 1.0,
    loop: bool = False,
) -> None:
    """
    逐行读取CSV时序数据并发送到实训箱
    
    Args:
        csv_path: experiment_timeseries.csv 路径
        port: 串口名称 (如 COM3)
        baud: 波特率
        speed: 每小时的播放速度（秒），1.0 = 1秒/小时
        loop: 是否循环播放
    """
    if not SERIAL_AVAILABLE:
        print("请先安装 pyserial: pip install pyserial")
        return

    print(f"打开串口 {port} @ {baud} baud...")
    ser = serial.Serial(port, baud, timeout=1)
    time.sleep(2)  # 等待设备就绪
    print("串口已连接!")

    try:
        while True:
            with csv_path.open("r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                prev_scenario: Optional[str] = None
                prev_strategy: Optional[str] = None

                for row in reader:
                    scenario = row["scenario_id"]
                    strategy = row["strategy"]
                    hour = int(row["hour"])

                    # 场景切换时发送场景指令
                    if scenario != prev_scenario:
                        send_command(ser, f"@SCENE:{scenario}")
                        prev_scenario = scenario
                        time.sleep(0.3)

                    # 策略切换时发送策略指令
                    if strategy != prev_strategy:
                        strategy_name = {
                            "baseline_single_node": "baseline",
                            "collaborative_dp": "collaborative",
                            "uncertainty_aware_dp": "uncertainty_aware",
                        }.get(strategy, strategy)
                        send_command(ser, f"@STRATEGY:{strategy_name}")
                        prev_strategy = strategy
                        time.sleep(0.3)

                    # 提取数据
                    price = float(row.get("price", 0))
                    load = float(row.get("load", 0))
                    pv = float(row.get("pv", 0))
                    home_soc = float(row.get("soc_home", 0)) * 100  # 转百分比
                    ev_soc = float(row.get("soc_ev", 0)) * 100
                    led_color = row.get("led_color", "white")
                    semantic = row.get("semantic", "balanced_idle")

                    # 发送逐时数据
                    cmd = (
                        f"@HOUR:{hour},{price:.2f},{load:.2f},{pv:.2f},"
                        f"{home_soc:.0f},{ev_soc:.0f}"
                    )
                    send_command(ser, cmd)

                    # 发送LED状态
                    send_command(ser, f"@LED:{led_color},{semantic}")

                    # 控制播放速度
                    time.sleep(speed)

            if not loop:
                break

            print("\n=== 循环回放 ===\n")
            send_command(ser, "@RESET")

    except KeyboardInterrupt:
        print("\n用户中断")
    except serial.SerialException as e:
        print(f"串口错误: {e}")
    finally:
        ser.close()
        print("串口已关闭")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="PC → 小米AIoT实训箱 串口桥接程序"
    )
    parser.add_argument("--list", action="store_true", help="列出可用串口")
    parser.add_argument("--port", default="COM3", help="串口号 (默认: COM3)")
    parser.add_argument("--baud", type=int, default=115200, help="波特率 (默认: 115200)")
    parser.add_argument(
        "--csv",
        default=str(
            Path(__file__).resolve().parent.parent.parent
            / "08_竞赛交付"
            / "04_工程源代码"
            / "results"
            / "experiment_timeseries.csv"
        ),
        help="CSV文件路径",
    )
    parser.add_argument(
        "--speed", type=float, default=1.0,
        help="每小时播放速度（秒），默认1.0秒/小时，0.2=快速",
    )
    parser.add_argument("--loop", action="store_true", help="循环播放")

    args = parser.parse_args()

    if args.list:
        list_ports()
        return

    csv_path = Path(args.csv)
    if not csv_path.exists():
        print(f"错误: CSV文件不存在: {csv_path}")
        print("请先运行仿真: cd ../08_竞赛交付/04_工程源代码 && python -m src.run_experiments")
        return

    play_timeseries(
        csv_path=csv_path,
        port=args.port,
        baud=args.baud,
        speed=args.speed,
        loop=args.loop,
    )


if __name__ == "__main__":
    main()

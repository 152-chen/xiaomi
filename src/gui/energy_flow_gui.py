"""
energy_flow_gui.py - 能量流动可视化GUI

功能：实时显示从串口接收的仿真数据，展示能量流动状态
      可连接E5触控屏或直接显示在PC屏幕上

依赖：pip install pyserial tkinter (tkinter通常内置)

用法：
  # 配合串口桥接使用（自动模式）
  python serial_bridge.py --port COM3 --gui
  
  # 独立GUI（手动模式，读取已生成的CSV）
  python energy_flow_gui.py --csv ../results/experiment_timeseries.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import threading
import time
from pathlib import Path
from typing import Optional
try:
    import tkinter as tk
    from tkinter import font as tkfont
    TK_AVAILABLE = True
except ImportError:
    TK_AVAILABLE = False
    print("警告: tkinter 不可用，请安装: pip install tk")

try:
    import serial
    SERIAL_AVAILABLE = True
except ImportError:
    SERIAL_AVAILABLE = False


# ── 颜色常量 ──────────────────────────────────────────────────
COLOR_HOME_BG = "#2D3436"      # 深灰背景
COLOR_PANEL = "#636E72"        # 面板灰
COLOR_GREEN = "#00B894"        # 光伏绿
COLOR_BLUE = "#0984E3"         # 电网蓝
COLOR_ORANGE = "#FDCB6E"       # 放电橙
COLOR_RED = "#E17055"          # 告警红
COLOR_WHITE = "#DFE6E9"        # 白色
COLOR_TEXT = "#DFE6E9"         # 文字色
COLOR_ACCENT = "#6C5CE7"       # 紫色强调

# ── 能量流节点位置 ────────────────────────────────────────────
NODE_POSITIONS = {
    "grid":    (150, 50),   # 电网 - 左上
    "pv":      (450, 50),   # 光伏 - 右上
    "home":    (150, 280),  # 家庭 - 左下
    "ev":      (450, 280),  # 电动车 - 右下
    "battery": (300, 170),  # 家庭电池 - 中间
}


class EnergyFlowGUI:
    """能量流动可视化GUI"""
    
    def __init__(self, master: tk.Tk, csv_path: Optional[Path] = None):
        self.master = master
        self.master.title("人车家全生态·智能能源互联系统")
        self.master.geometry("1024x600")  # E5屏幕分辨率 1280x800, 设为1024x600
        self.master.configure(bg=COLOR_HOME_BG)
        self.master.resizable(False, False)
        
        # 状态数据
        self.data = {
            "scenario": "A_weekday_commute",
            "strategy": "collaborative_dp",
            "hour": 0,
            "price": 0.0,
            "load": 0.0,
            "pv": 0.0,
            "home_soc": 50,
            "ev_soc": 50,
            "grid_import": 0.0,
            "grid_export": 0.0,
            "total_cost": 0.0,
            "led_color": "white",
            "semantic": "idle",
        }
        
        # 动画控制
        self.animation_id = None
        self.csv_rows: list[dict] = []
        self.csv_index = 0
        self.csv_path = csv_path
        self.playing = False
        self.play_speed = 1.0  # 秒/小时
        
        # 创建UI
        self._create_widgets()
        
        # 加载CSV
        if csv_path and csv_path.exists():
            self._load_csv(csv_path)
    
    def _create_widgets(self):
        """创建所有UI组件"""
        # ── 顶部标题栏 ──
        title_frame = tk.Frame(self.master, bg=COLOR_HOME_BG, height=50)
        title_frame.pack(fill=tk.X, padx=10, pady=(5, 0))
        
        title_font = tkfont.Font(family="微软雅黑", size=16, weight="bold")
        tk.Label(
            title_frame, text="人车家全生态 · 智能能源互联系统",
            font=title_font, bg=COLOR_HOME_BG, fg=COLOR_ACCENT
        ).pack(side=tk.LEFT, padx=10)
        
        # 场景和策略标签
        self.scenario_label = tk.Label(
            title_frame, text="场景: 工作日通勤", font=("微软雅黑", 10),
            bg=COLOR_HOME_BG, fg=COLOR_GREEN
        )
        self.scenario_label.pack(side=tk.LEFT, padx=20)
        
        self.strategy_label = tk.Label(
            title_frame, text="策略: 协同DP", font=("微软雅黑", 10),
            bg=COLOR_HOME_BG, fg=COLOR_BLUE
        )
        self.strategy_label.pack(side=tk.LEFT, padx=20)
        
        # 时间显示
        self.time_label = tk.Label(
            title_frame, text="00:00", font=("微软雅黑", 12, "bold"),
            bg=COLOR_HOME_BG, fg=COLOR_WHITE
        )
        self.time_label.pack(side=tk.RIGHT, padx=20)
        
        # ── 主画布（能量流图） ──
        canvas_frame = tk.Frame(self.master, bg=COLOR_HOME_BG)
        canvas_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        self.canvas = tk.Canvas(
            canvas_frame, width=600, height=400,
            bg=COLOR_HOME_BG, highlightthickness=0
        )
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # ── 右侧信息面板 ──
        info_frame = tk.Frame(
            canvas_frame, width=380, bg=COLOR_PANEL,
            highlightbackground=COLOR_HOME_BG, highlightthickness=2
        )
        info_frame.pack(side=tk.RIGHT, fill=tk.BOTH, padx=(10, 0))
        info_frame.pack_propagate(False)
        
        info_font = tkfont.Font(family="微软雅黑", size=11)
        
        # SOC信息
        tk.Label(info_frame, text="◆ 储能状态", font=("微软雅黑", 12, "bold"),
                bg=COLOR_PANEL, fg=COLOR_ACCENT).pack(anchor=tk.W, padx=10, pady=(10, 5))
        
        self.home_soc_bar = self._create_progress_bar(info_frame, "家庭电池", 0, COLOR_GREEN)
        self.ev_soc_bar = self._create_progress_bar(info_frame, "EV电动车", 0, COLOR_BLUE)
        
        # 能源数据
        tk.Label(info_frame, text="◆ 实时数据", font=("微软雅黑", 12, "bold"),
                bg=COLOR_PANEL, fg=COLOR_ACCENT).pack(anchor=tk.W, padx=10, pady=(10, 5))
        
        self.price_label = tk.Label(info_frame, text="电价: 0.00 元/kWh",
                                   font=info_font, bg=COLOR_PANEL, fg=COLOR_ORANGE)
        self.price_label.pack(anchor=tk.W, padx=10, pady=2)
        
        self.load_label = tk.Label(info_frame, text="家庭负载: 0.0 kW",
                                  font=info_font, bg=COLOR_PANEL, fg=COLOR_WHITE)
        self.load_label.pack(anchor=tk.W, padx=10, pady=2)
        
        self.pv_label = tk.Label(info_frame, text="光伏出力: 0.0 kW",
                                font=info_font, bg=COLOR_PANEL, fg=COLOR_GREEN)
        self.pv_label.pack(anchor=tk.W, padx=10, pady=2)
        
        self.grid_label = tk.Label(info_frame, text="电网交互: 0.0 kW",
                                  font=info_font, bg=COLOR_PANEL, fg=COLOR_BLUE)
        self.grid_label.pack(anchor=tk.W, padx=10, pady=2)
        
        self.cost_label = tk.Label(info_frame, text="累计成本: 0.00 元",
                                  font=info_font, bg=COLOR_PANEL, fg=COLOR_RED)
        self.cost_label.pack(anchor=tk.W, padx=10, pady=2)
        
        # LED状态
        tk.Label(info_frame, text="◆ 系统状态", font=("微软雅黑", 12, "bold"),
                bg=COLOR_PANEL, fg=COLOR_ACCENT).pack(anchor=tk.W, padx=10, pady=(10, 5))
        
        self.status_label = tk.Label(info_frame, text="⚪ 空闲状态",
                                     font=("微软雅黑", 11), bg=COLOR_PANEL, fg=COLOR_WHITE)
        self.status_label.pack(anchor=tk.W, padx=10, pady=2)
        
        # 控制按钮
        btn_frame = tk.Frame(info_frame, bg=COLOR_PANEL)
        btn_frame.pack(fill=tk.X, padx=10, pady=(15, 10))
        
        self.play_btn = tk.Button(
            btn_frame, text="▶ 播放", command=self._toggle_play,
            bg=COLOR_GREEN, fg="white", font=("微软雅黑", 10),
            relief=tk.FLAT, padx=15
        )
        self.play_btn.pack(side=tk.LEFT, padx=5)
        
        tk.Button(
            btn_frame, text="⏹ 重置", command=self._reset,
            bg=COLOR_RED, fg="white", font=("微软雅黑", 10),
            relief=tk.FLAT, padx=15
        ).pack(side=tk.LEFT, padx=5)
        
        # 速度控制
        self.speed_var = tk.DoubleVar(value=1.0)
        tk.Scale(
            btn_frame, from_=0.1, to=3.0, resolution=0.1,
            orient=tk.HORIZONTAL, variable=self.speed_var,
            label="速度", bg=COLOR_PANEL, fg=COLOR_WHITE,
            highlightthickness=0, length=120
        ).pack(side=tk.RIGHT, padx=5)
        
        # 初始绘制
        self._draw_energy_flow()
    
    def _create_progress_bar(self, parent, label, value, color):
        """创建进度条组件"""
        frame = tk.Frame(parent, bg=COLOR_PANEL)
        frame.pack(fill=tk.X, padx=10, pady=2)
        
        tk.Label(frame, text=label, font=("微软雅黑", 10),
                bg=COLOR_PANEL, fg=COLOR_WHITE, width=10, anchor=tk.W).pack(side=tk.LEFT)
        
        canvas = tk.Canvas(frame, width=180, height=18, bg="#2D3436",
                          highlightthickness=0)
        canvas.pack(side=tk.LEFT, padx=5)
        
        bar = canvas.create_rectangle(0, 0, 0, 18, fill=color, width=0)
        text = canvas.create_text(90, 9, text="0%", fill="white",
                                 font=("微软雅黑", 9))
        
        setattr(self, f"_bar_{label}", (canvas, bar, text))
        return canvas
    
    def _update_progress_bar(self, name, value, max_val=100):
        """更新进度条"""
        attr = getattr(self, f"_bar_{name}", None)
        if attr is None:
            return
        canvas, bar, text = attr
        w = 180
        fill_w = int(w * value / max_val)
        canvas.coords(bar, 0, 0, fill_w, 18)
        canvas.itemconfig(text, text=f"{value:.0f}%")
    
    def _draw_energy_flow(self):
        """绘制能量流动示意图"""
        c = self.canvas
        c.delete("all")
        
        # ── 节点绘制 ──
        nodes = {
            "grid":    ("电网", COLOR_BLUE,  150, 80),
            "pv":      ("光伏", COLOR_GREEN, 450, 80),
            "home":    ("家庭", COLOR_ORANGE, 150, 280),
            "ev":      ("EV",   COLOR_BLUE,  450, 280),
            "battery": ("电池", COLOR_ACCENT, 300, 180),
        }
        
        self.node_items = {}
        for key, (label, color, x, y) in nodes.items():
            # 节点圆
            r = 30
            item = c.create_oval(x-r, y-r, x+r, y+r, fill=color, outline="white",
                                width=2)
            c.create_text(x, y-2, text=label, fill="white", font=("微软雅黑", 10, "bold"))
            # 数值标签
            val_item = c.create_text(x, y+20, text="", fill="white",
                                    font=("微软雅黑", 9))
            self.node_items[key] = {"oval": item, "val": val_item, "x": x, "y": y}
        
        # ── 连接线 ──
        self.flow_lines = {}
        connections = [
            ("grid", "battery", "购电"),
            ("pv", "battery", "光伏发电"),
            ("battery", "home", "供电"),
            ("battery", "ev", "充电"),
            ("ev", "home", "V2H"),
            ("grid", "home", "直供"),
        ]
        
        for src, dst, label in connections:
            if src in self.node_items and dst in self.node_items:
                x1, y1 = self.node_items[src]["x"], self.node_items[src]["y"]
                x2, y2 = self.node_items[dst]["x"], self.node_items[dst]["y"]
                line = c.create_line(x1, y1, x2, y2, fill=COLOR_PANEL,
                                    width=3, arrow=tk.LAST, arrowshape=(8, 10, 5))
                txt = c.create_text((x1+x2)//2, (y1+y2)//2 - 10,
                                   text="", fill=COLOR_PANEL, font=("微软雅黑", 8))
                self.flow_lines[(src, dst)] = {"line": line, "txt": txt}
    
    def _update_energy_flow(self):
        """更新能量流动展示"""
        data = self.data
        
        # 更新节点数值
        for key, items in self.node_items.items():
            val = items["val"]
            if key == "grid":
                c = self.data.get("grid_import", 0)
                self.canvas.itemconfig(val, text=f"{c:.1f}kW")
            elif key == "pv":
                self.canvas.itemconfig(val, text=f"{data['pv']:.1f}kW")
            elif key == "home":
                self.canvas.itemconfig(val, text=f"{data['load']:.1f}kW")
            elif key == "ev":
                self.canvas.itemconfig(val, text=f"SOC:{data['ev_soc']:.0f}%")
            elif key == "battery":
                self.canvas.itemconfig(val, text=f"SOC:{data['home_soc']:.0f}%")
        
        # 更新连接线颜色（根据能量流方向）
        flow_color = COLOR_GREEN if data["pv"] > 1.0 else \
                     COLOR_ORANGE if data["load"] > data["pv"] else \
                     COLOR_BLUE
        flow_width = 2 + int(min(abs(data["pv"] - data["load"]), 5))
        
        for (src, dst), items in self.flow_lines.items():
            line_active = False
            # 简单的能量流逻辑
            if src == "pv" and data["pv"] > 0.5:
                line_active = True
            elif src == "grid" and data.get("grid_import", 0) > 0.5:
                line_active = True
            elif src == "battery" and data["load"] > data["pv"]:
                line_active = True
            elif src == "ev" and data["load"] > data["pv"] + 1:
                line_active = True
            
            if line_active:
                self.canvas.itemconfig(items["line"], fill=flow_color, width=flow_width)
                self.canvas.itemconfig(items["txt"], text=flow_color)
            else:
                self.canvas.itemconfig(items["line"], fill=COLOR_PANEL, width=1)
                self.canvas.itemconfig(items["txt"], text="")
    
    def update_data(self, new_data: dict):
        """更新显示数据"""
        self.data.update(new_data)
        d = self.data
        
        # 更新标签
        scene_names = {"A_weekday_commute": "工作日通勤", "B_weekend_home": "周末居家"}
        strategy_names = {
            "baseline_single_node": "基线策略", "collaborative_dp": "协同DP",
            "uncertainty_aware_dp": "不确定感知", "baseline": "基线策略",
            "collaborative": "协同DP", "uncertainty_aware": "不确定感知"
        }
        self.scenario_label.config(text=f"场景: {scene_names.get(d['scenario'], d['scenario'])}")
        self.strategy_label.config(text=f"策略: {strategy_names.get(d['strategy'], d['strategy'])}")
        self.time_label.config(text=f"{d['hour']:02d}:00")
        
        # 更新SOC
        self._update_progress_bar("家庭电池", d["home_soc"])
        self._update_progress_bar("EV电动车", d["ev_soc"])
        
        # 更新数据标签
        self.price_label.config(text=f"电价: {d['price']:.2f} 元/kWh")
        self.load_label.config(text=f"家庭负载: {d['load']:.1f} kW")
        self.pv_label.config(text=f"光伏出力: {d['pv']:.1f} kW")
        self.grid_label.config(text=f"电网交互: {d.get('grid_import', 0):.1f} kW")
        self.cost_label.config(text=f"累计成本: {d.get('total_cost', 0):.2f} 元")
        
        # 更新状态
        status_colors = {
            "green": COLOR_GREEN, "blue": COLOR_BLUE,
            "orange": COLOR_ORANGE, "red": COLOR_RED, "white": COLOR_WHITE
        }
        status_icons = {
            "green": "🟢", "blue": "🔵", "orange": "🟠", "red": "🔴", "white": "⚪"
        }
        color = d.get("led_color", "white")
        semantic = d.get("semantic", "空闲")
        self.status_label.config(
            text=f"{status_icons.get(color, '⚪')} {semantic}",
            fg=status_colors.get(color, COLOR_WHITE)
        )
        
        # 更新能量流图
        self._update_energy_flow()
    
    def _load_csv(self, csv_path: Path):
        """加载CSV时序数据"""
        try:
            with csv_path.open("r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                self.csv_rows = list(reader)
            print(f"已加载 {len(self.csv_rows)} 行数据")
        except Exception as e:
            print(f"CSV加载失败: {e}")
    
    def _toggle_play(self):
        """切换播放/暂停"""
        if not self.csv_rows:
            print("没有可播放的数据")
            return
        
        self.playing = not self.playing
        self.play_btn.config(text="⏸ 暂停" if self.playing else "▶ 播放")
        
        if self.playing:
            self.csv_index = 0
            self._play_next()
    
    def _play_next(self):
        """播放下一帧"""
        if not self.playing or self.csv_index >= len(self.csv_rows):
            self.playing = False
            self.play_btn.config(text="▶ 播放")
            return
        
        row = self.csv_rows[self.csv_index]
        
        # 提取数据
        preheat_raw = row.get("preheat_signal", "false")
        preheat_signal = str(preheat_raw).strip().lower() in {"1", "true", "yes"}

        semantic = row.get("semantic", "idle")
        if preheat_signal:
            semantic = "智能预热中"

        data = {
            "scenario": row.get("scenario_id", ""),
            "strategy": row.get("strategy", ""),
            "hour": int(float(row.get("hour", 0))),
            "price": float(row.get("price", 0)),
            "load": float(row.get("load", 0)),
            "pv": float(row.get("pv", 0)),
            "home_soc": float(row.get("soc_home", 0)) * 100,
            "ev_soc": float(row.get("soc_ev", 0)) * 100,
            "grid_import": float(row.get("grid_import", 0)),
            "total_cost": float(row.get("step_cost", 0)),
            "led_color": row.get("led_color", "white"),
            "semantic": semantic,
        }
        
        self.update_data(data)
        self.csv_index += 1
        
        # 调度下一帧
        speed = self.speed_var.get()
        delay = int(speed * 1000)  # 毫秒
        self.animation_id = self.master.after(delay, self._play_next)
    
    def _reset(self):
        """重置显示"""
        self.playing = False
        self.play_btn.config(text="▶ 播放")
        self.csv_index = 0
        if self.animation_id:
            self.master.after_cancel(self.animation_id)
        
        # 重置数据
        self.update_data({
            "hour": 0, "price": 0, "load": 0, "pv": 0,
            "home_soc": 50, "ev_soc": 50,
            "grid_import": 0, "total_cost": 0,
            "led_color": "white", "semantic": "系统就绪"
        })
    
    def update_from_serial(self, cmd: str):
        """从串口接收更新"""
        if cmd.startswith("@HOUR:"):
            params = cmd[6:].split(",")
            if len(params) >= 6:
                self.update_data({
                    "hour": int(params[0]),
                    "price": float(params[1]),
                    "load": float(params[2]),
                    "pv": float(params[3]),
                    "home_soc": float(params[4]),
                    "ev_soc": float(params[5]),
                })
        elif cmd.startswith("@SCENE:"):
            self.update_data({"scenario": cmd[7:]})
        elif cmd.startswith("@STRATEGY:"):
            self.update_data({"strategy": cmd[10:]})
        elif cmd.startswith("@LED:"):
            parts = cmd[5:].split(",")
            if len(parts) >= 1:
                self.update_data({"led_color": parts[0]})
                if len(parts) >= 2:
                    self.update_data({"semantic": parts[1]})


def main():
    parser = argparse.ArgumentParser(description="能量流动可视化GUI")
    parser.add_argument("--csv", type=str, help="CSV文件路径（可选）")
    parser.add_argument("--port", type=str, help="串口（可选，连接实训箱）")
    args = parser.parse_args()
    
    if not TK_AVAILABLE:
        print("tkinter不可用，无法启动GUI")
        return
    
    root = tk.Tk()
    csv_path = Path(args.csv) if args.csv else None
    app = EnergyFlowGUI(root, csv_path)
    
    # 如果没有CSV也没有串口，显示空界面
    if not csv_path and not args.port:
        app.update_data({
            "scenario": "A_weekday_commute",
            "strategy": "collaborative_dp",
            "hour": 8, "price": 1.10, "load": 2.2, "pv": 0.8,
            "home_soc": 65, "ev_soc": 42,
            "grid_import": 1.5, "total_cost": 12.5,
            "led_color": "orange", "semantic": "电池放电支撑负载"
        })
    
    root.mainloop()


if __name__ == "__main__":
    main()

"""Low-cost voice HMI demo for integrated gateway.

This file provides a XiaoAi-style command parser with text fallback.
It can be used in demo without actual smart speaker integration.
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path


@dataclass
class GatewayRuntimeState:
    strategy: str = "协同-平衡"
    scenario: str = "A_weekday_commute"
    soc_home: float = 0.52
    soc_ev: float = 0.63
    peak_price: bool = False


def parse_intent(text: str) -> tuple[str, str]:
    t = text.strip().replace("，", "").replace("。", "")

    if "经济" in t:
        return "switch_strategy", "经济优先"
    if "舒适" in t:
        return "switch_strategy", "舒适优先"
    if "低碳" in t:
        return "switch_strategy", "低碳优先"

    if "工作日" in t or "通勤" in t:
        return "switch_scenario", "A_weekday_commute"
    if "周末" in t or "居家" in t:
        return "switch_scenario", "B_weekend_home"

    if "家庭电池" in t or "家电池" in t:
        return "query", "soc_home"
    if "电动车" in t or "EV" in t or "车辆" in t:
        return "query", "soc_ev"
    if "电价" in t or "高峰" in t:
        return "query", "price_status"

    return "unknown", "unknown"


def handle_command(state: GatewayRuntimeState, text: str) -> str:
    intent, slot = parse_intent(text)

    if intent == "switch_strategy":
        state.strategy = slot
        return f"已切换策略为{slot}"

    if intent == "switch_scenario":
        state.scenario = slot
        return f"已切换场景为{slot}"

    if intent == "query":
        if slot == "soc_home":
            return f"当前家庭电池SOC为{state.soc_home * 100:.1f}%"
        if slot == "soc_ev":
            return f"当前电动车SOC为{state.soc_ev * 100:.1f}%"
        if slot == "price_status":
            return "当前处于高峰电价时段" if state.peak_price else "当前不在高峰电价时段"

    return "未识别指令，请重试"


def run_demo(commands: list[str], out_csv: Path) -> None:
    state = GatewayRuntimeState()
    rows: list[dict] = []

    for idx, cmd in enumerate(commands, start=1):
        reply = handle_command(state, cmd)
        rows.append(
            {
                "turn": idx,
                "input": cmd,
                "reply": reply,
                "strategy": state.strategy,
                "scenario": state.scenario,
                "soc_home": round(state.soc_home, 4),
                "soc_ev": round(state.soc_ev, 4),
            }
        )
        print(f"[USER] {cmd}")
        print(f"[SYS ] {reply}")

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"DEMO_LOG -> {out_csv}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Voice HMI demo with XiaoAi-style commands")
    parser.add_argument(
        "--commands",
        nargs="*",
        default=[
            "小爱同学 切换到经济优先",
            "小爱同学 当前家庭电池电量多少",
            "小爱同学 启动周末居家场景",
            "小爱同学 当前电动车电量多少",
        ],
    )
    parser.add_argument(
        "--out",
        default=str(Path(__file__).resolve().parent.parent / "results" / "voice_hmi_demo_log.csv"),
    )

    args = parser.parse_args()
    run_demo(args.commands, Path(args.out))

"""Map timeseries energy flow to sandbox-friendly visual states."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path


def decide_led_state(row: dict) -> tuple[str, str]:
    p_home = float(row["p_home"])
    p_ev = float(row["p_ev"])
    pv = float(row["pv"])
    load = float(row["load"])
    grid_import = float(row["grid_import"])
    unmet = float(row["unmet_load"])

    if unmet > 0:
        return "red", "load_not_met_alarm"

    if pv >= load and (p_home < 0 or p_ev < 0):
        return "green", "pv_charging_storage_or_ev"

    if p_ev > 0 or p_home > 0:
        return "orange", "storage_or_ev_supporting_home"

    if grid_import > 0.5:
        return "blue", "grid_supply_main"

    return "white", "balanced_idle"


def main(in_csv: Path, out_csv: Path, strategy: str) -> None:
    rows_out: list[dict] = []

    with in_csv.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row["strategy"] != strategy:
                continue
            color, semantic = decide_led_state(row)
            rows_out.append(
                {
                    "scenario_id": row["scenario_id"],
                    "hour": row["hour"],
                    "strategy": row["strategy"],
                    "led_color": color,
                    "semantic": semantic,
                    "soc_home": row["soc_home"],
                    "soc_ev": row["soc_ev"],
                }
            )

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows_out[0].keys()))
        writer.writeheader()
        writer.writerows(rows_out)

    print(f"SANDBOX_TIMELINE -> {out_csv}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate sandbox LED timeline from experiment timeseries")
    parser.add_argument(
        "--in",
        dest="in_csv",
        default=str(Path(__file__).resolve().parent.parent / "results" / "experiment_timeseries.csv"),
    )
    parser.add_argument(
        "--out",
        dest="out_csv",
        default=str(Path(__file__).resolve().parent.parent / "results" / "sandbox_led_timeline.csv"),
    )
    parser.add_argument("--strategy", default="collaborative_dp")

    args = parser.parse_args()
    main(Path(args.in_csv), Path(args.out_csv), args.strategy)

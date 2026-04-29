"""Run DP experiments using cleaned UCI timeseries.

Outputs:
- data/timeseries.csv
- results/experiment_timeseries.csv
- results/experiment_summary.csv
"""

from __future__ import annotations

import csv
from pathlib import Path

from src.metrics import summarize_timeseries
from src.scheduler import SystemParams, run_baseline_policy, run_collaborative_dp
from src.uci_pipeline import build_uci_hourly_timeseries, build_dp_data_from_timeseries


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    fieldnames = list({k for row in rows for k in row})
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _attach_semantic(rows: list[dict], ts) -> list[dict]:
    ts_map = {int(r["hour"]): r for _, r in ts.iterrows()}
    for r in rows:
        meta = ts_map.get(int(r["hour"]), {})
        r["preheat_signal"] = bool(meta.get("preheat_signal", False))
        r["preheat_kw"] = float(meta.get("preheat_kw", 0.0))
        r["semantic"] = str(meta.get("semantic", "空闲"))
        r["led_color"] = str(meta.get("led_color", "white"))
        r["flex_weight"] = float(meta.get("flex_weight", 1.0))
        r["baseload_kw"] = float(meta.get("baseload_kw", 0.0))
        r["flex_kw"] = float(meta.get("flex_kw", 0.0))
    return rows


def main() -> None:
    base_dir = Path(__file__).resolve().parent.parent
    repo_root = base_dir.parent.parent

    household_cleaned = repo_root / "data" / "cleaned" / "household_power_consumption_cleaned.csv"
    energy_cleaned = repo_root / "data" / "cleaned" / "energydata_complete_cleaned.csv"

    # Build hourly timeseries from UCI
    bundle = build_uci_hourly_timeseries(household_cleaned, energy_cleaned)
    data_dir = base_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    timeseries_path = data_dir / "timeseries.csv"
    bundle.timeseries.to_csv(timeseries_path, index=False)

    # Scenario 1: traditional (no preheat)
    data_trad, ts_trad = build_dp_data_from_timeseries(
        bundle.timeseries, scenario_id="UCI_traditional", preheat_mode=False
    )

    # Scenario 2: preheat (smart preheat with PV)
    data_preheat, ts_preheat = build_dp_data_from_timeseries(
        bundle.timeseries, scenario_id="UCI_preheat", preheat_mode=True
    )

    params = SystemParams()

    trad_rows, trad_ms = run_baseline_policy(data_trad, params)
    preheat_rows, preheat_ms = run_collaborative_dp(data_preheat, params)

    for r in trad_rows:
        r["strategy"] = "traditional"
    for r in preheat_rows:
        r["strategy"] = "preheat_dp"

    trad_rows = _attach_semantic(trad_rows, ts_trad)
    preheat_rows = _attach_semantic(preheat_rows, ts_preheat)

    all_timeseries = trad_rows + preheat_rows
    all_summary = [
        summarize_timeseries(trad_rows, trad_ms),
        summarize_timeseries(preheat_rows, preheat_ms),
    ]

    # Calculate saving vs traditional
    if all_summary and len(all_summary) == 2:
        ref = all_summary[0]["total_cost_cny"]
        tgt = all_summary[1]["total_cost_cny"]
        saving = 0.0 if ref <= 1e-9 else round((ref - tgt) / ref * 100.0, 2)
        all_summary[1]["cost_saving_pct_vs_traditional"] = saving
        all_summary[0]["cost_saving_pct_vs_traditional"] = 0.0

    result_dir = base_dir / "results"
    result_dir.mkdir(parents=True, exist_ok=True)
    ts_path = result_dir / "experiment_timeseries.csv"
    sm_path = result_dir / "experiment_summary.csv"

    _write_csv(ts_path, all_timeseries)
    _write_csv(sm_path, all_summary)

    print("DONE")
    print(timeseries_path)
    print(ts_path)
    print(sm_path)


if __name__ == "__main__":
    main()

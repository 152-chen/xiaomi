"""Run baseline vs collaborative experiments for all scenarios.

Outputs:
- ../results/experiment_timeseries.csv
- ../results/experiment_summary.csv
- ../results/experiment_report_auto.md
"""

from __future__ import annotations

import csv
from pathlib import Path

from src.metrics import summarize_timeseries
from src.scenarios import list_scenarios
from src.scheduler import (
    SystemParams,
    create_default_predictors,
    run_baseline_policy,
    run_collaborative_dp,
    run_uncertainty_aware_dp,
)


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    # Collect all field names across all rows (some strategies have extra MC fields)
    fieldnames = list({k for row in rows for k in row})
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    base_dir = Path(__file__).resolve().parent.parent
    result_dir = base_dir / "results"
    result_dir.mkdir(parents=True, exist_ok=True)

    params = SystemParams()
    predictors = create_default_predictors()

    all_timeseries: list[dict] = []
    all_summary: list[dict] = []

    for data in list_scenarios():
        baseline_rows, baseline_ms = run_baseline_policy(data, params)
        collab_rows, collab_ms = run_collaborative_dp(data, params)
        load_pred, pv_pred, ev_pred = predictors
        uncert_rows, uncert_ms = run_uncertainty_aware_dp(
            data, params,
            load_predictor=load_pred,
            pv_predictor=pv_pred,
            ev_behavior_predictor=ev_pred,
        )

        all_timeseries.extend(baseline_rows)
        all_timeseries.extend(collab_rows)
        all_timeseries.extend(uncert_rows)

        b = summarize_timeseries(baseline_rows, baseline_ms)
        c = summarize_timeseries(collab_rows, collab_ms)
        u = summarize_timeseries(uncert_rows, uncert_ms)

        # --- 相对基线的改善 ---
        def _calc_saving(ref_cost: float, my_cost: float) -> float:
            if ref_cost > 1e-9:
                return round((ref_cost - my_cost) / ref_cost * 100.0, 2)
            return 0.0

        def _calc_eff_gain(ref_eff: float, my_eff: float) -> float:
            return round((my_eff - ref_eff) * 100.0, 2)

        c["cost_saving_pct_vs_baseline"] = _calc_saving(b["total_cost_cny"], c["total_cost_cny"])
        b["cost_saving_pct_vs_baseline"] = 0.0
        u["cost_saving_pct_vs_baseline"] = _calc_saving(b["total_cost_cny"], u["total_cost_cny"])

        u["cost_saving_pct_vs_collaborative"] = _calc_saving(c["total_cost_cny"], u["total_cost_cny"])

        c["efficiency_gain_pct_point_vs_baseline"] = _calc_eff_gain(b["energy_conversion_efficiency"], c["energy_conversion_efficiency"])
        b["efficiency_gain_pct_point_vs_baseline"] = 0.0
        u["efficiency_gain_pct_point_vs_baseline"] = _calc_eff_gain(b["energy_conversion_efficiency"], u["energy_conversion_efficiency"])

        c["coordinated_efficiency_gain_pct_point_vs_baseline"] = _calc_eff_gain(b["coordinated_energy_efficiency"], c["coordinated_energy_efficiency"])
        b["coordinated_efficiency_gain_pct_point_vs_baseline"] = 0.0
        u["coordinated_efficiency_gain_pct_point_vs_baseline"] = _calc_eff_gain(b["coordinated_energy_efficiency"], u["coordinated_energy_efficiency"])

        all_summary.extend([b, c, u])

    # Keep a stable output order
    all_summary.sort(key=lambda x: (x["scenario_id"], x["strategy"]))
    all_timeseries.sort(key=lambda x: (x["scenario_id"], x["strategy"], x["hour"]))

    ts_path = result_dir / "experiment_timeseries.csv"
    sm_path = result_dir / "experiment_summary.csv"
    report_path = result_dir / "experiment_report_auto.md"

    _write_csv(ts_path, all_timeseries)
    _write_csv(sm_path, all_summary)

    lines = [
        "# 自动实验报告",
        "",
        "## 结论摘要",
    ]
    for scenario_id in sorted({x["scenario_id"] for x in all_summary}):
        b = next(x for x in all_summary if x["scenario_id"] == scenario_id and x["strategy"] == "baseline_single_node")
        c = next(x for x in all_summary if x["scenario_id"] == scenario_id and x["strategy"] == "collaborative_dp")
        u = next(x for x in all_summary if x["scenario_id"] == scenario_id and x["strategy"] == "uncertainty_aware_dp")
        lines.append(
            f"- {scenario_id}: 基线成本 {b['total_cost_cny']} CNY, 协同 {c['total_cost_cny']} CNY, "
            f"不确定性感知 {u['total_cost_cny']} CNY | 协同节能 {c['cost_saving_pct_vs_baseline']}%, "
            f"不确定性感知节能 {u['cost_saving_pct_vs_baseline']}% | "
            f"不确定性感知 vs 协同额外节能 {u['cost_saving_pct_vs_collaborative']}%"
        )

    lines.extend(
        [
            "",
            "## 输出文件",
            f"- {ts_path.name}",
            f"- {sm_path.name}",
        ]
    )

    report_path.write_text("\n".join(lines), encoding="utf-8")

    print("DONE")
    print(ts_path)
    print(sm_path)
    print(report_path)


if __name__ == "__main__":
    main()

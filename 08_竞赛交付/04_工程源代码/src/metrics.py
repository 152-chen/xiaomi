"""KPI computation utilities."""

from __future__ import annotations


def summarize_timeseries(rows: list[dict], response_time_ms: float) -> dict:
    strategy = rows[0]["strategy"]
    scenario_id = rows[0]["scenario_id"]

    total_cost = sum(r["step_cost"] for r in rows)
    total_import = sum(r["grid_import"] for r in rows)
    total_export = sum(r["grid_export"] for r in rows)
    total_unmet = sum(r["unmet_load"] for r in rows)
    total_load = sum(r["load"] for r in rows)

    storage_throughput = sum(abs(r["p_home"]) + abs(r["p_ev"]) for r in rows)
    storage_loss = sum(r["storage_loss_kwh"] for r in rows)

    # Conversion efficiency of storage path.
    if storage_throughput > 1e-9:
        conversion_eff = 1.0 - storage_loss / storage_throughput
    else:
        conversion_eff = 1.0

    # Control precision from residual power balance error.
    max_load = max(r["load"] for r in rows)
    mean_balance_err = sum(abs(r["power_balance_error"]) for r in rows) / len(rows)
    control_precision = max(0.0, 1.0 - mean_balance_err / max(max_load, 1e-9))

    # Strategy-level energy efficiency for competition comparison.
    # Higher value means lower net dependence on grid energy.
    net_grid_kwh = max(0.0, total_import - total_export)
    grid_dependency = net_grid_kwh / max(total_load, 1e-9)
    coordinated_energy_efficiency = max(0.0, 1.0 - grid_dependency)

    return {
        "scenario_id": scenario_id,
        "strategy": strategy,
        "total_cost_cny": round(total_cost, 4),
        "grid_import_kwh": round(total_import, 4),
        "grid_export_kwh": round(total_export, 4),
        "net_grid_kwh": round(net_grid_kwh, 4),
        "grid_dependency_ratio": round(grid_dependency, 4),
        "coordinated_energy_efficiency": round(coordinated_energy_efficiency, 4),
        "unmet_load_kwh": round(total_unmet, 4),
        "load_total_kwh": round(total_load, 4),
        "energy_conversion_efficiency": round(conversion_eff, 4),
        "scheduler_response_ms": round(response_time_ms, 3),
        "power_control_precision": round(control_precision, 4),
    }

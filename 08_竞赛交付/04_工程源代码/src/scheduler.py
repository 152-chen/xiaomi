"""Scheduling policies: baseline rule, collaborative DP, and uncertainty-aware scheduling.

References:
  - 04_预测学习算法集成设计方案.md §6 (predictor integration)
  - Uncertain-aware scheduling: runs Monte Carlo samples within predictor confidence bounds
    to produce robust schedules under renewable & load uncertainty.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from typing import Optional
import warnings

import numpy as np

# ---------------------------------------------------------------------------
# Predictor integration (04_预测学习算法集成设计方案.md §6)
# ---------------------------------------------------------------------------
try:
    from predictors.load_predictor import LoadPredictor
    from predictors.pv_predictor import PVPredictor
    from predictors.ev_behavior_predictor import EVBehaviorPredictor

    _PREDICTORS_AVAILABLE = True
except ImportError:
    _PREDICTORS_AVAILABLE = False
    warnings.warn(
        "predictors package not found — uncertainty-aware scheduler "
        "will use fallback perturbation (±15% load, ±20% PV)."
    )


def create_default_predictors(
    use_real: bool = False,
    model_dir: str | None = None,
) -> tuple:
    """Create default predictor instances for use with uncertainty-aware DP.

    Args:
        use_real: If True and predictors package is available, return
                  real predictor instances (trained/dummy).
                  If False or package unavailable, return (None, None, None)
                  so that run_uncertainty_aware_dp uses fallback sampling.
        model_dir: Directory containing trained model weight files.
                   If None, defaults to ``src/models/`` relative to this file.

    Returns:
        (load_predictor, pv_predictor, ev_behavior_predictor) — either real
        instances or (None, None, None).
    """
    if not use_real or not _PREDICTORS_AVAILABLE:
        return None, None, None

    if model_dir is None:
        model_dir = str(Path(__file__).resolve().parent / "models")

    load_path = Path(model_dir) / "load_predictor.h5"
    pv_path = Path(model_dir) / "pv_predictor.h5"
    ev_path = Path(model_dir) / "ev_behavior_predictor.h5"

    load_pred = LoadPredictor(
        model_path=str(load_path) if load_path.exists() else None,
        use_pretrained=load_path.exists(),
    )
    pv_pred = PVPredictor(
        model_path=str(pv_path) if pv_path.exists() else None,
        use_pretrained=pv_path.exists(),
    )
    ev_pred = EVBehaviorPredictor(
        model_path=str(ev_path) if ev_path.exists() else None,
        use_pretrained=ev_path.exists(),
    )
    return load_pred, pv_pred, ev_pred


@dataclass
class SystemParams:
    dt_h: float = 1.0
    home_capacity_kwh: float = 10.0
    ev_capacity_kwh: float = 50.0
    home_soc_min: float = 0.10
    home_soc_max: float = 0.95
    ev_soc_min: float = 0.10
    ev_soc_max: float = 0.95
    home_power_max_kw: float = 2.0
    ev_power_max_kw: float = 3.0
    home_eta_charge: float = 0.95
    home_eta_discharge: float = 0.95
    ev_eta_charge: float = 0.94
    ev_eta_discharge: float = 0.94
    feed_in_price: float = 0.25
    grid_import_limit_kw: float = 8.0
    battery_deg_cost_home: float = 0.01
    battery_deg_cost_ev: float = 0.008
    penalty_unmet: float = 10.0
    penalty_departure: float = 35.0
    penalty_home_reserve: float = 1.5
    home_reserve_soc_peak: float = 0.25
    peak_price_threshold: float = 1.0
    soc_step: float = 0.02


def _clamp(x: float, low: float, high: float) -> float:
    return max(low, min(high, x))


def _make_levels(low: float, high: float, step: float) -> list[float]:
    n = int(round((high - low) / step))
    return [round(low + i * step, 6) for i in range(n + 1)]


def _nearest_idx(levels: list[float], value: float) -> int:
    step = levels[1] - levels[0]
    idx = int(round((value - levels[0]) / step))
    return max(0, min(len(levels) - 1, idx))


def _soc_transition(
    soc: float,
    power_kw: float,
    cap_kwh: float,
    eta_ch: float,
    eta_dis: float,
    dt_h: float,
) -> tuple[float, float]:
    """Return next SOC and conversion loss in kWh."""
    if power_kw >= 0.0:
        # discharge: deliver power_kw to load, battery spends more due to efficiency
        e_out = power_kw * dt_h
        delta_soc = e_out / (cap_kwh * eta_dis)
        loss = e_out * (1.0 / eta_dis - 1.0)
        return soc - delta_soc, loss

    # charge: store less than incoming due to charge efficiency
    e_in = -power_kw * dt_h
    delta_soc = (e_in * eta_ch) / cap_kwh
    loss = e_in * (1.0 - eta_ch)
    return soc + delta_soc, loss


def _step(
    t: int,
    soc_home: float,
    soc_ev: float,
    p_home: float,
    p_ev: float,
    data: dict,
    params: SystemParams,
) -> dict | None:
    """One simulation step; return None when action is infeasible."""
    load = data["load"][t]
    pv = data["pv"][t]
    price = data["price"][t]
    ev_available = data["ev_available"][t]

    if abs(p_home) > params.home_power_max_kw + 1e-9:
        return None
    if abs(p_ev) > params.ev_power_max_kw + 1e-9:
        return None
    if ev_available == 0 and abs(p_ev) > 1e-9:
        return None

    next_home, loss_home = _soc_transition(
        soc=soc_home,
        power_kw=p_home,
        cap_kwh=params.home_capacity_kwh,
        eta_ch=params.home_eta_charge,
        eta_dis=params.home_eta_discharge,
        dt_h=params.dt_h,
    )
    next_ev, loss_ev = _soc_transition(
        soc=soc_ev,
        power_kw=p_ev,
        cap_kwh=params.ev_capacity_kwh,
        eta_ch=params.ev_eta_charge,
        eta_dis=params.ev_eta_discharge,
        dt_h=params.dt_h,
    )

    if not (params.home_soc_min <= next_home <= params.home_soc_max):
        return None
    if not (params.ev_soc_min <= next_ev <= params.ev_soc_max):
        return None

    # Positive means we need import from grid.
    net_grid = load - pv - p_home - p_ev
    grid_import_raw = max(0.0, net_grid)
    grid_export = max(0.0, -net_grid)

    unmet = max(0.0, grid_import_raw - params.grid_import_limit_kw)
    grid_import = min(grid_import_raw, params.grid_import_limit_kw)

    # Cost model
    step_cost = (
        grid_import * price
        - grid_export * params.feed_in_price
        + abs(p_home) * params.battery_deg_cost_home
        + abs(p_ev) * params.battery_deg_cost_ev
        + unmet * params.penalty_unmet
    )

    # Departure constraint penalty is checked at the end of the hour before departure.
    depart_hour = data.get("ev_departure_hour", 24)
    target_soc = data.get("ev_target_soc_at_departure", params.ev_soc_min)
    if t == max(0, depart_hour - 1) and next_ev < target_soc:
        step_cost += (target_soc - next_ev) * params.penalty_departure

    # Reserve penalty during peak period to improve robustness.
    if price >= params.peak_price_threshold and next_home < params.home_reserve_soc_peak:
        step_cost += (params.home_reserve_soc_peak - next_home) * params.penalty_home_reserve

    return {
        "soc_home_next": next_home,
        "soc_ev_next": next_ev,
        "grid_import": grid_import,
        "grid_export": grid_export,
        "unmet": unmet,
        "step_cost": step_cost,
        "storage_loss_kwh": loss_home + loss_ev,
        "power_balance_error": unmet,
    }


def run_baseline_policy(data: dict, params: SystemParams) -> tuple[list[dict], float]:
    """Single-node style baseline policy (no V2H collaboration)."""
    t0 = perf_counter()

    soc_home = data["home_soc_init"]
    soc_ev = data["ev_soc_init"]

    rows: list[dict] = []

    for t in range(24):
        load = data["load"][t]
        pv = data["pv"][t]
        price = data["price"][t]
        ev_available = data["ev_available"][t]
        depart_target = data.get("ev_target_soc_at_departure", 0.6)

        # Baseline battery behavior: simple local threshold strategy
        p_home = 0.0
        if pv > load and soc_home < 0.90:
            p_home = -min(params.home_power_max_kw, pv - load)
        elif price >= params.peak_price_threshold and (load - pv) > 0 and soc_home > 0.20:
            p_home = min(params.home_power_max_kw, load - pv)

        # Baseline EV behavior: charge only at valley price, no discharge (no V2H)
        p_ev = 0.0
        if ev_available == 1 and price <= 0.50 and soc_ev < depart_target:
            p_ev = -params.ev_power_max_kw

        res = _step(t, soc_home, soc_ev, p_home, p_ev, data, params)
        if res is None:
            # Safety fallback if local action became infeasible due to SOC edges.
            res = _step(t, soc_home, soc_ev, 0.0, 0.0, data, params)

        soc_home = res["soc_home_next"]
        soc_ev = res["soc_ev_next"]

        rows.append(
            {
                "hour": t,
                "strategy": "baseline_single_node",
                "scenario_id": data["scenario_id"],
                "soc_home": soc_home,
                "soc_ev": soc_ev,
                "p_home": p_home,
                "p_ev": p_ev,
                "load": load,
                "pv": pv,
                "price": price,
                "grid_import": res["grid_import"],
                "grid_export": res["grid_export"],
                "unmet_load": res["unmet"],
                "step_cost": res["step_cost"],
                "storage_loss_kwh": res["storage_loss_kwh"],
                "power_balance_error": res["power_balance_error"],
            }
        )

    elapsed_ms = (perf_counter() - t0) * 1000.0
    return rows, elapsed_ms


# ---------------------------------------------------------------------------
# Uncertainty-aware scheduling (Monte Carlo robust DP)
# ---------------------------------------------------------------------------


def run_uncertainty_aware_dp(
    data: dict,
    params: SystemParams,
    load_predictor: object = None,
    pv_predictor: object = None,
    ev_behavior_predictor: object = None,
    mc_samples: int = 50,
) -> tuple[list[dict], float]:
    """Robust collaborative DP scheduling under predictor uncertainty.

    Strategy:
      1. Run deterministic DP on the nominal forecast (mean prediction).
      2. Perform Monte Carlo sampling of (load, pv, ev_availability) from
         predictor confidence intervals.
      3. Re-evaluate the obtained policy on each MC sample and compute
         cost distribution tails (mean, std, P10, P90).
      4. Return the nominal schedule with uncertainty metrics attached.

    This implements the "uncertainty-aware dispatch" described in
    04_预测学习算法集成设计方案.md §6.2, including the EV
    behavior uncertainty (§4.3: Transformer + GBDT for EV availability
    prediction) for fully robust scheduling under all three stochastic
    dimensions (load, PV, EV behavior).

    Args:
        data: Scenario data dict (same format as other schedulers).
        params: System parameters.
        load_predictor: Trained load predictor with .predict_with_uncertainty().
        pv_predictor:  Trained PV predictor with .predict_with_uncertainty().
        ev_behavior_predictor: Trained EV predictor with .predict_with_uncertainty()
                               returning ev_availability probabilities.
        mc_samples: Number of Monte Carlo samples.

    Returns:
        rows: Schedule log (same format as run_collaborative_dp).
        elapsed_ms: Wall-clock time including MC sampling.
    """
    t0 = perf_counter()

    # ---- Step 1: deterministic DP on nominal forecast --------------------
    base_rows, dp_time = run_collaborative_dp(data, params)

    # ---- Step 2: Monte Carlo evaluation of the obtained policy ----------
    mc_costs_over_time: list[list[float]] = [ [] for _ in range(24) ]
    mc_total_costs: list[float] = []
    pv_samples_all: list[list[float]] = []
    load_samples_all: list[list[float]] = []
    ev_avail_samples_all: list[list[int]] = []

    for _ in range(mc_samples):
        # --- 2a: Sample load trajectory from predictor uncertainty bounds ---
        load_sample: list[float] = []
        if load_predictor is not None and hasattr(load_predictor, "predict_with_uncertainty"):
            pred = load_predictor.predict_with_uncertainty(data, horizon=24)
            mean_arr = pred.get("values", data["load"])
            lb_arr = pred.get("lower_bound", data["load"])
            ub_arr = pred.get("upper_bound", data["load"])
            for v_mean, v_lb, v_ub in zip(mean_arr, lb_arr, ub_arr):
                sigma = (v_ub - v_lb) / 2.0 if v_ub > v_lb else v_mean * 0.1
                sample = v_mean + random.gauss(0, sigma * 0.5)
                sample = _clamp(sample, v_lb * 0.8, v_ub * 1.2)
                load_sample.append(max(0.0, sample))
        else:
            # Fallback: perturb nominal load by ±15%
            load_sample = [v * random.uniform(0.85, 1.15) for v in data["load"]]
        load_samples_all.append(load_sample)

        # --- 2b: Sample PV generation trajectory ---
        pv_sample: list[float] = []
        if pv_predictor is not None and hasattr(pv_predictor, "predict_with_uncertainty"):
            pred_pv = pv_predictor.predict_with_uncertainty(data, horizon=24)
            mean_arr = pred_pv.get("values", data["pv"])
            lb_arr = pred_pv.get("lower_bound", data["pv"])
            ub_arr = pred_pv.get("upper_bound", data["pv"])
            for v_mean, v_lb, v_ub in zip(mean_arr, lb_arr, ub_arr):
                sigma = (v_ub - v_lb) / 2.0 if v_ub > v_lb else v_mean * 0.15
                sample = max(0.0, v_mean + random.gauss(0, sigma * 0.5))
                sample = min(sample, v_ub * 1.2)
                pv_sample.append(sample)
        else:
            pv_sample = [v * random.uniform(0.80, 1.20) for v in data["pv"]]
        pv_samples_all.append(pv_sample)

        # --- 2c: Sample EV availability trajectory ---
        ev_avail_sample: list[int] = []
        if ev_behavior_predictor is not None and hasattr(ev_behavior_predictor, "predict_with_uncertainty"):
            pred_ev = ev_behavior_predictor.predict_with_uncertainty(data, horizon=24)
            # pred_ev returns dict with "availability_probs" array of shape (24,)
            probs = pred_ev.get("availability_probs", None)
            if probs is not None:
                for p_avail in probs:
                    # Bernoulli sample from predicted probability
                    ev_avail_sample.append(1 if random.random() < p_avail else 0)
            else:
                # Fallback to nominal if no probability available
                ev_avail_sample = list(data.get("ev_available", [1] * 24))
        else:
            # Fallback: perturb EV availability with ±20% probability flip
            ev_avail_nominal = data.get("ev_available", [1] * 24)
            ev_avail_sample = []
            for v in ev_avail_nominal:
                if v == 1:
                    ev_avail_sample.append(0 if random.random() < 0.10 else 1)
                else:
                    ev_avail_sample.append(1 if random.random() < 0.20 else 0)
        ev_avail_samples_all.append(ev_avail_sample)

        # --- 2d: Build perturbed scenario ---
        mc_data = dict(data)
        mc_data["load"] = load_sample
        mc_data["pv"] = pv_sample
        mc_data["ev_available"] = ev_avail_sample

        # --- 2e: Re-apply the DP policy to this MC sample ---
        soc_home = mc_data["home_soc_init"]
        soc_ev = mc_data["ev_soc_init"]
        mc_total: float = 0.0

        for t_step in range(24):
            p_home = base_rows[t_step]["p_home"]
            p_ev = base_rows[t_step]["p_ev"]
            # If EV is unavailable in this sample but DP action assumed availability,
            # force EV power to zero
            if ev_avail_sample[t_step] == 0 and abs(p_ev) > 1e-9:
                p_ev = 0.0

            res = _step(t_step, soc_home, soc_ev, p_home, p_ev, mc_data, params)
            if res is None:
                res = _step(t_step, soc_home, soc_ev, 0.0, 0.0, mc_data, params)
                if res is None:
                    mc_total += params.penalty_unmet * 5.0
                    continue

            soc_home = _clamp(res["soc_home_next"], params.home_soc_min, params.home_soc_max)
            soc_ev = _clamp(res["soc_ev_next"], params.ev_soc_min, params.ev_soc_max)
            mc_costs_over_time[t_step].append(res["step_cost"])
            mc_total += res["step_cost"]

        mc_total_costs.append(mc_total)

    # ---- Step 3: Attach uncertainty metrics to base rows -----------------
    for t_step in range(24):
        costs = mc_costs_over_time[t_step]
        if costs:
            base_rows[t_step]["mc_cost_mean"] = float(np.mean(costs))
            base_rows[t_step]["mc_cost_std"] = float(np.std(costs))
            base_rows[t_step]["mc_cost_p90"] = float(np.percentile(costs, 90))
            base_rows[t_step]["mc_cost_p10"] = float(np.percentile(costs, 10))
        else:
            base_rows[t_step]["mc_cost_mean"] = base_rows[t_step]["step_cost"]
            base_rows[t_step]["mc_cost_std"] = 0.0
            base_rows[t_step]["mc_cost_p90"] = base_rows[t_step]["step_cost"]
            base_rows[t_step]["mc_cost_p10"] = base_rows[t_step]["step_cost"]

    # Global uncertainty metric
    if mc_total_costs:
        base_rows[0]["mc_total_cost_mean"] = float(np.mean(mc_total_costs))
        base_rows[0]["mc_total_cost_std"] = float(np.std(mc_total_costs))
        base_rows[0]["mc_total_cost_p90"] = float(np.percentile(mc_total_costs, 90))
        base_rows[0]["mc_total_cost_p10"] = float(np.percentile(mc_total_costs, 10))
        base_rows[0]["mc_samples"] = mc_samples
    else:
        base_rows[0]["mc_total_cost_mean"] = base_rows[-1]["step_cost"]
        base_rows[0]["mc_total_cost_std"] = 0.0
        base_rows[0]["mc_samples"] = mc_samples

    # Tag the strategy
    for row in base_rows:
        row["strategy"] = "uncertainty_aware_dp"

    elapsed_ms = (perf_counter() - t0) * 1000.0
    return base_rows, elapsed_ms


def run_collaborative_dp(data: dict, params: SystemParams) -> tuple[list[dict], float]:
    """Collaborative scheduler using dynamic programming on discretized SOC states."""
    t0 = perf_counter()

    home_levels = _make_levels(params.home_soc_min, params.home_soc_max, params.soc_step)
    ev_levels = _make_levels(params.ev_soc_min, params.ev_soc_max, params.soc_step)

    home_actions = [-2.0, -1.0, 0.0, 1.0, 2.0]
    ev_actions = [-3.0, -2.0, -1.0, 0.0, 1.0, 2.0, 3.0]

    n_h = len(home_levels)
    n_e = len(ev_levels)
    horizon = 24

    value_next = [[0.0 for _ in range(n_e)] for _ in range(n_h)]
    policy = [
        [[(0.0, 0.0) for _ in range(n_e)] for _ in range(n_h)]
        for _ in range(horizon)
    ]

    inf = 1e18

    for t in range(horizon - 1, -1, -1):
        value_curr = [[inf for _ in range(n_e)] for _ in range(n_h)]

        for i, soc_h in enumerate(home_levels):
            for j, soc_e in enumerate(ev_levels):
                best_cost = inf
                best_action = (0.0, 0.0)

                for p_home in home_actions:
                    for p_ev in ev_actions:
                        res = _step(t, soc_h, soc_e, p_home, p_ev, data, params)
                        if res is None:
                            continue

                        ni = _nearest_idx(home_levels, res["soc_home_next"])
                        nj = _nearest_idx(ev_levels, res["soc_ev_next"])
                        candidate = res["step_cost"] + value_next[ni][nj]

                        if candidate < best_cost:
                            best_cost = candidate
                            best_action = (p_home, p_ev)

                value_curr[i][j] = best_cost
                policy[t][i][j] = best_action

        value_next = value_curr

    # Forward rollout with the optimized policy
    soc_home = data["home_soc_init"]
    soc_ev = data["ev_soc_init"]
    rows: list[dict] = []

    for t in range(horizon):
        i = _nearest_idx(home_levels, soc_home)
        j = _nearest_idx(ev_levels, soc_ev)
        p_home, p_ev = policy[t][i][j]

        res = _step(t, soc_home, soc_ev, p_home, p_ev, data, params)
        if res is None:
            # Robust fallback in case of numerical edge.
            p_home, p_ev = 0.0, 0.0
            res = _step(t, soc_home, soc_ev, p_home, p_ev, data, params)

        soc_home = _clamp(res["soc_home_next"], params.home_soc_min, params.home_soc_max)
        soc_ev = _clamp(res["soc_ev_next"], params.ev_soc_min, params.ev_soc_max)

        rows.append(
            {
                "hour": t,
                "strategy": "collaborative_dp",
                "scenario_id": data["scenario_id"],
                "soc_home": soc_home,
                "soc_ev": soc_ev,
                "p_home": p_home,
                "p_ev": p_ev,
                "load": data["load"][t],
                "pv": data["pv"][t],
                "price": data["price"][t],
                "grid_import": res["grid_import"],
                "grid_export": res["grid_export"],
                "unmet_load": res["unmet"],
                "step_cost": res["step_cost"],
                "storage_loss_kwh": res["storage_loss_kwh"],
                "power_balance_error": res["power_balance_error"],
            }
        )

    elapsed_ms = (perf_counter() - t0) * 1000.0
    return rows, elapsed_ms

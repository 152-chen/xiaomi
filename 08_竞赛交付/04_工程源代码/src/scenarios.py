"""Scenario definitions for human-vehicle-home energy coordination."""

from __future__ import annotations


def _tou_price(hour: int) -> float:
    """Simple time-of-use tariff in CNY/kWh."""
    if 0 <= hour <= 6 or hour == 23:
        return 0.45
    if 17 <= hour <= 21:
        return 1.10
    return 0.75


def build_scenario_a_weekday_commute() -> dict:
    """Weekday commute: EV leaves in morning and returns at night."""
    load = [
        1.4, 1.3, 1.2, 1.2, 1.2, 1.4, 1.9, 2.2,
        1.3, 1.1, 1.0, 1.0, 1.0, 1.1, 1.2, 1.4,
        1.8, 2.4, 2.8, 2.9, 2.6, 2.2, 1.9, 1.6,
    ]
    pv = [
        0.0, 0.0, 0.0, 0.0, 0.0, 0.1, 0.4, 0.8,
        1.3, 1.9, 2.6, 3.0, 3.2, 2.9, 2.3, 1.5,
        0.8, 0.3, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    ]

    ev_available = [1] * 8 + [0] * 11 + [1] * 5  # home at night only
    price = [_tou_price(h) for h in range(24)]

    return {
        "scenario_id": "A_weekday_commute",
        "load": load,
        "pv": pv,
        "price": price,
        "ev_available": ev_available,
        "ev_departure_hour": 8,
        "ev_target_soc_at_departure": 0.70,
        "home_soc_init": 0.45,
        "ev_soc_init": 0.42,
    }


def build_scenario_b_weekend_home() -> dict:
    """Weekend stay-home: EV is available all day for V2H collaboration."""
    load = [
        1.3, 1.2, 1.2, 1.2, 1.3, 1.5, 1.8, 2.0,
        1.9, 1.8, 2.1, 2.5, 2.8, 2.6, 2.3, 2.0,
        2.2, 2.7, 3.0, 2.8, 2.4, 2.0, 1.7, 1.5,
    ]
    pv = [
        0.0, 0.0, 0.0, 0.0, 0.0, 0.1, 0.6, 1.1,
        1.8, 2.4, 3.1, 3.4, 3.5, 3.1, 2.5, 1.8,
        1.1, 0.5, 0.1, 0.0, 0.0, 0.0, 0.0, 0.0,
    ]

    ev_available = [1] * 24
    price = [_tou_price(h) for h in range(24)]

    return {
        "scenario_id": "B_weekend_home",
        "load": load,
        "pv": pv,
        "price": price,
        "ev_available": ev_available,
        "ev_departure_hour": 24,  # no departure in this day, keep a terminal target
        "ev_target_soc_at_departure": 0.60,
        "home_soc_init": 0.50,
        "ev_soc_init": 0.35,
    }


def list_scenarios() -> list[dict]:
    """Return all competition-required scenarios."""
    return [build_scenario_a_weekday_commute(), build_scenario_b_weekend_home()]

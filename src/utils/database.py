"""
behavior_db.py — 用户行为数据库
功能：记录用户每次实际用电行为及手动修改(扰动)记录
"""

import sqlite3
import os
from datetime import datetime, timedelta

DB_PATH = os.path.join(os.path.dirname(__file__), "user_behavior.db")


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """初始化数据库表结构"""
    with get_connection() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS user_behavior (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            date        TEXT NOT NULL,        -- '2025-01-01'
            weekday     INTEGER NOT NULL,     -- 0=周一 ... 6=周日
            hour        INTEGER NOT NULL,     -- 0~23
            device      TEXT NOT NULL,        -- 'AC'/'WashMachine'/'EV_charge'/'Home'
            power_kw    REAL NOT NULL,        -- 实际功率
            is_override INTEGER DEFAULT 0,   -- 0=AI预测执行, 1=用户手动修改
            created_at  TEXT DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS override_log (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            date            TEXT NOT NULL,
            hour            INTEGER NOT NULL,
            device          TEXT NOT NULL,
            original_kw     REAL,             -- AI预测值
            overridden_kw   REAL,             -- 用户改后的值
            created_at      TEXT DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS confirmed_plan (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            date        TEXT NOT NULL,        -- 执行日期
            hour        INTEGER NOT NULL,
            device      TEXT NOT NULL,
            power_kw    REAL NOT NULL,
            is_override INTEGER DEFAULT 0,
            UNIQUE(date, hour, device)
        );
        """)
    print(f"[DB] 数据库初始化完成: {DB_PATH}")


def insert_behavior(date: str, hour: int, device: str, power_kw: float, is_override: bool = False):
    """插入一条用电行为记录"""
    dt = datetime.strptime(date, "%Y-%m-%d")
    weekday = dt.weekday()
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO user_behavior (date, weekday, hour, device, power_kw, is_override) VALUES (?,?,?,?,?,?)",
            (date, weekday, hour, device, power_kw, int(is_override))
        )


def insert_override(date: str, hour: int, device: str, original_kw: float, overridden_kw: float):
    """记录一次用户手动修改(扰动)"""
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO override_log (date, hour, device, original_kw, overridden_kw) VALUES (?,?,?,?,?)",
            (date, hour, device, original_kw, overridden_kw)
        )
    insert_behavior(date, hour, device, overridden_kw, is_override=True)


def get_history_by_weekday(weekday: int, weeks: int = 4) -> list:
    """
    查询过去N周同星期的历史行为
    返回列表，每个元素是一天的 {hour: power_kw} 字典
    """
    cutoff = (datetime.now() - timedelta(weeks=weeks)).strftime("%Y-%m-%d")
    with get_connection() as conn:
        rows = conn.execute(
            """SELECT date, hour, device, power_kw, is_override
               FROM user_behavior
               WHERE weekday=? AND date>=?
               ORDER BY date ASC, hour ASC""",
            (weekday, cutoff)
        ).fetchall()

    # 按日期分组
    from collections import defaultdict
    days = defaultdict(lambda: defaultdict(float))
    for r in rows:
        days[r["date"]][r["hour"]] += r["power_kw"]  # 多设备累加

    return [dict(day_data) for day_data in days.values()]


def get_override_count(hour: int, device: str = None, recent_weeks: int = 4) -> int:
    """查询某时段最近N周被手动修改了几次"""
    cutoff = (datetime.now() - timedelta(weeks=recent_weeks)).strftime("%Y-%m-%d")
    with get_connection() as conn:
        if device:
            count = conn.execute(
                "SELECT COUNT(*) FROM override_log WHERE hour=? AND device=? AND date>=?",
                (hour, device, cutoff)
            ).fetchone()[0]
        else:
            count = conn.execute(
                "SELECT COUNT(*) FROM override_log WHERE hour=? AND date>=?",
                (hour, cutoff)
            ).fetchone()[0]
    return count


def get_last_override_value(hour: int, device: str = None) -> float:
    """获取某时段最近一次手动修改后的值"""
    with get_connection() as conn:
        if device:
            row = conn.execute(
                "SELECT overridden_kw FROM override_log WHERE hour=? AND device=? ORDER BY created_at DESC LIMIT 1",
                (hour, device)
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT SUM(overridden_kw) FROM override_log WHERE hour=? ORDER BY created_at DESC LIMIT 1",
                (hour,)
            ).fetchone()
    return row[0] if row and row[0] is not None else 0.0


def save_confirmed_plan(date: str, plan: dict, is_override: bool = False):
    """保存用户确认后的次日计划 plan={hour: power_kw}"""
    with get_connection() as conn:
        for hour, power in plan.items():
            conn.execute(
                """INSERT INTO confirmed_plan (date, hour, device, power_kw, is_override)
                   VALUES (?,?,?,?,?)
                   ON CONFLICT(date, hour, device) DO UPDATE SET power_kw=excluded.power_kw""",
                (date, hour, "total", power, int(is_override))
            )
    print(f"[DB] 已保存 {date} 的{'(修改)' if is_override else ''}确认计划")


def get_confirmed_plan(date: str) -> dict:
    """读取某天已确认的计划 返回 {hour: power_kw}"""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT hour, power_kw FROM confirmed_plan WHERE date=?", (date,)
        ).fetchall()
    return {r["hour"]: r["power_kw"] for r in rows}


def seed_demo_data():
    """生成4周模拟历史数据供演示使用"""
    import random
    print("[DB] 正在生成演示历史数据...")
    today = datetime.now()
    # 典型家庭用电曲线 (kW)
    typical_load = [0.2, 0.2, 0.2, 0.2, 0.2, 0.3, 0.8, 1.2,
                    0.5, 0.4, 0.4, 0.5, 0.8, 0.5, 0.4, 0.4,
                    0.5, 0.8, 1.5, 2.0, 1.8, 1.2, 0.8, 0.4]
    for days_ago in range(1, 29):  # 过去28天
        d = (today - timedelta(days=days_ago)).strftime("%Y-%m-%d")
        for hour in range(24):
            noise = random.uniform(-0.1, 0.1)
            power = max(0.1, typical_load[hour] + noise)
            insert_behavior(d, hour, "Home", round(power, 2), is_override=False)
    print("[DB] 演示数据生成完成（28天历史）")


if __name__ == "__main__":
    init_db()
    seed_demo_data()
    print(f"[DB] 周一历史条数: {len(get_history_by_weekday(0))}")
    print(f"[DB] 20点扰动次数: {get_override_count(20)}")

"""
demo_run.py -- Demo Script
Usage: python demo_run.py
"""

import sys
import os
import time
sys.stdout.reconfigure(encoding='utf-8')
from datetime import datetime, timedelta

# 确保能找到本目录模块
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from src.utils.database import (
    init_db, seed_demo_data, insert_override,
    get_override_count, get_connection
)
from src.models.predictor import predict_next_day, format_plan_table


def separator(title=""):
    print("\n" + "─" * 52)
    if title:
        print(f"  {title}")
        print("─" * 52)


def wait(msg="按回车继续...", auto=False):
    if auto:
        print(f"  [{msg}]")
        time.sleep(1)
    else:
        input(f"\n  ▶ {msg}")


def demo_step1_init():
    """步骤1：初始化数据库 + 生成28天演示历史数据"""
    separator("步骤 1/5  初始化数据库")
    init_db()  # 必须先建表
    # 清空旧数据（演示用）
    with get_connection() as conn:
        conn.executescript("""
            DELETE FROM user_behavior;
            DELETE FROM override_log;
            DELETE FROM confirmed_plan;
        """)
    seed_demo_data()

    with get_connection() as conn:
        count = conn.execute("SELECT COUNT(*) FROM user_behavior").fetchone()[0]
    print(f"  [OK] 数据库已就绪，共 {count} 条历史用电记录")


def demo_step2_first_predict(tomorrow):
    """步骤2：首次预测（无扰动）"""
    separator("步骤 2/5  首次预测（无扰动修改）")
    print(f"  目标日期: {tomorrow}  （模拟'今晚' 22:00 的预测）")
    plan = predict_next_day(tomorrow)
    print(format_plan_table(plan, tomorrow))
    print("\n  用户 ✅ 直接确认，计划将按预测执行。")
    return plan


def demo_step3_simulate_overrides(tomorrow):
    """步骤3：模拟用户对某时段连续两天的手动修改"""
    separator("步骤 3/5  模拟用户手动修改（扰动学习）")

    # 模拟过去两天用户都把 20:00 从 ~1.5kW 改成了 3.0kW（开了额外设备）
    yesterday = (datetime.strptime(tomorrow, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
    two_days_ago = (datetime.strptime(tomorrow, "%Y-%m-%d") - timedelta(days=2)).strftime("%Y-%m-%d")

    print("  模拟第 -2 天: 用户将 20:00 从 1.50kW -> 3.00kW（打开了电热水器）")
    insert_override(two_days_ago, 20, "total", 1.50, 3.00)

    print("  模拟第 -1 天: 用户将 20:00 从 1.50kW -> 3.00kW（再次修改）")
    insert_override(yesterday, 20, "total", 1.52, 3.00)

    count = get_override_count(20)
    print(f"\n  [统计] 20:00 扰动次数: {count} 次 (阈值=2，习惯已触发！)")


def demo_step4_second_predict(tomorrow):
    """步骤4：再次预测，对比扰动学习效果"""
    separator("步骤 4/5  再次预测（扰动学习后）")
    print("  重新预测同一天，观察 20:00 是否已更新为习惯值...")
    plan_new = predict_next_day(tomorrow)
    print(format_plan_table(plan_new, tomorrow))
    kw_20 = plan_new.get(20, 0.0)
    print(f"\n  🎯 20:00 预测值: {kw_20:.2f} kW")
    if kw_20 >= 2.8:
        print("  [OK] 扰动学习成功！预测已跟随用户习惯从 ~1.5kW 更新为 ~3.0kW")
    else:
        print("  [i]  预测尚未完全更新（可能需要更多历史数据）")
    return plan_new


def demo_step5_summary(plan_before, plan_after):
    """步骤5：输出对比汇总"""
    separator("步骤 5/5  创新点效果汇总")
    print(f"\n  {'时段':<8} {'首次预测(kW)':<16} {'学习后预测(kW)':<16} {'变化'}")
    print(f"  {'─'*8} {'─'*16} {'─'*16} {'─'*10}")
    changed = []
    for h in range(24):
        b = plan_before.get(h, 0.0)
        a = plan_after.get(h, 0.0)
        diff = a - b
        flag = f"  ← ↑{diff:+.2f}kW 【习惯更新】" if abs(diff) > 0.5 else ""
        if abs(diff) > 0.5:
            changed.append(h)
        print(f"  {h:02d}:00    {b:<16.3f} {a:<16.3f}{flag}")

    print(f"\n  📌 共 {len(changed)} 个时段因扰动学习而更新预测")
    print("\n  ✨ 创新闭环完整演示：")
    print("     历史记录 → 加权预测 → 用户修改扰动 → 习惯识别 → 自适应预测")
    print("\n  ✅ 演示完成！可截图此输出用于 PPT 和视频演示。")
    separator()


def main(auto=False):
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")

    print("\n" + "="*52)
    print("  [*] 用户行为学习预测系统 -- 完整演示")
    print("="*52)

    demo_step1_init()
    wait("继续查看首次预测结果", auto=auto)

    plan_before = demo_step2_first_predict(tomorrow)
    wait("继续：模拟用户2天连续修改20点用电", auto=auto)

    demo_step3_simulate_overrides(tomorrow)
    wait("继续：查看学习后的新预测", auto=auto)

    plan_after = demo_step4_second_predict(tomorrow)
    wait("继续：查看最终对比汇总", auto=auto)

    demo_step5_summary(plan_before, plan_after)


if __name__ == "__main__":
    auto_mode = "--auto" in sys.argv
    main(auto=auto_mode)

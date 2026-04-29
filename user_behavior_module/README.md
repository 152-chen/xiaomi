# 用户行为学习预测模块

> 研电赛创新点核心代码 | 小米AIoT实训箱集成

## 文件说明

| 文件 | 功能 |
|:-----|:-----|
| `behavior_db.py` | SQLite数据库：存储用电行为和扰动记录 |
| `behavior_predictor.py` | 预测模型：加权历史均值 + 扰动记忆 |
| `smart_home_scheduler.py` | 智能家电调度原型：结合GPS、语音指令与预测分析，执行多设备调度 |
| `nightly_confirm.py` | 每晚确认系统：推送计划、记录修改 |
| `serial_bridge_ext.py` | 串口桥接：向实训箱发送预测状态指令 |
| `demo_run.py` | 一键演示：完整闭环展示 |

## 快速开始

```bash
cd "d:\新建文件夹\主从博弈的综合能源系统调度\user_behavior_module"

# 1. 运行完整演示（自动模式，无需交互）
python demo_run.py --auto

# 2. 运行每晚确认（交互模式）
python nightly_confirm.py

# 3. 测试串口桥接（无硬件dry-run模式）
python serial_bridge_ext.py --port DRY --speed 0.1

# 4. 连接实训箱（替换COM3为实际端口）
python serial_bridge_ext.py --port COM3 --speed 1
```

## 创新点说明

```
扰动次数 < 2  →  视为偶然，保留原预测模式
扰动次数 >= 2 →  视为习惯改变，预测自动更新
```

## 裴需要在GD32固件中新增的指令

```c
// 在 parse_command() 中添加:
if (strcmp(cmd, "PREDICT") == 0) {
    // value = "confirmed" or "pending"
    display_predict_status(value);  // 屏幕显示
}
if (strcmp(cmd, "OVERRIDE") == 0) {
    if (atoi(value) == 1) {
        led_flash(3);  // 闪烁3次提示今日有手动修改
    }
}
```

# 工程源代码说明

## 1. 目录结构
- src/scenarios.py: 场景A与场景B定义
- src/scheduler.py: 基线策略与协同DP调度
- src/metrics.py: KPI计算
- src/run_experiments.py: 运行实验并导出结果
- src/sandbox_mapper.py: 将时序能量流映射为沙盘灯光时间线
- src/voice_hmi_gateway_demo.py: 小爱同学风格语音命令解析与演示日志
- results/: 自动生成实验结果

## 2. 运行方式
在当前工程目录执行:

d:/新建文件夹/.venv/Scripts/python.exe src/run_experiments.py
d:/新建文件夹/.venv/Scripts/python.exe src/sandbox_mapper.py
d:/新建文件夹/.venv/Scripts/python.exe src/voice_hmi_gateway_demo.py

## 3. 输出文件
- results/experiment_timeseries.csv
- results/experiment_summary.csv
- results/experiment_report_auto.md
- results/sandbox_led_timeline.csv
- results/voice_hmi_demo_log.csv

## 4. 与竞赛要求的对应
- 双场景人车家能量流: scenarios.py
- 多节点协同调度: scheduler.py (collaborative_dp)
- 基线对比与节能证明: run_experiments.py + results/*.csv
- 指标计算: metrics.py
- 沙盘联动展示: sandbox_mapper.py + sandbox_led_timeline.csv
- 人机语音交互: voice_hmi_gateway_demo.py + voice_hmi_demo_log.csv

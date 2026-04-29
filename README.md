# 主从博弈的综合能源系统调度

## 📌 项目概述

基于用户行为预测的智能能源调度系统，通过机器学习模型预测用户返回时间，优化采暖预热策略，实现能源成本节省 **39.07%**。

**关键指标**: 传统调度成本 33.59 → 智能预热成本 20.47 (单位: 元/天)

---

## 🚀 快速开始

### 1. 环境配置

```bash
# 克隆项目
git clone https://github.com/152-chen/xiaomi.git
cd xiaomi

# 创建虚拟环境
python3 -m venv .venv
source .venv/bin/activate  # macOS/Linux
# 或 .venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt
```

### 2. 数据处理

```bash
# 清洁原始数据集
python scripts/clean_datasets.py

# 生成特征并运行实验
python scripts/run_experiments.py
```

### 3. GUI 演示

```bash
# 启动能量流可视化界面
python scripts/demo.py
```

---

## 📁 项目结构

```
.
├── src/                           # 核心代码库
│   ├── data_processing/          # 数据处理模块
│   │   ├── cleaner.py           # UCI数据清洁
│   │   └── feature_extractor.py # 特征工程
│   │
│   ├── models/                   # 模型和调度引擎
│   │   ├── predictor.py         # 行为预测器
│   │   ├── scheduler.py         # 动态规划调度器
│   │   └── pipeline.py          # 时间序列集成管道
│   │
│   ├── gui/                      # 用户界面
│   │   └── energy_flow_gui.py   # 能量流可视化
│   │
│   └── utils/                    # 工具函数
│       ├── serial_bridge.py     # 串口通信
│       └── database.py          # 用户行为数据库
│
├── data/                         # 数据目录
│   ├── raw/                     # 原始数据集
│   └── cleaned/                 # 清洁后的数据
│
├── scripts/                      # 可执行脚本
│   ├── run_experiments.py       # DP调度对比实验
│   ├── demo.py                  # GUI演示程序
│   ├── sync_scheduler.py        # 数据同步脚本
│   └── clean_datasets.py        # 数据清洁脚本
│
├── results/                      # 实验结果
│   ├── experiment_summary.csv
│   └── experiment_timeseries.csv
│
├── docs/                         # 文档和设计方案
│   ├── 00_项目管理/
│   ├── 03_实施工作流/
│   ├── 04_软硬件设计/
│   ├── 06_测试验收/
│   ├── 07_运维迭代/
│   └── 08_竞赛交付/
│
├── deploy/                       # 部署配置（预留）
├── requirements.txt              # Python依赖
└── README.md                     # 本文件
```

---

## 🔧 核心功能模块

### 数据处理 (src/data_processing/)
- **cleaner.py**: UCI数据清洁、缺失值处理、归一化
- **feature_extractor.py**: 基础负荷、灵活负荷、返回时间分布、温度-功率关系

### 模型和调度 (src/models/)
- **predictor.py**: 基于GPS的返回时间预测
- **scheduler.py**: 动态规划调度（传统模式 vs 预热模式）
- **pipeline.py**: 时间序列构造和集成

### 用户界面 (src/gui/)
- **energy_flow_gui.py**: tkinter能量流可视化

---

## 📊 实验结果

| 指标 | 传统调度 | 智能预热 | 节省 |
|------|---------|---------|------|
| **日均成本** | ¥33.59 | ¥20.47 | **39.07%** ↓ |
| **采暖时间** | 24h | 18h | 优化 |
| **舒适度评分** | ★★★★☆ | ★★★★★ | 提升 |

---

## 🛠️ 快速使用

### 数据清洁
```python
from src.data_processing import cleaner
cleaner.process_uci_dataset(
    input_path="data/raw/household_power_consumption.txt",
    output_path="data/cleaned/household_power_consumption_cleaned.csv"
)
```

### 特征提取
```python
from src.data_processing import feature_extractor
import pandas as pd

df = pd.read_csv("data/cleaned/household_power_consumption_cleaned.csv")
features = feature_extractor.extract_features(df)
```

### 运行实验
```python
from src.models import scheduler, pipeline

ts = pipeline.build_timeseries(features)
dp_scheduler = scheduler.DPScheduler()
traditional_cost = dp_scheduler.schedule_traditional(ts)
preheat_cost = dp_scheduler.schedule_with_preheat(ts)
print(f"节省: {(traditional_cost - preheat_cost) / traditional_cost * 100:.2f}%")
```

### 启动GUI
```bash
python scripts/demo.py
```

---

## 📞 联系

- **项目地址**: https://github.com/152-chen/xiaomi
- **文档位置**: `docs/` 目录
- **问题报告**: GitHub Issues

---

## 📜 项目里程碑

- ✅ 数据清洁和特征工程 (v0.1)
- ✅ 行为预测模型 (v0.2)
- ✅ 动态规划调度器 (v0.3)
- ✅ GUI可视化界面 (v0.4)
- ✅ 实验验证和报告 (v1.0)
- 🚀 硬件集成和部署 (进行中)

---

**最后更新**: 2026年4月29日

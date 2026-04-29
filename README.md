# 主从博弈的综合能源系统调度

基于用户行为预测的智能能源调度系统，通过机器学习模型预测用户返回时间，优化采暖预热策略，实现能源成本节省 **39.07%**。

**关键指标**: 传统调度成本 33.59 → 智能预热成本 20.47 (单位: 元/天)

---

## 🚀 快速开始

### 环境配置

```bash
git clone https://github.com/152-chen/xiaomi.git
cd xiaomi

python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
```

### 运行实验

```bash
# 运行 DP 调度对比实验
python scripts/run_experiments.py

# 启动 GUI 演示
python scripts/demo.py
```

---

## 📁 项目结构

```
src/                      # 核心代码库
├── data_processing/     # 数据清洁和特征提取
├── models/              # 预测模型和调度算法
├── gui/                 # 能量流可视化界面
└── utils/               # 工具函数和数据库

scripts/                 # 可执行脚本
├── run_experiments.py  # 运行实验
├── demo.py            # GUI演示
└── clean_datasets.py  # 数据清洁

data/                    # 数据文件
├── raw/               # 原始数据 (gz压缩)
└── cleaned/           # 清洁数据 (gz压缩)

results/                # 实验结果
├── experiment_summary.csv      # 成本对比
└── experiment_timeseries.csv   # 时间序列

docs/                   # 文档
└── 08_竞赛交付/       # 竞赛方案和报告

README.md              # 项目总览
PROJECT_STRUCTURE.md  # 详细结构说明
```

---

## 🔧 核心功能

### 1. 数据处理 (src/data_processing/)
- **cleaner.py**: UCI数据清洁、缺失值处理、归一化
- **feature_extractor.py**: 特征工程 (基础负荷、灵活负荷、返回时间分布)

### 2. 模型和调度 (src/models/)
- **predictor.py**: 基于GPS的用户返回时间预测
- **scheduler.py**: 动态规划 (DP) 调度器
  - 传统模式: 无预测的标准调度 (基线)
  - 预热模式: 基于预测的智能预热
- **pipeline.py**: 时间序列构造和集成管道

### 3. 用户界面 (src/gui/)
- **energy_flow_gui.py**: tkinter能量流可视化

---

## 📊 实验结果

| 指标 | 传统调度 | 智能预热 | 节省 |
|------|---------|---------|------|
| **日均成本** | ¥33.59 | ¥20.47 | **39.07%** |
| **采暖时间** | 24h | 18h | 优化 |
| **舒适度** | ★★★★☆ | ★★★★★ | 提升 |

详见 `results/experiment_summary.csv`

---

## 💡 使用示例

### 数据清洁
```python
from src.data_processing import cleaner
cleaner.process_uci_dataset(
    input_path="data/raw/household_power_consumption.txt.gz",
    output_path="data/cleaned/cleaned.csv"
)
```

### 运行调度
```python
from src.models import scheduler, pipeline

ts = pipeline.build_timeseries(features)
dp = scheduler.DPScheduler()

traditional = dp.schedule_traditional(ts)
preheat = dp.schedule_with_preheat(ts)

savings = (traditional - preheat) / traditional * 100
print(f"节省: {savings:.2f}%")
```

---

## 📞 联系

- **GitHub**: https://github.com/152-chen/xiaomi
- **问题报告**: GitHub Issues

---

## 📜 项目里程碑

- ✅ 数据清洁和特征工程 (v0.1)
- ✅ 行为预测模型 (v0.2)
- ✅ 动态规划调度器 (v0.3)
- ✅ GUI可视化界面 (v0.4)
- ✅ 实验验证和报告 (v1.0)
- ✅ 项目结构优化 (v1.1)
- 🚀 硬件集成和部署 (进行中)

**最后更新**: 2026年4月29日

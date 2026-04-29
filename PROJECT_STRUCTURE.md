# 项目结构整理说明

## 整理完成日期
2026年4月29日

## 目标
建立规范、清晰、易于维护的项目结构，遵循 Python 项目最佳实践。

---

## 新旧目录对应关系

### 核心代码 → src/

#### src/data_processing/ (数据处理)
```
旧位置：scripts/clean_datasets.py
新位置：src/data_processing/cleaner.py

旧位置：08_竞赛交付/04_工程源代码/src/uci_feature_extractor.py
新位置：src/data_processing/feature_extractor.py
```

#### src/models/ (模型和调度)
```
旧位置：user_behavior_module/behavior_predictor.py
新位置：src/models/predictor.py

旧位置：user_behavior_module/smart_home_scheduler.py
新位置：src/models/scheduler.py

旧位置：08_竞赛交付/04_工程源代码/src/uci_pipeline.py
新位置：src/models/pipeline.py
```

#### src/gui/ (图形界面)
```
旧位置：05_集成联调/pc_side/energy_flow_gui.py
新位置：src/gui/energy_flow_gui.py
```

#### src/utils/ (工具函数)
```
旧位置：05_集成联调/pc_side/serial_bridge.py
新位置：src/utils/serial_bridge.py

旧位置：user_behavior_module/behavior_db.py
新位置：src/utils/database.py
```

### 脚本 → scripts/

```
旧位置：08_竞赛交付/04_工程源代码/src/run_uci_experiments.py
新位置：scripts/run_experiments.py

旧位置：user_behavior_module/demo_run.py
新位置：scripts/demo.py

旧位置：user_behavior_module/nightly_confirm.py
新位置：scripts/sync_scheduler.py

旧位置：scripts/clean_datasets.py
新位置：scripts/clean_datasets.py (保留备份)
```

### 数据 → data/

```
旧位置：01_资料库/*
新位置：data/raw/

旧位置：data/cleaned/*
新位置：data/cleaned/ (保持不变)
```

### 结果 → results/

```
旧位置：08_竞赛交付/04_工程源代码/results/*
新位置：results/
```

### 文档 → docs/

```
旧位置：00_项目管理/ → docs/00_项目管理/
旧位置：03_实施工作流/ → docs/03_实施工作流/
旧位置：04_软硬件设计/ → docs/04_软硬件设计/
旧位置：06_测试验收/ → docs/06_测试验收/
旧位置：07_运维迭代/ → docs/07_运维迭代/
旧位置：08_竞赛交付/ → docs/08_竞赛交付/
旧位置：根目录 *.md → docs/00_项目管理/
```

---

## 新的目录结构

```
.
├── src/                               # 核心代码库
│   ├── __init__.py                  # 包初始化
│   ├── data_processing/             # 数据处理
│   │   ├── __init__.py
│   │   ├── cleaner.py              # 数据清洁
│   │   └── feature_extractor.py    # 特征提取
│   ├── models/                      # 模型和调度
│   │   ├── __init__.py
│   │   ├── predictor.py            # 行为预测
│   │   ├── scheduler.py            # DP调度器
│   │   └── pipeline.py             # 时间序列管道
│   ├── gui/                         # 图形界面
│   │   ├── __init__.py
│   │   └── energy_flow_gui.py      # 能量流可视化
│   └── utils/                       # 工具函数
│       ├── __init__.py
│       ├── serial_bridge.py        # 串口通信
│       └── database.py             # 行为数据库
│
├── scripts/                         # 可执行脚本
│   ├── run_experiments.py          # 运行实验
│   ├── demo.py                     # GUI演示
│   ├── sync_scheduler.py           # 数据同步
│   └── clean_datasets.py           # 数据清洁
│
├── data/                            # 数据
│   ├── raw/                        # 原始数据
│   └── cleaned/                    # 清洁数据
│
├── results/                         # 实验结果
│   ├── experiment_summary.csv
│   └── experiment_timeseries.csv
│
├── docs/                            # 文档
│   ├── 00_项目管理/
│   ├── 03_实施工作流/
│   ├── 04_软硬件设计/
│   ├── 06_测试验收/
│   ├── 07_运维迭代/
│   └── 08_竞赛交付/
│
├── deploy/                          # 部署配置（预留）
│
├── requirements.txt                 # 依赖列表
├── .gitignore                       # Git配置
└── README.md                        # 项目入口
```

---

## 使用指南

### 导入核心模块

```python
# 方式1: 导入子模块
from src.data_processing import cleaner
from src.models import scheduler

# 方式2: 直接导入函数（推荐）
from src.data_processing.cleaner import process_uci_dataset
from src.models.scheduler import DPScheduler
```

### 运行脚本

```bash
# 在项目根目录运行脚本
python scripts/run_experiments.py
python scripts/demo.py
python scripts/clean_datasets.py
```

---

## 兼容性说明

### 旧目录保留原因
以下旧目录保留在项目中以保持向后兼容：
- `00_项目管理/` → 现已复制到 `docs/00_项目管理/`
- `01_资料库/` → 现已复制到 `data/raw/`
- `02_脚本工具/` → 不需要，文件已迁移
- `03_实施工作流/` → 现已复制到 `docs/03_实施工作流/`
- `04_软硬件设计/` → 现已复制到 `docs/04_软硬件设计/`
- `05_集成联调/` → 关键文件已迁移到 `src/`
- `06_测试验收/` → 现已复制到 `docs/06_测试验收/`
- `07_运维迭代/` → 现已复制到 `docs/07_运维迭代/`
- `08_竞赛交付/` → 现已复制到 `docs/08_竞赛交付/`
- `user_behavior_module/` → 核心代码已迁移到 `src/`
- `tools/` → 保留用于部署工具

### Git 配置
`.gitignore` 已更新，旧目录被设置为忽略提交，以保持仓库清洁。
新开发应仅使用新的标准目录结构。

---

## 下一步建议

1. **逐步迁移**
   - 优先级高: 使用 `src/` 中的新模块
   - 优先级低: 保留对旧目录的访问，以兼容现有脚本

2. **代码更新**
   - 更新所有导入语句以使用新路径
   - 更新配置文件以指向新的数据位置
   - 更新文档以反映新的结构

3. **测试验证**
   - 运行所有脚本确保功能正常
   - 验证数据处理流程
   - 验证 GUI 启动

4. **清理优化**
   - 删除重复的旧文件
   - 确认所有功能可用后，逐步删除旧目录
   - 保持 Git 提交记录清晰

---

## 问题排查

### 导入错误
如果遇到 `ModuleNotFoundError`，确保：
1. 在项目根目录运行脚本
2. Python 路径包含项目根目录
3. 虚拟环境已激活

### 文件找不到
如果脚本找不到数据文件，检查：
1. 文件是否在新位置（例如 `data/cleaned/` 而非 `01_资料库/`）
2. 路径是否相对于项目根目录
3. 大文件是否已解压（`.gz` 文件）

---

**整理完成**: 2026年4月29日 17:45

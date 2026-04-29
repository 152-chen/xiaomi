**数据清洗说明**

- **目的**: 为 `Individual Household Electric Power Consumption` 与 `Appliances Energy Prediction` 两个数据集提供标准化、可复现的清洗流程。
- **脚本**: `scripts/clean_datasets.py` 读取源文件并在 `data/cleaned/` 下输出清洗后的 CSV 与 summary JSON。
- **依赖**: 请安装 `requirements.txt` 中列出的依赖后运行脚本。

运行示例:

```bash
python3 -m pip install -r requirements.txt
python3 scripts/clean_datasets.py
```

输出文件:

- `data/cleaned/household_power_consumption_cleaned.csv.gz`
- `data/cleaned/household_summary.json`
- `data/cleaned/energydata_complete_cleaned.csv`
- `data/cleaned/energydata_summary.json`
- `data/cleaned/overall_summary.json`

说明：由于 GitHub 单文件大小限制，超大的家庭负载原始/清洗文件在仓库中以 `.gz` 压缩版保存；脚本可直接读取压缩版。

建议的下一步:

- 运行脚本生成清洗输出并检查 `data/cleaned/` 内容。
- 基于 `household_summary.json` 中的 `fridge_base_estimate_watts_submeter2`，提取“必保负荷”并在调度优化中作为下限约束。
- 使用 `energydata_complete_cleaned.csv` 的室内温度与功耗做时序回归/预测，验证提前开启空调的节能潜力。

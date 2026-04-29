#!/usr/bin/env python3
"""清洗两个数据集：
- `01_资料库/household_power_consumption.txt` (Individual Household Electric Power Consumption)
- `01_资料库/energydata_complete.csv` (Appliances Energy Prediction)

输出：`data/cleaned/` 下的清洗后 CSV 和摘要文件（JSON）。
"""
from pathlib import Path
import json
import pandas as pd
import numpy as np


def ensure_dir(p: Path):
    p.mkdir(parents=True, exist_ok=True)


def clean_household(src: Path, out_dir: Path):
    # 常见格式：分号分隔，缺失值用 ? 表示；日期格式为 dd/mm/yyyy
    df = pd.read_csv(src, sep=';', na_values='?', low_memory=False)
    # 合并日期时间并解析
    df['Datetime'] = pd.to_datetime(df['Date'].str.strip() + ' ' + df['Time'].str.strip(), dayfirst=True, errors='coerce')
    df.drop(columns=['Date', 'Time'], inplace=True)

    # 转成数值型
    for col in df.columns:
        if col != 'Datetime':
            df[col] = pd.to_numeric(df[col], errors='coerce')

    df = df.dropna(subset=['Datetime']).set_index('Datetime').sort_index()
    df = df[~df.index.duplicated(keep='first')]

    # 简单插补：先插值（时间序列插值）再前后填充
    try:
        df = df.interpolate(method='time')
    except Exception:
        df = df.interpolate()
    df = df.ffill().bfill()

    # 估算冰箱基荷：取 Sub_metering_2 每日最小值的中位数（作为稳态近似）
    fridge_base = None
    if 'Sub_metering_2' in df.columns:
        daily_min = df['Sub_metering_2'].resample('D').min()
        fridge_base = float(daily_min.median())

    # 保存
    ensure_dir(out_dir)
    out_csv = out_dir / 'household_power_consumption_cleaned.csv'
    df.to_csv(out_csv, index=True)

    summary = {
        'rows': int(len(df)),
        'start': str(df.index[0]) if len(df) else None,
        'end': str(df.index[-1]) if len(df) else None,
        'fridge_base_estimate_watts_submeter2': fridge_base,
    }
    (out_dir / 'household_summary.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    print('Saved cleaned household to', out_csv)
    return summary


def clean_energydata(src: Path, out_dir: Path):
    df = pd.read_csv(src, parse_dates=['date'])

    # 统一并修剪列名
    df.rename(columns=lambda s: s.strip(), inplace=True)
    df['date'] = pd.to_datetime(df['date'], errors='coerce')
    df = df.dropna(subset=['date']).set_index('date').sort_index()

    # 将所有非时间列转换为数值（去除可能的空格）
    for col in df.columns:
        df[col] = pd.to_numeric(df[col].astype(str).str.strip(), errors='coerce')

    # 插补缺失值
    try:
        df = df.interpolate(method='time')
    except Exception:
        df = df.interpolate()
    df = df.ffill().bfill()

    # 规范频率到 10 分钟，使用均值重采样保证一致性
    try:
        df = df.resample('10T').mean()
    except Exception:
        pass

    ensure_dir(out_dir)
    out_csv = out_dir / 'energydata_complete_cleaned.csv'
    df.to_csv(out_csv, index=True)

    summary = {
        'rows': int(len(df)),
        'start': str(df.index[0]) if len(df) else None,
        'end': str(df.index[-1]) if len(df) else None,
        'columns': list(df.columns),
    }
    (out_dir / 'energydata_summary.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    print('Saved cleaned appliances data to', out_csv)
    return summary


def main():
    repo_root = Path('.')
    household_txt = repo_root / '01_资料库' / 'household_power_consumption.txt'
    household_gz = repo_root / '01_资料库' / 'household_power_consumption.txt.gz'
    household_src = household_txt if household_txt.exists() else household_gz
    energy_src = repo_root / '01_资料库' / 'energydata_complete.csv'
    out_dir = repo_root / 'data' / 'cleaned'

    print('Sources:', household_src, energy_src)
    ensure_dir(out_dir)

    results = {}
    if household_src.exists():
        results['household'] = clean_household(household_src, out_dir)
    else:
        print('household source not found:', household_src)

    if energy_src.exists():
        results['energydata'] = clean_energydata(energy_src, out_dir)
    else:
        print('energydata source not found:', energy_src)

    # overall summary
    (out_dir / 'overall_summary.json').write_text(json.dumps(results, indent=2, ensure_ascii=False))
    print('All done. Cleaned files and summaries written to', out_dir)


if __name__ == '__main__':
    main()

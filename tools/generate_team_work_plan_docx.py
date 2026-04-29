from datetime import date
from pathlib import Path
import shutil

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt


def add_heading(doc: Document, text: str, level: int = 1):
    p = doc.add_heading(text, level=level)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    return p


def set_doc_style(doc: Document):
    normal = doc.styles["Normal"]
    normal.font.name = "Microsoft YaHei"
    normal.font.size = Pt(10.5)


def add_intro(doc: Document, version_target: str):
    title = doc.add_heading("三人团队工作安排表（对应工作流）", 0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    p = doc.add_paragraph(
        f"生成日期：{date.today().isoformat()}\n"
        "项目：主从博弈的综合能源系统调度\n"
        f"目标完成时间：{version_target}\n"
        "分工约束：李如年不承担任何软硬件任务，全部负责非技术性工作；"
        "技术任务仅由董晨浩（软件/算法/集成）与裴昊泉（硬件/演示）承担。"
    )
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT


def add_workload_table(doc: Document):
    add_heading(doc, "一、团队分工与工作量总览", 1)

    rows = [
        ("董晨浩（负责人）", "软件+算法+集成联调", "S00-S20, I01-I04", "24", "60%"),
        ("裴昊泉", "硬件+沙盘语音演示", "H00-H09, I05-I07", "16", "40%"),
        ("李如年", "非技术统筹（文档/采购/会议/答辩组织）", "P0, P6/P7, 台账与行政流程", "12（非技术）", "不计入技术占比"),
    ]

    table = doc.add_table(rows=1, cols=5)
    table.style = "Table Grid"
    table.rows[0].cells[0].text = "成员"
    table.rows[0].cells[1].text = "主责定位"
    table.rows[0].cells[2].text = "主责模块"
    table.rows[0].cells[3].text = "主责工时(人天)"
    table.rows[0].cells[4].text = "技术工作占比"

    for r in rows:
        cells = table.add_row().cells
        for i, v in enumerate(r):
            cells[i].text = v

    doc.add_paragraph(
        "说明：技术工作量按董晨浩60% / 裴昊泉40%严格执行；"
        "李如年仅负责非技术事务，不参与软硬件开发、调试、部署与装配。"
    )


def get_periods(version_key: str):
    if version_key == "v1":
        heading = "二、按工作流的逐步安排（第一版：6月20日截至）"
        deadline_line = "硬截止时间：2026-06-20；关键路径：S05-S08 -> I01-I04 -> I05-I07 -> I08。"
        periods = {
            "1": "04/20-04/24",
            "2": "04/20-04/27",
            "3": "04/25-05/03",
            "4": "05/04-05/10",
            "5": "05/11-05/16",
            "6": "04/20-04/27",
            "7": "04/28-05/05",
            "8": "05/06-05/14",
            "9": "05/12-05/22",
            "10": "05/18-05/24",
            "11": "05/22-05/30",
            "12": "05/28-06/04",
            "13": "06/01-06/07",
            "14": "06/08-06/10",
            "15": "06/01-06/14",
            "16": "06/15-06/20",
        }
        step16_task = "组织14天试运行、验收签收、答辩材料打包、运维交接与后续迭代计划（非技术主导）。"
        step16_acceptance = "6/20 前形成可答辩可复现交付包，用户签收。"
    else:
        heading = "二、按工作流的逐步安排（第二版：6月前）"
        deadline_line = "硬截止时间：2026-05-31；关键路径：S05-S08 -> I01-I04 -> I05-I07 -> I08。"
        periods = {
            "1": "04/20-04/22",
            "2": "04/20-04/24",
            "3": "04/23-04/27",
            "4": "04/28-05/03",
            "5": "05/04-05/08",
            "6": "04/20-04/24",
            "7": "04/25-04/29",
            "8": "04/30-05/07",
            "9": "05/06-05/14",
            "10": "05/09-05/13",
            "11": "05/12-05/18",
            "12": "05/16-05/21",
            "13": "05/20-05/24",
            "14": "05/22-05/26",
            "15": "05/24-05/28",
            "16": "05/29-05/31",
        }
        step16_task = "组织赛前7天短周期试运行、验收签收、答辩材料打包（非技术主导）；赛后补足稳定性观察。"
        step16_acceptance = "5/31 前形成可答辩可复现交付包，用户签收。"

    return heading, deadline_line, periods, step16_task, step16_acceptance


def add_steps_table(doc: Document, version_key: str):
    heading, deadline_line, periods, step16_task, step16_acceptance = get_periods(version_key)

    add_heading(doc, heading, 1)
    doc.add_paragraph("人员边界：董晨浩负责全部软件与算法主线；裴昊泉负责全部硬件与演示主线；李如年负责全部非技术性事务。")
    doc.add_paragraph("执行原则：李如年不进入任何软硬件开发/调试环节，只承担组织、文档、采购、会议、验收与答辩运营。")
    doc.add_paragraph(deadline_line)

    headers = [
        "序号",
        "周次",
        "对应工作流ID",
        "这一步具体干什么",
        "主责",
        "接口交接",
        "主责工时(人天)",
        "最方便做法（GitHub/成熟方案/可复用硬件）",
        "无捷径时老实安排",
        "交付物与验收标准",
    ]

    steps = [
        ("1", periods["1"], "P0", "立项、排期、风险台账、会议与里程碑管理（非技术）。", "李如年", "董晨浩、裴昊泉提供技术输入", "4", "使用项目看板+模板文档统一收敛进度。", "手工维护台账与周会纪要。", "项目章程、里程碑表、风险清单签字版。"),
        ("2", periods["2"], "H00-H02", "硬件选型、单网关部署、基础连通性验证。", "裴昊泉", "董晨浩确认接口口径", "3", "优先复用现有网关设备与路由器。", "按采购清单最小集采购后逐项验收。", "网关24h稳定运行，自动重启可恢复。"),
        ("3", periods["3"], "H03-H04", "数字孪生映射与可选校准测点接入。", "裴昊泉", "董晨浩提供数据字段规范", "3", "复用现有场景A/B模板。", "手动补齐场景参数与误差解释。", "场景A/B可回放且日志完整。"),
        ("4", periods["4"], "H05-H06", "本地策略执行与回退、场景联动。", "裴昊泉", "董晨浩提供策略输入格式", "4", "优先复用现有回放脚本。", "按小时粒度逐段联调并记录。", "异常可回退，场景稳定复现。"),
        ("5", periods["5"], "H07-H09", "沙盘、语音、演示硬件装配与固化交付。", "裴昊泉", "李如年组织演示流程", "4", "复用LED、旧平板、小爱音箱。", "USB麦克风+文本回退兜底。", "硬件演示包可在新机器复现。"),
        ("6", periods["6"], "S00-S01", "仓库、配置、数据字典、Topic定义。", "董晨浩", "李如年维护文档版本", "2", "使用模板仓库和标准目录。", "手工建立规范并评审。", "基础服务可启动，字典覆盖100%。"),
        ("7", periods["7"], "S02-S04", "采集服务、消息总线、时序库落地。", "董晨浩", "裴昊泉提供设备映射表", "3", "MQTT+InfluxDB+Compose快速组合。", "本地进程部署并补齐重试与日志。", "24h采集稳定，丢失率<0.1%。"),
        ("8", periods["8"], "S05-S07", "特征工程、预测与不确定性输出。", "董晨浩", "李如年整理评审材料", "4", "参考成熟特征模板快速起步。", "按基线特征手工实现训练评估。", "预测指标达到基线目标。"),
        ("9", periods["9"], "S08", "主从博弈优化器与可行性校验。", "董晨浩", "裴昊泉联调硬件约束边界", "5", "可借鉴 OpenEMS 接口组织方式。", "核心求解逻辑与约束校验自研。", "求解成功率>=99%，优于基线。"),
        ("10", periods["10"], "S09-S10", "场景模板与安全回退引擎。", "董晨浩", "裴昊泉验证设备阈值", "2", "Node-RED 或规则模板快速落地。", "手写规则引擎并保留回退策略。", "场景切换100%，回退100%。"),
        ("11", periods["11"], "S11-S12", "控制下发与人机交互闭环。", "董晨浩", "裴昊泉验证执行器反馈", "2", "HA+MQTT快速实现前后端联动。", "FastAPI/Flask手工搭建闭环。", "指令成功率>=98%，可追踪。"),
        ("12", periods["12"], "S13-S15", "反馈采集、在线学习与漂移检测。", "董晨浩", "李如年整理发布记录", "2", "MLflow+漂移检测工具加速验证。", "至少保证可回滚的版本管理。", "反馈完整率>=95%，可回滚。"),
        ("13", periods["13"], "S16-S20", "监控、测试、CI/CD、鉴权、日报。", "董晨浩", "李如年维护验收档案", "1", "GitHub Actions+pytest+监控模板。", "本地脚本流水线兜底。", "覆盖率>=80%，发布失败可回退。"),
        ("14", periods["14"], "I01-I04", "数据链路与控制链路端到端联调。", "董晨浩", "裴昊泉按接口配合硬件执行", "3", "复用实验与回放脚本。", "逐段联调并记录输入输出。", "端到端闭环可稳定复现。"),
        ("15", periods["15"], "I05-I07", "硬件演示压力回放与异常场景复现。", "裴昊泉", "董晨浩提供策略版本", "2", "复用场景A/B并扩展极端工况。", "手工构造边界场景逐条回放。", "核心场景通过率>=95%。"),
        ("16", periods["16"], "I08 + P6/P7", step16_task, "李如年", "董晨浩、裴昊泉提供技术验收结果", "4", "复用答辩与验收模板快速成册。", "手工补齐问题清零单与版本说明。", step16_acceptance),
    ]

    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    for i, h in enumerate(headers):
        table.rows[0].cells[i].text = h

    for step in steps:
        row = table.add_row().cells
        for i, v in enumerate(step):
            row[i].text = v


def add_no_missing_features(doc: Document):
    add_heading(doc, "三、功能不缺失核对清单（必须全部完成）", 1)
    items = [
        "调度核心：主从博弈优化器（S08）必须可运行且优于基线。",
        "双场景：工作日通勤 + 周末居家必须可完整回放（H03, I05-I07）。",
        "本地韧性：断网或异常时必须回退保守策略（S10 + H05-L）。",
        "交互闭环：语音入口与文本回退至少保留一个可用通道。",
        "演示可视：沙盘状态必须和系统状态一致。",
        "工程可交付：测试、发布、鉴权、日志、日报周报都要有。",
    ]
    for it in items:
        doc.add_paragraph(it, style="List Bullet")


def add_execution_notes(doc: Document):
    add_heading(doc, "四、执行规则（更新后）", 1)
    notes = [
        "技术工作只在董晨浩与裴昊泉之间分配，比例严格为60%/40%。",
        "李如年仅负责非技术工作：采购、会议、文档、验收与答辩运营。",
        "禁止把任何软硬件开发、调试、部署、装配任务分配给李如年。",
        "有成熟方案优先复用；无捷径的核心算法与约束按设计老实实现。",
        "每晚18:00更新台账，次日任务按板块负责人签收。",
    ]
    for n in notes:
        doc.add_paragraph(n, style="List Number")


def generate_version_doc(root: Path, version_key: str, version_target: str, out_path: Path):
    doc = Document()
    set_doc_style(doc)
    add_intro(doc, version_target)
    add_workload_table(doc)
    add_steps_table(doc, version_key)
    add_no_missing_features(doc)
    add_execution_notes(doc)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))


def main():
    root = Path(__file__).resolve().parents[1]
    out_v1 = root / "00_项目管理" / "三人团队工作安排表_第一版_6月20日截至.docx"
    out_v2 = root / "00_项目管理" / "三人团队工作安排表_第二版_6月前.docx"
    out_default = root / "00_项目管理" / "三人团队工作安排表_按工作流.docx"

    generate_version_doc(root, "v1", "2026-06-20（第一版）", out_v1)
    generate_version_doc(root, "v2", "2026-05-31（第二版，6月前）", out_v2)

    # Keep default entry pointing to V1.
    shutil.copyfile(out_v1, out_default)

    print(f"Generated: {out_v1}")
    print(f"Generated: {out_v2}")
    print(f"Updated entry file: {out_default}")


if __name__ == "__main__":
    main()

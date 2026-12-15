#!/usr/bin/env python3
"""Render a validated consumer-research analysis JSON file as Markdown."""

from __future__ import annotations

import argparse
import json
import re
from datetime import date
from pathlib import Path

from ecommerce_review import GROUPS, percent, summarize, write_figures
from source_framework import chart_note, chart_table, validated_sections, write_chart

MODULE_LABELS = {
    "customer_service": "客服、售前与售后",
    "ecommerce": "电商评论与问答",
    "video_voc": "视频评论 VOC",
    "forum_voc": "论坛与社区 VOC",
    "google_search": "Google 搜索行为",
    "synthesis": "综合分析",
}
MODULE_ORDER = [
    "ecommerce", "customer_service", "video_voc", "forum_voc", "google_search",
]
SIGNAL_LABELS = {
    "strong": "强信号",
    "medium": "中等信号",
    "weak": "弱信号",
    "not_observed": "未发现明显信号",
    "conflicted": "存在冲突",
}
EVIDENCE_LABELS = {
    "sufficient": "证据充分",
    "partial": "部分支持",
    "gap": "证据缺口",
    "unknown": "当前无法判断",
}


def text(value) -> str:
    if value is None:
        return "—"
    if isinstance(value, list):
        return "、".join(str(item) for item in value) if value else "—"
    if isinstance(value, dict):
        return "；".join(f"{key}: {val}" for key, val in value.items()) if value else "—"
    result = str(value).strip()
    return result or "—"


def cell(value) -> str:
    return text(value).replace("|", "\\|").replace("\n", "<br>")


def table(headers: list[str], rows: list[list]) -> list[str]:
    if not rows:
        return []
    lines = [
        "| " + " | ".join(headers) + " |",
        "|" + "|".join("---" for _ in headers) + "|",
    ]
    lines.extend("| " + " | ".join(cell(value) for value in row) + " |" for row in rows)
    return lines


def bullets(items: list) -> list[str]:
    return [f"- {text(item)}" for item in items] if items else ["- 无。"]


def anchor(value: str) -> str:
    return re.sub(r"[^a-z0-9_-]+", "-", value.lower()).strip("-")


def refs(values: list[str]) -> str:
    if not values:
        return "—"
    return "、".join(f"[{value}](#evidence-{anchor(value)})" for value in values)


def unique_output(path: Path) -> Path:
    if not path.exists():
        return path
    for version in range(2, 1000):
        candidate = path.with_name(f"{path.stem}_v{version}{path.suffix}")
        if not candidate.exists():
            return candidate
    raise RuntimeError(f"Unable to choose a unique output name near {path}")


def render_ecommerce_review(framework: dict, figures: Path | None) -> list[str]:
    summary = summarize(framework)
    counts = summary["counts"]
    charts = write_figures(summary, figures) if figures else {}
    conclusions = framework.get("conclusions", {})
    lines = table(["评论星级", "去重评论数", "占全部", "已知 ASIN 数"],
                  [[label, counts[group], percent(counts[group], sum(counts.values())),
                    len(summary["products"][group])] for group, label in GROUPS.items() if counts[group]])
    lines.extend(["", "组内提及率以相应星级全部评论为分母。环图按主题提及次数之和计算构成。同一评论可命中多项。", ""])
    for index, (name, title) in enumerate((
        ("positive", "用户认可的具体价值"),
        ("negative", "失败发生的环节"),
    ), 1):
        rows = summary[name]
        mentions = sum(row["total"] for row in rows)
        lines.extend([f"### {index}. {title}", "", text(conclusions.get(name)), ""])
        lines.extend(table(["结果主题", "提及评论", "组内提及率", "提及构成", "部件、场景与结果", "代表证据"], [
            [row["label"], row["total"], percent(row["total"], counts[name]),
             percent(row["total"], mentions), row.get("detail"), refs(row.get("evidence_refs", []))]
            for row in rows
        ]) or ["当前星级组没有可统计的对应结果。"])
        if name in charts:
            lines.extend(["", f"![{title}]({charts[name]})"])
        if mentions:
            lines.extend(["", f"{mentions} 次主题提及，覆盖 {summary['covered'][name]} 条评论。"])
        lines.append("")

    lines.extend(["### 3. 具体讨论对象与星级分层", "", text(conclusions.get("objects")), ""])
    displayed_groups = [group for group in GROUPS if counts[group] or group != "unrated"]
    lines.extend(table(["具体对象", "提及评论", *[GROUPS[group] for group in displayed_groups],
                        "涉及 ASIN", "报告受阻", "代表证据"], [
        [row["label"], row["total"], *[row["counts"][group] for group in displayed_groups],
         row["asins"], (row["blocked"] if row["checked"] == row["total"]
                        else f"{row['blocked']}（已核 {row['checked']}/{row['total']}）" if row["checked"] else None),
         refs(row.get("evidence_refs", []))]
        for row in summary["objects"]
    ]) or ["当前资料没有可统计的具体讨论对象。"])
    if "objects" in charts:
        lines.extend(["", f"![具体讨论对象与星级分层]({charts['objects']})"])
    lines.extend(["", "同一评论可出现在多个对象中。受阻数统计明确编码到该对象的安装或使用结果。", ""])

    lines.extend(["### 4. 品牌 GTM 行动与验证", "", text(conclusions.get("gtm")), ""])
    lines.extend(table(["优先级", "用户体验断点", "拟推进的 GTM 工作", "必要先验证据", "评论证据"], [
        [action["priority"], action["issue"], action["work"], action["validation"],
         refs(action.get("evidence_refs", []))]
        for action in framework.get("actions", [])
    ]) or ["当前资料不足以确定品牌动作。"])
    lines.append("")
    return lines


def render_module(module: dict, number: int, output: Path | None = None) -> list[str]:
    module_id = module.get("module_id", "unknown")
    label = MODULE_LABELS.get(module_id, module_id)
    lines = [f"## {number}. {label}", ""]
    status = module.get("status")
    if status not in {"complete", "partial"}:
        lines.extend([f"> 状态：`{text(status)}`。当前资料不足以完成本板块。", ""])
        lines.extend(bullets(module.get("limitations", [])))
        lines.append("")
        return lines

    profile = module.get("material_profile", {})
    lines.extend(["### 材料画像", ""])
    rows = [
        ["资料形态", profile.get("material_type")],
        ["观察单位", profile.get("observation_unit")],
        ["原始/有效/排除", f"{text(profile.get('raw_count'))} / {text(profile.get('effective_count'))} / {text(profile.get('excluded_count'))}"],
        ["市场与语言", profile.get("market_language")],
        ["覆盖", profile.get("coverage")],
        ["完整性", profile.get("completeness")],
        ["允许用途", profile.get("allowed_use")],
        ["不能外推", profile.get("prohibited_use")],
    ]
    lines.extend(table(["项目", "说明"], rows))
    lines.append("")

    if module_id == "ecommerce" and "review_framework" in module:
        lines.extend(render_ecommerce_review(module["review_framework"], output))
        if module.get("qa_findings"):
            lines.extend(["### 购前问答", "", *bullets(module["qa_findings"]), ""])
    elif "source_framework" in module:
        for key, title, level, kind, block in validated_sections(module_id, module["source_framework"]):
            lines.extend([f"{'#' * level} {title}", ""])
            if block.get("summary"):
                lines.extend([text(block["summary"]), ""])
            for item in block.get("tables", []):
                lines.extend([*table(item["headers"], item["rows"]), ""])
            if block.get("chart"):
                chart = block["chart"]
                headers, rows = chart_table(key, chart)
                lines.extend([*table(headers, rows), ""])
                if output:
                    image = write_chart(output, module_id, key, kind, chart.get("title", title), chart)
                    lines.extend([f"![{title}]({image})", ""])
                lines.extend([chart_note(chart), ""])
            if block.get("evidence_refs"):
                lines.extend([f"证据 {refs(block['evidence_refs'])}", ""])
            if block.get("gap"):
                lines.extend([text(block["gap"]), ""])
    if "source_framework" in module or (module_id == "ecommerce" and "review_framework" in module):
        lines.extend(["### 本板块局限与待验证项", "",
                      *bullets(module.get("limitations", []) + module.get("next_validation", [])), ""])
        return lines

    visuals = module.get("visuals", [])
    for visual in visuals:
        lines.extend([f"### {text(visual.get('title'))}", ""])
        visual_rows = [
            [row.get("label"), row.get("display", row.get("value"))]
            for row in visual.get("rows", [])
        ]
        lines.extend(table(["项目", text(visual.get("metric"))], visual_rows))
        if visual.get("denominator"):
            lines.append(f"\n口径：{text(visual.get('denominator'))}。")
        if visual.get("multi_label"):
            lines.append("多标签可重叠，各项不可相加为 100%。")
        if visual.get("boundary"):
            lines.append(f"边界：{text(visual.get('boundary'))}。")
        lines.append("")

    lines.extend(["### 核心发现", ""])
    findings = module.get("findings", [])
    if not findings:
        lines.extend(["当前资料没有形成可交付的来源内发现。", ""])
    for index, finding in enumerate(findings, 1):
        lines.extend([f"#### {index}. {text(finding.get('title'))}", ""])
        lines.append(text(finding.get("claim")))
        if finding.get("pattern"):
            lines.append(f"\n**当前样本中的模式：** {text(finding.get('pattern'))}")
        lines.append(f"\n**证据：** {refs(finding.get('evidence_refs', []))}")
        lines.append(f"\n**决策或使用影响：** {text(finding.get('decision_effect'))}")
        if finding.get("counterevidence"):
            lines.append(f"\n**反例或替代解释：** {text(finding.get('counterevidence'))}")
        lines.append(f"\n**边界：** {text(finding.get('boundary'))}")
        if finding.get("next_step"):
            lines.append(f"\n**下一步：** {text(finding.get('next_step'))}")
        lines.append("")

    lines.extend(["### 来源内原子需求", ""])
    need_rows = []
    for need in module.get("needs", []):
        need_rows.append([
            need.get("need_id"), need.get("priority"), need.get("object_or_part"),
            need.get("attribute_or_state"), need.get("confirmation_question"),
            need.get("journey_stage"), need.get("user_consequence"),
            need.get("scope"), refs(need.get("evidence_refs", [])),
        ])
    lines.extend(table(
        ["需求ID", "优先级", "对象", "属性/状态", "确认问题", "阶段", "后果", "范围", "证据"],
        need_rows,
    ) or ["当前没有达到原子需求粒度的可排序项。"])
    lines.append("")

    summary = module.get("direct_summary", {})
    lines.extend(["### 直观小结", ""])
    lines.append(f"- **高频关注：** {text(summary.get('high_frequency'))}")
    lines.append(f"- **具体部件和信息：** {text(summary.get('parts_and_information'))}")
    lines.append(f"- **贯穿购买过程：** {text(summary.get('journey'))}")
    lines.append(f"- **Listing切入：** {text(summary.get('listing_entry'))}")
    lines.append(f"- **注意：** {text(summary.get('caution'))}")
    lines.append("")

    lines.extend(["### 本板块局限与待验证项", ""])
    lines.extend(bullets(module.get("limitations", [])))
    if module.get("next_validation"):
        lines.extend(["", "待验证："])
        lines.extend(bullets(module.get("next_validation", [])))
    lines.append("")
    return lines


def render_synthesis(synthesis: dict, start_number: int, requested: list[str]) -> list[str]:
    lines: list[str] = []
    number = start_number
    lines.extend([f"## {number}. 跨来源验证与消费者旅程", ""])
    signal_modules = [module for module in MODULE_ORDER if module in requested]
    signal_rows = []
    for need in synthesis.get("cross_source_needs", []):
        signals = need.get("source_signals", {})
        signal_rows.append([
            need.get("need_id"),
            need.get("confirmation_question"),
            *[SIGNAL_LABELS.get(signals.get(module), text(signals.get(module))) for module in signal_modules],
            SIGNAL_LABELS.get(need.get("overall_signal"), text(need.get("overall_signal"))),
            need.get("priority"),
            need.get("ranking_reason"),
        ])
    headers = ["需求ID", "用户确认问题"] + [MODULE_LABELS[module] for module in signal_modules] + ["综合信号", "优先级", "判断理由"]
    lines.extend(table(headers, signal_rows) or ["本次范围不足以形成跨来源矩阵。"])
    lines.append("")

    journey_rows = []
    for stage in synthesis.get("journey", []):
        journey_rows.append([
            stage.get("stage"), stage.get("user_question"),
            [MODULE_LABELS.get(item, item) for item in stage.get("supporting_modules", [])],
            stage.get("needs"), stage.get("return_trigger"),
        ])
    lines.extend(["### 消费者旅程", ""])
    lines.extend(table(["阶段", "用户要解决的问题", "支撑板块", "需求ID", "回跳触发"], journey_rows) or ["当前资料不足以建立旅程。"])
    lines.append("")
    number += 1

    lines.extend([f"## {number}. 购买前信息需求排序", ""])
    purchase_rows = []
    for row in synthesis.get("purchase_info_ranking", []):
        purchase_rows.append([
            row.get("rank"), row.get("priority"), row.get("need_id"), row.get("user_need"),
            row.get("user_question"), row.get("consequence"), refs(row.get("evidence_refs", [])),
            row.get("scope"), row.get("reason"), row.get("limitation"),
        ])
    lines.extend(table(
        ["排名", "优先级", "需求ID", "用户需要的信息", "确认问题", "缺失后果", "证据", "范围", "排序理由", "局限"],
        purchase_rows,
    ) or ["本次范围未要求或证据不足。"])
    lines.append("")
    number += 1

    lines.extend([f"## {number}. 安装和使用问题排序", ""])
    install_rows = []
    for row in synthesis.get("installation_use_ranking", []):
        install_rows.append([
            row.get("rank"), row.get("priority"), row.get("need_id"), row.get("user_need"),
            row.get("user_question"), row.get("consequence"), row.get("risk_type"),
            row.get("improvement"), refs(row.get("evidence_refs", [])), row.get("limitation"),
        ])
    lines.extend(table(
        ["排名", "优先级", "需求ID", "问题", "确认问题", "后果", "类型", "改善方式", "证据", "局限"],
        install_rows,
    ) or ["本次范围未要求或证据不足。"])
    lines.append("")
    number += 1

    lines.extend([f"## {number}. Listing 信息与证据映射", ""])
    listing_rows = []
    for row in synthesis.get("listing_map", []):
        listing_rows.append([
            row.get("need_id"), row.get("user_problem"), row.get("must_explain"),
            row.get("proof_required"), EVIDENCE_LABELS.get(row.get("evidence_status"), text(row.get("evidence_status"))),
            row.get("recommended_content"), row.get("touchpoints"), row.get("safe_boundary"),
        ])
    lines.extend(table(
        ["需求ID", "用户问题", "必须说明", "需要证明", "当前证据", "建议内容", "触点", "安全边界"],
        listing_rows,
    ) or ["本次没有形成 Listing 映射。"])
    lines.append("")
    number += 1

    lines.extend([f"## {number}. 意外发现、反例与冲突", ""])
    lines.extend(bullets(synthesis.get("surprises_and_conflicts", [])))
    lines.append("")
    number += 1

    lines.extend([f"## {number}. 证据缺口、验证建议与人工复核", "", "### 证据缺口", ""])
    lines.extend(bullets(synthesis.get("evidence_gaps", [])))
    lines.extend(["", "### 人工复核", ""])
    lines.extend(bullets(synthesis.get("human_review", [])))
    lines.extend(["", "### 综合分析限制", ""])
    lines.extend(bullets(synthesis.get("limitations", [])))
    lines.append("")
    return lines


def build(data: dict, output: Path | None = None) -> str:
    project = data.get("project", {})
    modules = data.get("modules", [])
    requested = project.get("requested_modules", [])
    synthesis = data.get("synthesis", {}) if "synthesis" in requested else {}
    lines = [f"# {text(project.get('category'))}消费者用户需求研究", ""]
    lines.extend(table(["项目", "说明"], [
        ["研究问题", project.get("decision_question")],
        ["市场", project.get("market")],
        ["语言", project.get("languages")],
        ["时间范围", project.get("date_range")],
        ["产品边界", project.get("product_boundaries")],
        ["品牌范围", project.get("brand_scope")],
        ["分析板块", [MODULE_LABELS.get(item, item) for item in requested]],
        ["分析日期", project.get("analysis_date", date.today().isoformat())],
    ]))
    lines.append("")

    lines.extend(["## 执行摘要", ""])
    executive = synthesis.get("executive_findings", [])
    if executive:
        for item in executive:
            decision = text(item.get("decision")).rstrip("。；; ")
            statement = text(item.get("statement")).rstrip("。；; ")
            lines.append(f"- **{text(item.get('title'))}：** {statement}。证据：{refs(item.get('evidence_refs', []))}。决策意义：{decision}。置信状态：{text(item.get('confidence'))}。")
    else:
        for module in modules:
            for finding in module.get("findings", [])[:2]:
                lines.append(f"- **{text(finding.get('title'))}：** {text(finding.get('claim'))}")
    if not lines[-1].startswith("-"):
        lines.append("- 当前资料不足以形成执行摘要。")
    lines.append("")

    lines.extend(["## 1. 研究范围、材料与方法", ""])
    scope_rows = []
    for module in modules:
        profile = module.get("material_profile", {})
        scope_rows.append([
            MODULE_LABELS.get(module.get("module_id"), module.get("module_id")),
            module.get("status"), profile.get("material_type"), profile.get("observation_unit"),
            f"{text(profile.get('raw_count'))} / {text(profile.get('effective_count'))}",
            profile.get("market_language"), profile.get("allowed_use"), profile.get("prohibited_use"),
        ])
    lines.extend(table(
        ["板块", "状态", "资料形态", "观察单位", "原始/有效", "市场/语言", "能回答什么", "不能外推什么"],
        scope_rows,
    ))
    lines.extend(["", "五类来源先独立分析，再按稳定需求 ID 做综合。不同来源的样本数量不相加；排序不使用虚构权重。", ""])

    module_number = 2
    module_order = list(dict.fromkeys(project.get("report_order", []) + MODULE_ORDER))
    order_by_id = {module_id: index for index, module_id in enumerate(module_order)}
    ordered_modules = sorted(modules, key=lambda item: order_by_id.get(item.get("module_id"), len(module_order)))
    for module in ordered_modules:
        lines.extend(render_module(module, module_number, output))
        module_number += 1

    if synthesis:
        lines.extend(render_synthesis(synthesis, module_number, requested))
        module_number += 6

    lines.extend([f"## {module_number}. 方法限制", ""])
    all_limits = []
    for module in modules:
        all_limits.extend(module.get("limitations", []))
    all_limits.extend(synthesis.get("limitations", []))
    lines.extend(bullets(list(dict.fromkeys(text(item) for item in all_limits))))
    lines.append("")
    module_number += 1

    lines.extend([f"## {module_number}. 证据索引", ""])
    evidence_rows = []
    quotes = []
    for item in data.get("evidence_index", []):
        evidence_id = text(item.get("evidence_id"))
        evidence_rows.append([
            f'<a id="evidence-{anchor(evidence_id)}"></a>{evidence_id}',
            MODULE_LABELS.get(item.get("module_id"), item.get("module_id")),
            item.get("source_file"), item.get("locator"), item.get("record_id"),
            item.get("evidence_level"), item.get("allowed_use"), item.get("prohibited_use"),
        ])
        if item.get("original_text"):
            quotes.append(item)
    lines.extend(table(
        ["证据ID", "板块", "文件", "定位", "记录ID", "等级", "允许用途", "禁止用途"],
        evidence_rows,
    ) or ["本次没有可展示的证据索引。"])
    if quotes:
        lines.extend(["", "### 代表原声", ""])
        for item in quotes:
            lines.append(f"#### {text(item.get('evidence_id'))}")
            lines.append("")
            lines.append(f"> {text(item.get('original_text'))}")
            if item.get("translation"):
                lines.append(f"\n中文：{text(item.get('translation'))}")
            lines.append(f"\n来源：{text(item.get('source_file'))}，{text(item.get('locator'))}。")
            if item.get("url"):
                lines.append(f"原链接：[{text(item.get('record_id'))}]({item.get('url')})。")
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def safe_name(value: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*]+', "_", value).strip(" .")
    return cleaned or "consumer-research"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("analysis")
    parser.add_argument("--output")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    analysis_path = Path(args.analysis).expanduser().resolve()
    with analysis_path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        parser.error("Analysis JSON must contain an object")

    if args.output:
        output = Path(args.output).expanduser().resolve()
    else:
        project = data.get("project", {})
        output_dir = Path(project.get("output_dir", analysis_path.parent))
        category = safe_name(text(project.get("category")))
        analysis_date = safe_name(text(project.get("analysis_date", date.today().isoformat())))
        output = output_dir / f"{category}_消费者用户需求研究_{analysis_date}.md"
    if output.exists() and not args.overwrite:
        output = unique_output(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(build(data, output), encoding="utf-8", newline="\n")
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

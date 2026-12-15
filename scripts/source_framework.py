"""Validate and draw the approved service, video, and forum report exhibits."""

from math import ceil
from textwrap import wrap
from urllib.parse import quote

from ecommerce_review import CHART_COLORS, donut, percent, rect, save_svg, svg_text


# Key, report heading, heading level, and chart type.
SECTIONS = {
    "customer_service": (
        ("sample", "样本概况", 3, None),
        ("returns", "平台退货原因", 3, "pie"),
        ("issues", "具体问题与使用环节", 3, None),
        ("priority", "售后信息需求优先级", 3, None),
    ),
    "video_voc": (
        ("sample", "样本与平台构成", 3, None),
        ("supply", "视频供给结构", 3, "paired_bar"),
        ("type_questions", "各类视频实际承接的问题", 4, None),
        ("watch_all", "观看目的与角色｜全量", 3, "pie"),
        ("watch_focus", "观看目的｜品类本体观众任务", 4, None),
        ("topics_all", "主要讨论主题｜全量", 3, "bar"),
        ("topics_focus", "核心讨论主题｜品类本体", 4, None),
        ("priority", "消费者需求优先级", 3, None),
    ),
    "forum_voc": (
        ("sample", "样本与证据等级", 3, None),
        ("journey", "用户路径", 3, None),
        ("themes", "主题结构｜已编码 E1", 3, "bar"),
        ("priority", "从论坛讨论到用户需求", 3, None),
    ),
}


def validated_sections(module_id, framework):
    if module_id not in SECTIONS or not isinstance(framework, dict):
        raise ValueError("source_framework requires a service, video, or forum module")
    definitions = SECTIONS[module_id]
    if framework.keys() - {entry[0] for entry in definitions}:
        raise ValueError("source_framework includes an unrecognized section")
    result = []
    for key, title, level, chart_type in definitions:
        block = framework.get(key)
        if not isinstance(block, dict):
            raise ValueError(f"missing section: {key}")
        if not any(block.get(field) for field in ("summary", "tables", "chart", "gap")):
            raise ValueError(f"empty section: {key}")
        tables = block.get("tables", [])
        if not isinstance(tables, list):
            raise ValueError(f"{key}.tables must be a list")
        for item in tables:
            if not isinstance(item, dict):
                raise ValueError(f"{key}.tables must contain objects")
            headers, rows = item.get("headers"), item.get("rows")
            if not isinstance(headers, list) or not headers or not isinstance(rows, list):
                raise ValueError(f"{key} requires table headers and rows")
            if any(not isinstance(row, list) or len(row) != len(headers) for row in rows):
                raise ValueError(f"{key} table row width differs from its headers")
        chart = block.get("chart")
        if key == "returns" and isinstance(chart, dict) and chart.get("multi_label"):
            chart_type = "bar"
        if chart_type:
            if chart is None and not block.get("gap"):
                raise ValueError(f"{key} requires chart data or an evidence gap")
            if chart is not None:
                validate_chart(key, chart_type, chart)
                if chart_type == "bar":
                    block = dict(block, chart=dict(chart, rows=sorted(
                        chart["rows"], key=lambda row: -row["counts"][0])))
        elif chart is not None:
            raise ValueError(f"{key} is a text or table section")
        result.append((key, title, level, chart_type, block))
    return result


def validate_chart(key, kind, chart):
    if not isinstance(chart, dict):
        raise ValueError(f"{key}.chart must be an object")
    if kind in {"pie", "paired_bar"} and chart.get("multi_label"):
        raise ValueError(f"{key} requires mutually exclusive chart categories")
    series, rows = chart.get("series"), chart.get("rows")
    slots = 2 if kind == "paired_bar" else 1
    if not isinstance(series, list) or len(series) != slots or not isinstance(rows, list) or not rows:
        raise ValueError(f"{key} needs {slots} chart series and at least one data row")
    for item in series:
        if (not isinstance(item, dict) or not item.get("label") or
                type(item.get("denominator")) is not int or item["denominator"] <= 0):
            raise ValueError(f"{key} chart denominators must be labeled positive integers")
    names = set()
    extra = chart.get("extra_headers", [])
    if not isinstance(extra, list):
        raise ValueError(f"{key}.chart.extra_headers must be a list")
    totals = [0] * slots
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("label"), str) or not row["label"].strip():
            raise ValueError(f"{key} has a missing chart category")
        if row["label"] in names:
            raise ValueError(f"{key} has a duplicate chart category")
        names.add(row["label"])
        ns, extra_values = row.get("counts"), row.get("extra", [])
        if not isinstance(ns, list) or len(ns) != slots or not isinstance(extra_values, list) or len(extra_values) != len(extra):
            raise ValueError(f"{key} has mismatching chart row widths")
        for i, (n, dataset) in enumerate(zip(ns, series)):
            if type(n) is not int or not 0 <= n <= dataset["denominator"]:
                raise ValueError(f"{key} has a count outside its denominator")
            totals[i] += n
    partition = kind in {"pie", "paired_bar"} or not chart.get("multi_label", False)
    denominators = [item["denominator"] for item in series]
    if partition and totals != denominators:
        raise ValueError(f"{key} mutually exclusive categories sum to {totals}, expected {denominators}")


def chart_table(key, chart):
    series = chart["series"]
    heading = "视频类型" if key == "supply" else "主题或类别"
    headers = [heading]
    for dataset in series:
        headers.extend([dataset["label"], f"占 {dataset['denominator']:,}"])
    rows = []
    for row in chart["rows"]:
        values = [row["label"]]
        for n, dataset in zip(row["counts"], series):
            values.extend([n, percent(n, dataset["denominator"])])
        rows.append(values + row.get("extra", []))
    return headers + chart.get("extra_headers", []), rows


def chart_note(chart):
    basis = "、".join(f"{item['label']}（n={item['denominator']:,}）" for item in chart["series"])
    policy = "一条记录可命中多项，各项比率可重叠。" if chart.get("multi_label") else "各类采用单一主标签。"
    return f"统计分母为{basis}。{policy}"


def draw_bars(path, title, chart):
    series, rows = chart["series"], chart["rows"]
    values = [[n / item["denominator"] for n, item in zip(row["counts"], series)] for row in rows]
    ceiling = max(0.1, ceil(max(max(row) for row in values) * 10) / 10)
    origin, width, y = 320, 420, 123
    shapes = [svg_text(28, 40, title, 25, 700)]
    for i, item in enumerate(series):
        side = 320 + 260 * i
        shapes.extend([rect(side, 69, 18, 11, CHART_COLORS[i]),
                       svg_text(side + 26, 81, f"{item['label']} · n={item['denominator']:,}", 15)])
    start = y
    for row, rates in zip(rows, values):
        labels = wrap(row["label"], width=18) or [row["label"]]
        shapes.extend(svg_text(origin - 15, y + 12 + i * 17, label, 15, align="end")
                      for i, label in enumerate(labels))
        for i, rate in enumerate(rates):
            top = y + i * 20
            length = width * rate / ceiling
            shapes.extend([rect(origin, top, f"{length:.1f}", 14, CHART_COLORS[i]),
                           svg_text(f"{origin + length + 8:.1f}", top + 13,
                                    f"{rate:.1%}（{row['counts'][i]:,}）", 14)])
        y += max(17 * len(labels), 20 * len(series)) + 12
    grid = []
    for n in range(round(ceiling * 10) + 1):
        x = origin + width * n / (ceiling * 10)
        grid.extend([rect(f"{x:.1f}", start - 8, 1, y - start, "#DDE7EB"),
                     svg_text(f"{x:.1f}", y + 15, f"{10*n}%", 13, align="middle")])
    note = "同一记录可命中多个主题。" if chart.get("multi_label") else "各项比例按图例所示分母分别计算。"
    save_svg(path, 900, y + 62, title, shapes[:1] + grid + shapes[1:] + [svg_text(28, y + 40, note, 15)])


def write_chart(output, module_id, section_key, kind, title, chart):
    directory = output.parent / f"{output.stem}_charts"
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{module_id}_{section_key}.svg"
    if kind == "pie":
        dataset = chart["series"][0]
        donut(path, title, [{"label": row["label"], "total": row["counts"][0]}
                           for row in chart["rows"] if row["counts"][0]], dataset["denominator"],
              dataset["denominator"], ring=False, sample_label=dataset["label"])
    else:
        draw_bars(path, title, chart)
    return quote(path.relative_to(output.parent).as_posix(), safe="/")

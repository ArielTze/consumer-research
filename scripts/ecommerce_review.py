"""Aggregate reviewed e-commerce labels and draw portable report figures."""

from collections import Counter, defaultdict
from html import escape
from math import cos, sin, tau
from pathlib import Path
from textwrap import wrap
from urllib.parse import quote


GROUPS = {"positive": "4–5 星", "negative": "1–2 星", "middle": "3 星", "unrated": "星级未知"}
CHART_COLORS = ("#12617C", "#2E849A", "#569BB0", "#BF5733", "#D48651", "#52826E", "#8699A2")


def rating_group(stars):
    if stars is None:
        return "unrated"
    if type(stars) is not int or not 1 <= stars <= 5:
        raise ValueError(f"invalid review stars: {stars!r}")
    return {1: "negative", 2: "negative", 3: "middle", 4: "positive", 5: "positive"}[stars]


def summarize(framework):
    """All counts use the unique review rows supplied by the semantic review."""
    if not isinstance(framework, dict):
        raise ValueError("review_framework must be an object")
    names = ("positive", "negative", "objects")
    definitions = {}
    for name in names:
        definitions[name] = {}
        for definition in framework.get(name, []):
            identifier = definition["id"]
            if not isinstance(identifier, str) or not identifier or identifier in definitions[name]:
                raise ValueError(f"empty or duplicate {name} id: {identifier!r}")
            if not isinstance(definition["label"], str) or not definition["label"].strip():
                raise ValueError(f"{name}.{identifier} requires a label")
            definitions[name][identifier] = definition

    reviews = framework["reviews"]
    if not isinstance(reviews, list) or not reviews:
        raise ValueError("reviews must be a nonempty list of deduplicated reviews")
    review_ids = set()
    group_counts = Counter()
    group_products = defaultdict(set)
    groups_with_outcomes = Counter()
    mentions = {name: defaultdict(Counter) for name in names}
    product_coverage = {name: defaultdict(set) for name in names}
    blocked_counts = Counter()
    checked_objects = Counter()
    for review in reviews:
        identifier = review["review_id"]
        if not isinstance(identifier, str) or not identifier.strip() or identifier in review_ids:
            raise ValueError(f"empty or duplicate review id: {identifier!r}")
        review_ids.add(identifier)
        group = rating_group(review.get("stars"))
        group_counts[group] += 1
        product = str(review.get("asin") or "").strip()
        if product:
            group_products[group].add(product)

        labels = {}
        for name in names:
            values = review.get(name, [])
            if not isinstance(values, list):
                raise ValueError(f"{identifier}.{name} must be a list")
            labels[name] = set(values)
            unknown = labels[name] - definitions[name].keys()
            if unknown:
                raise ValueError(f"{identifier}.{name} has undefined labels: {', '.join(sorted(unknown))}")
            if name != "objects" and labels[name] and name != group:
                raise ValueError(f"{identifier}.{name} does not match its star group")
            for label in labels[name]:
                mentions[name][label][group] += 1
                if product:
                    product_coverage[name][label].add(product)
        if group in ("positive", "negative") and labels[group]:
            groups_with_outcomes[group] += 1
        if "blocked_objects" in review:
            blocked = review["blocked_objects"]
            if not isinstance(blocked, list) or not set(blocked) <= labels["objects"]:
                raise ValueError(f"{identifier}.blocked_objects must be a subset of objects")
            checked_objects.update(labels["objects"])
            blocked_counts.update(set(blocked))

    result = {"counts": group_counts, "products": group_products, "covered": groups_with_outcomes}
    for name in names:
        result[name] = sorted(
            [
                dict(definition, counts=mentions[name][identifier],
                     total=sum(mentions[name][identifier].values()),
                     asins=len(product_coverage[name][identifier]),
                     blocked=blocked_counts[identifier], checked=checked_objects[identifier])
                for identifier, definition in definitions[name].items()
                if mentions[name][identifier]
            ],
            key=lambda row: -row["total"],
        )
    return result


def percent(count, denominator):
    return f"{count / denominator:.1%}" if denominator else "—"


def svg_text(x, y, text, size=16, weight=400, align="start"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
            f'text-anchor="{align}">{escape(str(text))}</text>')


def rect(x, y, width, height, color):
    return f'<rect x="{x}" y="{y}" width="{width}" height="{height}" fill="{color}"/>'


def save_svg(path, width, height, title, content):
    document = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img">',
        f"<title>{escape(title)}</title>",
        rect(0, 0, width, height, "#FFFFFF"),
        '<g fill="#142B39" font-family="Microsoft YaHei, PingFang SC, Noto Sans CJK SC, sans-serif">',
        *content,
        "</g></svg>",
    ]
    path.write_text("\n".join(document) + "\n", encoding="utf-8")


def donut(path, title, rows, group_total, covered, *, ring=True, sample_label=""):
    total = sum(row["total"] for row in rows)
    subtitle = (f"本组 {group_total} 条评论 · 覆盖 {covered} 条 · {total} 次主题提及" if ring
                else f"{sample_label} · 基数 {group_total:,}")
    canvas = [svg_text(30, 42, title, 26, 700),
              svg_text(30, 71, subtitle)]
    y = 110
    angle = -tau / 4
    center_x, center_y, radius = 190, 236, 131
    for index, row in enumerate(rows):
        color = CHART_COLORS[index % len(CHART_COLORS)]
        share = row["total"] / total
        if share == 1:
            canvas.append(f'<circle cx="{center_x}" cy="{center_y}" r="{radius}" fill="{color}"/>')
        else:
            end = angle + tau * share
            start_x, start_y = center_x + radius * cos(angle), center_y + radius * sin(angle)
            end_x, end_y = center_x + radius * cos(end), center_y + radius * sin(end)
            canvas.append(
                f'<path d="M {center_x} {center_y} L {start_x:.2f} {start_y:.2f} '
                f'A {radius} {radius} 0 {int(share > 0.5)} 1 {end_x:.2f} {end_y:.2f} Z" '
                f'fill="{color}" stroke="white" stroke-width="2"/>'
            )
            angle = end
        label_lines = wrap(row["label"], width=25) or [row["label"]]
        canvas.append(rect(365, y - 12, 17, 12, color))
        canvas.extend(svg_text(394, y + line * 20, label) for line, label in enumerate(label_lines))
        canvas.append(svg_text(865, y, f"{row['total']} 次 · {percent(row['total'], total)}", align="end"))
        y += max(34, 20 * len(label_lines) + 12)
    if ring:
        canvas.extend([
            f'<circle cx="{center_x}" cy="{center_y}" r="70" fill="white"/>',
            svg_text(center_x, center_y + 5, total, 38, 700, "middle"),
            svg_text(center_x, center_y + 29, "主题提及次", 16, align="middle"),
        ])
    footer = max(400, y)
    note = ("同一评论可提及多个主题。图例占比的分母是图中全部主题提及次数。" if ring
            else "每条记录归入一个类别。图例占比以全部记录为分母。")
    canvas.append(svg_text(30, footer, note))
    save_svg(path, 900, footer + 28, title, canvas)


def object_bars(path, rows, counts):
    colors = ("#227B99", "#C25532", "#91A5AD", "#B38A50")
    groups = [(name, label, color) for (name, label), color in zip(GROUPS.items(), colors) if counts[name]]
    title = "具体讨论对象的星级分层"
    content = [svg_text(30, 42, title, 26, 700)]
    for index, (name, label, color) in enumerate(groups):
        x = 312 + 140 * index
        content.extend([rect(x, 63, 15, 11, color), svg_text(x + 22, 73, f"{label} · {counts[name]} 条", 15)])

    y = 103
    scale = 480 / max(row["total"] for row in rows)
    for row in rows:
        label_lines = wrap(row["label"], width=17) or [row["label"]]
        for line, label in enumerate(label_lines):
            content.append(svg_text(285, y + 16 + line * 19, label, 15, align="end"))
        x = 300
        for name, _, color in groups:
            width = scale * row["counts"][name]
            if width:
                content.append(rect(f"{x:.2f}", y, f"{width:.2f}", 20, color))
                x += width
        content.append(svg_text(f"{x + 9:.2f}", y + 16, row["total"], 16, 700))
        y += max(34, 19 * len(label_lines) + 10)
    content.append(svg_text(30, y + 10, "横向长度为去重评论数。同一评论可出现在不同对象中。"))
    save_svg(path, 900, y + 36, title, content)


def write_figures(summary, output):
    if not any(summary[key] for key in ("positive", "negative", "objects")):
        return {}
    directory = output.parent / f"{output.stem}_charts"
    directory.mkdir(parents=True, exist_ok=True)
    charts = {}
    for name, title in (("positive", "正向价值的提及构成"), ("negative", "失败环节的提及构成")):
        if summary[name]:
            path = directory / f"{name}.svg"
            donut(path, title, summary[name], summary["counts"][name], summary["covered"][name])
            charts[name] = quote(path.relative_to(output.parent).as_posix(), safe="/")
    if summary["objects"]:
        path = directory / "objects.svg"
        object_bars(path, summary["objects"], summary["counts"])
        charts["objects"] = quote(path.relative_to(output.parent).as_posix(), safe="/")
    return charts

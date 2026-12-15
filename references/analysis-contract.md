# `analysis.json` 契约

`analysis.json` 是 AI 语义分析与确定性 Markdown 渲染之间的交接文件。它不是额外交付要求；默认保存在 `processed/`，最终用户交付仍是 Markdown。

## 顶层

```json
{
  "schema_version": "1.0",
  "project": {},
  "modules": [],
  "synthesis": {},
  "evidence_index": []
}
```

## `project`

必需：`category`、`decision_question`、`requested_modules`。建议：`market`、`languages`、`date_range`、`product_boundaries`、`brand_scope`、`source_paths`、`analysis_date`、`analyst`。用户明确要求来源排序时写入 `report_order`，其余来源按默认顺序补齐。

## `modules[]`

每个元素对应一个来源：

```json
{
  "module_id": "ecommerce",
  "status": "complete",
  "material_profile": {
    "material_type": "评论与问答",
    "observation_unit": "单条评论或问答",
    "raw_count": 100,
    "effective_count": 88,
    "excluded_count": 12,
    "market_language": "US / en-US",
    "coverage": "3 ASIN",
    "completeness": "review_id 与原文完整",
    "allowed_use": "来源内主题与购买问题",
    "prohibited_use": "市场份额或故障率"
  },
  "findings": [],
  "needs": [],
  "visuals": [],
  "direct_summary": {},
  "limitations": [],
  "next_validation": []
}
```

`status` 使用 `complete`、`partial`、`missing_source` 或 `parse_failed`。后两种状态可以没有 findings/needs，但必须说明限制。

### `findings[]`

必需：`finding_id`、`title`、`claim`、`evidence_refs`、`decision_effect`、`boundary`。可选：`pattern`、`counterevidence`、`next_step`、`confidence`。

### `needs[]`

必需：`need_id`、`parent_theme`、`object_or_part`、`attribute_or_state`、`confirmation_question`、`journey_stage`、`user_consequence`、`scope`、`evidence_refs`、`detail_status`。可选：`priority`、`frequency_status`、`consequence_severity`、`listing_touchpoints`。

### `visuals[]`

便携的 Markdown 数据卡，不要求外部绘图库：

```json
{
  "title": "明确结果的负评主题覆盖",
  "metric": "覆盖评论数",
  "denominator": "88条有效负评",
  "multi_label": true,
  "rows": [{"label": "接口位置不一致", "value": 21, "display": "21/88"}],
  "boundary": "多标签，可重叠；不等于缺陷率"
}
```

### `direct_summary`

固定字段：`high_frequency`、`parts_and_information`、`journey`、`listing_entry`、`caution`。

## 电商评论四段报告

当电商模块包含逐条评论且要求完整评论分析，在 `modules[]` 的 `ecommerce` 对象中添加 `review_framework`。既有 `findings` 和 `needs` 继续用于执行摘要和跨来源综合。只有问答或聚合数据时，继续使用 `findings`、`needs` 和 `visuals`。

```json
{
  "reviews": [
    {"review_id": "R1", "stars": 5, "asin": "ASIN-A", "positive": ["fit"], "objects": ["mount"], "blocked_objects": []},
    {"review_id": "R2", "stars": 2, "asin": "ASIN-B", "negative": ["closure"], "objects": ["mount"], "blocked_objects": ["mount"]},
    {"review_id": "R3", "stars": 3, "asin": "ASIN-A", "objects": ["mount"]},
    {"review_id": "R4", "stars": null}
  ],
  "positive": [
    {"id": "fit", "label": "原位贴合", "detail": "买家称壳体可放回原位。", "evidence_refs": ["E-EC-01"]}
  ],
  "negative": [
    {"id": "closure", "label": "上盖卡扣无法锁紧", "detail": "壳体能落位，上盖未能锁定。", "evidence_refs": ["E-EC-02"]}
  ],
  "objects": [{"id": "mount", "label": "安装点与锁扣", "evidence_refs": ["E-EC-01", "E-EC-02"]}],
  "conclusions": {
    "positive": "装入原位是明确的正向体验。",
    "negative": "卡点出现在合盖固定。",
    "objects": "壳体落位和锁扣固定是两项检查。",
    "gtm": "先做实车核对，再更新固定点与锁扣实拍。"
  },
  "actions": [
    {"priority": "P0", "issue": "锁扣卡滞", "work": "按 SKU 补拍锁扣与就位状态",
     "validation": "核验新旧壳体与锁扣尺寸，记录成功和失败装车案例", "evidence_refs": ["E-EC-02"]}
  ]
}
```

- 一条 `reviews[]` 对应一个去重 Review ID。只有星级的评论留在表中，不填主题。未知星级填 `null`，只编码对象。ASIN 无法辨认时留空。复核未完成的记录应在材料画像中说明。
- `positive` 标签只填在 4–5 星评论中，`negative` 只填在 1–2 星评论中。各组分母含未命中结果主题的记录。全星级对象分层接受所有评论。相同 ID 在一条记录内出现多次只计一次。
- `blocked_objects` 是该评论中明确阻断安装或使用的对象 ID 子集。已核查但未见受阻时填空数组，未核查时省略。表格会给出已核查覆盖。
- 结论中的具体比例和定性摘要应与生成表核对。`evidence_refs` 引用 `evidence_index`，保留工作表或原评论定位。问答独立写为同一模块的 `qa_findings` 列表，引用原问答证据。
- `build_report.py` 在 Markdown 旁生成同名 `_charts/` 文件夹。环图只使用有量化支持的结果标签，分层条形图使用各对象的评论数。

## 客服、视频、论坛成稿结构

在对应来源对象中填写 `source_framework`，继续保留 `findings` 与 `needs` 供摘要及跨来源综合。以下键由生成器按固定顺序排版。

| 板块 | 小节键 | 图形 |
| --- | --- | --- |
| `customer_service` | `sample`、`returns`、`issues`、`priority` | `returns` 为退货原因饼图。只有重叠标签时使用条形图。 |
| `video_voc` | `sample`、`supply`、`type_questions`、`watch_all`、`watch_focus`、`topics_all`、`topics_focus`、`priority` | `supply` 为视频与评论占比并列横条图，`watch_all` 为全量任务与角色饼图，`topics_all` 为全量主题横条图。 |
| `forum_voc` | `sample`、`journey`、`themes`、`priority` | `themes` 为已编码 E1 主题提及率横条图。 |

每节可用 `summary`（正文）、`tables`（数组，每项含 `headers` 和等宽 `rows`）、`evidence_refs`、`gap`。指定出图的小节填写 `chart`，数据缺失时填具体 `gap`。下面是 `video_voc.source_framework.supply.chart` 的例子。各行只提供整数计数，比例、表头分母、图例和图形由脚本统一生成。

```json
{
  "title": "视频供给与评论分布",
  "series": [
    {"label": "入选视频数", "denominator": 10},
    {"label": "全量评论与回复数", "denominator": 25}
  ],
  "extra_headers": ["有评论的视频数"],
  "rows": [
    {"label": "拆装", "counts": [6, 20], "extra": [4]},
    {"label": "诊断", "counts": [4, 5], "extra": [2]}
  ]
}
```

饼图和并列占比图的各组类别须与对应分母对齐，例如“其余”“无任务”“未知”均作为正常类别保留。单组条形图只填一个序列。论坛多标签图设置 `multi_label: true`，每项计数不超过已编码 E1 条数，合计可以超过该数。可用 `extra_headers` / `extra` 添加独立视频、主题覆盖等校核列。图表、Markdown 表和括号百分比共用一组数值。章节手写的数字也要与生成表核对。

## `synthesis`

选择 `synthesis` 时包含：

```text
executive_findings[]
cross_source_needs[]
journey[]
purchase_info_ranking[]
installation_use_ranking[]
listing_map[]
surprises_and_conflicts[]
evidence_gaps[]
human_review[]
limitations[]
```

`cross_source_needs[]` 复用原子需求字段，增加 `merged_from`、`source_signals`、`overall_signal`、`frequency_status`、`consequence_severity`、`priority`、`ranking_reason`。`source_signals` 的值只允许 `strong`、`medium`、`weak`、`not_observed`、`conflicted`。

两张排序表至少含 `rank`、`need_id`、`priority`、`user_need`、`user_question`、`consequence`、`evidence_refs`、`scope`、`reason`、`limitation`；安装表可增加 `improvement` 和 `risk_type`。

`listing_map[]` 至少含 `need_id`、`user_problem`、`must_explain`、`proof_required`、`evidence_status`、`recommended_content`、`touchpoints`、`safe_boundary`。

## `evidence_index[]`

必需：`evidence_id`、`module_id`、`source_file`、`locator`、`record_id`、`evidence_level`、`allowed_use`。可选：`original_text`、`translation`、`url`、`market_language`、`product_scope`、`journey_stage`、`prohibited_use`。

原文含个人信息时先脱敏。引用外语时 `original_text` 与 `translation` 同时存在。所有 findings、needs 和 synthesis 中的 `evidence_refs` 必须指向本索引。

完整可运行示例见 `assets/analysis-template.json`。完成后运行：

```text
python scripts/validate_analysis.py processed/analysis.json
python scripts/build_report.py processed/analysis.json --output outputs/report.md
```

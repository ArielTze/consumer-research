# Consumer Research Skill

一个面向 Codex/Agent Skills 的用户需求研究 Skill。输入品类名称、已采集资料、要分析的板块和目标问题，即可按需分析客服、电商评论、视频 VOC、论坛 VOC、Google 搜索，并生成证据可追溯的 Markdown 报告。

## 适用场景

- 单独分析某一来源的 VOC；
- 比较五类来源在消费者旅程中的不同作用；
- 排列购买前信息需求与安装/使用问题；
- 把用户需求映射到标题、主图、适配表、五点、A+、FAQ、说明书和客服话术；
- 识别需要产品、法规、测试或服务团队补齐的证据。

本 Skill 默认分析用户已经采集的资料，不自动抓取平台数据，也不从品牌现有卖点反推用户需求。

## 安装

把整个 `consumer-research` 目录复制或克隆到 Codex 的 Skills 目录，保留 `SKILL.md`、`references/`、`scripts/`、`assets/` 和 `agents/` 的相对位置。

```text
~/.codex/skills/consumer-research/
```

脚本需要 Python 3.10 或更高版本，仅使用标准库。安装后重新打开 Codex 聊天，在提示词里输入 `$consumer-research`，并给出本次品类、资料与分析范围。

## 上传资料与调用示例

分析开始前，先把本次品类的资料打包上传到当前 Codex 聊天，例如上传一个 ZIP。然后告诉 Codex 品类、要分析的板块和想得到的结论。Codex 会从资料包的目录、文件名、表头和内容识别来源，你无需逐项标记文件位置。下列示例可直接复制，按需替换品类和研究重点。

### 1. 客服

```text
使用 $consumer-research 分析已上传的空气悬挂减振器客诉资料。请统计目标市场全量有效退货并画原因饼图，再分别用买家备注与带图工单下钻到部件和问题环节。用 Markdown 交付售后信息优先级和脱敏案例。
```

### 2. 电商评论与问答

```text
使用 $consumer-research 分析已上传的空气悬挂减振器电商评论与问答。请找出用户为什么选购、哪些安装或使用结果符合预期、常见失败发生在哪一步，并建议商品页优先补充哪些具体信息。用 Markdown 交付，保留对应的评论或问答证据。
```

```text
使用 $consumer-research 分析已上传的 Amazon BSR 全量评论。先统计好评、负评、中评的主题和 ASIN 覆盖，再按正面价值、失败环节、具体对象拆解、品牌 GTM 行动给出四项结论。请保留数量、占比、代表原声和验证要求，并把两张环图和一张星级分层条形图嵌入 Markdown。
```

### 3. 视频 VOC

```text
使用 $consumer-research 分析已上传的空气悬挂减振器全量视频评论。请先统计各平台及视频类型的构成，再看全量观看目的和讨论主题，并单列品类本体的任务与具体问题。用 Markdown 交付，配供给并列条形图、任务饼图和主题条形图，附评论数、独立视频覆盖与来源原声。
```

### 4. 论坛 VOC

```text
使用 $consumer-research 分析已上传的空气悬挂减振器论坛讨论。请单列完整 E1、已编码 E1 与 E2/E3 线索，梳理发现问题到修换、安装和验证的路径。用 Markdown 交付已编码 E1 的主题提及率条形图、独立帖覆盖、优先级和原声。
```

### 5. Google 搜索

```text
使用 $consumer-research 分析已上传的空气悬挂减振器 Google 搜索资料。请梳理用户从哪些搜索问题进入，分别想解决什么问题，以及购买前和安装后有哪些信息缺口。用 Markdown 交付，分别呈现 Trends 相对热度和查询意图。
```

### 6. 综合分析

```text
使用 $consumer-research 汇总资料包里已有的空气悬挂减振器分板块分析与证据。请比较各来源对同一需求的支持和分歧，输出消费者旅程、购买前信息优先级、安装使用问题优先级和 Listing 建议。用 Markdown 交付，并说明证据缺口。
```

### 完整分析

```text
使用 $consumer-research 对已上传的空气悬挂减振器资料做完整分析。请按电商评论、客服客诉、视频 VOC、论坛 VOC 和 Google 搜索的顺序分析，再做综合总结。交付一份带嵌入图和证据索引的 Markdown，包含消费者旅程、购买前与安装使用问题优先级、Listing 建议和待补证清单。
```

## 目录

```text
consumer-research/
├── SKILL.md
├── agents/openai.yaml
├── references/
│   ├── input-and-project.md
│   ├── evidence-contract.md
│   ├── runtime-and-state.md
│   ├── analysis-contract.md
│   └── modules/
│       ├── customer-service.md
│       ├── ecommerce.md
│       ├── video-voc.md
│       ├── forum-voc.md
│       ├── google-search.md
│       └── synthesis.md
├── scripts/
│   ├── prepare_project.py
│   ├── inventory_inputs.py
│   ├── profile_records.py
│   ├── validate_analysis.py
│   ├── build_report.py
│   ├── ecommerce_review.py
│   ├── source_framework.py
│   └── batch_records.py
└── assets/
    ├── analysis-template.json
    └── report-template.md
```

## 工作方式

1. `SKILL.md` 只识别任务、建立项目卡和路由模块。
2. 本次选中的模块才读取对应指南，控制上下文和分析时间。
3. 脚本完成文件盘点、结构画像、契约检查和 Markdown 渲染。
4. AI 完成逐条语义理解、需求下钻、证据强弱判断和综合解释。
5. 最终报告同时保留结论、证据、边界、反例和人工复核项。

## 输出精度

每个来源至少包含材料画像、3—5 项核心发现、稳定需求 ID、具体对象/属性、确认问题、未满足后果、适用范围、证据定位、直观小结和局限。综合模块另外输出跨来源矩阵、消费者旅程、购买前信息排序、安装使用问题排序、Listing 触点映射、证据缺口和人工复核清单。

| 板块 | 统计范围 | 默认图形 |
| --- | --- | --- |
| 电商评论 | 全量去重评论，按星级与对象分层 | 正负面环图各一张，星级堆叠条形图 |
| 客服客诉 | 目标范围全量有效退货，备注与工单分别下钻 | 退货原因饼图 |
| 视频 VOC | 全量评论和回复，另列品类本体的任务与主题 | 供给并列条形图、全量任务饼图、全量主题条形图 |
| 论坛 VOC | 全量资料分级盘点，以已编码 E1 计算正式频次 | E1 主题提及率条形图 |

图表保存在 Markdown 旁的同名 `_charts/` 目录。分享时一起保留该目录。批量处理用稳定记录 ID 和内容指纹复用已核读结果，表格与图形从同一份计数生成。

## 许可证

MIT

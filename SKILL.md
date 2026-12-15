---
name: consumer-research
description: 分析用户已采集的客服、电商评论与问答、视频评论、论坛原声和 Google 搜索资料，按需完成单一来源 VOC 或跨来源用户需求研究，并生成证据可追溯的 Markdown 报告。用于品类用户分析、购买前信息需求、安装使用问题、Listing 信息优先级和证据缺口研究；不用于未经请求的数据抓取、品牌能力证明或销量预测。
license: MIT
---

# 消费者用户需求研究

把用户已准备的五类资料转化为可追溯、可排序、可用于 Listing 决策的用户需求。入口只负责路由；只读取本次需要的模块规则，避免把全部方法同时装入上下文。

## 成功条件

- 只分析用户指定的板块和资料范围；原始资料保持只读。
- 每项核心判断可回到文件、工作表/页码、记录 ID 或原链接。
- 五类来源先独立分析；只有用户要求综合时才跨来源归并。
- 最终需求下钻到具体对象、属性/状态、确认问题、后果和适用范围。
- 最终交付为 Markdown；证据不足时明确缺口，不补猜。

## 用户最少需要提供

1. 品类名称。
2. 本次要分析的板块，或直接说“完整分析”。
3. 在当前聊天上传本次品类的资料包。Codex 自行识别附件及其中各板块的资料。
4. 希望报告回答的问题或最终输出重点。

市场、语言、时间、品牌范围和产品子分类可从资料稳定判断时直接记录。只有缺失值会实质改变结果时才提问。详细输入方式见 [references/input-and-project.md](references/input-and-project.md)。

## 板块路由

| 用户表述 | `module_id` | 必须读取 |
|---|---|---|
| 客服、售前、售后、退货、工单 | `customer_service` | [references/modules/customer-service.md](references/modules/customer-service.md) |
| Amazon/电商评论、问答、评价 | `ecommerce` | [references/modules/ecommerce.md](references/modules/ecommerce.md) |
| 视频评论、YouTube/TikTok VOC | `video_voc` | [references/modules/video-voc.md](references/modules/video-voc.md) |
| 论坛、Reddit、社区讨论 | `forum_voc` | [references/modules/forum-voc.md](references/modules/forum-voc.md) |
| Google Trends、联想、PAA、相关搜索 | `google_search` | [references/modules/google-search.md](references/modules/google-search.md) |
| 综合洞察、优先级、旅程、Listing 映射、最终报告 | `synthesis` | [references/modules/synthesis.md](references/modules/synthesis.md) |

完整分析依次运行五个来源板块和综合分析，汇总为一份 Markdown。单做综合时复用资料包内或同一项目中已有的分板块分析与可追溯证据。

开始任何分析前读取 [references/evidence-contract.md](references/evidence-contract.md)。需要创建项目、复用进度或生成文件时，再读取 [references/runtime-and-state.md](references/runtime-and-state.md)。不要读取未被本次请求选中的模块指南。

## 默认工作流

1. 按 [资料包接收规则](references/input-and-project.md#4-文件接收) 盘点当前附件，识别所选板块的资料。建立项目卡，记录品类、决策问题、模块、市场/语言、时间、子分类及内部输入和输出路径。
2. 运行 `scripts/prepare_project.py` 建立项目配置；运行 `scripts/inventory_inputs.py` 生成资料清单。表格较多时运行 `scripts/profile_records.py`，先用字段、行数、缺失和分布画像缩小需要精读的范围。
3. 核对文件完整性、观察单位、去重键、原始/有效样本、排除原因和证据等级。读取失败写成 `collection_failed` 或 `parse_failed`，不得写成零。
4. 按所选模块的样本口径和成稿结构先量化，再解释。电商用全量去重评论，客服分别统计全量有效退货、备注和工单，视频全量与本体下钻并列，论坛用已编码 E1 计算主题提及率。保留可回查的原子需求、证据和局限。
5. 只有选择 `synthesis` 时，沿稳定 `need_id` 做跨来源验证、消费者旅程、两类需求排序和 Listing 触点映射。不同来源的数量不得相加。
6. 把分析写入 `analysis.json`，运行 `scripts/validate_analysis.py`。修复错误后，用 `scripts/build_report.py` 生成 Markdown。
7. 复核记录守恒、子集、分母、图文一致、引用和反例。报告与图形用相对路径交付。已有报告保留，必要时生成新版本。

## 不可放宽的规则

- 不因用户提供的是汇总资料就假装拥有逐条原声；不因部分记录没有原声就丢弃可追溯的结构化案例。
- 不把售后投诉频率、论坛回复数、评论点赞、视频播放、评论量或搜索联想槽位解释成用户人数、市场份额、故障率或购买优先级。
- 不把 `结构、质量、适配、安装、性能、耐用、包装、服务`直接作为最终需求项。
- 区分高频问题与低频高后果问题；不使用虚构权重制造总分。
- 用户需求排序早于品牌证据核查。没有 SKU、测试、法规或服务证据时，只能写“品牌需证明什么”，不能写成现有卖点。
- 外语原声保留原文和中文翻译。客服资料在交付中移除姓名、邮箱、电话、完整订单号、VIN、地址和物流号。
- 默认只使用用户给定资料。联网、补采或调用付费接口前，先说明缺口、市场、关键词/来源和用途，并取得用户明确授权。

## 输出

默认文件名：`[品类]_消费者用户需求研究_[YYYY-MM-DD].md`。单板块任务可以使用更具体的名称。

四个来源的成稿默认顺序为电商评论、客服客诉、视频 VOC、论坛 VOC，依次嵌入模块规定的图表。Google 搜索和综合按用户要求加入；用户明确指定顺序时照其顺序。交付 Markdown 和同名 `_charts/` 图形目录。报告与综合结构见 [综合报告指南](references/modules/synthesis.md)，数据字段见 [分析契约](references/analysis-contract.md)，大批次与复用见 [运行规则](references/runtime-and-state.md)。

## 脚本边界

脚本只做确定性工作：建立项目、盘点文件、解析表格结构、检查契约和渲染 Markdown。脚本不决定主题含义、信号强弱、优先级或商业结论；这些必须由证据和人工复核决定。

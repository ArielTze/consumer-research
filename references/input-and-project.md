# 输入、范围与项目卡

## 1. 最小输入

接受自然语言，不要求用户填写固定表单。至少识别：

| 字段 | 必需 | 说明 |
|---|---:|---|
| `category` | 是 | 产品家族或研究对象 |
| `requested_modules` | 是 | `customer_service`、`ecommerce`、`video_voc`、`forum_voc`、`google_search`、`synthesis` |
| 品类资料包 | 是 | 上传到当前聊天。Codex 识别各来源并在内部登记 `source_paths`。单做综合时也可复用同一项目的已有分析 |
| `decision_question` | 是 | 报告最终要支持的决定或回答的问题 |
| `market`、`languages` | 否 | 能从资料稳定判断时直接记录；不能判断则标 `unknown` |
| `date_range` | 否 | 资料采集或观察周期 |
| `product_boundaries` | 否 | 必须分开的产品形态、系统、技术或 SKU |
| `brand_scope` | 否 | 本品牌、竞品或两者 |
| `output_path` | 否 | 默认使用项目目录下 `outputs/` |

只询问会改变分析方向的缺失项。例如，用户同时给出美国和德国资料但未说明要比较还是合并时必须确认；文件里缺少某条评论的语言字段则直接标记未知，不必阻塞。

## 2. 板块别名

```text
customer_service: 客服、售前、售后、客诉、工单、退货、退款
ecommerce: Amazon、电商、Listing评论、问答、review、Q&A
video_voc: 视频VOC、YouTube评论、TikTok评论、视频回复
forum_voc: 论坛、Reddit、社区、thread、discussion
google_search: Google、Trends、PAA、自动联想、related queries
synthesis: 综合、总结、优先级、旅程、Listing、GTM、报告
```

## 3. 项目目录

```text
项目目录/
├── project-config.json
├── .consumer-research/
│   ├── state.json
│   └── logs/
├── raw/                 # 用户资料或其只读引用；不覆盖
├── processed/
│   ├── input-manifest.json
│   ├── data-profile.json
│   └── analysis.json
└── outputs/
    └── [品类]_消费者用户需求研究_[日期].md
```

原始资料可以保留在外部目录。`project-config.json`只保存路径，不复制、不移动、不修改源文件。

## 4. 文件接收

1. 优先查看当前聊天上传的品类资料包。压缩包先列清单，将本次所需文件解包到独立工作目录，保留包内相对路径和原始附件。仅读取资料文件。
2. 根据目录、文件名、工作表名、表头和少量样本内容归属来源。混合目录按文件识别。一份工作簿含多个来源时，按工作表识别，并在分析与证据索引中保留表名。
3. 由 Codex 把确认的内部路径传给 `prepare_project.py`。一个板块含多个独立文件时，重复传入该板块的 `--source MODULE=PATH`。优先按可明确归属的目录或文件登记。
4. 有资料无法归属、读取或缺失时，记录对应板块及原因，继续分析其余可用资料。仅当歧义会实质改变结果且无法通过内容判断时，请用户确认具体范围。

优先处理 `.xlsx`、`.csv`、`.tsv`、`.json`、`.jsonl`、`.md`、`.txt`、`.docx`、`.pdf`。对图片或扫描件，记录 OCR 状态和可追溯页码。

同一目录可能含结果文件和原始文件。依据文件名、字段、目录说明和用户描述区分，不能把 AI 旧结论当成新的用户原声。旧报告可作为“已有分析”，但关键结论仍需回到原记录。

## 5. 项目卡

分析前在内部形成：

```text
品类：
决策问题：
请求板块：
市场与语言：
时间范围：
产品边界：
品牌范围：
资料包及 Codex 识别的各板块文件：
输出路径：
本次不包含：
```

若用户明确要求一次完成，直接执行；不要机械设置多轮确认。任务很大或资料口径冲突时，可以先交付资料盘点和待确认项，再继续分析。

# 运行、状态与成本规则

## 原始资料与版本

- 原始文件只读；不得覆盖、清洗后回写或改名。
- 新分析写入 `processed/analysis.json`，报告写入 `outputs/`。
- 已存在同名报告时增加日期时间或版本号。
- 记录输入文件的路径、大小、修改时间和 SHA-256，便于判断资料是否变化。

## 状态值

统一使用：

| 值 | 含义 |
|---|---|
| `not_started` | 尚未处理 |
| `in_progress` | 正在处理 |
| `complete` | 已完成且通过检查 |
| `partial` | 部分资料或部分字段可用 |
| `missing_source` | 用户未提供该来源 |
| `parse_failed` | 文件存在但解析失败 |
| `not_available` | 来源无法提供该字段 |
| `not_applicable` | 字段对当前记录无意义 |
| `not_reviewed` | 需要语义判断但尚未复核 |

数值 `0` 只用于资料明确显示真实为零的情况。

## 复用

开始时读取 `project-config.json`、`.consumer-research/state.json`、输入清单和已有 `analysis.json`。同批输入、口径和决策问题一致时，复用已完成板块。结构或画图调整只重渲染。范围或来源变更时重算受影响分母与汇总；只有文本、关键上下文或语义口径变化时重做相关记录的理解。

模块完成后记录：状态、输入哈希、分析时间、生成文件、需求 ID、证据数量、局限和待人工决定问题。不要把 `partial` 写成 `complete`。

## 批量分析

1. 每个品类与来源保留自己的分母、市场和工作目录。只读所选模块指南。先用脚本盘点表头、样本、空值、重复、ASIN/视频/帖覆盖和原始计数。大表默认展示聚合、异常及少量原文，按任务再读必要字段。结构化标签、星级、平台、日期、计算与去重交给脚本。
2. 有原声时用稳定 ID 和必要上下文做语义编码。长批次仅向模型提供本次要读的 `text`、`context`、ID 和状态，不反复附整份工作簿、旧对话或旧报告。先做一小批校准类别，复核歧义、高后果和反例后固定编码规则。用户要求全量时用批次完成全部记录，含无信号、缺失和不适用；用于报告的聚焦子集从完整底表派生。
3. 大批次可使用 [批次脚本](../scripts/batch_records.py)。输入 JSONL，每行是 `{"id":"稳定记录ID","text":"原文","context":{"相关产品或线程":"…"}}`。把影响理解的上下文放进 `context`，文件位置另入证据表。`rules-key` 标识品类、市场和编码口径，语义规则变更时更新。结果每行返回 `id`、`digest`、`status` 和 `labels`，需要时附紧凑的意义、后果、阶段及证据定位。`status` 用 `coded`、`no_signal` 或 `not_applicable`。

   ```sh
   python scripts/batch_records.py plan processed/video-records.jsonl --rules-key us-category-video-v1 --output-dir processed/video-batches-v2 --reuse processed/video-labels-v1.jsonl
   python scripts/batch_records.py merge processed/video-batches-v2 --results processed/batch-0001-reviewed.jsonl --output processed/video-labels-v2.jsonl
   ```

   首次运行省略 `--reuse`；多个批次重复传 `--results`。脚本只将新增或变化记录送入待审批次，单条长评论单独成批并保留全文。合并时校验 ID、指纹、状态和冲突。缺记录时保留未完成状态并继续补核。缓存由当前品类与来源独立维护。
4. 一次聚合得到表格、图形、分母和证据索引。写报告只加载汇总、少量代表原声和冲突案例；跨来源综合读取各模块已验证产出及证据 ID。图形和表格共用整数计数，避免把生成好的图再 OCR 取数。
5. 出稿前对账：全量守恒、子集归属、跨平台 ID 去重、独立 ASIN/视频/主题覆盖、互斥或多标签口径、图表与表格数值、证据链接及可读性。报告首屏给结论和样本，详细编码放在 `processed/` 供复核。

## 外部访问

默认不联网、不补采、不调用付费接口。用户要求补证时，先写明：

1. 缺少什么证据；
2. 目标市场和语言；
3. 拟使用的平台、关键词或接口；
4. 将回答哪个问题；
5. 是否可能产生费用或登录要求。

缓存可复用时优先复用，但保留原采集日期，不能伪装成最新资料。

## 隐私和日志

日志只保存路径、动作、数量、状态和错误类型，不保存完整客服原文、个人身份信息、Cookie、Token 或 API Key。报告中的客服案例使用脱敏 ID；只有完成分析所必需的最小原文可以保留。

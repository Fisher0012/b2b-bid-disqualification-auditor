# b2b-bid-disqualification-auditor (v1.2.0)

B2B 招投标标书「投前防废标红线 + 作废国标/行标核查」Agent Skill（零第三方依赖，支持原生 `.docx` 与 `.txt`）。

## 核心核查能力
- **实质性废标条款抽取**：自动提取招标/投标文件中的 `★`、`▲`、`废标`、`无效投标`、`否决投标` 条款，生成点对点响应核查表。
- **作废国标/行标自动映射**：内置 `obsolete_standards_v1.json` 映射表，高亮已废止标准（如 `GB/T 22239-2008`、`GB 50174-2008` 等）并给出最新现行替代号。
- **报价与资质有效期体检**：自动核验金额口径与临期/过期资质风险。

## 快速开始
```bash
python3 audit_bid.py --file bid_draft.docx
```

## 开源协议
MIT License

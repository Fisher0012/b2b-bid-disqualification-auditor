#!/usr/bin/env python3
"""Track 2 B2B Bid Disqualification Auditor — Deterministic pre-submission risk scanner."""

from __future__ import annotations

import argparse
import datetime
import json
import zipfile
from xml.etree import ElementTree as ET
import re
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_STANDARDS = BASE_DIR / "obsolete_standards_v1.json"


def load_standards(path: Path = DEFAULT_STANDARDS) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def audit_bid_text(text: str, std_data: dict, ref_date: datetime.date | None = None) -> dict:
    if ref_date is None:
        ref_date = datetime.date.today()

    # 1. Extract substantive disqualification clauses (★ / ▲ / 废标 / 无效投标)
    sentences = [s.strip() for s in re.split(r"[\n。；;]+", text) if s.strip()]
    star_clauses = [
        s for s in sentences
        if any(k in s for k in ("★", "▲", "废标", "无效投标", "实质性响应", "一票否决"))
    ]

    # 2. Scan obsolete national/industry standards
    obsolete_hits = []
    norm_text = re.sub(r"\s+", " ", text)
    for item in std_data["standards"]:
        code = item["obsolete_code"]
        pat = re.escape(code).replace(r"\ ", r"\s*")
        if re.search(pat, norm_text, flags=re.IGNORECASE):
            obsolete_hits.append(item)

    # 3. Scan all cited standard codes for manual visibility
    all_codes = sorted(set(re.findall(r"(?:GB/T|GB|JGJ/T|JGJ|YD/T|YD|ISO)\s*[\d\.]+-\d{2,4}", norm_text, flags=re.IGNORECASE)))

    # 4. Extract monetary figures (元 / 万元) to flag potential mismatches
    amounts = re.findall(r"(?:人民币|¥|￥)?\s*\d[\d,]*(?:\.\d+)?\s*(?:万元|元)", text)

    # 5. Detect expired validity dates (有效期至 YYYY-MM-DD / YYYY年MM月DD日)
    expired_dates = []
    date_matches = re.finditer(r"有效期.{0,6}?(\d{4})[年\-/\.](\d{1,2})[月\-/\.](\d{1,2})", text)
    for m in date_matches:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            dt = datetime.date(y, mo, d)
            if dt < ref_date:
                expired_dates.append({"raw": m.group(0), "date": dt.isoformat(), "status": "已过期"})
            elif (dt - ref_date).days <= 30:
                expired_dates.append({"raw": m.group(0), "date": dt.isoformat(), "status": "30天内临期"})
        except ValueError:
            pass

    verdict = "FAIL" if (obsolete_hits or any(x["status"] == "已过期" for x in expired_dates)) else ("WARN" if star_clauses else "PASS")
    return {
        "verdict": verdict,
        "standards_version": std_data["version"],
        "star_clauses": star_clauses,
        "obsolete_hits": obsolete_hits,
        "all_cited_standards": all_codes,
        "monetary_figures": amounts,
        "date_alerts": expired_dates,
    }


def format_report(res: dict) -> str:
    icon = {"PASS": "🟢 PASS（未见明显硬伤）", "WARN": "🟡 WARN（需逐条核对实质性条款）", "FAIL": "🔴 FAIL（发现高危废标项）"}[res["verdict"]]
    lines = [
        f"## 投前防废标体检报告（标准库 v{res['standards_version']}）",
        f"- **综合结论**：{icon}",
        f"- **高危作废标准命中**：{len(res['obsolete_hits'])} 项",
        f"- **资质/有效期预警**：{len(res['date_alerts'])} 项",
        f"- **实质性废标条款抽取**：{len(res['star_clauses'])} 条",
    ]
    if res["obsolete_hits"]:
        lines.append("\n### 1. 🔴 作废/被替代国标行标预警")
        for i, h in enumerate(res["obsolete_hits"], 1):
            lines.append(f"{i}. `{h['obsolete_code']}`（{h['name']}）→ 请立即替换为 **`{h['replacement']}`**（{h['risk']}）")
    if res["date_alerts"]:
        lines.append("\n### 2. 🔴 资质/授权有效期预警")
        for i, d in enumerate(res["date_alerts"], 1):
            lines.append(f"{i}. `{d['raw']}` → **{d['status']}**（{d['date']}）")
    if res["star_clauses"]:
        lines.append("\n### 3. 🟡 实质性响应/废标条款逐条核对清单")
        for i, c in enumerate(res["star_clauses"], 1):
            lines.append(f"- [ ] {i}. {c}")
    if res["monetary_figures"]:
        lines.append(f"\n### 4. 报价金额交叉核对提醒\n- 检测到金额出现 {len(res['monetary_figures'])} 处：`{'` / `'.join(res['monetary_figures'])}`（请核对投标函大小写与分项汇总完全一致）")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Track 2 B2B Bid Disqualification Auditor")
    parser.add_argument("--text", type=str, help="Inline bid text to audit")
    parser.add_argument("--file", type=str, help="Path to bid text file to audit")
    parser.add_argument("--json", action="store_true", help="Output raw JSON")
    args = parser.parse_args()

    std_data = load_standards()
    if args.file:
        p = Path(args.file)
        if p.suffix.lower() == '.docx':
            with zipfile.ZipFile(p) as zf:
                root = ET.fromstring(zf.read('word/document.xml'))
            text = '\n'.join(''.join(e.itertext()) for e in root.iter() if e.tag.endswith('}p'))
        else:
            text = p.read_text(encoding='utf-8')
    elif args.text:
        text = args.text
    else:
        parser.print_help()
        sys.exit(2)

    res = audit_bid_text(text, std_data)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(format_report(res))


if __name__ == "__main__":
    main()

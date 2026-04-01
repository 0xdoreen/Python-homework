import os
from datetime import datetime


def generate_report(result: dict, output_dir: str = "reports") -> str:
    """生成 Markdown 格式的因子分析报告，返回文件路径"""
    os.makedirs(output_dir, exist_ok=True)

    factor = result["factor"]
    analysis = result["analysis"]
    user_context = result.get("user_context", "").strip()
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    file_ts = datetime.now().strftime("%Y%m%d_%H%M%S")

    safe_name = "".join(c if c.isalnum() or c in "-_ " else "_" for c in factor["name"])[:50].strip()
    filename = f"factor_{safe_name}_{file_ts}.md"
    filepath = os.path.join(output_dir, filename)

    bp = analysis.get("backtest_parameters", {})
    score = analysis.get("feasibility_score", "N/A")

    def bullet_list(items: list) -> str:
        return "\n".join(f"- {item}" for item in items) if items else "（暂无）"

    def bp_table() -> str:
        rows = [
            ("时间框架", bp.get("timeframe", "—")),
            ("信号逻辑", bp.get("signal_logic", "—")),
            ("入场条件", bp.get("entry_condition", "—")),
            ("出场条件", bp.get("exit_condition", "—")),
            ("止损建议", bp.get("suggested_stop_loss", "—")),
            ("仓位管理", bp.get("suggested_position_sizing", "—")),
        ]
        header = "| 参数 | 建议 |\n|------|------|"
        body = "\n".join(f"| {k} | {v} |" for k, v in rows)
        return f"{header}\n{body}"

    content = f"""# 因子分析报告：{factor['name']}

> 生成时间：{ts}
> Notion 链接：{factor['url']}

---

## 一、因子基本信息

| 项目 | 内容 |
|------|------|
| 因子名称 | {factor['name']} |
| 类型 | {factor['type'] or '—'} |
| 资产类型 | {', '.join(factor['assets']) or '—'} |
| 原始状态 | {factor['status']} |

## 二、因子逻辑（属性简介）

{factor['hypothesis'] or '（无内容）'}

## 三、因子详细内容（页面正文）

{factor.get('body_text', '（无正文内容）')}

## 四、用户补充信息

{user_context or '（无补充）'}

---

## 五、AI 分析结果

### 5.1 可行性评估

**评分：{score}/10**

{analysis.get('feasibility_reasoning', '—')}

### 5.2 所需数据

{bullet_list(analysis.get('required_data', []))}

### 5.3 回测参数建议

{bp_table()}

### 5.4 潜在风险

{bullet_list(analysis.get('risks', []))}

### 5.5 下一步建议

{bullet_list(analysis.get('next_steps', []))}

### 5.6 总结

{analysis.get('summary', '—')}

---

*本报告由 AI 自动生成，仅供参考，不构成投资建议。*
"""

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)

    return filepath

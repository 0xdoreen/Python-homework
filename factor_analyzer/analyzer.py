import os
import json
import re
from openai import OpenAI
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Prompt

load_dotenv()

USE_LOCAL = os.getenv("USE_LOCAL_LLM", "true").lower() == "true"
if USE_LOCAL:
    client = OpenAI(base_url="http://localhost:11434/v1", api_key="ollama")
    MODEL = os.getenv("LOCAL_MODEL", "deepseek-r1:14b")
else:
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    MODEL = "gpt-4o-mini"

console = Console()


# ─── LLM 工具函数 ─────────────────────────────────────────────────────────────

def _extract_json(text: str) -> dict:
    """从 LLM 响应中提取 JSON，自动剥离 <think> 标签"""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        return json.loads(match.group())
    raise ValueError(f"LLM 响应中未找到 JSON:\n{text[:300]}")


def _call_llm(prompt: str) -> dict:
    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3,
    )
    return _extract_json(response.choices[0].message.content)


# ─── 两阶段分析 ───────────────────────────────────────────────────────────────

def _build_factor_context(factor: dict) -> str:
    """把因子的所有文字内容拼成一个上下文字符串"""
    parts = [
        f"因子名称：{factor['name']}",
        f"类型：{factor['type'] or '未分类'}",
        f"资产：{', '.join(factor['assets']) or '未指定'}",
        f"来源：{factor['source'] or '未填写'}",
    ]
    if factor.get("hypothesis", "").strip():
        parts.append(f"\n【属性简介】\n{factor['hypothesis']}")
    if factor.get("body_text", "").strip():
        parts.append(f"\n【页面详细内容】\n{factor['body_text']}")
    return "\n".join(parts)


def initial_scan(factor: dict) -> dict:
    """第一阶段：快速扫描，识别缺失信息"""
    context = _build_factor_context(factor)
    prompt = f"""你是一位量化交易因子分析师。请阅读以下因子的完整内容，判断信息是否足以进行回测，并提出需要补充的问题。

{context}

仅返回 JSON，不要有其他文字：
{{
  "has_enough_info": true 或 false,
  "missing_info": ["需要补充的问题1", "需要补充的问题2"],
  "initial_assessment": "1-2句初步判断（中文）"
}}"""
    return _call_llm(prompt)


def deep_analysis(factor: dict, user_context: str) -> dict:
    """第二阶段：深度分析，生成完整回测建议"""
    context = _build_factor_context(factor)
    ctx = f"\n\n【用户补充信息】\n{user_context}" if user_context.strip() else ""
    prompt = f"""你是一位量化交易因子分析师。请基于以下因子的完整内容进行深度分析，给出可行性评估和具体回测参数建议。分析时请充分利用页面中提到的公式、计算方法和数据流程。

{context}{ctx}

仅返回 JSON，不要有其他文字：
{{
  "feasibility_score": 7,
  "feasibility_reasoning": "评估理由，需结合具体公式和方法（中文）",
  "required_data": ["所需数据源1", "所需数据源2"],
  "backtest_parameters": {{
    "timeframe": "1d",
    "signal_logic": "结合页面公式描述信号生成逻辑（中文）",
    "entry_condition": "具体入场条件（中文）",
    "exit_condition": "具体出场条件（中文）",
    "suggested_stop_loss": "止损建议（中文）",
    "suggested_position_sizing": "仓位管理建议（中文）"
  }},
  "risks": ["潜在风险1（中文）", "潜在风险2（中文）"],
  "next_steps": ["下一步建议1（中文）", "下一步建议2（中文）"],
  "summary": "2-3句总结，需体现核心公式/方法（中文）"
}}"""
    return _call_llm(prompt)


# ─── 展示分析结果 ─────────────────────────────────────────────────────────────

def display_analysis(analysis: dict) -> None:
    score = analysis.get("feasibility_score", "N/A")
    if isinstance(score, (int, float)):
        color = "green" if score >= 7 else "yellow" if score >= 5 else "red"
    else:
        color = "white"

    console.print(f"\n[bold]📊 分析结果[/bold]")
    console.print(f"  可行性评分：[bold {color}]{score}/10[/bold {color}]")
    console.print(f"  评估理由：{analysis.get('feasibility_reasoning', '—')}")

    if analysis.get("required_data"):
        console.print("\n[bold]📡 所需数据：[/bold]")
        for d in analysis["required_data"]:
            console.print(f"  • {d}")

    bp = analysis.get("backtest_parameters", {})
    if bp:
        console.print("\n[bold]⚙️  回测参数建议：[/bold]")
        console.print(f"  时间框架：{bp.get('timeframe', '—')}")
        console.print(f"  信号逻辑：{bp.get('signal_logic', '—')}")
        console.print(f"  入场条件：{bp.get('entry_condition', '—')}")
        console.print(f"  出场条件：{bp.get('exit_condition', '—')}")
        console.print(f"  止损建议：{bp.get('suggested_stop_loss', '—')}")
        console.print(f"  仓位管理：{bp.get('suggested_position_sizing', '—')}")

    if analysis.get("risks"):
        console.print("\n[bold red]⚠️  潜在风险：[/bold red]")
        for r in analysis["risks"]:
            console.print(f"  • {r}")

    if analysis.get("next_steps"):
        console.print("\n[bold green]✅ 下一步建议：[/bold green]")
        for s in analysis["next_steps"]:
            console.print(f"  • {s}")

    if analysis.get("summary"):
        console.print(
            Panel(analysis["summary"], title="[bold]总结[/bold]", border_style="cyan")
        )


# ─── 主交互流程 ───────────────────────────────────────────────────────────────

def analyze_factor_interactive(factor: dict, index: int, total: int) -> dict | None:
    """对单个因子执行完整的人机交互分析流程"""

    # 展示因子信息
    console.print()
    console.rule(f"[bold cyan]因子 {index}/{total}[/bold cyan]")

    table = Table(show_header=False, box=None, padding=(0, 1))
    table.add_column("key", style="bold yellow", width=12)
    table.add_column("val")
    table.add_row("名称", factor["name"])
    table.add_row("类型", factor["type"] or "—")
    table.add_row("资产", ", ".join(factor["assets"]) or "—")
    table.add_row("状态", factor["status"])
    console.print(table)

    console.print(
        Panel(
            factor["hypothesis"] or "（无内容）",
            title="[bold]Logic / Hypothesis[/bold]",
            border_style="dim",
        )
    )

    # 第一阶段：初步扫描
    console.print("\n[dim]🔍 正在初步扫描...[/dim]")
    try:
        scan = initial_scan(factor)
    except Exception as e:
        console.print(f"[yellow]初步扫描出错，跳过问题收集：{e}[/yellow]")
        scan = {"has_enough_info": True, "missing_info": [], "initial_assessment": ""}

    if scan.get("initial_assessment"):
        console.print(f"\n[bold cyan]初步评估：[/bold cyan]{scan['initial_assessment']}")

    # 人机交流环节
    user_context = ""
    missing = scan.get("missing_info", [])

    if missing:
        console.print("\n[bold yellow]❓ 深度分析前，我需要了解以下信息：[/bold yellow]")
        for i, q in enumerate(missing, 1):
            console.print(f"  {i}. {q}")
        console.print()
        user_context = Prompt.ask(
            "[bold]请补充相关信息[/bold]（直接回车跳过）", default=""
        )
    else:
        console.print("\n[green]✓ 信息充足，准备深度分析[/green]")
        user_context = Prompt.ask(
            "[bold]是否有额外补充？[/bold]（直接回车跳过）", default=""
        )

    # 第二阶段：深度分析
    console.print("\n[dim]🧠 正在深度分析（需要1-2分钟）...[/dim]")
    try:
        analysis = deep_analysis(factor, user_context)
    except Exception as e:
        console.print(f"[red]❌ 深度分析失败：{e}[/red]")
        return None

    display_analysis(analysis)

    return {
        "factor": factor,
        "scan": scan,
        "user_context": user_context,
        "analysis": analysis,
    }

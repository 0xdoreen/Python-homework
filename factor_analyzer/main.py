import sys
import argparse
from rich.console import Console
from rich.prompt import Confirm

from notion_client import get_idea_factors, get_factor_by_name, update_factor_status, append_analysis_to_hypothesis
from analyzer import analyze_factor_interactive
from report import generate_report

console = Console()


def main():
    parser = argparse.ArgumentParser(description="因子分析系统")
    parser.add_argument("--reanalyze", metavar="NAME", help="按名字重新分析指定因子（不限状态）")
    parser.add_argument("--limit", type=int, default=3, help="批量分析时每次读取因子数量（默认 3）")
    args = parser.parse_args()

    console.print()
    console.print("[bold cyan]╔═══════════════════════════════════════════╗[/bold cyan]")
    console.print("[bold cyan]║   📊 Factor Analyzer  因子分析系统 v1.0   ║[/bold cyan]")
    console.print("[bold cyan]╚═══════════════════════════════════════════╝[/bold cyan]")
    console.print()

    # ── 重新分析指定因子 ──────────────────────────────────────────
    if args.reanalyze:
        console.print(f"[dim]正在查找因子：{args.reanalyze}...[/dim]")
        try:
            factor = get_factor_by_name(args.reanalyze)
        except Exception as e:
            console.print(f"[red]❌ 查询 Notion 失败：{e}[/red]")
            sys.exit(1)

        if not factor:
            console.print(f"[yellow]⚠️  未找到名称包含 '{args.reanalyze}' 的因子[/yellow]")
            sys.exit(0)

        console.print(f"[green]✓ 找到因子：{factor['name']} [{factor['status']}][/green]")
        factors = [factor]

    # ── 批量分析 Idea 因子 ────────────────────────────────────────
    else:
        console.print("[dim]正在从 Notion 读取因子...[/dim]")
        try:
            factors = get_idea_factors(limit=args.limit)
        except Exception as e:
            console.print(f"[red]❌ 无法读取 Notion 数据库：{e}[/red]")
            sys.exit(1)

        if not factors:
            console.print("[yellow]⚠️  未找到 Status = 'Idea' 的因子，请先在 Notion 中添加。[/yellow]")
            sys.exit(0)

        console.print(f"[green]✓ 找到 {len(factors)} 个待分析因子[/green]")

    results = []

    for i, factor in enumerate(factors, 1):
        # 执行交互式分析
        result = analyze_factor_interactive(factor, i, len(factors))

        if result is None:
            console.print(f"[yellow]跳过因子：{factor['name']}[/yellow]")
        else:
            results.append(result)

            # 保存本地报告
            report_path = generate_report(result)
            console.print(f"\n[dim]📄 报告已保存：{report_path}[/dim]")

            # 询问是否更新 Notion
            console.print()
            if Confirm.ask("[bold]是否将 Notion 状态更新为 'Testing' 并写入分析摘要？[/bold]", default=False):
                try:
                    update_factor_status(factor["id"], "Testing")
                    summary = result["analysis"].get("summary", "")
                    if summary:
                        append_analysis_to_hypothesis(factor["id"], summary)
                    console.print("[green]✓ Notion 已更新[/green]")
                except Exception as e:
                    console.print(f"[red]Notion 更新失败：{e}[/red]")

        # 是否继续下一个
        if i < len(factors):
            console.print()
            if not Confirm.ask("[bold]继续分析下一个因子？[/bold]", default=True):
                break

    console.print()
    console.rule("[bold green]分析完成[/bold green]")
    console.print(f"[green]共处理 {len(results)} 个因子，报告保存在 reports/ 目录[/green]")
    console.print()


if __name__ == "__main__":
    main()

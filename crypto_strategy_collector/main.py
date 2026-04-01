"""
main.py — 主入口

运行方式：
    python main.py          # 立即运行一次，然后每 6 小时自动重复
    python main.py --once   # 只运行一次，不循环（测试用）
"""

import sys
import schedule
import time
from crawler.db import init_db, insert_strategy, count_strategies
from crawler.reddit_crawler import crawl_reddit
from crawler.parser import extract_strategy


def run_once():
    """完整执行一次：抓取 → 解析 → 存库"""
    print("\n" + "="*50)
    print("开始抓取...")
    print("="*50)

    # 1. 抓取帖子
    posts = crawl_reddit()

    if not posts:
        print("没有抓到任何帖子，本次跳过。")
        return

    print(f"\n共抓到 {len(posts)} 条帖子，开始 LLM 分析...\n")

    # 2. 逐条用 LLM 分析
    saved = 0
    skipped = 0

    for i, post in enumerate(posts):
        print(f"[{i+1}/{len(posts)}] 分析: {post['title'][:60]}...")

        # LLM 提取策略字段
        result = extract_strategy(post["text"])

        # 注入爬虫字段（不由 LLM 填写）
        result["post_url"]  = post["url"]
        result["raw_text"]  = post["text"]
        result["source"]    = "reddit"
        result["subreddit"] = post["subreddit"]
        result["author"]    = post.get("author", "")

        # 存入数据库
        insert_strategy(result)

        if result["has_strategy"]:
            print(f"  ✓ 发现策略！指标: {result['indicator']} | 标的: {result['asset']}")
            saved += 1
        else:
            skipped += 1

    # 3. 汇报结果
    total = count_strategies()
    print(f"""
{'='*50}
本次运行完成
  新发现策略: {saved} 条
  无策略帖子: {skipped} 条
  数据库累计: {total} 条有效策略
{'='*50}
""")


def main():
    # 初始化数据库（首次运行会创建表）
    init_db()

    # 判断是否只运行一次
    only_once = "--once" in sys.argv

    if only_once:
        print("单次模式：运行一次后退出")
        run_once()
    else:
        print("定时模式：立即运行一次，之后每 6 小时自动运行")
        print("按 Ctrl+C 停止\n")

        # 立即先跑一次
        run_once()

        # 设置每 6 小时重复
        schedule.every(6).hours.do(run_once)

        while True:
            schedule.run_pending()
            time.sleep(60)  # 每分钟检查一次是否有待执行任务


if __name__ == "__main__":
    main()

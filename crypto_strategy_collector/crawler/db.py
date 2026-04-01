"""
db.py — SQLite 数据库初始化和操作
使用 Python 内置的 sqlite3，不需要 pip 安装
"""

import sqlite3
import os

# 数据库文件存放位置（和 main.py 同级目录）
DB_PATH = os.path.join(os.path.dirname(__file__), "..", "strategies.db")


def init_db():
    """初始化数据库，创建 strategies 表（如果不存在）"""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS strategies (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            source           TEXT,               -- 'reddit' 或 'twitter'
            subreddit        TEXT,               -- 来自哪个 subreddit
            post_url         TEXT UNIQUE,        -- 唯一键，用于去重
            author           TEXT,
            has_strategy     INTEGER DEFAULT 0,  -- 1=有策略, 0=无策略
            indicator        TEXT,               -- 指标，如 RSI / MACD
            entry_condition  TEXT,               -- 入场条件
            exit_condition   TEXT,               -- 出场条件
            timeframe        TEXT,               -- 时间框架，如 1h / 4h / 1d
            asset            TEXT,               -- 交易标的，如 BTC / ETH
            raw_text         TEXT,               -- 原始帖子文本
            scraped_at       DATETIME DEFAULT CURRENT_TIMESTAMP,
            backtested       INTEGER DEFAULT 0   -- 是否已回测
        )
    """)
    conn.commit()
    conn.close()
    print(f"数据库就绪: {os.path.abspath(DB_PATH)}")


def insert_strategy(data: dict):
    """
    插入一条策略记录。
    如果 post_url 已存在，则跳过（INSERT OR IGNORE）。

    data 字段说明：
        source, subreddit, post_url, author,
        has_strategy, indicator, entry_condition,
        exit_condition, timeframe, asset, raw_text
    """
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        INSERT OR IGNORE INTO strategies
            (source, subreddit, post_url, author,
             has_strategy, indicator, entry_condition,
             exit_condition, timeframe, asset, raw_text)
        VALUES
            (:source, :subreddit, :post_url, :author,
             :has_strategy, :indicator, :entry_condition,
             :exit_condition, :timeframe, :asset, :raw_text)
    """, data)
    conn.commit()
    conn.close()


def count_strategies():
    """返回目前数据库中有效策略的数量"""
    conn = sqlite3.connect(DB_PATH)
    count = conn.execute(
        "SELECT COUNT(*) FROM strategies WHERE has_strategy = 1"
    ).fetchone()[0]
    conn.close()
    return count


if __name__ == "__main__":
    # 直接运行此文件可测试数据库初始化
    init_db()
    print(f"当前有效策略数: {count_strategies()}")

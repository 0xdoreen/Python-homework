"""
parser.py — 用 OpenAI LLM 从帖子文本中提取交易策略

核心逻辑：
1. 把帖子文本发给 gpt-4o-mini
2. LLM 判断是否包含交易策略
3. 如果有，提取结构化字段（指标、入场、出场、时间框架、标的）
4. 返回 dict，由调用方注入 post_url 和 raw_text
"""

import json
import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

# 切换模型：
#   本地 Ollama（免费）→ USE_LOCAL = True
#   OpenAI API（付费）→ USE_LOCAL = False
USE_LOCAL = os.getenv("USE_LOCAL_LLM", "true").lower() == "true"

if USE_LOCAL:
    # 连接本地 Ollama（默认端口 11434）
    client = OpenAI(
        base_url="http://localhost:11434/v1",
        api_key="ollama",  # Ollama 不需要真实 key，随便填
    )
    MODEL = os.getenv("LOCAL_MODEL", "deepseek-r1:14b")
else:
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    MODEL = "gpt-4o-mini"

# LLM 提示词
EXTRACTION_PROMPT = """
你是一个加密货币交易策略分析助手。

请分析以下帖子，判断是否包含具体的交易策略。

"具体的交易策略"是指：有明确的技术指标、入场条件或出场条件的操作方法。
不算策略：仅表达看涨/看跌情绪、新闻分析、价格预测、广告。

请只返回 JSON，不要有任何其他文字：
{{
  "has_strategy": true 或 false,
  "indicator": "使用的技术指标（如 RSI、MACD、均线等），没有则填 null",
  "entry_condition": "入场条件描述，没有则填 null",
  "exit_condition": "出场条件描述，没有则填 null",
  "timeframe": "时间框架（如 1h、4h、1d），没有则填 null",
  "asset": "交易标的（如 BTC、ETH、altcoin、any），没有则填 null"
}}

帖子内容：
{post_text}
"""


def extract_strategy(post_text: str) -> dict:
    """
    调用 LLM 分析帖子，提取策略字段。

    返回包含以下字段的 dict：
        has_strategy, indicator, entry_condition,
        exit_condition, timeframe, asset

    注意：post_url 和 raw_text 由调用方注入，不由 LLM 提取。
    """

    # 文本太短，直接跳过
    if not post_text or len(post_text.strip()) < 30:
        return _empty_result()

    # 文本太长时截断（节省 token）
    truncated = post_text[:2000]

    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[
                {
                    "role": "user",
                    "content": EXTRACTION_PROMPT.format(post_text=truncated)
                }
            ],
            temperature=0,      # 确定性输出
            max_tokens=300,
        )

        raw = response.choices[0].message.content.strip()

        # 清理 LLM 可能返回的 markdown 代码块
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]

        result = json.loads(raw)

        # 验证必要字段存在
        if "has_strategy" not in result:
            print("  LLM 返回缺少 has_strategy 字段，跳过")
            return _empty_result()

        # 统一类型
        result["has_strategy"] = int(bool(result.get("has_strategy", False)))

        return result

    except json.JSONDecodeError as e:
        print(f"  LLM 返回非法 JSON，跳过: {e}")
        return _empty_result()

    except Exception as e:
        print(f"  LLM 调用失败，跳过: {e}")
        return _empty_result()


def _empty_result() -> dict:
    """返回空结果（无策略）"""
    return {
        "has_strategy": 0,
        "indicator": None,
        "entry_condition": None,
        "exit_condition": None,
        "timeframe": None,
        "asset": None,
    }


if __name__ == "__main__":
    # 测试用例
    test_posts = [
        # 有策略的帖子
        "I use RSI(14) on the 4h chart. When RSI drops below 30, I buy BTC. "
        "When RSI goes above 70, I sell. Stop loss at 5% below entry.",

        # 没有策略的帖子
        "BTC is going to moon! This bull run is just getting started. HODL!",

        # 中文策略
        "我用 MACD 在日线图上做 ETH，金叉买入，死叉卖出，止损设在入场价下方 8%。",
    ]

    for i, text in enumerate(test_posts, 1):
        print(f"\n--- 测试 {i} ---")
        print(f"文本: {text[:80]}...")
        result = extract_strategy(text)
        print(f"结果: {json.dumps(result, ensure_ascii=False, indent=2)}")

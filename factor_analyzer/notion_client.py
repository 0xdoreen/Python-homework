import os
import requests
from dotenv import load_dotenv

load_dotenv()

NOTION_TOKEN = os.getenv("NOTION_TOKEN")
DATABASE_ID = os.getenv("NOTION_DATABASE_ID")

HEADERS = {
    "Authorization": f"Bearer {NOTION_TOKEN}",
    "Notion-Version": "2022-06-28",
    "Content-Type": "application/json",
}


def get_idea_factors(limit: int = 3) -> list[dict]:
    """从 Notion 数据库读取 Status = Idea 的因子（含页面正文）"""
    url = f"https://api.notion.com/v1/databases/{DATABASE_ID}/query"
    payload = {
        "filter": {
            "property": "Status",
            "status": {"equals": "Idea"},
        },
        "page_size": limit,
    }
    response = requests.post(url, headers=HEADERS, json=payload)
    response.raise_for_status()
    factors = [_parse_page(p) for p in response.json().get("results", [])]
    for f in factors:
        f["body_text"] = get_page_body_text(f["id"])
    return factors


def _parse_page(page: dict) -> dict:
    props = page["properties"]

    def text(key):
        p = props.get(key, {})
        if p.get("type") == "title":
            return "".join(t["plain_text"] for t in p.get("title", []))
        if p.get("type") == "rich_text":
            return "".join(t["plain_text"] for t in p.get("rich_text", []))
        return ""

    def select(key):
        p = props.get(key, {})
        s = p.get("select")
        return s["name"] if s else ""

    def multi_select(key):
        p = props.get(key, {})
        return [s["name"] for s in p.get("multi_select", [])]

    def status(key):
        p = props.get(key, {})
        s = p.get("status")
        return s["name"] if s else ""

    raw_hypothesis = text("Logic / Hypothesis")
    # 剥离上次写入的 AI 分析摘要，保留原始人工内容
    hypothesis = raw_hypothesis.split("\n\n---\n🤖 AI 分析摘要：")[0].strip()

    return {
        "id": page["id"],
        "url": page["url"],
        "name": text("Factor Name"),
        "type": select("Type"),
        "assets": multi_select("Assets Type"),
        "status": status("Status"),
        "hypothesis": hypothesis,
        "source": text("Source"),
        "sharpe": props.get("Sharpe (best)", {}).get("number"),
        "max_drawdown": props.get("Max Drawdown", {}).get("number"),
    }


def get_page_body_text(page_id: str) -> str:
    """读取页面正文所有 block 的文字内容（跳过图片等非文字 block）"""
    url = f"https://api.notion.com/v1/blocks/{page_id}/children"
    response = requests.get(url, headers=HEADERS)
    response.raise_for_status()
    blocks = response.json().get("results", [])

    lines = []
    for block in blocks:
        btype = block.get("type", "")
        content = block.get(btype, {})
        if "rich_text" in content:
            text = "".join(t["plain_text"] for t in content["rich_text"]).strip()
            if text:
                lines.append(text)
        # 子 block（如 toggle、bulleted_list_item 等）可递归，此处先处理一层

    return "\n".join(lines)


def get_factor_by_name(name: str) -> dict | None:
    """按名字查找因子，不限状态"""
    url = f"https://api.notion.com/v1/databases/{DATABASE_ID}/query"
    payload = {
        "filter": {
            "property": "Factor Name",
            "title": {"contains": name},
        },
        "page_size": 5,
    }
    response = requests.post(url, headers=HEADERS, json=payload)
    response.raise_for_status()
    results = response.json().get("results", [])
    if not results:
        return None
    factor = _parse_page(results[0])
    factor["body_text"] = get_page_body_text(factor["id"])
    return factor


def update_factor_status(page_id: str, new_status: str) -> None:
    """更新因子状态"""
    url = f"https://api.notion.com/v1/pages/{page_id}"
    payload = {"properties": {"Status": {"status": {"name": new_status}}}}
    requests.patch(url, headers=HEADERS, json=payload).raise_for_status()


def append_analysis_to_hypothesis(page_id: str, summary: str) -> None:
    """把 AI 分析摘要追加到 Logic / Hypothesis 字段"""
    # 先读取现有内容
    page = requests.get(
        f"https://api.notion.com/v1/pages/{page_id}", headers=HEADERS
    ).json()
    current = "".join(
        t["plain_text"]
        for t in page["properties"]["Logic / Hypothesis"]["rich_text"]
    )

    separator = "\n\n---\n🤖 AI 分析摘要：\n"
    new_text = (current + separator + summary)[:2000]  # Notion 富文本上限

    payload = {
        "properties": {
            "Logic / Hypothesis": {
                "rich_text": [{"type": "text", "text": {"content": new_text}}]
            }
        }
    }
    requests.patch(
        f"https://api.notion.com/v1/pages/{page_id}", headers=HEADERS, json=payload
    ).raise_for_status()

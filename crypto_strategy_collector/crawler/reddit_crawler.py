"""
reddit_crawler.py — 用 Playwright 连接已打开的 Chrome，抓取 Reddit 策略帖子

使用方式 A：连接你本地已登录的 Chrome
启动 Chrome 时需要加参数：--remote-debugging-port=9222

Windows 启动命令（在终端运行）：
    "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222

或者用 chrome.bat 脚本（见 README）
"""

import time
from playwright.sync_api import sync_playwright

# 要抓取的 subreddit 列表
SUBREDDITS = [
    "algotrading",
    "CryptoCurrency",
    "CryptoMarkets",
]

# 每个 subreddit 最多抓取的帖子数
MAX_POSTS = 50

# 时间范围：week = 本周热门
TIME_FILTER = "week"


def get_posts_from_subreddit(page, subreddit: str) -> list[dict]:
    """
    从指定 subreddit 的热门帖子页面抓取帖子列表。
    返回 [{title, url, author, text}, ...] 的列表。
    """
    url = f"https://www.reddit.com/r/{subreddit}/top/?t={TIME_FILTER}"
    print(f"  正在打开: {url}")
    page.goto(url, wait_until="domcontentloaded", timeout=30000)

    # 等待帖子加载
    time.sleep(3)

    posts = []

    # 找到所有帖子链接
    # Reddit 新版 UI 的帖子容器
    post_elements = page.query_selector_all("article, shreddit-post")

    if not post_elements:
        # 兼容旧版 Reddit 布局
        post_elements = page.query_selector_all(".Post, [data-testid='post-container']")

    print(f"  找到 {len(post_elements)} 个帖子元素")

    for elem in post_elements[:MAX_POSTS]:
        try:
            # 获取帖子链接
            link = elem.query_selector("a[href*='/comments/']")
            if not link:
                continue

            href = link.get_attribute("href")
            if not href:
                continue

            # 补全相对路径
            if href.startswith("/"):
                href = "https://www.reddit.com" + href

            # 获取标题
            title = link.inner_text().strip()
            if not title:
                title_elem = elem.query_selector("h1, h2, h3, [slot='title']")
                title = title_elem.inner_text().strip() if title_elem else ""

            # 获取作者
            author = ""
            author_elem = elem.query_selector("[data-testid='post_author_link'], a[href*='/user/']")
            if author_elem:
                author = author_elem.inner_text().strip().lstrip("u/")

            posts.append({
                "subreddit": subreddit,
                "url": href,
                "title": title,
                "author": author,
            })

        except Exception as e:
            print(f"    跳过一个帖子（解析错误）: {e}")
            continue

    return posts


def get_post_text(page, post_url: str) -> str:
    """
    打开帖子页面，获取帖子正文内容。
    如果只有标题没有正文，返回空字符串。
    """
    try:
        page.goto(post_url, wait_until="domcontentloaded", timeout=20000)
        time.sleep(2)

        # 尝试获取帖子正文
        selectors = [
            "[data-testid='post-content'] [data-click-id='text']",
            ".RichTextJSON-root",
            "[slot='text-body']",
            ".usertext-body .md",
        ]

        for selector in selectors:
            elem = page.query_selector(selector)
            if elem:
                text = elem.inner_text().strip()
                if len(text) > 50:  # 忽略太短的内容
                    return text

        return ""

    except Exception as e:
        print(f"    获取正文失败: {e}")
        return ""


def crawl_reddit() -> list[dict]:
    """
    主函数：连接已打开的 Chrome，抓取所有 subreddit 的帖子。
    返回帖子列表，每条包含 subreddit/url/title/author/text。

    使用前请确保 Chrome 已用以下命令启动：
    chrome.exe --remote-debugging-port=9222
    """
    all_posts = []

    with sync_playwright() as p:
        print("正在连接本地 Chrome（端口 9222）...")

        try:
            browser = p.chromium.connect_over_cdp("http://localhost:9222")
        except Exception as e:
            print(f"""
连接失败: {e}

请先用以下命令启动 Chrome：

Windows:
  "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe" --remote-debugging-port=9222

启动后重新运行此脚本。
""")
            return []

        # 获取或创建页面
        context = browser.contexts[0]
        if context.pages:
            page = context.pages[0]
        else:
            page = context.new_page()

        print("Chrome 连接成功！\n")

        for subreddit in SUBREDDITS:
            print(f"开始抓取 r/{subreddit} ...")
            posts = get_posts_from_subreddit(page, subreddit)
            print(f"  抓到 {len(posts)} 个帖子，正在获取正文...")

            for i, post in enumerate(posts):
                print(f"  [{i+1}/{len(posts)}] {post['title'][:50]}...")

                # 只有标题超过 20 字才值得去抓正文
                if len(post["title"]) > 20:
                    text = get_post_text(page, post["url"])
                    # 正文 + 标题合并，给 LLM 更多信息
                    post["text"] = post["title"] + "\n\n" + text
                else:
                    post["text"] = post["title"]

                all_posts.append(post)
                time.sleep(1)  # 礼貌性延迟，避免请求太快

            print(f"  r/{subreddit} 完成\n")

        # 不关闭 browser，避免影响你正在使用的 Chrome
        print(f"抓取完成，共 {len(all_posts)} 条帖子")

    return all_posts


if __name__ == "__main__":
    # 单独测试爬虫
    posts = crawl_reddit()
    for p in posts[:3]:
        print(f"\n--- {p['subreddit']} ---")
        print(f"标题: {p['title']}")
        print(f"URL:  {p['url']}")
        print(f"正文: {p['text'][:200]}...")

import asyncio
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional

from playwright.sync_api import sync_playwright

logger = logging.getLogger(__name__)


def _scrape_telegraph_sync() -> Optional[dict]:
    """在独立线程里用同步 Playwright 抓取。Windows 的 Selector 事件循环无法创建子进程。"""
    intercepted_data = None
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            context = browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36"
            )
            page = context.new_page()

            def handle_response(response):
                nonlocal intercepted_data
                if "api/cache" in response.url and "name=telegraph" in response.url:
                    try:
                        intercepted_data = response.json()
                    except Exception as e:
                        logger.error(f"解析财联社 JSON 失败: {e}")

            page.on("response", handle_response)
            logger.info("开始访问财联社电报页面...")
            page.goto("https://www.cls.cn/telegraph", timeout=15000)
            for _ in range(10):
                if intercepted_data is not None:
                    break
                page.wait_for_timeout(1000)
        finally:
            browser.close()
    return intercepted_data


async def fetch_telegraph_news() -> List[Dict[str, Any]]:
    """
    使用 Playwright 无头浏览器抓取财联社电报数据
    返回格式化后的新闻列表，包含 title, content, heat, fires, time, stock_list 等
    """
    news_list = []
    try:
        intercepted_data = await asyncio.wait_for(
            asyncio.to_thread(_scrape_telegraph_sync),
            timeout=25.0,
        )
    except Exception as e:
        logger.error("Playwright 抓取财联社电报异常: %s", e or type(e).__name__)
        return []

    if not intercepted_data:
        logger.warning("未能在规定时间内拦截到财联社电报数据")
        return []

    # 数据转换
    try:
        items = intercepted_data.get("data", {}).get("roll_data", [])
        for item in items:
            content = item.get("content", "无内容")
            # 优先取 title，如果没有，则用 content 的内容作为标题
            title = item.get("title")
            if not title:
                title = content
                
            reading_num = item.get("reading_num", 0)
            
            # 计算热度 (以万为单位，保留1位小数)
            heat = round(reading_num / 10000.0, 1) if reading_num else 0.0
            
            # 计算火焰数
            if heat > 10:
                fires = 3
            elif heat > 5:
                fires = 2
            else:
                fires = 1
                
            stock_list = item.get("stock_list", [])
            
            # 时间戳转换 (10位时间戳)
            ctime = item.get("ctime")
            if ctime:
                dt = datetime.fromtimestamp(int(ctime))
                date_str = dt.strftime("%Y-%m-%d")
                time_str = dt.strftime("%Y-%m-%d %H:%M:%S")
            else:
                now = datetime.now()
                date_str = now.strftime("%Y-%m-%d")
                time_str = now.strftime("%Y-%m-%d %H:%M:%S")
                
            news_id = item.get("id") or str(int(datetime.now().timestamp() * 1000))
            
            news_list.append({
                "news_id": str(news_id),
                "date": date_str,
                "time": time_str,
                "title": title,
                "content": content,
                "heat": heat,
                "fires": fires,
                "source": "财联社",
                "stock_list": stock_list
            })
            
    except Exception as e:
        logger.error(f"转换财联社数据结构失败: {e}")
        
    return news_list

if __name__ == "__main__":
    # 简单测试代码
    async def main():
        data = await fetch_telegraph_news()
        print(f"获取到 {len(data)} 条数据")
        if data:
            print(data[0])
            
    asyncio.run(main())

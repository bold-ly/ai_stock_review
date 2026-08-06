import asyncio
from playwright.async_api import async_playwright

async def run(playwright):
    # 启动浏览器，设置 headless=False 可以看到浏览器界面的操作（调试时很方便）
    browser = await playwright.chromium.launch(headless=False)
    context = await browser.new_context(
        # 伪装 user-agent 避免被轻易拦截
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36 Edg/150.0.0.0"
    )
    page = await context.new_page()

    async def handle_response(response):
        # 过滤并监听包含特定关键词的请求 URL
        if "api/cache" in response.url and "name=telegraph" in response.url:
            print(f"[{response.status}] 拦截到财联社电报接口响应: {response.url}")
            try:
                # 获取返回的 JSON 数据
                data = await response.json()
                print("\n✅ 成功获取数据！")
                
                # 通常财联社的列表数据存放在 data -> roll_data 中
                items = data.get("data", {}).get("roll_data", [])
                print(f"共获取到 {len(items)} 条电报，以下为前两条预览：")
                
                for item in items[:20]:
                    title = item.get("title") or "无标题"
                    content = item.get("content", "无内容")
                    reading_num = item.get("reading_num", 0)
                    stock_list = item.get("stock_list", [])
                    
                    print(f"\n【{title}】 (阅读量: {reading_num})")
                    print(f"内容:\n{content}")
                    if stock_list:
                        print("关联股票:")
                        for stock in stock_list:
                            name = stock.get("name", "")
                            stock_id = stock.get("StockID", "")
                            rise_range = stock.get("RiseRange", 0)
                            print(f"  - {name} ({stock_id}) 涨跌幅: {rise_range}%")
                    else:
                        print("关联股票: 无")
                    
            except Exception as e:
                print(f"解析 JSON 失败: {e}")

    # 注册拦截器
    page.on("response", handle_response)

    print("正在访问财联社电报页面触发请求...")
    # 访问财联社的电报页面，这会自动触发浏览器加载页面并发送相关的 API 请求
    await page.goto("https://www.cls.cn/telegraph")

    # 停留 5 秒等待数据加载完成
    await page.wait_for_timeout(5000)
    
    print("\n脚本执行完毕，关闭浏览器。")
    await browser.close()

async def main():
    async with async_playwright() as playwright:
        await run(playwright)

if __name__ == "__main__":
    asyncio.run(main())

import asyncio
import logging
from datetime import datetime
import sys
import os

# 确保能引入同级目录下的模块
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from playwright.async_api import async_playwright
from stock_ai_system.db_manager_async import AsyncDatabaseManager

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

async def process_intercepted_data(db, intercepted_data):
    news_list = []
    try:
        # 兼容不同接口的返回结构 (roll_data 或 list 或直接是数组)
        items = []
        data_field = intercepted_data.get("data", {})
        if isinstance(data_field, dict):
            items = data_field.get("roll_data") or data_field.get("list") or data_field.get("telegraph_list") or []
        elif isinstance(data_field, list):
            items = data_field
            
        if not items:
            return 0
            
        for item in items:
            content = item.get("content", "无内容")
            title = item.get("title")
            if not title:
                title = content
                
            reading_num = item.get("reading_num", 0)
            heat = round(reading_num / 10000.0, 1) if reading_num else 0.0
            
            if heat > 10:
                fires = 3
            elif heat > 5:
                fires = 2
            else:
                fires = 1
                
            stock_list = item.get("stock_list", [])
            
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
            
        if news_list:
            await db.save_hot_tomorrow_news(news_list)
            logger.info(f"成功入库 {len(news_list)} 条数据 (示例时间: {news_list[0]['time']})")
            return len(news_list)
            
    except Exception as e:
        logger.error(f"处理数据异常: {e}")
    return 0

async def main():
    logger.info("初始化数据库连接...")
    db = await AsyncDatabaseManager.create()
    
    logger.info("="*50)
    logger.info("启动历史回填模式 (半自动)")
    logger.info("由于财联社日历控件结构复杂且存在反爬，为了保证数据完整，")
    logger.info("程序将打开一个可见的浏览器窗口。")
    logger.info("请您在浏览器中：")
    logger.info("1. 点击【日期】按钮")
    logger.info("2. 手动在日历中依次点击您想回填的历史日期（如过去30天）")
    logger.info("3. 脚本会自动在后台无缝截获数据并存入数据库！")
    logger.info("4. 所有日期点完后，直接关闭浏览器窗口即可结束脚本。")
    logger.info("="*50)
    
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=False)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36"
        )
        page = await context.new_page()

        async def handle_response(response):
            if "cls.cn" in response.url and "api" in response.url:
                try:
                    data = await response.json()
                    # 只要返回数据是个字典，且里面有 data 字段，我们就大胆尝试解析
                    if isinstance(data, dict) and "data" in data:
                        res = await process_intercepted_data(db, data)
                        if res > 0:
                            # 成功解析出数据，静默处理或日志
                            pass
                        else:
                            # 如果是我们预期的接口但没解析出来，打印出来
                            if "telegraph" in response.url or "cache" in response.url:
                                keys = list(data.get("data", {}).keys()) if isinstance(data.get("data"), dict) else type(data.get("data"))
                                logger.info(f"拦截到可疑接口但未解析出有效数据: {response.url.split('?')[0]}")
                                logger.info(f"请求参数: {response.url.split('?')[-1][:100]}...")
                                logger.info(f"数据结构 Keys: {keys}")
                except Exception as e:
                    pass

        page.on("response", handle_response)
        
        try:
            await page.goto("https://www.cls.cn/telegraph")
            logger.info("页面加载完毕，请在页面中点选需要回填的日期！(关闭浏览器以退出)")
            
            # 等待直到页面被关闭
            while not page.is_closed():
                await asyncio.sleep(1)
                
        except Exception as e:
            logger.info("浏览器已关闭或发生退出。")
            
    await db.close()
    logger.info("回填任务结束，数据库连接已断开。")

if __name__ == "__main__":
    asyncio.run(main())

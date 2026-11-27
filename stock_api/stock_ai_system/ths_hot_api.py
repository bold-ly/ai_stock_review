import asyncio
import json
import logging
from datetime import datetime
from typing import List, Dict, Any
from playwright.sync_api import sync_playwright

logger = logging.getLogger(__name__)

class THSHotCrawler:
    """同花顺热股及热门板块数据爬虫"""

    def __init__(self, db_manager):
        self.db = db_manager

    @staticmethod
    def _scrape_sync(query_type: str) -> Dict[str, Any]:
        """同步 Playwright 放在线程里跑，避开 Windows Selector 事件循环不能创建子进程的问题。"""
        raw_data = {'stock': None, 'plate': None}
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                page = browser.new_page()

                def handle_response(response):
                    if 'v1/stock' in response.url and f'type={query_type}' in response.url:
                        try:
                            raw_data['stock'] = response.json()
                            logger.info(f"成功拦截热股接口: {response.url}")
                        except Exception as e:
                            logger.error(f"解析热股JSON失败: {e}")
                    elif 'v1/plate' in response.url and 'type=concept' in response.url:
                        try:
                            raw_data['plate'] = response.json()
                            logger.info(f"成功拦截板块接口: {response.url}")
                        except Exception as e:
                            logger.error(f"解析板块JSON失败: {e}")

                page.on('response', handle_response)
                stock_url = (
                    "https://dq.10jqka.com.cn/fuyao/hot_list_data/out/hot_list/v1/stock"
                    f"?stock_type=a&type={query_type}&list_type=normal"
                )
                page.goto(stock_url, timeout=15000)
                page.wait_for_timeout(2000)
                page.goto(
                    "https://dq.10jqka.com.cn/fuyao/hot_list_data/out/hot_list/v1/plate?type=concept",
                    timeout=15000,
                )
                page.wait_for_timeout(2000)
            finally:
                browser.close()
        return raw_data

    async def fetch_and_save_data(self, query_type: str = 'hour') -> bool:
        """
        拦截同花顺接口并获取数据，清洗后存入数据库
        query_type: 'hour' 1小时热股 或 'day' 24小时热股
        """
        logger.info(f"开始爬取同花顺热点数据 (type={query_type})...")
        
        try:
            raw_data = await asyncio.wait_for(
                asyncio.to_thread(self._scrape_sync, query_type),
                timeout=25.0,
            )
        except Exception as e:
            logger.error("访问同花顺页面失败: %s", e or type(e).__name__)
            return False
                
        # 开始解析入库
        current_time = datetime.now()
        trade_date = current_time.date()
        
        success = True
        
        # 处理并保存热股
        if raw_data['stock'] and 'data' in raw_data['stock']:
            try:
                stock_list = raw_data['stock']['data'].get('stock_list', [])
                parsed_stocks = []
                for item in stock_list:
                    tags = []
                    tag_info = item.get('tag', {})
                    if isinstance(tag_info, dict):
                        if tag_info.get('popularity_tag'):
                            tags.append(tag_info['popularity_tag'])
                        concept_tags = tag_info.get('concept_tag', [])
                        if isinstance(concept_tags, list):
                            tags.extend(concept_tags)
                    
                    analyse_title = item.get('analyse_title', '') or ''
                    analyse = item.get('analyse', '') or ''
                    reason = analyse_title
                    if analyse:
                        reason += "\n" + analyse if reason else analyse
                        
                    heat_val = float(item.get('rate', 0)) / 10000.0 if item.get('rate') else 0.0
                        
                    parsed_stocks.append({
                        "trade_date": trade_date,
                        "update_time": current_time,
                        "type": query_type,
                        "rank": int(item.get('order', 0)),
                        "code": str(item.get('code', '')),
                        "name": str(item.get('name', '')),
                        "tags": tags,
                        "reason": reason,
                        "change_rate": float(item.get('rise_and_fall', 0)),
                        "heat": heat_val,
                        "raw": item
                    })
                if parsed_stocks:
                    await self.db.save_ths_hot_stocks(parsed_stocks)
                    logger.info(f"保存了 {len(parsed_stocks)} 条同花顺热股数据 (type={query_type})")
            except Exception as e:
                logger.error(f"解析热股数据报错: {e}")
                success = False
        else:
            logger.warning(f"未抓取到同花顺热股数据 (type={query_type})")
            success = False
            
        # 处理并保存热门板块
        if raw_data['plate'] and 'data' in raw_data['plate']:
            try:
                plate_list = raw_data['plate']['data'].get('plate_list', [])
                parsed_plates = []
                for item in plate_list:
                    tags = []
                    if item.get('hot_tag'):
                        tags.append(item['hot_tag'])
                    if item.get('tag'):
                        tags.append(item['tag'])
                        
                    etf_info = ""
                    if item.get('etf_name'):
                        etf_info = item['etf_name']
                        if item.get('etf_rise_and_fall'):
                            chg = float(item['etf_rise_and_fall'])
                            sign = "+" if chg > 0 else ""
                            etf_info += f" {sign}{chg:.2f}%"
                            
                    heat_val = float(item.get('rate', 0)) / 10000.0 if item.get('rate') else 0.0
                    
                    parsed_plates.append({
                        "trade_date": trade_date,
                        "update_time": current_time,
                        "rank": int(item.get('order', 0)),
                        "code": str(item.get('code', '')),
                        "name": str(item.get('name', '')),
                        "tags": tags,
                        "etf_info": etf_info,
                        "change_rate": float(item.get('rise_and_fall', 0)),
                        "heat": heat_val,
                        "raw": item
                    })
                if parsed_plates:
                    await self.db.save_ths_hot_sectors(parsed_plates)
                    logger.info(f"保存了 {len(parsed_plates)} 条同花顺板块数据")
            except Exception as e:
                logger.error(f"解析板块数据报错: {e}")
                success = False
        else:
            logger.warning(f"未抓取到同花顺板块数据")
            success = False
            
        return success

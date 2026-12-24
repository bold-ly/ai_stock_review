"""
获取财经新闻数据
使用 akshare 多个新闻接口，合并去重
"""
import akshare as ak
import asyncio
import time
import random
import re
from datetime import datetime, timedelta
from typing import List, Dict, Any
from urllib.parse import urlsplit

if __name__ == "__main__" and not __package__:
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.cache_utils import SingleflightGroup


_FUTU_FETCH = SingleflightGroup()
_NEWS_SOURCE_WAIT_SECONDS = 10.0
_FUTU_FLASH_PATH = re.compile(r"/flash/[0-9]+(?:/[^/\s]+)?/?")


# # 沪深300核心成分股（覆盖主要行业），用于 stock_news_em 获取A股个股新闻
# _A_STOCK_SYMBOLS = [
#     "600519", "000858",  # 白酒：贵州茅台、五粮液
#     "601318", "601628",  # 保险：中国平安、中国人寿
#     "600036", "601166",  # 银行：招商银行、兴业银行
#     "000651", "000333",  # 家电：格力电器、美的集团
#     "600900", "601985",  # 电力：长江电力、中国核电
#     "601012", "600438",  # 光伏：隆基绿能、通威股份
#     "300750", "002594",  # 新能源：宁德时代、比亚迪
#     "600276", "300760",  # 医药：恒瑞医药、迈瑞医疗
#     "002415", "000063",  # 通信：海康威视、中兴通讯
#     "600585", "601668",  # 基建：海螺水泥、中国建筑
#     "601088", "600028",  # 能源：中国神华、中国石化
#     "002230", "688256",  # AI：科大讯飞、寒武纪
#     "600887", "002304",  # 消费：伊利股份、洋河股份
#     "601899", "600547",  # 有色：紫金矿业、山东黄金
#     "600309", "601225",  # 化工：万华化学、陕西煤业
#     "688981", "603501",  # 芯片：中芯国际、韦尔股份
#     "001979", "600048",  # 地产：招商蛇口、保利发展
#     "002714", "000895",  # 农业：牧原股份、双汇发展
#     "601111", "600029",  # 航空：中国国航、南方航空
#     "600031", "000338",  # 机械：三一重工、潍柴动力
# ]


async def _anti_crawler_delay():
    """反爬虫延迟"""
    await asyncio.sleep(random.uniform(1, 3))


def _safe_str(val) -> str:
    """安全转换为字符串，过滤 nan"""
    s = str(val) if val is not None else ""
    return "" if s.lower() == "nan" else s


async def _fetch_with_retry(fetch_fn, retry_count: int = 3, *, singleflight=None) -> List[Dict[str, Any]]:
    """线程池卸载同步源。共享任务的等待超时不释放实际在途名额。"""
    for attempt in range(retry_count):
        try:
            if attempt > 0:
                await asyncio.sleep(attempt * 2)
            await _anti_crawler_delay()
            if singleflight is None:
                work = asyncio.to_thread(fetch_fn)
            else:
                work = singleflight.do("fetch", lambda: asyncio.to_thread(fetch_fn))
            result = await asyncio.wait_for(work, timeout=_NEWS_SOURCE_WAIT_SECONDS)
            if result is not None:
                return result
        except Exception as e:
            print(f"  获取失败 (尝试 {attempt + 1}/{retry_count}): {e}")
    return []


# def fetch_news_cls(retry_count: int = 3) -> List[Dict[str, Any]]:
#     """
#     获取财联社全球财经快讯
#     接口: stock_info_global_cls
#     字段: 标题、内容、发布日期、发布时间
#     """
#     print("正在获取财联社新闻 [stock_info_global_cls]...")
#
#     def _fetch():
#         df = ak.stock_info_global_cls(symbol="全部")
#         if df is None or df.empty:
#             print("  数据为空")
#             return None
#         news_list = []
#         for _, row in df.iterrows():
#             title = _safe_str(row.get("标题", ""))
#             if not title:
#                 continue
#             pub_date = _safe_str(row.get("发布日期", ""))
#             pub_time = _safe_str(row.get("发布时间", ""))
#             news_list.append({
#                 "title": title,
#                 "content": _safe_str(row.get("内容", "")),
#                 "source": "财联社",
#                 "publish_time": f"{pub_date} {pub_time}".strip(),
#             })
#         print(f"  获取成功，共 {len(news_list)} 条")
#         return news_list
#
#     return _fetch_with_retry(_fetch, retry_count)


async def fetch_news_em(retry_count: int = 3) -> List[Dict[str, Any]]:
    """
    获取东方财富全球财经快讯
    接口: stock_info_global_em
    字段: 标题、摘要、发布时间、链接
    """
    print("正在获取东方财富新闻 [stock_info_global_em]...")

    def _fetch():
        df = ak.stock_info_global_em()
        if df is None or df.empty:
            print("  数据为空")
            return None
        news_list = []
        for _, row in df.iterrows():
            title = _safe_str(row.get("标题", ""))
            if not title:
                continue
            news_list.append({
                "title": title,
                "content": _safe_str(row.get("摘要", "")),
                "source": "东方财富",
                "publish_time": _safe_str(row.get("发布时间", "")),
                "url": _safe_str(row.get("链接", "")),
            })
        print(f"  获取成功，共 {len(news_list)} 条")
        return news_list

    return await _fetch_with_retry(_fetch, retry_count)


def _is_futu_flash_url(url: str) -> bool:
    if any(char.isspace() or ord(char) < 32 for char in url):
        return False
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    return parts.scheme == "https" and parts.netloc.lower() == "news.futunn.com" and bool(_FUTU_FLASH_PATH.fullmatch(parts.path))


async def fetch_news_futu(retry_count: int = 3) -> List[Dict[str, Any]]:
    """
    获取富途快讯-全球财经快讯
    接口: stock_info_global_futu
    字段: 标题、内容、发布时间、链接（每条均带原文链接）

    替代原新浪财经 stock_info_global_sina（该接口仅返回时间/内容，无原文链接）。
    """
    print("正在获取富途快讯新闻 [stock_info_global_futu]...")

    def _fetch():
        df = ak.stock_info_global_futu()
        if df is None or df.empty:
            print("  数据为空")
            return None
        news_list = []
        for _, row in df.iterrows():
            content = _safe_str(row.get("内容", "")).strip()
            title = _safe_str(row.get("标题", "")).strip()
            url = _safe_str(row.get("链接", "")).strip()
            if not content or not _is_futu_flash_url(url):
                continue
            # 部分快讯无独立标题，取内容前40字作为标题（与原新浪快讯口径一致）
            if not title:
                title = content[:40] + ("..." if len(content) > 40 else "")
            news_list.append({
                "title": title,
                "content": content,
                "source": "富途快讯",
                "publish_time": _safe_str(row.get("发布时间", "")),
                "url": url,
            })
        print(f"  获取成功，共 {len(news_list)} 条")
        return news_list

    return await _fetch_with_retry(_fetch, retry_count, singleflight=_FUTU_FETCH)


async def fetch_news_ths(retry_count: int = 3) -> List[Dict[str, Any]]:
    """
    获取同花顺财经-全球财经直播
    接口: stock_info_global_ths
    字段: 标题、内容、发布时间、链接
    """
    print("正在获取同花顺财经新闻 [stock_info_global_ths]...")

    def _fetch():
        df = ak.stock_info_global_ths()
        if df is None or df.empty:
            print("  数据为空")
            return None
        news_list = []
        for _, row in df.iterrows():
            title = _safe_str(row.get("标题", ""))
            if not title:
                continue
            news_list.append({
                "title": title,
                "content": _safe_str(row.get("内容", "")),
                "source": "同花顺",
                "publish_time": _safe_str(row.get("发布时间", "")),
                "url": _safe_str(row.get("链接", "")),
            })
        print(f"  获取成功，共 {len(news_list)} 条")
        return news_list

    return await _fetch_with_retry(_fetch, retry_count)


async def fetch_news_cx(retry_count: int = 3) -> List[Dict[str, Any]]:
    """
    获取财新网-财新数据通-最新新闻
    接口: stock_news_main_cx
    字段: tag、summary、url
    """
    print("正在获取财新网新闻 [stock_news_main_cx]...")

    def _fetch():
        df = ak.stock_news_main_cx()
        if df is None or df.empty:
            print("  数据为空")
            return None
        news_list = []
        for _, row in df.iterrows():
            tag = _safe_str(row.get("tag", ""))
            if not tag:
                continue
            news_list.append({
                "title": tag,
                "content": _safe_str(row.get("summary", "")),
                "source": "财新网",
                "publish_time": "",
                "url": _safe_str(row.get("url", "")),
            })
        print(f"  获取成功，共 {len(news_list)} 条")
        return news_list

    return await _fetch_with_retry(_fetch, retry_count)


# def fetch_news_stock_news_em(symbols: list = None, retry_count: int = 3) -> List[Dict[str, Any]]:
#     """
#     获取东方财富个股新闻（覆盖多个A股标的）
#     接口: stock_news_em
#     字段: 关键词, 新闻标题, 新闻内容, 发布时间, 文章来源, 新闻链接
#
#     参数:
#         symbols: 股票代码列表，不指定则使用沪深300核心成分股
#         retry_count: 重试次数
#
#     返回:
#         list: 新闻列表
#     """
#     # if symbols is None:
#     #     symbols = _A_STOCK_SYMBOLS
#
#     print(f"正在获取个股新闻 [stock_news_em]，共 {len(symbols)} 只股票...")
#     all_news = []
#     total_success = 0
#
#     for idx, symbol in enumerate(symbols):
#         _anti_crawler_delay()
#         for attempt in range(retry_count):
#             try:
#                 df = ak.stock_news_em(symbol=symbol)
#                 if df is not None and not df.empty:
#                     for _, row in df.iterrows():
#                         title = _safe_str(row.get("新闻标题", ""))
#                         if not title:
#                             continue
#                         # 取原文来源，无则标记为"东方财富(个股)"
#                         original_source = _safe_str(row.get("文章来源", ""))
#                         source_label = original_source if original_source else f"东方财富(个股-{symbol})"
#                         all_news.append({
#                             "title": title,
#                             "content": _safe_str(row.get("新闻内容", "")),
#                             "source": source_label,
#                             "publish_time": _safe_str(row.get("发布时间", "")),
#                             "url": _safe_str(row.get("新闻链接", "")),
#                         })
#                     total_success += 1
#                     if (idx + 1) % 5 == 0:
#                         print(f"  已处理 {idx + 1}/{len(symbols)} 只股票，累计 {len(all_news)} 条")
#                     break
#             except Exception as e:
#                 if attempt < retry_count - 1:
#                     time.sleep(2)
#                 else:
#                     print(f"  股票 {symbol} 获取失败: {e}")
#
#     print(f"  个股新闻获取完成，成功 {total_success}/{len(symbols)} 只，共 {len(all_news)} 条")
#     return all_news


async def fetch_news_wallstreetcn(retry_count: int = 3, max_items: int = 200) -> List[Dict[str, Any]]:
    """
    获取华尔街见闻新闻数据
    接口: api-one-wscn.awtmt.com
    数据源: 7x24快讯 (A股+全球) + 资讯文章 (A股+全球)

    参数:
        retry_count: 重试次数
        max_items: 每个频道最大获取条数

    返回:
        list: 新闻列表
    """
    import httpx

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                       "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "application/json",
    }

    all_news = []
    seen_ids = set()

    async with httpx.AsyncClient(headers=headers, timeout=4.0, trust_env=False, verify=False) as client:
        async def _safe_get_lives(channel: str, label: str) -> list:
            """获取7x24快讯 (异步非阻塞)"""
            print(f"  正在获取{label} [lives/{channel}]...")
            items = []
            cursor = 0
            page = 0
            while len(items) < max_items:
                page += 1
                url = (
                    f"https://api-one-wscn.awtmt.com/apiv1/content/lives"
                    f"?channel={channel}&client=pc&cursor={cursor}&limit=50"
                )
                for attempt in range(retry_count):
                    try:
                        if attempt > 0:
                            await asyncio.sleep(attempt * 1.5)
                        await _anti_crawler_delay()
                        r = await client.get(url)
                        if r.status_code == 200:
                            data = r.json()
                            if data.get("code") == 20000:
                                page_items = data["data"].get("items", [])
                                for it in page_items:
                                    nid = it.get("id")
                                    if nid in seen_ids:
                                        continue
                                    seen_ids.add(nid)
                                    title = _safe_str(it.get("title", "")).strip()
                                    content_text = _safe_str(it.get("content_text", ""))
                                    if not title:
                                        title = content_text[:50] + ("..." if len(content_text) > 50 else "")
                                    if not title:
                                        continue
                                    ts = it.get("display_time", 0)
                                    pub_time = datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S") if ts else ""
                                    items.append({
                                        "title": title,
                                        "content": content_text,
                                        "source": f"华尔街见闻·快讯",
                                        "publish_time": pub_time,
                                        "url": f"https://wallstreetcn.com/lives/{nid}" if nid else "",
                                    })
                                next_cursor = data["data"].get("next_cursor", 0)
                                if not next_cursor or next_cursor == cursor or not page_items:
                                    print(f"    {label} 获取完成，共 {len(items)} 条 (已翻 {page} 页)")
                                    return items
                                cursor = next_cursor
                                break
                            else:
                                print(f"    {label} API返回异常: {data.get('message')}")
                                return items
                    except (httpx.ConnectError, httpx.TimeoutException, httpx.NetworkError) as e:
                        print(f"    {label} 网络不可达/超时，快速熔断跳过: {e}")
                        return items
                    except Exception as e:
                        if attempt < retry_count - 1:
                            await asyncio.sleep(1.5)
                        else:
                            print(f"    {label} 获取失败 (第{page}页): {e}")
                            return items
            print(f"    {label} 获取完成，共 {len(items)} 条 (已达上限)")
            return items

        async def _safe_get_articles(category: str, label: str) -> list:
            """获取资讯文章（单次异步请求，不支持游标翻页）"""
            print(f"  正在获取{label} [articles/{category}]...")
            items = []
            url = (
                f"https://api-one-wscn.awtmt.com/apiv1/content/articles"
                f"?category={category}&limit=50&platform=wscn-platform"
            )
            for attempt in range(retry_count):
                try:
                    if attempt > 0:
                        await asyncio.sleep(attempt * 1.5)
                    await _anti_crawler_delay()
                    r = await client.get(url)
                    if r.status_code == 200:
                        data = r.json()
                        if data.get("code") == 20000:
                            raw = data.get("data")
                            if isinstance(raw, str):
                                try:
                                    import json
                                    raw = json.loads(raw)
                                except Exception:
                                    print(f"    {label} data字段JSON解析失败, 原始内容前200字符: {raw[:200]}")
                                    return items
                            if isinstance(raw, list):
                                page_items = raw
                            elif isinstance(raw, dict):
                                page_items = raw.get("items", [])
                            else:
                                print(f"    {label} 返回数据格式异常: {type(raw)}")
                                return items
                            for it in page_items:
                                nid = it.get("id")
                                if nid in seen_ids:
                                    continue
                                seen_ids.add(nid)
                                title = _safe_str(it.get("title", "")).strip()
                                if not title:
                                    continue
                                ts = it.get("display_time", 0)
                                pub_time = datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S") if ts else ""
                                items.append({
                                    "title": title,
                                    "content": _safe_str(it.get("content_short", "")),
                                    "source": "华尔街见闻·资讯",
                                    "publish_time": pub_time,
                                    "url": _safe_str(it.get("uri", "")),
                                })
                            print(f"    {label} 获取完成，共 {len(items)} 条")
                            return items
                        else:
                            print(f"    {label} API返回异常: {data.get('message')}")
                            return items
                except (httpx.ConnectError, httpx.TimeoutException, httpx.NetworkError) as e:
                    print(f"    {label} 网络不可达/超时，快速熔断跳过: {e}")
                    return items
                except Exception as e:
                    if attempt < retry_count - 1:
                        await asyncio.sleep(1.5)
                    else:
                        print(f"    {label} 获取失败: {e}")
            return items

        # 并发执行快讯与文章抓取
        results = await asyncio.gather(
            _safe_get_lives("global-channel", "华尔街见闻·全球快讯"),
            _safe_get_lives("a-stock-channel", "华尔街见闻·A股快讯"),
            _safe_get_articles("global", "华尔街见闻·全球资讯"),
            _safe_get_articles("shares", "华尔街见闻·A股资讯"),
            return_exceptions=True
        )
        for res in results:
            if isinstance(res, list):
                all_news.extend(res)

    print(f"  华尔街见闻共获取 {len(all_news)} 条新闻")
    return all_news


async def fetch_all_news(retry_count: int = 3) -> List[Dict[str, Any]]:
    """
    合并多个数据源，按标题去重

    数据源: 富途快讯 → 同花顺 → 东方财富全球快讯 → 财新网 → 华尔街见闻

    返回:
        list: 合并去重后的新闻列表
    """
    all_news = []

    # # 1. 财联社
    # try:
    #     all_news.extend(await fetch_news_cls(retry_count))
    # except Exception as e:
    #     print(f"获取财联社新闻失败: {e}")

    # 1. 富途快讯（替代原新浪财经，全部带原文链接）
    try:
        all_news.extend(await fetch_news_futu(retry_count))
    except Exception as e:
        print(f"获取富途快讯新闻失败: {e}")

    # 2. 同花顺
    try:
        all_news.extend(await fetch_news_ths(retry_count))
    except Exception as e:
        print(f"获取同花顺财经新闻失败: {e}")


    # 3. 东方财富全球快讯
    try:
        all_news.extend(await fetch_news_em(retry_count))
    except Exception as e:
        print(f"获取东方财富全球快讯失败: {e}")

    # 4. 财新网
    try:
        all_news.extend(await fetch_news_cx(retry_count))
    except Exception as e:
        print(f"获取财新网新闻失败: {e}")

    # # 6. 个股新闻（沪深300核心成分股）
    # try:
    #     all_news.extend(await fetch_news_stock_news_em(retry_count=retry_count))
    # except Exception as e:
    #     print(f"获取个股新闻失败: {e}")

    # 5. 华尔街见闻
    try:
        all_news.extend(await fetch_news_wallstreetcn(retry_count))
    except Exception as e:
        print(f"获取华尔街见闻新闻失败: {e}")

    # 按标题去重（保留首次出现）
    seen = set()
    unique = []
    for item in all_news:
        title = item["title"].strip()
        if title and title not in seen:
            seen.add(title)
            unique.append(item)

    print(f"全部数据合并去重后共 {len(unique)} 条新闻（原始 {len(all_news)} 条）")
    return unique

if __name__ == "__main__":
    news = asyncio.run(fetch_all_news())
    for n in news[:5]:
        print(f"[{n['source']}] {n['title']}")

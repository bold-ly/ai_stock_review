"""
游资市场总涨幅 — 服务层
编排数据拉取、聚合、回退逻辑
"""
import logging
import sys
import os
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional

# 确保 stock_ai_system 可导入
current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, "../stock_ai_system")
if stock_ai_system_path not in sys.path:
    sys.path.insert(0, os.path.abspath(stock_ai_system_path))

# 真实数据拉取接口导入
try:
    from stock_ai_system.index_hot_money.market_increase import fetch_market_increase_data
    _REAL_DATA_AVAILABLE = True
except ImportError:
    _REAL_DATA_AVAILABLE = False
    fetch_market_increase_data = None

try:
    from stock_ai_system.db_manager_async import get_async_db
except ImportError:
    try:
        from db_manager_async import get_async_db
    except ImportError:
        get_async_db = None

logger = logging.getLogger(__name__)


def get_trading_days(base_date_str: str, count: int = 7) -> List[str]:
    """获取基准日期往前（含当前日）的 N 个交易日（排除周末）"""
    try:
        base_date = datetime.strptime(base_date_str, "%Y-%m-%d")
    except ValueError:
        base_date = datetime.now()
    
    dates = []
    current = base_date
    # 限制死循环，最多往前找 30 天
    max_days = 30
    while len(dates) < count and max_days > 0:
        # 0 = Monday, 5 = Saturday, 6 = Sunday
        if current.weekday() < 5:
            dates.append(current.strftime("%Y-%m-%d"))
        current -= timedelta(days=1)
        max_days -= 1
    
    # 升序排列，以便前台展示（从最老的一天到最新的一天）
    dates.reverse()
    return dates


class IndexHotMoneyService:
    """游资市场总涨幅数据服务类"""

    def __init__(self):
        pass

    @property
    def db_manager(self):
        try:
            return get_async_db()
        except Exception:
            logger.warning("DatabaseManager 不可用，板块映射将不可用")
            return None

    async def get_market_increase_data(self, date: str, days: int, sub_tab: str) -> Dict[str, Any]:
        """获取市场总涨幅分析数据（市场详情/市场涨幅）— DB优先，API兜底"""
        logger.info(f"获取市场总涨幅数据: date={date}, days={days}, sub_tab={sub_tab}")

        db = self.db_manager

        # ── 1. 优先读 DB 缓存（调度器每10分钟写入）─────────────────
        if db:
            cached = await db.get_market_increase_cache(date, days, sub_tab)
            if cached and cached.get("items"):
                logger.info(f"从 DB 缓存获取市场总涨幅: {len(cached['items'])} 条 ({date}, {days}d/{sub_tab})")
                return cached

            # 尝试回退查找最近已缓存交易日
            fallback_dates = get_trading_days(date, count=7)
            for fallback_date in reversed(fallback_dates):
                if fallback_date == date:
                    continue
                cached = await db.get_market_increase_cache(fallback_date, days, sub_tab)
                if cached and cached.get("items"):
                    logger.info(f"回退到缓存日期 {fallback_date}, 返回 {len(cached['items'])} 条")
                    return cached

        # ── 2. DB 无数据，回退到实时 API ──────────────────────────
        if _REAL_DATA_AVAILABLE:
            try:
                result = await fetch_market_increase_data(
                    date=date, days=days, sub_tab=sub_tab,
                    db_manager=db,
                )
                if result and result.get("items"):
                    logger.info(f"实时API返回 {len(result['items'])} 条")
                    return result
            except Exception as e:
                logger.error(f"从数据源获取市场总涨幅数据失败: {e}")

        logger.warning(f"DB缓存和实时API均失败，回退到 Mock (date={date})")

        # ── 3. 最终 Fallback 到 Mock 数据 ─────────────────────────
        dates = get_trading_days(date, count=days)
        date_range_str = f"{dates[0]} 至 {dates[-1]}" if dates else date
        if sub_tab == 'details':
            items = self._get_mock_market_details(date, days)
        else:
            items = self._get_mock_market_increase(date, days)
        return {"items": items, "dateRange": date_range_str}

    async def get_industry_analysis_data(self, date: str, days: int, sort_by: str) -> List[Dict[str, Any]]:
        """获取资金行业分析的时间线卡片数据（读 concept_board_daily 表）"""
        logger.info(f"获取资金行业分析数据: date={date}, days={days}, sort_by={sort_by}")
        display_days = days if days and days > 0 else 5

        try:
            db = self.db_manager
            if db:
                trading_dates = get_trading_days(date, count=display_days)
                timeline_data = []
                has_real_data = False

                for i, dt in enumerate(trading_dates):
                    is_latest = (i == len(trading_dates) - 1)
                    from datetime import datetime
                    items = await db.get_concept_board_daily(
                        trade_date=datetime.strptime(dt, "%Y-%m-%d").date(), limit=20
                    )

                    sectors_list = []
                    if items:
                        has_real_data = True
                        for sec in items:
                            vol = sec.get("turnover", 0)  # 已为亿元
                            net = (sec.get("netMoneyFlow", 0) or 0) / 1e8  # 元 → 亿
                            pct = sec.get("changePct", 0)

                            sectors_list.append({
                                "name": sec.get("sectorName", ""),
                                "volume": f"{vol:.1f}亿",
                                "volumeVal": vol,
                                "increasePct": f"{pct:+.2f}%" if pct > 0 else f"{pct:.2f}%",
                                "increaseVal": pct,
                                "netAmount": f"{net:+.1f}亿" if net > 0 else f"{net:.1f}亿",
                                "netAmountVal": net
                            })

                        # 排序
                        if sort_by in ('turnover', 'volume'):
                            sectors_list.sort(key=lambda x: x["volumeVal"], reverse=True)
                        elif sort_by in ('net_inflow', 'net'):
                            sectors_list.sort(key=lambda x: x["netAmountVal"], reverse=True)
                        elif sort_by in ('increase', 'pct'):
                            sectors_list.sort(key=lambda x: x["increaseVal"], reverse=True)
                        else:
                            sectors_list.sort(key=lambda x: x["volumeVal"], reverse=True)

                        for rank_idx, sec in enumerate(sectors_list):
                            sec["rank"] = rank_idx + 1
                            del sec["volumeVal"]
                            del sec["increaseVal"]
                            del sec["netAmountVal"]

                    timeline_data.append({
                        "date": dt[5:].replace('-', '/'),
                        "fullDate": dt,
                        "isLatest": is_latest,
                        "sectors": sectors_list
                    })

                if has_real_data:
                    return timeline_data
        except Exception as e:
            logger.error(f"获取资金行业分析数据失败，回退Mock: {e}")

        return self._get_mock_industry_analysis(date, display_days, sort_by)

    async def get_sector_constituent_stocks(self, sector_name: str, date: str) -> List[Dict[str, Any]]:
        """获取某个板块的 constituent 股票列表（真实数据）"""
        logger.info(f"获取板块 {sector_name} 的成分股数据: date={date}")

        try:
            from stock_ai_system.concept_map_cache import load_concept_map
            from stock_ai_system.eastmoney_api import fetch_all_stocks_snapshot_cached
            from collections import defaultdict

            concept_map = load_concept_map()
            if not concept_map:
                return []

            # 反转概念映射
            reversed_map = defaultdict(list)
            for code, concepts in concept_map.items():
                for c in concepts:
                    reversed_map[c].append(code)
            sector_codes = reversed_map.get(sector_name, [])
            if not sector_codes:
                # 精确匹配失败，尝试模糊搜索
                for name, codes in reversed_map.items():
                    if sector_name in name or name in sector_name:
                        sector_codes = codes
                        logger.info(f"板块匹配(模糊): '{sector_name}' -> '{name}'")
                        break
            if not sector_codes:
                logger.warning(f"板块 '{sector_name}' 在概念映射中未找到")
                return []

            # 全市场快照
            snapshots = await fetch_all_stocks_snapshot_cached()
            if not snapshots:
                return []

            # 匹配成分股行情
            result = []
            for code in sector_codes:
                snap = snapshots.get(code)
                if not snap:
                    continue
                pct = snap.get("changePct", 0)
                amt = snap.get("amount", 0)
                result.append({
                    "stockCode": code,
                    "stockName": snap.get("name", ""),
                    "increasePct": f"{pct:+.2f}%",
                    "mainBuy": "-",
                    "mainSell": "-",
                    "netAmount": "-",
                    "turnoverRate": f"{snap.get('turnoverRate', 0):.2f}%",
                    "circulatingValue": f"{snap.get('circulatingValue', 0) / 1e8:.1f}亿",
                    "appearances": "-",
                    "netInflowDays": 0,
                })

            result.sort(key=lambda x: float(x["increasePct"].replace("%", "").replace("+", "")), reverse=True)
            return result
        except Exception as e:
            logger.error(f"获取板块成分股失败: {e}")
            return []

    # ── Mock 数据生成细节 ──────────────────────────────────

    def _get_mock_market_increase(self, date: str, days: int) -> List[Dict[str, Any]]:
        """模拟“市场涨幅”个股表格数据（共 50 条）"""
        stocks_pool = [
            ("秋田微", "300939", "面板、智能驾驶", 48.1),
            ("鸿仕达", "920125", "芯片、半导体", 28.6),
            ("工业富联", "601138", "AI算力、服务器", 1250.0),
            ("赛力斯", "601127", "智能驾驶、新能源车", 850.5),
            ("中科曙光", "603019", "芯片、超级计算", 390.2),
            ("寒武纪", "688256", "芯片、AI算力", 540.8),
            ("宁德时代", "300750", "固态电池、储能", 2200.0),
            ("比亚迪", "002594", "新能源车、锂电池", 1950.0),
            ("立讯精密", "002475", "消费电子、面板", 820.4),
            ("歌尔股份", "002241", "消费电子、智能眼镜", 250.6),
            ("中兴通讯", "000063", "通信设备、光通信", 420.7),
            ("科大讯飞", "002230", "AI应用、大模型", 350.3),
            ("浪潮信息", "000977", "AI算力、服务器", 280.9),
            ("光迅科技", "002281", "光通信、CPO", 185.3),
            ("拓维信息", "002261", "华为昇腾、软件开发", 140.2),
            ("昆仑万维", "300418", "AI应用、游戏", 195.4),
            ("三七互娱", "002555", "网络游戏", 220.1),
            ("蓝色光标", "300058", "广告营销、AIGC", 112.5),
            ("张江高科", "600895", "张江地产、光刻机", 175.6),
            ("万丰奥威", "002085", "低空经济、飞行汽车", 190.2)
        ]
        
        # 复制并扩充到 50 条
        list_data = []
        for i in range(50):
            pool_idx = i % len(stocks_pool)
            tpl = stocks_pool[pool_idx]
            
            # 微调涨幅和资金，防止每行都一样
            factor = 1.0 - (i * 0.015)
            inc_pct = -3.07 * factor
            main_buy = round(17.2 * factor, 1)
            main_sell = -round(14.7 * factor, 1)
            net_amt = round(main_buy + main_sell, 1)
            turnover = round(129.13 * (1.0 - i * 0.012), 2)
            vol = round(52.5 * factor, 1)
            circ = round(tpl[3] * (0.9 + (i % 3) * 0.1), 1)
            
            list_data.append({
                "rank": i + 1,
                "stockCode": tpl[1],
                "stockName": tpl[0],
                "sectorName": tpl[2],
                "increasePct": f"{inc_pct:+.2f}%" if inc_pct > 0 else f"{inc_pct:.2f}%",
                "mainBuy": f"{main_buy:.1f}亿",
                "mainSell": f"{main_sell:.1f}亿",
                "netAmount": f"{net_amt:+.1f}亿" if net_amt > 0 else f"{net_amt:.1f}亿",
                "turnoverRate": f"{turnover:.2f}%",
                "volume": f"{vol:.1f}亿",
                "circulatingValue": f"{circ:.1f}亿",
                "appearances": "游资" if i % 4 == 0 else "-",
                "netInflowDays": max(1, 5 - (i % 4))
            })
            
        return list_data

    def _get_mock_market_details(self, date: str, days: int) -> List[Dict[str, Any]]:
        """模拟“市场详情”板块折叠表格数据（包含内外嵌套关系）"""
        sectors_info = [
            ("芯片", "-3.07%", "20030.9亿", "-20893.5亿", "-862.7亿", "78129.1亿", "288241.6亿", 2, 48028),
            ("航天", "+1.25%", "8540.2亿", "-8120.5亿", "419.7亿", "25401.3亿", "9540.2亿", 4, 38102),
            ("智能驾驶", "-0.85%", "12450.5亿", "-12800.2亿", "-349.7亿", "38920.4亿", "14820.5亿", 1, 29012),
            ("面板", "-4.12%", "6850.1亿", "-7450.8亿", "-600.7亿", "22010.5亿", "8410.2亿", 0, 18501),
            ("半导体", "-2.95%", "18540.2亿", "-19100.5亿", "-560.3亿", "68140.2亿", "24850.0亿", 2, 42095),
            ("AI算力", "+4.52%", "22450.8亿", "-21002.1亿", "1448.7亿", "82450.1亿", "32400.5亿", 5, 52140),
            ("低空经济", "+2.85%", "9540.3亿", "-8950.1亿", "590.2亿", "34501.2亿", "12540.3亿", 3, 31054),
            ("机器人", "-1.54%", "7450.2亿", "-7980.5亿", "-530.3亿", "24102.5亿", "9850.2亿", 1, 21450),
            ("固态电池", "-0.92%", "9820.5亿", "-10120.1亿", "-299.6亿", "31240.2亿", "13420.5亿", 2, 28145),
            ("光伏", "-5.23%", "5420.1亿", "-6201.5亿", "-781.4亿", "18240.1亿", "7840.1亿", 0, 12054)
        ]
        
        details_data = []
        for i, item in enumerate(sectors_info):
            sector_name = item[0]
            # 获取成分股明细
            stocks = self._get_mock_constituent_stocks(sector_name)
            
            details_data.append({
                "rank": i + 1,
                "sectorName": sector_name,
                "increasePct": item[1],
                "mainBuy": item[2],
                "mainSell": item[3],
                "netAmount": item[4],
                "volume": item[5],
                "circulatingValue": item[6],
                "netInflowDays": item[7],
                "intensity": item[8],
                "stocks": stocks  # 嵌套的成分股列表
            })
        return details_data

    def _get_mock_constituent_stocks(self, sector_name: str) -> List[Dict[str, Any]]:
        """模拟单个板块下的 constituent 股票列表（用于折叠展开和双击弹窗）"""
        # 根据板块名称，返回一些定制或默认的个股数据
        constituent_map = {
            "芯片": [
                ("鸿仕达", "920125", "+46.52%", "0", "0", "0", "104.83", "28.6亿", "游资", 0),
                ("中科曙光", "603019", "+1.25%", "2.5亿", "-1.8亿", "0.7亿", "12.54", "390.2亿", "主力", 3),
                ("寒武纪", "688256", "-3.50%", "4.2亿", "-4.9亿", "-0.7亿", "8.95", "540.8亿", "-", 1),
                ("紫光国微", "002049", "-1.85%", "1.5亿", "-2.1亿", "-0.6亿", "4.12", "450.2亿", "-", 2),
                ("长电科技", "600584", "-2.40%", "1.1亿", "-1.5亿", "-0.4亿", "5.62", "380.5亿", "-", 1)
            ],
            "航天": [
                ("航天电子", "600879", "+10.02%", "1.8亿", "-0.9亿", "0.9亿", "15.42", "220.5亿", "游资", 4),
                ("中国卫星", "600118", "+5.24%", "1.2亿", "-0.8亿", "0.4亿", "8.92", "185.6亿", "游资", 3),
                ("航天动力", "600343", "+3.15%", "0.8亿", "-0.5亿", "0.3亿", "11.20", "98.4亿", "主力", 2),
                ("航天科技", "000901", "+1.54%", "0.5亿", "-0.6亿", "-0.1亿", "6.50", "112.3亿", "-", 1),
                ("航天晨光", "600501", "-0.85%", "0.3亿", "-0.4亿", "-0.1亿", "4.20", "84.5亿", "-", 0)
            ],
            "智能驾驶": [
                ("顿兵科技", "603035", "+9.98%", "2.1亿", "-1.2亿", "0.9亿", "22.50", "65.4亿", "游资", 3),
                ("赛力斯", "601127", "+2.54%", "8.5亿", "-7.2亿", "1.3亿", "14.20", "850.5亿", "主力", 4),
                ("均胜电子", "600699", "-1.25%", "1.4亿", "-1.8亿", "-0.4亿", "5.60", "220.4亿", "-", 1),
                ("德赛西威", "002920", "-2.15%", "2.2亿", "-2.8亿", "-0.6亿", "3.90", "510.6亿", "-", 2),
                ("华阳集团", "002906", "-3.02%", "0.5亿", "-0.8亿", "-0.3亿", "4.80", "125.4亿", "-", 0)
            ]
        }
        
        # 默认列表，若未命中特定行业则返回默认结构
        default_stocks = [
            ("个股A", "600001", "+1.25%", "0.8亿", "-0.5亿", "0.3亿", "5.45", "45.0亿", "游资", 1),
            ("个股B", "300002", "-2.10%", "1.2亿", "-1.5亿", "-0.3亿", "8.90", "82.4亿", "主力", 2),
            ("个股C", "000003", "+0.00%", "0.4亿", "-0.4亿", "0.0亿", "3.20", "35.2亿", "-", 0),
            ("个股D", "600004", "-1.45%", "0.6亿", "-0.9亿", "-0.3亿", "4.15", "62.1亿", "-", 1),
            ("个股E", "300005", "+3.42%", "1.5亿", "-1.1亿", "0.4亿", "12.80", "98.5亿", "游资", 3)
        ]
        
        matched = constituent_map.get(sector_name, default_stocks)
        
        result = []
        for item in matched:
            result.append({
                "stockCode": item[1],
                "stockName": item[0],
                "increasePct": item[2],
                "mainBuy": item[3],
                "mainSell": item[4],
                "netAmount": item[5],
                "turnoverRate": item[6],
                "circulatingValue": item[7],
                "appearances": item[8],
                "netInflowDays": item[9]
            })
        return result

    def _get_mock_industry_analysis(self, date_str: str, days: int, sort_by: str) -> List[Dict[str, Any]]:
        """模拟资金行业分析的流动卡片数据（按列分布，每列代表一天，包含多个板块卡片）"""
        display_days = days if days and days > 0 else 5
        trading_dates = get_trading_days(date_str, count=display_days)
        
        # 定义一个行业和数据的模板池，用于在各交易日间流转和洗牌
        base_sectors = [
            # (板块名, 成交额基准(亿), 涨幅基准(%), 净流入基准(亿))
            ("航天", 87.3, +24.8, 2.2),
            ("芯片", 125.4, -3.07, -15.4),
            ("半导体", 148.0, -2.95, -12.3),
            ("人工智能", 210.5, +4.85, 18.5),
            ("低空经济", 95.2, +2.85, 3.4),
            ("机器人", 65.4, -1.54, -2.1),
            ("新能源车", 175.2, +1.15, 8.5),
            ("固态电池", 84.1, -0.92, -1.8),
            ("光伏", 72.3, -5.23, -6.4),
            ("消费电子", 112.5, +1.42, 2.8),
            ("医药生物", 92.4, -0.85, -1.2),
            ("白酒", 135.0, -1.25, -5.0)
        ]
        
        timeline_data = []
        for i, dt in enumerate(trading_dates):
            # 对各日的数据进行微小的随机扰动和排序
            sectors_list = []
            is_latest = (i == len(trading_dates) - 1)
            
            for name, vol, pct, net in base_sectors:
                # 每天加点扰动值，防止数据死板
                day_offset = (i - 3) * 0.1
                perturbed_vol = max(10.0, round(vol * (1.0 + day_offset * 0.4), 1))
                perturbed_pct = round(pct + (i % 3 - 1) * 0.8, 2)
                perturbed_net = round(net * (1.0 + day_offset * 0.3) + (i % 2 - 0.5) * 2, 1)
                
                sectors_list.append({
                    "name": name,
                    "volume": f"{perturbed_vol:.1f}亿",
                    "volumeVal": perturbed_vol,  # 排序辅助值
                    "increasePct": f"{perturbed_pct:+.2f}%" if perturbed_pct > 0 else f"{perturbed_pct:.2f}%",
                    "increaseVal": perturbed_pct,  # 排序辅助值
                    "netAmount": f"{perturbed_net:+.1f}亿" if perturbed_net > 0 else f"{perturbed_net:.1f}亿",
                    "netAmountVal": perturbed_net  # 排序辅助值
                })
            
            # 根据排序字段重新对本列的板块进行排序
            if sort_by == 'turnover' or sort_by == 'volume':
                sectors_list.sort(key=lambda x: x["volumeVal"], reverse=True)
            elif sort_by == 'net_inflow' or sort_by == 'net':
                sectors_list.sort(key=lambda x: x["netAmountVal"], reverse=True)
            elif sort_by == 'increase' or sort_by == 'pct':
                sectors_list.sort(key=lambda x: x["increaseVal"], reverse=True)
            else:
                # 默认按成交额排序
                sectors_list.sort(key=lambda x: x["volumeVal"], reverse=True)
                
            # 填入排名
            for rank_idx, sec in enumerate(sectors_list):
                sec["rank"] = rank_idx + 1
                # 清除排序辅助值，节省流量
                del sec["volumeVal"]
                del sec["increaseVal"]
                del sec["netAmountVal"]
                
            timeline_data.append({
                "date": dt[5:].replace('-', '/'),  # 格式化为 MM/DD
                "fullDate": dt,
                "isLatest": is_latest,
                "sectors": sectors_list
            })
            
        return timeline_data

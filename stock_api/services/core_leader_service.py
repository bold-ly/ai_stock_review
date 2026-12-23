"""
核心龙头服务
提供核心龙头识别与缓存功能
"""
import sys
import os
import logging
from datetime import datetime, date
from typing import Optional, Dict, Any, List

current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, '../stock_ai_system')
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from stock_ai_system.get_core_leader import get_core_leaders
from stock_ai_system.db_manager_async import get_async_db
from stock_ai_system.trading_utils import get_previous_trading_day
import asyncio
from core.cache_utils import dashboard_cache

logger = logging.getLogger(__name__)


class CoreLeaderService:
    """核心龙头服务"""

    @property
    def db_manager(self):
        return get_async_db()

    async def get_analysis(self, retry_count: int = 3, trade_date: str = None, force_refresh: bool = False) -> Optional[Dict[str, Any]]:
        """
        获取核心龙头分析数据

        参数:
            retry_count: 重试次数
            trade_date: 查询日期 (YYYY-MM-DD)，不指定则实时获取
            force_refresh: 是否强制刷新

        返回:
            dict: 龙头分析数据
        """
        # 指定日期 → 从数据库查询
        if trade_date:
            target_date = datetime.strptime(trade_date, "%Y-%m-%d").date()
            if target_date == datetime.now().date():
                return await self._do_fetch(retry_count, force_refresh)
            return await self._get_by_date(trade_date)

        # 当日 → 实时拉取或读库
        return await self._do_fetch(retry_count, force_refresh)

    async def _get_by_date(self, trade_date: str) -> Optional[Dict[str, Any]]:
        """从数据库获取历史龙头数据"""
        if not self.db_manager:
            return None
        try:
            target_date = datetime.strptime(trade_date, "%Y-%m-%d").date()
            result = await self.db_manager.get_core_leader(trade_date=target_date)
            if result:
                result["from_cache"] = True
            return result
        except Exception as e:
            logger.warning(f"从数据库获取核心龙头失败: {e}")
            return None

    async def _do_fetch(self, retry_count: int = 3, force_refresh: bool = False) -> Optional[Dict[str, Any]]:
        """实时获取龙头数据并入库"""
        
        cache_key = "core_leader_realtime"
        
        # 1. 如果不是强制刷新，优先检查内存缓存
        if not force_refresh:
            cached_data = dashboard_cache.get(cache_key)
            if cached_data:
                logger.info("从内存 TTL 缓存获取核心龙头数据")
                return cached_data
                
            # 2. 如果内存没命中，优先查数据库当天的最新记录（盘中超过5分钟或不足5条时自动刷新）
            if self.db_manager:
                try:
                    today = date.today()
                    cached = await self.db_manager.get_core_leader(trade_date=today)
                    if cached:
                        is_stale = False
                        try:
                            from stock_ai_system.trading_utils import is_trading_time
                            if is_trading_time():
                                leaders_cnt = len(cached.get("leaders") or [])
                                upd_str = str(cached.get("update_time") or cached.get("updateTime") or "").strip()
                                age_sec = 9999
                                if upd_str:
                                    try:
                                        upd_dt = datetime.strptime(upd_str[:19], "%Y-%m-%d %H:%M:%S")
                                        age_sec = (datetime.now() - upd_dt).total_seconds()
                                    except Exception:
                                        pass
                                if leaders_cnt < 5 or age_sec > 300:
                                    is_stale = True
                                    logger.info(f"盘中核心龙头库缓存过期(count={leaders_cnt}, age={age_sec:.0f}s)，触发刷新")
                        except Exception:
                            pass
                        if not is_stale:
                            logger.info("从数据库获取到今日核心龙头数据(纯读库)")
                            cached["from_cache"] = True
                            dashboard_cache.set(cache_key, cached, ttl_seconds=30)
                            return cached
                except Exception as e:
                    logger.warning(f"从数据库获取今日核心龙头失败: {e}")

        # 3. 强制刷新 或 数据库没数据/盘中过期时，拉取外网实时数据（带硬超时）
        logger.info("开始拉取核心龙头数据(强制刷新或数据库无数据/过期)...")
        try:
            data = await asyncio.wait_for(
                asyncio.to_thread(get_core_leaders, retry_count),
                timeout=15.0,
            )
        except asyncio.TimeoutError:
            logger.warning("拉取核心龙头数据超时(15s)，回退读库")
            data = None

        if not data or not data.get("leaders"):
            logger.warning("未获取到核心龙头数据")
            # 尝试从数据库获取今日已有数据
            if self.db_manager:
                today = date.today()
                cached = await self.db_manager.get_core_leader(trade_date=today)
                if cached:
                    cached["from_cache"] = True
                    return cached
            return None

        # 入库
        if self.db_manager:
            try:
                await self.db_manager.save_core_leader(data)
                logger.info(f"核心龙头数据已入库: {len(data.get('leaders', []))} 只")
            except Exception as e:
                logger.warning(f"保存核心龙头数据失败: {e}")

        data["from_cache"] = False
        dashboard_cache.set(cache_key, data, ttl_seconds=30)
        return data

    async def get_history_analysis(self, end_date: str = None, days: int = 8, force_refresh: bool = False) -> List[Dict[str, Any]]:
        """
        获取历史多日的涨停龙头聚合数据（用于前端按列展示）
        """
        if not end_date:
            end_date = datetime.now().strftime("%Y-%m-%d")
            
        target_date = datetime.strptime(end_date, "%Y-%m-%d")
        
        result_list = []
        # 从最近的一天往前推
        current_date = target_date
        
        # 为了提高效率，并发获取多天的数据
        tasks = []
        dates_to_fetch = []
        
        for i in range(days):
            if i == 0:
                dt = current_date
                # 如果当前是周末，往前推到最近的交易日
                if dt.weekday() >= 5:
                    from stock_ai_system.trading_utils import get_previous_trading_day
                    dt = get_previous_trading_day(dt, days_back=1)
            else:
                from stock_ai_system.trading_utils import get_previous_trading_day
                dt = get_previous_trading_day(dates_to_fetch[-1], days_back=1)
            dates_to_fetch.append(dt)
            
            dt_str = dt.strftime("%Y-%m-%d")
            # 调用获取单日分析的方法
            is_today = (dt.date() == datetime.now().date())
            tasks.append(self.get_analysis(trade_date=dt_str, force_refresh=(force_refresh if is_today else False)))
            
        daily_results = await asyncio.gather(*tasks)
        
        for i, dt in enumerate(dates_to_fetch):
            dt_str = dt.strftime("%Y-%m-%d")
            data = daily_results[i]
            
            # 获取当天的龙虎榜数据以补充净额
            lhb_net_amounts = {}
            if self.db_manager:
                try:
                    from services.lhb_detail_service import get_lhb_data
                    # get_lhb_data returns list of dicts with Chinese keys
                    lhb_list = await get_lhb_data(start_date=dt.strftime("%Y%m%d"))
                    if lhb_list:
                        for lhb in lhb_list:
                            # 数据库中金额单位通常是元
                            code_val = str(lhb.get('代码', ''))
                            lhb_net_amounts[code_val] = lhb.get('龙虎榜净买额', 0)
                except Exception as e:
                    logger.warning(f"获取龙虎榜净额失败 {dt_str}: {e}")
            
            week_days = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
            
            # 构建前端所需格式
            col = {
                "date": dt.strftime("%m/%d"),
                "dayOfWeek": week_days[dt.weekday()],
                "isLatest": (i == 0),
                "total": data.get("total_limit_up", 0) if data else 0,
                "stocks": []
            }
            
            if data and data.get("leaders"):
                for idx, leader in enumerate(data.get("leaders", [])):
                    code = leader.get("code")
                    net_amount = lhb_net_amounts.get(code)
                    
                    if net_amount is not None:
                        try:
                            net_num = float(net_amount)
                        except (TypeError, ValueError):
                            net_num = 0.0
                        if net_num != 0:
                            # 单位是元，转换成易读的 万 或 亿
                            if abs(net_num) >= 100000000:
                                net_str = f"{net_num / 100000000:.2f}亿"
                            elif abs(net_num) >= 10000:
                                net_str = f"{net_num / 10000:.0f}万"
                            else:
                                net_str = f"{net_num:.0f}元"
                        else:
                            net_str = "-"
                    else:
                        net_str = "-"

                    # 封单金额处理
                    seal_val = leader.get("seal_amount")
                    if seal_val is not None and seal_val != "":
                        try:
                            seal_num = float(seal_val)
                            if seal_num >= 100000000:
                                seal_str = f"{seal_num / 100000000:.2f}亿"
                            elif seal_num >= 10000:
                                seal_str = f"{seal_num / 10000:.0f}万"
                            elif seal_num > 0:
                                seal_str = f"{seal_num:.0f}元"
                            else:
                                seal_str = "-"
                        except (TypeError, ValueError):
                            seal_str = str(seal_val)
                    else:
                        seal_str = "-"

                    latest_price_val = leader.get("latest_price")
                    price_str = f"{float(latest_price_val):.2f}" if isinstance(latest_price_val, (int, float)) else ("-" if latest_price_val is None else str(latest_price_val))

                    change_val = leader.get("change_pct")
                    try:
                        change_str = f"{float(change_val):+.2f}%" if change_val is not None and change_val != "" else "-"
                    except (TypeError, ValueError):
                        change_str = "-"

                    turnover_val = leader.get("turnover_rate")
                    try:
                        turnover_str = f"{float(turnover_val):.2f}%" if turnover_val is not None and turnover_val != "" else "-"
                    except (TypeError, ValueError):
                        turnover_str = "-"

                    score_val = leader.get("score")
                    gene_str = str(score_val) if score_val is not None else "-"

                    themes = []
                    if leader.get("theme"):
                        themes = leader.get("theme").split("+") if "+" in leader.get("theme") else [leader.get("theme")]

                    col["stocks"].append({
                        "rank": leader.get("rank", idx + 1),
                        "name": leader.get("name"),
                        "code": code,
                        "limitTime": leader.get("seal_time") or "",
                        "price": price_str,
                        "change": change_str,
                        "sealAmount": seal_str,
                        "turnover": turnover_str,
                        "netAmount": net_str,
                        "gene": gene_str,
                        "sectors": themes,
                        "tag": leader.get("title_stats") or f"{leader.get('board_count') or 1}板"
                    })
                    
            result_list.append(col)
            
        return result_list

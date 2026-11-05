from typing import Dict, Any, List
import logging
from datetime import datetime, timedelta
from stock_ai_system.db_manager_async import get_async_db
import asyncmy

logger = logging.getLogger(__name__)

class SentimentLimitSwitchService:
    def __init__(self):
        pass

    @property
    def db_manager(self):
        return get_async_db()

    async def get_structure_data(self, end_date: str = None, days: int = 30) -> Dict[str, Any]:
        """
        获取市场情绪与涨跌停结构数据
        """
        if not end_date:
            end_date = datetime.now().strftime("%Y-%m-%d")

        from core.cache_utils import dashboard_cache
        cache_key = f"sentiment_limit_switch_structure_{end_date}_{days}"
        cached = dashboard_cache.get(cache_key)
        if cached is not None:
            return cached

        try:
            target_date = datetime.strptime(end_date, "%Y-%m-%d")
        except ValueError:
            target_date = datetime.now()
            end_date = target_date.strftime("%Y-%m-%d")

        # 简单粗暴的方式：向后推算一定天数，由于有周末和节假日，为了取到刚好 N 个交易日，我们多推算一些天数，然后在数据库 limit
        # 或者直接在 SQL 中按 trade_date 降序 limit N，然后在代码里反转
        
        if self.db_manager is None:
            logger.error("db_manager is None")
            return self._empty_structure()

        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    # 1. 涨停家数 & 最高连板 (从 zt_pool)
                    query_zt = """
                        SELECT trade_date, COUNT(*) as limit_up_count, MAX(board_count) as max_board
                        FROM zt_pool
                        WHERE trade_date <= %s
                        GROUP BY trade_date
                        ORDER BY trade_date DESC
                        LIMIT %s
                    """
                    await cursor.execute(query_zt, (end_date, days))
                    zt_rows = await cursor.fetchall()
                    
                    # 2. 跌停家数 (从 dt_pool)
                    query_dt = """
                        SELECT trade_date, COUNT(*) as limit_down_count
                        FROM dt_pool
                        WHERE trade_date <= %s
                        GROUP BY trade_date
                        ORDER BY trade_date DESC
                        LIMIT %s
                    """
                    await cursor.execute(query_dt, (end_date, days))
                    dt_rows = await cursor.fetchall()

                    # 3. 炸板率 (从 limit_board_statistics)
                    query_bomb = """
                        SELECT trade_date, MAX(bomb_rate) as bomb_rate
                        FROM limit_board_statistics
                        WHERE trade_date <= %s
                        GROUP BY trade_date
                        ORDER BY trade_date DESC
                        LIMIT %s
                    """
                    await cursor.execute(query_bomb, (end_date, days))
                    bomb_rows = await cursor.fetchall()

                    # 合并数据
                    # 以 zt_rows 的 trade_date 为基准 (因为涨停数据最全)
                    merged_data = {}
                    for row in zt_rows:
                        dt_str = str(row['trade_date'])
                        if dt_str not in merged_data:
                            merged_data[dt_str] = {}
                        merged_data[dt_str]['limit_up'] = int(row['limit_up_count'] or 0)
                        merged_data[dt_str]['max_board'] = int(row['max_board'] or 0)

                    for row in dt_rows:
                        dt_str = str(row['trade_date'])
                        if dt_str not in merged_data:
                            merged_data[dt_str] = {'limit_up': 0, 'max_board': 0}
                        merged_data[dt_str]['limit_down'] = int(row['limit_down_count'] or 0)

                    for row in bomb_rows:
                        dt_str = str(row['trade_date'])
                        if dt_str not in merged_data:
                            merged_data[dt_str] = {'limit_up': 0, 'max_board': 0, 'limit_down': 0}
                        merged_data[dt_str]['bomb_rate'] = float(row['bomb_rate'] or 0.0)

                    # 如果没数据，直接返回空
                    if not merged_data:
                        return self._empty_structure()

                    # 按日期升序排序
                    sorted_dates = sorted(merged_data.keys())
                    
                    # 构建返回结构
                    dates = []
                    limitUpCounts = []
                    limitDownCounts = []
                    boomRates = []
                    maxBoards = []

                    for d in sorted_dates:
                        dates.append(d)
                        limitUpCounts.append(merged_data[d].get('limit_up', 0))
                        limitDownCounts.append(merged_data[d].get('limit_down', 0))
                        boomRates.append(merged_data[d].get('bomb_rate', 0.0))
                        maxBoards.append(merged_data[d].get('max_board', 0))

                    res = {
                        "dates": dates,
                        "limitUpCounts": limitUpCounts,
                        "limitDownCounts": limitDownCounts,
                        "boomRates": boomRates,
                        "maxBoards": maxBoards
                    }
                    dashboard_cache.set(cache_key, res, ttl_seconds=20)
                    return res

        except Exception as e:
            logger.error(f"查询结构数据失败: {e}", exc_info=True)
            return self._empty_structure()

    def _empty_structure(self) -> Dict[str, Any]:
        return {
            "dates": [],
            "limitUpCounts": [],
            "limitDownCounts": [],
            "boomRates": [],
            "maxBoards": []
        }

    async def get_promotion_data(self, end_date: str = None, days: int = 30) -> Dict[str, Any]:
        """获取昨涨停今均与连板晋级趋势图表数据"""
        if not end_date:
            end_date = datetime.now().strftime("%Y-%m-%d")

        from core.cache_utils import dashboard_cache
        cache_key = f"sentiment_limit_switch_promo_{end_date}_{days}"
        cached = dashboard_cache.get(cache_key)
        if cached is not None:
            return cached
        
        if self.db_manager is None:
            logger.error("db_manager is None")
            return self._empty_promotion()

        try:
            results = await self.db_manager.get_limit_promotion_trend_history(limit=days, end_date=end_date)
            if not results:
                return self._empty_promotion()

            dates = []
            yesterdayLimitUpAvgs = []
            rate1To2s = []
            rate2To3s = []

            for row in results:
                dates.append(str(row['trade_date']))
                yesterdayLimitUpAvgs.append(float(row.get('yesterday_limit_up_avg', 0) or 0))
                rate1To2s.append(float(row.get('rate_1_to_2', 0) or 0))
                rate2To3s.append(float(row.get('rate_2_to_3', 0) or 0))

            res = {
                "dates": dates,
                "yesterdayLimitUpAvgs": yesterdayLimitUpAvgs,
                "rate1To2s": rate1To2s,
                "rate2To3s": rate2To3s
            }
            dashboard_cache.set(cache_key, res, ttl_seconds=20)
            return res
        except Exception as e:
            logger.error(f"查询连板晋级数据失败: {e}", exc_info=True)
            return self._empty_promotion()

    def _empty_promotion(self) -> Dict[str, Any]:
        return {
            "dates": [],
            "yesterdayLimitUpAvgs": [],
            "rate1To2s": [],
            "rate2To3s": []
        }

    async def get_reason_count_data(self, end_date: str = None, days: int = 30, window: int = 10) -> Dict[str, Any]:
        """获取涨停原因维度涨停家数趋势 (TOP 12)"""
        if not end_date:
            end_date = datetime.now().strftime("%Y-%m-%d")

        from core.cache_utils import dashboard_cache
        cache_key = f"sentiment_limit_switch_reason_count_{end_date}_{days}_{window}"
        cached = dashboard_cache.get(cache_key)
        if cached is not None:
            return cached

        if self.db_manager is None:
            logger.error("db_manager is None")
            return self._empty_reason_count()

        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    # 1. 获取准确的交易日期列表
                    query_dates = """
                        SELECT DISTINCT trade_date 
                        FROM sector_limit_up_analysis 
                        WHERE trade_date <= %s 
                        ORDER BY trade_date DESC 
                        LIMIT %s
                    """
                    await cursor.execute(query_dates, (end_date, days))
                    date_rows = await cursor.fetchall()
                    if not date_rows:
                        return self._empty_reason_count()
                    
                    target_dates = [str(r['trade_date']) for r in date_rows]
                    target_dates.sort()  # 升序排序
                    
                    # 确定排名窗口期
                    rank_dates = target_dates[-window:] if window <= len(target_dates) else target_dates

                    # 2. 查询这些日期的所有涨停家数数据
                    format_strings = ','.join(['%s'] * len(target_dates))
                    query_data = f"""
                        SELECT trade_date, sector_name, limit_up_count
                        FROM sector_limit_up_analysis
                        WHERE trade_date IN ({format_strings})
                    """
                    await cursor.execute(query_data, tuple(target_dates))
                    data_rows = await cursor.fetchall()

                    # 3. 统计 window 期内的板块累计涨停家数
                    sector_rank_sums = {}
                    date_sector_counts = {d: {} for d in target_dates}

                    for row in data_rows:
                        d_str = str(row['trade_date'])
                        sn = row['sector_name']
                        cnt = int(row['limit_up_count'])
                        
                        date_sector_counts[d_str][sn] = cnt
                        
                        if d_str in rank_dates:
                            sector_rank_sums[sn] = sector_rank_sums.get(sn, 0) + cnt

                    # 取前12名
                    top12_sectors = sorted(sector_rank_sums.items(), key=lambda x: x[1], reverse=True)[:12]
                    top12_names = [x[0] for x in top12_sectors]

                    # 4. 组装返回结构
                    series = []
                    for sn in top12_names:
                        data_points = []
                        for d in target_dates:
                            data_points.append(date_sector_counts[d].get(sn, 0))
                        series.append({
                            "name": sn,
                            "data": data_points
                        })

                    res = {
                        "dates": target_dates,
                        "series": series
                    }
                    dashboard_cache.set(cache_key, res, ttl_seconds=20)
                    return res

        except Exception as e:
            logger.error(f"查询涨停原因趋势失败: {e}", exc_info=True)
            return self._empty_reason_count()

    def _empty_reason_count(self) -> Dict[str, Any]:
        return {
            "dates": [],
            "series": []
        }

    async def get_reason_ratio_data(self, end_date: str = None, days: int = 30, window: int = 10) -> Dict[str, Any]:
        """获取涨停原因维度涨停成交额占比 (TOP 12)"""
        if not end_date:
            end_date = datetime.now().strftime("%Y-%m-%d")

        from core.cache_utils import dashboard_cache
        cache_key = f"sentiment_limit_switch_reason_ratio_{end_date}_{days}_{window}"
        cached = dashboard_cache.get(cache_key)
        if cached is not None:
            return cached

        if self.db_manager is None:
            return self._empty_reason_ratio()

        try:
            # 1. 获取 target_dates
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    query_dates = """
                        SELECT DISTINCT trade_date 
                        FROM sector_limit_up_analysis 
                        WHERE trade_date <= %s 
                        ORDER BY trade_date DESC 
                        LIMIT %s
                    """
                    await cursor.execute(query_dates, (end_date, days))
                    date_rows = await cursor.fetchall()
                    if not date_rows:
                        return self._empty_reason_ratio()
                    
                    target_dates = [str(r['trade_date']) for r in date_rows]
                    target_dates.sort()
                    
                    rank_dates = target_dates[-window:] if window <= len(target_dates) else target_dates

                    # 2. 查询这些日期的涨停股
                    format_strings = ','.join(['%s'] * len(target_dates))
                    query_stocks = f"""
                        SELECT trade_date, code, amount 
                        FROM limit_up_stocks 
                        WHERE trade_date IN ({format_strings})
                    """
                    await cursor.execute(query_stocks, tuple(target_dates))
                    stock_rows = await cursor.fetchall()

            if not stock_rows:
                return self._empty_reason_ratio()

            # 3. 加载概念映射
            try:
                from stock_ai_system.concept_map_cache import load_concept_map
                concept_map = load_concept_map() or {}
            except Exception as e:
                logger.warning(f"加载概念映射失败: {e}")
                concept_map = {}

            # 4. 按日期和板块汇总
            daily_total_amount = {d: 0.0 for d in target_dates}
            daily_sector_amount = {d: {} for d in target_dates}
            
            sector_rank_sums = {}

            for row in stock_rows:
                d_str = str(row['trade_date'])
                code = str(row['code']).strip()
                amt = float(row.get('amount', 0) or 0)
                
                daily_total_amount[d_str] += amt
                
                concepts = concept_map.get(code, [])
                for concept in concepts:
                    if concept not in daily_sector_amount[d_str]:
                        daily_sector_amount[d_str][concept] = 0.0
                    daily_sector_amount[d_str][concept] += amt
                    
                    if d_str in rank_dates:
                        sector_rank_sums[concept] = sector_rank_sums.get(concept, 0.0) + amt

            # 5. 取 Top 12 板块
            top12_sectors = sorted(sector_rank_sums.items(), key=lambda x: x[1], reverse=True)[:12]
            top12_names = [x[0] for x in top12_sectors]

            # 6. 计算比例并组装 series
            series = []
            for sn in top12_names:
                data_points = []
                for d in target_dates:
                    total_amt = daily_total_amount[d]
                    sec_amt = daily_sector_amount[d].get(sn, 0.0)
                    ratio = round((sec_amt / total_amt * 100), 2) if total_amt > 0 else 0.0
                    data_points.append(ratio)
                series.append({
                    "name": sn,
                    "data": data_points
                })

            res = {
                "dates": target_dates,
                "series": series
            }
            dashboard_cache.set(cache_key, res, ttl_seconds=20)
            return res

        except Exception as e:
            logger.error(f"查询涨停原因占比失败: {e}", exc_info=True)
            return self._empty_reason_ratio()

    def _empty_reason_ratio(self) -> Dict[str, Any]:
        return {
            "dates": [],
            "series": []
        }

    async def get_switching_nodes(self, end_date: str = None, days: int = 30) -> Dict[str, Any]:
        """
        检测切换节点：逐日扫描，当日触发 ≥2 个信号时标记为"切换节点"

        信号：
        - 新题材放量：板块前日涨停 ≤2，当日 ≥8
        - 老主线降温：板块前日涨停 ≥8，当日下降 >50%
        - 炸板率偏高：炸板率 > 40%
        - 空间板回落：最高连板从前日 N 骤降到 ≤ N-2
        - 龙头断层：前日某板块龙头，当日在同题材中无 ≥2 板股
        """
        if not end_date:
            end_date = datetime.now().strftime("%Y-%m-%d")

        from core.cache_utils import dashboard_cache
        cache_key = f"sentiment_limit_switch_nodes_{end_date}_{days}"
        cached = dashboard_cache.get(cache_key)
        if cached is not None:
            return cached

        if self.db_manager is None:
            return self._empty_switching_nodes()

        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    # 1. 获取交易日列表
                    query_dates = """
                        SELECT DISTINCT trade_date
                        FROM zt_pool
                        WHERE trade_date <= %s
                        ORDER BY trade_date DESC
                        LIMIT %s
                    """
                    await cursor.execute(query_dates, (end_date, days + 1))
                    date_rows = await cursor.fetchall()
                    if len(date_rows) < 2:
                        return self._empty_switching_nodes()

                    target_dates = sorted([str(r['trade_date']) for r in date_rows])
                    format_strings = ','.join(['%s'] * len(target_dates))

                    # 2. 获取每日每只涨停股的 code, board_count, industry
                    query_stocks = f"""
                        SELECT trade_date, code, name, board_count, industry
                        FROM zt_pool
                        WHERE trade_date IN ({format_strings})
                    """
                    await cursor.execute(query_stocks, tuple(target_dates))
                    stock_rows = await cursor.fetchall()

                    # 3. 获取每日整体最高连板和涨停总数
                    query_daily = f"""
                        SELECT trade_date, COUNT(*) as limit_up_count, MAX(board_count) as max_board
                        FROM zt_pool
                        WHERE trade_date IN ({format_strings})
                        GROUP BY trade_date
                    """
                    await cursor.execute(query_daily, tuple(target_dates))
                    daily_rows = await cursor.fetchall()

                    # 4. 获取炸板率
                    query_bomb = f"""
                        SELECT trade_date, bomb_rate
                        FROM limit_board_statistics
                        WHERE trade_date IN ({format_strings})
                    """
                    await cursor.execute(query_bomb, tuple(target_dates))
                    bomb_rows = await cursor.fetchall()

            # ── 加载概念映射 ──
            try:
                from stock_ai_system.concept_map_cache import load_concept_map
                concept_map = load_concept_map() or {}
            except Exception as e:
                logger.warning(f"加载概念映射失败: {e}")
                concept_map = {}

            # ── 构建查找表 ──
            daily_info = {}
            for row in daily_rows:
                d = str(row['trade_date'])
                daily_info[d] = {
                    'total_limit_up': int(row['limit_up_count'] or 0),
                    'max_board': int(row['max_board'] or 0),
                }

            bomb_map = {}
            for row in bomb_rows:
                bomb_map[str(row['trade_date'])] = float(row['bomb_rate'] or 0)

            # 每日 -> 每日涨停股列表
            day_stocks = {}
            for row in stock_rows:
                d = str(row['trade_date'])
                if d not in day_stocks:
                    day_stocks[d] = []
                day_stocks[d].append({
                    'code': str(row['code']).strip(),
                    'board_count': int(row['board_count'] or 0),
                    'industry': str(row.get('industry', '') or '').strip(),
                })

            # 每日 -> { concept -> (limit_up_count, max_board) }
            day_sector = {}
            for d in target_dates:
                day_sector[d] = {}
                if d not in day_stocks:
                    continue
                for st in day_stocks[d]:
                    # 使用 concept_map 映射股票代码到概念板块
                    concepts = concept_map.get(st['code'], [])
                    for concept in concepts:
                        if concept not in day_sector[d]:
                            day_sector[d][concept] = {'count': 0, 'max_board': 0}
                        day_sector[d][concept]['count'] += 1
                        day_sector[d][concept]['max_board'] = max(
                            day_sector[d][concept]['max_board'], st['board_count']
                        )

            # ── 逐日检测 ──
            nodes = []
            for i in range(1, len(target_dates)):
                curr_date = target_dates[i]
                prev_date = target_dates[i - 1]
                signals = []
                summary_parts = []
                detail = {}

                curr_sectors = day_sector.get(curr_date, {})
                prev_sectors = day_sector.get(prev_date, {})

                # 信号 1 + 2：新题材放量 + 老主线降温
                new_sectors = []
                declining_sectors = []
                for concept, curr_info in curr_sectors.items():
                    curr_cnt = curr_info['count']
                    prev_cnt = prev_sectors.get(concept, {}).get('count', 0)
                    if prev_cnt <= 2 and curr_cnt >= 8:
                        new_sectors.append({'name': concept, 'count': curr_cnt, 'prevCount': prev_cnt})
                    if prev_cnt >= 8 and curr_cnt < prev_cnt * 0.5:
                        declining_sectors.append({
                            'name': concept, 'count': curr_cnt, 'prevCount': prev_cnt,
                            'pct': round((1 - curr_cnt / max(prev_cnt, 1)) * 100, 1)
                        })

                if new_sectors:
                    signals.append('新题材放量')
                if declining_sectors:
                    signals.append('老主线降温')

                if new_sectors:
                    summary_parts.append('【放量】 ' + ' | '.join(
                        f"{s['name']} {s['prevCount']}→{s['count']}" for s in new_sectors[:3]
                    ))
                if declining_sectors:
                    summary_parts.append('【降温】 ' + ' | '.join(
                        f"{s['name']} {s['prevCount']}→{s['count']}(-{s['pct']}%)" for s in declining_sectors[:3]
                    ))

                # 信号 3：炸板率偏高
                bomb_rate = bomb_map.get(curr_date, 0)
                if bomb_rate > 40:
                    signals.append('炸板率偏高')
                    summary_parts.append(f'【炸板率】{bomb_rate:.0f}%')
                    detail['boomRate'] = {
                        'current': f'{bomb_rate:.0f}%',
                        'limitUpCount': daily_info.get(curr_date, {}).get('total_limit_up', 0),
                    }

                # 信号 4：空间板回落
                curr_max = daily_info.get(curr_date, {}).get('max_board', 0)
                prev_max = daily_info.get(prev_date, {}).get('max_board', 0)
                if prev_max > 0 and curr_max <= prev_max - 2:
                    signals.append('空间板回落')
                    space_info = f'{prev_max}→{curr_max}板'
                    summary_parts.append(f'【空间板】{space_info}')
                    if 'boomRate' in detail:
                        detail['boomRate']['spaceBoard'] = space_info

                # 信号 5：龙头断层
                leader_faults = []
                for sector, prev_info in prev_sectors.items():
                    prev_max_bd = prev_info['max_board']
                    if prev_max_bd >= 2:
                        curr_info = curr_sectors.get(sector, {})
                        curr_max_bd = curr_info.get('max_board', 0)
                        if curr_max_bd < 2:
                            leader_faults.append({
                                'sector': sector,
                                'prevMaxBoard': prev_max_bd,
                                'nowMaxBoard': curr_max_bd,
                            })

                if leader_faults:
                    signals.append('龙头断层')
                    summary_parts.append('【断层】 ' + ' | '.join(
                        f"{f['sector']} {f['prevMaxBoard']}→{f['nowMaxBoard']}板" for f in leader_faults[:3]
                    ))
                    detail['leaderFaults'] = leader_faults[:5]

                # ≥2 个信号才标记为切换节点
                if len(signals) >= 2:
                    nodes.append({
                        'date': curr_date,
                        'signals': signals,
                        'summary': '; '.join(summary_parts),
                        'details': detail,
                    })

            # 倒序排列：确保第一行展示最新一天的数据
            nodes.reverse()

            res = {
                "nodes": nodes,
                "total": len(nodes),
            }
            dashboard_cache.set(cache_key, res, ttl_seconds=20)
            return res

        except Exception as e:
            logger.error(f"检测切换节点失败: {e}", exc_info=True)
            return self._empty_switching_nodes()

    def _empty_switching_nodes(self) -> Dict[str, Any]:
        return {"nodes": [], "total": 0}

sentiment_limit_switch_service = SentimentLimitSwitchService()

"""
题材梯队 (Theme Echelon) 服务层
核心逻辑：AkShare stock_zt_pool_em + stock_zt_pool_previous_em + concept_map → 板块聚合 → 梯队分类
"""
import sys
import os
import math
import re
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List, Set

import akshare as ak
import pandas as pd

# 数据库访问路径
current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, "../stock_ai_system")
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from stock_ai_system.db_manager_async import get_async_db
import asyncmy
import asyncio
from core.concept_display_filter import (
    FALLBACK_UNCLASSIFIED,
    filter_theme_echelon_concepts,
    is_displayable_theme_concept,
    resolve_theme_echelon_concepts,
)

logger = logging.getLogger(__name__)


def _safe_float(val, default: float = 0.0) -> float:
    """安全转换为浮点数，处理 NaN/None/空值"""
    if val is None:
        return default
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return default
        return f
    except (ValueError, TypeError):
        return default


def _safe_int(val, default: int = 0) -> int:
    """安全转换为整数"""
    if val is None:
        return default
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return default


def _format_time(raw: str) -> str:
    """将 HHMMSS 格式的时间转为 HH:MM:SS，如 '093149' → '09:31:49'"""
    if not raw or not isinstance(raw, str):
        return ""
    digits = "".join(c for c in raw if c.isdigit())
    if len(digits) == 6:
        return f"{digits[:2]}:{digits[2:4]}:{digits[4:]}"
    return raw


class ThemeEchelonService:
    """题材梯队服务"""

    def __init__(self):
        pass

    # ── 概念映射 ────────────────────────────────────────────

    def _load_concept_map(self) -> Dict[str, List[str]]:
        """从文件缓存加载股票代码 → 概念板块名称列表 的映射"""
        try:
            from stock_ai_system.concept_map_cache import load_concept_map
            raw = load_concept_map()
            result = {}
            for code, concepts in raw.items():
                code = str(code).strip()
                if not code or not concepts:
                    continue
                result[code] = list(concepts)
            logger.info(f"概念映射加载完成，共 {len(result)} 支股票有板块标签")
            return result
        except Exception as e:
            logger.error(f"加载概念映射失败: {e}")
            return {}

    def _resolve_concepts_for_code(self, code: str, concept_map: Dict[str, List[str]]) -> List[str]:
        """获取股票可展示的题材列表（已过滤噪声标签）。"""
        return resolve_theme_echelon_concepts(concept_map.get(code, []))

    # ── 涨停数据获取（复用 zt_pool 表）──────────────────────

    async def _get_today_zt_pool(self, date: str, force_akshare: bool = False) -> pd.DataFrame:
        """
        获取今日涨停数据
        先查 zt_pool 表 → 无则调 ak.stock_zt_pool_em → 入库 → 返回 DataFrame
        force_akshare=True 时跳过 DB 缓存，直接从 akshare 拉取并覆盖入库
        """
        ak_date = date.replace("-", "")

        if not force_akshare:
            # 先查数据库
            db_data = await self._get_zt_pool_from_db(date)
            if db_data:
                logger.info(f"从 zt_pool 表获取到 {len(db_data)} 条涨停数据 ({date})")
                return pd.DataFrame(db_data)

        # 调用 AkShare
        logger.info(f"调用 ak.stock_zt_pool_em: date={ak_date}")
        try:
            df = await asyncio.to_thread(ak.stock_zt_pool_em, date=ak_date)
        except Exception as e:
            logger.error(f"AkShare stock_zt_pool_em 调用失败: {e}")
            return pd.DataFrame()

        if df is None or df.empty:
            logger.warning(f"{date} 无涨停数据")
            return pd.DataFrame()

        logger.info(f"获取到 {len(df)} 条涨停数据")

        # 入库
        await self._save_zt_pool_to_db(df, date)

        return df

    async def _save_zt_pool_to_db(self, df: pd.DataFrame, date: str) -> bool:
        """
        原子替换写入 zt_pool 当日快照（仅交易日写入，先删当日旧快照再插入，防炸板残留与取消后半提交）。
        """
        from stock_ai_system.trading_utils import is_trading_day
        try:
            target_dt = datetime.strptime(str(date), "%Y-%m-%d").date()
        except ValueError:
            logger.warning(f"zt_pool 跳过非法日期: {date}")
            return False
        if not is_trading_day(target_dt):
            logger.info(f"zt_pool 跳过非交易日写入: {date}")
            return False

        # 先在事务外整理去重行，避免空结果误删当日有效快照
        deduped: Dict[str, tuple] = {}
        for _, row in df.iterrows():
            code = str(row.get("代码", "") or "").strip()
            if not code:
                continue
            deduped[code] = (
                date,
                _safe_int(row.get("序号")),
                code,
                str(row.get("名称", "") or "").strip(),
                _safe_float(row.get("涨跌幅")),
                _safe_float(row.get("最新价")),
                _safe_float(row.get("成交额")),
                _safe_float(row.get("流通市值")),
                _safe_float(row.get("总市值")),
                _safe_float(row.get("换手率")),
                _safe_float(row.get("封板资金")),
                str(row.get("首次封板时间", "") or "").strip(),
                str(row.get("最后封板时间", "") or "").strip(),
                _safe_int(row.get("炸板次数")),
                str(row.get("涨停统计", "") or "").strip(),
                _safe_int(row.get("连板数")),
                str(row.get("所属行业", "") or "").strip(),
                _safe_float(row.get("量比")),
            )
        rows = list(deduped.values())
        if not rows:
            logger.warning(f"zt_pool 跳过空快照写入: {date}")
            return False

        sql = """
            INSERT INTO zt_pool
            (trade_date, `rank`, code, name, change_pct, latest_price, amount,
             circulating_value, total_value, turnover_rate, seal_amount,
             first_seal_time, last_seal_time, bomb_count, zt_stat, board_count,
             industry, volume_ratio)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        try:
            async with get_async_db().pool.acquire() as conn:
                was_autocommit = conn.get_autocommit()
                await conn.autocommit(False)
                tx_open = True
                conn_broken = False
                try:
                    async with conn.cursor() as cursor:
                        await cursor.execute("DELETE FROM zt_pool WHERE trade_date = %s", (date,))
                        await cursor.executemany(sql, rows)
                    await conn.commit()
                    tx_open = False
                except BaseException:
                    if tx_open:
                        try:
                            await asyncio.shield(conn.rollback())
                            tx_open = False
                        except BaseException:
                            conn_broken = True
                            try:
                                conn.close()
                            except BaseException:
                                pass
                    raise
                finally:
                    if not conn_broken and not tx_open:
                        try:
                            await conn.autocommit(was_autocommit)
                        except BaseException:
                            try:
                                conn.close()
                            except BaseException:
                                pass
                    elif not conn_broken and tx_open:
                        try:
                            conn.close()
                        except BaseException:
                            pass
            logger.info(f"zt_pool 原子替换入库完成 ({date})，共 {len(rows)} 条")
            return True
        except Exception as e:
            logger.error(f"zt_pool 数据入库失败 ({date}): {e}")
            return False

    async def _get_zt_pool_from_db(self, date: str) -> List[Dict[str, Any]]:
        """从 zt_pool 表读取涨停数据"""
        try:
            async with get_async_db().pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    query = """
                        SELECT `rank`, code, name, change_pct, latest_price, amount,
                               circulating_value, total_value, turnover_rate, seal_amount,
                               first_seal_time, last_seal_time, bomb_count, zt_stat,
                               board_count, industry, volume_ratio
                        FROM zt_pool
                        WHERE trade_date = %s
                        ORDER BY `rank` ASC
                    """
                    await cursor.execute(query, (date,))
                    rows = await cursor.fetchall()

            result = []
            for row in rows:
                result.append({
                    "rank": _safe_int(row.get("rank")),
                    "code": str(row.get("code", "") or ""),
                    "name": str(row.get("name", "") or ""),
                    "changePct": round(_safe_float(row.get("change_pct")), 2),
                    "latestPrice": round(_safe_float(row.get("latest_price")), 2),
                    "amount": round(_safe_float(row.get("amount")), 2),
                    "circulatingValue": round(_safe_float(row.get("circulating_value")), 2),
                    "totalValue": round(_safe_float(row.get("total_value")), 2),
                    "turnoverRate": round(_safe_float(row.get("turnover_rate")), 4),
                    "sealAmount": round(_safe_float(row.get("seal_amount")), 2),
                    "firstSealTime": str(row.get("first_seal_time", "") or ""),
                    "lastSealTime": str(row.get("last_seal_time", "") or ""),
                    "bombCount": _safe_int(row.get("bomb_count")),
                    "ztStat": str(row.get("zt_stat", "") or ""),
                    "boardCount": _safe_int(row.get("board_count")),
                    "industry": str(row.get("industry", "") or ""),
                    "volumeRatio": round(_safe_float(row.get("volume_ratio")), 4),
                })
            return result
        except Exception as e:
            logger.error(f"从 zt_pool 表读取数据失败: {e}")
            return []

    # ── 昨日前涨停数据 ────────────────────────────────────

    async def _get_yesterday_zt_codes(self, date: str) -> Set[str]:
        """
        获取昨日前涨停股票代码集合
        使用 ak.stock_zt_pool_previous_em（返回昨日收盘后涨停数据）
        """
        ak_date = date.replace("-", "")
        try:
            df = await asyncio.to_thread(ak.stock_zt_pool_previous_em, date=ak_date)
        except Exception as e:
            logger.error(f"AkShare stock_zt_pool_previous_em 调用失败: {e}")
            return set()

        if df is None or df.empty:
            logger.warning(f"{date} 无昨日前涨停数据")
            return set()

        codes = set()
        for _, row in df.iterrows():
            code = str(row.get("代码", "") or "").strip()
            if code:
                codes.add(code)

        logger.info(f"昨日前涨停股票代码: {len(codes)} 只")
        return codes

    # ── 公开方法：统计数据 ─────────────────────────────────

    async def get_stats(self, date: str) -> Dict[str, int]:
        """
        获取题材梯队顶部三卡片统计数据

        返回:
            {
                "limitUpCount": int,      // 今日涨停总数
                "upSectorCount": int,     // 上涨概念 = 今日有涨停股的概念板块数
                "activeThemeCount": int   // 活跃题材 = 涨停股数量
            }
        """
        # 获取今日涨停数据
        today_df = await self._get_today_zt_pool(date)

        if today_df.empty:
            return {
                "limitUpCount": 0,
                "upSectorCount": 0,
                "activeThemeCount": 0,
            }

        limit_up_count = len(today_df)

        # 加载概念映射，计算板块数和活跃题材数
        concept_map = self._load_concept_map()
        sector_set: Set[str] = set()
        active_count = 0
        for _, row in today_df.iterrows():
            code = str(row.get("code", "") or row.get("代码", "") or "").strip()
            displayable = filter_theme_echelon_concepts(concept_map.get(code, []))
            if not displayable:
                sector_set.add(FALLBACK_UNCLASSIFIED)
                continue
            for c in displayable:
                sector_set.add(c)
            if len(displayable) >= 2:
                active_count += 1

        up_sector_count = len(sector_set)

        logger.info(f"梯队统计: 涨停数={limit_up_count}, "
                    f"板块数={up_sector_count}, 活跃题材={active_count}")

        return {
            "limitUpCount": limit_up_count,
            "upSectorCount": up_sector_count,
            "activeThemeCount": active_count,  # 活跃题材 = 属于≥2个板块的涨停股数
        }

    # ── 公开方法：梯队列表 ─────────────────────────────────

    async def get_list(self, date: str, page: int = 1, page_size: int = 50) -> Dict[str, Any]:
        """
        获取题材梯队列表（按板块分组，分页返回）

        返回:
            {
                "list": [...],
                "total": int,
                "page": int,
                "pageSize": int
            }
        """
        # 1. 获取今日涨停数据
        today_df = await self._get_today_zt_pool(date)
        if today_df.empty:
            return {"list": [], "total": 0, "page": page, "pageSize": page_size}

        # 2. 计算昨天日期
        end_dt = datetime.strptime(date, "%Y-%m-%d")
        yesterday_dt = end_dt - timedelta(days=1)
        yesterday_str = yesterday_dt.strftime("%Y-%m-%d")

        # 3. 获取昨日前涨停股票代码集
        yesterday_zt_codes = await self._get_yesterday_zt_codes(yesterday_str)

        # 4. 加载概念映射
        concept_map = self._load_concept_map()

        # 5. 构建今日涨停股票信息 dict {code: {name, time, boardCount, ztStat}}
        today_stocks: Dict[str, Dict[str, Any]] = {}
        today_codes: Set[str] = set()
        for _, row in today_df.iterrows():
            # 兼容两个数据源：DB 返回英文列名，AkShare 返回中文列名
            code = str(row.get("code", "") or row.get("代码", "") or "").strip()
            if not code:
                continue
            today_codes.add(code)
            today_stocks[code] = {
                "code": code,
                "name": str(row.get("name", "") or row.get("名称", "") or "").strip(),
                "time": str(row.get("firstSealTime", "") or row.get("首次封板时间", "") or "").strip(),
                "boardCount": _safe_int(row.get("boardCount") or row.get("连板数")),
                "ztStat": str(row.get("ztStat", "") or row.get("涨停统计", "") or "").strip(),
            }

        # 6. 获取昨日涨停详细数据（用于 stockPairs 中的 yesterday 展示）
        yesterday_stocks_detail = await self._get_yesterday_zt_detail(yesterday_str)

        # 7. 按板块聚合
        sector_map: Dict[str, Dict[str, Any]] = {}
        for code, stock_info in today_stocks.items():
            concepts = self._resolve_concepts_for_code(code, concept_map)

            for concept in concepts:
                if concept not in sector_map:
                    sector_map[concept] = {
                        "name": concept,
                        "todayStocks": [],
                        "todayCodes": set(),
                    }

                sector_map[concept]["todayStocks"].append(stock_info)
                sector_map[concept]["todayCodes"].add(code)

        # 8. 构建每个板块的 stockPairs
        result_sectors = []
        for concept_name, sector_data in sector_map.items():
            today_stocks_in_sector = sector_data["todayStocks"]

            # 计算昨日该板块的涨停股
            yesterday_codes_in_sector = set()
            yesterday_stocks_in_sector = []
            for y_code in yesterday_zt_codes:
                y_concepts = self._resolve_concepts_for_code(y_code, concept_map)
                if concept_name in y_concepts:
                    yesterday_codes_in_sector.add(y_code)
                    detail = yesterday_stocks_detail.get(y_code)
                    if detail:
                        yesterday_stocks_in_sector.append({
                            "code": detail["code"],
                            "name": detail["name"],
                            "time": detail.get("firstSealTime", ""),
                            "desc": detail.get("ztStat") if detail.get("ztStat") else "昨日涨停",
                            "type": "yesterday",
                        })

            # 今日涨停股按首封时间升序排序
            today_stocks_in_sector.sort(key=lambda s: s.get("time", "99:99:99"))

            # 昨日涨停股也按首封时间升序排序
            yesterday_stocks_in_sector.sort(key=lambda s: s.get("time", "99:99:99"))

            # 构建 stockPairs：按下标对齐（今天[i] 对应 昨天[i]）
            stock_pairs = []
            max_len = max(len(today_stocks_in_sector), len(yesterday_stocks_in_sector))

            for i in range(max_len):
                today = None
                yesterday = None

                if i < len(today_stocks_in_sector):
                    t = today_stocks_in_sector[i]
                    is_first = (i == 0)
                    # 红色(lianban)只有一位：首封最早 && 昨天也涨停
                    is_red = is_first and t["code"] in yesterday_zt_codes
                    if is_red:
                        desc = t.get("ztStat") if t.get("ztStat") else "今日首封"
                        s_type = "lianban"
                    else:
                        desc = t.get("ztStat") if t.get("ztStat") else "1天1板"
                        s_type = "new"
                    today = {
                        "code": t["code"],
                        "name": t["name"],
                        "time": _format_time(t["time"]),
                        "desc": desc,
                        "type": s_type,
                    }

                if i < len(yesterday_stocks_in_sector):
                    y = yesterday_stocks_in_sector[i]
                    yesterday = {
                        "code": y["code"],
                        "name": y["name"],
                        "time": _format_time(y["time"]),
                        "desc": y["desc"],
                        "type": y["type"],
                    }

                stock_pairs.append({
                    "today": today,
                    "yesterday": yesterday,
                })

            result_sectors.append({
                "name": concept_name,
                "todayCount": len(today_stocks_in_sector),
                "yesterdayCount": len(yesterday_codes_in_sector),
                "stockPairs": stock_pairs,
            })

        # 9. 排序：按今日涨停股数降序，并剔除漏网的噪声题材名
        result_sectors = [
            s for s in result_sectors
            if is_displayable_theme_concept(s["name"]) or s["name"] == FALLBACK_UNCLASSIFIED
        ]
        result_sectors.sort(key=lambda x: x["todayCount"], reverse=True)

        # 10. 分页
        total = len(result_sectors)
        start = (page - 1) * page_size
        end = start + page_size
        paginated = result_sectors[start:end]

        # 11. 分配 id
        for idx, sector in enumerate(paginated, start=start + 1):
            sector["id"] = idx

        logger.info(f"梯队列表生成完成，共 {total} 个板块，当前页 {page}")

        return {
            "list": paginated,
            "total": total,
            "page": page,
            "pageSize": page_size,
        }

    async def _get_yesterday_zt_detail(self, yesterday_str: str) -> Dict[str, Dict[str, Any]]:
        """
        获取昨日前涨停股票的详细信息
        优先查 zt_pool 表，再调 stock_zt_pool_previous_em
        """
        # 先查数据库
        db_data = await self._get_zt_pool_from_db(yesterday_str)
        if db_data:
            result = {}
            for row in db_data:
                result[row["code"]] = {
                    "code": row["code"],
                    "name": row["name"],
                    "firstSealTime": row["firstSealTime"],
                    "ztStat": row["ztStat"],
                    "boardCount": row["boardCount"],
                }
            if result:
                logger.info(f"从 zt_pool 表获取到 {len(result)} 条昨日涨停详情")
                return result

        # 调 stock_zt_pool_previous_em
        ak_date = yesterday_str.replace("-", "")
        try:
            df = await asyncio.to_thread(ak.stock_zt_pool_previous_em, date=ak_date)
        except Exception as e:
            logger.error(f"AkShare stock_zt_pool_previous_em 调用失败: {e}")
            return {}

        if df is None or df.empty:
            return {}

        result = {}
        for _, row in df.iterrows():
            code = str(row.get("代码", "") or "").strip()
            if code:
                result[code] = {
                    "code": code,
                    "name": str(row.get("名称", "") or "").strip(),
                    "firstSealTime": str(row.get("首次封板时间", "") or "").strip(),
                    "ztStat": str(row.get("涨停统计", "") or "").strip(),
                    "boardCount": _safe_int(row.get("连板数")),
                }

        logger.info(f"从 stock_zt_pool_previous_em 获取到 {len(result)} 条昨日涨停详情")
        return result
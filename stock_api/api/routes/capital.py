"""
资金流向 / 上榜统计 API 路由
"""
from typing import Union
from fastapi import APIRouter, HTTPException, Query, Depends
from models.common import BaseResponse
from services.listed_stat_service import get_listed_stat_charts, get_listed_stat_list
from api.dependencies import require_vip
import logging

import time

logger = logging.getLogger(__name__)

router = APIRouter()

# 概念板块分时流向内存缓存: target_date -> {"expire_at": float, "data": dict, "last_good": dict}
_sector_flow_cache = {}


@router.get("/listed-stat-charts")
async def listed_stat_charts(
    date: str = Query(..., description="基准日期 (YYYY-MM-DD)"),
    days: int = Query(5, description="统计周期: 5, 10, 30"),
    force_refresh: bool = Query(False, description="是否强制刷新"),
    effective_vip: int = Depends(require_vip(1)),
):
    """获取上榜统计-板块资金流向环形图数据"""
    try:
        if days not in (5, 10, 30):
            return BaseResponse(
                success=False,
                message=f"不支持的统计周期: {days}, 支持 5/10/30",
                data=None,
            )

        data = await get_listed_stat_charts(date, days, force_refresh)
        if data is None:
            return BaseResponse(
                success=False,
                message="上榜统计板块分布暂不可用，请稍后重试",
                data=None,
            )
        return BaseResponse(
            success=True,
            message="获取上榜统计图表数据成功",
            data=data,
        )
    except Exception as e:
        logger.error(f"获取上榜统计图表数据失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/listed-stat-list")
async def listed_stat_list(
    date: str = Query(..., description="基准日期 (YYYY-MM-DD)"),
    days: int = Query(5, description="统计周期: 5, 10, 30"),
    force_refresh: bool = Query(False, description="是否强制刷新"),
    effective_vip: int = Depends(require_vip(1)),
):
    """获取上榜统计-上榜频次明细表数据"""
    try:
        if days not in (5, 10, 30):
            return BaseResponse(
                success=False,
                message=f"不支持的统计周期: {days}, 支持 5/10/30",
                data=None,
            )

        data = await get_listed_stat_list(date, days, force_refresh)
        if data is None:
            return BaseResponse(
                success=False,
                message="上榜统计明细暂不可用，请稍后重试",
                data=None,
            )
        return BaseResponse(
            success=True,
            message=f"获取上榜统计列表数据成功, 共 {len(data)} 条",
            data=data,
        )
    except Exception as e:
        logger.error(f"获取上榜统计列表数据失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

def _normalize_flow_amount(val) -> float:
    """自适应规范化资金流金额（统一输出为‘亿元’）"""
    try:
        v = float(val or 0)
    except (ValueError, TypeError):
        return 0.0
    # 若绝对值大于 100,000 (10万)，说明是原始‘元’单位，自动除以 1亿 换算为‘亿元’
    if abs(v) > 100000.0:
        return v / 100000000.0
    return v

@router.get("/sector-intraday-flow")
async def sector_intraday_flow(
    date: str = Query(None, description="基准日期 (YYYY-MM-DD), 默认当天"),
    effective_vip: int = Depends(require_vip(2)),
):
    """获取概念板块资金分时流向及最新排行 (Top 50)"""
    last_good = None
    try:
        import re as _re
        from datetime import datetime, timedelta
        from stock_ai_system.db_manager_async import get_async_db
        from stock_ai_system.trading_utils import is_a_share_session, shanghai_now
        
        now_sh = shanghai_now()
        today_dt = now_sh.date()
        target_date = date if date else today_dt.strftime("%Y-%m-%d")
        now_ts = time.monotonic()

        try:
            req_d = datetime.strptime(target_date[:10], "%Y-%m-%d").date()
            target_date = req_d.strftime("%Y-%m-%d")
            is_session_day = is_a_share_session(req_d)
        except Exception:
            req_d = None
            is_session_day = True

        is_today = req_d == today_dt
        latest_time = min(now_sh.strftime("%H:%M"), "15:00") if is_today else "15:00"

        def _cache_fits_clock(data):
            return bool(data) and (
                not is_today
                or data.get("tradeDate") != target_date
                or all(t <= latest_time for t in data.get("times", []))
            )

        cache_entry = _sector_flow_cache.get(target_date)
        if cache_entry:
            cached_data = cache_entry.get("data")
            if now_ts < cache_entry.get("expire_at", 0) and _cache_fits_clock(cached_data):
                return BaseResponse(
                    success=True,
                    message="获取概念板块资金分时流向成功(缓存)",
                    data=cached_data,
                )
            cached_last_good = cache_entry.get("last_good")
            if _cache_fits_clock(cached_last_good):
                last_good = cached_last_good

        _time_re = _re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")

        def _filter_session(raw_list, end_time="15:00"):
            out = []
            for s in raw_list or []:
                t = str(s.get("time", "") or "")
                if not _time_re.match(t):
                    continue
                if t < "09:30" or t > end_time or ("11:30" < t < "13:00"):
                    continue
                out.append(s)
            return out

        db = get_async_db()
        snapshots = []
        # 非交易日严禁直接返回残留脏数据，直接进入上一有效交易日回退
        if is_session_day:
            try:
                raw_snapshots = await db.get_sector_fund_flow_timeseries(target_date)
            except Exception as q_err:
                logger.error(f"查询概念板块资金时序异常: {q_err}")
                raw_snapshots = []
            # 当日快照还需早于或等于当前上海时间，历史日期保留完整交易时段。
            snapshots = _filter_session(raw_snapshots, end_time=latest_time)

        effective_date = target_date
        is_fallback = False

        if not snapshots:
            # 容灾兜底：仅对合法交易日，若 DB 瞬时空查或异常且内存中持有有效快照，则降级返回上一次有效数据
            if is_session_day and last_good and last_good.get("times"):
                logger.warning(f"[容灾兜底] 概念板块分时数据查询为空或异常，启用上一次有效快照兜底: date={target_date}")
                cache_entry["expire_at"] = now_ts + 15.0  # 短期保护，避免高频穿透 DB
                return BaseResponse(
                    success=True,
                    message="获取概念板块资金分时流向成功(兜底)",
                    data=last_good,
                )

            # 非交易日或当日尚未开盘/无有效帧：严格向 target_date 之前回退到最近一个有效交易日的分时数据
            should_fallback = (req_d is not None) and ((not is_session_day) or is_today)

            if should_fallback and hasattr(db, "get_latest_sector_fund_flow_date"):
                try:
                    cursor_date = target_date
                    for _ in range(5):
                        fb_date = await db.get_latest_sector_fund_flow_date(before_date=cursor_date)
                        if not fb_date:
                            break
                        fb_date_str = str(fb_date)[:10]
                        # 防止实现或 mock 返回 >= target_date 的日期导致跳过上一交易日归档
                        if fb_date_str >= target_date:
                            if cursor_date == target_date and req_d is not None:
                                prev_cursor = (req_d - timedelta(days=1)).strftime("%Y-%m-%d")
                                if prev_cursor < cursor_date:
                                    cursor_date = prev_cursor
                                    continue
                            break
                        fb_snaps = _filter_session(await db.get_sector_fund_flow_timeseries(fb_date_str))
                        if fb_snaps:
                            snapshots = fb_snaps
                            effective_date = fb_date_str
                            is_fallback = True
                            break
                        # 若该候选日期只有盘外脏帧，继续向前一日查找
                        fb_d = datetime.strptime(fb_date_str, "%Y-%m-%d").date()
                        next_cursor = (fb_d - timedelta(days=1)).strftime("%Y-%m-%d")
                        if next_cursor >= cursor_date:
                            break
                        cursor_date = next_cursor
                except Exception as fb_err:
                    logger.warning(f"回退最近交易日板块分时数据失败: {fb_err}")

            if not snapshots:
                return BaseResponse(
                    success=True,
                    message="暂无当天资金分时数据",
                    data={
                        "times": [],
                        "series": [],
                        "latest_ranking": [],
                        "tradeDate": target_date,
                        "requestedDate": target_date,
                        "isFallback": False,
                    }
                )

        # 提取最新一个快照
        latest_snapshot = snapshots[-1]["data"]
        
        # 按照“mainNetFlow”降序排序（正数在头部，负数在尾部，统一按亿元排序）
        sorted_latest = sorted(
            latest_snapshot, 
            key=lambda x: _normalize_flow_amount(x.get("mainNetFlow", 0)), 
            reverse=True
        )
        
        # 同时提取主力净流入前 35 名（头部）与 主力净流出前 35 名（尾部）
        top_inflow = sorted_latest[:35]
        top_outflow = sorted_latest[-35:] if len(sorted_latest) > 35 else []
        
        # 合并去重并保持排序
        combined_dict = {}
        for item in top_inflow + top_outflow:
            name = item.get("sectorName")
            if name and name not in combined_dict:
                combined_dict[name] = item
                
        selected_items = list(combined_dict.values())
        selected_items.sort(
            key=lambda x: _normalize_flow_amount(x.get("mainNetFlow", 0)), 
            reverse=True
        )
        selected_names = [item.get("sectorName") for item in selected_items]
        
        # 组装 latest_ranking (统一使用规范化后的亿元净额)
        latest_ranking = []
        for item in selected_items:
            latest_ranking.append({
                "sector_name": item.get("sectorName", ""),
                "sector_code": item.get("sectorCode", ""),
                "change_pct": float(item.get("changePct", 0) or 0),
                "net_amount": round(_normalize_flow_amount(item.get("mainNetFlow", 0)), 2),
                "main_buy": 0,
                "turnover": 0, 
                "leader_stock": item.get("leaderStock", "")
            })
            
        # 组装 ECharts Series 时序数据
        times = [s["time"] for s in snapshots]
        series_map = {name: [] for name in selected_names}
        
        for s in snapshots:
            # 建立 name -> net_amount(亿) 的映射
            snapshot_data = {
                item.get("sectorName"): _normalize_flow_amount(item.get("mainNetFlow", 0)) 
                for item in s["data"] 
                if item.get("sectorName")
            }
            for name in selected_names:
                if name in snapshot_data:
                    series_map[name].append(round(snapshot_data[name], 2))
                else:
                    # 若该时刻快照中暂缺该板块，平滑继承上一时刻的数值，避免突降归零形成假断层
                    prev_val = series_map[name][-1] if series_map[name] else 0.0
                    series_map[name].append(prev_val)
                
        series = [{"name": name, "data": data} for name, data in series_map.items()]
        
        resp_data = {
            "times": times,
            "series": series,
            "latest_ranking": latest_ranking,
            "tradeDate": effective_date,
            "requestedDate": target_date,
            "isFallback": is_fallback,
        }

        # 存入 30 秒滑动 TTL 内存缓存，并保存为 last_good 兜底快照
        _sector_flow_cache[target_date] = {
            "expire_at": now_ts + 30.0,
            "data": resp_data,
            "last_good": resp_data
        }

        return BaseResponse(
            success=True,
            message="获取概念板块资金分时流向成功",
            data=resp_data
        )
    except Exception as e:
        logger.error(f"获取概念板块资金分时流向失败: {e}", exc_info=True)
        # 异常兜底保护
        if last_good and last_good.get("times"):
            logger.warning(f"[异常降级] 概念板块分时流向接口异常，降级返回历史快照: {e}")
            return BaseResponse(
                success=True,
                message="获取概念板块资金分时流向成功(异常降级)",
                data=last_good,
            )
        raise HTTPException(status_code=500, detail=str(e))

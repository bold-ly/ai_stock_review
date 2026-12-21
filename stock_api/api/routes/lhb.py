"""
龙虎榜 API 路由（Tab 1 龙虎榜数据 + 兼容接口）
遵循分层架构：路由层仅负责参数校验、鉴权、限流与响应契约。
"""
from __future__ import annotations

import logging
from datetime import date as date_type, timedelta
from typing import Literal, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from pydantic import Field

from api.dependencies import require_vip, resolve_force_refresh
from core.limiter import limiter
from models.common import BaseResponse
from services.lhb_detail_service import (
    get_lhb_tab1_list,
    get_lhb_tab1_stats,
    get_stock_lhb_history_and_seats,
)
from stock_ai_system.lhb_repository import get_latest_ready_date
from stock_ai_system.trading_utils import get_latest_closed_trading_day, shanghai_now

logger = logging.getLogger(__name__)
router = APIRouter()


class LhbResponse(BaseResponse):
    code: int = Field(200, description="业务状态码")


def _parse_and_validate_date_range(
    date_param: Optional[str],
    start_date: Optional[str],
    end_date: Optional[str],
) -> Tuple[str, str]:
    """统一解析并校验单日或区间日期（支持 YYYY-MM-DD 与 YYYYMMDD），防越界/未来/倒挂日期。"""
    today = shanghai_now().date()
    default_day = get_latest_closed_trading_day(cutoff_hour=16, cutoff_minute=0).isoformat()

    def _parse_one(raw: str, label: str) -> date_type:
        s = str(raw or "").strip().replace("/", "-")
        if len(s) == 8 and s.isdigit():
            s = f"{s[:4]}-{s[4:6]}-{s[6:8]}"
        if len(s) != 10:
            raise HTTPException(status_code=400, detail=f"{label} 格式错误，应为 YYYY-MM-DD")
        try:
            return date_type.fromisoformat(s)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"{label} 不是合法日期")

    if start_date or end_date:
        s_dt = _parse_one(start_date or end_date or default_day, "start_date")
        e_dt = _parse_one(end_date or start_date or default_day, "end_date")
    elif date_param:
        s_dt = _parse_one(date_param, "date")
        e_dt = s_dt
    else:
        s_dt = date_type.fromisoformat(default_day)
        e_dt = s_dt

    if s_dt > e_dt:
        raise HTTPException(status_code=400, detail="起始日期不能大于结束日期")
    if e_dt > today:
        raise HTTPException(status_code=400, detail="不能查询未来交易日数据")
    if s_dt < date_type(2015, 1, 1):
        raise HTTPException(status_code=400, detail="查询日期过早")
    if (e_dt - s_dt).days > 90:
        raise HTTPException(status_code=400, detail="单次日期范围不能超过 90 天")
    return s_dt.isoformat(), e_dt.isoformat()


@router.get("/meta/latest-date", response_model=LhbResponse, dependencies=[Depends(require_vip(1))])
@limiter.limit("120/minute")
async def get_lhb_meta_latest_date(request: Request):
    """获取龙虎榜最近可用交易日与默认参考日。"""
    try:
        db_latest = await get_latest_ready_date("lhb_detail")
        calc_latest = get_latest_closed_trading_day(cutoff_hour=16, cutoff_minute=0).isoformat()
        effective = db_latest or calc_latest
        return LhbResponse(
            success=True,
            message="获取龙虎榜最新日期成功",
            data={
                "latestDate": effective,
                "calendarClosedDate": calc_latest,
                "dbLatestDate": db_latest,
            },
        )
    except Exception:
        logger.exception("获取龙虎榜最新日期失败")
        raise HTTPException(status_code=500, detail="获取龙虎榜最新日期失败")


@router.get("/stats", response_model=LhbResponse, dependencies=[Depends(require_vip(1))])
@limiter.limit("120/minute")
async def get_lhb_stats(
    request: Request,
    date: Optional[str] = Query(None, description="单日查询日期 (YYYY-MM-DD)"),
    start_date: Optional[str] = Query(None, description="区间起始日期 (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="区间结束日期 (YYYY-MM-DD)"),
    keyword: Optional[str] = Query(None, max_length=32, description="股票代码或名称"),
    market: Literal["all", "main", "sh", "sz", "cyb", "kcb", "bj"] = Query("all", description="市场范围"),
    direction: Literal["all", "net_buy", "net_sell"] = Query("all", description="净买入/净卖出方向"),
    reason: Optional[str] = Query(None, max_length=120, description="上榜原因筛选"),
    force_refresh: bool = Depends(resolve_force_refresh),
):
    """获取龙虎榜统计数据（支持单日与区间查询、按披露口径去重、向后兼容既有字段）。"""
    s_iso, e_iso = _parse_and_validate_date_range(date, start_date, end_date)
    try:
        data = await get_lhb_tab1_stats(
            start_date=s_iso,
            end_date=e_iso,
            keyword=keyword,
            market=market,
            direction=direction,
            reason=reason,
            force_refresh=force_refresh,
        )
        return LhbResponse(
            success=True,
            message="获取龙虎榜统计数据成功" if data.get("listedCount") else "暂无龙虎榜统计数据",
            data=data,
        )
    except HTTPException:
        raise
    except Exception:
        logger.exception("获取龙虎榜统计数据失败")
        raise HTTPException(status_code=500, detail="获取龙虎榜统计数据失败")


@router.get("/list", response_model=LhbResponse, dependencies=[Depends(require_vip(1))])
@limiter.limit("120/minute")
async def get_lhb_list(
    request: Request,
    date: Optional[str] = Query(None, description="单日查询日期 (YYYY-MM-DD)"),
    start_date: Optional[str] = Query(None, description="区间起始日期 (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="区间结束日期 (YYYY-MM-DD)"),
    keyword: Optional[str] = Query(None, max_length=32, description="股票代码或名称"),
    market: Literal["all", "main", "sh", "sz", "cyb", "kcb", "bj"] = Query("all", description="市场范围"),
    direction: Literal["all", "net_buy", "net_sell"] = Query("all", description="净买入/净卖出方向"),
    reason: Optional[str] = Query(None, max_length=120, description="上榜原因筛选"),
    sort_by: Literal[
        "trade_date",
        "close_price",
        "change_pct",
        "turnover_rate",
        "buy_amount",
        "sell_amount",
        "net_buy_amount",
        "lhb_turnover",
        "market_turnover",
        "net_buy_ratio",
        "circulating_market_cap",
        "max_buy_amount",
    ] = Query("net_buy_amount", description="排序字段"),
    sort_order: Literal["asc", "desc"] = Query("desc", description="排序方向"),
    page: int = Query(1, description="当前页码", ge=1, le=500),
    pageSize: int = Query(20, description="每页大小", ge=1, le=100),
    force_refresh: bool = Depends(resolve_force_refresh),
):
    """获取龙虎榜列表数据（支持筛选、服务端排序与分页、向后兼容既有 LHBListItem 字段）。"""
    s_iso, e_iso = _parse_and_validate_date_range(date, start_date, end_date)
    try:
        data = await get_lhb_tab1_list(
            start_date=s_iso,
            end_date=e_iso,
            keyword=keyword,
            market=market,
            direction=direction,
            reason=reason,
            sort_by=sort_by,
            sort_order=sort_order,
            page=page,
            page_size=pageSize,
            force_refresh=force_refresh,
        )
        return LhbResponse(
            success=True,
            message="获取龙虎榜列表数据成功" if data.get("total") else "暂无龙虎榜列表数据",
            data=data,
        )
    except HTTPException:
        raise
    except Exception:
        logger.exception("获取龙虎榜列表数据失败")
        raise HTTPException(status_code=500, detail="获取龙虎榜列表数据失败")


@router.get("/stock/{code}/history", response_model=LhbResponse, dependencies=[Depends(require_vip(1))])
@limiter.limit("60/minute")
async def get_lhb_stock_history_detail(
    request: Request,
    code: str = Path(..., min_length=6, max_length=6, pattern=r"^\d{6}$", description="6位股票代码"),
    date: Optional[str] = Query(None, description="指定上榜交易日 (YYYY-MM-DD)"),
    limit: int = Query(30, ge=5, le=100, description="历史上榜日期展示条数"),
):
    """懒加载个股历史上榜日期及指定日期买卖前五席位金额明细。"""
    target_date: Optional[str] = None
    if date:
        target_date, _ = _parse_and_validate_date_range(date, None, None)
    try:
        data = await get_stock_lhb_history_and_seats(code, target_date, limit=limit)
        return LhbResponse(
            success=True,
            message="获取个股龙虎榜历史明细成功",
            data=data,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        logger.exception("获取个股龙虎榜历史明细失败")
        raise HTTPException(status_code=500, detail="获取个股龙虎榜历史明细失败")


@router.get("/bias-trend", response_model=BaseResponse, dependencies=[Depends(require_vip(1))])
async def get_bias_trend(
    endDate: Optional[str] = Query(None, description="截止日期(YYYY-MM-DD)"),
    days: int = Query(30, ge=1, le=120, description="向前的交易日数量"),
):
    """获取龙虎榜净额归因与机构偏向趋势图表数据"""
    try:
        from stock_ai_system.db_manager_async import get_async_db
        import json
        db = get_async_db()

        if not endDate:
            endDate = shanghai_now().strftime("%Y-%m-%d")

        async with db.pool.acquire() as conn:
            async with conn.cursor() as cursor:
                await cursor.execute(
                    "SELECT trade_date, sector_json, inst_bias_rate FROM lhb_bias_trend WHERE trade_date <= %s ORDER BY trade_date DESC LIMIT %s",
                    (endDate, days)
                )
                records = await cursor.fetchall()

        records = list(records)
        records.reverse()

        dates = []
        series = []
        bias_rate = []
        sector_data_map = {}

        for row in records:
            td = row[0].strftime("%Y-%m-%d") if row[0] else ""
            dates.append(td)

            s_json = json.loads(row[1]) if row[1] else {}
            rate = float(row[2]) if row[2] is not None else 0.0
            bias_rate.append(rate)

            for k in s_json.keys():
                if k not in sector_data_map:
                    sector_data_map[k] = []

        for row in records:
            s_json = json.loads(row[1]) if row[1] else {}
            for k in sector_data_map.keys():
                sector_data_map[k].append(s_json.get(k, 0.0))

        for k, v in sector_data_map.items():
            series.append({"name": k, "data": v})

        return BaseResponse(
            success=True,
            message="success",
            data={"dates": dates, "series": series, "biasRate": bias_rate},
        )
    except Exception:
        logger.exception("获取龙虎榜趋势数据失败")
        return BaseResponse(success=False, message="获取龙虎榜趋势数据失败", data=None)


# ═══════════════════════════════════════════════════════════════
#  Tab 2: 龙虎榜个股（个股统计/机构买卖/机构席位，VIP 1）
# ═══════════════════════════════════════════════════════════════

@router.get("/stocks/statistic", response_model=LhbResponse, dependencies=[Depends(require_vip(1))])
@limiter.limit("60/minute")
async def get_lhb_stocks_statistic(
    request: Request,
    cycle: Literal["1m", "3m", "6m", "1y"] = Query("1m", description="统计周期：1m/3m/6m/1y"),
    keyword: Optional[str] = Query(None, max_length=32),
    market: Literal["all", "main", "sh", "sz", "cyb", "kcb", "bj"] = Query("all"),
    sort_by: Literal[
        "billboardTimes", "latestDate", "buyAmount", "sellAmount",
        "netBuyAmount", "totalDealAmount", "instNetBuyAmount", "periodChangePct",
    ] = Query("billboardTimes"),
    sort_order: Literal["asc", "desc"] = Query("desc"),
    page: int = Query(1, ge=1, le=200),
    pageSize: int = Query(20, ge=1, le=100),
    force_refresh: bool = Depends(resolve_force_refresh),
):
    """Tab 2 模块2：个股龙虎榜统计（RPT_BILLBOARD_TRADEALL，滚动最新周期）。"""
    try:
        from services.lhb_stocks_service import get_module2_stock_statistic
        data = await get_module2_stock_statistic(
            cycle=cycle,
            keyword=keyword,
            market=market,
            sort_by=sort_by,
            sort_order=sort_order,
            page=page,
            page_size=pageSize,
            force_refresh=force_refresh,
        )
        return LhbResponse(success=True, message="获取个股龙虎榜统计成功", data=data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        logger.exception("获取个股龙虎榜统计失败")
        raise HTTPException(status_code=500, detail="获取个股龙虎榜统计失败")


@router.get("/stocks/org-trades", response_model=LhbResponse, dependencies=[Depends(require_vip(1))])
@limiter.limit("120/minute")
async def get_lhb_stocks_org_trades(
    request: Request,
    date: Optional[str] = Query(None, description="截止日期 (YYYY-MM-DD)"),
    days: int = Query(1, description="统计天数：1/3/5/10/30"),
    keyword: Optional[str] = Query(None, max_length=32),
    market: Literal["all", "main", "sh", "sz", "cyb", "kcb", "bj"] = Query("all"),
    direction: Literal["all", "buy", "sell"] = Query("all"),
    sort_by: Literal[
        "trade_date", "net_buy_amount", "buy_amount", "sell_amount",
        "change_pct", "buy_org_count", "sell_org_count",
    ] = Query("net_buy_amount"),
    sort_order: Literal["asc", "desc"] = Query("desc"),
    page: int = Query(1, ge=1, le=200),
    pageSize: int = Query(20, ge=1, le=100),
    force_refresh: bool = Depends(resolve_force_refresh),
):
    """Tab 2 模块3：机构买卖情况（复用 lhb_jg_service）。"""
    if days not in (1, 3, 5, 10, 30):
        raise HTTPException(status_code=400, detail="days 仅支持 1/3/5/10/30")
    target_date: Optional[str] = None
    if date:
        target_date, _ = _parse_and_validate_date_range(date, None, None)
    try:
        from services.lhb_stocks_service import get_module3_org_trades
        data = await get_module3_org_trades(
            date=target_date,
            days=int(days),
            keyword=keyword,
            market=market,
            direction=direction,
            sort_by=sort_by,
            sort_order=sort_order,
            page=page,
            page_size=pageSize,
            force_refresh=force_refresh,
        )
        return LhbResponse(success=True, message="获取机构买卖情况成功", data=data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        logger.exception("获取机构买卖情况失败")
        raise HTTPException(status_code=500, detail="获取机构买卖情况失败")


@router.get("/stocks/org-seats", response_model=LhbResponse, dependencies=[Depends(require_vip(1))])
@limiter.limit("60/minute")
async def get_lhb_stocks_org_seats(
    request: Request,
    cycle: Literal["1m", "3m", "6m", "1y"] = Query("1m", description="统计周期：1m/3m/6m/1y"),
    keyword: Optional[str] = Query(None, max_length=32),
    market: Literal["all", "main", "sh", "sz", "cyb", "kcb", "bj"] = Query("all"),
    sort_by: Literal[
        "onlistTimes", "lhbDealAmount", "buyAmount", "buyTimes",
        "sellAmount", "sellTimes", "netBuyAmount", "periodChangePct",
    ] = Query("onlistTimes"),
    sort_order: Literal["asc", "desc"] = Query("desc"),
    page: int = Query(1, ge=1, le=200),
    pageSize: int = Query(20, ge=1, le=100),
    force_refresh: bool = Depends(resolve_force_refresh),
):
    """Tab 2 模块4：机构席位买卖追踪（RPT_ORGANIZATION_SEATNEW，滚动最新周期）。"""
    try:
        from services.lhb_stocks_service import get_module4_org_seat_tracking
        data = await get_module4_org_seat_tracking(
            cycle=cycle,
            keyword=keyword,
            market=market,
            sort_by=sort_by,
            sort_order=sort_order,
            page=page,
            page_size=pageSize,
            force_refresh=force_refresh,
        )
        return LhbResponse(success=True, message="获取机构席位买卖追踪成功", data=data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        logger.exception("获取机构席位买卖追踪失败")
        raise HTTPException(status_code=500, detail="获取机构席位买卖追踪失败")


# ═══════════════════════════════════════════════════════════════
#  Tab 3: 活跃分析（总览 VIP 1，营业部活跃度拆出至 lhb_yyb.py VIP 3）
# ═══════════════════════════════════════════════════════════════

@router.get("/analytics/overview", response_model=LhbResponse, dependencies=[Depends(require_vip(1))])
@limiter.limit("120/minute")
async def get_lhb_analytics_overview_route(
    request: Request,
    days: int = Query(20, description="统计交易日周期：5/10/20/30"),
    end_date: Optional[str] = Query(None, description="截止日期 (YYYY-MM-DD)"),
    force_refresh: bool = Depends(resolve_force_refresh),
):
    """Tab 3 活跃分析总览：市场活跃趋势、高频个股、机构活跃、板块归因、上榜后表现。"""
    if days not in (5, 10, 20, 30):
        raise HTTPException(status_code=400, detail="days 仅支持 5/10/20/30")
    target_end: Optional[str] = None
    if end_date:
        target_end, _ = _parse_and_validate_date_range(end_date, None, None)
    try:
        from services.lhb_analytics_service import get_lhb_analytics_overview
        data = await get_lhb_analytics_overview(
            days=int(days),
            end_date=target_end,
            force_refresh=force_refresh,
        )
        return LhbResponse(success=True, message="获取龙虎榜活跃分析成功", data=data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        logger.exception("获取龙虎榜活跃分析失败")
        raise HTTPException(status_code=500, detail="获取龙虎榜活跃分析失败")

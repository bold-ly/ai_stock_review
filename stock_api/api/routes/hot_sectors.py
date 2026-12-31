"""
热点板块API路由
"""
from datetime import datetime
from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from models.common import BaseResponse
from services.hot_sectors_service import HotSectorsService


router = APIRouter()
hot_sectors_service = HotSectorsService()


@router.get("/", response_model=BaseResponse)
async def get_hot_sectors_info():
    """获取热点板块API信息"""
    return BaseResponse(
        success=True,
        message="热点板块API",
        data={
            "description": "提供热点题材板块分析数据获取功能",
            "status": "已实现",
            "endpoints": [
                "GET /analysis - 获取热点板块分析数据",
                "GET /realtime - 获取概念板块实时行情（东方财富API）",
                "GET /dates - 获取有数据的日期列表",
            ]
        }
    )


@router.get("/analysis", response_model=BaseResponse)
async def get_hot_sectors_analysis(
    trade_date: Optional[str] = Query(None, description="查询日期 (YYYY-MM-DD)"),
    limit: int = Query(50, description="返回数量", ge=1, le=800),
    refresh: bool = Query(False, description="是否强制刷新数据(后台拉取)"),
):
    """
    获取热点板块分析数据
    默认读取数据库缓存；指定 refresh=true 时触发全量重新分析
    """
    try:
        # 触发重新分析（异步，约10-20秒；盘前/非交易日或请求日期非当日交易日时跳过外部拉取直接读归档）
        from stock_ai_system.trading_utils import (
            is_a_share_session,
            is_pre_market_or_holiday,
            shanghai_now,
        )
        now_sh = shanghai_now()
        req_date = None
        if trade_date:
            try:
                req_date = datetime.strptime(trade_date[:10], "%Y-%m-%d").date()
            except ValueError:
                raise HTTPException(status_code=400, detail="trade_date 格式错误，应为 YYYY-MM-DD")

        can_refresh = (
            refresh
            and not is_pre_market_or_holiday(now_sh)
            and is_a_share_session(now_sh.date())
            and (req_date is None or (is_a_share_session(req_date) and req_date == now_sh.date()))
        )
        if can_refresh:
            success = await hot_sectors_service.trigger_analysis()
            if not success:
                raise HTTPException(status_code=500, detail="热点板块分析失败")

        # 读取数据
        raw = await hot_sectors_service.get_sectors(trade_date=trade_date, limit=limit, force_refresh=can_refresh)

        if raw is None:
            data = []
            message = "暂无热点板块数据，请先触发分析"
        elif len(raw) == 0:
            data = []
            message = "查询日期无热点板块数据"
        else:
            # get_sectors 已返回统一 camelCase 格式
            data = []
            for item in raw:
                data.append({
                    "sectorCode": item.get("sectorCode", ""),
                    "sectorName": item.get("sectorName", ""),
                    "avgChange": float(item.get("changePct", 0)),
                    "limitUpCount": int(item.get("limitUpCount", 0)),
                    "leaderStock": item.get("leaderStock", ""),
                    "leaderCode": item.get("leaderCode", ""),
                    "leaderChange": float(item.get("leaderChange", 0)),
                    "strength": item.get("strength", "轮动"),
                    "stockCount": int(item.get("stockCount", 0)),
                    "rank": int(item.get("rank", 0)),
                    "upCount": int(item.get("upCount", 0)),
                    "downCount": int(item.get("downCount", 0)),
                    "netMoneyFlow": float(item.get("netMoneyFlow", 0)),
                    "fiveDayFlow": float(item.get("fiveDayFlow", 0)),
                    "tenDayFlow": float(item.get("tenDayFlow", 0)),
                    "fiveDayChange": float(item.get("fiveDayChange", 0)),
                    "tenDayChange": float(item.get("tenDayChange", 0)),
                    "turnover": float(item.get("turnover", 0)),
                    "mainInflow": float(item.get("mainInflow", 0)),
                    "mainOutflow": float(item.get("mainOutflow", 0)),
                    "leaderStocks": item.get("leaderStocks", []),
                    "tradeDate": str(item.get("tradeDate", "")),
                    "updateTime": item.get("date", ""),
                })
            message = f"获取成功，共 {len(data)} 个板块"

        return BaseResponse(success=True, message=message, data=data)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取热点板块数据失败: {str(e)}")


@router.get("/realtime", response_model=BaseResponse)
async def get_sectors_realtime(
    window: str = Query("今日", description="时间窗口: 今日/5日/10日"),
    trade_date: Optional[str] = Query(None, description="查询日期 (YYYY-MM-DD)"),
    page_size: int = Query(1000, ge=1, le=1000, description="每页条数"),
    from_db: bool = Query(False, description="是否强制从数据库读取"),
    constituent_counts: bool = Query(False, description="涨停数按已发布的完整成分快照统计"),
):
    """
    获取概念板块实时行情（合并今日/5日/10日涨跌幅+资金流）

    - **window**: 排序和显示的时间窗口 (今日/5日/10日)
    - **trade_date**: 指定历史日期时自动从 DB 读取
    - **from_db**: 强制从数据库读取（即使日期是今天）
    """
    try:
        from stock_ai_system.trading_utils import is_a_share_session, shanghai_now

        today_date = shanghai_now().date()
        today = today_date.strftime("%Y-%m-%d")
        query_date = trade_date or today
        from_cache = True
        is_fallback = False

        # 优先读 DB（由后台定时任务每 3 分钟刷新）
        result = await hot_sectors_service.get_concept_board_history(
            trade_date=query_date,
            window=window,
            limit=page_size,
            constituent_counts=constituent_counts,
        )
        items = result.get("items", [])

        # 当天 DB 无数据且未指定只读模式时：非交易日直接回退最近交易日 DB，避免重复抓取 576 个板块成分股
        if not (from_db or constituent_counts) and not items and query_date == today:
            if not is_a_share_session(today_date):
                fallback_res = await hot_sectors_service.get_latest_concept_board_history(
                    before_date=today,
                    window=window,
                    limit=page_size,
                )
                if fallback_res.get("items"):
                    result = fallback_res
                    items = fallback_res["items"]
                    is_fallback = True
            else:
                from_cache = False
                result = await hot_sectors_service.get_concept_board_realtime(
                    page=1,
                    page_size=page_size,
                    save_to_db=True,
                )
                items = result.get("items", [])

        effective_date = result.get("tradeDate", "")
        cached_at = result.get("cachedAt", "")
        message = f"获取成功，共 {len(items)} 个概念板块 (日期: {effective_date or '--'}, 窗口: {window})"

        return BaseResponse(success=True, message=message, data={
            "items": items,
            "total": result.get("total", len(items)),
            "tradeDate": effective_date,
            "requestedDate": query_date,
            "isFallback": is_fallback,
            "window": window,
            "fromCache": from_cache,
            "cachedAt": cached_at,
        })

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取概念板块实时行情失败: {str(e)}")

@router.get("/trend", response_model=BaseResponse)
async def get_hot_sectors_trend(
    trade_date: Optional[str] = Query(None, description="查询日期 (YYYY-MM-DD)"),
    days: int = Query(10, description="获取过去几天的趋势"),
):
    """
    获取板块历史多日趋势数据（供折线图和环比计算使用）
    """
    try:
        result = await hot_sectors_service.get_sectors_trend(trade_date=trade_date, days=days)
        return BaseResponse(success=True, message="获取成功", data=result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取概念板块趋势失败: {str(e)}")


@router.get("/{board_code}/stocks", response_model=BaseResponse)
async def get_board_constituent_stocks(
    board_code: str,
):
    """
    获取指定概念板块的成分股列表（按涨跌幅降序排列）

    - **board_code**: 板块代码，如 BK0890
    """
    try:
        result = await hot_sectors_service.get_board_stocks(board_code)

        items = result.get("items", [])
        if not items:
            return BaseResponse(success=True, message="该板块暂无成分股数据", data={"items": [], "total": 0})

        return BaseResponse(
            success=True,
            message=f"获取成功，共 {len(items)} 只成分股",
            data={"items": items, "total": result.get("total", len(items))},
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取成分股失败: {str(e)}")


@router.get("/dates", response_model=BaseResponse)
async def get_available_dates(
    limit: int = Query(60, description="返回有数据的交易日数量", ge=1, le=250),
):
    """获取数据库中有热点数据的日期列表"""
    dates = await hot_sectors_service.get_available_dates(limit=limit)
    return BaseResponse(success=True, message="获取成功", data=dates)

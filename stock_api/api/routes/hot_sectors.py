"""
热点板块API路由
"""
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
    limit: int = Query(50, description="返回数量", ge=1, le=400),
    refresh: bool = Query(False, description="是否重新获取数据"),
):
    """
    获取热点板块分析数据
    默认读取数据库缓存；指定 refresh=true 时触发全量重新分析
    """
    try:
        # 触发重新分析
        if refresh:
            success = hot_sectors_service.trigger_analysis()
            if not success:
                raise HTTPException(status_code=500, detail="热点板块分析失败")

        # 读取数据
        raw = hot_sectors_service.get_sectors(trade_date=trade_date, limit=limit)

        if raw is None:
            data = []
            message = "暂无热点板块数据，请先触发分析"
        elif len(raw) == 0:
            data = []
            message = "查询日期无热点板块数据"
        else:
            # 转为驼峰格式
            data = []
            for item in raw:
                data.append({
                    "sectorName": item.get("sector_name", ""),
                    "avgChange": float(item.get("avg_change", 0)),
                    "limitUpCount": int(item.get("limit_up_count", 0)),
                    "leaderStock": item.get("leader_stock", ""),
                    "leaderCode": item.get("leader_code", ""),
                    "leaderChange": float(item.get("leader_change", 0)),
                    "strength": item.get("strength", "轮动"),
                    "stockCount": int(item.get("stock_count", 0)),
                    "rank": int(item.get("rank", 0)),
                    "upCount": int(item.get("up_count", 0)),
                    "downCount": int(item.get("down_count", 0)),
                    "netMoneyFlow": float(item.get("net_money_flow", 0)),
                    "turnover": float(item.get("turnover", 0)),
                    "tradeDate": str(item.get("trade_date", "")),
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
    sort_field: str = Query("f3", description="排序字段，默认f3(涨跌幅)"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(200, ge=1, le=500, description="每页条数"),
    from_db: bool = Query(False, description="是否从数据库读取历史快照"),
):
    """
    获取概念板块实时行情（直接从东方财富 push2 API 拉取）

    - **sort_field**: 排序字段 (f3=涨跌幅, f4=成交额 等)
    - **from_db**: 设为 true 时从数据库读取历史快照（不触发实时拉取）
    """
    try:
        if from_db:
            result = hot_sectors_service.get_concept_board_history(
                trade_date=None,
                limit=page_size,
            )
        else:
            result = hot_sectors_service.get_concept_board_realtime(
                sort_field=sort_field,
                page=page,
                page_size=page_size,
                save_to_db=True,
            )

        items = result.get("items", [])
        message = f"获取成功，共 {len(items)} 个概念板块 (数据日期: {result.get('tradeDate', '--')})"

        return BaseResponse(success=True, message=message, data={
            "items": items,
            "total": result.get("total", 0),
            "tradeDate": result.get("tradeDate", ""),
        })

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取概念板块实时行情失败: {str(e)}")


@router.get("/dates", response_model=BaseResponse)
async def get_available_dates(
    limit: int = Query(60, description="返回有数据的交易日数量", ge=1, le=250),
):
    """获取数据库中有热点数据的日期列表"""
    dates = hot_sectors_service.get_available_dates(limit=limit)
    return BaseResponse(success=True, message="获取成功", data=dates)

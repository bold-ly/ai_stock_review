"""
北向资金净流入API路由
"""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from models.common import BaseResponse
from services.north_flow_service import NorthFlowService

router = APIRouter()
north_flow_service = NorthFlowService()


@router.get("/", response_model=BaseResponse)
async def get_north_flow_info():
    """获取北向资金API信息"""
    return BaseResponse(
        success=True,
        message="北向资金API",
        data={
            "description": "提供北向资金净流入数据",
            "endpoints": [
                "GET /flow - 获取北向资金流向数据",
                "GET /today - 获取今日北向资金数据",
            ]
        }
    )


@router.get("/flow", response_model=BaseResponse)
async def get_north_flow(
    days: int = Query(30, description="返回天数", ge=1, le=120),
    refresh: bool = Query(False, description="是否重新抓取数据"),
):
    """
    获取北向资金净流入数据
    默认读取数据库缓存；指定 refresh=true 时触发重新抓取
    """
    try:
        if refresh:
            success = north_flow_service.trigger_analysis()
            if not success:
                raise HTTPException(status_code=500, detail="北向资金数据抓取失败")

        raw = await north_flow_service.get_flow_data(days=days)

        if raw is None or len(raw) == 0:
            return BaseResponse(
                success=True,
                message="暂无北向资金数据，请先触发抓取",
                data=[]
            )

        # 转驼峰
        data = []
        for item in raw:
            data.append({
                "tradeDate": item.get("trade_date", ""),
                "northNet": round(float(item.get("north_net", 0)), 2),
                "shNet": round(float(item.get("sh_net", 0)), 2),
                "szNet": round(float(item.get("sz_net", 0)), 2),
                "northBuy": round(float(item.get("north_buy", 0)), 2),
                "northSell": round(float(item.get("north_sell", 0)), 2),
                "dataSource": item.get("data_source", ""),
            })

        return BaseResponse(
            success=True,
            message=f"获取成功，共 {len(data)} 天数据",
            data=data
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取北向资金数据失败: {str(e)}")


@router.get("/today", response_model=BaseResponse)
async def get_today_north_flow(
    refresh: bool = Query(False, description="是否重新抓取数据"),
):
    """获取最新一天北向资金数据"""
    try:
        if refresh:
            north_flow_service.trigger_analysis()

        item = await north_flow_service.get_today_flow()

        if item is None:
            return BaseResponse(
                success=True,
                message="暂无今日北向资金数据",
                data=None
            )

        data = {
            "tradeDate": item.get("trade_date", ""),
            "northNet": round(float(item.get("north_net", 0)), 2),
            "shNet": round(float(item.get("sh_net", 0)), 2),
            "szNet": round(float(item.get("sz_net", 0)), 2),
            "northBuy": round(float(item.get("north_buy", 0)), 2),
            "northSell": round(float(item.get("north_sell", 0)), 2),
            "dataSource": item.get("data_source", ""),
        }

        return BaseResponse(success=True, message="获取成功", data=data)

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取今日北向资金数据失败: {str(e)}")

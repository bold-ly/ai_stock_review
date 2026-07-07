"""
精选板块轮动 API 路由
"""
from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from models.common import BaseResponse
from services.theme_rotation_service import ThemeRotationService

router = APIRouter()
service = ThemeRotationService()


@router.get("/", response_model=BaseResponse)
async def get_theme_rotation_info():
    return BaseResponse(
        success=True,
        message="精选板块轮动 API",
        data={
            "description": "板块强度轮动、领涨股、强度量能、上榜次数、成分股",
            "mockEndpoints": [],
            "endpoints": [
                "GET /ranking",
                "GET /leading-stocks",
                "GET /strength-volume",
                "GET /appearance",
                "GET /sector-stocks",
                "GET /fund-game",
                "GET /meta",
            ],
        },
    )


@router.get("/ranking", response_model=BaseResponse)
async def get_ranking(
    date_range: str = Query("最新日期", description="最新日期 / 10日 / 20日 / 30日 / 50日"),
    end_date: Optional[str] = Query(None, description="截止日期 YYYY-MM-DD"),
):
    try:
        data = await service.get_ranking(date_range=date_range, end_date=end_date)
        return BaseResponse(success=True, message="获取板块轮动排名成功", data=data)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取板块轮动排名失败: {str(e)}")


@router.get("/leading-stocks", response_model=BaseResponse)
async def get_leading_stocks(
    sector_name: str = Query(..., description="板块名称"),
    date_range: str = Query("最新日期", description="日期范围"),
    end_date: Optional[str] = Query(None, description="截止日期 YYYY-MM-DD"),
):
    try:
        data = await service.get_leading_stocks(
            sector_name=sector_name, date_range=date_range, end_date=end_date
        )
        return BaseResponse(success=True, message="获取领涨股成功", data=data)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取领涨股失败: {str(e)}")


@router.get("/strength-volume", response_model=BaseResponse)
async def get_strength_volume(
    sector_name: str = Query(..., description="板块名称"),
    date_range: str = Query("最新日期", description="日期范围"),
    end_date: Optional[str] = Query(None, description="截止日期 YYYY-MM-DD"),
):
    try:
        data = await service.get_strength_volume(
            sector_name=sector_name, date_range=date_range, end_date=end_date
        )
        return BaseResponse(success=True, message="获取板块强度量能成功", data=data)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取板块强度量能失败: {str(e)}")


@router.get("/appearance", response_model=BaseResponse)
async def get_appearance(
    date_range: str = Query("最新日期", description="日期范围"),
    end_date: Optional[str] = Query(None, description="截止日期 YYYY-MM-DD"),
):
    try:
        data = await service.get_appearance(date_range=date_range, end_date=end_date)
        return BaseResponse(success=True, message="获取上榜次数成功", data=data)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取上榜次数失败: {str(e)}")


@router.get("/sector-stocks", response_model=BaseResponse)
async def get_sector_stocks(
    sector_name: str = Query(..., description="板块名称"),
    limit: int = Query(30, ge=1, le=100, description="返回条数"),
):
    try:
        data = await service.get_sector_stocks(sector_name=sector_name, limit=limit)
        return BaseResponse(
            success=True,
            message=f"获取板块成分股成功，共 {len(data)} 条",
            data=data,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取板块成分股失败: {str(e)}")


@router.get("/meta", response_model=BaseResponse)
async def get_meta():
    try:
        data = await service.get_meta()
        return BaseResponse(success=True, message="获取元数据成功", data=data)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取元数据失败: {str(e)}")


@router.get("/fund-game", response_model=BaseResponse)
async def get_fund_game(
    metric: str = Query("强度", description="强度|涨幅|成交额|主力净额|300W大单净额"),
    trade_date: Optional[str] = Query(None, description="交易日 YYYY-MM-DD，支持历史"),
    force_refresh: bool = Query(False, description="是否强制刷新东财分时"),
):
    try:
        data = await service.get_fund_game(
            metric=metric, trade_date=trade_date, force_refresh=force_refresh
        )
        n = len(data.get("sectors", []))
        return BaseResponse(
            success=True,
            message=f"获取板块资金博弈成功，{n} 条曲线",
            data=data,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取板块资金博弈失败: {str(e)}")

"""
龙虎榜营业部 (LHB YYB) API 路由
"""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from datetime import datetime
from models.common import BaseResponse
from services.lhb_yyb_service import LhbYybService
import logging

logger = logging.getLogger(__name__)

router = APIRouter()
lhb_yyb_service = LhbYybService()


@router.get("/hot-money/list", response_model=BaseResponse)
async def get_hot_money_list(
    date: str = Query(..., description="查询日期 (YYYY-MM-DD)"),
    keyword: Optional[str] = Query(None, description="营业部名称关键词筛选"),
):
    """获取龙虎榜热门营业部列表"""
    try:
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="日期格式错误，需要 YYYY-MM-DD")

        data = lhb_yyb_service.get_hot_money_list(date=date, keyword=keyword)

        if not data:
            return BaseResponse(
                success=True,
                message=f"暂无 {date} 的龙虎榜营业部数据",
                data=[],
            )

        return BaseResponse(
            success=True,
            message=f"获取成功，共 {len(data)} 条记录",
            data=data,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取热门营业部列表失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取热门营业部列表失败: {str(e)}")


@router.get("/hot-money/detail", response_model=BaseResponse)
async def get_hot_money_detail(
    date: str = Query(..., description="查询日期 (YYYY-MM-DD)"),
    yybCode: str = Query(..., description="营业部代码"),
    page: int = Query(1, ge=1, description="页码"),
    pageSize: int = Query(10, ge=1, le=100, description="每页大小"),
):
    """获取龙虎榜营业部明细（按营业部代码查询）"""
    try:
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="日期格式错误，需要 YYYY-MM-DD")

        data = lhb_yyb_service.get_hot_money_detail(
            date=date, yyb_code=yybCode, page=page, page_size=pageSize,
        )

        if not data or data.get("total", 0) == 0:
            return BaseResponse(
                success=True,
                message=f"暂无营业部 [{yybCode}] 在 {date} 的明细数据",
                data={
                    "summary": {"buy": "0.00千万", "sell": "0.00千万", "net": "0.00千万"},
                    "list": [],
                    "total": 0,
                },
            )

        return BaseResponse(
            success=True,
            message=f"获取成功，共 {data['total']} 条记录",
            data=data,
        )
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"获取营业部明细失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取营业部明细失败: {str(e)}")


# ── 游资统计 ──────────────────────────────────────────────

@router.get("/hot-money-stat/list", response_model=BaseResponse)
async def get_hot_money_stat_list(
    date: str = Query(..., description="交易日期 (YYYY-MM-DD)"),
    days: int = Query(1, ge=1, le=30, description="统计天数"),
):
    """获取游资统计-营业部列表（按日期范围聚合）"""
    try:
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="日期格式错误，需要 YYYY-MM-DD")

        data = lhb_yyb_service.get_hot_money_stat_list(date=date, days=days)

        if not data:
            return BaseResponse(
                success=True,
                message=f"暂无 {date} 前{days}天的游资统计数据",
                data=[],
            )

        return BaseResponse(
            success=True,
            message=f"获取成功，共 {len(data)} 家营业部",
            data=data,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取游资统计列表失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取游资统计列表失败: {str(e)}")


@router.get("/hot-money-stat/stats", response_model=BaseResponse)
async def get_hot_money_stat_stats(
    date: str = Query(..., description="交易日期 (YYYY-MM-DD)"),
    days: int = Query(1, ge=1, le=30, description="统计天数"),
    yybCode: str = Query(..., description="营业部代码"),
):
    """获取游资统计-卡片数据（总买入/总卖出/净额/操作股票数）"""
    try:
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="日期格式错误，需要 YYYY-MM-DD")

        data = lhb_yyb_service.get_hot_money_stat_stats(date=date, days=days, yyb_code=yybCode)

        return BaseResponse(
            success=True,
            message="获取成功",
            data=data,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取游资统计卡片失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取游资统计卡片失败: {str(e)}")


@router.get("/hot-money-stat/detail", response_model=BaseResponse)
async def get_hot_money_stat_detail(
    date: str = Query(..., description="交易日期 (YYYY-MM-DD)"),
    days: int = Query(1, ge=1, le=30, description="统计天数"),
    yybCode: str = Query(..., description="营业部代码"),
):
    """获取游资统计-板块明细（按板块聚合的买卖股票明细）"""
    try:
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="日期格式错误，需要 YYYY-MM-DD")

        data = lhb_yyb_service.get_hot_money_stat_detail(date=date, days=days, yyb_code=yybCode)

        return BaseResponse(
            success=True,
            message=f"获取成功，共 {len(data)} 个板块",
            data=data,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取游资统计明细失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取游资统计明细失败: {str(e)}")

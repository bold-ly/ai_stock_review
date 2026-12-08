"""
上证指数 (SH Index) API 路由
"""
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from typing import Optional
from datetime import datetime, timedelta
from api.dependencies import get_current_user, require_vip
from core.limiter import limiter
from models.common import BaseResponse
from services.sh_index_service import ShIndexService
import logging

logger = logging.getLogger(__name__)

router = APIRouter()
sh_index_service = ShIndexService()


def _validate_date(date_str: str):
    """校验日期格式 YYYY-MM-DD"""
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail="日期格式错误，需要 YYYY-MM-DD")


@router.get("/kline", response_model=BaseResponse)
@limiter.limit("60/minute")
async def get_sh_index_kline(
    request: Request,
    start_date: Optional[str] = Query(None, description="开始日期 (YYYY-MM-DD)，默认近 500 个交易日"),
    end_date: Optional[str] = Query(None, description="结束日期 (YYYY-MM-DD)，默认今天"),
    keyword: Optional[str] = Query(None, description="股票代码或名称；为空则显示上证指数"),
    current_user: dict = Depends(get_current_user),
    _: int = Depends(require_vip(1)),
):
    """获取 K 线数据、实时行情和涨停热点（默认上证指数，支持搜索个股）"""
    try:
        bounds = await sh_index_service.get_kline_date_bounds(keyword)

        today_dt = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        today_str = today_dt.strftime("%Y-%m-%d")

        if end_date is None:
            end_dt = today_dt
        else:
            _validate_date(end_date)
            end_dt = datetime.strptime(end_date, "%Y-%m-%d")

        if start_date is None:
            if bounds.get("min") and bounds.get("max"):
                start_dt = datetime.strptime(bounds["min"], "%Y-%m-%d")
            else:
                start_dt = end_dt - timedelta(days=700)
        else:
            _validate_date(start_date)
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")

        if start_dt > end_dt:
            raise HTTPException(status_code=400, detail="开始日期不能晚于结束日期")

        if end_dt > today_dt:
            raise HTTPException(status_code=400, detail="结束日期不能晚于今天")

        if bounds.get("min") and bounds.get("max"):
            db_min = datetime.strptime(bounds["min"], "%Y-%m-%d")
            if start_dt < db_min:
                raise HTTPException(
                    status_code=400,
                    detail=f"开始日期不能早于数据库最早记录（{bounds['min']}）",
                )

        if bounds.get("min"):
            bounds = {
                "min": bounds["min"],
                "max": max(bounds["max"] or today_str, today_str),
            }

        start_str = start_dt.strftime("%Y%m%d")
        end_str = end_dt.strftime("%Y%m%d")

        logger.info(f"获取 K 线数据: {start_str} ~ {end_str}, keyword={keyword or '上证指数'}")

        # 获取完整数据（K线 + 实时行情 + 涨停热点）
        data = await sh_index_service.get_full_data(
            start_date=start_dt.strftime("%Y-%m-%d"),
            end_date=end_dt.strftime("%Y-%m-%d"),
            keyword=keyword,
        )
        data["dateBounds"] = bounds

        symbol_name = data.get("symbolName") or "上证指数"
        symbol_type = data.get("symbolType")

        if symbol_type is None and keyword:
            return BaseResponse(
                success=False,
                message=f"未找到与「{keyword.strip()}」匹配的股票或指数",
                data=data,
                errorCode="NO_DATA",
            )

        if not data.get("kline"):
            return BaseResponse(
                success=True,
                message=f"{symbol_name}：{start_dt.strftime('%Y-%m-%d')} ~ {end_dt.strftime('%Y-%m-%d')} 暂无 K 线数据",
                data={
                    **data,
                    "kline": [],
                    "summary": data.get("summary") or {
                        "latestClose": 0, "changeVal": 0, "changePct": 0, "totalDays": 0
                    },
                },
            )

        return BaseResponse(
            success=True,
            message=f"获取 {symbol_name} 成功，K 线 {len(data['kline'])} 条，涨停热点 {len(data.get('ztPool', []))} 条",
            data=data,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取上证指数 K 线数据失败: {e}", exc_info=True)
        return BaseResponse(success=False, message=f"获取上证指数 K 线数据失败: {str(e)}", errorCode="INTERNAL_ERROR")


@router.get("/zt-pool", response_model=BaseResponse)
@limiter.limit("60/minute")
async def get_zt_pool(
    request: Request,
    date: Optional[str] = Query(None, description="查询日期 (YYYY-MM-DD)，默认今天"),
    current_user: dict = Depends(get_current_user),
    _: int = Depends(require_vip(1)),
):
    """获取涨停热点板块数据"""
    try:
        if date is None:
            dt = datetime.now().strftime("%Y-%m-%d")
        else:
            _validate_date(date)
            dt = date

        data = await sh_index_service.get_zt_pool(dt)

        if not data:
            return BaseResponse(
                success=True,
                message=f"{dt} 暂无涨停热点数据",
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
        logger.error(f"获取涨停热点板块失败: {e}", exc_info=True)
        return BaseResponse(success=False, message=f"获取涨停热点板块失败: {str(e)}", errorCode="INTERNAL_ERROR")


@router.get("/spot", response_model=BaseResponse)
@limiter.limit("60/minute")
async def get_sh_index_spot(
    request: Request,
    current_user: dict = Depends(get_current_user),
    _: int = Depends(require_vip(1)),
):
    """获取上证指数实时行情"""
    try:
        data = await sh_index_service.get_realtime_spot()

        if not data:
            return BaseResponse(
                success=True,
                message="暂无实时行情数据",
                data=None,
            )

        return BaseResponse(
            success=True,
            message="获取实时行情成功",
            data=data,
        )
    except Exception as e:
        logger.error(f"获取实时行情失败: {e}", exc_info=True)
        return BaseResponse(success=False, message=f"获取实时行情失败: {str(e)}", errorCode="INTERNAL_ERROR")


@router.get("/topbar-indices", response_model=BaseResponse)
@limiter.limit("60/minute")
async def get_topbar_indices(
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """获取顶部导航栏核心指数（A/H/美股混合行情）"""
    try:
        data = await sh_index_service.get_topbar_indices()
        return BaseResponse(
            success=True,
            message="获取导航栏核心指数成功",
            data=data,
        )
    except Exception as e:
        logger.error(f"获取导航栏核心指数失败: {e}", exc_info=True)
        return BaseResponse(success=False, message=f"获取导航栏核心指数失败: {str(e)}", errorCode="INTERNAL_ERROR")


@router.get("/avg-price-kline", response_model=BaseResponse)
@limiter.limit("60/minute")
async def get_avg_price_kline(
    request: Request,
    months: int = Query(3, description="查询月数", ge=1, le=12),
    current_user: dict = Depends(get_current_user),
):
    """获取A股平均股价(800005)日K线数据"""
    try:
        data = await sh_index_service.get_avg_price_kline(months=months)
        return BaseResponse(
            success=True,
            message=f"获取成功，共 {len(data)} 条",
            data=data,
        )
    except Exception as e:
        logger.error(f"获取A股平均股价K线失败: {e}", exc_info=True)
        return BaseResponse(success=False, message=f"获取A股平均股价K线失败: {str(e)}", errorCode="INTERNAL_ERROR")


# 支持的指数代码
INDEX_KLINE_CODES = {"sh000001", "sz399001", "sh000046", "sh000688", "800005"}


@router.get("/kline/{code}", response_model=BaseResponse)
@limiter.limit("60/minute")
async def get_index_kline(
    request: Request,
    code: str,
    months: int = Query(3, description="查询月数", ge=1, le=12),
    current_user: dict = Depends(get_current_user),
):
    """获取指定指数日K线数据 (sh000001/sz399001/sh000680/sh000688/800005)"""
    if code not in INDEX_KLINE_CODES:
        raise HTTPException(status_code=400, detail=f"不支持的指数代码: {code}")
    try:
        data = await sh_index_service.get_index_kline(code, months=months)
        return BaseResponse(
            success=True,
            message=f"获取成功，共 {len(data)} 条",
            data=data,
        )
    except Exception as e:
        logger.error(f"获取指数K线失败: {e}", exc_info=True)
        return BaseResponse(success=False, message=f"获取指数K线失败: {str(e)}", errorCode="INTERNAL_ERROR")

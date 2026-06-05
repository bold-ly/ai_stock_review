"""
上证指数 (SH Index) API 路由
"""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from datetime import datetime, timedelta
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
async def get_sh_index_kline(
    start_date: Optional[str] = Query(None, description="开始日期 (YYYY-MM-DD)，默认近 500 个交易日"),
    end_date: Optional[str] = Query(None, description="结束日期 (YYYY-MM-DD)，默认今天"),
):
    """获取上证指数 K 线数据、实时行情和涨停热点板块"""
    try:
        # 默认日期范围：近 500 个交易日
        if end_date is None:
            end_dt = datetime.now()
        else:
            _validate_date(end_date)
            end_dt = datetime.strptime(end_date, "%Y-%m-%d")

        if start_date is None:
            # 往前推约 700 个自然日（约 500 个交易日）
            start_dt = end_dt - timedelta(days=700)
        else:
            _validate_date(start_date)
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")

        start_str = start_dt.strftime("%Y%m%d")
        end_str = end_dt.strftime("%Y%m%d")

        logger.info(f"获取上证指数 K 线数据: {start_str} ~ {end_str}")

        # 获取完整数据（K线 + 实时行情 + 涨停热点）
        data = await sh_index_service.get_full_data(
            start_date=start_dt.strftime("%Y-%m-%d"),
            end_date=end_dt.strftime("%Y-%m-%d"),
        )

        if not data.get("kline"):
            return BaseResponse(
                success=True,
                message=f"{start_dt.strftime('%Y-%m-%d')} ~ {end_dt.strftime('%Y-%m-%d')} 暂无 K 线数据",
                data={
                    "kline": [],
                    "spot": None,
                    "ztPool": [],
                    "summary": {"latestClose": 0, "changeVal": 0, "changePct": 0, "totalDays": 0},
                },
            )

        return BaseResponse(
            success=True,
            message=f"获取成功，K 线 {len(data['kline'])} 条，涨停热点 {len(data.get('ztPool', []))} 条",
            data=data,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取上证指数 K 线数据失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取上证指数 K 线数据失败: {str(e)}")


@router.get("/zt-pool", response_model=BaseResponse)
async def get_zt_pool(
    date: Optional[str] = Query(None, description="查询日期 (YYYY-MM-DD)，默认今天"),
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
        raise HTTPException(status_code=500, detail=f"获取涨停热点板块失败: {str(e)}")


@router.get("/spot", response_model=BaseResponse)
async def get_sh_index_spot():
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
        raise HTTPException(status_code=500, detail=f"获取实时行情失败: {str(e)}")
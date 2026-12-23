"""
核心龙头API路由
"""
import logging
from fastapi import APIRouter, HTTPException, Query, Depends
from api.dependencies import get_current_user, require_vip, resolve_force_refresh
from typing import Optional
from models.common import BaseResponse
from services.core_leader_service import CoreLeaderService

logger = logging.getLogger(__name__)
router = APIRouter()
core_leader_service = CoreLeaderService()


@router.get("/analysis", response_model=BaseResponse, dependencies=[Depends(get_current_user)])
async def get_core_leader_analysis(
    retry_count: int = Query(3, description="重试次数", ge=1, le=5),
    trade_date: Optional[str] = Query(None, description="查询日期 (YYYY-MM-DD)"),
    force_refresh: bool = Depends(resolve_force_refresh),
):
    """获取核心龙头分析数据"""
    try:
        data = await core_leader_service.get_analysis(
            retry_count=retry_count,
            trade_date=trade_date,
            force_refresh=force_refresh,
        )

        if not data:
            return BaseResponse(
                success=True,
                message="暂无核心龙头数据",
                data={"leaders": [], "review": "", "totalLimitUp": 0},
            )

        leaders = data.get("leaders", [])
        response_data = {
            "leaders": [
                {
                    "rank": l["rank"],
                    "code": l["code"],
                    "name": l["name"],
                    "changePct": l["change_pct"],
                    "boardCount": l["board_count"],
                    "sealTime": l["seal_time"],
                    "turnover": l["turnover"],
                    "marketCap": l["market_cap"],
                    "sealAmount": l.get("seal_amount"),
                    "turnoverRate": l["turnover_rate"],
                    "titleStats": l["title_stats"],
                    "industry": l["industry"],
                    "latestPrice": l["latest_price"],
                    "isYizi": l["is_yizi"],
                    "isNewHigh": l["is_new_high"],
                    "score": l["score"],
                    "leaderType": l["leader_type"],
                    "label": l["label"],
                    "theme": l["theme"],
                }
                for l in leaders
            ],
            "review": data.get("review", ""),
            "totalLimitUp": data.get("total_limit_up", 0),
            "updateTime": data.get("update_time", ""),
        }

        return BaseResponse(
            success=True,
            message=f"获取核心龙头数据成功，共 {len(leaders)} 只",
            data=response_data,
        )

    except Exception:
        logger.exception("获取核心龙头数据失败")
        raise HTTPException(status_code=500, detail="获取核心龙头数据失败")

@router.get("/history", response_model=BaseResponse, dependencies=[Depends(require_vip(1))])
async def get_core_leader_history(
    end_date: Optional[str] = Query(None, description="截止日期 (YYYY-MM-DD)"),
    days: int = Query(8, description="天数，默认8天"),
    force_refresh: bool = Depends(resolve_force_refresh),
):
    """获取多日历史涨停龙头数据"""
    try:
        data = await core_leader_service.get_history_analysis(end_date=end_date, days=days, force_refresh=force_refresh)
        return BaseResponse(
            success=True,
            message="获取历史龙头数据成功",
            data=data
        )
    except Exception:
        logger.exception("获取历史龙头数据失败")
        raise HTTPException(status_code=500, detail="获取历史龙头数据失败")

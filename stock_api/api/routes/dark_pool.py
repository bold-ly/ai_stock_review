"""
暗盘资金 API 路由（VIP 2 及以上）
"""
from datetime import date
import logging
from typing import Literal, Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from fastapi.responses import Response

from api.dependencies import require_vip, resolve_force_refresh
from core.limiter import limiter
from models.common import BaseResponse
from services.dark_pool_service import dark_pool_service

logger = logging.getLogger(__name__)
router = APIRouter(dependencies=[Depends(require_vip(2))])

TabType = Literal["stock", "industry", "concept"]
DirFilter = Literal["all", "in", "out", "diverge", "active"]
QuadFilter = Literal["all", "pp", "pn", "np", "nn", "zero"]
SortField = Literal[
    "name",
    "price",
    "changePct",
    "darkNet",
    "regularNet",
    "mainNet",
    "activity",
    "inflowCount",
    "inflowRatio",
    "sourceRank",
]
SortOrder = Literal["asc", "desc"]
BarMode = Literal["in", "out"]
ScatterScope = Literal["top200", "top500", "all"]


@router.get("/dates", response_model=BaseResponse)
@limiter.limit("60/minute")
async def dark_pool_dates(request: Request):
    """获取已落库的暗盘交易日列表与最新快照状态。"""
    try:
        data = await dark_pool_service.get_dates()
        return BaseResponse(success=True, message="获取暗盘交易日成功", data=data)
    except Exception:
        logger.exception("获取暗盘交易日失败")
        raise HTTPException(status_code=503, detail="暗盘交易日数据暂不可用")


@router.get("/overview", response_model=BaseResponse)
@limiter.limit("60/minute")
async def dark_pool_overview(
    request: Request,
    tab: TabType = Query("stock", description="榜单类型"),
    trade_date: Optional[date] = Query(None, description="交易日 YYYY-MM-DD"),
    bar_mode: BarMode = Query("in", description="排行柱图方向: in=净流入, out=净流出"),
    scatter_scope: ScatterScope = Query("top200", description="个股四象限点位范围"),
    force_refresh: bool = Depends(resolve_force_refresh),
):
    """获取暗盘资金核心指标卡、净额排行柱图与明暗盘四象限数据。"""
    try:
        data = await dark_pool_service.get_overview(
            tab=tab,
            trade_date=trade_date.isoformat() if trade_date else None,
            bar_mode=bar_mode,
            scatter_scope=scatter_scope,
            force_refresh=force_refresh,
        )
        return BaseResponse(success=True, message="获取暗盘资金概览成功", data=data)
    except LookupError:
        raise HTTPException(status_code=404, detail="暂无可用暗盘资金快照")
    except ValueError:
        raise HTTPException(status_code=400, detail="请求参数格式无效")
    except Exception:
        logger.exception("获取暗盘资金概览失败")
        raise HTTPException(status_code=503, detail="暗盘资金概览暂不可用")


@router.get("/ranking", response_model=BaseResponse)
@limiter.limit("90/minute")
async def dark_pool_ranking(
    request: Request,
    tab: TabType = Query("stock", description="榜单类型"),
    trade_date: Optional[date] = Query(None, description="交易日 YYYY-MM-DD"),
    dir: DirFilter = Query("all", description="方向筛选"),
    quad: QuadFilter = Query("all", description="象限筛选"),
    q: str = Query("", max_length=32, description="名称/代码/领涨股关键词"),
    sort_by: SortField = Query("darkNet", description="排序字段"),
    sort_order: SortOrder = Query("desc", description="排序方向"),
    page: int = Query(1, ge=1, le=600),
    page_size: int = Query(20, ge=10, le=50),
):
    """获取暗盘资金榜单分页明细（支持全量筛选与排序）。"""
    try:
        data = await dark_pool_service.get_ranking(
            tab=tab,
            trade_date=trade_date.isoformat() if trade_date else None,
            dir_filter=dir,
            quad_filter=quad,
            q=q,
            sort_by=sort_by,
            sort_order=sort_order,
            page=page,
            page_size=page_size,
        )
        return BaseResponse(success=True, message="获取暗盘资金榜单成功", data=data)
    except LookupError:
        raise HTTPException(status_code=404, detail="暂无可用暗盘资金快照")
    except ValueError:
        raise HTTPException(status_code=400, detail="请求参数格式无效")
    except Exception:
        logger.exception("获取暗盘资金榜单失败")
        raise HTTPException(status_code=503, detail="暗盘资金榜单暂不可用")


@router.get("/intraday", response_model=BaseResponse)
@limiter.limit("90/minute")
async def dark_pool_intraday(
    request: Request,
    tab: TabType = Query("stock", description="榜单类型"),
    code: Optional[str] = Query(None, pattern=r"^[A-Za-z0-9]{4,12}$", description="股票或板块代码"),
    trade_date: Optional[date] = Query(None, description="交易日 YYYY-MM-DD"),
):
    """获取指定标的当日暗盘资金分时曲线、相邻区间净额与采集容灾状态。"""
    try:
        data = await dark_pool_service.get_intraday(
            tab=tab,
            code=code,
            trade_date=trade_date.isoformat() if trade_date else None,
        )
        return BaseResponse(success=True, message="获取暗盘分时曲线成功", data=data)
    except LookupError:
        raise HTTPException(status_code=404, detail="未找到该标的的暗盘分时记录")
    except ValueError:
        raise HTTPException(status_code=400, detail="标的代码格式与榜单类型不匹配")
    except Exception:
        logger.exception("获取暗盘分时曲线失败")
        raise HTTPException(status_code=503, detail="暗盘分时数据暂不可用")


@router.get("/detail/{code}", response_model=BaseResponse)
@limiter.limit("60/minute")
async def dark_pool_detail(
    request: Request,
    code: str = Path(..., pattern=r"^[A-Za-z0-9]{4,12}$", description="股票或板块代码"),
    tab: TabType = Query("stock", description="榜单类型"),
    trade_date: Optional[date] = Query(None, description="交易日 YYYY-MM-DD"),
):
    """获取单个标的的暗盘资金结构、最近 5 个交易日历史趋势与客观摘要。"""
    try:
        data = await dark_pool_service.get_detail(
            tab=tab,
            code=code,
            trade_date=trade_date.isoformat() if trade_date else None,
        )
        if not data:
            raise HTTPException(status_code=404, detail="未找到该标的的暗盘资金记录")
        return BaseResponse(success=True, message="获取暗盘资金详情成功", data=data)
    except HTTPException:
        raise
    except LookupError:
        raise HTTPException(status_code=404, detail="未找到该标的的暗盘资金记录")
    except ValueError:
        raise HTTPException(status_code=400, detail="标的代码格式与榜单类型不匹配")
    except Exception:
        logger.exception("获取暗盘资金详情失败")
        raise HTTPException(status_code=503, detail="暗盘资金详情暂不可用")


@router.get("/export")
@limiter.limit("12/minute")
async def dark_pool_export(
    request: Request,
    tab: TabType = Query("stock", description="榜单类型"),
    trade_date: Optional[date] = Query(None, description="交易日 YYYY-MM-DD"),
    dir: DirFilter = Query("all", description="方向筛选"),
    quad: QuadFilter = Query("all", description="象限筛选"),
    q: str = Query("", max_length=32, description="名称/代码/领涨股关键词"),
    sort_by: SortField = Query("darkNet", description="排序字段"),
    sort_order: SortOrder = Query("desc", description="排序方向"),
):
    """导出当前筛选条件下的全量暗盘资金榜单 CSV（UTF-8 BOM，金额单位：元）。"""
    try:
        csv_bytes, filename = await dark_pool_service.export_csv(
            tab=tab,
            trade_date=trade_date.isoformat() if trade_date else None,
            dir_filter=dir,
            quad_filter=quad,
            q=q,
            sort_by=sort_by,
            sort_order=sort_order,
        )
        encoded = quote(filename)
        return Response(
            content=csv_bytes,
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f"attachment; filename=\"dark_pool.csv\"; filename*=UTF-8''{encoded}",
                "Cache-Control": "no-store",
            },
        )
    except LookupError:
        raise HTTPException(status_code=404, detail="暂无可导出的暗盘资金快照")
    except ValueError:
        raise HTTPException(status_code=400, detail="请求参数格式无效")
    except Exception:
        logger.exception("导出暗盘资金 CSV 失败")
        raise HTTPException(status_code=503, detail="导出暗盘资金榜单失败")

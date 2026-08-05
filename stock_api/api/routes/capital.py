"""
资金流向 / 上榜统计 API 路由
"""
from fastapi import APIRouter, HTTPException, Query
from models.common import BaseResponse
from services.listed_stat_service import get_listed_stat_charts, get_listed_stat_list
import logging

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/listed-stat-charts")
async def listed_stat_charts(
    date: str = Query(..., description="基准日期 (YYYY-MM-DD)"),
    days: int = Query(5, description="统计周期: 5, 10, 30"),
    force_refresh: bool = Query(False, description="是否强制刷新"),
):
    """获取上榜统计-板块资金流向环形图数据"""
    try:
        if days not in (5, 10, 30):
            return BaseResponse(
                success=False,
                message=f"不支持的统计周期: {days}, 支持 5/10/30",
                data=None,
            )

        data = await get_listed_stat_charts(date, days, force_refresh)
        return BaseResponse(
            success=True,
            message="获取上榜统计图表数据成功",
            data=data,
        )
    except Exception as e:
        logger.error(f"获取上榜统计图表数据失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/listed-stat-list")
async def listed_stat_list(
    date: str = Query(..., description="基准日期 (YYYY-MM-DD)"),
    days: int = Query(5, description="统计周期: 5, 10, 30"),
    force_refresh: bool = Query(False, description="是否强制刷新"),
):
    """获取上榜统计-上榜频次明细表数据"""
    try:
        if days not in (5, 10, 30):
            return BaseResponse(
                success=False,
                message=f"不支持的统计周期: {days}, 支持 5/10/30",
                data=None,
            )

        data = await get_listed_stat_list(date, days, force_refresh)
        return BaseResponse(
            success=True,
            message=f"获取上榜统计列表数据成功, 共 {len(data)} 条",
            data=data,
        )
    except Exception as e:
        logger.error(f"获取上榜统计列表数据失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/sector-intraday-flow")
async def sector_intraday_flow(
    date: str = Query(None, description="基准日期 (YYYY-MM-DD), 默认当天"),
):
    """获取概念板块资金分时流向及最新排行 (Top 50)"""
    try:
        from datetime import datetime
        from stock_ai_system.db_manager_async import get_async_db
        
        target_date = date if date else datetime.now().strftime("%Y-%m-%d")
        db = get_async_db()
        snapshots = await db.get_sector_fund_flow_timeseries(target_date)
        
        if not snapshots:
            return BaseResponse(
                success=True,
                message="暂无当天资金分时数据",
                data={"times": [], "series": [], "latest_ranking": []}
            )
            
        # 提取最新一个快照
        latest_snapshot = snapshots[-1]["data"]
        
        # 按照“今日主力净流入-净额”降序排序，取前 50 名
        sorted_latest = sorted(
            latest_snapshot, 
            key=lambda x: float(x.get("今日主力净流入-净额", 0) or 0), 
            reverse=True
        )
        top_50 = sorted_latest[:50]
        top_50_names = [item.get("名称") for item in top_50]
        
        # 组装 latest_ranking (保留前50名，单位转为亿)
        latest_ranking = []
        for item in top_50:
            net_amount = float(item.get("今日主力净流入-净额", 0) or 0) / 100000000.0
            latest_ranking.append({
                "sector_name": item.get("名称", ""),
                "change_pct": float(item.get("今日涨跌幅", 0) or 0),
                "net_amount": round(net_amount, 2),
                # akshare该接口没有主买和成交额，前端可置为空或隐藏
                "main_buy": 0,
                "turnover": 0, 
                "leader_stock": item.get("今日主力净流入最大股", "")
            })
            
        # 组装 ECharts Series 时序数据
        times = [s["time"] for s in snapshots]
        series_map = {name: [] for name in top_50_names}
        
        for s in snapshots:
            # 建立 name -> net_amount(亿) 的映射
            snapshot_data = {item.get("名称"): float(item.get("今日主力净流入-净额", 0) or 0) / 100000000.0 for item in s["data"]}
            for name in top_50_names:
                series_map[name].append(round(snapshot_data.get(name, 0.0), 2))
                
        series = [{"name": name, "data": data} for name, data in series_map.items()]
        
        return BaseResponse(
            success=True,
            message="获取概念板块资金分时流向成功",
            data={
                "times": times,
                "series": series,
                "latest_ranking": latest_ranking
            }
        )
    except Exception as e:
        logger.error(f"获取概念板块资金分时流向失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

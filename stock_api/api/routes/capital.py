"""
资金流向 / 上榜统计 API 路由
"""
from typing import Union
from fastapi import APIRouter, HTTPException, Query, Depends
from models.common import BaseResponse
from services.listed_stat_service import get_listed_stat_charts, get_listed_stat_list
from api.dependencies import require_vip
import logging

import time

logger = logging.getLogger(__name__)

router = APIRouter()

# 概念板块分时流向内存缓存: target_date -> {"expire_at": float, "data": dict, "last_good": dict}
_sector_flow_cache = {}


@router.get("/listed-stat-charts")
async def listed_stat_charts(
    date: str = Query(..., description="基准日期 (YYYY-MM-DD)"),
    days: int = Query(5, description="统计周期: 5, 10, 30"),
    force_refresh: bool = Query(False, description="是否强制刷新"),
    effective_vip: int = Depends(require_vip(1)),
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
    effective_vip: int = Depends(require_vip(1)),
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
    effective_vip: int = Depends(require_vip(2)),
):
    """获取概念板块资金分时流向及最新排行 (Top 50)"""
    try:
        from datetime import datetime
        from stock_ai_system.db_manager_async import get_async_db
        
        target_date = date if date else datetime.now().strftime("%Y-%m-%d")
        now_ts = time.monotonic()

        cache_entry = _sector_flow_cache.get(target_date)
        if cache_entry and now_ts < cache_entry.get("expire_at", 0):
            return BaseResponse(
                success=True,
                message="获取概念板块资金分时流向成功(缓存)",
                data=cache_entry["data"]
            )

        db = get_async_db()
        try:
            snapshots = await db.get_sector_fund_flow_timeseries(target_date)
        except Exception as q_err:
            logger.error(f"查询概念板块资金时序异常: {q_err}")
            snapshots = []
        
        # 过滤掉非交易时间的数据 (只保留 09:30 - 11:30 和 13:00 - 15:00)
        filtered_snapshots = []
        if snapshots:
            for s in snapshots:
                t = s.get("time", "")
                if t < "09:30" or t > "15:00" or ("11:30" < t < "13:00"):
                    continue
                filtered_snapshots.append(s)
        snapshots = filtered_snapshots

        if not snapshots:
            # 容灾兜底：若 DB 瞬时空查或异常，但内存中持有该日期的有效快照，则降级返回上一次有效数据
            if cache_entry and cache_entry.get("last_good") and cache_entry["last_good"].get("times"):
                logger.warning(f"[容灾兜底] 概念板块分时数据查询为空或异常，启用上一次有效快照兜底: date={target_date}")
                cache_entry["expire_at"] = now_ts + 15.0  # 短期保护，避免高频穿透 DB
                return BaseResponse(
                    success=True,
                    message="获取概念板块资金分时流向成功(兜底)",
                    data=cache_entry["last_good"]
                )
            return BaseResponse(
                success=True,
                message="暂无当天资金分时数据",
                data={"times": [], "series": [], "latest_ranking": []}
            )

        # 提取最新一个快照
        latest_snapshot = snapshots[-1]["data"]
        
        # 按照“mainNetFlow”降序排序（正数在头部，负数在尾部）
        sorted_latest = sorted(
            latest_snapshot, 
            key=lambda x: float(x.get("mainNetFlow", 0) or 0), 
            reverse=True
        )
        
        # 同时提取主力净流入前 35 名（头部）与 主力净流出前 35 名（尾部）
        top_inflow = sorted_latest[:35]
        top_outflow = sorted_latest[-35:] if len(sorted_latest) > 35 else []
        
        # 合并去重并保持排序
        combined_dict = {}
        for item in top_inflow + top_outflow:
            name = item.get("sectorName")
            if name and name not in combined_dict:
                combined_dict[name] = item
                
        selected_items = list(combined_dict.values())
        selected_items.sort(
            key=lambda x: float(x.get("mainNetFlow", 0) or 0), 
            reverse=True
        )
        selected_names = [item.get("sectorName") for item in selected_items]
        
        # 组装 latest_ranking (直接使用已是亿元的 mainNetFlow)
        latest_ranking = []
        for item in selected_items:
            latest_ranking.append({
                "sector_name": item.get("sectorName", ""),
                "sector_code": item.get("sectorCode", ""),
                "change_pct": float(item.get("changePct", 0) or 0),
                "net_amount": round(float(item.get("mainNetFlow", 0) or 0), 2),
                "main_buy": 0,
                "turnover": 0, 
                "leader_stock": item.get("leaderStock", "")
            })
            
        # 组装 ECharts Series 时序数据
        times = [s["time"] for s in snapshots]
        series_map = {name: [] for name in selected_names}
        
        for s in snapshots:
            # 建立 name -> net_amount(亿) 的映射
            snapshot_data = {item.get("sectorName"): float(item.get("mainNetFlow", 0) or 0) for item in s["data"]}
            for name in selected_names:
                series_map[name].append(round(snapshot_data.get(name, 0.0), 2))
                
        series = [{"name": name, "data": data} for name, data in series_map.items()]
        
        resp_data = {
            "times": times,
            "series": series,
            "latest_ranking": latest_ranking
        }

        # 存入 30 秒滑动 TTL 内存缓存，并保存为 last_good 兜底快照
        _sector_flow_cache[target_date] = {
            "expire_at": now_ts + 30.0,
            "data": resp_data,
            "last_good": resp_data
        }

        return BaseResponse(
            success=True,
            message="获取概念板块资金分时流向成功",
            data=resp_data
        )
    except Exception as e:
        logger.error(f"获取概念板块资金分时流向失败: {e}", exc_info=True)
        # 异常兜底保护
        cache_entry = _sector_flow_cache.get(target_date) if 'target_date' in locals() else None
        if cache_entry and cache_entry.get("last_good") and cache_entry["last_good"].get("times"):
            logger.warning(f"[异常降级] 概念板块分时流向接口异常，降级返回历史快照: {e}")
            return BaseResponse(
                success=True,
                message="获取概念板块资金分时流向成功(异常降级)",
                data=cache_entry["last_good"]
            )
        raise HTTPException(status_code=500, detail=str(e))

"""
龙虎榜 API 路由
"""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from pydantic import Field
from models.common import BaseResponse
from services.lhb_detail_service import get_lhb_data
from models.lhb_detail import LHBRawData, LHBListItem

router = APIRouter()

class LhbResponse(BaseResponse):
    code: int = Field(200, description="业务状态码")


@router.get("/stats", response_model=LhbResponse)
async def get_lhb_stats(
    date: Optional[str] = Query(None, description="查询日期 (YYYY-MM-DD)")
):
    """获取龙虎榜统计数据"""
    try:
        # 如果未传入日期，默认使用今天日期
        if not date:
            from datetime import datetime
            date = datetime.now().strftime("%Y-%m-%d")
        
        # 将 YYYY-MM-DD 格式转换为 YYYYMMDD
        date_clean = date.replace("-", "").replace("/", "").strip()
        
        # 获取龙虎榜数据
        lhb_data = await get_lhb_data(start_date=date_clean)

        if not isinstance(lhb_data, list) or not lhb_data:
            return LhbResponse(
                success=True,
                message="暂无龙虎榜统计数据",
                data={
                    "totalRecords": 0,
                    "totalNetBuy": "0.00亿元",
                    "avgNetBuy": "0.00亿元",
                    "maxNetBuy": "0.00亿元",
                    "minNetBuy": "0.00亿元"
                }
            )
            
        # 统计各项净买额数据
        net_buys = []
        for item in lhb_data:
            if not isinstance(item, dict):
                continue
            net_buy = item.get("龙虎榜净买额")
            if net_buy is not None:
                net_buys.append(net_buy)
        
        total_records = len(lhb_data)
        total_net_buy = sum(net_buys) if net_buys else 0
        avg_net_buy = total_net_buy / len(net_buys) if net_buys else 0
        max_net_buy = max(net_buys) if net_buys else 0
        min_net_buy = min(net_buys) if net_buys else 0
        
        # 格式化前端需要的字段格式
        response_data = {
            "totalRecords": total_records,
            "totalNetBuy": f"{total_net_buy / 1e8:.2f}亿元",
            "avgNetBuy": f"{avg_net_buy / 1e8:.2f}亿元",
            "maxNetBuy": f"{max_net_buy / 1e8:.2f}亿元",
            "minNetBuy": f"{min_net_buy / 1e8:.2f}亿元"
        }
        
        return LhbResponse(
            success=True,
            message="获取龙虎榜统计数据成功",
            data=response_data
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取龙虎榜统计数据失败: {str(e)}")


@router.get("/list", response_model=LhbResponse)
async def get_lhb_list(
    date: Optional[str] = Query(None, description="查询日期 (YYYY-MM-DD)"),
    page: int = Query(1, description="当前页码", ge=1),
    pageSize: int = Query(10, description="每页大小", ge=1),
    force_refresh: bool = Query(False, description="是否强制刷新数据")
):
    """获取龙虎榜列表数据"""
    try:
        # 如果未传入日期，默认使用今天日期
        if not date:
            from datetime import datetime
            date = datetime.now().strftime("%Y-%m-%d")
            
        # 将 YYYY-MM-DD 格式转换为 YYYYMMDD
        date_clean = date.replace("-", "").replace("/", "").strip()
        
        # 获取龙虎榜数据
        lhb_data = await get_lhb_data(start_date=date_clean, force_refresh=force_refresh)

        if not isinstance(lhb_data, list) or not lhb_data:
            return LhbResponse(
                success=True,
                message="暂无龙虎榜列表数据",
                data={
                    "total": 0,
                    "items": []
                }
            )
            
        items = []
        for idx, item in enumerate(lhb_data):
            if not isinstance(item, dict):
                continue

            try:
                raw_data = LHBRawData(**item)
                list_item = LHBListItem.from_raw(idx + 1, raw_data)
                items.append(list_item.model_dump())
            except Exception as e:
                continue
            
        # 执行分页逻辑
        start_idx = (page - 1) * pageSize
        end_idx = start_idx + pageSize
        paginated_items = items[start_idx:end_idx]
        total_count = len(items)
        
        response_data = {
            "total": total_count,
            "items": paginated_items
        }
        
        return LhbResponse(
            success=True,
            message="获取龙虎榜列表数据成功",
            data=response_data
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取龙虎榜列表数据失败: {str(e)}")

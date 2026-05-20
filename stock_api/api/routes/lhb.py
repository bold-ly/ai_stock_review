"""
龙虎榜 API 路由
"""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from pydantic import Field
from models.common import BaseResponse
from services.lhb_detail_service import get_lhb_data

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
        lhb_data = get_lhb_data(start_date=date_clean)
        
        if not lhb_data:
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
        net_buys = [item.get("龙虎榜净买额") for item in lhb_data if item.get("龙虎榜净买额") is not None]
        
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
    pageSize: int = Query(10, description="每页大小", ge=1)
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
        lhb_data = get_lhb_data(start_date=date_clean)
        
        if not lhb_data:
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
            # 将 "解读" 字段解析为 logicTag 和 logicDesc
            analysis = item.get("解读") or ""
            if "，" in analysis:
                parts = analysis.split("，", 1)
                logic_tag = parts[0]
                logic_desc = parts[1]
            else:
                # 回退策略
                if "买入" in analysis:
                    logic_tag = "席位买入"
                elif "卖出" in analysis:
                    logic_tag = "席位卖出"
                else:
                    logic_tag = "龙虎榜"
                logic_desc = analysis
                
            # 从 "上榜原因" 粗略估算连板板数
            reason = item.get("上榜原因") or ""
            if "三个交易日" in reason or "3个交易日" in reason:
                continuous_boards = "3板"
            elif "两个交易日" in reason or "2个交易日" in reason:
                continuous_boards = "2板"
            elif "涨停" in reason:
                continuous_boards = "1板"
            else:
                continuous_boards = "1板" # 默认情况
                
            # 净买额转换单位为亿元（保留两位小数）
            net_buy = item.get("龙虎榜净买额")
            buy_amount_str = f"{net_buy / 1e8:.2f}" if net_buy is not None else "0.00"
            
            # 格式化换手率
            turnover_rate = item.get("换手率")
            turnover_rate_str = f"{turnover_rate:.2f}%" if turnover_rate is not None else "-"
            
            # 格式化流通市值（流通值）
            circ_val = item.get("流通市值")
            circ_val_str = f"{circ_val / 1e8:.1f}亿" if circ_val is not None else "-"
            
            # 格式化涨跌幅
            change_pct = item.get("涨跌幅")
            if change_pct is not None:
                change_pct_str = f"+{change_pct:.2f}%" if change_pct >= 0 else f"{change_pct:.2f}%"
            else:
                change_pct_str = "-"
                
            items.append({
                "id": item.get("序号") or (idx + 1),
                "stockName": item.get("名称") or "",
                "stockCode": item.get("代码") or "",
                "logicTag": logic_tag,
                "logicDesc": logic_desc,
                "price": f"{item.get('收盘价') or 0:.2f}",
                "changePercent": change_pct_str,
                "buyAmount": buy_amount_str,
                "continuousBoards": continuous_boards,
                "openBoards": "-",
                "boardTime": "-",
                "turnoverRate": turnover_rate_str,
                "circulatingValue": circ_val_str
            })
            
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

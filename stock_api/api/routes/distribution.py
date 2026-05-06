"""
市场涨跌分布API路由
"""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from models.common import BaseResponse
from models.distribution import MarketDistribution
from services.distribution_service import DistributionService

router = APIRouter()
distribution_service = DistributionService()


@router.get("/", response_model=BaseResponse)
async def get_distribution_info():
    """获取市场涨跌分布API信息"""
    return BaseResponse(
        success=True,
        message="市场涨跌分布API",
        data={
            "description": "提供市场涨跌分布数据获取功能",
            "status": "已实现",
            "endpoints": [
                "GET /market - 获取市场涨跌分布数据",
                "GET /from-db - 从数据库获取历史分布数据"
            ],
            "features": [
                "全市场A股实时逐股行情",
                "包含沪市A股、深市A股、创业板、科创板",
                "自动剔除停牌、退市、当日上市新股",
                "详细涨跌区间分布统计"
            ]
        }
    )


@router.get("/market", response_model=BaseResponse)
async def get_market_distribution(
    retry_count: int = Query(3, description="重试次数", ge=1, le=5),
    force_refresh: bool = Query(False, description="是否强制刷新数据")
):
    """获取市场涨跌分布数据"""
    try:
        data = distribution_service.get_market_distribution(
            retry_count=retry_count,
            force_refresh=force_refresh
        )
        
        if not data:
            raise HTTPException(status_code=500, detail="获取市场涨跌分布数据失败")
        
        # 构造响应数据
        distribution_data = MarketDistribution(
            limit_down=data.get('limit_down', 0),
            down_5_to_limit=data.get('down_5_to_limit', 0),
            down_1_to_5=data.get('down_1_to_5', 0),
            down_0_to_1=data.get('down_0_to_1', 0),
            flat=data.get('flat', 0),
            up_0_to_1=data.get('up_0_to_1', 0),
            up_1_to_5=data.get('up_1_to_5', 0),
            up_5_to_limit=data.get('up_5_to_limit', 0),
            limit_up=data.get('limit_up', 0),
            total_up=data.get('total_up', 0),
            total_down=data.get('total_down', 0),
            total_flat=data.get('total_flat', 0),
            up_ratio=data.get('up_ratio', 0),
            down_ratio=data.get('down_ratio', 0),
            flat_ratio=data.get('flat_ratio', 0),
            total_stocks=data.get('total_stocks', 0),
            data_source=data.get('data_source', ''),
            date=data.get('date', '')
        )
        
        return BaseResponse(
            success=True,
            message="获取市场涨跌分布数据成功",
            data=distribution_data.dict()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取市场涨跌分布数据失败: {str(e)}")


@router.get("/from-db", response_model=BaseResponse)
async def get_distribution_from_db():
    """从数据库获取历史分布数据"""
    try:
        data = distribution_service.get_distribution_from_db()
        
        if not data:
            raise HTTPException(status_code=404, detail="数据库中未找到历史分布数据")
        
        # 构造响应数据
        distribution_data = MarketDistribution(
            limit_down=data.get('limit_down', 0),
            down_5_to_limit=data.get('down_5_to_limit', 0),
            down_1_to_5=data.get('down_1_to_5', 0),
            down_0_to_1=data.get('down_0_to_1', 0),
            flat=data.get('flat', 0),
            up_0_to_1=data.get('up_0_to_1', 0),
            up_1_to_5=data.get('up_1_to_5', 0),
            up_5_to_limit=data.get('up_5_to_limit', 0),
            limit_up=data.get('limit_up', 0),
            total_up=data.get('total_up', 0),
            total_down=data.get('total_down', 0),
            total_flat=data.get('total_flat', 0),
            up_ratio=data.get('up_ratio', 0),
            down_ratio=data.get('down_ratio', 0),
            flat_ratio=data.get('flat_ratio', 0),
            total_stocks=data.get('total_stocks', 0),
            data_source=data.get('data_source', ''),
            date=data.get('date', '')
        )
        
        return BaseResponse(
            success=True,
            message="从数据库获取历史分布数据成功",
            data=distribution_data.dict()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"从数据库获取分布数据失败: {str(e)}")
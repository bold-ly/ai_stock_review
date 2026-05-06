"""
分时数据API路由
"""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional, List
from datetime import date, datetime

from models.intraday import (
    IntradayRequest, IntradayDataResponse, 
    BatchIntradayRequest, BatchIntradayResponse
)
from models.common import BaseResponse, ErrorResponse
from services.intraday_service import IntradayService

router = APIRouter()
intraday_service = IntradayService()


@router.get("/", response_model=BaseResponse)
async def get_intraday_info():
    """获取分时数据API信息"""
    return BaseResponse(
        success=True,
        message="分时数据API",
        data={
            "description": "提供股票指数分时数据获取功能",
            "endpoints": [
                "GET /single - 获取单个指数分时数据",
                "POST /single - 获取单个指数分时数据（POST方式）",
                "GET /fallback - 获取分时数据（带回溯）",
                "POST /batch - 批量获取多个指数分时数据",
                "GET /default - 获取默认指数分时数据"
            ]
        }
    )


@router.get("/single", response_model=IntradayDataResponse)
async def get_single_intraday_data(
    em_code: str = Query(..., description="东方财富指数代码"),
    name: str = Query(..., description="指数名称"),
    target_date: Optional[str] = Query(None, description="目标日期 YYYY-MM-DD"),
    retry_count: int = Query(3, description="重试次数", ge=1, le=10)
):
    """获取单个指数的分时数据（GET方式）"""
    try:
        # 解析日期
        parsed_date = None
        if target_date:
            try:
                parsed_date = datetime.strptime(target_date, "%Y-%m-%d").date()
            except ValueError:
                raise HTTPException(status_code=400, detail="日期格式错误，请使用 YYYY-MM-DD 格式")
        
        result = intraday_service.get_single_intraday_data(
            em_code=em_code,
            name=name,
            target_date=parsed_date,
            retry_count=retry_count
        )
        
        return IntradayDataResponse(**result)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取分时数据失败: {str(e)}")


@router.post("/single", response_model=IntradayDataResponse)
async def post_single_intraday_data(request: IntradayRequest):
    """获取单个指数的分时数据（POST方式）"""
    try:
        result = intraday_service.get_single_intraday_data(
            em_code=request.em_code,
            name=request.name,
            target_date=request.target_date,
            retry_count=3
        )
        
        return IntradayDataResponse(**result)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取分时数据失败: {str(e)}")


@router.get("/fallback", response_model=IntradayDataResponse)
async def get_intraday_data_with_fallback(
    em_code: str = Query(..., description="东方财富指数代码"),
    name: str = Query(..., description="指数名称"),
    max_days_back: int = Query(10, description="最大回溯天数", ge=1, le=30)
):
    """获取分时数据（带回溯功能）"""
    try:
        result = intraday_service.get_intraday_data_with_fallback_service(
            em_code=em_code,
            name=name,
            max_days_back=max_days_back
        )
        
        return IntradayDataResponse(**result)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取分时数据失败: {str(e)}")


@router.post("/batch", response_model=BatchIntradayResponse)
async def get_batch_intraday_data(request: BatchIntradayRequest):
    """批量获取多个指数的分时数据"""
    try:
        if not request.indices:
            raise HTTPException(status_code=400, detail="指数列表不能为空")
        
        # 验证指数列表格式
        for i, index_info in enumerate(request.indices):
            if not isinstance(index_info, dict):
                raise HTTPException(status_code=400, detail=f"第 {i+1} 个指数配置格式错误")
            if "em_code" not in index_info or "name" not in index_info:
                raise HTTPException(status_code=400, detail=f"第 {i+1} 个指数配置缺少必要字段 em_code 或 name")
        
        result = intraday_service.get_batch_intraday_data(
            indices=request.indices,
            target_date=request.target_date,
            max_days_back=request.max_days_back
        )
        
        return BatchIntradayResponse(**result)
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"批量获取分时数据失败: {str(e)}")


@router.get("/default", response_model=BatchIntradayResponse)
async def get_default_intraday_data(
    max_days_back: int = Query(10, description="最大回溯天数", ge=1, le=30)
):
    """获取默认指数的分时数据"""
    try:
        # 默认指数配置
        default_indices = [
            {"em_code": "000001", "name": "上证指数"},
            {"em_code": "399001", "name": "深证成指"},
            {"em_code": "399006", "name": "创业板指"},
            {"em_code": "000300", "name": "沪深300"},
        ]
        
        result = intraday_service.get_batch_intraday_data(
            indices=default_indices,
            target_date=None,
            max_days_back=max_days_back
        )
        
        return BatchIntradayResponse(**result)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取默认指数分时数据失败: {str(e)}")
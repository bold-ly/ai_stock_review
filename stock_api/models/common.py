"""
通用响应模型
"""
from pydantic import BaseModel, Field
from typing import Optional, Any


class BaseResponse(BaseModel):
    """基础响应模型"""
    success: bool = Field(..., description="是否成功")
    message: str = Field(..., description="响应消息")
    data: Optional[Any] = Field(None, description="响应数据")
    errorCode: Optional[str] = Field(None, description="错误码: NON_TRADING_TIME / NO_DATA / INTERNAL_ERROR")


class ErrorResponse(BaseModel):
    """错误响应模型"""
    success: bool = Field(False, description="是否成功")
    message: str = Field(..., description="错误消息")
    error_code: Optional[str] = Field(None, description="错误代码")
    error_detail: Optional[str] = Field(None, description="错误详情")
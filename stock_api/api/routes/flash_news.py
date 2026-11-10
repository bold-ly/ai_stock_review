"""
快讯要闻只读接口。抓取不走这里，由调度器写入后再读库。
"""
from fastapi import APIRouter, HTTPException
import logging

from models.common import BaseResponse
from services.flash_news_service import flash_news_service

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/board", response_model=BaseResponse)
async def get_flash_news_board():
    """六列看板快照，空库也返回固定六列"""
    try:
        data = await flash_news_service.get_board()
        return BaseResponse(success=True, message="获取快讯要闻成功", data=data)
    except Exception as e:
        logger.error(f"获取快讯要闻失败: {e}")
        raise HTTPException(status_code=500, detail="获取快讯要闻失败")

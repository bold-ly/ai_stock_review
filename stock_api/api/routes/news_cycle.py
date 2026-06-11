from typing import Optional
from fastapi import APIRouter
from models.common import BaseResponse
from services.news_cycle_service import classify, get_stock_of_board

router = APIRouter()

@router.get("/list")
async def get_news_cycle_list(date: Optional[str] = None):
    from stock_ai_system.db_manager_async import get_async_db
    from datetime import datetime
    import asyncio
    
    if date:
        try:
            trade_date = datetime.strptime(date, '%Y-%m-%d').date()
        except Exception:
            trade_date = datetime.now().date()
    else:
        trade_date = datetime.now().date()
        
    db = get_async_db()
    
    # 1. 直接从数据库读取今日缓存（毫秒级响应）
    classified_data = await db.get_news_cycle_data(trade_date)
    
    # 2. 如果今天没有缓存，尝试找昨天的数据或者触发后台任务
    if not classified_data:
        # 查找昨天的数据作为 fallback
        from datetime import timedelta
        yesterday_data = await db.get_news_cycle_data(trade_date - timedelta(days=1))
        
        # 同时触发一次后台异步抓取，不阻塞当前请求
        async def _background_fetch():
            data = await classify()
            if data:
                await db.save_news_cycle_data(trade_date, data)
                
        asyncio.create_task(_background_fetch())
        
        if yesterday_data:
            classified_data = yesterday_data
        else:
            return BaseResponse(
                success=True, 
                data=[], 
                message="系统刚刚启动，数据正在后台初始化计算中，请 1 分钟后刷新..."
            )
            
    res_data = []
    _id = 1
    
    for board_name, news_list in classified_data.items():
        if not news_list:
            continue
            
        res_data.append({
            "id": str(_id),
            "title": board_name,
            "tags": [{"label": f"{len(news_list)}条新闻", "type": "warning"}], 
            "reason": "板块近期存在异动或消息",
            "newsList": news_list
        })
        _id += 1
        
    return BaseResponse(success=True, data=res_data, message="success")

@router.get("/stocks")
def get_board_stocks(board_name: str):
    stocks = get_stock_of_board(board_name)
    return BaseResponse(success=True, data=stocks, message="success")

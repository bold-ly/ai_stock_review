from fastapi import APIRouter
from models.common import BaseResponse
from services.news_cycle_service import classify, get_stock_of_board

router = APIRouter()

@router.get("/list")
async def get_news_cycle_list():
    classified_data = await classify()
    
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

"""
新闻情绪分析API路由
"""
from fastapi import APIRouter, HTTPException, Query, BackgroundTasks, Depends
from typing import Optional
from datetime import datetime
from models.common import BaseResponse
from services.news_service import NewsService
from api.routes.auth import _get_current_user
from api.dependencies import require_vip


router = APIRouter(dependencies=[Depends(_get_current_user)])
news_service = NewsService()


@router.get("/", response_model=BaseResponse)
async def get_news_info():
    """获取新闻API信息"""
    return BaseResponse(
        success=True,
        message="新闻情绪分析API",
        data={
            "description": "提供财经新闻获取与情绪分析功能",
            "status": "已实现",
            "endpoints": [
                "GET /overview - 获取新闻概览（情绪统计+热词+趋势+消极TOP）",
                "GET /list - 获取新闻列表（带情绪标签）",
                "GET /intel/potential - 获取新闻情报站潜伏新闻",
                "GET /intel/limit-stocks - 获取新闻情报站每日新闻涨停个股",
                "GET /keywords - 获取热词云图数据",
                "GET /trend - 获取近7天情绪趋势",
                "GET /top-negative - 获取消极情绪TOP新闻",
                "GET /ai-overview - 获取 AI 深度分析聚合数据",
                "GET /ai-keywords-refine - 词云情感 AI 重判"
            ],
        },
    )

@router.get("/ai-keywords-refine", response_model=BaseResponse, dependencies=[Depends(require_vip(2))])
async def get_ai_keywords_refine(
    trade_date: Optional[str] = Query(None, description="查询日期 (YYYY-MM-DD)，不指定则使用今日数据"),
    current_user: dict = Depends(_get_current_user)
):
    """词云情感 AI 重判"""
    # 1. 权限与额度校验
    if not current_user.get("is_admin", False):
        import datetime
        from stock_ai_system.db_manager_async import get_async_db
        db = get_async_db()
        
        today_str = datetime.date.today().isoformat()
        quota_date = current_user.get("ai_quota_date")
        quota_used = current_user.get("ai_quota_used", 0)

        # 跨天重置
        if str(quota_date) != today_str:
            quota_used = 0
            quota_date = today_str
            
        if quota_used >= 10:
            raise HTTPException(status_code=403, detail="您今日的 AI 词云重判额度已耗尽 (10/10)，请明日再试。")
            
        # 额度内，进行扣减
        quota_used += 1
        await db.update_user(current_user["username"], {
            "ai_quota_used": quota_used,
            "ai_quota_date": quota_date
        })

    # 2. 执行大模型任务
    try:
        operator = current_user.get("username") if current_user else "system"
        data = await news_service.refine_keywords_sentiment_by_ai(trade_date=trade_date, operator=operator)
        if not data:
            return BaseResponse(success=False, message="AI 重判失败或暂无数据")
            
        return BaseResponse(
            success=True,
            message="AI 词云分析完成",
            data=data
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))



@router.get("/overview", response_model=BaseResponse)
async def get_news_overview(
    retry_count: int = Query(3, description="重试次数", ge=1, le=5),
    trade_date: Optional[str] = Query(None, description="查询日期 (YYYY-MM-DD)，不指定则使用今日数据"),
    background_tasks: BackgroundTasks = None,
):
    """获取新闻概览数据（返回缓存，后台异步刷新数据库）"""
    try:
        # 新闻概览（缓存命中时轻量，冷启动时 ~50 次 API 调用），await service directly（service is now async）
        data = await news_service.get_news_overview(
            retry_count=retry_count,
            trade_date=trade_date,
        )

        if not data:
            return BaseResponse(
                success=True,
                message=f"{trade_date or '今日'} 无新闻数据",
                data=None
            )

        # 今日数据返回的是缓存 → 后台异步拉取新数据更新缓存
        if data.get("from_cache") and background_tasks and not trade_date:
            background_tasks.add_task(news_service._do_news_refresh, retry_count)

        # 转为驼峰格式给前端
        response_data = {
            "totalCount": data["total_count"],
            "positiveCount": data["positive_count"],
            "neutralCount": data["neutral_count"],
            "negativeCount": data["negative_count"],
            "positivePct": data["positive_pct"],
            "neutralPct": data["neutral_pct"],
            "negativePct": data["negative_pct"],
            "keywords": data["keywords"],
            "topNegative": [
                {
                    "title": n.get("title", ""),
                    "content": n.get("content", ""),
                    "source": n.get("source", ""),
                    "publishTime": n.get("publish_time", ""),
                    "url": n.get("url", ""),
                    "sentiment": n.get("sentiment", "neutral"),
                    "sentimentScore": n.get("sentiment_score", 0.0),
                }
                for n in data.get("top_negative", [])
            ],
            "trend": [
                {
                    "date": t.get("date", ""),
                    "positiveCount": t.get("positive_count", 0),
                    "neutralCount": t.get("neutral_count", 0),
                    "negativeCount": t.get("negative_count", 0),
                    "totalCount": t.get("total_count", 0),
                    "avgSentimentScore": t.get("avg_sentiment_score", 0.0),
                }
                for t in data.get("trend", [])
            ],
            "updateTime": data.get("update_time", ""),
        }

        return BaseResponse(
            success=True,
            message="获取新闻概览数据成功",
            data=response_data,
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取新闻概览数据失败: {str(e)}")


@router.get("/list", response_model=BaseResponse)
async def get_news_list(
    retry_count: int = Query(3, description="重试次数", ge=1, le=5),
    sentiment: Optional[str] = Query(None, description="情绪过滤: positive/neutral/negative"),
    trade_date: Optional[str] = Query(None, description="查询日期 (YYYY-MM-DD)，不指定则使用今日数据"),
    keyword: Optional[str] = Query(None, description="关键词过滤"),
):
    """获取新闻列表"""
    try:
        news_list = await news_service.get_news_list(
            retry_count=retry_count,
            sentiment=sentiment,
            trade_date=trade_date,
            keyword=keyword,
        )

        if not news_list:
            return BaseResponse(
                success=True,
                message="暂无新闻数据",
                data=[],
            )

        response_data = [
            {
                "title": n.get("title", ""),
                "content": n.get("content", ""),
                "source": n.get("source", ""),
                "publishTime": n.get("publish_time", ""),
                "url": n.get("url", ""),
                "sentiment": n.get("sentiment", "neutral"),
                "sentimentScore": n.get("sentiment_score", 0.0),
            }
            for n in news_list
        ]

        return BaseResponse(
            success=True,
            message=f"获取新闻列表成功，共 {len(response_data)} 条",
            data=response_data,
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取新闻列表失败: {str(e)}")


@router.get("/intel/potential", response_model=BaseResponse, dependencies=[Depends(require_vip(1))])
async def get_potential_news(
    trade_date: Optional[str] = Query(None, description="查询日期 (YYYY-MM-DD)，不指定则使用今日数据"),
    limit: int = Query(2, description="返回新闻卡片数量", ge=1, le=10),
    stocks_per_news: int = Query(3, description="每条新闻关联股票数量", ge=0, le=10),
):
    """获取新闻情报站顶部潜伏新闻数据"""
    try:
        data = await news_service.get_potential_news(
            trade_date=trade_date,
            limit=limit,
            stocks_per_news=stocks_per_news,
        )
        return BaseResponse(
            success=True,
            message=f"获取潜伏新闻成功，共 {len(data)} 条",
            data=data,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取潜伏新闻失败: {str(e)}")


@router.get("/intel/limit-stocks", response_model=BaseResponse, dependencies=[Depends(require_vip(1))])
async def get_news_limit_stocks(
    trade_date: Optional[str] = Query(None, description="查询日期 (YYYY-MM-DD)，不指定则使用今日数据"),
    group_limit: int = Query(8, description="返回分组数量", ge=1, le=20),
    stock_limit: int = Query(50, description="参与聚合的涨停股票数量", ge=1, le=100),
    refresh: bool = Query(False, description="是否强制重新获取完整涨停池数据"),
):
    """获取新闻情报站每日新闻涨停个股数据"""
    try:
        data = await news_service.get_news_limit_stocks(
            trade_date=trade_date,
            group_limit=group_limit,
            stock_limit=stock_limit,
            refresh=refresh,
        )
        return BaseResponse(
            success=True,
            message=f"获取每日新闻涨停个股成功，共 {data.get('totalCount', 0)} 只",
            data=data,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取每日新闻涨停个股失败: {str(e)}")


@router.get("/keywords", response_model=BaseResponse)
async def get_news_keywords(
    trade_date: Optional[str] = Query(None, description="查询日期 (YYYY-MM-DD)"),
    retry_count: int = Query(3, description="重试次数", ge=1, le=5),
    top_n: int = Query(150, description="返回热词数量", ge=10, le=500),
):
    """获取热词云图数据"""
    try:
        data = await news_service.get_news_overview(trade_date=trade_date, retry_count=retry_count)

        if not data:
            return BaseResponse(
                success=True,
                message="获取热词数据成功，但该日期无数据",
                data=[]
            )

        keywords = data.get("keywords", [])[:top_n]

        return BaseResponse(
            success=True,
            message="获取热词数据成功",
            data=keywords,
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取热词数据失败: {str(e)}")


@router.get("/trend", response_model=BaseResponse)
async def get_news_trend():
    """获取近7天情绪趋势"""
    try:
        data = await news_service.get_news_overview()

        if not data:
            raise HTTPException(status_code=500, detail="获取情绪趋势失败")

        trend = [
            {
                "date": t.get("date", ""),
                "positiveCount": t.get("positive_count", 0),
                "neutralCount": t.get("neutral_count", 0),
                "negativeCount": t.get("negative_count", 0),
                "totalCount": t.get("total_count", 0),
                "avgSentimentScore": t.get("avg_sentiment_score", 0.0),
            }
            for t in data.get("trend", [])
        ]

        return BaseResponse(
            success=True,
            message="获取情绪趋势成功",
            data=trend,
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取情绪趋势失败: {str(e)}")


@router.get("/top-negative", response_model=BaseResponse)
async def get_top_negative_news(
    retry_count: int = Query(3, description="重试次数", ge=1, le=5),
    limit: int = Query(10, description="返回数量", ge=1, le=50),
):
    """获取消极情绪TOP新闻"""
    try:
        data = await news_service.get_news_overview(retry_count=retry_count)

        if not data:
            raise HTTPException(status_code=500, detail="获取消极新闻失败")

        top_negative = data.get("top_negative", [])[:limit]
        response_data = [
            {
                "title": n.get("title", ""),
                "content": n.get("content", ""),
                "source": n.get("source", ""),
                "publishTime": n.get("publish_time", ""),
                "url": n.get("url", ""),
                "sentiment": n.get("sentiment", "negative"),
                "sentimentScore": n.get("sentiment_score", 0.0),
            }
            for n in top_negative
        ]

        return BaseResponse(
            success=True,
            message="获取消极TOP新闻成功",
            data=response_data,
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取消极TOP新闻失败: {str(e)}")


@router.get("/ai-overview", response_model=BaseResponse, dependencies=[Depends(require_vip(2))])
async def get_ai_overview(
    retry_count: int = Query(3, description="重试次数", ge=1, le=5),
    trade_date: Optional[str] = Query(None, description="查询日期 (YYYY-MM-DD)，不指定则使用今日数据"),
    current_user: dict = Depends(_get_current_user)
):
    """获取AI新闻分析聚合数据（市场特征+事件链+周期定位+产业趋势）"""
    try:
        data = await news_service.get_ai_overview(retry_count=retry_count, trade_date=trade_date)

        if not data:
            raise HTTPException(status_code=500, detail="获取AI分析数据失败")

        return BaseResponse(
            success=True,
            message="获取AI分析数据成功",
            data=data,
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取AI分析数据失败: {str(e)}")


@router.post("/ai-overview/generate", response_model=BaseResponse, dependencies=[Depends(require_vip(2))])
async def generate_ai_overview(
    trade_date: Optional[str] = Query(None, description="指定分析日期 (YYYY-MM-DD)，不指定则使用今日数据"),
    current_user: dict = Depends(_get_current_user)
):
    """强制重新调用大模型生成当天的 AI 深度分析报告 (受 VIP2、并发互斥锁与 10 分钟全局业务冷却多重保护)"""
    if trade_date:
        try:
            datetime.strptime(trade_date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="日期格式不正确，应为 YYYY-MM-DD")

    try:
        operator = current_user.get("username") if current_user else "system"
        res = await news_service.safe_generate_daily_ai_report(trade_date=trade_date, operator=operator)
        return BaseResponse(
            success=True,
            message=res.get("message", "ok"),
            data=res,
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"强制生成AI分析数据失败: {str(e)}")


@router.get("/expected-hotspots", response_model=BaseResponse, dependencies=[Depends(require_vip(2))])
async def get_expected_hotspots(
    trade_date: Optional[str] = Query(None, description="查询日期 (YYYY-MM-DD)，不指定则使用今日数据"),
    days_ahead: int = Query(60, description="向前看几天的事件范围", ge=1, le=180),
):
    """
    从当日新闻中提取含明确未来日期的预期热点事件。
    通过正则匹配新闻标题/内容中的 "X月X日" 格式日期，
    结合关键词匹配标注关联题材，并附加热点板块涨跌幅。
    """
    try:
        data = await news_service.get_expected_hotspots(
            trade_date=trade_date,
            days_ahead=days_ahead,
        )
        return BaseResponse(
            success=True,
            message=f"获取预期热点成功，共 {len(data)} 条",
            data=data,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取预期热点失败: {str(e)}")


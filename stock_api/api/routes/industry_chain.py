from fastapi import APIRouter, Depends, Query, HTTPException, Request
from typing import Dict, Any, List

from api.dependencies import get_current_user
from core.cache_utils import SingleflightGroup
from core.limiter import limiter
from services.ai_guard import build_safe_operator, consume_ai_quota, sanitize_prompt_field
from services.industry_chain_service import industry_chain_service
from services.ai_llm_service import ai_llm_service

router = APIRouter()
_research_singleflight = SingleflightGroup()


@router.get("/hot-chains", response_model=List[Dict[str, Any]], summary="获取热门风口产业链列表")
async def get_hot_industry_chains():
    """返回推荐的顶级热门风口产业链列表（带热度标签、分类及简介）"""
    try:
        return industry_chain_service.get_hot_industry_chains()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/board", response_model=Dict[str, Any], summary="获取产业链三段泳道流向看板数据")
async def get_industry_chain_board(
    keyword: str = Query(..., description="搜索关键字，如'光模块'、'存储芯片'、'机器人'")
):
    """
    根据关键字获取产业链清晰的三段泳道数据（上游原材料/设备 ➔ 中游制造 ➔ 下游应用）。
    聚合全A股实时行情、主力净流入额、领涨龙头与涨跌分布。
    """
    try:
        data = await industry_chain_service.get_structured_chain_board(keyword)
        return data
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/ai-briefing", response_model=Dict[str, Any], summary="获取AI产业链战情速览")
@limiter.limit("10/minute")
async def get_industry_chain_ai_briefing(
    request: Request,
    keyword: str = Query(..., min_length=1, max_length=32, description="产业链名称，如'光模块'"),
    current_user: dict = Depends(get_current_user),
):
    """
    基于产业链结构化数据与量化指标，由AI大模型/规则引擎提炼出2~3句极精炼的战情速研判：
    核心催化逻辑、主力资金主攻方向、领涨龙头与风险提示。
    """
    try:
        data = await industry_chain_service.get_chain_ai_briefing(
            sanitize_prompt_field(keyword, max_len=32),
            operator=build_safe_operator(current_user),
            user=current_user,
        )
        return data
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="AI 产业链速览暂不可用") from None


@router.get("/stock-insight", response_model=Dict[str, Any], summary="获取标的级AI投研透视")
@limiter.limit("10/minute")
async def get_industry_chain_stock_insight(
    request: Request,
    code: str = Query(..., min_length=6, max_length=12, description="股票代码，如'600584'"),
    name: str = Query("", max_length=24, description="股票名称"),
    chain: str = Query("", max_length=32, description="所属产业链名称"),
    segment: str = Query("", max_length=32, description="细分环节名称"),
    product_role: str = Query("", max_length=40, description="主营定位/产品角色"),
    current_user: dict = Depends(get_current_user),
):
    """
    通过大模型实时分析该标的在该产业链细分环节中的技术壁垒、业务弹性、主力意图与风险。
    """
    try:
        data = await industry_chain_service.get_stock_chain_insight(
            code=code,
            name=name,
            chain=chain,
            segment=segment,
            product_role=product_role,
            operator=build_safe_operator(current_user),
            user=current_user,
        )
        return data
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="AI 标的透视暂不可用") from None


@router.get("/graph", response_model=Dict[str, Any], summary="获取产业链图谱节点与关系")
async def get_industry_chain_graph(
    keyword: str = Query(..., description="搜索关键字，如'光模块'"),
    depth: int = Query(2, ge=1, le=5, description="向上/下游追踪的层级深度")
):
    """
    根据关键字（行业、产品或公司名称）返回产业链知识图谱的节点(nodes)和连线(links)。
    返回格式适配 ECharts Graph 组件。
    """
    try:
        data = await industry_chain_service.get_graph_data(keyword, depth)
        return data
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/companies", response_model=List[Dict[str, Any]], summary="获取某产品/环节下的相关A股公司")
async def get_companies_by_product(
    product: str = Query(..., description="产品名称，如'空心杯电机'")
):
    """
    输入产业链中的具体产品节点，返回生产该产品的主营 A 股公司列表。
    """
    try:
        data = await industry_chain_service.get_companies_by_product(product)
        return data
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/prices", response_model=Dict[str, Any], summary="获取实时行情")
async def get_chain_prices(codes: str = Query(..., description="逗号分隔的股票代码，如'000001.SZ,600000.SH'")):
    """
    接收股票代码列表，获取实时行情数据（最新价、涨跌幅、成交额等），供前端图谱节点染色。
    """
    try:
        code_list = [c.strip() for c in codes.split(",") if c.strip()]
        data = await industry_chain_service.get_realtime_prices(code_list)
        return data
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/research-report", response_model=Dict[str, Any], summary="生成AI产业链深度研报")
@limiter.limit("6/minute")
async def get_industry_chain_research_report(
    request: Request,
    keyword: str = Query(..., min_length=1, max_length=32, description="产业链核心环节，如'光模块'"),
    current_user: dict = Depends(get_current_user),
):
    """
    先通过图谱查出产业链上下游数据，再组装Prompt发给大模型，返回基于真实图谱数据的深度研报。
    包含价值分布、卡脖子环节、周期位置与风险等。
    """
    try:
        safe_keyword = sanitize_prompt_field(keyword, max_len=32)
        if not safe_keyword:
            raise HTTPException(status_code=400, detail="请输入有效的产业链关键字")
        async def generate():
            cached = ai_llm_service.get_cached_chain_research_report(safe_keyword)
            if cached is not None:
                return cached
            graph_data = await industry_chain_service.get_graph_data(safe_keyword, max_depth=2)
            if not graph_data.get("nodes"):
                return {"error": "未在知识图谱中找到相关节点，无法生成报告"}
            if not ai_llm_service.api_key:
                raise HTTPException(status_code=503, detail="AI 产业链研报暂不可用")
            allowed, _, quota_msg = await consume_ai_quota(current_user)
            if not allowed:
                raise HTTPException(status_code=429, detail=quota_msg)
            return await ai_llm_service.generate_chain_research_report(
                safe_keyword, graph_data, operator=build_safe_operator(current_user),
            )

        return await _research_singleflight.do(safe_keyword.lower(), generate)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="AI 产业链研报暂不可用") from None

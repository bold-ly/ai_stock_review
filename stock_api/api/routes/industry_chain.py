from fastapi import APIRouter, Query, HTTPException
from typing import Dict, Any, List

from services.industry_chain_service import industry_chain_service

router = APIRouter()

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
    接收股票代码列表，调用 AKShare 获取实时行情数据（最新价、涨跌幅等），供前端图谱节点染色。
    """
    try:
        code_list = [c.strip() for c in codes.split(",") if c.strip()]
        data = await industry_chain_service.get_realtime_prices(code_list)
        return data
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

from services.ai_llm_service import ai_llm_service

@router.get("/research-report", response_model=Dict[str, Any], summary="生成AI产业链深度研报")
async def get_industry_chain_research_report(
    keyword: str = Query(..., description="产业链核心环节，如'光模块'")
):
    """
    先通过图谱查出产业链上下游数据，再组装Prompt发给大模型，返回基于真实图谱数据的深度研报。
    包含价值分布、卡脖子环节、周期位置与风险等。
    """
    try:
        # 1. 抓取图谱骨架 (深度为2即可，避免Token超限)
        graph_data = await industry_chain_service.get_graph_data(keyword, max_depth=2)
        if not graph_data.get("nodes"):
            return {"error": "未在知识图谱中找到相关节点，无法生成报告"}
            
        # 2. 调用大模型进行投研分析
        report = await ai_llm_service.generate_chain_research_report(keyword, graph_data)
        return report
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

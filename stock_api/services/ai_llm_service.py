import httpx
import json
import logging
import time
import asyncio
from typing import Dict, Any, Optional
from core.config import settings

logger = logging.getLogger(__name__)


def calculate_mimo_cost(prompt_tokens: int, completion_tokens: int) -> float:
    """
    根据小米 mimo-v2.6-flash 官方标准计算费用 (元)
    计费标准：
    - 输入（Prompt）：1.00 元 / 百万 Tokens (即 0.001 元 / 千 Tokens)
    - 输出（Completion）：2.00 元 / 百万 Tokens (即 0.002 元 / 千 Tokens)
    """
    p = max(0, int(prompt_tokens or 0))
    c = max(0, int(completion_tokens or 0))
    cost = (p * 1.0 + c * 2.0) / 1000000.0
    return round(cost, 6)


class AILLMService:
    """大模型统一服务接口"""
    def __init__(self):
        self.api_key = settings.MIMO_API_KEY
        self.base_url = settings.MIMO_BASE_URL
        self.model = settings.MIMO_MODEL
        
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        # 如果没有 key，仅报错不阻断初始化
        if not self.api_key:
            logger.warning("MIMO_API_KEY 未设置，AI 分析功能将无法正常使用。")

    async def _async_record_usage(
        self,
        call_type: str,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        total_tokens: int = 0,
        duration_ms: int = 0,
        operator: str = "system",
        status: str = "success",
        error_message: Optional[str] = None
    ):
        """异步后台记录 Token 消耗日志，确保主事件循环及用户请求零延迟"""
        try:
            from stock_ai_system.db_manager_async import get_async_db
            db = get_async_db()
            cost = calculate_mimo_cost(prompt_tokens, completion_tokens)
            await db.record_token_usage(
                call_type=call_type,
                model=self.model,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
                cost=cost,
                operator=operator,
                status=status,
                duration_ms=duration_ms,
                error_message=error_message
            )
        except Exception as e:
            logger.warning(f"记录 Token 消耗流水日志失败 (已静默忽略，不影响业务): {e}")
            
    async def analyze_daily_news(self, news_text: str, operator: str = "system") -> Dict[str, Any]:
        """向大模型发送今日新闻摘要并获取深度分析 JSON"""
        if not self.api_key:
            return {}

        prompt = (
            "你是一个资深的A股市场策略分析师。请根据我提供的今日财经新闻列表，深度提炼市场核心事件与投资逻辑。\n"
            "请严格输出为以下 JSON 格式，不要包含任何额外的 Markdown 标记（如 ```json 等）：\n"
            "{\n"
            "  \"market_characteristics\": \"对当日市场核心特征和投资逻辑的综合研判结论（100字以内）\",\n"
            "  \"risk_warning\": \"对当前市场的核心风险提示（50字以内）\",\n"
            "  \"hot_labels\": {\n"
            "    \"industry\": [\"行业1\", \"行业2\"],\n"
            "    \"concept\": [\"概念1\", \"概念2\"],\n"
            "    \"style\": [\"风格1\", \"风格2\"]\n"
            "  },\n"
            "  \"core_events\": [\n"
            "    {\n"
            "      \"title\": \"事件标题\",\n"
            "      \"category\": \"事件分类\",\n"
            "      \"description\": \"详细描述（50字以内）\",\n"
            "      \"related_assets\": [\"关联资产1\"]\n"
            "    }\n"
            "  ],\n"
            "  \"logical_deduction\": {\n"
            "    \"macro\": \"宏观影响（50字以内）\",\n"
            "    \"mid\": \"中观影响（50字以内）\",\n"
            "    \"micro\": \"微观影响（50字以内）\"\n"
            "  },\n"
            "  \"investment_directions\": {\n"
            "    \"positive\": [{\"name\": \"看好方向\", \"reason\": \"理由\"}],\n"
            "    \"negative\": [{\"name\": \"规避方向\", \"reason\": \"理由\"}]\n"
            "  },\n"
            "  \"cycle_position\": {\n"
            "    \"stage\": \"当前阶段(如衰退过渡期)\",\n"
            "    \"sentiment\": \"情绪特征\"\n"
            "  },\n"
            "  \"industry_trends\": [\n"
            "    // 注意：这里必须且仅输出正好6条产业趋势，不可多也不可少\n"
            "    {\n"
            "      \"name\": \"产业名称\",\n"
            "      \"lifecycle\": \"生命周期标识(仅限growth/mature/sentiment)\",\n"
            "      \"lifecycleLabel\": \"生命周期中文(成长期/成熟期/情绪驱动)\",\n"
            "      \"tags\": [\"关联标签1\", \"关联标签2\"],\n"
            "      \"phaseFeature\": \"阶段特征描述(20字以内)\",\n"
            "      \"insight\": \"核心投资洞察(50字以内)\"\n"
            "    }\n"
            "  ]\n"
            "}\n\n"
            f"以下是今日核心新闻摘要：\n{news_text}"
        )

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": prompt}
            ],
            "temperature": 0.3,
            "response_format": {"type": "json_object"}
        }

        start_t = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers=self.headers,
                    json=payload
                )
                response.raise_for_status()
                result = response.json()
                duration_ms = int((time.perf_counter() - start_t) * 1000)

                # 异步记录 Token 用量与折算费用 (非阻塞后台入库)
                usage = result.get("usage") or {}
                prompt_tokens = usage.get("prompt_tokens") or 0
                completion_tokens = usage.get("completion_tokens") or 0
                total_tokens = usage.get("total_tokens") or (prompt_tokens + completion_tokens)
                asyncio.create_task(self._async_record_usage(
                    call_type="daily_news_analysis",
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=total_tokens,
                    duration_ms=duration_ms,
                    operator=operator,
                    status="success"
                ))

                content = result['choices'][0]['message']['content']
                # 尝试清洗 markdown 标记
                content = content.strip()
                if content.startswith("```json"):
                    content = content[7:]
                if content.startswith("```"):
                    content = content[3:]
                if content.endswith("```"):
                    content = content[:-3]
                
                content = content.strip()
                
                try:
                    return json.loads(content)
                except Exception as json_e:
                    logger.error(f"JSON 解析失败，错误: {json_e}")
                    logger.error(f"大模型原始返回结果:\n{content}")
                    # 尝试寻找有效的 json 边界
                    start_idx = content.find('{')
                    end_idx = content.rfind('}')
                    if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
                        try:
                            return json.loads(content[start_idx:end_idx+1])
                        except Exception:
                            pass
                    return {}
                    
        except Exception as e:
            err_msg = f"{e} - 返回详情: {e.response.text}" if hasattr(e, "response") and hasattr(e.response, "text") else str(e)
            logger.error(f"大模型 API 调用失败: {err_msg}")
            duration_ms = int((time.perf_counter() - start_t) * 1000)
            asyncio.create_task(self._async_record_usage(
                call_type="daily_news_analysis",
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
                duration_ms=duration_ms,
                operator=operator,
                status="failed",
                error_message=err_msg[:500]
            ))
            return {}

    async def refine_keywords_sentiment(self, keywords: list, news_text: str, operator: str = "system") -> dict:
        """向大模型发送热词列表和相关新闻，进行精准情感研判"""
        if not self.api_key:
            return {}

        prompt = (
            "你是一个资深的A股市场量化策略分析师。我将提供一组今天市场的高频热词（词云），以及关联的新闻摘要。\n"
            "请结合这些新闻语境，判断这些热词今天真正的情感色彩（比如'降息'通常是积极的，但如果语境是'降息不及预期'则可能是消极的）。\n"
            "请严格返回以下JSON格式（不要输出任何其他多余文本或markdown）：\n"
            "{\n"
            "  \"keyword1\": \"positive\",\n"
            "  \"keyword2\": \"negative\",\n"
            "  \"keyword3\": \"neutral\"\n"
            "}\n"
            "可选的情感色彩必须是：positive, negative, neutral 之一。\n"
            f"需要判断的热词列表：\n{', '.join(keywords)}\n\n"
            f"参考的新闻摘要：\n{news_text}"
        )

        payload = {
            "model": self.model,
            "messages": [{"role": "system", "content": prompt}],
            "temperature": 0.1,
            "response_format": {"type": "json_object"}
        }

        start_t = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=90.0) as client:
                response = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers=self.headers,
                    json=payload
                )
                response.raise_for_status()
                result = response.json()
                duration_ms = int((time.perf_counter() - start_t) * 1000)

                # 异步记录 Token 用量与折算费用 (非阻塞后台入库)
                usage = result.get("usage") or {}
                prompt_tokens = usage.get("prompt_tokens") or 0
                completion_tokens = usage.get("completion_tokens") or 0
                total_tokens = usage.get("total_tokens") or (prompt_tokens + completion_tokens)
                asyncio.create_task(self._async_record_usage(
                    call_type="keyword_sentiment",
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=total_tokens,
                    duration_ms=duration_ms,
                    operator=operator,
                    status="success"
                ))
                
                content = result['choices'][0]['message']['content']
                content = content.strip()
                if content.startswith("```json"):
                    content = content[7:]
                if content.startswith("```"):
                    content = content[3:]
                if content.endswith("```"):
                    content = content[:-3]
                
                content = content.strip()
                
                try:
                    return json.loads(content)
                except Exception:
                    start_idx = content.find('{')
                    end_idx = content.rfind('}')
                    if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
                        try:
                            return json.loads(content[start_idx:end_idx+1])
                        except Exception:
                            pass
                    return {}
        except Exception as e:
            err_msg = f"{e} - 返回详情: {e.response.text}" if hasattr(e, "response") and hasattr(e.response, "text") else str(e)
            logger.error(f"词云情感重判 API 调用失败: {err_msg}")
            duration_ms = int((time.perf_counter() - start_t) * 1000)
            asyncio.create_task(self._async_record_usage(
                call_type="keyword_sentiment",
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
                duration_ms=duration_ms,
                operator=operator,
                status="failed",
                error_message=err_msg[:500]
            ))
            return {}

    async def generate_chain_research_report(self, keyword: str, graph_data: Dict[str, Any], operator: str = "system") -> Dict[str, Any]:
        """向大模型发送局部知识图谱，生成产业链深度分析报告"""
        if not self.api_key:
            return {
                "error": "API KEY 未配置，无法生成分析报告。",
                "value_distribution": "暂无数据",
                "bottleneck": "暂无数据",
                "cycle_position": "暂无数据",
                "risk_warning": "暂无数据",
                "investment_logic": "暂无数据"
            }

        prompt = (
            f"你是一个资深的A股量化投研专家与产业链研究员，正在执行顶级投研框架（融合 industry-chain-research 与 Serenity-Skill）。我现在正在研究【{keyword}】产业链。\n"
            "为了防止你产生幻觉，我已从知识图谱数据库中提取了该环节真实的上下游关系数据（见下文 JSON）。\n"
            "请你**严格基于我提供的知识图谱数据作为骨架**，结合你的专业行业知识，深度剖析该产业链的投资逻辑。\n\n"
            "【分析要求】：\n"
            "1. 必须强制使用公告、财报或行业数据作为证据来校验你的结论（Serenity-Skill 核心要求）。\n"
            "2. 必须具备强烈的反证思维（industry-chain-research 核心要求）。\n\n"
            "请严格按照以下 JSON 格式返回分析结果（不要输出任何多余的 Markdown 标记或解释文字）：\n"
            "{\n"
            "  \"value_distribution\": \"当前产业链利润池集中在上/中/下游哪个环节？说明核心逻辑及数据依据。(100字以内)\",\n"
            "  \"bottleneck\": \"哪些节点存在产能扩产周期长、技术壁垒高、属于‘卡脖子’环节？提供扩产难度或壁垒的证据。(100字以内)\",\n"
            "  \"cycle_position\": \"该产业链当前处于供需周期的哪个位置（被动去库/主动补库/过剩出清）？供需缺口在哪里？(100字以内)\",\n"
            "  \"risk_warning\": \"反证校验：列出可能证伪当前该产业链景气度的 2-3 个核心风险或高频负面观察指标。(100字以内)\",\n"
            "  \"investment_logic\": \"总结一句话核心投资逻辑。(50字以内)\"\n"
            "}\n\n"
            f"以下是【{keyword}】的局部知识图谱关系数据（nodes为节点，links为上下游连线）：\n"
            f"{json.dumps(graph_data, ensure_ascii=False)[:3000]}... (仅提供核心关系)"
        )

        payload = {
            "model": self.model,
            "messages": [{"role": "system", "content": prompt}],
            "temperature": 0.2,
            "response_format": {"type": "json_object"}
        }

        start_t = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=90.0) as client:
                response = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers=self.headers,
                    json=payload
                )
                response.raise_for_status()
                result = response.json()
                duration_ms = int((time.perf_counter() - start_t) * 1000)

                # 异步记录 Token 用量与折算费用 (非阻塞后台入库)
                usage = result.get("usage") or {}
                prompt_tokens = usage.get("prompt_tokens") or 0
                completion_tokens = usage.get("completion_tokens") or 0
                total_tokens = usage.get("total_tokens") or (prompt_tokens + completion_tokens)
                asyncio.create_task(self._async_record_usage(
                    call_type="chain_research",
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=total_tokens,
                    duration_ms=duration_ms,
                    operator=operator,
                    status="success"
                ))
                
                content = result['choices'][0]['message']['content'].strip()
                if content.startswith("```json"): content = content[7:]
                if content.startswith("```"): content = content[3:]
                if content.endswith("```"): content = content[:-3]
                
                content = content.strip()
                
                try:
                    return json.loads(content)
                except Exception:
                    start_idx = content.find('{')
                    end_idx = content.rfind('}')
                    if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
                        return json.loads(content[start_idx:end_idx+1])
                    return {"error": "解析大模型返回结果失败"}
        except Exception as e:
            err_msg = f"{e} - 返回详情: {e.response.text}" if hasattr(e, "response") and hasattr(e.response, "text") else str(e)
            logger.error(f"产业链投研分析 API 调用失败: {err_msg}")
            duration_ms = int((time.perf_counter() - start_t) * 1000)
            asyncio.create_task(self._async_record_usage(
                call_type="chain_research",
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
                duration_ms=duration_ms,
                operator=operator,
                status="failed",
                error_message=err_msg[:500]
            ))
            return {"error": str(e)}

    async def chat_completion(
        self,
        messages: list,
        temperature: float = 0.3,
        max_tokens: int = 700,
        call_type: str = "chat_completion",
        operator: str = "system",
        username: Optional[str] = None,
    ) -> str:
        """通用异步大模型对话补全接口，返回原始文本并异步记录 Token 用量。"""
        if not self.api_key:
            raise RuntimeError("MIMO_API_KEY 未配置")
        actual_operator = username or operator
        start_t = time.perf_counter()
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers=self.headers,
                    json=payload,
                )
                response.raise_for_status()
                result = response.json()
                duration_ms = int((time.perf_counter() - start_t) * 1000)
                usage = result.get("usage") or {}
                prompt_tokens = usage.get("prompt_tokens") or 0
                completion_tokens = usage.get("completion_tokens") or 0
                total_tokens = usage.get("total_tokens") or (prompt_tokens + completion_tokens)
                asyncio.create_task(self._async_record_usage(
                    call_type=call_type,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=total_tokens,
                    duration_ms=duration_ms,
                    operator=actual_operator,
                    status="success",
                ))
                return result["choices"][0]["message"]["content"]
        except Exception as e:
            duration_ms = int((time.perf_counter() - start_t) * 1000)
            asyncio.create_task(self._async_record_usage(
                call_type=call_type,
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
                duration_ms=duration_ms,
                operator=actual_operator,
                status="failed",
                error_message=str(e)[:500],
            ))
            raise

ai_llm_service = AILLMService()

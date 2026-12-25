"""统一新闻情绪词典与规则分类（无外部 I/O 与重型依赖，单一真相源）。"""
import re
from typing import Any, Dict

POSITIVE_WORDS = tuple(dict.fromkeys([
    '上涨', '大涨', '暴涨', '飙升', '涨停', '连板', '新高', '突破', '反弹',
    '利好', '增长', '强劲', '繁荣', '乐观', '增持', '回购', '买入', '看多',
    '超额', '盈利', '收益', '分红', '龙头', '领涨', '崛起', '复苏', '回暖',
    '加速', '扩产', '景气', '旺盛', '走强', '拉升', '封板', '抢筹', '加仓',
    '超预期', '业绩增', '净利增', '营收增', '翻倍', '降准', '降息', '刺激',
    '政策支持', '扶持', '补贴', '减免', '放宽', '松绑',
]))

NEGATIVE_WORDS = tuple(dict.fromkeys([
    '下跌', '大跌', '暴跌', '重挫', '跌停', '破位', '新低', '崩盘',
    '利空', '亏损', '衰退', '疲软', '悲观', '减持', '清仓', '卖出', '看空',
    '风险', '危机', '违约', '退市', '警示', '处罚', '立案', '调查', '造假',
    '下滑', '萎缩', '恶化', '缩量', '跳水', '杀跌', '砸盘', '抛售', '出逃',
    '爆雷', '踩雷', '暴雷', '停牌', 'ST', '戴帽', '商誉减值',
    '限售', '解禁', '质押', '强平', '被套', '割肉', '恐慌', '蔓延',
]))

# 匹配真正的 A 股 ST / *ST 标识，避免误伤英文单词子串（如 STOCK / FIRST / INVEST）
_ST_TOKEN_RE = re.compile(r'(?<![A-Za-z])\*?ST(?![A-Za-z])')

# 明确的防御/缓释语义短语，计负面前剔除，避免“增强风险抵御能力”等被误判为 -1.00
_RISK_MITIGATION_RE = re.compile(
    r'增强风险抵御|风险抵御|抗风险|防范风险|防控风险|化解风险|降低风险|风险可控|无风险|低风险'
)


def classify_sentiment(text: str) -> Dict[str, Any]:
    """
    基于关键词规则进行情绪分类。

    返回:
        dict: {"sentiment": "positive/neutral/negative", "score": float}
    """
    if not text or text.strip() == "":
        return {"sentiment": "neutral", "score": 0.0}

    text = text.strip()
    neg_text = _RISK_MITIGATION_RE.sub('', text)
    p_count = sum(1 for w in POSITIVE_WORDS if w in text)
    n_count = 0
    for w in NEGATIVE_WORDS:
        if w == 'ST':
            if _ST_TOKEN_RE.search(neg_text):
                n_count += 1
        elif w in neg_text:
            n_count += 1

    total = p_count + n_count
    if total == 0:
        return {"sentiment": "neutral", "score": 0.0}

    score = (p_count - n_count) / total
    if score > 0.2:
        return {"sentiment": "positive", "score": round(score, 3)}
    if score < -0.2:
        return {"sentiment": "negative", "score": round(score, 3)}
    return {"sentiment": "neutral", "score": round(score, 3)}

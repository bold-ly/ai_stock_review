"""
题材展示过滤：白名单 / 黑名单 / 模式规则

用于题材梯队等页面，从东财 concept_map 中筛出可展示的「业务题材」，
剔除指数、风格、技术指标类标签。
"""
from __future__ import annotations

import re
from typing import Iterable, List, Sequence, Set

# 与连板龙头、热点板块涨幅保持一致的基础噪声标签
BASE_NOISE_CONCEPTS: Set[str] = {
    "中证500", "中证1000", "中证A500", "中证100", "中证200", "中证800",
    "深成500", "深成100", "上证380", "上证180", "上证50", "上证1500",
    "富时罗素", "MSCI中国", "创业板综", "科创板综", "创业板50",
    "沪股通", "深股通", "港股通", "沪深300", "中盘成长", "大盘成长",
    "融资融券", "转债标的", "趋势股", "中盘股", "小盘股", "大盘股",
    "超大盘股", "百元股", "低价股", "高息股", "破净股", "中字头",
    "昨日涨停", "昨日涨停_含一字", "昨日炸板", "昨日高振幅", "昨日高换手",
    "昨日低换手", "昨日涨停连板", "昨日强势", "昨日弱势", "昨日跌停",
    "昨日实体涨停", "昨日一字涨停", "百日新高", "历史新高", "近期新高",
    "近期新低", "最近多板", "最近涨停", "最近跌停", "昨日非涨停",
    "东方财富热股", "专精特新", "QFII重仓", "基金重仓", "社保重仓",
    "机构重仓", "券商重仓", "昨日触板",
}

# 题材梯队额外黑名单（技术指标 / 过宽标签）
THEME_ECHELON_EXTRA_BLACKLIST: Set[str] = {
    "昨日首板",
    "昨日打二板以上表现",
    "题材股",
    "ST股",
    "小盘价值",
    "小盘成长",
    "红利股",
    "AH股",
    "IPO受益",
    "次新股",
    "超跌股",
    "股权激励",
    "回购增持再贷款概念",
}

# 题材梯队白名单：非空时仅展示下列题材（优先级高于黑名单）
# 留空表示不启用白名单，仅走黑名单过滤
THEME_ECHELON_WHITELIST: Set[str] = set()

# 名称模式黑名单（正则，忽略大小写）
THEME_ECHELON_BLACKLIST_PATTERNS: Sequence[re.Pattern[str]] = tuple(
    re.compile(p, re.IGNORECASE)
    for p in (
        r"^昨日",
        r"^最近",
        r"^昨日打",
    )
)

FALLBACK_UNCLASSIFIED = "未分类题材"

# 多题材连板晋级看板 — 固定对比的 10 个行业题材（基础版）
PROMOTION_BOARD_FIXED_THEMES: tuple[str, ...] = (
    "人工智能",
    "机器人概念",
    "信创",
    "半导体",
    "新能源车",
    "光伏概念",
    "军工",
    "创新药",
    "储能",
    "商业航天",
)


def _matches_blacklist_pattern(name: str) -> bool:
    return any(p.search(name) for p in THEME_ECHELON_BLACKLIST_PATTERNS)


def is_displayable_theme_concept(name: str) -> bool:
    """判断单个概念名是否可作为题材梯队展示维度。"""
    concept = (name or "").strip()
    if not concept:
        return False

    if THEME_ECHELON_WHITELIST:
        return concept in THEME_ECHELON_WHITELIST

    if concept in BASE_NOISE_CONCEPTS or concept in THEME_ECHELON_EXTRA_BLACKLIST:
        return False
    if _matches_blacklist_pattern(concept):
        return False
    return True


def filter_theme_echelon_concepts(concepts: Iterable[str]) -> List[str]:
    """过滤股票所属概念列表，保留可展示题材（去重、保序）。"""
    seen: Set[str] = set()
    result: List[str] = []
    for raw in concepts or []:
        concept = (raw or "").strip()
        if not concept or concept in seen:
            continue
        if not is_displayable_theme_concept(concept):
            continue
        seen.add(concept)
        result.append(concept)
    return result


def resolve_theme_echelon_concepts(concepts: Iterable[str]) -> List[str]:
    """
    解析股票应归入的题材列表。
    过滤后为空时归入「未分类题材」，避免落回噪声标签。
    """
    filtered = filter_theme_echelon_concepts(concepts)
    return filtered if filtered else [FALLBACK_UNCLASSIFIED]

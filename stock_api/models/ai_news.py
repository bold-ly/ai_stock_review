from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
MarketText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Labels = Annotated[list[ShortText], Field(max_length=12)]


class NewsOutput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class HotLabels(NewsOutput):
    industry: Labels
    concept: Labels
    style: Labels


class CoreEvent(NewsOutput):
    title: MarketText
    category: ShortText
    description: ShortText
    related_assets: Labels


class LogicalDeduction(NewsOutput):
    macro: ShortText
    mid: ShortText
    micro: ShortText


class Direction(NewsOutput):
    name: ShortText
    reason: MarketText


class InvestmentDirections(NewsOutput):
    positive: Annotated[list[Direction], Field(max_length=10)]
    negative: Annotated[list[Direction], Field(max_length=10)]


class CyclePosition(NewsOutput):
    stage: ShortText
    sentiment: ShortText


class IndustryTrend(NewsOutput):
    name: ShortText
    lifecycle: Literal["growth", "mature", "sentiment"]
    lifecycleLabel: Literal["成长期", "成熟期", "情绪驱动"]
    tags: Labels
    phaseFeature: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]
    insight: ShortText


class DailyNewsAnalysis(NewsOutput):
    market_characteristics: MarketText
    risk_warning: ShortText
    hot_labels: HotLabels
    core_events: Annotated[list[CoreEvent], Field(max_length=12)]
    logical_deduction: LogicalDeduction
    investment_directions: InvestmentDirections
    cycle_position: CyclePosition
    industry_trends: Annotated[list[IndustryTrend], Field(min_length=6, max_length=6)]

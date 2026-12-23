from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


ShortText = Annotated[str, StringConstraints(max_length=64)]
AnalysisText = Annotated[str, StringConstraints(max_length=240)]
Score = Annotated[int, Field(ge=0, le=100)]
Confidence = Literal["low", "mid", "high"]


class DiagnosisOutput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class DiagnosisMeta(DiagnosisOutput):
    code: Annotated[str, StringConstraints(pattern=r"^[0-9]{6}$")]
    name: ShortText
    as_of: Annotated[str, StringConstraints(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")]
    engine: ShortText
    freshness: ShortText


class DiagnosisOverall(DiagnosisOutput):
    weighted_score: Score | None
    logic_status: ShortText
    confidence: Confidence
    one_line_summary: AnalysisText


class Evidence(DiagnosisOutput):
    fact: AnalysisText
    value: ShortText | float | int | None
    source: ShortText
    as_of: ShortText


class Dimension(DiagnosisOutput):
    id: Literal["D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8"]
    name: ShortText
    score: Score | None
    evidence: Annotated[list[Evidence], Field(max_length=8)]
    inference: AnalysisText
    falsifier: AnalysisText
    confidence: Confidence
    note: ShortText


class DecisionMapping(DiagnosisOutput):
    theme_fit: AnalysisText
    position_chips: AnalysisText
    capital_risk: AnalysisText
    watch_points: Annotated[list[AnalysisText], Field(max_length=8)]


class EightDimensionDiagnosis(DiagnosisOutput):
    meta: DiagnosisMeta
    overall: DiagnosisOverall
    dimensions: Annotated[list[Dimension], Field(min_length=8, max_length=8)]
    decision_mapping: DecisionMapping


BriefText = Annotated[str, StringConstraints(max_length=180)]


class WatchlistAiBriefMeta(DiagnosisOutput):
    code: Annotated[str, StringConstraints(pattern=r"^[0-9]{6}$")]
    name: ShortText
    as_of: Annotated[str, StringConstraints(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")]
    engine: ShortText


class WatchlistAiBrief(DiagnosisOutput):
    meta: WatchlistAiBriefMeta
    logic_status: ShortText
    one_line_summary: BriefText
    theme_fit: BriefText
    position_chips: BriefText
    flow_summary: BriefText
    catalysts: Annotated[list[BriefText], Field(min_length=1, max_length=4)]
    capital_risk: BriefText
    watch_points: Annotated[list[BriefText], Field(min_length=1, max_length=4)]

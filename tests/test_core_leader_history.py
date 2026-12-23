"""核心龙头历史接口空值容错回归测试"""
import sys
from decimal import Decimal
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

ROOT = Path(__file__).resolve().parents[1]
API_DIR = ROOT / "stock_api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))
if str(API_DIR / "stock_ai_system") not in sys.path:
    sys.path.insert(0, str(API_DIR / "stock_ai_system"))

from services.core_leader_service import CoreLeaderService


@pytest.mark.asyncio
async def test_get_history_analysis_handles_none_and_decimal_fields():
    svc = CoreLeaderService()
    sample_day = {
        "total_limit_up": 10,
        "update_time": "2026-12-23 10:20:00",
        "leaders": [
            {
                "rank": 1,
                "code": "000001",
                "name": "测试股",
                "change_pct": None,
                "board_count": 2,
                "seal_time": None,
                "latest_price": None,
                "turnover_rate": None,
                "seal_amount": Decimal("150000000"),
                "score": None,
                "theme": "算力+AI",
                "title_stats": None,
            }
        ],
    }

    with (
        patch.object(svc, "get_analysis", AsyncMock(return_value=sample_day)),
        patch("services.core_leader_service.get_async_db", return_value=MagicMock()),
        patch(
            "services.lhb_detail_service.get_lhb_data",
            AsyncMock(return_value=[{"代码": "000001", "龙虎榜净买额": Decimal("-25000000")}]),
        ),
    ):
        cols = await svc.get_history_analysis(end_date="2026-12-23", days=1, force_refresh=False)

    assert len(cols) == 1
    stock = cols[0]["stocks"][0]
    assert stock["turnover"] == "-"
    assert stock["change"] == "-"
    assert stock["price"] == "-"
    assert stock["gene"] == "-"
    assert stock["sealAmount"] == "1.50亿"
    assert stock["netAmount"] == "-2500万"
    assert stock["tag"] == "2板"
    assert stock["sectors"] == ["算力", "AI"]
    assert stock["limitTime"] == ""

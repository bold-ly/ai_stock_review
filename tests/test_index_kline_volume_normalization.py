import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "stock_api"))

from services.sh_index_service import ShIndexService


def test_normalize_index_kline_volumes_fixes_legacy_tx_and_100x_em():
    rows = [
        # Legacy Tencent row: volume=0, amount carries volume in 手
        {"date": "2026-07-03", "volume": 0, "amount": 602009738.0},
        # EastMoney 100x-small row (sh000001 2026-07-06)
        {"date": "2026-07-06", "volume": 5903649, "amount": 1432112821099.20},
        # EastMoney 100x-small outlier (sh000688 2026-07-10)
        {"date": "2026-07-10", "volume": 230734, "amount": 235095867644.00},
        # Normal EastMoney row in 手 (sh000001 2026-08-04, implied price ~18.7)
        {"date": "2026-08-04", "volume": 540324922, "amount": 1008382536900.00},
        # Normal high-price tech index row in 手 (sh000688 2026-07-06, implied price ~105.1)
        {"date": "2026-07-06", "volume": 16511997, "amount": 173537383477.00},
    ]

    ShIndexService._normalize_index_kline_volumes(rows)

    assert rows[0]["volume"] == 602009738 and rows[0]["amount"] == 0.0
    assert rows[1]["volume"] == 590364900 and rows[1]["amount"] == 1432112821099.20
    assert rows[2]["volume"] == 23073400 and rows[2]["amount"] == 235095867644.00
    assert rows[3]["volume"] == 540324922 and rows[3]["amount"] == 1008382536900.00
    assert rows[4]["volume"] == 16511997 and rows[4]["amount"] == 173537383477.00

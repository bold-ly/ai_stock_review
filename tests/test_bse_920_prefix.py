import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "stock_api"))

from services.industry_panorama_service import _qt_symbol  # noqa: E402
from services.sh_index_service import ShIndexService  # noqa: E402
from services.watchlist_service import _to_em_secid, _to_tx_symbol  # noqa: E402
from stock_ai_system.eastmoney_api import _code_to_f10_market, _get_secid  # noqa: E402


def test_bse_920_market_prefix_mappings():
    # Tencent symbol
    assert _to_tx_symbol("920113") == "bj920113"
    assert _qt_symbol("920113") == "bj920113"
    assert ShIndexService._code_to_tx_symbol("920113") == "bj920113"

    # SH / SZ / B-share sanity
    assert _to_tx_symbol("600519") == "sh600519"
    assert _to_tx_symbol("900901") == "sh900901"
    assert _to_tx_symbol("000721") == "sz000721"
    assert _to_tx_symbol("830799") == "bj830799"

    # EastMoney secid & F10 market
    assert _to_em_secid("920113") == "0.920113"
    assert _get_secid("920113") == "0.920113"
    assert _get_secid("900901") == "1.900901"
    assert _get_secid("600519") == "1.600519"
    assert _code_to_f10_market("920113") == "920113.BJ"
    assert _code_to_f10_market("600519") == "600519.SH"
    assert _code_to_f10_market("000721") == "000721.SZ"

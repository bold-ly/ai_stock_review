"""zt_pool 原子替换写入、非交易日拦截与取消回滚回归测试。"""
import asyncio
from pathlib import Path
import sys
from unittest.mock import AsyncMock, MagicMock, patch

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
STOCK_API = ROOT / "stock_api"
if str(STOCK_API) not in sys.path:
    sys.path.insert(0, str(STOCK_API))

from services.theme_echelon_service import ThemeEchelonService
from services.sh_index_service import ShIndexService as SHIndexService


def _sample_zt_df(codes=("000001", "600000")):
    return pd.DataFrame([
        {
            "序号": i + 1,
            "代码": c,
            "名称": f"股票{i}",
            "涨跌幅": 10.0,
            "最新价": 12.34,
            "成交额": 1e8,
            "流通市值": 1e10,
            "总市值": 1.2e10,
            "换手率": 5.5,
            "封板资金": 5e7,
            "首次封板时间": "093500",
            "最后封板时间": "093500",
            "炸板次数": 0,
            "涨停统计": "1/1",
            "连板数": 1,
            "所属行业": "银行",
            "量比": 1.5,
        }
        for i, c in enumerate(codes)
    ])


def _make_fake_db(cursor, *, rollback_side_effect=None):
    conn = AsyncMock()
    conn.get_autocommit = MagicMock(return_value=True)
    conn.autocommit = AsyncMock()
    conn.commit = AsyncMock()
    conn.rollback = AsyncMock(side_effect=rollback_side_effect)
    conn.close = MagicMock()

    cur_cm = AsyncMock()
    cur_cm.__aenter__ = AsyncMock(return_value=cursor)
    cur_cm.__aexit__ = AsyncMock(return_value=False)
    conn.cursor = MagicMock(return_value=cur_cm)

    acq_cm = AsyncMock()
    acq_cm.__aenter__ = AsyncMock(return_value=conn)
    acq_cm.__aexit__ = AsyncMock(return_value=False)

    fake_db = MagicMock()
    fake_db.pool.acquire = MagicMock(return_value=acq_cm)
    return fake_db, conn


def _make_svc(svc_kind):
    return ThemeEchelonService() if svc_kind == "echelon" else SHIndexService()


@pytest.mark.asyncio
@pytest.mark.parametrize("svc_kind", ["echelon", "sh_index"])
async def test_zt_pool_skips_weekend_and_empty_snapshot(svc_kind):
    cur = AsyncMock()
    fake_db, conn = _make_fake_db(cur)
    svc = _make_svc(svc_kind)

    with patch("services.theme_echelon_service.get_async_db", return_value=fake_db), \
         patch("services.sh_index_service.get_async_db", return_value=fake_db):
        # 周六必须跳过写入
        assert await svc._save_zt_pool_to_db(_sample_zt_df(), "2026-12-26") is False
        # 空结果不得删库
        assert await svc._save_zt_pool_to_db(pd.DataFrame(), "2026-12-29") is False
    fake_db.pool.acquire.assert_not_called()
    conn.commit.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("svc_kind", ["echelon", "sh_index"])
async def test_zt_pool_atomic_delete_then_insert(svc_kind):
    cur = AsyncMock()
    cur.execute = AsyncMock()
    cur.executemany = AsyncMock()
    fake_db, conn = _make_fake_db(cur)
    svc = _make_svc(svc_kind)

    with patch("services.theme_echelon_service.get_async_db", return_value=fake_db), \
         patch("services.sh_index_service.get_async_db", return_value=fake_db):
        ok = await svc._save_zt_pool_to_db(_sample_zt_df(["000001", "000001", "600000"]), "2026-12-29")

    assert ok is True
    cur.execute.assert_awaited_once()
    assert "DELETE FROM zt_pool WHERE trade_date = %s" in cur.execute.call_args.args[0]
    cur.executemany.assert_awaited_once()
    assert len(cur.executemany.call_args.args[1]) == 2  # 代码去重
    conn.commit.assert_awaited_once()
    conn.rollback.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("svc_kind", ["echelon", "sh_index"])
async def test_zt_pool_cancel_rollback_and_discard_on_rollback_failure(svc_kind):
    # 1. 取消时必须回滚且不提交
    cur1 = AsyncMock()
    cur1.execute = AsyncMock()
    cur1.executemany = AsyncMock(side_effect=asyncio.CancelledError())
    fake_db1, conn1 = _make_fake_db(cur1)
    svc1 = _make_svc(svc_kind)

    with patch("services.theme_echelon_service.get_async_db", return_value=fake_db1), \
         patch("services.sh_index_service.get_async_db", return_value=fake_db1):
        with pytest.raises(asyncio.CancelledError):
            await svc1._save_zt_pool_to_db(_sample_zt_df(), "2026-12-29")
    conn1.rollback.assert_awaited_once()
    conn1.commit.assert_not_awaited()
    assert conn1.autocommit.await_count == 2

    # 2. 回滚失败时直接丢弃连接，绝不恢复 autocommit=True
    cur2 = AsyncMock()
    cur2.execute = AsyncMock()
    cur2.executemany = AsyncMock(side_effect=asyncio.CancelledError())
    fake_db2, conn2 = _make_fake_db(cur2, rollback_side_effect=RuntimeError("lost"))
    svc2 = _make_svc(svc_kind)

    with patch("services.theme_echelon_service.get_async_db", return_value=fake_db2), \
         patch("services.sh_index_service.get_async_db", return_value=fake_db2):
        with pytest.raises(asyncio.CancelledError):
            await svc2._save_zt_pool_to_db(_sample_zt_df(), "2026-12-29")
    conn2.rollback.assert_awaited_once()
    conn2.close.assert_called_once()
    assert conn2.autocommit.await_count == 1

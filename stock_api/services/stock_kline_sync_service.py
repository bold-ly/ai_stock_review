"""
全市场个股日 K 线同步服务
启动时及定时任务：拉取 AkShare 数据写入 stock_kline_daily 表
"""
import asyncio
import logging
from datetime import datetime, timedelta
from typing import List, Optional

import akshare as ak

from stock_ai_system.db_manager_async import get_async_db
from services.sh_index_service import sh_index_service

logger = logging.getLogger(__name__)

# 首次入库回溯自然日（约 350+ 交易日）
DEFAULT_BACKFILL_DAYS = 700
# 增量同步时向前多取几天，防止漏补
INCREMENTAL_OVERLAP_DAYS = 5
# 并发数（受限以缓解 AkShare 未复用 TCP 会话导致的 Windows 临时端口耗尽 WinError 10048）
SYNC_CONCURRENCY = 2
# 单只股票同步间隔（秒）
SYNC_STOCK_INTERVAL_SECONDS = 0.25


class StockKlineSyncService:
    def __init__(self):
        self._all_codes_cache: Optional[List[str]] = None
        self._sync_lock = asyncio.Lock()
        self._is_running = False

    @property
    def db_manager(self):
        return get_async_db()

    def _load_all_stock_codes(self) -> List[str]:
        if self._all_codes_cache is not None:
            return self._all_codes_cache
        try:
            df = ak.stock_info_a_code_name()
            if df is None or df.empty:
                return []
            codes = []
            for _, row in df.iterrows():
                code = str(row.get("code", "") or "").strip()
                if len(code) == 6 and code.isdigit():
                    codes.append(code)
            self._all_codes_cache = sorted(set(codes))
            logger.info(f"全市场股票代码加载完成: {len(self._all_codes_cache)} 只")
            return self._all_codes_cache
        except Exception as e:
            logger.error(f"加载全市场股票代码失败: {e}")
            return []

    async def _fetch_and_save_one(
        self, code: str, start_date: str, end_date: str
    ) -> int:
        rows = await sh_index_service._fetch_stock_kline_external(
            code, start_date, end_date
        )
        if not rows:
            return 0
        if self.db_manager is None:
            return len(rows)
        return await self.db_manager.save_stock_kline_daily_batch(code, rows)

    async def sync_one_stock(
        self,
        code: str,
        end_date: Optional[str] = None,
        backfill_days: int = DEFAULT_BACKFILL_DAYS,
    ) -> int:
        """同步单只股票 K 线（增量或首次回补）"""
        if end_date is None:
            end_date = datetime.now().strftime("%Y-%m-%d")
        end_dt = datetime.strptime(end_date, "%Y-%m-%d")

        start_date = (end_dt - timedelta(days=backfill_days)).strftime("%Y-%m-%d")
        if self.db_manager:
            latest = await self.db_manager.get_stock_kline_latest_date(code)
            if latest:
                latest_dt = datetime.strptime(latest, "%Y-%m-%d")
                overlap_start = latest_dt - timedelta(days=INCREMENTAL_OVERLAP_DAYS)
                if overlap_start < end_dt:
                    start_date = overlap_start.strftime("%Y-%m-%d")

        return await self._fetch_and_save_one(code, start_date, end_date)

    async def sync_all_stocks(
        self,
        backfill_days: int = DEFAULT_BACKFILL_DAYS,
        end_date: Optional[str] = None,
    ) -> dict:
        """
        同步全市场个股日 K 线到数据库（后台任务，可重复执行）
        """
        if self._is_running:
            logger.warning("个股K线全量同步任务已在运行，跳过本次触发")
            return {"skipped": True}

        async with self._sync_lock:
            if self._is_running:
                return {"skipped": True}
            self._is_running = True

        stats = {
            "total": 0,
            "success": 0,
            "empty": 0,
            "failed": 0,
            "saved_rows": 0,
        }

        try:
            codes = await asyncio.to_thread(self._load_all_stock_codes)
            stats["total"] = len(codes)
            if not codes:
                logger.warning("个股K线同步：未获取到股票代码列表")
                return stats

            if end_date is None:
                end_date = datetime.now().strftime("%Y-%m-%d")

            logger.info(
                f"开始全市场个股K线同步: {len(codes)} 只, "
                f"截止 {end_date}, 回补 {backfill_days} 自然日"
            )

            sem = asyncio.Semaphore(SYNC_CONCURRENCY)

            async def _worker(idx: int, code: str):
                async with sem:
                    try:
                        saved = await self.sync_one_stock(
                            code, end_date=end_date, backfill_days=backfill_days
                        )
                        if saved > 0:
                            stats["success"] += 1
                            stats["saved_rows"] += saved
                        else:
                            stats["empty"] += 1
                    except Exception as e:
                        stats["failed"] += 1
                        logger.warning(f"同步 {code} K线失败: {e}")
                    if (idx + 1) % 200 == 0:
                        logger.info(
                            f"个股K线同步进度: {idx + 1}/{len(codes)} "
                            f"(成功 {stats['success']}, 空 {stats['empty']}, 失败 {stats['failed']})"
                        )
                    await asyncio.sleep(SYNC_STOCK_INTERVAL_SECONDS)

            await asyncio.gather(*[_worker(i, c) for i, c in enumerate(codes)])

            logger.info(
                f"全市场个股K线同步完成: 成功 {stats['success']}, "
                f"无数据 {stats['empty']}, 失败 {stats['failed']}, "
                f"写入 {stats['saved_rows']} 条"
            )
            return stats
        finally:
            self._is_running = False


stock_kline_sync_service = StockKlineSyncService()

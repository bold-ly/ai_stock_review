"""
东方财富人气榜直连与降级兜底单测（覆盖全面边界条件）
"""
import unittest
from unittest.mock import patch, AsyncMock, MagicMock
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../stock_ai_system')))

from stock_ai_system.get_popularity_rank import (
    fetch_eastmoney_hot_rank,
    get_all_popularity_rank,
    _format_code,
)
from services.popularity_service import PopularityService


class TestPopularityRank(unittest.IsolatedAsyncioTestCase):

    def test_format_code(self):
        """测试代码格式化"""
        self.assertEqual(_format_code("SH600715"), "600715")
        self.assertEqual(_format_code("sz000001"), "000001")
        self.assertEqual(_format_code("BJ920002"), "920002")
        self.assertEqual(_format_code("300059"), "300059")

    async def test_fetch_eastmoney_hot_rank_live(self):
        """测试东方财富直连接口获取真实数据"""
        results = await fetch_eastmoney_hot_rank()
        self.assertIsInstance(results, list)
        self.assertGreater(len(results), 0)
        first = results[0]
        self.assertIn('code', first)
        self.assertIn('name', first)
        self.assertIn('rank', first)
        self.assertIn('price', first)
        self.assertEqual(first['source'], '东方财富')

    async def test_fallback_snapshot_mechanism(self):
        """测试服务层三级立体兜底机制（网络全断）"""
        svc = PopularityService()
        self.assertIsNone(svc._mem_cache)

        mock_snapshot = {
            'eastmoney': [{'code': '600715', 'name': '文投控股', 'rank': 1}],
            'tonghuashun': [{'code': '000001', 'name': '平安银行', 'rank': 1}],
            'updateTime': '2026-11-13 14:00:00'
        }
        with patch.object(svc, '_get_fallback_snapshot', new_callable=AsyncMock) as mock_fb:
            mock_fb.return_value = mock_snapshot
            with patch('stock_ai_system.get_popularity_rank.fetch_eastmoney_hot_rank', side_effect=Exception("Network error")):
                res = await svc._fetch_realtime()
                self.assertTrue(res.get('isFallback'))
                self.assertGreater(len(res.get('eastmoney', [])), 0)

    async def test_single_platform_degradation_and_concept_enrich(self):
        """测试单平台失效降级补全 + 前置补全后同花顺概念正确注入东财股票（ISSUE-01 验证）"""
        svc = PopularityService()

        # 模拟东财抓取失败，同花顺抓取成功（含概念）
        mock_ths = [{'code': '600715', 'name': '文投控股', 'rank': 1, 'concept': '文旅+重组', 'price': 3.4}]
        fallback_em = [{'code': '600715', 'name': '文投控股', 'rank': 1, 'concept': '', 'price': 0}]

        with patch('stock_ai_system.get_popularity_rank.fetch_eastmoney_hot_rank', new_callable=AsyncMock) as mock_em_fetch:
            mock_em_fetch.return_value = []
            with patch('stock_ai_system.get_popularity_rank.fetch_tonghuashun_hot_rank', new_callable=AsyncMock) as mock_ths_fetch:
                mock_ths_fetch.return_value = mock_ths
                with patch.object(svc, '_get_fallback_snapshot', new_callable=AsyncMock) as mock_fb:
                    mock_fb.return_value = {'eastmoney': fallback_em, 'tonghuashun': []}
                    with patch.object(svc, '_save_to_db', new_callable=AsyncMock):
                        res = await svc._fetch_realtime()

                        self.assertTrue(res.get('isFallback'))
                        em_stocks = res.get('eastmoney', [])
                        self.assertEqual(len(em_stocks), 1)
                        # 验证降级补全的东财股票成功吸收了同花顺的最新概念
                        self.assertIn('文旅+重组', em_stocks[0]['concept'])
                        # 验证价格交叉补全成功
                        self.assertEqual(em_stocks[0]['price'], 3.4)

    async def test_db_save_isolation_on_empty_platform(self):
        """测试数据库隔离保存：单平台为空时不抹掉该平台数据（ISSUE-03 验证）"""
        svc = PopularityService()
        mock_db = MagicMock()
        mock_conn = MagicMock()
        mock_cursor = AsyncMock()
        mock_cursor_ctx = AsyncMock()
        mock_cursor_ctx.__aenter__.return_value = mock_cursor
        mock_conn.cursor.return_value = mock_cursor_ctx
        mock_conn.commit = AsyncMock()

        mock_pool = MagicMock()
        mock_acquire = AsyncMock()
        mock_acquire.__aenter__.return_value = mock_conn
        mock_pool.acquire.return_value = mock_acquire
        mock_db.pool = mock_pool

        with patch.object(PopularityService, 'db_manager', new=mock_db):
            # 仅提供同花顺数据，东财数据为空
            partial_data = {
                'eastmoney': [],
                'tonghuashun': [{'code': '000001', 'name': '平安银行', 'rank': 1, 'price': 11.5}]
            }
            await svc._save_to_db(partial_data)

            # 验证执行的 DELETE 语句：只应有 ths，绝不能执行 em 的 DELETE
            delete_calls = [call for call in mock_cursor.execute.call_args_list if 'DELETE' in str(call)]
            self.assertEqual(len(delete_calls), 1)
            self.assertIn('ths', delete_calls[0][0][1])

    def test_sync_compatibility_running_loop_safe(self):
        """测试兼容层同步接口在异步环境中调用的安全性（ISSUE-02 验证）"""
        with patch('stock_ai_system.get_popularity_rank.fetch_eastmoney_hot_rank', new_callable=AsyncMock) as m_em:
            m_em.return_value = [{'code': '600715', 'name': '文投控股', 'rank': 1, 'price': 3.4, 'changePct': 0}]
            with patch('stock_ai_system.get_popularity_rank.fetch_tonghuashun_hot_rank', new_callable=AsyncMock) as m_ths:
                m_ths.return_value = []
                data = get_all_popularity_rank()
                self.assertIn('eastmoney', data)
                self.assertEqual(len(data['eastmoney']), 1)


if __name__ == '__main__':
    unittest.main()

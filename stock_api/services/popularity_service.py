"""
人气排行榜数据服务
"""
import sys
import os
import logging
from datetime import datetime, date
from typing import Optional, Dict, Any, List

current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, '../stock_ai_system')
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from db_manager import DatabaseManager

logger = logging.getLogger(__name__)


class PopularityService:
    """人气排行榜数据服务"""

    def __init__(self):
        try:
            self.db_manager = DatabaseManager()
            self.db_manager.init_database()
        except Exception:
            self.db_manager = None
            logger.warning("DatabaseManager 不可用")

    def get_all_rank(self, force_refresh: bool = False) -> Dict[str, Any]:
        """
        获取双平台人气排行榜

        参数:
            force_refresh: 是否强制刷新（实时抓取）

        返回:
            dict: { eastmoney, tonghuashun, updateTime, totalUp, totalDown }
        """
        if force_refresh:
            return self._fetch_realtime()

        # 先尝试数据库缓存
        cached = self._get_from_db()
        if cached:
            return cached

        # 无缓存则实时抓取
        return self._fetch_realtime()

    def get_eastmoney_rank(self, force_refresh: bool = False) -> List[Dict[str, Any]]:
        """获取东方财富人气榜"""
        data = self.get_all_rank(force_refresh)
        return data.get('eastmoney', [])

    def get_tonghuashun_rank(self, force_refresh: bool = False) -> List[Dict[str, Any]]:
        """获取同花顺人气榜"""
        data = self.get_all_rank(force_refresh)
        return data.get('tonghuashun', [])

    def _fetch_realtime(self) -> Dict[str, Any]:
        """实时抓取双平台数据（确保概念映射存在后再抓取）"""
        # 首次请求时，若映射缓存为空，先快速构建行业映射（3-5秒），
        # 确保至少返回行业标签。全量概念映射由后台线程慢慢构建。
        if not self.concept_map_exists():
            logger.info("首次请求：快速构建行业映射以确保概念标签可用...")
            self.build_industry_map()

        try:
            from stock_ai_system.get_popularity_rank import get_all_popularity_rank
            data = get_all_popularity_rank(db_manager=self.db_manager)
            if data:
                self._save_to_db(data)
            return data
        except Exception as e:
            logger.error(f"实时抓取人气排行榜失败: {e}")
            return {
                'eastmoney': [],
                'tonghuashun': [],
                'updateTime': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'totalUp': 0,
                'totalDown': 0,
                'emCount': 0,
                'thsCount': 0,
                'error': str(e),
            }

    def _save_to_db(self, data: Dict[str, Any]) -> bool:
        """保存人气榜数据到数据库"""
        if not self.db_manager:
            return False
        try:
            conn = self.db_manager.get_connection()
            if not conn:
                return False
            cursor = conn.cursor()

            trade_date = date.today()
            cursor.execute("DELETE FROM popularity_rank WHERE trade_date = %s", (trade_date,))

            for platform_key in ['eastmoney', 'tonghuashun']:
                stocks = data.get(platform_key, [])
                for item in stocks:
                    cursor.execute("""
                        INSERT INTO popularity_rank
                        (trade_date, platform, `rank`, code, name, price, change_pct,
                         change_amount, hot_value, concept, reason, board_status, update_time)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """, (
                        trade_date,
                        'em' if platform_key == 'eastmoney' else 'ths',
                        item.get('rank', 0),
                        item.get('code', ''),
                        item.get('name', ''),
                        item.get('price', 0),
                        item.get('changePct', 0),
                        item.get('changeAmount', 0),
                        str(item.get('hot', '')),
                        item.get('concept', ''),
                        (item.get('reason', '') or '')[:500],
                        item.get('status', ''),
                        datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    ))

            conn.commit()
            cursor.close()
            conn.close()
            logger.info("人气排行榜数据已保存到数据库")
            return True
        except Exception as e:
            logger.warning(f"保存人气榜数据失败: {e}")
            return False

    def _get_from_db(self) -> Optional[Dict[str, Any]]:
        """从数据库获取今日人气榜缓存"""
        if not self.db_manager:
            return None
        try:
            conn = self.db_manager.get_connection()
            if not conn:
                return None
            cursor = conn.cursor()

            trade_date = date.today()
            cursor.execute(
                "SELECT platform, `rank`, code, name, price, change_pct, change_amount, "
                "hot_value, concept, reason, board_status "
                "FROM popularity_rank WHERE trade_date = %s ORDER BY platform, `rank`",
                (trade_date,)
            )
            rows = cursor.fetchall()
            cursor.close()
            conn.close()

            if not rows:
                return None

            eastmoney = []
            tonghuashun = []
            for row in rows:
                item = {
                    'code': row[2],
                    'name': row[3],
                    'price': float(row[4] or 0),
                    'changePct': float(row[5] or 0),
                    'changeAmount': float(row[6] or 0),
                    'rank': int(row[1]),
                    'hot': str(row[7] or ''),
                    'concept': str(row[8] or ''),
                    'reason': str(row[9] or ''),
                    'status': str(row[10] or ''),
                }
                if row[0] == 'em':
                    item['source'] = '东方财富'
                    eastmoney.append(item)
                else:
                    item['source'] = '同花顺'
                    tonghuashun.append(item)

            all_stocks = eastmoney + tonghuashun
            logger.info(f"从数据库获取人气榜缓存: EM={len(eastmoney)}, THS={len(tonghuashun)}")
            return {
                'eastmoney': eastmoney,
                'tonghuashun': tonghuashun,
                'updateTime': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'totalUp': sum(1 for s in all_stocks if s['changePct'] > 0),
                'totalDown': sum(1 for s in all_stocks if s['changePct'] < 0),
                'emCount': len(eastmoney),
                'thsCount': len(tonghuashun),
                'fromCache': True,
            }
        except Exception as e:
            logger.warning(f"从数据库获取人气榜缓存失败: {e}")
            return None

    def build_industry_map(self) -> bool:
        """
        快速构建申万行业分类映射 (耗时约3-5秒)

        扫描 ~30 个申万行业板块，建立股票→行业反向索引。
        比概念映射快 10 倍，作为概念映射不可用时的快速回退。
        """
        try:
            from stock_ai_system.get_popularity_rank import build_stock_industry_map
            result = build_stock_industry_map(db_manager=self.db_manager)
            return bool(result)
        except Exception as e:
            logger.error(f"构建行业映射失败: {e}")
            return False

    def concept_map_exists(self) -> bool:
        """检查当日概念映射缓存是否存在"""
        if not self.db_manager:
            return False
        try:
            mapping = self.db_manager.get_stock_concept_map()
            return bool(mapping)
        except Exception:
            return False

    def build_concept_map(self, max_concepts: int = 150) -> bool:
        """
        构建概念板块映射 (同步, 耗时约30-60秒)

        扫描全量概念板块，建立 股票代码→概念列表 反向索引，
        结果缓存到 stock_concept_map 表。

        返回:
            bool: 是否成功
        """
        try:
            from stock_ai_system.get_popularity_rank import build_stock_concept_map
            result = build_stock_concept_map(
                max_concepts=max_concepts,
                db_manager=self.db_manager
            )
            return bool(result)
        except Exception as e:
            logger.error(f"构建概念映射失败: {e}")
            return False

    def ensure_concept_map(self) -> bool:
        """确保概念映射存在，不存在则自动构建"""
        if self.concept_map_exists():
            logger.info("概念映射缓存已存在")
            return True
        logger.info("概念映射缓存不存在，开始自动构建...")
        return self.build_concept_map()

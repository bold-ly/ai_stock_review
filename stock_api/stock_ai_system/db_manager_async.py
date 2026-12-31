"""
异步数据库管理模块 (基于 asyncmy + 连接池)

与 db_manager.py 接口完全对等，但全部方法为 async def。
使用 async with 自动管理连接/游标生命周期，修复了同步版的连接泄漏和 rollback 缺失问题。

迁移指南:
    1. main.py 的 lifespan 中创建 AsyncDatabaseManager 实例
    2. 通过 app.state.db_manager 注入到各 Service
    3. Service 中所有 db_manager 调用前加 await
"""
import json
import logging
import secrets
from contextlib import asynccontextmanager
from datetime import UTC, datetime, date, timedelta
from ipaddress import IPv6Address, ip_address
from typing import Optional, Dict, Any, List

import asyncmy
from db_config import DB_CONFIG
from stock_ai_system.trading_utils import shanghai_now

# 统一新闻跨源去重代表行排序（列表与统计查询严格共用，确保口径 100% 一致）
_UNIFIED_DEDUP_ORDER_BY = (
    "(heat IS NULL) ASC, "
    "(JSON_LENGTH(COALESCE(stocks_json, JSON_ARRAY())) = 0) ASC, "
    "publish_time DESC, "
    "id DESC"
)

_REFERRAL_CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
DEFAULT_REFERRAL_CONFIG: Dict[str, Any] = {
    "enabled": True,
    "inviter_reward_days": 7,
    "invitee_reward_days": 3,
    "max_rewards_per_user": 12,
    "ip_daily_limit": 2,
    "inviter_cooldown_hours": 24,
    "bind_grace_hours": 24,
    "gift_vip3_daily_quota": 20,
}

logger = logging.getLogger(__name__)
logging.getLogger("asyncmy").setLevel(logging.ERROR)

# 模块级引用，由 main.py 的 lifespan 初始化
_async_db_manager: "AsyncDatabaseManager" = None


def get_async_db() -> "AsyncDatabaseManager":
    """获取全局异步数据库管理器"""
    if _async_db_manager is None:
        raise RuntimeError("AsyncDatabaseManager 尚未初始化，请确认应用已启动")
    return _async_db_manager


async def init_async_db(**kwargs) -> "AsyncDatabaseManager":
    """初始化全局异步数据库管理器（由 lifespan 调用）"""
    global _async_db_manager
    _async_db_manager = await AsyncDatabaseManager.create(**kwargs)
    return _async_db_manager


async def close_async_db():
    """关闭全局异步数据库管理器（由 lifespan 调用）"""
    global _async_db_manager
    if _async_db_manager:
        await _async_db_manager.close()
        _async_db_manager = None


class AsyncDatabaseManager:
    """异步数据库管理器 — 基于 asyncmy 连接池"""

    def __init__(self, pool: asyncmy.Pool):
        self.pool = pool
        self.config = DB_CONFIG

    # ── 工厂方法 ──────────────────────────────────────────

    @classmethod
    async def create(
        cls,
        host: str = None,
        port: int = None,
        user: str = None,
        password: str = None,
        database: str = None,
        minsize: int = 5,
        maxsize: int = 50,
    ) -> "AsyncDatabaseManager":
        """创建连接池并返回管理器实例"""
        pool = await asyncmy.create_pool(
            host=host or DB_CONFIG["host"],
            port=port or DB_CONFIG["port"],
            user=user or DB_CONFIG["user"],
            password=password or DB_CONFIG["password"],
            database=database or DB_CONFIG["database"],
            charset=DB_CONFIG.get("charset", "utf8mb4"),
            minsize=minsize,
            maxsize=maxsize,
            pool_recycle=1800,
            connect_timeout=10,
            echo=False,
            autocommit=True,
        )
        logger.info(f"异步数据库连接池已创建 (host={host or DB_CONFIG['host']}, "
                     f"pool={minsize}-{maxsize})")
        return cls(pool)

    async def close(self):
        """关闭连接池"""
        if self.pool:
            self.pool.close()
            await self.pool.wait_closed()
            logger.info("数据库连接池已关闭")

    # ── 初始化 ──────────────────────────────────────────

    async def init_database(self) -> bool:
        """初始化数据库和表结构"""
        try:
            logger.info("开始执行 init_database: 创建 pool_for_init")
            # 先创建数据库（用独立连接）
            conn_for_init = await asyncmy.connect(
                host=self.config["host"],
                port=self.config["port"],
                user=self.config["user"],
                password=self.config["password"],
                charset="utf8mb4",
                connect_timeout=10,
            )
            try:
                logger.info("conn_for_init 创建成功，准备检查并创建数据库")
                async with conn_for_init.cursor(asyncmy.cursors.DictCursor) as cursor:
                    # 检查是否存在，避免触发 Schema Metadata Lock
                    await cursor.execute(f"SHOW DATABASES LIKE '{self.config['database']}'")
                    db_exists = await cursor.fetchone()
                    if not db_exists:
                        await cursor.execute(
                            f"CREATE DATABASE IF NOT EXISTS `{self.config['database']}` "
                            f"CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                        )
            finally:
                logger.info("数据库检查完毕，准备关闭 conn_for_init")
                conn_for_init.close()
            logger.info("conn_for_init 已关闭，准备创建表结构")

            # 创建表（用已有的连接池）
            async with self.pool.acquire() as conn:
                logger.info("已获取连接池连接，准备执行 _create_tables")
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await self._create_tables(cursor)
                    logger.info("_create_tables 执行完毕，准备执行 ALTER TABLE 迁移")
                    # 迁移: 为已有表添加 north_trend_json 列
                    try:
                        # 先检查列是否存在，避免触发 Table Metadata Lock
                        await cursor.execute(
                            "SELECT COUNT(*) as cnt FROM information_schema.COLUMNS "
                            "WHERE TABLE_SCHEMA=%s AND TABLE_NAME='market_volume_data' "
                            "AND COLUMN_NAME='north_trend_json'", 
                            (self.config['database'],)
                        )
                        res = await cursor.fetchone()
                        if res and res['cnt'] == 0:
                            await cursor.execute(
                                "ALTER TABLE market_volume_data "
                                "ADD COLUMN north_trend_json JSON NULL "
                                "AFTER main_net"
                            )
                            logger.info("已添加 market_volume_data.north_trend_json 列")
                    except Exception as e:
                        logger.warning(f"ALTER TABLE 检查失败 (market_volume_data): {e}")

                    # 迁移: 为 users 表添加 7 天试用特权控制列
                    try:
                        await cursor.execute(
                            "SELECT COUNT(*) as cnt FROM information_schema.COLUMNS "
                            "WHERE TABLE_SCHEMA=%s AND TABLE_NAME='users' "
                            "AND COLUMN_NAME='trial_vip_level'", 
                            (self.config['database'],)
                        )
                        res = await cursor.fetchone()
                        if res and res['cnt'] == 0:
                            await cursor.execute(
                                "ALTER TABLE users "
                                "ADD COLUMN trial_vip_level TINYINT DEFAULT 0 COMMENT '试用VIP等级，用于7天全功能体验' AFTER vip_expire_at, "
                                "ADD COLUMN trial_expire_at DATETIME NULL COMMENT '试用特权到期时间' AFTER trial_vip_level, "
                                "ADD COLUMN trial_claimed TINYINT(1) DEFAULT 0 COMMENT '防薅羊毛标记：0未体验，1已体验' AFTER trial_expire_at"
                            )
                            logger.info("已添加 users 试用权限控制列 (trial_vip_level, trial_expire_at, trial_claimed)")
                    except Exception as e:
                        logger.warning(f"ALTER TABLE 检查失败 (users): {e}")
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"初始化数据库错误: {e}")
            return False

    async def _create_tables(self, cursor):
        await cursor.execute("""
            CREATE TABLE IF NOT EXISTS leader_analysis_snapshots (
                trade_date DATE NOT NULL,
                dataset VARCHAR(48) NOT NULL,
                as_of DATETIME(6) NOT NULL,
                is_final BOOLEAN NOT NULL DEFAULT FALSE,
                payload JSON NOT NULL,
                PRIMARY KEY (dataset, trade_date),
                INDEX idx_leader_snapshot_date (trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        """创建所有表结构"""
        tables_sql = [
            # --- 分时数据表 ---
            """CREATE TABLE IF NOT EXISTS index_intraday_data (
                id INT AUTO_INCREMENT PRIMARY KEY,
                index_name VARCHAR(50) NOT NULL,
                trade_date DATE NOT NULL,
                trade_time TIME NOT NULL,
                open_price DECIMAL(10, 2), high_price DECIMAL(10, 2),
                low_price DECIMAL(10, 2), close_price DECIMAL(10, 2),
                volume BIGINT, amount DECIMAL(15, 2),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_index_datetime (index_name, trade_date, trade_time),
                INDEX idx_index_date (index_name, trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- QMT 分时数据表 ---
            """CREATE TABLE IF NOT EXISTS qmt_intraday_data (
                id INT AUTO_INCREMENT PRIMARY KEY,
                symbol VARCHAR(20) NOT NULL, index_name VARCHAR(50),
                trade_date DATE NOT NULL, trade_time TIME NOT NULL,
                open_price DECIMAL(12, 4), high_price DECIMAL(12, 4),
                low_price DECIMAL(12, 4), close_price DECIMAL(12, 4),
                volume BIGINT, amount DECIMAL(20, 2), period VARCHAR(10),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_symbol_date_time (symbol, trade_date, trade_time, period),
                INDEX idx_symbol_date (symbol, trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- QMT 全市场指标表 ---
            """CREATE TABLE IF NOT EXISTS qmt_market_metrics (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL, trade_time DATETIME NOT NULL,
                total_amount DECIMAL(20, 2), up_count INT, down_count INT,
                flat_count INT, limit_up_count INT, limit_down_count INT,
                sentiment_score DECIMAL(5, 2), avg_limit_up_strength DECIMAL(10, 4),
                distribution_json JSON, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_trade_datetime (trade_date, trade_time),
                INDEX idx_trade_date (trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 市场涨跌分布表 ---
            """CREATE TABLE IF NOT EXISTS market_distribution (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL, trade_time DATETIME NOT NULL,
                data_source VARCHAR(50), total_stocks INT,
                limit_down INT, down_5_to_limit INT, down_1_to_5 INT,
                down_0_to_1 INT, flat INT, up_0_to_1 INT, up_1_to_5 INT,
                up_5_to_limit INT, limit_up INT, total_up INT, total_down INT,
                total_flat INT, up_ratio DECIMAL(5, 2), down_ratio DECIMAL(5, 2),
                flat_ratio DECIMAL(5, 2), created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_trade_datetime (trade_date, trade_time),
                INDEX idx_trade_date (trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 市场情绪表 ---
            """CREATE TABLE IF NOT EXISTS market_sentiment (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL, trade_time DATETIME NOT NULL,
                data_source VARCHAR(50), sentiment_score DECIMAL(5, 1),
                yesterday_avg_change DECIMAL(10, 2), max_continuous_board INT,
                limit_up_count INT, limit_down_count INT,
                continuous_board_rate DECIMAL(5, 2), bomb_rate DECIMAL(5, 2),
                yesterday_up_count INT, yesterday_down_count INT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_trade_datetime (trade_date, trade_time),
                INDEX idx_trade_date (trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 涨跌停分时数据表 ---
            """CREATE TABLE IF NOT EXISTS limit_timeseries (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL, time_point TIME NOT NULL,
                limit_up_count INT, limit_down_count INT,
                average_price DECIMAL(12, 4) DEFAULT 0,
                up_count INT DEFAULT 0, down_5_count INT DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_date_time (trade_date, time_point),
                INDEX idx_trade_date (trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 涨停板统计数据表 ---
            """CREATE TABLE IF NOT EXISTS limit_board_statistics (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL, trade_time DATETIME NOT NULL,
                data_source VARCHAR(50), bomb_rate DECIMAL(5, 2),
                seal_amount DECIMAL(15, 2), max_board_stock VARCHAR(50),
                max_board_count INT, max_board_change DECIMAL(10, 2),
                one_board INT, two_board INT, three_board INT, high_board INT,
                one_board_rate DECIMAL(5, 2), two_board_rate DECIMAL(5, 2),
                three_board_rate DECIMAL(5, 2), high_board_rate DECIMAL(5, 2),
                limit_up_count INT, bomb_count INT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_trade_datetime (trade_date, trade_time),
                INDEX idx_trade_date (trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 热点追踪(财联社电报) ---
            """CREATE TABLE IF NOT EXISTS hot_tomorrow_news (
                id INT AUTO_INCREMENT PRIMARY KEY,
                news_id VARCHAR(50) NOT NULL,
                date DATE NOT NULL,
                time DATETIME NOT NULL,
                title VARCHAR(255) NOT NULL,
                content TEXT,
                heat DECIMAL(10, 2) DEFAULT 0,
                fires INT DEFAULT 1,
                source VARCHAR(50) DEFAULT '财联社',
                stock_list JSON,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_news_id (news_id),
                INDEX idx_date (date),
                INDEX idx_heat (heat)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 每日涨停股完整明细表 ---
            """CREATE TABLE IF NOT EXISTS limit_up_stocks (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL, trade_time DATETIME NOT NULL,
                data_source VARCHAR(50), code VARCHAR(20) NOT NULL,
                name VARCHAR(50) NOT NULL, latest_price DECIMAL(12, 2),
                change_pct DECIMAL(10, 2), first_limit_time VARCHAR(20),
                last_limit_time VARCHAR(20), open_times INT DEFAULT 0,
                board_count INT DEFAULT 1, limit_stat VARCHAR(100),
                turnover_rate DECIMAL(10, 2), amount DECIMAL(20, 2),
                seal_amount DECIMAL(20, 2), circulation_value DECIMAL(20, 2),
                industry VARCHAR(100), reason VARCHAR(500), raw_json TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_limit_stock_date_code (trade_date, code),
                INDEX idx_limit_trade_date (trade_date),
                INDEX idx_limit_board_count (trade_date, board_count),
                INDEX idx_limit_industry (trade_date, industry),
                INDEX idx_limit_code_date (code, trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 打板效应数据表 ---
            """CREATE TABLE IF NOT EXISTS limit_board_effect (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL, trade_time DATETIME NOT NULL,
                data_source VARCHAR(50), non_yizi_count INT,
                success_rate DECIMAL(5, 2), profit_rate DECIMAL(10, 2),
                comprehensive_score DECIMAL(5, 1),
                dist_down_10 INT, dist_down_8 INT, dist_down_6 INT,
                dist_down_4 INT, dist_down_2 INT, dist_flat INT,
                dist_up_2 INT, dist_up_4 INT, dist_up_6 INT,
                dist_up_8 INT, dist_up_10 INT, success_count INT, total_count INT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_trade_datetime (trade_date, trade_time),
                INDEX idx_trade_date (trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 热点题材板块数据表 ---
            """CREATE TABLE IF NOT EXISTS hot_sectors (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL, trade_time DATETIME NOT NULL,
                data_source VARCHAR(50), sector_name VARCHAR(100) NOT NULL,
                concept_code VARCHAR(20), avg_change DECIMAL(10, 2),
                limit_up_count INT, leader_stock VARCHAR(50),
                leader_code VARCHAR(20), leader_change DECIMAL(10, 2),
                strength VARCHAR(20), stock_count INT, `rank` INT,
                up_count INT, down_count INT,
                net_money_flow DECIMAL(20, 2), turnover DECIMAL(20, 2),
                main_inflow DECIMAL(20, 2) DEFAULT 0,
                main_outflow DECIMAL(20, 2) DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_trade_sector (trade_date, trade_time, sector_name),
                INDEX idx_trade_date (trade_date),
                INDEX idx_strength (strength),
                INDEX idx_avg_change (avg_change)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 概念板块每日完整快照 ---
            """CREATE TABLE IF NOT EXISTS concept_board_daily (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL, sector_code VARCHAR(20) NOT NULL,
                sector_name VARCHAR(100) NOT NULL, `rank` INT DEFAULT 0,
                change_pct DECIMAL(10, 2) DEFAULT 0,
                five_day_change DECIMAL(10, 2) DEFAULT 0,
                ten_day_change DECIMAL(10, 2) DEFAULT 0,
                board_index DECIMAL(15, 2) DEFAULT 0,
                up_count INT DEFAULT 0, down_count INT DEFAULT 0,
                limit_up_count INT DEFAULT 0,
                leader_stock VARCHAR(50) DEFAULT '', leader_code VARCHAR(20) DEFAULT '',
                leader_change DECIMAL(10, 2) DEFAULT 0,
                laggard_stock VARCHAR(50) DEFAULT '', laggard_code VARCHAR(20) DEFAULT '',
                laggard_change DECIMAL(10, 2) DEFAULT 0,
                net_money_flow DECIMAL(20, 2) DEFAULT 0,
                main_inflow DECIMAL(20, 2) DEFAULT 0,
                main_outflow DECIMAL(20, 2) DEFAULT 0,
                five_day_flow DECIMAL(20, 2) DEFAULT 0,
                ten_day_flow DECIMAL(20, 2) DEFAULT 0,
                turnover DECIMAL(20, 2) DEFAULT 0,
                stock_count INT DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_date_code (trade_date, sector_code),
                INDEX idx_trade_date (trade_date),
                INDEX idx_change (trade_date, change_pct)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 板块领涨/领跌股明细表 ---
            """CREATE TABLE IF NOT EXISTS board_leader_stocks (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL, board_code VARCHAR(20) NOT NULL,
                stock_code VARCHAR(20) NOT NULL, stock_name VARCHAR(50) NOT NULL,
                change_pct DECIMAL(10, 2) DEFAULT 0,
                stock_type ENUM('leader','laggard') NOT NULL,
                sort_order TINYINT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_date_board_type_order (trade_date, board_code, stock_type, sort_order),
                INDEX idx_date_board (trade_date, board_code)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 板块分钟分时缓存（资金博弈图）---
            """CREATE TABLE IF NOT EXISTS theme_constituent_snapshots (
                board_code VARCHAR(10) NOT NULL,
                is_partial TINYINT NOT NULL,
                trade_date DATE NOT NULL,
                captured_at DATETIME(6) NOT NULL,
                stock_codes JSON NOT NULL,
                payload JSON NOT NULL,
                PRIMARY KEY (board_code, is_partial),
                KEY idx_theme_constituent_date (trade_date, is_partial)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
            """CREATE TABLE IF NOT EXISTS board_intraday_cache (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL,
                board_code VARCHAR(20) NOT NULL,
                sector_name VARCHAR(100) NOT NULL,
                data_type VARCHAR(32) NOT NULL,
                data_json JSON NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                UNIQUE KEY uk_date_code_type (trade_date, board_code, data_type),
                INDEX idx_trade_date (trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 首页盘面总结与市场快照 ---
            """CREATE TABLE IF NOT EXISTS market_daily_ai_brief (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL COMMENT '生成日期',
                session_window VARCHAR(16) NOT NULL COMMENT '时段窗口: pre/midday/post',
                summary_json LONGTEXT NOT NULL COMMENT 'AI总结JSON',
                source_snapshot_date VARCHAR(32) DEFAULT '' COMMENT '底层客观快照日期',
                model_name VARCHAR(64) DEFAULT '' COMMENT '生成模型名',
                generated_at DATETIME NOT NULL COMMENT '生成时间',
                updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                UNIQUE KEY uk_trade_date_window (trade_date, session_window),
                INDEX idx_generated_at (generated_at)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='首页今日30秒AI盘面总结'""",
            """CREATE TABLE IF NOT EXISTS market_analysis_daily_cache (
                trade_date DATE PRIMARY KEY,
                data_json LONGTEXT NOT NULL,
                has_fund8 TINYINT(1) DEFAULT 0,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
            """CREATE TABLE IF NOT EXISTS industry_panorama_cache (
                cache_key VARCHAR(64) PRIMARY KEY,
                data_json LONGTEXT NOT NULL,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 市场成交额和资金流向数据表 ---
            """CREATE TABLE IF NOT EXISTS market_volume_data (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL, trade_time DATETIME NOT NULL,
                data_source VARCHAR(50), sh_volume DECIMAL(15, 2),
                sz_volume DECIMAL(15, 2), total_volume DECIMAL(15, 2),
                yesterday_volume DECIMAL(15, 2), volume_change DECIMAL(15, 2),
                volume_change_pct DECIMAL(10, 2), sh_connect_net DECIMAL(15, 2),
                sz_connect_net DECIMAL(15, 2), north_net DECIMAL(15, 2),
                main_net DECIMAL(15, 2), north_trend_json JSON,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_trade_datetime (trade_date, trade_time),
                INDEX idx_trade_date (trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 成交额趋势数据表 ---
            """CREATE TABLE IF NOT EXISTS volume_trend_data (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL,
                sh_volume DECIMAL(15, 2), sz_volume DECIMAL(15, 2),
                total_volume DECIMAL(15, 2), created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_trade_date (trade_date),
                INDEX idx_trade_date (trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 新闻概览数据表 ---
            """CREATE TABLE IF NOT EXISTS news_overview (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL, total_count INT DEFAULT 0,
                positive_count INT DEFAULT 0, neutral_count INT DEFAULT 0,
                negative_count INT DEFAULT 0, positive_pct DECIMAL(5,1) DEFAULT 0,
                neutral_pct DECIMAL(5,1) DEFAULT 0, negative_pct DECIMAL(5,1) DEFAULT 0,
                keywords_json JSON, top_negative_json JSON, trend_json JSON,
                ai_analysis_json JSON, ai_keywords_json JSON,
                update_time DATETIME, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_trade_date (trade_date),
                INDEX idx_trade_date (trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 新闻列表数据表 ---
            """CREATE TABLE IF NOT EXISTS news_list (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL, title VARCHAR(500) NOT NULL,
                content TEXT, source VARCHAR(100), publish_time VARCHAR(50),
                url VARCHAR(500), sentiment VARCHAR(20) DEFAULT 'neutral',
                sentiment_score DECIMAL(5,3) DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_trade_date (trade_date), INDEX idx_sentiment (sentiment),
                UNIQUE KEY uk_title_date (title(200), trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 北向资金净流入数据表 ---
            """CREATE TABLE IF NOT EXISTS north_flow_data (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL, north_net DECIMAL(15,4) DEFAULT 0,
                sh_net DECIMAL(15,4) DEFAULT 0, sz_net DECIMAL(15,4) DEFAULT 0,
                north_buy DECIMAL(15,4) DEFAULT 0, north_sell DECIMAL(15,4) DEFAULT 0,
                data_source VARCHAR(50), created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_trade_date (trade_date),
                INDEX idx_trade_date (trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 核心龙头表 ---
            """CREATE TABLE IF NOT EXISTS core_leader (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL, trade_time DATETIME NOT NULL,
                `rank` INT DEFAULT 0, code VARCHAR(20) NOT NULL,
                name VARCHAR(50) NOT NULL, change_pct DECIMAL(8,2) DEFAULT 0,
                board_count INT DEFAULT 1, seal_time VARCHAR(20),
                turnover DECIMAL(15,2), market_cap DECIMAL(15,2),
                turnover_rate DECIMAL(8,2), title_stats VARCHAR(100),
                industry VARCHAR(100), latest_price DECIMAL(10,2),
                is_yizi TINYINT(1) DEFAULT 0, is_new_high TINYINT(1) DEFAULT 0,
                score DECIMAL(5,1) DEFAULT 0, leader_type VARCHAR(20),
                label VARCHAR(50), theme VARCHAR(20), total_limit_up INT DEFAULT 0,
                review TEXT, data_source VARCHAR(50) DEFAULT '东方财富',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_trade_date (trade_date),
                INDEX idx_rank (trade_date, `rank`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 龙虎榜数据表 ---
            """CREATE TABLE IF NOT EXISTS lhb_detail (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL, `index` INT NOT NULL,
                code VARCHAR(20) NOT NULL, name VARCHAR(50) NOT NULL,
                analysis VARCHAR(500) DEFAULT NULL, close_price DECIMAL(10,2) DEFAULT NULL,
                change_pct DECIMAL(10,4) DEFAULT NULL, net_buy_amount DECIMAL(20,2) DEFAULT NULL,
                buy_amount DECIMAL(20,2) DEFAULT NULL, sell_amount DECIMAL(20,2) DEFAULT NULL,
                lhb_turnover DECIMAL(20,2) DEFAULT NULL, market_turnover DECIMAL(20,2) DEFAULT NULL,
                net_buy_ratio DECIMAL(10,4) DEFAULT NULL, turnover_ratio DECIMAL(10,4) DEFAULT NULL,
                turnover_rate DECIMAL(10,4) DEFAULT NULL,
                circulating_market_cap DECIMAL(25,2) DEFAULT NULL,
                reason VARCHAR(500) DEFAULT NULL,
                post_1d DECIMAL(10,4) DEFAULT NULL, post_2d DECIMAL(10,4) DEFAULT NULL,
                post_5d DECIMAL(10,4) DEFAULT NULL, post_10d DECIMAL(10,4) DEFAULT NULL,
                buy_seats JSON DEFAULT NULL, sell_seats JSON DEFAULT NULL,
                max_buy_amount DECIMAL(20,2) DEFAULT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_date_code_reason (trade_date, code, reason(100)),
                INDEX idx_trade_date (trade_date), INDEX idx_code (code)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 龙虎榜营业部列表表 ---
            """CREATE TABLE IF NOT EXISTS lhb_yyb_list (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL, yyb_code VARCHAR(50) NOT NULL,
                yyb_name VARCHAR(100) NOT NULL,
                buy_stock_count INT DEFAULT 0, sell_stock_count INT DEFAULT 0,
                buy_amount DECIMAL(20,2) DEFAULT NULL, sell_amount DECIMAL(20,2) DEFAULT NULL,
                net_amount DECIMAL(20,2) DEFAULT NULL, buy_stocks TEXT DEFAULT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_date_code (trade_date, yyb_code),
                INDEX idx_trade_date (trade_date), INDEX idx_yyb_name (yyb_name)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 龙虎榜营业部明细表 ---
            """CREATE TABLE IF NOT EXISTS lhb_yyb_detail (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL, yyb_code VARCHAR(50) NOT NULL,
                yyb_name VARCHAR(100) NOT NULL, yyb_short_name VARCHAR(50) DEFAULT NULL,
                stock_code VARCHAR(20) NOT NULL, stock_name VARCHAR(50) DEFAULT NULL,
                change_pct DECIMAL(10,4) DEFAULT NULL,
                buy_amount DECIMAL(20,2) DEFAULT NULL, sell_amount DECIMAL(20,2) DEFAULT NULL,
                net_amount DECIMAL(20,2) DEFAULT NULL, reason VARCHAR(500) DEFAULT NULL,
                post_1d DECIMAL(10,4) DEFAULT NULL, post_2d DECIMAL(10,4) DEFAULT NULL,
                post_3d DECIMAL(10,4) DEFAULT NULL, post_5d DECIMAL(10,4) DEFAULT NULL,
                post_10d DECIMAL(10,4) DEFAULT NULL, post_20d DECIMAL(10,4) DEFAULT NULL,
                post_30d DECIMAL(10,4) DEFAULT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_date_code_stock_reason (trade_date, yyb_code, stock_code, reason(100)),
                INDEX idx_trade_date (trade_date), INDEX idx_yyb_code (yyb_code),
                INDEX idx_stock_code (stock_code)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 个股龙虎榜前五席位明细表 ---
            """CREATE TABLE IF NOT EXISTS lhb_stock_seats (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL,
                stock_code VARCHAR(20) NOT NULL,
                trade_id VARCHAR(32) NOT NULL DEFAULT '',
                side ENUM('BUY', 'SELL') NOT NULL,
                seat_rank INT NOT NULL DEFAULT 1,
                yyb_code VARCHAR(50) NOT NULL DEFAULT '',
                yyb_name VARCHAR(150) NOT NULL,
                buy_amount DECIMAL(20,2) DEFAULT NULL,
                sell_amount DECIMAL(20,2) DEFAULT NULL,
                net_amount DECIMAL(20,2) DEFAULT NULL,
                buy_ratio DECIMAL(10,4) DEFAULT NULL,
                sell_ratio DECIMAL(10,4) DEFAULT NULL,
                explanation VARCHAR(500) DEFAULT NULL,
                source VARCHAR(32) NOT NULL DEFAULT 'eastmoney',
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                UNIQUE KEY uk_seat (trade_date, stock_code, trade_id, side, seat_rank, yyb_code),
                INDEX idx_stock_date (stock_code, trade_date),
                INDEX idx_trade_date (trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 龙虎榜机构买卖每日明细表 ---
            """CREATE TABLE IF NOT EXISTS lhb_jg_detail (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL,
                code VARCHAR(20) NOT NULL,
                name VARCHAR(50) NOT NULL,
                market VARCHAR(32) DEFAULT NULL,
                close_price DECIMAL(10,2) DEFAULT NULL,
                change_pct DECIMAL(10,4) DEFAULT NULL,
                buy_org_count INT DEFAULT NULL,
                sell_org_count INT DEFAULT NULL,
                buy_amount DECIMAL(20,2) DEFAULT NULL,
                sell_amount DECIMAL(20,2) DEFAULT NULL,
                net_buy_amount DECIMAL(20,2) DEFAULT NULL,
                market_turnover DECIMAL(20,2) DEFAULT NULL,
                net_ratio DECIMAL(10,4) DEFAULT NULL,
                turnover_rate DECIMAL(10,4) DEFAULT NULL,
                circulating_market_cap DECIMAL(25,2) DEFAULT NULL,
                reason VARCHAR(500) DEFAULT NULL,
                post_1d DECIMAL(10,4) DEFAULT NULL,
                post_2d DECIMAL(10,4) DEFAULT NULL,
                post_3d DECIMAL(10,4) DEFAULT NULL,
                post_5d DECIMAL(10,4) DEFAULT NULL,
                post_10d DECIMAL(10,4) DEFAULT NULL,
                source VARCHAR(32) NOT NULL DEFAULT 'eastmoney',
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                UNIQUE KEY uk_jg_date_code_reason (trade_date, code, reason(100)),
                INDEX idx_jg_date (trade_date),
                INDEX idx_jg_code (code)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 龙虎榜数据集采集状态与覆盖率元表 ---
            """CREATE TABLE IF NOT EXISTS lhb_dataset_status (
                dataset VARCHAR(64) NOT NULL,
                trade_date DATE NOT NULL,
                status VARCHAR(32) NOT NULL,
                record_count INT NOT NULL DEFAULT 0,
                unique_stock_count INT NOT NULL DEFAULT 0,
                expected_count INT DEFAULT NULL,
                coverage_ratio DECIMAL(6,4) DEFAULT NULL,
                source VARCHAR(32) NOT NULL DEFAULT 'eastmoney',
                last_success_at DATETIME DEFAULT NULL,
                error_message VARCHAR(500) DEFAULT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                PRIMARY KEY (dataset, trade_date),
                INDEX idx_status_date (trade_date, dataset)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 龙虎榜滚动周期统计快照表 ---
            """CREATE TABLE IF NOT EXISTS lhb_cycle_snapshot (
                report_name VARCHAR(64) NOT NULL,
                cycle_code VARCHAR(16) NOT NULL,
                as_of_date DATE DEFAULT NULL,
                total_count INT NOT NULL DEFAULT 0,
                payload_json LONGTEXT NOT NULL,
                verified TINYINT(1) NOT NULL DEFAULT 0,
                source VARCHAR(32) NOT NULL DEFAULT 'eastmoney',
                fetched_at DATETIME NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                PRIMARY KEY (report_name, cycle_code)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 个股每日主力资金快照表（支撑自然周累加） ---
            """CREATE TABLE IF NOT EXISTS stock_main_fund_flow_daily (
                trade_date DATE NOT NULL,
                code VARCHAR(10) NOT NULL,
                name VARCHAR(50) NOT NULL,
                market VARCHAR(16) NOT NULL,
                is_st TINYINT(1) NOT NULL DEFAULT 0,
                close_price DECIMAL(12,4) DEFAULT NULL,
                change_pct DECIMAL(10,4) DEFAULT NULL,
                main_net DECIMAL(20,2) DEFAULT NULL,
                main_ratio DECIMAL(10,4) DEFAULT NULL,
                turnover_amount DECIMAL(20,2) DEFAULT NULL,
                source VARCHAR(32) NOT NULL DEFAULT 'eastmoney',
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                PRIMARY KEY (trade_date, code),
                INDEX idx_sff_date_net (trade_date, main_net)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 人气排行榜表 ---
            """CREATE TABLE IF NOT EXISTS popularity_rank (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL, platform VARCHAR(10) NOT NULL,
                `rank` INT DEFAULT 0, code VARCHAR(20) NOT NULL,
                name VARCHAR(50) NOT NULL, price DECIMAL(10,2) DEFAULT 0,
                change_pct DECIMAL(8,2) DEFAULT 0, change_amount DECIMAL(8,2) DEFAULT 0,
                hot_value VARCHAR(20), concept VARCHAR(200),
                reason VARCHAR(500), board_status VARCHAR(50),
                update_time DATETIME, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_pop_date (trade_date, platform),
                INDEX idx_pop_code (code)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 概念映射缓存表 ---
            """CREATE TABLE IF NOT EXISTS stock_concept_map (
                id INT AUTO_INCREMENT PRIMARY KEY,
                code VARCHAR(20) NOT NULL, concept_name VARCHAR(100) NOT NULL,
                update_date DATE NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_code_concept_date (code, concept_name, update_date),
                INDEX idx_code (code), INDEX idx_update_date (update_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 题材趋势缓存表 ---
            """CREATE TABLE IF NOT EXISTS theme_trend_cache (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL,
                period INT NOT NULL DEFAULT 20,
                data_type VARCHAR(20) NOT NULL COMMENT 'scatter/table',
                data_json LONGTEXT NOT NULL COMMENT 'JSON序列化的计算结果',
                total_count INT DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_date_period_type (trade_date, period, data_type),
                INDEX idx_trade_date (trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 题材搜索结果缓存表 ---
            """CREATE TABLE IF NOT EXISTS theme_search_cache (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                keyword VARCHAR(100) NOT NULL COMMENT '搜索关键词',
                trade_date DATE NOT NULL COMMENT '交易日期',
                result_json MEDIUMTEXT NOT NULL COMMENT '搜索结果JSON',
                total_count INT DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_keyword_date (keyword, trade_date),
                INDEX idx_trade_date (trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 封板资金详情缓存表 ---
            """CREATE TABLE IF NOT EXISTS news_limit_stocks_cache (
                trade_date DATE PRIMARY KEY,
                groups_data JSON NOT NULL,
                update_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 市场总涨幅缓存表 ---
            """CREATE TABLE IF NOT EXISTS market_increase_cache (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL,
                period_days INT NOT NULL,
                sub_tab VARCHAR(20) NOT NULL COMMENT 'details/increase',
                data_json LONGTEXT NOT NULL COMMENT 'JSON',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_date_period_tab (trade_date, period_days, sub_tab),
                INDEX idx_trade_date (trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 严重异动监控缓存表 ---
            """CREATE TABLE IF NOT EXISTS anomaly_monitor_cache (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL,
                tab_type VARCHAR(50) NOT NULL COMMENT 'radar_rank/monitor_pool/severe_cards',
                data_json LONGTEXT NOT NULL COMMENT 'JSON数据',
                update_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                UNIQUE KEY uk_date_tab (trade_date, tab_type)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 新闻周期数据表 ---
            """CREATE TABLE IF NOT EXISTS news_cycle_data (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL,
                classified_json LONGTEXT NOT NULL COMMENT 'JSON数据',
                update_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                UNIQUE KEY uk_date (trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 游资统计页面缓存表 ---
            """CREATE TABLE IF NOT EXISTS hot_money_stat_cache (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date VARCHAR(20) NOT NULL,
                period_days INT NOT NULL,
                yyb_code VARCHAR(20) NOT NULL,
                data_type VARCHAR(20) NOT NULL COMMENT 'list/stats/detail',
                data_json LONGTEXT NOT NULL COMMENT 'JSON数据',
                update_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                UNIQUE KEY uk_hot_money_stat (trade_date, period_days, yyb_code, data_type)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 上榜统计页面缓存表 ---
            """CREATE TABLE IF NOT EXISTS listed_stat_cache (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date VARCHAR(20) NOT NULL,
                period_days INT NOT NULL,
                data_type VARCHAR(20) NOT NULL COMMENT 'charts/list',
                data_json LONGTEXT NOT NULL COMMENT 'JSON数据',
                update_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                UNIQUE KEY uk_listed_stat (trade_date, period_days, data_type)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 用户表 ---
            """CREATE TABLE IF NOT EXISTS users (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(50) NOT NULL,
                phone VARCHAR(20) DEFAULT NULL,
                phone_verified_at DATETIME NULL COMMENT '当前手机号最近一次通过短信核验的UTC时间',
                email VARCHAR(100) DEFAULT '',
                password_hash VARCHAR(255) NOT NULL,
                vip_level TINYINT DEFAULT 0 COMMENT '0=普通用户 1=VIP1 2=VIP2 3=VIP3 4=SVIP',
                vip_expire_at DATETIME NULL COMMENT '会员到期时间',
                paid_vip_expire_at DATETIME NULL COMMENT '付费/卡密VIP到期时间(区分赠送体验)',
                paid_vip_verified TINYINT(1) NOT NULL DEFAULT 0,
                trial_vip_level TINYINT DEFAULT 0 COMMENT '试用VIP等级，用于7天全功能体验',
                trial_expire_at DATETIME NULL COMMENT '试用特权到期时间',
                trial_claimed TINYINT(1) DEFAULT 0 COMMENT '防薅羊毛标记：0未体验，1已体验',
                referral_code VARCHAR(16) NULL COMMENT '专属邀请码',
                invited_by_user_id INT NULL COMMENT '推荐人用户ID',
                invited_at DATETIME NULL COMMENT '绑定推荐时间',
                referral_disabled TINYINT(1) NOT NULL DEFAULT 0 COMMENT '拉新资格是否冻结',
                referral_violation_count INT NOT NULL DEFAULT 0 COMMENT '作废违规累计次数',
                is_active TINYINT(1) DEFAULT 1 COMMENT '1=激活 0=禁用',
                failed_attempts TINYINT DEFAULT 0 COMMENT '连续登录失败次数',
                locked_until DATETIME NULL COMMENT '锁定截止时间',
                last_login_at DATETIME NULL COMMENT '最后登录时间',
                session_id VARCHAR(100) DEFAULT NULL COMMENT '当前活动的会话ID',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                UNIQUE KEY uk_username (username),
                UNIQUE KEY uk_phone (phone),
                UNIQUE KEY uk_email (email),
                UNIQUE KEY uk_referral_code (referral_code)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- VIP 会员卡密表 ---
            """CREATE TABLE IF NOT EXISTS vip_cdks (
                id INT AUTO_INCREMENT PRIMARY KEY,
                cdk_code VARCHAR(32) NOT NULL UNIQUE COMMENT '兑换码',
                vip_level TINYINT NOT NULL COMMENT '升级到什么等级',
                duration_days INT NOT NULL COMMENT '增加的天数',
                is_used TINYINT(1) DEFAULT 0 COMMENT '0=未使用, 1=已使用',
                used_by INT DEFAULT NULL COMMENT '核销用户的ID',
                used_at DATETIME NULL COMMENT '核销时间',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_code (cdk_code),
                INDEX idx_cdk_paid_owner (used_by, used_at)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 用户头像二进制存储表 ---
            """CREATE TABLE IF NOT EXISTS user_avatars (
                user_id INT PRIMARY KEY,
                avatar_key VARCHAR(64) NOT NULL,
                content_type VARCHAR(32) NOT NULL,
                image_data MEDIUMBLOB NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                UNIQUE KEY uk_avatar_key (avatar_key)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 板块涨停聚合分析表（涨幅分析页面）---
            """CREATE TABLE IF NOT EXISTS sector_limit_up_analysis (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL,
                sector_code VARCHAR(20) NOT NULL,
                sector_name VARCHAR(100) NOT NULL,
                -- 板块级别（来自 concept_board_daily）
                change_pct DECIMAL(10,2) DEFAULT 0,
                up_count INT DEFAULT 0,
                down_count INT DEFAULT 0,
                stock_count INT DEFAULT 0,
                leader_stock VARCHAR(50) DEFAULT '',
                leader_code VARCHAR(20) DEFAULT '',
                leader_change DECIMAL(10,2) DEFAULT 0,
                turnover DECIMAL(20,2) DEFAULT 0,
                main_net_flow DECIMAL(20,2) DEFAULT 0,
                -- 板块内涨停股聚合（交叉计算）
                limit_up_count INT DEFAULT 0,
                max_increase DECIMAL(10,2) DEFAULT 0,
                min_increase DECIMAL(10,2) DEFAULT 0,
                total_volume DECIMAL(20,2) DEFAULT 0,
                win_rate DECIMAL(5,2) DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_date_sector (trade_date, sector_code),
                INDEX idx_trade_limit (trade_date, limit_up_count DESC)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 龙虎榜与机构净额偏向聚合趋势表 ---
            """CREATE TABLE IF NOT EXISTS lhb_bias_trend (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL,
                sector_json JSON NOT NULL,
                inst_bias_rate DECIMAL(10,2) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_trade_date (trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 上证指数日 K 线 ---
            """CREATE TABLE IF NOT EXISTS sh_index_kline (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL,
                open_price DECIMAL(12,4) DEFAULT 0,
                high_price DECIMAL(12,4) DEFAULT 0,
                low_price DECIMAL(12,4) DEFAULT 0,
                close_price DECIMAL(12,4) DEFAULT 0,
                volume BIGINT DEFAULT 0,
                amount DECIMAL(20,2) DEFAULT 0,
                amplitude DECIMAL(10,4) DEFAULT 0,
                change_pct DECIMAL(10,4) DEFAULT 0,
                change_val DECIMAL(12,4) DEFAULT 0,
                turnover DECIMAL(10,4) DEFAULT 0,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                UNIQUE KEY uk_trade_date (trade_date),
                INDEX idx_trade_date (trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 宏观指标时序（P0: M1/M2/国债/汇率/DXY/PE/PB）---
            """CREATE TABLE IF NOT EXISTS macro_indicator_series (
                id INT AUTO_INCREMENT PRIMARY KEY,
                indicator_key VARCHAR(50) NOT NULL COMMENT '指标键',
                trade_date DATE NOT NULL,
                value DECIMAL(20,6) NOT NULL,
                extra_json JSON NULL COMMENT '附加字段',
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                UNIQUE KEY uk_key_date (indicator_key, trade_date),
                INDEX idx_key_date (indicator_key, trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 个股日 K 线（全市场）---
            """CREATE TABLE IF NOT EXISTS stock_kline_daily (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                code VARCHAR(10) NOT NULL COMMENT '6位股票代码',
                trade_date DATE NOT NULL,
                open_price DECIMAL(12,4) DEFAULT 0,
                high_price DECIMAL(12,4) DEFAULT 0,
                low_price DECIMAL(12,4) DEFAULT 0,
                close_price DECIMAL(12,4) DEFAULT 0,
                volume BIGINT DEFAULT 0 COMMENT '成交量',
                amount DECIMAL(20,2) DEFAULT 0 COMMENT '成交额',
                amplitude DECIMAL(10,4) DEFAULT 0,
                change_pct DECIMAL(10,4) DEFAULT 0,
                change_val DECIMAL(12,4) DEFAULT 0,
                turnover DECIMAL(10,4) DEFAULT 0 COMMENT '换手率',
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                UNIQUE KEY uk_code_date (code, trade_date),
                INDEX idx_code (code),
                INDEX idx_trade_date (trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 概念板块资金分时流向 ---
            """CREATE TABLE IF NOT EXISTS sector_fund_flow_timeseries (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL,
                snapshot_time VARCHAR(10) NOT NULL COMMENT 'e.g. 09:30',
                data_json JSON NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                UNIQUE KEY uk_date_time (trade_date, snapshot_time)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 同花顺热股排行 ---
            """CREATE TABLE IF NOT EXISTS ths_hot_stocks (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL,
                update_time DATETIME NOT NULL,
                type ENUM('hour', 'day') NOT NULL DEFAULT 'hour',
                `rank` INT DEFAULT 0,
                code VARCHAR(20) NOT NULL,
                name VARCHAR(50) NOT NULL,
                tags_json JSON,
                reason TEXT,
                change_rate DECIMAL(10,4) DEFAULT 0,
                heat DECIMAL(15,2) DEFAULT 0,
                raw_json JSON,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_date_time_type_code (trade_date, update_time, type, code),
                INDEX idx_trade_date (trade_date),
                INDEX idx_type (type)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 同花顺热门板块排行 ---
            """CREATE TABLE IF NOT EXISTS ths_hot_sectors (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL,
                update_time DATETIME NOT NULL,
                `rank` INT DEFAULT 0,
                code VARCHAR(20) NOT NULL,
                name VARCHAR(100) NOT NULL,
                tags_json JSON,
                etf_info VARCHAR(100),
                change_rate DECIMAL(10,4) DEFAULT 0,
                heat DECIMAL(15,2) DEFAULT 0,
                raw_json JSON,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_date_time_code (trade_date, update_time, code),
                INDEX idx_trade_date (trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
            # --- 验证码记录表 ---
            """CREATE TABLE IF NOT EXISTS sms_logs (
                id INT AUTO_INCREMENT PRIMARY KEY,
                phone VARCHAR(20) NOT NULL,
                code VARCHAR(10) NOT NULL,
                expires_at DATETIME NOT NULL,
                is_used TINYINT(1) DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_phone (phone)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            """CREATE TABLE IF NOT EXISTS auth_sms_phone_state (
                phone VARCHAR(20) PRIMARY KEY,
                failures SMALLINT UNSIGNED NOT NULL DEFAULT 0,
                failure_until DATETIME NULL
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            """CREATE TABLE IF NOT EXISTS auth_sms_challenges (
                id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
                phone VARCHAR(20) NOT NULL,
                purpose VARCHAR(20) NOT NULL,
                recipient VARCHAR(50) NOT NULL DEFAULT '',
                code_digest CHAR(64) NOT NULL,
                state ENUM('pending', 'sent', 'failed', 'used') NOT NULL DEFAULT 'pending',
                created_at DATETIME NOT NULL,
                expires_at DATETIME NOT NULL,
                INDEX idx_auth_sms_phone_time (phone, created_at),
                INDEX idx_auth_sms_expiry (expires_at)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 产业链图谱：实体表 ---
            """CREATE TABLE IF NOT EXISTS kg_entity (
                id INT AUTO_INCREMENT PRIMARY KEY,
                entity_id VARCHAR(100) NOT NULL,
                name VARCHAR(255) NOT NULL,
                type ENUM('Company', 'Industry', 'Product') NOT NULL,
                code VARCHAR(20) DEFAULT NULL COMMENT '股票代码',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_entity_id (entity_id),
                INDEX idx_name (name),
                INDEX idx_type (type)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 产业链图谱：关系表 ---
            """CREATE TABLE IF NOT EXISTS kg_relation (
                id INT AUTO_INCREMENT PRIMARY KEY,
                source_id VARCHAR(100) NOT NULL,
                source_name VARCHAR(255) NOT NULL,
                target_id VARCHAR(100) NOT NULL,
                target_name VARCHAR(255) NOT NULL,
                relation_type VARCHAR(50) NOT NULL COMMENT 'e.g. Upstream_Material, Downstream_Product, Belongs_To, Main_Product',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_relation (source_id, target_id, relation_type),
                INDEX idx_source (source_name),
                INDEX idx_target (target_name),
                INDEX idx_relation_type (relation_type)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 资金快讯要闻：按来源分桶的条目（独立于词云/热点追踪） ---
            """CREATE TABLE IF NOT EXISTS flash_news_item (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                source VARCHAR(32) NOT NULL COMMENT 'jin10/cls/wscn/sina/xueqiu/kr36',
                external_id VARCHAR(128) NOT NULL,
                title VARCHAR(512) NOT NULL DEFAULT '',
                content TEXT,
                url VARCHAR(1024) DEFAULT '',
                publish_time DATETIME NULL,
                stocks_json JSON,
                extra_json JSON,
                fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_source_ext (source, external_id),
                INDEX idx_source_time (source, publish_time)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 资金快讯要闻：每源抓取状态，供列头展示 ---
            """CREATE TABLE IF NOT EXISTS flash_news_source_state (
                source VARCHAR(32) PRIMARY KEY,
                status VARCHAR(32) NOT NULL DEFAULT 'empty',
                last_ok_at DATETIME NULL,
                last_error VARCHAR(500) DEFAULT '',
                last_count INT DEFAULT 0,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 统一新闻引擎：单一权威主表（承接快讯/资讯/电报/UGC/热榜全量源） ---
            """CREATE TABLE IF NOT EXISTS unified_news_item (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                source VARCHAR(32) NOT NULL COMMENT 'jin10/cls/wscn/sina/xueqiu/kr36/futu/ths/em/cx',
                channel VARCHAR(32) NOT NULL DEFAULT 'default' COMMENT 'live/article/hot_rank/ugc/a-stock/global/default',
                content_type VARCHAR(16) NOT NULL DEFAULT 'flash' COMMENT 'flash/article/hot_rank/ugc',
                include_in_stats TINYINT(1) NOT NULL DEFAULT 1 COMMENT '1=纳入正式舆情/词云/AI/周期统计',
                external_id VARCHAR(128) NOT NULL,
                title VARCHAR(512) NOT NULL DEFAULT '',
                title_hash CHAR(32) NOT NULL COMMENT '归一化标题指纹，供下游跨源去重',
                content TEXT,
                url VARCHAR(1024) DEFAULT '',
                publish_time DATETIME NOT NULL COMMENT 'Asia/Shanghai',
                trade_date DATE NOT NULL COMMENT 'Asia/Shanghai 日期',
                heat DECIMAL(10, 2) DEFAULT NULL COMMENT '官方阅读热度（仅真实有值来源写入）',
                fires INT DEFAULT NULL COMMENT '热度等级（仅真实有值来源写入）',
                stocks_json JSON,
                sentiment VARCHAR(16) NOT NULL DEFAULT 'neutral',
                sentiment_score DECIMAL(5, 3) NOT NULL DEFAULT 0.000,
                extra_json JSON,
                fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_source_ext (source, external_id),
                INDEX idx_source_time (source, publish_time),
                INDEX idx_date_stats_time (trade_date, include_in_stats, publish_time),
                INDEX idx_title_hash_date (title_hash, trade_date),
                INDEX idx_date_sentiment (trade_date, sentiment)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='统一新闻数据源主表'""",

            # --- 统一新闻引擎：适配器健康与防抖状态表 ---
            """CREATE TABLE IF NOT EXISTS news_source_state (
                adapter_key VARCHAR(32) PRIMARY KEY COMMENT '调度适配器标识（如 cls/wscn_live/wscn_article/futu）',
                source VARCHAR(32) NOT NULL COMMENT '归属规范 source',
                status VARCHAR(32) NOT NULL DEFAULT 'empty',
                last_ok_at DATETIME NULL,
                last_error VARCHAR(500) DEFAULT '',
                last_count INT DEFAULT 0,
                latency_ms INT DEFAULT 0,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                INDEX idx_source (source)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='统一新闻数据源抓取状态表'""",

            # --- 用户每日 AI 调用配额 ---
            """CREATE TABLE IF NOT EXISTS ai_user_daily_quota (
                user_id INT NOT NULL,
                quota_date DATE NOT NULL,
                scope VARCHAR(32) NOT NULL DEFAULT 'global',
                used_count INT NOT NULL DEFAULT 0,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                PRIMARY KEY (user_id, quota_date, scope)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='用户每日AI调用原子配额'""",

            # --- 全站每日模型 Token 预算 ---
            """CREATE TABLE IF NOT EXISTS ai_daily_token_budget (
                quota_date DATE PRIMARY KEY,
                committed_tokens BIGINT NOT NULL DEFAULT 0,
                admission_closed BOOLEAN NOT NULL DEFAULT FALSE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            """CREATE TABLE IF NOT EXISTS ai_runtime_config (
                id TINYINT PRIMARY KEY,
                daily_token_limit BIGINT NOT NULL DEFAULT 0,
                vip0_daily_quota INT NOT NULL DEFAULT 5,
                vip1_daily_quota INT NOT NULL DEFAULT 20,
                vip2_daily_quota INT NOT NULL DEFAULT 50,
                vip3_daily_quota INT NOT NULL DEFAULT 100,
                updated_by VARCHAR(64) NOT NULL DEFAULT '',
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='后台可配置AI预算与VIP配额'""",

            # --- 大模型 Token 用量流水表 ---
            """CREATE TABLE IF NOT EXISTS token_usage_logs (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                call_type VARCHAR(64) NOT NULL COMMENT '调用场景',
                model VARCHAR(64) NOT NULL DEFAULT 'mimo-v2.6-flash' COMMENT '模型标识',
                prompt_tokens INT NOT NULL DEFAULT 0 COMMENT '输入Token数',
                completion_tokens INT NOT NULL DEFAULT 0 COMMENT '输出Token数',
                total_tokens INT NOT NULL DEFAULT 0 COMMENT '总Token数',
                cost DECIMAL(12, 6) NOT NULL DEFAULT 0.000000 COMMENT '折算费用(元)',
                operator VARCHAR(64) NOT NULL DEFAULT 'system' COMMENT '操作人或触发来源',
                status VARCHAR(20) NOT NULL DEFAULT 'success' COMMENT '状态',
                duration_ms INT NOT NULL DEFAULT 0 COMMENT '耗时(毫秒)',
                error_message VARCHAR(500) DEFAULT NULL COMMENT '错误信息',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
                INDEX idx_created_at (created_at),
                INDEX idx_call_type (call_type),
                INDEX idx_status (status)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 用户自选股表 ---
            """CREATE TABLE IF NOT EXISTS user_watchlist (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT NOT NULL COMMENT '用户ID',
                stock_code VARCHAR(10) NOT NULL COMMENT '6位股票代码',
                stock_name VARCHAR(50) DEFAULT '' COMMENT '股票名称',
                group_name VARCHAR(30) DEFAULT '主线核心' COMMENT '分组名称',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_user_stock (user_id, stock_code),
                INDEX idx_user_id (user_id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 用户自选板块表 ---
            """CREATE TABLE IF NOT EXISTS user_sector_watchlist (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT NOT NULL COMMENT '用户ID',
                sector_code VARCHAR(20) NOT NULL COMMENT '板块代码',
                sector_name VARCHAR(64) DEFAULT '' COMMENT '板块名称',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_user_sector (user_id, sector_code),
                INDEX idx_user_id (user_id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 国家队宽基 ETF 每日份额与申赎净流入表 ---
            """CREATE TABLE IF NOT EXISTS etf_daily_flow (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL COMMENT '统计日期',
                etf_code VARCHAR(10) NOT NULL COMMENT 'ETF代码',
                etf_name VARCHAR(60) NOT NULL COMMENT 'ETF名称',
                category VARCHAR(30) NOT NULL COMMENT '宽基分类',
                exchange VARCHAR(10) NOT NULL COMMENT 'SSE/SZSE',
                shares DECIMAL(20, 2) NOT NULL COMMENT '基金总份额(份)',
                nav DECIMAL(10, 4) DEFAULT NULL COMMENT '单位净值',
                net_inflow DECIMAL(16, 4) DEFAULT NULL COMMENT '当日申赎净流入(亿元)',
                share_delta DECIMAL(20, 2) DEFAULT NULL,
                flow_status VARCHAR(32) NOT NULL DEFAULT 'legacy',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_date_etf (trade_date, etf_code),
                INDEX idx_trade_date (trade_date),
                INDEX idx_category (category)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 国家队宽基 ETF 日频行情与折溢价表 ---
            """CREATE TABLE IF NOT EXISTS etf_daily_market (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL COMMENT '交易日期',
                etf_code VARCHAR(10) NOT NULL COMMENT 'ETF代码',
                close_price DECIMAL(10, 4) DEFAULT NULL COMMENT '收盘价',
                turnover DECIMAL(20, 2) DEFAULT NULL COMMENT '成交额(元)',
                iopv DECIMAL(10, 4) DEFAULT NULL COMMENT '参考净值IOPV',
                premium_pct DECIMAL(10, 4) DEFAULT NULL COMMENT '折溢价率(%)',
                premium_source VARCHAR(20) DEFAULT NULL COMMENT 'iopv 或 nav',
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                UNIQUE KEY uk_date_etf (trade_date, etf_code),
                INDEX idx_trade_date (trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 国家队研究宽基指数日线表 ---
            """CREATE TABLE IF NOT EXISTS nt_index_daily (
                index_name VARCHAR(30) NOT NULL COMMENT '指数名称',
                trade_date DATE NOT NULL COMMENT '交易日期',
                index_code VARCHAR(16) NOT NULL COMMENT '指数代码',
                close_price DECIMAL(14, 4) NOT NULL COMMENT '收盘点位',
                change_pct DECIMAL(10, 4) DEFAULT NULL COMMENT '涨跌幅(%)',
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                PRIMARY KEY (index_name, trade_date),
                INDEX idx_trade_date (trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            """CREATE TABLE IF NOT EXISTS nt_holding_disclosures (
                holding_kind VARCHAR(10) NOT NULL,
                period_id VARCHAR(16) NOT NULL,
                sec_code VARCHAR(10) NOT NULL,
                period_end DATE NOT NULL,
                period_label VARCHAR(32) NOT NULL,
                pub_date DATE NOT NULL,
                status VARCHAR(20) NOT NULL,
                source_url VARCHAR(255) NOT NULL,
                PRIMARY KEY (holding_kind, period_id, sec_code)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 国家队公开披露持仓表（ETF前十持有人 / 个股十大流通股东） ---
            """CREATE TABLE IF NOT EXISTS nt_public_holdings (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                holding_kind VARCHAR(10) NOT NULL COMMENT 'etf / stock',
                period_id VARCHAR(16) NOT NULL COMMENT '报告期ID，如2025H2/2026Q3',
                period_label VARCHAR(32) NOT NULL COMMENT '报告期中文标签',
                period_end DATE NOT NULL COMMENT '报告期末日期',
                pub_date DATE NOT NULL COMMENT '真实公告披露日',
                sec_code VARCHAR(10) NOT NULL COMMENT '证券代码',
                sec_name VARCHAR(60) NOT NULL COMMENT '证券简称',
                industry VARCHAR(40) NOT NULL DEFAULT '' COMMENT '跟踪指数或所属行业',
                inst_name VARCHAR(32) NOT NULL COMMENT '机构简称',
                raw_holder_name VARCHAR(120) NOT NULL COMMENT '原始披露持有人名称',
                shares_yi DECIMAL(16, 4) DEFAULT NULL COMMENT '持股/持份额(亿股或亿份)',
                ratio_pct DECIMAL(10, 4) DEFAULT NULL COMMENT '占总份额或流通股比例(%)',
                ref_price DECIMAL(12, 4) DEFAULT NULL COMMENT '报告期末参考价格或净值',
                market_value_yi DECIMAL(16, 2) DEFAULT NULL COMMENT '参考市值(亿元)',
                source_url VARCHAR(255) DEFAULT NULL COMMENT '官方披露来源链接',
                shares_a_yi DECIMAL(16,4) DEFAULT NULL,
                shares_h_yi DECIMAL(16,4) DEFAULT NULL,
                valuation_basis VARCHAR(20) DEFAULT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                UNIQUE KEY uk_kind_period_sec_holder (holding_kind, period_id, sec_code, raw_holder_name),
                INDEX idx_kind_pub (holding_kind, pub_date),
                INDEX idx_kind_period (holding_kind, period_id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 用户个性化偏好表（常用直达、最近查看个股、可扩展界面设置，按 user_id 隔离） ---
            """CREATE TABLE IF NOT EXISTS user_preferences (
                user_id INT PRIMARY KEY,
                preferences_json JSON NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

            # --- 推荐拉新关系与奖励流水表 ---
            """CREATE TABLE IF NOT EXISTS referral_records (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                inviter_user_id INT NOT NULL,
                invitee_user_id INT NOT NULL,
                referral_code VARCHAR(16) NOT NULL,
                bind_source VARCHAR(20) NOT NULL DEFAULT 'register' COMMENT 'register|sms|manual_bind',
                status VARCHAR(20) NOT NULL DEFAULT 'pending' COMMENT 'pending|rewarded|revoked|rejected',
                inviter_reward_days INT NOT NULL DEFAULT 0,
                invitee_reward_days INT NOT NULL DEFAULT 0,
                reward_ip VARCHAR(64) NOT NULL DEFAULT '',
                revoke_reason VARCHAR(255) NOT NULL DEFAULT '',
                created_at DATETIME NOT NULL,
                rewarded_at DATETIME NULL,
                revoked_at DATETIME NULL,
                reward_entitlements JSON NULL,
                revoked_by VARCHAR(64) NULL,
                revocation_details JSON NULL,
                UNIQUE KEY uk_invitee (invitee_user_id),
                INDEX idx_inviter_status (inviter_user_id, status),
                INDEX idx_reward_ip_time (reward_ip, rewarded_at)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='推荐关系与奖励流水'""",

            # --- 历史手机号奖励台账表（防换绑/删号重注反复白嫖） ---
            """CREATE TABLE IF NOT EXISTS phone_reward_ledger (
                phone_hmac VARCHAR(64) PRIMARY KEY,
                first_user_id INT NOT NULL,
                trial_granted_at DATETIME NULL,
                referral_rewarded_at DATETIME NULL,
                created_at DATETIME NOT NULL
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='手机号终身奖励防重台账'""",

            # --- 后台推荐活动配置表（单行 id=1） ---
            """CREATE TABLE IF NOT EXISTS referral_config (
                id TINYINT PRIMARY KEY,
                enabled TINYINT(1) NOT NULL DEFAULT 1,
                inviter_reward_days INT NOT NULL DEFAULT 7,
                invitee_reward_days INT NOT NULL DEFAULT 3,
                max_rewards_per_user INT NOT NULL DEFAULT 12,
                ip_daily_limit INT NOT NULL DEFAULT 2,
                inviter_cooldown_hours INT NOT NULL DEFAULT 24,
                bind_grace_hours INT NOT NULL DEFAULT 24,
                gift_vip3_daily_quota INT NOT NULL DEFAULT 20,
                phone_ledger_backfilled_at DATETIME NULL,
                updated_by VARCHAR(64) NOT NULL DEFAULT '',
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='推荐活动与风控配置'""",

            # --- 暗盘资金快照发布批次表 ---
            """CREATE TABLE IF NOT EXISTS dark_pool_batches (
                tab VARCHAR(16) NOT NULL COMMENT '榜单类型: stock/industry/concept',
                trade_date DATE NOT NULL COMMENT '实际交易日',
                active_version BIGINT NOT NULL COMMENT '当前已发布的快照版本号(毫秒时间戳)',
                source_time VARCHAR(16) NOT NULL DEFAULT '' COMMENT '上游最新更新时间 HH:MM:SS',
                fetched_at DATETIME NOT NULL COMMENT '入库时间(Asia/Shanghai)',
                total_expected INT NOT NULL DEFAULT 0 COMMENT '上游声明总条数',
                total_saved INT NOT NULL DEFAULT 0 COMMENT '实际入库去重条数',
                is_final TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否为收盘定稿快照',
                source_name VARCHAR(64) NOT NULL DEFAULT 'eastmoney_darktrade' COMMENT '数据来源标识',
                PRIMARY KEY (tab, trade_date),
                INDEX idx_dp_batch_date (trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='暗盘资金快照发布批次'""",

            # --- 暗盘资金全量明细快照表 ---
            """CREATE TABLE IF NOT EXISTS dark_pool_items (
                tab VARCHAR(16) NOT NULL COMMENT '榜单类型: stock/industry/concept',
                trade_date DATE NOT NULL COMMENT '实际交易日',
                version BIGINT NOT NULL COMMENT '批次版本号',
                code VARCHAR(16) NOT NULL COMMENT '证券/板块代码(保留前导零)',
                market SMALLINT NULL COMMENT '市场标识(0=SZ/BJ,1=SH,90=板块)',
                name VARCHAR(64) NOT NULL COMMENT '名称',
                source_time VARCHAR(16) NULL COMMENT '上游更新时间 HH:MM:SS',
                price DECIMAL(14,4) NULL COMMENT '最新价(元)或板块指数',
                change_pct DECIMAL(10,4) NULL COMMENT '涨跌幅(%)',
                dark_net DECIMAL(20,2) NULL COMMENT '暗盘净额(元)',
                regular_net DECIMAL(20,2) NULL COMMENT '明盘净额(元)',
                main_net DECIMAL(20,2) NULL COMMENT '主力净流入含暗盘(元)',
                activity DECIMAL(10,4) NULL COMMENT '暗盘活跃度(%)',
                inflow_count INT NULL COMMENT '暗盘流入家数(板块)',
                outflow_count INT NULL COMMENT '暗盘流出家数(板块)',
                inflow_ratio DECIMAL(10,4) NULL COMMENT '暗盘流入家数占比(%)(板块)',
                leader_name VARCHAR(64) NULL COMMENT '领涨股名称(板块)',
                leader_code VARCHAR(16) NULL COMMENT '领涨股代码(板块)',
                leader_market SMALLINT NULL COMMENT '领涨股市场(板块)',
                source_rank INT NULL COMMENT '上游原始排名',
                quadrant VARCHAR(16) NOT NULL DEFAULT 'unknown' COMMENT '象限: pp/pn/np/nn/zero/unknown',
                PRIMARY KEY (tab, trade_date, version, code),
                INDEX idx_dp_items_dark (tab, trade_date, version, dark_net),
                INDEX idx_dp_items_history (tab, code, trade_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='暗盘资金全量明细快照'""",

            # --- 暗盘资金盘中分时采样表（保留最近 15 个交易日） ---
            """CREATE TABLE IF NOT EXISTS dark_pool_intraday_points (
                tab VARCHAR(16) NOT NULL COMMENT '榜单类型: stock/industry/concept',
                trade_date DATE NOT NULL COMMENT '实际交易日',
                code VARCHAR(16) NOT NULL COMMENT '证券/板块代码(保留前导零)',
                sample_time CHAR(5) NOT NULL COMMENT '采样时间 HH:MM (Asia/Shanghai)',
                source_time VARCHAR(16) NULL COMMENT '上游更新时间 HH:MM:SS',
                session TINYINT NOT NULL DEFAULT 0 COMMENT '交易时段: 0=上午, 1=下午',
                dark_net DECIMAL(20,2) NULL COMMENT '暗盘累计净额(元)',
                regular_net DECIMAL(20,2) NULL COMMENT '明盘累计净额(元)',
                main_net DECIMAL(20,2) NULL COMMENT '主力净流入含暗盘(元)',
                PRIMARY KEY (tab, trade_date, code, sample_time),
                INDEX idx_dp_intra_date_tab (trade_date, tab, sample_time)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='暗盘资金盘中分时快照'""",
        ]

        for sql in tables_sql:
            await cursor.execute(sql)

        # ALTER TABLE 兼容迁移（静默忽略已存在的列）
        alter_statements = [
            "ALTER TABLE dark_pool_intraday_points ADD COLUMN source_time VARCHAR(16) NULL COMMENT '上游更新时间 HH:MM:SS' AFTER sample_time",
            "ALTER TABLE users ADD COLUMN terms_version VARCHAR(64) DEFAULT NULL",
            "ALTER TABLE users ADD COLUMN terms_accepted_at DATETIME DEFAULT NULL",
            "ALTER TABLE users ADD COLUMN session_id VARCHAR(100) DEFAULT NULL COMMENT '当前活动的会话ID'",
            "ALTER TABLE hot_sectors ADD COLUMN concept_code VARCHAR(20) AFTER sector_name",
            "ALTER TABLE hot_sectors ADD COLUMN `rank` INT AFTER stock_count",
            "ALTER TABLE hot_sectors ADD COLUMN up_count INT AFTER `rank`",
            "ALTER TABLE hot_sectors ADD COLUMN down_count INT AFTER up_count",
            "ALTER TABLE hot_sectors ADD COLUMN net_money_flow DECIMAL(10,2) AFTER down_count",
            "ALTER TABLE hot_sectors ADD COLUMN turnover DECIMAL(10,2) AFTER net_money_flow",
            "ALTER TABLE hot_sectors MODIFY COLUMN net_money_flow DECIMAL(20,2)",
            "ALTER TABLE hot_sectors MODIFY COLUMN turnover DECIMAL(20,2)",
            "ALTER TABLE concept_board_daily ADD COLUMN turnover DECIMAL(20,2) DEFAULT 0",
            "ALTER TABLE popularity_rank MODIFY reason VARCHAR(500)",
            "ALTER TABLE stock_concept_map DROP INDEX uk_code_concept",
            "ALTER TABLE stock_concept_map ADD UNIQUE KEY uk_code_concept_date (code, concept_name, update_date)",
            # 修复 users 表 phone 字段: 允许 NULL 以支持多个用户不填手机号
            "ALTER TABLE users MODIFY phone VARCHAR(20) DEFAULT NULL",
            "UPDATE users SET phone = NULL WHERE phone = ''",
            # 新增用户表扩展字段
            "ALTER TABLE users ADD COLUMN nickname VARCHAR(50) DEFAULT '' AFTER phone",
            "ALTER TABLE users ADD COLUMN avatar VARCHAR(255) DEFAULT '' AFTER nickname",
            "ALTER TABLE users ADD COLUMN role VARCHAR(20) DEFAULT 'user' AFTER email",
            "ALTER TABLE users ADD COLUMN wechat_openid VARCHAR(100) DEFAULT NULL AFTER vip_expire_at",
            "ALTER TABLE users ADD UNIQUE KEY uk_wechat (wechat_openid)",
            # 安全加固：登录锁定字段
            "ALTER TABLE users ADD COLUMN failed_attempts TINYINT DEFAULT 0",
            "ALTER TABLE users ADD COLUMN locked_until DATETIME NULL",
            # 板块资金流向：主力净流入/流出
            "ALTER TABLE hot_sectors ADD COLUMN main_inflow DECIMAL(20,2) DEFAULT 0 AFTER net_money_flow",
            "ALTER TABLE hot_sectors ADD COLUMN main_outflow DECIMAL(20,2) DEFAULT 0 AFTER main_inflow",
            "ALTER TABLE concept_board_daily ADD COLUMN main_inflow DECIMAL(20,2) DEFAULT 0 AFTER net_money_flow",
            "ALTER TABLE concept_board_daily ADD COLUMN main_outflow DECIMAL(20,2) DEFAULT 0 AFTER main_inflow",
            # limit_timeseries 补充列（兼容旧表结构）
            "ALTER TABLE limit_timeseries ADD COLUMN average_price DECIMAL(12,4) DEFAULT 0",
            "ALTER TABLE limit_timeseries ADD COLUMN up_count INT DEFAULT 0",
            "ALTER TABLE limit_timeseries ADD COLUMN down_5_count INT DEFAULT 0",
            # 放宽板块缓存数据类型以支持日/周K线与板块日资金序列归档
            "ALTER TABLE board_intraday_cache MODIFY COLUMN data_type VARCHAR(32) NOT NULL",
        ]
        for stmt in alter_statements:
            try:
                await cursor.execute(stmt)
            except Exception:
                pass  # 列/索引已存在则跳过

        await self._migrate_national_team_schema(cursor)
        await self._migrate_lhb_schema(cursor)
        await self._migrate_referral_schema(cursor)

    @staticmethod
    def _generate_referral_code(length: int = 8) -> str:
        """生成密码学随机 8 位推荐码（剔除 0/O/1/I 等易混淆字符）。"""
        return "".join(secrets.choice(_REFERRAL_CODE_ALPHABET) for _ in range(length))

    @staticmethod
    def _parse_utc_dt(value: Any) -> Optional[datetime]:
        """解析数据库 DATETIME 或 ISO 字符串为无时区 UTC datetime。"""
        if value is None:
            return None
        if isinstance(value, datetime):
            return value.replace(tzinfo=None)
        text = str(value).strip()
        if not text:
            return None
        try:
            return datetime.fromisoformat(text[:19])
        except ValueError:
            return None

    async def _migrate_referral_schema(self, cursor) -> None:
        """为 users 增量补齐推荐与付费基线列，回填存量付费 VIP3 与推荐码，并初始化默认配置。"""
        await cursor.execute("SHOW COLUMNS FROM users")
        existing_cols = {
            row["Field"] if isinstance(row, dict) else row[0]
            for row in await cursor.fetchall()
        }
        user_alter = [
            f"ADD COLUMN {name} {col_def}"
            for name, col_def in (
                ("paid_vip_expire_at", "DATETIME NULL COMMENT '付费/卡密VIP到期时间(区分赠送体验)' AFTER vip_expire_at"),
                ("paid_vip_verified", "TINYINT(1) NOT NULL DEFAULT 0"),
                ("phone_verified_at", "DATETIME NULL COMMENT '当前手机号最近一次通过短信核验的UTC时间' AFTER phone"),
                ("referral_code", "VARCHAR(16) NULL COMMENT '专属邀请码' AFTER trial_claimed"),
                ("invited_by_user_id", "INT NULL COMMENT '推荐人用户ID' AFTER referral_code"),
                ("invited_at", "DATETIME NULL COMMENT '绑定推荐时间' AFTER invited_by_user_id"),
                ("referral_disabled", "TINYINT(1) NOT NULL DEFAULT 0 COMMENT '拉新资格是否冻结' AFTER invited_at"),
                ("referral_violation_count", "INT NOT NULL DEFAULT 0 COMMENT '作废违规累计次数' AFTER referral_disabled"),
            )
            if name not in existing_cols
        ]
        if user_alter:
            await cursor.execute("ALTER TABLE users " + ", ".join(user_alter))

        await cursor.execute("SHOW INDEX FROM users")
        user_idx_names = {
            row["Key_name"] if isinstance(row, dict) else row[2]
            for row in await cursor.fetchall()
        }
        if "uk_referral_code" not in user_idx_names:
            await cursor.execute("ALTER TABLE users ADD UNIQUE KEY uk_referral_code (referral_code)")

        await cursor.execute("SHOW INDEX FROM vip_cdks WHERE Key_name = 'idx_cdk_paid_owner'")
        if not await cursor.fetchone():
            await cursor.execute("ALTER TABLE vip_cdks ADD INDEX idx_cdk_paid_owner (used_by, used_at)")
        await self._backfill_verified_paid_vip(cursor)
        await self._backfill_referral_codes(cursor)

        await cursor.execute("SHOW COLUMNS FROM referral_records")
        referral_columns = {row["Field"] for row in await cursor.fetchall()}
        for name, definition in (
            ("reward_entitlements", "JSON NULL"),
            ("revoked_by", "VARCHAR(64) NULL"),
            ("revocation_details", "JSON NULL"),
        ):
            if name not in referral_columns:
                await cursor.execute(f"ALTER TABLE referral_records ADD COLUMN {name} {definition}")

        await cursor.execute(
            """
            INSERT IGNORE INTO referral_config (
                id, enabled, inviter_reward_days, invitee_reward_days,
                max_rewards_per_user, ip_daily_limit, inviter_cooldown_hours,
                bind_grace_hours, gift_vip3_daily_quota, updated_by
            ) VALUES (1, %s, %s, %s, %s, %s, %s, %s, %s, 'system')
            """,
            (
                1 if DEFAULT_REFERRAL_CONFIG["enabled"] else 0,
                DEFAULT_REFERRAL_CONFIG["inviter_reward_days"],
                DEFAULT_REFERRAL_CONFIG["invitee_reward_days"],
                DEFAULT_REFERRAL_CONFIG["max_rewards_per_user"],
                DEFAULT_REFERRAL_CONFIG["ip_daily_limit"],
                DEFAULT_REFERRAL_CONFIG["inviter_cooldown_hours"],
                DEFAULT_REFERRAL_CONFIG["bind_grace_hours"],
                DEFAULT_REFERRAL_CONFIG["gift_vip3_daily_quota"],
            ),
        )

        await cursor.execute("SHOW COLUMNS FROM referral_config LIKE 'phone_ledger_backfilled_at'")
        if not await cursor.fetchone():
            await cursor.execute("ALTER TABLE referral_config ADD COLUMN phone_ledger_backfilled_at DATETIME NULL")
        await self._backfill_phone_reward_ledger(cursor)

    async def _backfill_referral_codes(self, cursor) -> None:
        last_id = 0
        while True:
            await cursor.execute("""SELECT id FROM users WHERE id > %s
                                   AND (referral_code IS NULL OR referral_code = '') ORDER BY id LIMIT 500""", (last_id,))
            rows = await cursor.fetchall()
            if not rows:
                return
            for row in rows:
                for attempt in range(5):
                    try:
                        await cursor.execute(
                            "UPDATE users SET referral_code = %s WHERE id = %s AND (referral_code IS NULL OR referral_code = '')",
                            (self._generate_referral_code(), row["id"]),
                        )
                        break
                    except asyncmy.errors.IntegrityError as exc:
                        if exc.args[0] != 1062 or attempt == 4:
                            raise
            last_id = rows[-1]["id"]

    async def _backfill_verified_paid_vip(self, cursor) -> None:
        """仅用已核销卡密重建历史付费有效期。无法证明的部分继续享有原有效期和保守配额。"""
        last_id = 0
        while True:
            await cursor.execute("""SELECT id, vip_level, vip_expire_at FROM users
                                   WHERE id > %s AND paid_vip_verified = 0
                                     AND (paid_vip_expire_at IS NOT NULL OR vip_expire_at IS NOT NULL)
                                   ORDER BY id LIMIT 500""", (last_id,))
            users = {row["id"]: row for row in await cursor.fetchall()}
            if not users:
                return
            placeholders = ", ".join(["%s"] * len(users))
            await cursor.execute(
                f"""SELECT used_by, vip_level, duration_days, used_at FROM vip_cdks
                    WHERE used_by IN ({placeholders}) AND is_used = 1 AND used_at IS NOT NULL AND duration_days > 0
                    ORDER BY used_by, used_at, id""", tuple(users),
            )
            expiry_by_user = {}
            for cdk in await cursor.fetchall():
                uid = cdk["used_by"]
                if cdk["vip_level"] == users[uid]["vip_level"]:
                    used_at = cdk["used_at"]
                    expiry_by_user[uid] = max(used_at, expiry_by_user.get(uid, used_at)) + timedelta(days=cdk["duration_days"])
            updates = []
            for uid, row in users.items():
                verified_expiry = expiry_by_user.get(uid)
                existing_expiry = row["vip_expire_at"]
                baseline = min(verified_expiry, existing_expiry) if verified_expiry and existing_expiry else None
                updates.append((baseline, uid))
            await cursor.executemany(
                "UPDATE users SET paid_vip_expire_at = %s, paid_vip_verified = 1 WHERE id = %s AND paid_vip_verified = 0",
                updates,
            )
            last_id = next(reversed(users))

    @staticmethod
    async def _backfill_phone_reward_ledger(cursor) -> None:
        """幂等地回填仍有可识别手机号的历史奖励，保留原台账记录。"""
        from core.referral_phone import phone_ledger_hmac

        await cursor.execute("SELECT phone_ledger_backfilled_at FROM referral_config WHERE id = 1")
        if (await cursor.fetchone())["phone_ledger_backfilled_at"] is not None:
            return

        last_id = 0
        while True:
            await cursor.execute(
                """
                SELECT u.id, u.phone, u.trial_claimed, r.rewarded_at
                FROM users u LEFT JOIN referral_records r ON r.invitee_user_id = u.id
                WHERE u.id > %s AND u.phone IS NOT NULL AND u.phone <> ''
                  AND (u.trial_claimed = 1 OR r.rewarded_at IS NOT NULL)
                ORDER BY u.id LIMIT 500
                """,
                (last_id,),
            )
            rows = await cursor.fetchall()
            if not rows:
                break
            last_id = rows[-1]["id"]
            ledger_rows = []
            for row in rows:
                phone_hmac = phone_ledger_hmac(row["phone"])
                if phone_hmac:
                    ledger_rows.append((phone_hmac, row["id"], row["trial_claimed"] == 1, row["rewarded_at"]))
            if ledger_rows:
                await cursor.executemany(
                    """
                    INSERT INTO phone_reward_ledger
                        (phone_hmac, first_user_id, trial_granted_at, referral_rewarded_at, created_at)
                    VALUES (%s, %s, IF(%s, UTC_TIMESTAMP(), NULL), %s, UTC_TIMESTAMP()) AS incoming
                    ON DUPLICATE KEY UPDATE
                        trial_granted_at = COALESCE(phone_reward_ledger.trial_granted_at, incoming.trial_granted_at),
                        referral_rewarded_at = COALESCE(phone_reward_ledger.referral_rewarded_at, incoming.referral_rewarded_at)
                    """,
                    ledger_rows,
                )
        await cursor.execute(
            "UPDATE referral_config SET phone_ledger_backfilled_at = UTC_TIMESTAMP() "
            "WHERE id = 1 AND phone_ledger_backfilled_at IS NULL"
        )

    @staticmethod
    async def _migrate_lhb_schema(cursor) -> None:
        """为既有 lhb_detail 增量补齐所需扩展列与索引（避免元锁冲突）"""
        await cursor.execute("SHOW COLUMNS FROM lhb_detail")
        lhb_fields = {row["Field"] if isinstance(row, dict) else row[0] for row in await cursor.fetchall()}
        lhb_alter = [
            f"ADD COLUMN {name} {col_def}"
            for name, col_def in (
                ("trade_id", "VARCHAR(32) DEFAULT NULL"),
                ("source_post_returns", "JSON DEFAULT NULL"),
                ("market", "VARCHAR(16) DEFAULT NULL"),
                ("trade_market", "VARCHAR(32) DEFAULT NULL"),
                ("post_3d", "DECIMAL(10,4) DEFAULT NULL AFTER post_2d"),
                ("inst_net_buy_amount", "DECIMAL(20,2) DEFAULT NULL"),
                ("source", "VARCHAR(32) NOT NULL DEFAULT 'eastmoney'"),
                ("updated_at", "TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"),
            )
            if name not in lhb_fields
        ]
        if lhb_alter:
            await cursor.execute("ALTER TABLE lhb_detail " + ", ".join(lhb_alter))
        await cursor.execute("SHOW INDEX FROM lhb_detail")
        idx_names = {row["Key_name"] if isinstance(row, dict) else row[2] for row in await cursor.fetchall()}
        if "idx_lhb_date_net" not in idx_names:
            await cursor.execute("ALTER TABLE lhb_detail ADD INDEX idx_lhb_date_net (trade_date, net_buy_amount)")
        await cursor.execute("SHOW COLUMNS FROM stock_main_fund_flow_daily")
        sff_fields = {row["Field"] if isinstance(row, dict) else row[0] for row in await cursor.fetchall()}
        if "turnover_amount" not in sff_fields:
            await cursor.execute("ALTER TABLE stock_main_fund_flow_daily ADD COLUMN turnover_amount DECIMAL(20,2) DEFAULT NULL AFTER main_ratio")
        await cursor.execute("SHOW COLUMNS FROM lhb_cycle_snapshot LIKE 'verified'")
        if not await cursor.fetchone():
            await cursor.execute("ALTER TABLE lhb_cycle_snapshot ADD COLUMN verified TINYINT(1) NOT NULL DEFAULT 0")

    @staticmethod
    async def _migrate_national_team_schema(cursor) -> None:
        await cursor.execute("SHOW COLUMNS FROM etf_daily_flow")
        headings = await cursor.fetchall()
        existing = {row["Field"] if isinstance(row, dict) else row[0]: row for row in headings}
        flow_alter = []
        for field, column_type in (("nav", "DECIMAL(10,4)"), ("net_inflow", "DECIMAL(16,4)")):
            row = existing[field]
            if (row["Null"] if isinstance(row, dict) else row[2]) == "NO":
                flow_alter.append(f"MODIFY {field} {column_type} NULL DEFAULT NULL")
        if "share_delta" not in existing:
            flow_alter.append("ADD COLUMN share_delta DECIMAL(20,2) DEFAULT NULL")
        if "flow_status" not in existing:
            flow_alter.append("ADD COLUMN flow_status VARCHAR(32) NOT NULL DEFAULT 'legacy'")
        if flow_alter:
            await cursor.execute("ALTER TABLE etf_daily_flow " + ", ".join(flow_alter))
        await cursor.execute("SHOW COLUMNS FROM nt_public_holdings")
        holding_fields = {row["Field"] if isinstance(row, dict) else row[0] for row in await cursor.fetchall()}
        holding_alter = [
            f"ADD COLUMN {name} {column_type} DEFAULT NULL"
            for name, column_type in (("shares_a_yi", "DECIMAL(16,4)"), ("shares_h_yi", "DECIMAL(16,4)"),
                                      ("valuation_basis", "VARCHAR(20)"))
            if name not in holding_fields
        ]
        if holding_alter:
            await cursor.execute("ALTER TABLE nt_public_holdings " + ", ".join(holding_alter))

    # ══════════════════════════════════════════════════════════
    #  分时数据
    # ══════════════════════════════════════════════════════════

    async def save_intraday_data(self, index_name: str, df) -> bool:
        """保存分时数据（行级 → 改为 executemany 批量）"""
        import pandas as pd
        if df is None or df.empty:
            return False
        try:
            rows = []
            for _, row in df.iterrows():
                trade_datetime = pd.to_datetime(row['时间'])
                rows.append((
                    index_name, trade_datetime.date(), trade_datetime.time(),
                    float(row['开盘']), float(row['最高']), float(row['最低']),
                    float(row['收盘']), int(row.get('成交量', 0)), float(row.get('成交额', 0)),
                ))
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.executemany(
                        """INSERT INTO index_intraday_data
                           (index_name, trade_date, trade_time, open_price, high_price,
                            low_price, close_price, volume, amount)
                           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) AS new
                           ON DUPLICATE KEY UPDATE
                           open_price=new.open_price, high_price=new.high_price,
                           low_price=new.low_price, close_price=new.close_price,
                           volume=new.volume, amount=new.amount""",
                        rows,
                    )
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存分时数据错误: {e}")
            return False

    async def save_qmt_intraday_data(self, symbol: str, index_name: str, df, period: str = "1m") -> bool:
        """保存 QMT 分时数据"""
        import pandas as pd
        if df is None or df.empty:
            return False
        try:
            rows = []
            for _, row in df.iterrows():
                trade_datetime = pd.to_datetime(row['时间'])
                rows.append((
                    symbol, index_name, trade_datetime.date(), trade_datetime.time(),
                    float(row['开盘']), float(row['最高']), float(row['最低']),
                    float(row['收盘']), int(row.get('成交量', 0)), float(row.get('成交额', 0)),
                    period,
                ))
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.executemany(
                        """INSERT INTO qmt_intraday_data
                           (symbol, index_name, trade_date, trade_time, open_price, high_price,
                            low_price, close_price, volume, amount, period)
                           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) AS new
                           ON DUPLICATE KEY UPDATE
                           open_price=new.open_price, high_price=new.high_price,
                           low_price=new.low_price, close_price=new.close_price,
                           volume=new.volume, amount=new.amount""",
                        rows,
                    )
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存 QMT 分时数据错误: {e}")
            return False

    async def get_qmt_intraday_data(self, symbol: str, trade_date: date = None):
        """从 qmt_intraday_data 表获取分时数据，支持按日期回溯"""
        import pandas as pd
        if trade_date is None:
            trade_date = datetime.now().date()

        # 先尝试指定日期，再回溯最多15天
        from datetime import timedelta
        for days_back in range(16):
            check_date = trade_date - timedelta(days=days_back)
            if check_date.weekday() >= 5:  # 跳过周末
                continue
            try:
                async with self.pool.acquire() as conn:
                    async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                        await cursor.execute(
                            """SELECT trade_date, trade_time, open_price, high_price, low_price,
                               close_price, volume, amount FROM qmt_intraday_data
                               WHERE symbol = %s AND trade_date = %s ORDER BY trade_time""",
                            (symbol, check_date),
                        )
                        rows = await cursor.fetchall()
                if not rows:
                    continue
                df = pd.DataFrame(rows, columns=[
                    'trade_date', 'trade_time', 'open_price', 'high_price',
                    'low_price', 'close_price', 'volume', 'amount',
                ])
                datetime_strings = []
                for _, row_data in df.iterrows():
                    d_str = str(row_data['trade_date'])
                    t = row_data['trade_time']
                    if isinstance(t, timedelta):
                        total_sec = int(t.total_seconds())
                        h, m = total_sec // 3600, (total_sec % 3600) // 60
                        s = total_sec % 60
                        t_str = f"{h:02d}:{m:02d}:{s:02d}"
                    else:
                        t_str = str(t)
                    datetime_strings.append(f"{d_str} {t_str}")
                df['时间'] = pd.to_datetime(datetime_strings)
                df['开盘'] = df['open_price']; df['最高'] = df['high_price']
                df['最低'] = df['low_price']; df['收盘'] = df['close_price']
                df['成交量'] = df['volume']; df['成交额'] = df['amount']
                result = df[['时间', '开盘', '最高', '最低', '收盘', '成交量', '成交额']]
                return result, check_date
            except Exception as e:
                logger.error(f"读取 QMT 分时数据错误 (symbol={symbol}, date={check_date}): {e}")
                continue
        return None, None

    async def get_intraday_data(self, index_name: str, trade_date: date = None):
        """从数据库获取分时数据"""
        import pandas as pd
        if trade_date is None:
            trade_date = datetime.now().date()
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """SELECT trade_date, trade_time, open_price, high_price, low_price,
                           close_price, volume, amount FROM index_intraday_data
                           WHERE index_name = %s AND trade_date = %s ORDER BY trade_time""",
                        (index_name, trade_date),
                    )
                    rows = await cursor.fetchall()
            if not rows:
                return None
            df = pd.DataFrame(rows, columns=[
                'trade_date', 'trade_time', 'open_price', 'high_price',
                'low_price', 'close_price', 'volume', 'amount',
            ])
            datetime_strings = []
            for _, row_data in df.iterrows():
                d_str = str(row_data['trade_date'])
                t = row_data['trade_time']
                if isinstance(t, timedelta):
                    total_sec = int(t.total_seconds())
                    h, m = total_sec // 3600, (total_sec % 3600) // 60
                    s = total_sec % 60
                    t_str = f"{h:02d}:{m:02d}:{s:02d}"
                else:
                    t_str = str(t)
                datetime_strings.append(f"{d_str} {t_str}")
            df['时间'] = pd.to_datetime(datetime_strings)
            df['开盘'] = df['open_price']; df['最高'] = df['high_price']
            df['最低'] = df['low_price']; df['收盘'] = df['close_price']
            df['成交量'] = df['volume']; df['成交额'] = df['amount']
            return df[['时间', '开盘', '最高', '最低', '收盘', '成交量', '成交额']]
        except Exception as e:
            logger.error(f"读取分时数据错误: {e}")
            return None

    # ==========================================
    #  新闻周期数据缓存 (News Cycle)
    # ==========================================
    async def save_news_cycle_data(self, trade_date, data: dict):
        try:
            date_str = trade_date.strftime('%Y-%m-%d') if hasattr(trade_date, 'strftime') else str(trade_date)
            import json
            data_json = json.dumps(data, ensure_ascii=False)
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    sql = """INSERT INTO news_cycle_data (trade_date, classified_json)
                             VALUES (%s, %s)
                             ON DUPLICATE KEY UPDATE classified_json = %s"""
                    await cursor.execute(sql, (date_str, data_json, data_json))
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存新闻周期缓存失败: {e}")
            return False

    async def get_news_cycle_data(self, trade_date) -> dict:
        try:
            date_str = trade_date.strftime('%Y-%m-%d') if hasattr(trade_date, 'strftime') else str(trade_date)
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    sql = "SELECT classified_json FROM news_cycle_data WHERE trade_date = %s"
                    await cursor.execute(sql, (date_str,))
                    row = await cursor.fetchone()
                    if row and row['classified_json']:
                        import json
                        return json.loads(row['classified_json'])
            return {}
        except Exception as e:
            logger.error(f"读取新闻周期缓存失败: {e}")
            return {}


    # ==========================================
    #  上榜统计缓存 (Listed Stat)
    # ==========================================
    async def save_listed_stat_cache(self, trade_date: str, period_days: int, data_type: str, data: Any) -> bool:
        """保存上榜统计页面缓存数据"""
        try:
            import json
            data_json = json.dumps(data, ensure_ascii=False)
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    sql = """INSERT INTO listed_stat_cache (trade_date, period_days, data_type, data_json)
                             VALUES (%s, %s, %s, %s)
                             ON DUPLICATE KEY UPDATE data_json = %s"""
                    await cursor.execute(sql, (trade_date, period_days, data_type, data_json, data_json))
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存上榜统计缓存失败: {e}")
            return False

    async def get_listed_stat_cache(self, trade_date: str, period_days: int, data_type: str) -> Optional[Any]:
        """获取上榜统计页面缓存数据"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    sql = "SELECT data_json FROM listed_stat_cache WHERE trade_date = %s AND period_days = %s AND data_type = %s"
                    await cursor.execute(sql, (trade_date, period_days, data_type))
                    row = await cursor.fetchone()
                    if row and row['data_json']:
                        import json
                        return json.loads(row['data_json'])
            return None
        except Exception as e:
            logger.error(f"读取上榜统计缓存失败: {e}")
            return None


    # ══════════════════════════════════════════════════════════
    #  QMT 市场指标
    # ══════════════════════════════════════════════════════════

    async def save_qmt_market_metrics(self, data: Dict[str, Any]) -> bool:
        import json as _json
        try:
            now = datetime.now()
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """INSERT INTO qmt_market_metrics
                           (trade_date, trade_time, total_amount, up_count, down_count,
                            flat_count, limit_up_count, limit_down_count, sentiment_score,
                            avg_limit_up_strength, distribution_json)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) AS new
                           ON DUPLICATE KEY UPDATE
                           total_amount=new.total_amount, up_count=new.up_count,
                           down_count=new.down_count, flat_count=new.flat_count,
                           limit_up_count=new.limit_up_count, limit_down_count=new.limit_down_count,
                           sentiment_score=new.sentiment_score,
                           avg_limit_up_strength=new.avg_limit_up_strength,
                           distribution_json=new.distribution_json""",
                        (now.date(), now, data['volume']['total_amount'],
                         data['distribution']['up_count'], data['distribution']['down_count'],
                         data['distribution']['flat_count'], data['sentiment']['limit_up_count'],
                         data['sentiment']['limit_down_count'], data['sentiment']['sentiment_score'],
                         data['sentiment']['avg_limit_up_strength'],
                         _json.dumps(data['distribution']['bins'])),
                    )
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存 QMT 市场指标错误: {e}")
            return False

    async def get_qmt_market_metrics(self, trade_date: Optional[date] = None) -> Optional[Dict[str, Any]]:
        """获取 QMT 市场指标数据（优先指定日期最新一条记录，未指定则取最新）"""
        import json as _json
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    if trade_date:
                        await cursor.execute(
                            "SELECT * FROM qmt_market_metrics WHERE trade_date = %s ORDER BY trade_time DESC LIMIT 1",
                            (trade_date,)
                        )
                    else:
                        await cursor.execute(
                            "SELECT * FROM qmt_market_metrics ORDER BY trade_date DESC, trade_time DESC LIMIT 1"
                        )
                    row = await cursor.fetchone()
            if not row:
                return None
            bins = row.get('distribution_json')
            if isinstance(bins, str):
                try:
                    bins = _json.loads(bins)
                except Exception:
                    bins = {}
            return {
                "volume": {
                    "total_amount": float(row['total_amount'] or 0),
                    "unit": "亿元"
                },
                "distribution": {
                    "up_count": int(row['up_count'] or 0),
                    "down_count": int(row['down_count'] or 0),
                    "flat_count": int(row['flat_count'] or 0),
                    "bins": bins or {}
                },
                "sentiment": {
                    "sentiment_score": float(row['sentiment_score'] or 0),
                    "limit_up_count": int(row['limit_up_count'] or 0),
                    "limit_down_count": int(row['limit_down_count'] or 0),
                    "avg_limit_up_strength": float(row['avg_limit_up_strength'] or 0),
                    "bomb_rate": 0,
                    "bomb_count": 0,
                    "promotion_rate": 0,
                    "yesterday_premium": 0,
                    "yesterday_zt_count": 0
                }
            }
        except Exception as e:
            logger.error(f"读取 QMT 市场指标错误: {e}")
            return None

    # ══════════════════════════════════════════════════════════
    #  市场涨跌分布
    # ══════════════════════════════════════════════════════════

    async def save_market_distribution(self, distribution: Dict[str, Any]) -> bool:
        try:
            trade_datetime = datetime.strptime(distribution['date'], '%Y-%m-%d %H:%M:%S')
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """INSERT INTO market_distribution
                           (trade_date, trade_time, data_source, total_stocks,
                            limit_down, down_5_to_limit, down_1_to_5, down_0_to_1, flat,
                            up_0_to_1, up_1_to_5, up_5_to_limit, limit_up,
                            total_up, total_down, total_flat, up_ratio, down_ratio, flat_ratio)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) AS new
                           ON DUPLICATE KEY UPDATE
                           data_source=new.data_source, total_stocks=new.total_stocks,
                           limit_down=new.limit_down, down_5_to_limit=new.down_5_to_limit,
                           down_1_to_5=new.down_1_to_5, down_0_to_1=new.down_0_to_1,
                           flat=new.flat, up_0_to_1=new.up_0_to_1,
                           up_1_to_5=new.up_1_to_5, up_5_to_limit=new.up_5_to_limit,
                           limit_up=new.limit_up, total_up=new.total_up,
                           total_down=new.total_down, total_flat=new.total_flat,
                           up_ratio=new.up_ratio, down_ratio=new.down_ratio,
                           flat_ratio=new.flat_ratio""",
                        (trade_datetime.date(), trade_datetime,
                         distribution['data_source'], distribution['total_stocks'],
                         distribution['limit_down'], distribution['down_5_to_limit'],
                         distribution['down_1_to_5'], distribution['down_0_to_1'],
                         distribution['flat'], distribution['up_0_to_1'],
                         distribution['up_1_to_5'], distribution['up_5_to_limit'],
                         distribution['limit_up'], distribution['total_up'],
                         distribution['total_down'], distribution['total_flat'],
                         distribution['up_ratio'], distribution['down_ratio'],
                         distribution['flat_ratio']),
                    )
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存市场分布数据错误: {e}")
            return False

    async def get_market_distribution(self, trade_date: date = None) -> Optional[Dict[str, Any]]:
        if trade_date is None:
            trade_date = datetime.now().date()
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT * FROM market_distribution WHERE trade_date = %s "
                        "ORDER BY trade_time DESC LIMIT 1", (trade_date,))
                    result = await cursor.fetchone()
            if result:
                return {
                    'limit_down': int(result.get('limit_down', 0)),
                    'down_5_to_limit': int(result.get('down_5_to_limit', 0)),
                    'down_1_to_5': int(result.get('down_1_to_5', 0)),
                    'down_0_to_1': int(result.get('down_0_to_1', 0)),
                    'flat': int(result.get('flat', 0)),
                    'up_0_to_1': int(result.get('up_0_to_1', 0)),
                    'up_1_to_5': int(result.get('up_1_to_5', 0)),
                    'up_5_to_limit': int(result.get('up_5_to_limit', 0)),
                    'limit_up': int(result.get('limit_up', 0)),
                    'total_up': int(result.get('total_up', 0)),
                    'total_down': int(result.get('total_down', 0)),
                    'total_flat': int(result.get('total_flat', 0)),
                    'up_ratio': float(result.get('up_ratio', 0)),
                    'down_ratio': float(result.get('down_ratio', 0)),
                    'flat_ratio': float(result.get('flat_ratio', 0)),
                    'total_stocks': int(result.get('total_stocks', 0)),
                    'data_source': str(result.get('data_source', '')),
                    'date': result['trade_time'].strftime('%Y-%m-%d %H:%M:%S'),
                    'from_database': True,
                }
            return None
        except Exception as e:
            logger.error(f"读取市场分布数据错误: {e}")
            return None

    # ══════════════════════════════════════════════════════════
    #  市场情绪
    # ══════════════════════════════════════════════════════════

    async def save_market_sentiment(self, sentiment: Dict[str, Any]) -> bool:
        try:
            trade_datetime = datetime.strptime(sentiment['date'], '%Y-%m-%d %H:%M:%S')
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """INSERT INTO market_sentiment
                           (trade_date, trade_time, data_source, sentiment_score,
                            yesterday_avg_change, max_continuous_board, limit_up_count,
                            limit_down_count, continuous_board_rate, bomb_rate,
                            yesterday_up_count, yesterday_down_count)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) AS new
                           ON DUPLICATE KEY UPDATE
                           data_source=new.data_source, sentiment_score=new.sentiment_score,
                           yesterday_avg_change=new.yesterday_avg_change,
                           max_continuous_board=new.max_continuous_board,
                           limit_up_count=new.limit_up_count, limit_down_count=new.limit_down_count,
                           continuous_board_rate=new.continuous_board_rate,
                           bomb_rate=new.bomb_rate, yesterday_up_count=new.yesterday_up_count,
                           yesterday_down_count=new.yesterday_down_count""",
                        (trade_datetime.date(), trade_datetime, sentiment['data_source'],
                         sentiment['sentiment_score'], sentiment['yesterday_avg_change'],
                         sentiment['max_continuous_board'], sentiment['limit_up_count'],
                         sentiment['limit_down_count'], sentiment['continuous_board_rate'],
                         sentiment['bomb_rate'], sentiment['yesterday_up_count'],
                         sentiment['yesterday_down_count']),
                    )
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存市场情绪数据错误: {e}")
            return False

    async def get_market_sentiment(self, trade_date: date = None) -> Optional[Dict[str, Any]]:
        if trade_date is None:
            trade_date = datetime.now().date()
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT * FROM market_sentiment WHERE trade_date = %s "
                        "ORDER BY trade_time DESC LIMIT 1", (trade_date,))
                    result = await cursor.fetchone()
            if result:
                result['date'] = result['trade_time'].strftime('%Y-%m-%d %H:%M:%S')
                return result
            return None
        except Exception as e:
            logger.error(f"读取市场情绪数据错误: {e}")
            return None

    async def get_sentiment_cycle(self, start_date: date, end_date: date) -> list:
        """
        获取区间内每个交易日的情绪周期数据（用于情绪周期图）。
        以 market_sentiment 为主表，LEFT JOIN limit_board_statistics 和 qmt_market_metrics，
        每个表取该交易日最新一条记录。返回按 trade_date 升序的 dict 列表。
        """
        try:
            sql = """
                SELECT
                    ms.trade_date,
                    ms.sentiment_score,
                    ms.limit_up_count, ms.limit_down_count,
                    ms.max_continuous_board, ms.continuous_board_rate, ms.bomb_rate,
                    lbs.bomb_count, lbs.two_board, lbs.three_board, lbs.high_board,
                    qmm.total_amount, qmm.up_count AS mkt_up, qmm.down_count AS mkt_down,
                    sik.change_pct,
                    md.total_up AS dist_up, md.total_down AS dist_down
                FROM (
                    SELECT trade_date, MAX(trade_time) AS mt
                    FROM market_sentiment
                    WHERE trade_date BETWEEN %s AND %s
                    GROUP BY trade_date
                ) m
                JOIN market_sentiment ms ON ms.trade_date = m.trade_date AND ms.trade_time = m.mt
                LEFT JOIN (
                    SELECT trade_date, MAX(trade_time) AS mt
                    FROM limit_board_statistics
                    WHERE trade_date BETWEEN %s AND %s
                    GROUP BY trade_date
                ) l ON l.trade_date = ms.trade_date
                LEFT JOIN limit_board_statistics lbs
                    ON lbs.trade_date = l.trade_date AND lbs.trade_time = l.mt
                LEFT JOIN (
                    SELECT trade_date, MAX(trade_time) AS mt
                    FROM qmt_market_metrics
                    WHERE trade_date BETWEEN %s AND %s
                    GROUP BY trade_date
                ) q ON q.trade_date = ms.trade_date
                LEFT JOIN qmt_market_metrics qmm
                    ON qmm.trade_date = q.trade_date AND qmm.trade_time = q.mt
                LEFT JOIN sh_index_kline sik ON sik.trade_date = ms.trade_date
                LEFT JOIN market_distribution md ON md.trade_date = ms.trade_date
                    AND md.trade_time = (
                        SELECT MAX(trade_time) FROM market_distribution
                        WHERE trade_date = ms.trade_date
                    )
                ORDER BY ms.trade_date ASC
            """
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(sql, (start_date, end_date,
                                               start_date, end_date,
                                               start_date, end_date))
                    rows = await cursor.fetchall()
            return rows or []
        except Exception as e:
            logger.error(f"读取情绪周期区间数据错误: {e}")
            return []

    # ══════════════════════════════════════════════════════════
    #  涨跌停分时数据
    # ══════════════════════════════════════════════════════════

    async def save_limit_timeseries(self, timeseries_data: list, trade_date: date) -> bool:
        if not timeseries_data:
            return False
        try:
            rows = []
            for point in timeseries_data:
                t = datetime.strptime(point['time'], '%H:%M').time()
                rows.append((
                    trade_date, t,
                    point['limit_up_count'], point['limit_down_count'],
                    point.get('average_price', 0), point.get('up_count', 0), point.get('down_5_count', 0)
                ))
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.executemany(
                        """INSERT INTO limit_timeseries 
                           (trade_date, time_point, limit_up_count, limit_down_count, average_price, up_count, down_5_count)
                           VALUES (%s, %s, %s, %s, %s, %s, %s) AS new
                           ON DUPLICATE KEY UPDATE 
                           limit_up_count=new.limit_up_count,
                           limit_down_count=new.limit_down_count,
                           average_price=IF(new.average_price > 0, new.average_price, limit_timeseries.average_price),
                           up_count=new.up_count,
                           down_5_count=new.down_5_count""",
                        rows,
                    )
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存涨跌停分时数据错误: {e}")
            return False

    async def batch_update_avg_price(self, points: list) -> bool:
        """批量更新 limit_timeseries 的 average_price（纯 UPDATE，不碰其他列）

        用于 A股平均股价定时任务(880003)，与采样器的 limit_up/down 写入互不干扰
        """
        if not points:
            return False
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.executemany(
                        """INSERT INTO limit_timeseries
                           (trade_date, time_point, average_price)
                           VALUES (%(trade_date)s, %(time_point)s, %(average_price)s)
                           ON DUPLICATE KEY UPDATE
                           average_price = VALUES(average_price)""",
                        points,
                    )
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"批量更新平均股价失败: {e}")
            return False

    async def get_limit_timeseries(self, trade_date: date = None) -> list:
        if trade_date is None:
            trade_date = datetime.now().date()
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT time_point, limit_up_count, limit_down_count, average_price, up_count, down_5_count "
                        "FROM limit_timeseries WHERE trade_date = %s ORDER BY time_point",
                        (trade_date,))
                    rows = await cursor.fetchall()
            result = []
            for row in rows:
                t = row['time_point']
                if isinstance(t, timedelta):
                    h, m = t.seconds // 3600, (t.seconds % 3600) // 60
                    time_str = f"{h:02d}:{m:02d}"
                else:
                    time_str = t.strftime('%H:%M')
                result.append({
                    'time': time_str, 
                    'limit_up_count': row['limit_up_count'],
                    'limit_down_count': row['limit_down_count'],
                    'average_price': float(row.get('average_price', 0)),
                    'up_count': row.get('up_count', 0),
                    'down_5_count': row.get('down_5_count', 0)
                })
            return result
        except Exception as e:
            logger.error(f"读取涨跌停分时数据错误: {e}")
            return []

    # ══════════════════════════════════════════════════════════
    #  涨停板统计
    # ══════════════════════════════════════════════════════════

    async def save_limit_board_statistics(self, statistics: Dict[str, Any]) -> bool:
        try:
            trade_datetime = datetime.strptime(statistics['date'], '%Y-%m-%d %H:%M:%S')
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """INSERT INTO limit_board_statistics
                           (trade_date, trade_time, data_source, bomb_rate, seal_amount,
                            max_board_stock, max_board_count, max_board_change,
                            one_board, two_board, three_board, high_board,
                            one_board_rate, two_board_rate, three_board_rate, high_board_rate,
                            limit_up_count, bomb_count)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) AS new
                           ON DUPLICATE KEY UPDATE
                           data_source=new.data_source, bomb_rate=new.bomb_rate,
                           seal_amount=new.seal_amount, max_board_stock=new.max_board_stock,
                           max_board_count=new.max_board_count, max_board_change=new.max_board_change,
                           one_board=new.one_board, two_board=new.two_board,
                           three_board=new.three_board, high_board=new.high_board,
                           one_board_rate=new.one_board_rate, two_board_rate=new.two_board_rate,
                           three_board_rate=new.three_board_rate, high_board_rate=new.high_board_rate,
                           limit_up_count=new.limit_up_count, bomb_count=new.bomb_count""",
                        (trade_datetime.date(), trade_datetime, statistics['data_source'],
                         statistics['bomb_rate'], statistics['seal_amount'],
                         statistics['max_board_stock'], statistics['max_board_count'],
                         statistics['max_board_change'], statistics['one_board'],
                         statistics['two_board'], statistics['three_board'], statistics['high_board'],
                         statistics['one_board_rate'], statistics['two_board_rate'],
                         statistics['three_board_rate'], statistics['high_board_rate'],
                         statistics['limit_up_count'], statistics['bomb_count']),
                    )
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存涨停板统计数据错误: {e}")
            return False

    async def get_limit_board_statistics(self, trade_date: date = None) -> Optional[Dict[str, Any]]:
        if trade_date is None:
            trade_date = datetime.now().date()
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT * FROM limit_board_statistics WHERE trade_date = %s "
                        "ORDER BY trade_time DESC LIMIT 1", (trade_date,))
                    result = await cursor.fetchone()
            if result:
                result['date'] = result['trade_time'].strftime('%Y-%m-%d %H:%M:%S')
                return result
            return None
        except Exception as e:
            logger.error(f"读取涨停板统计数据错误: {e}")
            return None

    async def get_limit_board_statistics_history(self, limit: int = 30, end_date: str = None) -> List[Dict[str, Any]]:
        """批量拉取最近 N 天的涨停板统计数据，按日期正序排列"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    # 使用子查询按日期去重取最新一条，再外层排序
                    query = """SELECT t.* FROM limit_board_statistics t
                           INNER JOIN (
                               SELECT trade_date, MAX(trade_time) as max_time
                               FROM limit_board_statistics
                               {where_clause}
                               GROUP BY trade_date
                           ) max_t ON t.trade_date = max_t.trade_date AND t.trade_time = max_t.max_time
                           ORDER BY t.trade_date DESC LIMIT %s"""
                    where_clause = "WHERE trade_date <= %s" if end_date else ""
                    formatted_query = query.format(where_clause=where_clause)
                    
                    if end_date:
                        await cursor.execute(formatted_query, (end_date, limit))
                    else:
                        await cursor.execute(formatted_query, (limit,))
                    rows = await cursor.fetchall()
            if rows:
                results = []
                # 反转列表，使其按日期正序排列 (最老的在前)
                for row in reversed(rows):
                    row['date'] = row['trade_time'].strftime('%Y-%m-%d %H:%M:%S')
                    # Convert Decimals to float
                    for key in row:
                        if hasattr(row[key], 'normalize'):  # Simple decimal check
                            row[key] = float(row[key])
                    results.append(row)
                return results
            return []
        except Exception as e:
            logger.error(f"读取历史涨停板统计数据错误: {e}")
            return []

    # ══════════════════════════════════════════════════════════
    #  每日涨停股明细
    # ══════════════════════════════════════════════════════════

    async def save_limit_up_stocks(self, stocks: list, trade_date: date = None, replace: bool = True) -> bool:
        import json as _json
        if trade_date is None:
            trade_date = datetime.now().date()
        try:
            now = datetime.now()
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    if replace:
                        await cursor.execute("DELETE FROM limit_up_stocks WHERE trade_date = %s", (trade_date,))
                    for item in (stocks or []):
                        raw = item.get("raw") if isinstance(item, dict) else None
                        raw_json = _json.dumps(raw, ensure_ascii=False, default=str) if raw else None
                        await cursor.execute(
                            """INSERT INTO limit_up_stocks
                               (trade_date, trade_time, data_source, code, name, latest_price,
                                change_pct, first_limit_time, last_limit_time, open_times,
                                board_count, limit_stat, turnover_rate, amount, seal_amount,
                                circulation_value, industry, reason, raw_json)
                               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) AS new
                               ON DUPLICATE KEY UPDATE
                               trade_time=new.trade_time, data_source=new.data_source,
                               name=new.name, latest_price=new.latest_price,
                               change_pct=new.change_pct, first_limit_time=new.first_limit_time,
                               last_limit_time=new.last_limit_time, open_times=new.open_times,
                               board_count=new.board_count, limit_stat=new.limit_stat,
                               turnover_rate=new.turnover_rate, amount=new.amount,
                               seal_amount=new.seal_amount, circulation_value=new.circulation_value,
                               industry=new.industry, reason=new.reason, raw_json=new.raw_json""",
                            (trade_date, item.get("trade_time") or now,
                             item.get("data_source", "东方财富"), str(item.get("code", "")),
                             str(item.get("name", "")), item.get("latest_price"),
                             item.get("change_pct"), item.get("first_limit_time", ""),
                             item.get("last_limit_time", ""), int(item.get("open_times", 0) or 0),
                             int(item.get("board_count", 1) or 1), item.get("limit_stat", ""),
                             round(float(item.get("turnover_rate", 0) or 0), 2), item.get("amount"),
                             item.get("seal_amount"), item.get("circulation_value"),
                             item.get("industry", ""), item.get("reason", ""), raw_json),
                        )
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存每日涨停股明细错误: {e}")
            return False

    async def get_limit_up_stocks(self, trade_date: date = None) -> list:
        if trade_date is None:
            trade_date = datetime.now().date()
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT * FROM limit_up_stocks WHERE trade_date = %s "
                        "ORDER BY board_count DESC, first_limit_time ASC, code ASC",
                        (trade_date,))
                    rows = await cursor.fetchall()
            result = []
            for row in rows:
                item = dict(row)
                for key in ("latest_price", "change_pct", "turnover_rate", "amount", "seal_amount", "circulation_value"):
                    if item.get(key) is not None:
                        item[key] = float(item[key])
                item["date"] = str(item.get("trade_date", ""))
                result.append(item)
            return result
        except Exception as e:
            logger.error(f"读取每日涨停股明细错误: {e}")
            return []

    # ══════════════════════════════════════════════════════════
    #  打板效应
    # ══════════════════════════════════════════════════════════

    async def save_limit_board_effect(self, effect: Dict[str, Any]) -> bool:
        try:
            trade_datetime = datetime.strptime(effect['date'], '%Y-%m-%d %H:%M:%S')
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """INSERT INTO limit_board_effect
                           (trade_date, trade_time, data_source, non_yizi_count,
                            success_rate, profit_rate, comprehensive_score,
                            dist_down_10, dist_down_8, dist_down_6, dist_down_4, dist_down_2,
                            dist_flat, dist_up_2, dist_up_4, dist_up_6, dist_up_8, dist_up_10,
                            success_count, total_count)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                           ON DUPLICATE KEY UPDATE
                           data_source=VALUES(data_source), non_yizi_count=VALUES(non_yizi_count),
                           success_rate=VALUES(success_rate), profit_rate=VALUES(profit_rate),
                           comprehensive_score=VALUES(comprehensive_score),
                           dist_down_10=VALUES(dist_down_10), dist_down_8=VALUES(dist_down_8),
                           dist_down_6=VALUES(dist_down_6), dist_down_4=VALUES(dist_down_4),
                           dist_down_2=VALUES(dist_down_2), dist_flat=VALUES(dist_flat),
                           dist_up_2=VALUES(dist_up_2), dist_up_4=VALUES(dist_up_4),
                           dist_up_6=VALUES(dist_up_6), dist_up_8=VALUES(dist_up_8),
                           dist_up_10=VALUES(dist_up_10), success_count=VALUES(success_count),
                           total_count=VALUES(total_count)""",
                        (trade_datetime.date(), trade_datetime, effect['data_source'],
                         effect['non_yizi_count'], effect['success_rate'],
                         effect['profit_rate'], effect['comprehensive_score'],
                         effect['dist_down_10'], effect['dist_down_8'], effect['dist_down_6'],
                         effect['dist_down_4'], effect['dist_down_2'], effect['dist_flat'],
                         effect['dist_up_2'], effect['dist_up_4'], effect['dist_up_6'],
                         effect['dist_up_8'], effect['dist_up_10'],
                         effect['success_count'], effect['total_count']),
                    )
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存打板效应数据错误: {e}")
            return False

    async def get_limit_board_effect(self, trade_date: date = None) -> Optional[Dict[str, Any]]:
        if trade_date is None:
            trade_date = datetime.now().date()
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT * FROM limit_board_effect WHERE trade_date = %s "
                        "ORDER BY trade_time DESC LIMIT 1", (trade_date,))
                    result = await cursor.fetchone()
            if result:
                result['date'] = result['trade_time'].strftime('%Y-%m-%d %H:%M:%S')
                return result
            return None
        except Exception as e:
            logger.error(f"读取打板效应数据错误: {e}")
            return None

    async def get_limit_board_effect_history(self, limit: int = 30, end_date: str = None) -> List[Dict[str, Any]]:
        """批量拉取最近 N 天的打板效应数据，按日期正序排列"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    # 使用子查询按日期去重取最新一条，再外层排序
                    query = """SELECT t.* FROM limit_board_effect t
                           INNER JOIN (
                               SELECT trade_date, MAX(trade_time) as max_time
                               FROM limit_board_effect
                               {where_clause}
                               GROUP BY trade_date
                           ) max_t ON t.trade_date = max_t.trade_date AND t.trade_time = max_t.max_time
                           ORDER BY t.trade_date DESC LIMIT %s"""
                    where_clause = "WHERE trade_date <= %s" if end_date else ""
                    formatted_query = query.format(where_clause=where_clause)
                    
                    if end_date:
                        await cursor.execute(formatted_query, (end_date, limit))
                    else:
                        await cursor.execute(formatted_query, (limit,))
                    rows = await cursor.fetchall()
            if rows:
                results = []
                for row in reversed(rows):
                    row['date'] = row['trade_time'].strftime('%Y-%m-%d %H:%M:%S')
                    for key in row:
                        if hasattr(row[key], 'normalize'):
                            row[key] = float(row[key])
                    results.append(row)
                return results
            return []
        except Exception as e:
            logger.error(f"读取历史打板效应数据错误: {e}")
            return []

    # ══════════════════════════════════════════════════════════
    #  热点题材板块
    # ══════════════════════════════════════════════════════════

    async def save_hot_sectors(self, sectors: list) -> bool:
        if not sectors:
            return False
        try:
            trade_date = datetime.strptime(sectors[0]['date'], '%Y-%m-%d %H:%M:%S').date()
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute("DELETE FROM hot_sectors WHERE trade_date = %s", (trade_date,))
                    for sector in sectors:
                        trade_datetime = datetime.strptime(sector['date'], '%Y-%m-%d %H:%M:%S')
                        await cursor.execute(
                            """INSERT INTO hot_sectors
                               (trade_date, trade_time, data_source, sector_name, concept_code,
                                avg_change, limit_up_count, leader_stock, leader_code,
                                leader_change, strength, stock_count, `rank`, up_count,
                                down_count, net_money_flow, turnover, main_inflow, main_outflow)
                               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                            (trade_date, trade_datetime, sector['data_source'],
                             sector['sector_name'], sector.get('concept_code', ''),
                             sector['avg_change'], sector['limit_up_count'],
                             sector['leader_stock'], sector['leader_code'],
                             sector['leader_change'], sector['strength'],
                             sector['stock_count'], sector.get('rank', 0),
                             sector.get('up_count', 0), sector.get('down_count', 0),
                             sector.get('net_money_flow', 0), sector.get('turnover', 0),
                             sector.get('main_inflow', 0), sector.get('main_outflow', 0)),
                        )
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存热点题材数据错误: {e}")
            return False

    async def get_hot_sectors(self, trade_date: date = None, limit: int = 50) -> list:
        if trade_date is None:
            trade_date = datetime.now().date()
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT * FROM hot_sectors WHERE trade_date = %s "
                        "ORDER BY avg_change DESC LIMIT %s", (trade_date, limit))
                    results = await cursor.fetchall()
            for r in results:
                r['date'] = r['trade_time'].strftime('%Y-%m-%d %H:%M:%S')
                for key in ('avg_change', 'leader_change', 'net_money_flow', 'turnover'):
                    if key in r and r[key] is not None:
                        r[key] = float(r[key])
            return results
        except Exception as e:
            logger.error(f"读取热点题材数据错误: {e}")
            return []

    # ══════════════════════════════════════════════════════════
    #  市场成交额与资金流向
    # ══════════════════════════════════════════════════════════

    async def save_market_volume_data(self, volume_data: Dict[str, Any]) -> bool:
        import math, json

        def clean(v, default=0):
            if v is None: return default
            if isinstance(v, float) and (math.isnan(v) or math.isinf(v)): return default
            return v

        # 序列化 north_trend
        north_trend = volume_data.get('north_trend', [])
        north_trend_json = json.dumps(north_trend, ensure_ascii=False) if north_trend else None

        try:
            trade_datetime = datetime.strptime(volume_data['date'], '%Y-%m-%d %H:%M:%S')
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """INSERT INTO market_volume_data
                           (trade_date, trade_time, data_source, sh_volume, sz_volume,
                            total_volume, yesterday_volume, volume_change, volume_change_pct,
                            sh_connect_net, sz_connect_net, north_net, main_net, north_trend_json)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) AS new
                           ON DUPLICATE KEY UPDATE
                           data_source=new.data_source, sh_volume=new.sh_volume,
                           sz_volume=new.sz_volume, total_volume=new.total_volume,
                           yesterday_volume=new.yesterday_volume, volume_change=new.volume_change,
                           volume_change_pct=new.volume_change_pct, sh_connect_net=new.sh_connect_net,
                           sz_connect_net=new.sz_connect_net, north_net=new.north_net,
                           main_net=IF(new.main_net != 0, new.main_net, market_volume_data.main_net), north_trend_json=new.north_trend_json""",
                        (trade_datetime.date(), trade_datetime, volume_data['data_source'],
                         clean(volume_data.get('sh_volume')), clean(volume_data.get('sz_volume')),
                         clean(volume_data.get('total_volume')), clean(volume_data.get('yesterday_volume')),
                         clean(volume_data.get('volume_change')), clean(volume_data.get('volume_change_pct')),
                         clean(volume_data.get('sh_connect_net')), clean(volume_data.get('sz_connect_net')),
                         clean(volume_data.get('north_net')), clean(volume_data.get('main_net')),
                         north_trend_json),
                    )
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存市场成交额数据错误: {e}")
            return False

    async def get_market_volume_data(self, trade_date: date = None) -> Optional[Dict[str, Any]]:
        from stock_ai_system.trading_utils import is_pre_market_or_holiday
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    if trade_date is not None:
                        await cursor.execute(
                            "SELECT * FROM market_volume_data WHERE trade_date = %s "
                            "ORDER BY trade_time DESC LIMIT 1", (trade_date,))
                        result = await cursor.fetchone()
                    else:
                        if is_pre_market_or_holiday():
                            await cursor.execute(
                                "SELECT * FROM market_volume_data WHERE total_volume > 0 "
                                "ORDER BY trade_date DESC, trade_time DESC LIMIT 1"
                            )
                            result = await cursor.fetchone()
                        else:
                            today = datetime.now().date()
                            await cursor.execute(
                                "SELECT * FROM market_volume_data WHERE trade_date = %s "
                                "ORDER BY trade_time DESC LIMIT 1", (today,))
                            result = await cursor.fetchone()
                            if not result:
                                await cursor.execute(
                                    "SELECT * FROM market_volume_data WHERE total_volume > 0 "
                                    "ORDER BY trade_date DESC, trade_time DESC LIMIT 1"
                                )
                                result = await cursor.fetchone()
            if result:
                result['date'] = result['trade_time'].strftime('%Y-%m-%d %H:%M:%S')

                # 趋势数据：直接从 market_volume_data 表拉取最近30个交易日
                result['trend_data'] = await self._get_volume_trend_from_market(days=30)

                # 加载北向趋势
                import json
                north_trend_json = result.get('north_trend_json')
                if north_trend_json:
                    try:
                        result['north_trend'] = json.loads(north_trend_json) if isinstance(north_trend_json, str) else north_trend_json
                    except (json.JSONDecodeError, TypeError):
                        result['north_trend'] = []
                else:
                    result['north_trend'] = []

                # 去掉 JSON 原始字段，避免序列化问题
                result.pop('north_trend_json', None)

                return result
            return None
        except Exception as e:
            logger.error(f"读取市场成交额数据错误: {e}")
            return None

    async def _get_volume_trend_from_market(self, days: int = 30) -> list:
        """从 market_volume_data 表拉取最近 N 个交易日的成交额趋势"""
        try:
            from stock_ai_system.trading_utils import is_pre_market_or_holiday
            where_sql = "WHERE total_volume > 0"
            query_params = []
            if is_pre_market_or_holiday():
                where_sql += " AND trade_date < %s"
                query_params.append(datetime.now().date())
            query_params.append(days)

            sql = (
                f"SELECT trade_date, "
                f"MAX(sh_volume) AS sh_volume, "
                f"MAX(sz_volume) AS sz_volume, "
                f"MAX(total_volume) AS total_volume "
                f"FROM market_volume_data "
                f"{where_sql} "
                f"GROUP BY trade_date "
                f"ORDER BY trade_date DESC LIMIT %s"
            )
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(sql, tuple(query_params))
                    rows = await cursor.fetchall()
            result = []
            for row in reversed(rows):
                result.append({
                    'date': row['trade_date'].strftime('%Y-%m-%d'),
                    'sh_volume': float(row['sh_volume']) if row['sh_volume'] else 0,
                    'sz_volume': float(row['sz_volume']) if row['sz_volume'] else 0,
                    'total_volume': float(row['total_volume']) if row['total_volume'] else 0,
                })
            # 如果从 market_volume_data 表获取的数据条数少于 days，尝试结合或回退 volume_trend_data 表
            if len(result) < days:
                trend_tbl = await self.get_volume_trend_data(days=days)
                if len(trend_tbl) > len(result):
                    return trend_tbl
            return result
        except Exception as e:
            logger.error(f"读取市场成交额趋势数据错误: {e}")
            return []

    async def save_volume_trend_data(self, trend_data: list) -> bool:
        if not trend_data:
            return False
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    for dp in trend_data:
                        date_str = dp.get('date', '')
                        if not date_str:
                            continue
                        try:
                            if len(date_str) == 10 and '-' in date_str:
                                td = datetime.strptime(date_str, '%Y-%m-%d').date()
                            elif '/' in date_str:
                                td = datetime.strptime(f"{datetime.now().year}/{date_str}", '%Y/%m/%d').date()
                            else:
                                td = datetime.strptime(date_str, '%Y-%m-%d').date()
                        except ValueError:
                            continue
                        await cursor.execute(
                            """INSERT INTO volume_trend_data (trade_date, sh_volume, sz_volume, total_volume)
                               VALUES (%s,%s,%s,%s) AS new
                               ON DUPLICATE KEY UPDATE
                               sh_volume=new.sh_volume, sz_volume=new.sz_volume,
                               total_volume=new.total_volume""",
                            (td, dp.get('sh_volume', 0), dp.get('sz_volume', 0), dp.get('total_volume', 0)),
                        )
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存成交额趋势数据错误: {e}")
            return False

    async def get_volume_trend_data(self, days: int = 30) -> list:
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT trade_date, sh_volume, sz_volume, total_volume "
                        "FROM volume_trend_data ORDER BY trade_date DESC LIMIT %s", (days,))
                    rows = await cursor.fetchall()
            result = []
            for row in reversed(rows):
                result.append({
                    'date': row['trade_date'].strftime('%Y-%m-%d'),
                    'sh_volume': float(row['sh_volume']) if row['sh_volume'] else 0,
                    'sz_volume': float(row['sz_volume']) if row['sz_volume'] else 0,
                    'total_volume': float(row['total_volume']) if row['total_volume'] else 0,
                })
            return result
        except Exception as e:
            logger.error(f"读取成交额趋势数据错误: {e}")
            return []

    # ══════════════════════════════════════════════════════════
    #  新闻
    # ══════════════════════════════════════════════════════════

    async def save_news_overview(self, overview: Dict[str, Any], trade_date: date = None) -> bool:
        import json as _json
        try:
            if trade_date is None:
                trade_date = shanghai_now().date()
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """INSERT INTO news_overview
                           (trade_date, total_count, positive_count, neutral_count, negative_count,
                            positive_pct, neutral_pct, negative_pct, keywords_json,
                            top_negative_json, trend_json, update_time)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) AS new
                           ON DUPLICATE KEY UPDATE
                           total_count=new.total_count, positive_count=new.positive_count,
                           neutral_count=new.neutral_count, negative_count=new.negative_count,
                           positive_pct=new.positive_pct, neutral_pct=new.neutral_pct,
                           negative_pct=new.negative_pct, keywords_json=new.keywords_json,
                           top_negative_json=new.top_negative_json, trend_json=new.trend_json,
                           update_time=new.update_time""",
                        (trade_date, overview.get('total_count', 0),
                         overview.get('positive_count', 0), overview.get('neutral_count', 0),
                         overview.get('negative_count', 0), overview.get('positive_pct', 0),
                         overview.get('neutral_pct', 0), overview.get('negative_pct', 0),
                         _json.dumps(overview.get('keywords', []), ensure_ascii=False),
                         _json.dumps(overview.get('top_negative', []), ensure_ascii=False),
                         _json.dumps(overview.get('trend', []), ensure_ascii=False),
                         shanghai_now()),
                    )
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存新闻概览数据错误: {e}")
            return False

    async def get_news_overview(self, trade_date: date = None) -> Optional[Dict[str, Any]]:
        import json as _json
        if trade_date is None:
            trade_date = shanghai_now().date()
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT * FROM news_overview WHERE trade_date = %s LIMIT 1", (trade_date,))
                    result = await cursor.fetchone()
            if not result:
                return None
            kw = result.get('keywords_json', '[]')
            tn = result.get('top_negative_json', '[]')
            tr = result.get('trend_json', '[]')
            ai_json = result.get('ai_analysis_json', '{}')
            if isinstance(kw, str): kw = _json.loads(kw)
            if isinstance(tn, str): tn = _json.loads(tn)
            if isinstance(tr, str): tr = _json.loads(tr)
            if isinstance(ai_json, str) and ai_json.strip():
                try: ai_json = _json.loads(ai_json)
                except Exception: ai_json = {}
            elif not ai_json: ai_json = {}
            
            return {
                'total_count': int(result.get('total_count', 0)),
                'positive_count': int(result.get('positive_count', 0)),
                'neutral_count': int(result.get('neutral_count', 0)),
                'negative_count': int(result.get('negative_count', 0)),
                'positive_pct': float(result.get('positive_pct', 0)),
                'neutral_pct': float(result.get('neutral_pct', 0)),
                'negative_pct': float(result.get('negative_pct', 0)),
                'keywords': kw or [],
                'top_negative': tn or [],
                'trend': tr or [],
                'ai_analysis_json': ai_json,
                'update_time': str(result.get('update_time', '')),
                'from_database': True,
            }
        except Exception as e:
            logger.error(f"读取新闻概览数据错误: {e}")
            return None

    async def get_latest_news_overview_with_ai(self) -> Optional[Dict[str, Any]]:
        """获取数据库中最近一条包含有效 AI 分析结果的新闻概览记录（用于非交易日或盘前智能回退展示）"""
        import json as _json
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """
                        SELECT * FROM news_overview
                        WHERE ai_analysis_json IS NOT NULL
                          AND ai_analysis_json != ''
                          AND ai_analysis_json != '{}'
                        ORDER BY trade_date DESC, update_time DESC
                        LIMIT 1
                        """
                    )
                    result = await cursor.fetchone()
            if not result:
                return None
            kw = result.get('keywords_json', '[]')
            tn = result.get('top_negative_json', '[]')
            tr = result.get('trend_json', '[]')
            ai_json = result.get('ai_analysis_json', '{}')
            if isinstance(kw, str): kw = _json.loads(kw)
            if isinstance(tn, str): tn = _json.loads(tn)
            if isinstance(tr, str): tr = _json.loads(tr)
            if isinstance(ai_json, str) and ai_json.strip():
                try: ai_json = _json.loads(ai_json)
                except Exception: ai_json = {}
            elif not ai_json: ai_json = {}

            return {
                'total_count': int(result.get('total_count', 0)),
                'positive_count': int(result.get('positive_count', 0)),
                'neutral_count': int(result.get('neutral_count', 0)),
                'negative_count': int(result.get('negative_count', 0)),
                'positive_pct': float(result.get('positive_pct', 0)),
                'neutral_pct': float(result.get('neutral_pct', 0)),
                'negative_pct': float(result.get('negative_pct', 0)),
                'keywords': kw or [],
                'top_negative': tn or [],
                'trend': tr or [],
                'ai_analysis_json': ai_json,
                'trade_date': str(result.get('trade_date', '')),
                'update_time': str(result.get('update_time', '')),
                'from_database': True,
            }
        except Exception as e:
            logger.error(f"读取最新有效AI研报概览错误: {e}")
            return None

    @staticmethod
    def _parse_date_from_publish_time(publish_time: str) -> date:
        if not publish_time:
            return datetime.now().date()
        pt = str(publish_time).strip()
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%Y%m%d", "%Y/%m/%d %H:%M:%S", "%Y/%m/%d"):
            try: return datetime.strptime(pt, fmt).date()
            except ValueError: continue
        try: return datetime.strptime(pt[:10], "%Y-%m-%d").date()
        except Exception: pass
        return datetime.now().date()

    async def save_news_list(self, news_list: list) -> bool:
        if not news_list:
            return False
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    for item in news_list:
                        td = self._parse_date_from_publish_time(item.get('publish_time', ''))
                        await cursor.execute(
                            """INSERT INTO news_list
                               (trade_date, title, content, source, publish_time, url, sentiment, sentiment_score)
                               VALUES (%s,%s,%s,%s,%s,%s,%s,%s) AS new
                               ON DUPLICATE KEY UPDATE
                               content=new.content, source=new.source,
                               publish_time=new.publish_time, url=new.url,
                               sentiment=new.sentiment, sentiment_score=new.sentiment_score""",
                            (td, item.get('title', '')[:500], item.get('content', ''),
                             item.get('source', ''), item.get('publish_time', ''),
                             item.get('url', ''), item.get('sentiment', 'neutral'),
                             item.get('sentiment_score', 0)),
                        )
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存新闻列表数据错误: {e}")
            return False

    async def get_news_list(self, trade_date: date = None, sentiment: str = None, keyword: str = None) -> list:
        if trade_date is None:
            trade_date = datetime.now().date()
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    query = "SELECT * FROM news_list WHERE trade_date = %s"
                    params = [trade_date]

                    if sentiment:
                        query += " AND sentiment = %s"
                        params.append(sentiment)
                    
                    if keyword:
                        query += " AND (title LIKE %s OR content LIKE %s)"
                        params.append(f"%{keyword}%")
                        params.append(f"%{keyword}%")
                    
                    query += " ORDER BY publish_time DESC"

                    await cursor.execute(query, tuple(params))
                    rows = await cursor.fetchall()
            result = []
            for row in rows:
                result.append({
                    'title': str(row.get('title', '')), 'content': str(row.get('content', '')),
                    'source': str(row.get('source', '')), 'publish_time': str(row.get('publish_time', '')),
                    'url': str(row.get('url', '')), 'sentiment': str(row.get('sentiment', 'neutral')),
                    'sentiment_score': float(row.get('sentiment_score', 0)),
                })
            return result
        except Exception as e:
            logger.error(f"读取新闻列表数据错误: {e}")
            return []

    async def get_daily_sentiment_stats(self, target_date: date) -> Optional[Dict[str, Any]]:
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """SELECT COUNT(*) AS total_count,
                           SUM(CASE WHEN sentiment='positive' THEN 1 ELSE 0 END) AS positive_count,
                           SUM(CASE WHEN sentiment='neutral' THEN 1 ELSE 0 END) AS neutral_count,
                           SUM(CASE WHEN sentiment='negative' THEN 1 ELSE 0 END) AS negative_count
                           FROM news_list WHERE trade_date = %s""", (target_date,))
                    row = await cursor.fetchone()
            if not row or int(row.get('total_count', 0)) == 0:
                return None
            total = int(row['total_count']); pos = int(row['positive_count'])
            neu = int(row['neutral_count']); neg = int(row['negative_count'])
            return {
                'total_count': total, 'positive_count': pos, 'neutral_count': neu,
                'negative_count': neg,
                'positive_pct': round(pos / total * 100, 1) if total else 0,
                'neutral_pct': round(neu / total * 100, 1) if total else 0,
                'negative_pct': round(neg / total * 100, 1) if total else 0,
                'avg_sentiment_score': round((pos - neg) / total, 3) if total else 0.0,
            }
        except Exception as e:
            logger.error(f"获取 {target_date} 情绪统计失败: {e}")
            return None

    # ══════════════════════════════════════════════════════════
    #  北向资金
    # ══════════════════════════════════════════════════════════

    async def save_north_flow_data(self, flow_list: list) -> bool:
        if not flow_list:
            return False
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    dates = {item.get('trade_date', '') for item in flow_list if item.get('trade_date')}
                    for d in dates:
                        await cursor.execute("DELETE FROM north_flow_data WHERE trade_date = %s", (d,))
                    for item in flow_list:
                        d = item.get('trade_date', '')
                        if not d: continue
                        await cursor.execute(
                            """INSERT INTO north_flow_data
                               (trade_date, north_net, sh_net, sz_net, north_buy, north_sell, data_source)
                               VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                            (d, float(item.get('north_net', 0)), float(item.get('sh_net', 0)),
                             float(item.get('sz_net', 0)), float(item.get('north_buy', 0)),
                             float(item.get('north_sell', 0)), item.get('data_source', '')),
                        )
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存北向资金数据错误: {e}")
            return False

    async def get_north_flow_data(self, days: int = 30) -> list:
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT * FROM north_flow_data ORDER BY trade_date DESC LIMIT %s", (days,))
                    rows = await cursor.fetchall()
            result = []
            for row in rows:
                result.append({
                    'trade_date': str(row.get('trade_date', '')),
                    'north_net': float(row.get('north_net', 0)), 'sh_net': float(row.get('sh_net', 0)),
                    'sz_net': float(row.get('sz_net', 0)), 'north_buy': float(row.get('north_buy', 0)),
                    'north_sell': float(row.get('north_sell', 0)), 'data_source': row.get('data_source', ''),
                })
            result.sort(key=lambda x: x['trade_date'])
            return result
        except Exception as e:
            logger.error(f"读取北向资金数据错误: {e}")
            return []

    # ══════════════════════════════════════════════════════════
    #  核心龙头
    # ══════════════════════════════════════════════════════════

    async def save_core_leader(self, data: Dict[str, Any]) -> bool:
        leaders = data.get("leaders", [])
        if not leaders:
            return False
        try:
            now = datetime.now(); trade_date = now.date()
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute("DELETE FROM core_leader WHERE trade_date = %s", (trade_date,))
                    for item in leaders:
                        await cursor.execute(
                            """INSERT INTO core_leader
                               (trade_date, trade_time, `rank`, code, name, change_pct, board_count,
                                seal_time, turnover, market_cap, turnover_rate, title_stats, industry,
                                latest_price, is_yizi, is_new_high, score, leader_type, label, theme,
                                total_limit_up, review, data_source)
                               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                            (trade_date, now, item.get("rank", 0), item.get("code", ""),
                             item.get("name", ""), float(item.get("change_pct", 0)),
                             int(item.get("board_count", 1)), item.get("seal_time", ""),
                             float(item.get("turnover", 0) or 0), float(item.get("market_cap", 0) or 0),
                             round(float(item.get("turnover_rate", 0) or 0), 2), item.get("title_stats", ""),
                             item.get("industry", ""), float(item.get("latest_price", 0) or 0),
                             1 if item.get("is_yizi") else 0, 1 if item.get("is_new_high") else 0,
                             float(item.get("score", 0)), item.get("leader_type", ""),
                             item.get("label", ""), item.get("theme", ""),
                             int(data.get("total_limit_up", 0)), data.get("review", ""), "东方财富"),
                        )
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存核心龙头数据错误: {e}")
            return False

    async def get_core_leader(self, trade_date: date = None) -> Optional[Dict[str, Any]]:
        if trade_date is None:
            trade_date = datetime.now().date()
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT * FROM core_leader WHERE trade_date = %s ORDER BY `rank` ASC",
                        (trade_date,))
                    rows = await cursor.fetchall()
            if not rows:
                return None
            leaders = []
            for row in rows:
                leaders.append({
                    "rank": row["rank"], "code": row["code"], "name": row["name"],
                    "change_pct": float(row["change_pct"]) if row["change_pct"] else 0,
                    "board_count": row["board_count"], "seal_time": row.get("seal_time", ""),
                    "turnover": float(row["turnover"]) if row["turnover"] else None,
                    "market_cap": float(row["market_cap"]) if row["market_cap"] else None,
                    "turnover_rate": float(row["turnover_rate"]) if row["turnover_rate"] else None,
                    "title_stats": row.get("title_stats", ""), "industry": row.get("industry", ""),
                    "latest_price": float(row["latest_price"]) if row["latest_price"] else None,
                    "is_yizi": bool(row.get("is_yizi", 0)),
                    "is_new_high": bool(row.get("is_new_high", 0)),
                    "score": float(row["score"]) if row["score"] else 0,
                    "leader_type": row.get("leader_type", ""), "label": row.get("label", ""),
                    "theme": row.get("theme", ""),
                })
            return {
                "leaders": leaders,
                "review": rows[0].get("review", "") if rows else "",
                "total_limit_up": rows[0].get("total_limit_up", 0) if rows else 0,
                "update_time": rows[0].get("trade_time", "").strftime("%Y-%m-%d %H:%M:%S")
                if rows and rows[0].get("trade_time") else "",
            }
        except Exception as e:
            logger.error(f"读取核心龙头数据错误: {e}")
            return None

    # ══════════════════════════════════════════════════════════
    #  概念映射缓存
    # ══════════════════════════════════════════════════════════

    async def save_stock_concept_map(self, code_concept_map: dict) -> bool:
        try:
            today = date.today(); cutoff = today - timedelta(days=7)
            rows = []
            for code, concepts in code_concept_map.items():
                if not code or not concepts: continue
                for c in concepts:
                    if c and str(c).strip():
                        rows.append((code, str(c).strip(), today))
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute("DELETE FROM stock_concept_map WHERE update_date < %s", (cutoff,))
                    await cursor.execute("DELETE FROM stock_concept_map WHERE update_date = %s", (today,))
                    if rows:
                        await cursor.executemany(
                            "INSERT IGNORE INTO stock_concept_map (code, concept_name, update_date) "
                            "VALUES (%s, %s, %s)", rows)
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存概念映射错误: {e}")
            return False

    # ══════════════════════════════════════════════════════════
    #  概念板块快照
    # ══════════════════════════════════════════════════════════

    async def save_concept_board_snapshot(self, items: list, trade_date: date = None) -> bool:
        if not items:
            return False
        if trade_date is None: trade_date = datetime.now().date()
        try:
            now = datetime.now()
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "DELETE FROM hot_sectors WHERE trade_date = %s AND data_source = %s",
                        (trade_date, "concept_board_realtime"))
                    for idx, item in enumerate(items):
                        await cursor.execute(
                            """INSERT INTO hot_sectors
                               (trade_date, trade_time, data_source, sector_name, concept_code,
                                avg_change, limit_up_count, leader_stock, leader_code,
                                leader_change, strength, stock_count, `rank`, up_count,
                                down_count, net_money_flow, turnover, main_inflow, main_outflow)
                               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                            (trade_date, now, "concept_board_realtime",
                             item.get("sectorName", ""), item.get("sectorCode", ""),
                             item.get("changePct", 0), int(item.get("limitUpCount", 0)),
                             item.get("leaderStock", ""), item.get("leaderCode", ""),
                             item.get("leaderChange", 0), item.get("strength", "轮动"),
                             int(item.get("stockCount", 0)), idx + 1,
                             int(item.get("upCount", 0)), int(item.get("downCount", 0)),
                             item.get("mainNetFlow", 0), item.get("turnover", 0),
                             item.get("mainInflow", 0), item.get("mainOutflow", 0)),
                        )
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存概念板块实时快照失败: {e}")
            return False

    async def get_concept_board_snapshot(self, trade_date: date = None, limit: int = 500) -> list:
        if trade_date is None: trade_date = datetime.now().date()
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT * FROM hot_sectors WHERE trade_date = %s AND data_source = 'concept_board_realtime' "
                        "ORDER BY `rank` ASC LIMIT %s", (trade_date, limit))
                    rows = await cursor.fetchall()
            result = []
            for row in rows:
                result.append({
                    "sectorCode": str(row.get("concept_code", "")),
                    "sectorName": str(row.get("sector_name", "")),
                    "changePct": float(row.get("avg_change", 0)),
                    "fiveDayChange": 0, "upCount": int(row.get("up_count", 0)),
                    "downCount": int(row.get("down_count", 0)),
                    "stockCount": int(row.get("stock_count", 0)),
                    "leaderStock": str(row.get("leader_stock", "")),
                    "leaderCode": str(row.get("leader_code", "")),
                    "leaderChange": float(row.get("leader_change", 0)),
                    "turnover": float(row.get("turnover", 0)),
                    "mainNetFlow": float(row.get("net_money_flow", 0)),
                    "mainInflow": float(row.get("main_inflow", 0)),
                    "mainOutflow": float(row.get("main_outflow", 0)),
                    "strength": str(row.get("strength", "轮动")),
                    "limitUpCount": int(row.get("limit_up_count", 0)),
                    "tradeDate": str(row.get("trade_date", "")),
                    "rank": int(row.get("rank", 0)),
                })
            return result
        except Exception as e:
            logger.error(f"读取概念板块实时快照失败: {e}")
            return []

    # ══════════════════════════════════════════════════════════
    #  概念板块每日快照（含多日）
    # ══════════════════════════════════════════════════════════

    async def save_concept_board_daily(
        self, items: list, trade_date: date = None, *, source_total: Optional[int] = None,
    ) -> bool:
        from stock_ai_system.trading_utils import is_a_share_session

        trade_date = trade_date or datetime.now().date()
        if not items or not is_a_share_session(trade_date):
            return False
        if source_total is not None and len({item.get("sectorCode") for item in items}) != source_total:
            return False

        archive_items = []
        for item in items:
            quote = item.get("archive_quote") or {}
            if not item.get("sectorCode") or not item.get("sectorName"):
                return False
            if any(quote.get(field) is None for field in ("changePct", "boardIndex", "netMoneyFlow", "turnover")):
                return False
            if quote["boardIndex"] <= 0 or quote["turnover"] < 0:
                return False
            archive_items.append({**item, **quote})
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await conn.begin()
                    try:
                        for item in archive_items:
                            await cursor.execute(
                                """INSERT INTO concept_board_daily
                                   (trade_date, sector_code, sector_name, `rank`, change_pct,
                                    five_day_change, ten_day_change, board_index, up_count,
                                    down_count, limit_up_count, leader_stock, leader_code,
                                    leader_change, laggard_stock, laggard_code, laggard_change,
                                    net_money_flow, main_inflow, main_outflow,
                                    five_day_flow, ten_day_flow, turnover, stock_count)
                                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                                   ON DUPLICATE KEY UPDATE
                                   sector_name=VALUES(sector_name), `rank`=VALUES(`rank`), change_pct=VALUES(change_pct),
                                   five_day_change=VALUES(five_day_change), ten_day_change=VALUES(ten_day_change),
                                   board_index=VALUES(board_index), up_count=VALUES(up_count), down_count=VALUES(down_count),
                                   limit_up_count=VALUES(limit_up_count), leader_stock=VALUES(leader_stock),
                                   leader_code=VALUES(leader_code), leader_change=VALUES(leader_change),
                                   laggard_stock=VALUES(laggard_stock), laggard_code=VALUES(laggard_code),
                                   laggard_change=VALUES(laggard_change), net_money_flow=VALUES(net_money_flow),
                                   main_inflow=VALUES(main_inflow), main_outflow=VALUES(main_outflow),
                                   five_day_flow=VALUES(five_day_flow), ten_day_flow=VALUES(ten_day_flow),
                                   turnover=VALUES(turnover), stock_count=VALUES(stock_count)""",
                                (trade_date, item.get("sectorCode", ""), item.get("sectorName", ""),
                                 item.get("rank", 0), item.get("changePct", 0),
                                 item.get("fiveDayChange", 0), item.get("tenDayChange", 0),
                                 item.get("boardIndex", 0), item.get("upCount", 0),
                                 item.get("downCount", 0), item.get("limitUpCount", 0),
                                 item.get("leaderStock", ""), item.get("leaderCode", ""),
                                 item.get("leaderChange", 0), item.get("laggardStock", ""),
                                 item.get("laggardCode", ""), item.get("laggardChange", 0),
                                 item.get("netMoneyFlow", 0),
                                 item.get("mainInflow", 0), item.get("mainOutflow", 0),
                                 item.get("fiveDayFlow", 0), item.get("tenDayFlow", 0),
                                 item.get("turnover", 0), item.get("stockCount", 0)),
                            )
                        await conn.commit()
                    except BaseException:
                        await conn.rollback()
                        raise
            return True
        except Exception as e:
            logger.error(f"保存概念板块每日快照失败: {e}")
            return False

    async def get_concept_board_daily(self, trade_date: date = None, window: str = "今日", limit: int = 1000) -> list:
        if trade_date is None: trade_date = datetime.now().date()
        sort_field = {"今日": "change_pct", "5日": "five_day_change", "10日": "ten_day_change"}.get(window, "change_pct")
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        f"SELECT * FROM concept_board_daily WHERE trade_date = %s "
                        f"ORDER BY {sort_field} DESC LIMIT %s", (trade_date, limit))
                    rows = await cursor.fetchall()
            result = []
            for row in rows:
                result.append({
                    "sectorCode": str(row.get("sector_code", "")),
                    "sectorName": str(row.get("sector_name", "")),
                    "rank": int(row.get("rank", 0)),
                    "changePct": float(row.get("change_pct", 0)),
                    "fiveDayChange": float(row.get("five_day_change", 0)),
                    "tenDayChange": float(row.get("ten_day_change", 0)),
                    "boardIndex": float(row.get("board_index", 0)),
                    "upCount": int(row.get("up_count", 0)),
                    "downCount": int(row.get("down_count", 0)),
                    "limitUpCount": int(row.get("limit_up_count", 0)),
                    "leaderStock": str(row.get("leader_stock", "")),
                    "leaderCode": str(row.get("leader_code", "")),
                    "leaderChange": float(row.get("leader_change", 0)),
                    "laggardStock": str(row.get("laggard_stock", "")),
                    "laggardCode": str(row.get("laggard_code", "")),
                    "laggardChange": float(row.get("laggard_change", 0)),
                    "netMoneyFlow": float(row.get("net_money_flow", 0)),
                    "mainInflow": float(row.get("main_inflow", 0)),
                    "mainOutflow": float(row.get("main_outflow", 0)),
                    "fiveDayFlow": float(row.get("five_day_flow", 0)),
                    "tenDayFlow": float(row.get("ten_day_flow", 0)),
                    "turnover": float(row.get("turnover", 0)),
                    "stockCount": int(row.get("stock_count", 0)),
                    "tradeDate": str(row.get("trade_date", "")),
                })
            return result
        except Exception as e:
            logger.error(f"读取概念板块每日快照失败: {e}")
            return []

    @asynccontextmanager
    async def theme_constituent_collection_lock(self, *, scheduler_batch: bool = False):
        """Coordinate scheduled batches and individual upstream collections across workers."""
        suffix = ":theme-constituent-batch" if scheduler_batch else ":theme-constituents"
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cursor:
                released = False
                try:
                    await cursor.execute("SELECT GET_LOCK(CONCAT(DATABASE(), %s), 0)", (suffix,))
                    acquired = (await cursor.fetchone())[0] == 1
                    released = not acquired
                    yield acquired
                finally:
                    if not released:
                        try:
                            await cursor.execute("SELECT RELEASE_LOCK(CONCAT(DATABASE(), %s))", (suffix,))
                            released = (await cursor.fetchone())[0] == 1
                        finally:
                            if not released:
                                conn.close()

    async def save_theme_constituent_snapshot(self, snapshot: dict, captured_at: datetime) -> None:
        """Atomically publish the latest complete or capped sample for a board."""
        codes = [stock["stockCode"] for stock in snapshot["stocks"]]
        values = (
            snapshot["boardCode"], snapshot["partial"], snapshot["snapshotTradeDate"], captured_at,
            json.dumps(codes), json.dumps(snapshot, ensure_ascii=False, allow_nan=False),
        )
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cursor:
                await cursor.execute(
                    """
                    INSERT INTO theme_constituent_snapshots
                        (board_code, is_partial, trade_date, captured_at, stock_codes, payload)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                        stock_codes = IF(VALUES(captured_at) >= captured_at, VALUES(stock_codes), stock_codes),
                        payload = IF(VALUES(captured_at) >= captured_at, VALUES(payload), payload),
                        trade_date = IF(VALUES(captured_at) >= captured_at, VALUES(trade_date), trade_date),
                        captured_at = GREATEST(captured_at, VALUES(captured_at))
                    """,
                    values,
                )

    async def get_theme_constituent_snapshot(self, board_code: str, trade_date: str) -> Optional[dict]:
        """Prefer a complete snapshot on the requested day or the latest earlier sample."""
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cursor:
                await cursor.execute(
                    """
                    SELECT payload FROM theme_constituent_snapshots
                    WHERE board_code = %s AND trade_date BETWEEN DATE_SUB(%s, INTERVAL 14 DAY) AND %s
                    ORDER BY trade_date DESC, is_partial ASC
                    """,
                    (board_code, trade_date, trade_date),
                )
                for (payload,) in await cursor.fetchall():
                    try:
                        snapshot = json.loads(payload)
                    except (TypeError, ValueError):
                        continue
                    if isinstance(snapshot, dict) and snapshot.get("stocks"):
                        return snapshot
        return None

    async def get_theme_constituent_members(self, board_codes: list, trade_date: str) -> dict:
        if not board_codes:
            return {}
        placeholders = ",".join(["%s"] * len(board_codes))
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cursor:
                await cursor.execute(
                    f"""
                    SELECT board_code, stock_codes FROM theme_constituent_snapshots
                    WHERE trade_date = %s AND is_partial = 0 AND board_code IN ({placeholders})
                    """,
                    (trade_date, *board_codes),
                )
                rows = await cursor.fetchall()
        result = {}
        for board_code, raw_codes in rows:
            try:
                codes = json.loads(raw_codes)
            except (TypeError, ValueError):
                continue
            if isinstance(codes, list) and codes and all(isinstance(code, str) for code in codes):
                result[board_code] = codes
        return result

    async def get_theme_constituent_progress(
        self, trade_date: date, window_start: datetime, as_of: datetime,
    ) -> dict:
        """Return all archived board codes with their latest committed snapshot in the window."""
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cursor:
                await cursor.execute(
                    """
                    SELECT c.sector_code, MAX(s.captured_at)
                    FROM concept_board_daily AS c
                    LEFT JOIN theme_constituent_snapshots AS s
                        ON s.board_code = c.sector_code AND s.trade_date = %s
                        AND s.captured_at BETWEEN %s AND %s AND JSON_LENGTH(s.stock_codes) > 0
                    WHERE c.trade_date = (
                        SELECT MAX(trade_date) FROM concept_board_daily WHERE trade_date <= %s
                    )
                    GROUP BY c.sector_code
                    """,
                    (trade_date, window_start, as_of, trade_date),
                )
                return dict(await cursor.fetchall())

    async def get_concept_board_dates(self, limit: int = 60) -> list:
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT DISTINCT trade_date FROM concept_board_daily ORDER BY trade_date DESC LIMIT %s",
                        (limit,))
                    dates = [str(row['trade_date']) for row in await cursor.fetchall()]
            return dates
        except Exception as e:
            logger.error(f"获取概念板块日期列表失败: {e}")
            return []

    async def get_concept_board_trend(self, end_date: date, days: int) -> dict:
        """获取多日历史趋势，返回 dict: { date_str: [ {sectorName, netMoneyFlow, rank}, ... ] }"""
        try:
            # 1. 查出需要覆盖的日期
            dates = await self.get_concept_board_dates(limit=days + 10)
            target_dates = []
            for d in dates:
                if d <= str(end_date):
                    target_dates.append(d)
                if len(target_dates) == days:
                    break
            
            if not target_dates:
                return {}

            placeholders = ",".join(["%s"] * len(target_dates))
            
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        f"SELECT trade_date, sector_name, `rank`, net_money_flow FROM concept_board_daily WHERE trade_date IN ({placeholders})",
                        tuple(target_dates)
                    )
                    rows = await cursor.fetchall()
                    
                    result = {d: [] for d in target_dates}
                    found_dates = set()
                    
                    for row in rows:
                        d_str = str(row["trade_date"])
                        found_dates.add(d_str)
                        result[d_str].append({
                            "sectorName": str(row["sector_name"]),
                            "netMoneyFlow": float(row["net_money_flow"] or 0),
                            "rank": int(row["rank"] or 0)
                        })
                    
                    missing_dates = set(target_dates) - found_dates
                    if missing_dates:
                        placeholders2 = ",".join(["%s"] * len(missing_dates))
                        await cursor.execute(
                            f"SELECT trade_date, sector_name, `rank`, net_money_flow FROM hot_sectors WHERE trade_date IN ({placeholders2})",
                            tuple(missing_dates)
                        )
                        rows2 = await cursor.fetchall()
                        for row in rows2:
                            d_str = str(row["trade_date"])
                            result[d_str].append({
                                "sectorName": str(row["sector_name"]),
                                "netMoneyFlow": float(row["net_money_flow"] or 0),
                                "rank": int(row["rank"] or 0)
                            })
            
            return result
        except Exception as e:
            logger.error(f"批量读取板块趋势失败: {e}")
            return {}

    # ══════════════════════════════════════════════════════════
    #  板块领涨/领跌股明细
    # ══════════════════════════════════════════════════════════

    async def save_board_leader_stocks(self, board_code: str, leader_stocks: list,
                                       laggard_stocks: list, trade_date: date = None) -> bool:
        if trade_date is None: trade_date = datetime.now().date()
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "DELETE FROM board_leader_stocks WHERE trade_date = %s AND board_code = %s",
                        (trade_date, board_code))
                    for i, s in enumerate(leader_stocks or []):
                        await cursor.execute(
                            "INSERT INTO board_leader_stocks (trade_date, board_code, stock_code, stock_name, change_pct, stock_type, sort_order) "
                            "VALUES (%s,%s,%s,%s,%s,'leader',%s)",
                            (trade_date, board_code, s.get("code", ""), s.get("name", ""),
                             s.get("changePct", 0), i + 1))
                    for i, s in enumerate(laggard_stocks or []):
                        await cursor.execute(
                            "INSERT INTO board_leader_stocks (trade_date, board_code, stock_code, stock_name, change_pct, stock_type, sort_order) "
                            "VALUES (%s,%s,%s,%s,%s,'laggard',%s)",
                            (trade_date, board_code, s.get("code", ""), s.get("name", ""),
                             s.get("changePct", 0), i + 1))
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存板块领涨/领跌股失败 ({board_code}): {e}")
            return False

    async def save_board_leader_stocks_batch(self, data_map: dict, trade_date: date = None) -> bool:
        if trade_date is None: trade_date = datetime.now().date()
        if not data_map: return False
        try:
            rows = []
            for board_code, stocks in data_map.items():
                for i, s in enumerate(stocks.get("leaderStocks", []) or []):
                    rows.append((trade_date, board_code, s.get("code", ""), s.get("name", ""),
                                 s.get("changePct", 0), "leader", i + 1))
                for i, s in enumerate(stocks.get("laggardStocks", []) or []):
                    rows.append((trade_date, board_code, s.get("code", ""), s.get("name", ""),
                                 s.get("changePct", 0), "laggard", i + 1))
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute("DELETE FROM board_leader_stocks WHERE trade_date = %s", (trade_date,))
                    if rows:
                        await cursor.executemany(
                            "INSERT INTO board_leader_stocks (trade_date, board_code, stock_code, stock_name, change_pct, stock_type, sort_order) "
                            "VALUES (%s,%s,%s,%s,%s,%s,%s)", rows)
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"批量保存板块领涨/领跌股失败: {e}")
            return False

    async def get_board_leader_stocks(self, trade_date: date = None, board_code: str = None) -> dict:
        if trade_date is None: trade_date = datetime.now().date()
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    if board_code:
                        await cursor.execute(
                            "SELECT stock_code, stock_name, change_pct, stock_type, sort_order "
                            "FROM board_leader_stocks WHERE trade_date = %s AND board_code = %s "
                            "ORDER BY stock_type, sort_order", (trade_date, board_code))
                        rows = await cursor.fetchall()
                        result = {"leaderStocks": [], "laggardStocks": []}
                        for row in rows:
                            item = {"code": row["stock_code"], "name": row["stock_name"],
                                    "changePct": float(row["change_pct"]) if row["change_pct"] else 0}
                            if row["stock_type"] == "leader":
                                result["leaderStocks"].append(item)
                            else:
                                result["laggardStocks"].append(item)
                        return result
                    else:
                        await cursor.execute(
                            "SELECT board_code, stock_code, stock_name, change_pct, stock_type, sort_order "
                            "FROM board_leader_stocks WHERE trade_date = %s "
                            "ORDER BY board_code, stock_type, sort_order", (trade_date,))
                        rows = await cursor.fetchall()
                        result = {}
                        for row in rows:
                            bc = row["board_code"]
                            if bc not in result:
                                result[bc] = {"leaderStocks": [], "laggardStocks": []}
                            item = {"code": row["stock_code"], "name": row["stock_name"],
                                    "changePct": float(row["change_pct"]) if row["change_pct"] else 0}
                            if row["stock_type"] == "leader":
                                result[bc]["leaderStocks"].append(item)
                            else:
                                result[bc]["laggardStocks"].append(item)
                        return result
        except Exception as e:
            logger.error(f"读取板块领涨/领跌股失败: {e}")
            return {} if board_code else {}

    # ══════════════════════════════════════════════════════════
    #  概念板块资金分时流向
    # ══════════════════════════════════════════════════════════

    async def save_sector_fund_flow_snapshot(self, snapshot_time: str, data: list) -> bool:
        """保存概念板块资金流向快照（仅允许 A 股交易日、上海盘中实际时钟与严格合法 HH:MM 盘中时段写入）"""
        import json as _json
        import re as _re
        from stock_ai_system.trading_utils import is_a_share_session, shanghai_now
        try:
            now_dt = shanghai_now()
            if not is_a_share_session(now_dt.date()):
                logger.info(f"[守卫] 非交易日 ({now_dt.date()}) 跳过写入板块分时资金快照")
                return False

            def _in_write_window(hm: str) -> bool:
                return bool(
                    _re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", hm)
                    and (("09:30" <= hm <= "11:30") or ("13:00" <= hm <= "15:01"))
                )

            now_hm = now_dt.strftime("%H:%M")
            if not _in_write_window(now_hm):
                logger.info(f"[守卫] 当前上海时钟非盘中时段 ({now_hm}) 跳过写入板块分时资金快照")
                return False

            snap_hm = snapshot_time if isinstance(snapshot_time, str) else ""
            if not _in_write_window(snap_hm):
                logger.info(f"[守卫] 非法或非盘中快照时间 ({snapshot_time}) 跳过写入板块分时资金快照")
                return False

            today_str = now_dt.strftime("%Y-%m-%d")
            data_json = _json.dumps(data, ensure_ascii=False)
            
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        """
                        INSERT INTO sector_fund_flow_timeseries 
                        (trade_date, snapshot_time, data_json)
                        VALUES (%s, %s, %s)
                        ON DUPLICATE KEY UPDATE 
                        data_json = VALUES(data_json)
                        """,
                        (today_str, snap_hm, data_json)
                    )
            return True
        except Exception as e:
            logger.error(f"保存概念板块资金快照失败: {e}")
            return False

    async def get_latest_sector_fund_flow_date(self, before_date: str = None) -> Optional[str]:
        """获取严格早于 before_date（或全部）的最近有效交易日且含盘中有效帧的板块分时日期"""
        from stock_ai_system.trading_utils import is_a_share_session
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    if before_date:
                        await cursor.execute(
                            """
                            SELECT DISTINCT trade_date
                            FROM sector_fund_flow_timeseries
                            WHERE trade_date < %s
                              AND snapshot_time REGEXP '^([01][0-9]|2[0-3]):[0-5][0-9]$'
                              AND (
                                (snapshot_time >= '09:30' AND snapshot_time <= '11:30')
                                OR (snapshot_time >= '13:00' AND snapshot_time <= '15:00')
                              )
                            ORDER BY trade_date DESC
                            LIMIT 15
                            """,
                            (before_date,),
                        )
                    else:
                        await cursor.execute(
                            """
                            SELECT DISTINCT trade_date
                            FROM sector_fund_flow_timeseries
                            WHERE snapshot_time REGEXP '^([01][0-9]|2[0-3]):[0-5][0-9]$'
                              AND (
                                (snapshot_time >= '09:30' AND snapshot_time <= '11:30')
                                OR (snapshot_time >= '13:00' AND snapshot_time <= '15:00')
                              )
                            ORDER BY trade_date DESC
                            LIMIT 15
                            """
                        )
                    rows = await cursor.fetchall()
            for r in rows or []:
                d = r[0]
                d_obj = d if isinstance(d, date) else datetime.strptime(str(d)[:10], "%Y-%m-%d").date()
                if is_a_share_session(d_obj):
                    return d_obj.strftime("%Y-%m-%d")
            return None
        except Exception as e:
            logger.warning(f"查询最近板块分时有效交易日失败: {e}")
            return None

    async def get_sector_fund_flow_timeseries(self, date_str: str) -> list:
        """获取某日的概念板块资金分时流向快照序列 (使用线程池隔离 pymysql，避免 asyncmy 大数据包 BufferError)"""
        import asyncio
        import json as _json
        import pymysql

        def _fetch_sync(date_param: str) -> list:
            conn = pymysql.connect(
                host=self.config['host'],
                port=self.config['port'],
                user=self.config['user'],
                password=self.config['password'],
                database=self.config['database'],
                charset='utf8mb4',
                cursorclass=pymysql.cursors.DictCursor,
                connect_timeout=5,
                read_timeout=15,
            )
            try:
                with conn.cursor() as cursor:
                    cursor.execute(
                        """
                        SELECT snapshot_time, data_json
                        FROM sector_fund_flow_timeseries
                        WHERE trade_date = %s
                        ORDER BY snapshot_time ASC
                        """,
                        (date_param,)
                    )
                    rows = cursor.fetchall()

                result = []
                for row in rows:
                    try:
                        data = _json.loads(row['data_json'])
                        result.append({
                            "time": row['snapshot_time'],
                            "data": data
                        })
                    except Exception:
                        pass
                return result
            finally:
                conn.close()

        inflight = getattr(self, "_sector_timeseries_reads", None)
        if inflight is None:
            inflight = self._sector_timeseries_reads = {}
        pending = inflight.get(date_str)
        if pending is None:
            if len(inflight) >= 2:
                return []
            pending = asyncio.get_running_loop().run_in_executor(None, _fetch_sync, date_str)
            inflight[date_str] = pending

            def release(completed):
                inflight.pop(date_str, None)
                if not completed.cancelled() and completed.exception() is not None:
                    logger.warning("读取概念板块资金快照失败: %s", type(completed.exception()).__name__)

            pending.add_done_callback(release)
        try:
            return await asyncio.wait_for(asyncio.shield(pending), timeout=10)
        except Exception:
            return []

    # ══════════════════════════════════════════════════════════
    #  板块分钟分时缓存
    # ══════════════════════════════════════════════════════════

    async def save_board_intraday_cache(
        self,
        trade_date: date,
        board_code: str,
        sector_name: str,
        data_type: str,
        bars: list,
    ) -> bool:
        import json as _json
        if not board_code or not bars:
            return False
        try:
            payload = _json.dumps(bars, ensure_ascii=False, default=str)
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        """INSERT INTO board_intraday_cache
                           (trade_date, board_code, sector_name, data_type, data_json)
                           VALUES (%s, %s, %s, %s, %s)
                           ON DUPLICATE KEY UPDATE
                             sector_name=VALUES(sector_name),
                             data_json=VALUES(data_json),
                             updated_at=CURRENT_TIMESTAMP""",
                        (trade_date, board_code, sector_name, data_type, payload),
                    )
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存板块分时缓存失败 ({board_code}/{data_type}): {e}")
            return False

    async def get_board_intraday_cache(
        self, trade_date: date, board_code: str, data_type: str
    ) -> list:
        import json as _json
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """SELECT data_json FROM board_intraday_cache
                           WHERE trade_date=%s AND board_code=%s AND data_type=%s""",
                        (trade_date, board_code, data_type),
                    )
                    row = await cursor.fetchone()
            if not row or not row.get("data_json"):
                return []
            raw = row["data_json"]
            if isinstance(raw, str):
                return _json.loads(raw)
            return list(raw) if raw else []
        except Exception as e:
            logger.error(f"读取板块分时缓存失败 ({board_code}/{data_type}): {e}")
            return []

    async def get_board_intraday_cached_dates(self, limit: int = 60) -> list:
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """SELECT DISTINCT trade_date FROM board_intraday_cache
                           ORDER BY trade_date DESC LIMIT %s""",
                        (limit,),
                    )
                    return [str(r["trade_date"]) for r in await cursor.fetchall()]
        except Exception as e:
            logger.error(f"获取板块分时缓存日期失败: {e}")
            return []

    async def get_stock_concept_map(self, code: str = None) -> dict:
        try:
            today = date.today()
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    if code:
                        await cursor.execute(
                            "SELECT concept_name FROM stock_concept_map WHERE code = %s AND update_date = %s",
                            (code, today))
                        return {str(row['concept_name']) for row in await cursor.fetchall() if row['concept_name']}
                    else:
                        await cursor.execute(
                            "SELECT code, concept_name FROM stock_concept_map WHERE update_date = %s ORDER BY code",
                            (today,))
                        result = {}
                        for row in await cursor.fetchall():
                            sc, cn = str(row['code']) if row.get('code') else "", str(row['concept_name']) if row.get('concept_name') else ""
                            if sc and cn: result.setdefault(sc, []).append(cn)
                        return result
        except Exception as e:
            logger.error(f"读取概念映射错误: {e}")
            return {} if code else {}

    # ══════════════════════════════════════════════════════════
    #  题材趋势缓存
    # ══════════════════════════════════════════════════════════

    async def save_theme_trend_cache(self, trade_date: date, period: int,
                                     data_type: str, data: list, total_count: int) -> bool:
        """保存题材趋势计算结果缓存"""
        import json as _json
        try:
            data_json = _json.dumps(data, ensure_ascii=False, default=str)
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        """INSERT INTO theme_trend_cache
                           (trade_date, period, data_type, data_json, total_count)
                           VALUES (%s,%s,%s,%s,%s) AS new
                           ON DUPLICATE KEY UPDATE
                           data_json=new.data_json, total_count=new.total_count""",
                        (trade_date, period, data_type, data_json, total_count))
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存题材趋势缓存失败 ({data_type}, {trade_date}): {e}")
            return False

    async def get_theme_trend_cache(self, trade_date: date, period: int,
                                    data_type: str) -> list:
        """读取题材趋势缓存"""
        import json as _json
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT data_json, total_count FROM theme_trend_cache "
                        "WHERE trade_date = %s AND period = %s AND data_type = %s",
                        (trade_date, period, data_type))
                    row = await cursor.fetchone()
            if row:
                data = _json.loads(row["data_json"])
                return data
            return []
        except Exception as e:
            logger.error(f"读取题材趋势缓存失败 ({data_type}, {trade_date}): {e}")
            return []

    async def get_latest_theme_trend_cache(self, period: int, data_type: str) -> Optional[dict]:
        """读取最近一个有缓存的交易日题材趋势数据（旁路兜底用）"""
        import json as _json
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT trade_date, data_json, total_count FROM theme_trend_cache "
                        "WHERE period = %s AND data_type = %s "
                        "ORDER BY trade_date DESC LIMIT 1",
                        (period, data_type),
                    )
                    row = await cursor.fetchone()
            if row:
                td = row.get("trade_date")
                td_str = td.strftime("%Y-%m-%d") if hasattr(td, "strftime") else str(td or "")[:10]
                return {
                    "tradeDate": td_str,
                    "data": _json.loads(row["data_json"]),
                    "total": int(row.get("total_count") or 0),
                }
            return None
        except Exception as e:
            logger.error(f"读取最近题材趋势缓存失败 ({data_type}, period={period}): {e}")
            return None

    # ══════════════════════════════════════════════════════════
    #  题材搜索结果缓存
    # ══════════════════════════════════════════════════════════

    async def save_theme_search_cache(self, keyword: str, trade_date: date,
                                      items: list, total_count: int) -> bool:
        """保存题材搜索结果缓存"""
        import json as _json
        try:
            data_json = _json.dumps(items, ensure_ascii=False, default=str)
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        """INSERT INTO theme_search_cache
                           (keyword, trade_date, result_json, total_count)
                           VALUES (%s,%s,%s,%s) AS new
                           ON DUPLICATE KEY UPDATE
                           result_json=new.result_json, total_count=new.total_count""",
                        (keyword, trade_date, data_json, total_count))
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存题材搜索缓存失败 ({keyword}): {e}")
            return False

    async def get_theme_search_cache(self, keyword: str, trade_date: date) -> list:
        """读取题材搜索结果缓存"""
        import json as _json
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT result_json FROM theme_search_cache "
                        "WHERE keyword = %s AND trade_date = %s",
                        (keyword, trade_date))
                    row = await cursor.fetchone()
            if row:
                return _json.loads(row["result_json"])
            return []
        except Exception as e:
            logger.error(f"读取题材搜索缓存失败 ({keyword}): {e}")
            return []

    # ══════════════════════════════════════════════════════════
    #  封板资金数据缓存
    # ══════════════════════════════════════════════════════════

    async def save_news_limit_stocks_cache(self, trade_date, groups_data: dict) -> bool:
        """保存封板资金缓存数据"""
        import json as _json
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        """INSERT INTO news_limit_stocks_cache (trade_date, groups_data)
                           VALUES (%s, %s)
                           ON DUPLICATE KEY UPDATE groups_data = VALUES(groups_data)""",
                        (trade_date, _json.dumps(groups_data, ensure_ascii=False))
                    )
                await conn.commit()
            return True
        except Exception as e:
            return False

    async def get_news_limit_stocks_cache(self, trade_date) -> dict:
        """获取封板资金缓存数据"""
        import json as _json
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT groups_data FROM news_limit_stocks_cache WHERE trade_date = %s",
                        (trade_date,)
                    )
                    row = await cursor.fetchone()
                    if row and row['groups_data']:
                        if isinstance(row['groups_data'], str):
                            return _json.loads(row['groups_data'])
                        return row['groups_data']
                    return None
        except Exception as e:
            return None

    # ══════════════════════════════════════════════════════════
    #  市场总涨幅缓存
    # ══════════════════════════════════════════════════════════

    async def save_market_increase_cache(self, trade_date: str, period_days: int, sub_tab: str, data: dict) -> bool:
        """保存市场总涨幅缓存数据"""
        import json as _json
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        """INSERT INTO market_increase_cache (trade_date, period_days, sub_tab, data_json)
                           VALUES (%s, %s, %s, %s) AS new
                           ON DUPLICATE KEY UPDATE data_json = new.data_json""",
                        (trade_date, period_days, sub_tab, _json.dumps(data, ensure_ascii=False))
                    )
                await conn.commit()
            return True
        except Exception as e:
            return False

    async def get_market_increase_cache(self, trade_date: str, period_days: int, sub_tab: str):
        """读取市场总涨幅缓存数据"""
        import json as _json
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """SELECT data_json FROM market_increase_cache 
                           WHERE trade_date = %s AND period_days = %s AND sub_tab = %s""",
                        (trade_date, period_days, sub_tab)
                    )
                    row = await cursor.fetchone()
            if row and row["data_json"]:
                if isinstance(row["data_json"], str):
                    return _json.loads(row["data_json"])
                return row["data_json"]
            return None
        except Exception as e:
            return None

    # ══════════════════════════════════════════════════════════
    #  严重异动监控缓存
    # ══════════════════════════════════════════════════════════

    async def save_anomaly_cache(self, trade_date: str, tab_type: str, data: dict) -> bool:
        """保存严重异动监控缓存数据"""
        import json as _json
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        """INSERT INTO anomaly_monitor_cache (trade_date, tab_type, data_json)
                           VALUES (%s, %s, %s) AS new
                           ON DUPLICATE KEY UPDATE data_json = new.data_json""",
                        (trade_date, tab_type, _json.dumps(data, ensure_ascii=False))
                    )
                await conn.commit()
            return True
        except Exception as e:
            return False

    async def get_anomaly_cache(self, trade_date: str, tab_type: str):
        """读取严重异动监控缓存数据"""
        import json as _json
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """SELECT data_json FROM anomaly_monitor_cache 
                           WHERE trade_date = %s AND tab_type = %s""",
                        (trade_date, tab_type)
                    )
                    row = await cursor.fetchone()
            if row and row["data_json"]:
                if isinstance(row["data_json"], str):
                    return _json.loads(row["data_json"])
                return row["data_json"]
            return None
        except Exception as e:
            return None

    async def get_latest_anomaly_cache(self, tab_type: str):
        """读取最近可用交易日的严重异动监控缓存数据（容灾回退）"""
        import json as _json
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """SELECT data_json FROM anomaly_monitor_cache 
                           WHERE tab_type = %s 
                           ORDER BY trade_date DESC LIMIT 1""",
                        (tab_type,)
                    )
                    row = await cursor.fetchone()
            if row and row["data_json"]:
                if isinstance(row["data_json"], str):
                    return _json.loads(row["data_json"])
                return row["data_json"]
            return None
        except Exception as e:
            logger.error(f"get_latest_anomaly_cache 失败: {e}")
            return None

    async def get_anomaly_history_page(
        self, tab_type: str, *, rise_only: bool = False, include_bse: bool = True,
        trade_date: str | None = None, page_size: int = 0, offset: int = 0,
    ) -> dict | None:
        """Read metadata and one page from the same committed anomaly snapshot."""
        import json

        async with self.pool.acquire() as conn:
            async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                await cursor.execute(
                    """WITH latest AS (
                           SELECT CAST(data_json AS JSON) AS data_json FROM anomaly_monitor_cache
                           WHERE tab_type = %s ORDER BY trade_date DESC LIMIT 1
                       ), matches AS (
                           SELECT entry.position
                           FROM latest JOIN JSON_TABLE(latest.data_json, '$.records[*]' COLUMNS (
                               position FOR ORDINALITY,
                               trade_day DATE PATH '$.tradeDate',
                               is_positive TINYINT PATH '$.isPositive',
                               is_bse TINYINT PATH '$.isBse'
                           )) AS entry ON TRUE
                           WHERE (%s = FALSE OR entry.is_positive = 1)
                             AND (%s = TRUE OR entry.is_bse = 0)
                             AND (%s IS NULL OR entry.trade_day = %s)
                       ), page_rows AS (
                           SELECT position FROM matches ORDER BY position LIMIT %s OFFSET %s
                       )
                       SELECT latest.data_json->>'$.source' AS source,
                              latest.data_json->>'$.tradeDate' AS tradeDate,
                              latest.data_json->>'$.updateTime' AS updateTime,
                              JSON_LENGTH(latest.data_json, '$.records') AS archiveTotal,
                              CAST(latest.data_json->>'$.total' AS UNSIGNED) AS declaredTotal,
                              (SELECT COUNT(*) FROM matches) AS total,
                              JSON_EXTRACT(latest.data_json, CONCAT('$.records[', page_rows.position - 1, ']')) AS record_json
                       FROM latest LEFT JOIN page_rows ON TRUE ORDER BY page_rows.position""",
                    (tab_type, rise_only, include_bse, trade_date, trade_date, page_size, offset),
                )
                rows = await cursor.fetchall()

        if not rows:
            return None
        first = rows[0]
        if first["archiveTotal"] is None or first["archiveTotal"] != first["declaredTotal"]:
            return None
        records = []
        for row in rows:
            record = row["record_json"]
            if record is not None:
                records.append(json.loads(record) if isinstance(record, (str, bytes)) else record)
        return {
            "source": first["source"], "tradeDate": first["tradeDate"], "updateTime": first["updateTime"],
            "archiveTotal": first["archiveTotal"], "total": first["total"], "list": records,
        }

    async def save_hot_money_stat_cache(self, trade_date: str, period_days: int, yyb_code: str, data_type: str, data: dict) -> bool:
        """保存游资统计页面的缓存数据"""
        import json as _json
        try:
            json_str = _json.dumps(data, ensure_ascii=False)
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        """INSERT INTO hot_money_stat_cache (trade_date, period_days, yyb_code, data_type, data_json)
                           VALUES (%s, %s, %s, %s, %s)
                           ON DUPLICATE KEY UPDATE data_json = VALUES(data_json)""",
                        (trade_date, period_days, yyb_code, data_type, json_str)
                    )
                await conn.commit()
            return True
        except Exception as e:
            return False

    async def get_hot_money_stat_cache(self, trade_date: str, period_days: int, yyb_code: str, data_type: str):
        """读取游资统计页面的缓存数据"""
        import json as _json
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """SELECT data_json FROM hot_money_stat_cache
                           WHERE trade_date = %s AND period_days = %s AND yyb_code = %s AND data_type = %s""",
                        (trade_date, period_days, yyb_code, data_type)
                    )
                    row = await cursor.fetchone()
            if row and row["data_json"]:
                if isinstance(row["data_json"], str):
                    return _json.loads(row["data_json"])
                return row["data_json"]
            return None
        except Exception as e:
            return None

    # ══════════════════════════════════════════════════════════
    #  用户系统
    # ══════════════════════════════════════════════════════════

    async def create_user(self, username: str, password_hash: str,
                          phone: str = "", email: str = "",
                          nickname: str = "", avatar: str = "", role: str = "user",
                          terms_version: Optional[str] = None, *, phone_verified: bool = False) -> Optional[int]:
        """创建用户，返回新用户 ID（自动分配随机 8 位推荐码）"""
        normalized_email = email.strip().lower() if email and email.strip() else None
        for attempt in range(5):
            referral_code = self._generate_referral_code()
            try:
                async with self.pool.acquire() as conn:
                    async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                        await cursor.execute(
                            """INSERT INTO users (username, phone, phone_verified_at, email, password_hash, nickname,
                                                  avatar, role, referral_code, terms_version, terms_accepted_at)
                               VALUES (%s, %s, IF(%s, UTC_TIMESTAMP(), NULL), %s, %s, %s, %s, %s, %s, %s,
                                       IF(%s IS NULL, NULL, UTC_TIMESTAMP()))""",
                            (username, phone or None, bool(phone and phone_verified), normalized_email,
                             password_hash, nickname, avatar, role, referral_code, terms_version, terms_version),
                        )
                        user_id = cursor.lastrowid
                    await conn.commit()
                return user_id
            except Exception as e:
                err_msg = str(e)
                if "uk_referral_code" in err_msg and attempt < 4:
                    continue
                logger.error("创建用户失败 type=%s", type(e).__name__)
                return None
        return None

    # ── 验证码相关 ──────────────────────────────────────────

    @asynccontextmanager
    async def _sms_phone_transaction(self, phone: str):
        """按手机号串行化配额和核销；短信网关在事务外调用。"""
        async with self.pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """INSERT INTO auth_sms_phone_state (phone) VALUES (%s)
                           ON DUPLICATE KEY UPDATE phone = phone""",
                        (phone,),
                    )
                    yield cursor
                await conn.commit()
            except BaseException:
                await conn.rollback()
                raise

    async def reserve_sms_challenge(
        self, phone: str, purpose: str, recipient: str, digest: str,
    ) -> tuple[str, Optional[int]]:
        try:
            async with self._sms_phone_transaction(phone) as cursor:
                await cursor.execute(
                    """SELECT COUNT(*) AS total,
                           COUNT(CASE WHEN created_at > UTC_TIMESTAMP() - INTERVAL 1 MINUTE THEN 1 END) AS recent
                       FROM auth_sms_challenges
                       WHERE phone = %s AND created_at > UTC_TIMESTAMP() - INTERVAL 1 DAY""",
                    (phone,),
                )
                counts = await cursor.fetchone()
                if counts["recent"]:
                    return "cooldown", None
                if counts["total"] >= 10:
                    return "quota", None
                await cursor.execute(
                    """INSERT INTO auth_sms_challenges
                           (phone, purpose, recipient, code_digest, created_at, expires_at)
                       VALUES (%s, %s, %s, %s, UTC_TIMESTAMP(), UTC_TIMESTAMP() + INTERVAL 5 MINUTE)""",
                    (phone, purpose, recipient, digest),
                )
                return "ok", cursor.lastrowid
        except Exception as exc:
            logger.error("短信配额或验证码存储失败 type=%s", type(exc).__name__)
            return "unavailable", None

    async def finish_sms_challenge(self, challenge_id: int, delivered: bool) -> bool:
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        "UPDATE auth_sms_challenges SET state = %s WHERE id = %s AND state = 'pending'",
                        ("sent" if delivered else "failed", challenge_id),
                    )
                    return cursor.rowcount == 1
        except Exception as exc:
            logger.error("短信发送状态写入失败 type=%s", type(exc).__name__)
            return False

    async def get_and_use_sms_code(self, phone: str, purpose: str, recipient: str, digest: str) -> str:
        try:
            async with self._sms_phone_transaction(phone) as cursor:
                await cursor.execute(
                    """SELECT IF(failure_until > UTC_TIMESTAMP(), failures, 0) AS failures
                       FROM auth_sms_phone_state WHERE phone = %s""",
                    (phone,),
                )
                failures = (await cursor.fetchone())["failures"]
                if failures >= 5:
                    return "locked"
                await cursor.execute(
                    """SELECT id FROM auth_sms_challenges
                       WHERE phone = %s AND purpose = %s AND recipient = %s
                         AND state IN ('sent', 'used') AND expires_at > UTC_TIMESTAMP()
                       ORDER BY id DESC LIMIT 1""",
                    (phone, purpose, recipient),
                )
                challenge = await cursor.fetchone()
                if challenge:
                    await cursor.execute(
                        """UPDATE auth_sms_challenges SET state = 'used'
                           WHERE id = %s AND state = 'sent' AND code_digest = %s
                             AND expires_at > UTC_TIMESTAMP()""",
                        (challenge["id"], digest),
                    )
                    if cursor.rowcount == 1:
                        await cursor.execute(
                            "UPDATE auth_sms_phone_state SET failures = 0, failure_until = NULL WHERE phone = %s",
                            (phone,),
                        )
                        return "ok"
                await cursor.execute(
                    """UPDATE auth_sms_phone_state
                       SET failures = %s, failure_until = UTC_TIMESTAMP() + INTERVAL 15 MINUTE
                       WHERE phone = %s""",
                    (failures + 1, phone),
                )
                return "locked" if failures + 1 >= 5 else "invalid"
        except Exception as exc:
            logger.error("短信核销失败 type=%s", type(exc).__name__)
            return "unavailable"

    async def get_user_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        """根据用户名查询用户"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT * FROM users WHERE username = %s", (username,)
                    )
                    row = await cursor.fetchone()
            return dict(row) if row else None
        except Exception as e:
            logger.error("查询用户失败  type=%s", type(e).__name__)
            return None

    async def get_user_by_phone(self, phone: str) -> Optional[Dict[str, Any]]:
        """根据手机号查询用户"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT * FROM users WHERE phone = %s", (phone,)
                    )
                    row = await cursor.fetchone()
            return dict(row) if row else None
        except Exception as e:
            logger.error("查询用户失败  type=%s", type(e).__name__)
            return None

    async def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        """根据邮箱查询用户（大小写不敏感）"""
        if not email or not str(email).strip():
            return None
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT * FROM users WHERE email = %s LIMIT 1", (email.strip().lower(),)
                    )
                    row = await cursor.fetchone()
            return dict(row) if row else None
        except Exception as e:
            logger.error("查询用户失败  type=%s", type(e).__name__)
            return None

    async def get_user_by_login(self, login: str) -> Optional[Dict[str, Any]]:
        """根据用户名/手机号/邮箱查询用户（登录用）"""
        if not login or not str(login).strip():
            return None
        clean_login = str(login).strip()
        email_login = clean_login.lower() if "@" in clean_login else clean_login
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """SELECT * FROM users
                           WHERE username = %s OR phone = %s OR email = %s
                           LIMIT 1""",
                        (clean_login, clean_login, email_login),
                    )
                    row = await cursor.fetchone()
            return dict(row) if row else None
        except Exception as e:
            logger.error("登录查询用户失败  type=%s", type(e).__name__)
            return None

    async def update_user(self, username: str, updates: Dict[str, Any]) -> bool:
        """更新用户信息"""
        if not updates:
            return False
        if "phone" in updates and "phone_verified_at" not in updates:
            updates = {**updates, "phone_verified_at": None}
        try:
            set_clause = ", ".join(f"{k} = %s" for k in updates)
            values = list(updates.values()) + [username]
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        f"UPDATE users SET {set_clause} WHERE username = %s",
                        values,
                    )
                await conn.commit()
            return True
        except Exception as e:
            logger.error("更新用户失败  type=%s", type(e).__name__)
            return False

    async def save_user_avatar(
        self,
        user_id: int,
        username: str,
        avatar_key: str,
        content_type: str,
        image_data: bytes,
        avatar_url: str,
    ) -> bool:
        """在单事务内原子持久化头像二进制至 user_avatars 并同步更新 users.avatar"""
        try:
            async with self.pool.acquire() as conn:
                await conn.begin()
                try:
                    async with conn.cursor() as cursor:
                        await cursor.execute(
                            """
                            INSERT INTO user_avatars (user_id, avatar_key, content_type, image_data)
                            VALUES (%s, %s, %s, %s)
                            ON DUPLICATE KEY UPDATE
                                avatar_key = VALUES(avatar_key),
                                content_type = VALUES(content_type),
                                image_data = VALUES(image_data)
                            """,
                            (int(user_id), avatar_key, content_type, image_data),
                        )
                        await cursor.execute(
                            "UPDATE users SET avatar = %s WHERE id = %s AND username = %s",
                            (avatar_url, int(user_id), username),
                        )
                    await conn.commit()
                    return True
                except Exception:
                    await conn.rollback()
                    raise
        except Exception as e:
            logger.error("持久化用户头像失败 type=%s", type(e).__name__)
            return False

    async def get_user_avatar_by_key(self, avatar_key: str) -> Optional[Dict[str, Any]]:
        """按 avatar_key 从数据库读取头像二进制与 MIME 类型"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT content_type, image_data FROM user_avatars WHERE avatar_key = %s LIMIT 1",
                        (avatar_key,),
                    )
                    row = await cursor.fetchone()
            if not row or not row.get("image_data"):
                return None
            return {
                "content_type": str(row.get("content_type") or "image/png"),
                "image_data": bytes(row["image_data"]),
            }
        except Exception as e:
            logger.error("读取用户头像失败 type=%s", type(e).__name__)
            return None

    async def get_user_preferences(self, user_id: int) -> Optional[Dict[str, Any]]:
        """获取指定用户的持久化偏好配置（无记录返回 None）"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT preferences_json FROM user_preferences WHERE user_id = %s",
                        (int(user_id),),
                    )
                    row = await cursor.fetchone()
            if not row:
                return None
            raw = row.get("preferences_json")
            if isinstance(raw, dict):
                return raw
            if isinstance(raw, (bytes, bytearray)):
                raw = raw.decode("utf-8", errors="ignore")
            if isinstance(raw, str) and raw.strip():
                parsed = json.loads(raw)
                return parsed if isinstance(parsed, dict) else {}
            return {}
        except Exception as e:
            logger.error("查询用户偏好失败 user_id=%s type=%s", user_id, type(e).__name__)
            return None

    async def upsert_user_preferences(self, user_id: int, preferences: Dict[str, Any]) -> bool:
        """写入或更新指定用户的持久化偏好配置"""
        try:
            payload = json.dumps(preferences or {}, ensure_ascii=False)
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        """INSERT INTO user_preferences (user_id, preferences_json)
                           VALUES (%s, %s)
                           ON DUPLICATE KEY UPDATE preferences_json = VALUES(preferences_json)""",
                        (int(user_id), payload),
                    )
                await conn.commit()
            return True
        except Exception as e:
            logger.error("保存用户偏好失败 user_id=%s type=%s", user_id, type(e).__name__)
            return False

    # ── VIP 会员卡密操作 ──────────────────────────────────────────

    async def create_cdk(self, code: str, vip_level: int, duration_days: int) -> bool:
        """生成一个新的卡密"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        "INSERT INTO vip_cdks (cdk_code, vip_level, duration_days) VALUES (%s, %s, %s)",
                        (code, vip_level, duration_days)
                    )
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"生成卡密失败: {e}")
            return False

    async def get_cdk_by_code(self, code: str) -> Optional[Dict[str, Any]]:
        """获取卡密信息"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute("SELECT * FROM vip_cdks WHERE cdk_code = %s LIMIT 1", (code,))
                    row = await cursor.fetchone()
            return dict(row) if row else None
        except Exception as e:
            logger.error(f"获取卡密失败: {e}")
            return None

    async def get_user_cdk_redemptions(self, user_id: int, limit: int = 20) -> list:
        """按登录用户隔离查询其卡密核销记录（按时间倒序）"""
        try:
            safe_limit = max(1, min(100, int(limit)))
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """SELECT cdk_code, vip_level, duration_days, used_at
                           FROM vip_cdks
                           WHERE used_by = %s AND is_used = 1
                           ORDER BY used_at DESC
                           LIMIT %s""",
                        (int(user_id), safe_limit),
                    )
                    rows = await cursor.fetchall() or []
            return [dict(r) for r in rows]
        except Exception as e:
            logger.error(f"查询用户卡密兑换记录失败: {e}")
            return []

    async def get_user_ai_daily_used(self, user_id: int, quota_date: str, scope: str = "global") -> int:
        """查询指定用户当日 AI 调用已用次数"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        """SELECT used_count
                           FROM ai_user_daily_quota
                           WHERE user_id = %s AND quota_date = %s AND scope = %s
                           LIMIT 1""",
                        (int(user_id), str(quota_date), str(scope)),
                    )
                    row = await cursor.fetchone()
            return int(row[0] or 0) if row else 0
        except Exception as e:
            logger.warning(f"查询用户当日 AI 配额用量失败: {e}")
            return 0

    async def redeem_cdk_transaction(self, user_id: int, username: str, cdk: Dict[str, Any], current_expire_str: Optional[str]) -> Dict[str, Any]:
        """开启事务：行锁校验防降级、原子标记卡密已使用并更新用户VIP等级与到期时间"""
        try:
            async with self.pool.acquire() as conn:
                await conn.begin()
                try:
                    async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                        # 1. 锁定用户行，防止并发覆盖与误降级
                        await cursor.execute(
                            "SELECT vip_level, vip_expire_at, paid_vip_expire_at FROM users WHERE id = %s FOR UPDATE",
                            (user_id,),
                        )
                        user_row = await cursor.fetchone()
                        if not user_row:
                            await conn.rollback()
                            return {"success": False, "reason": "user_not_found"}

                        now = datetime.utcnow()
                        curr_level = int(user_row.get("vip_level") or 0)
                        curr_expire = self._parse_utc_dt(user_row.get("vip_expire_at"))
                        paid_expire = self._parse_utc_dt(user_row.get("paid_vip_expire_at"))

                        cdk_level = int(cdk["vip_level"])
                        cdk_days = int(cdk["duration_days"])

                        is_active_higher = curr_level > cdk_level and (
                            curr_expire is None or curr_expire > now
                        )
                        if is_active_higher:
                            await conn.rollback()
                            return {
                                "success": False,
                                "reason": "downgrade",
                                "current_level": curr_level,
                            }

                        # 2. 尝试原子锁定并更新 CDK 状态
                        await cursor.execute(
                            "UPDATE vip_cdks SET is_used = 1, used_by = %s, used_at = UTC_TIMESTAMP() WHERE id = %s AND is_used = 0",
                            (user_id, cdk["id"])
                        )
                        if cursor.rowcount == 0:
                            await conn.rollback()
                            return {"success": False, "reason": "used"}

                        # 3. 计算新过期时间（统一 UTC）：同级且未过期则顺延叠加；升级或已过期则从当前起算
                        if curr_level == cdk_level and curr_expire is not None and curr_expire > now:
                            new_expire = curr_expire + timedelta(days=cdk_days)
                        elif curr_level == cdk_level and curr_level > 0 and curr_expire is None:
                            new_expire = None
                        else:
                            new_expire = now + timedelta(days=cdk_days)

                        if new_expire is None:
                            new_paid_expire = None
                        else:
                            base_paid = (
                                paid_expire
                                if (curr_level == cdk_level and paid_expire is not None and paid_expire > now)
                                else now
                            )
                            new_paid_expire = base_paid + timedelta(days=cdk_days)

                        # 4. 更新用户表（同时写入付费基线到期时间）
                        expire_param = new_expire.strftime("%Y-%m-%d %H:%M:%S") if new_expire is not None else None
                        paid_param = new_paid_expire.strftime("%Y-%m-%d %H:%M:%S") if new_paid_expire is not None else None
                        await cursor.execute(
                            "UPDATE users SET vip_level = %s, vip_expire_at = %s, paid_vip_expire_at = %s, paid_vip_verified = 1 WHERE id = %s",
                            (cdk_level, expire_param, paid_param, user_id),
                        )
                    await conn.commit()
                    return {
                        "success": True,
                        "vip_level": cdk_level,
                        "vip_expire_at": expire_param,
                    }
                except Exception as e:
                    await conn.rollback()
                    logger.error(f"核销卡密事务失败: {e}")
                    return {"success": False, "reason": "error"}
        except Exception as e:
            logger.error(f"连接数据库执行事务失败: {e}")
            return {"success": False, "reason": "error"}


    async def record_login(
        self, username: str, session_id: str, password_hash: str, *, verified_phone: str | None = None,
    ) -> bool:
        """仅在凭据未变更且账号可用时签发会话。"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        """UPDATE users SET last_login_at = NOW(), session_id = %s,
                            failed_attempts = 0, locked_until = NULL,
                            phone_verified_at = IF(%s IS NULL, phone_verified_at, UTC_TIMESTAMP())
                           WHERE username = %s AND BINARY password_hash = %s AND is_active = 1
                           AND (locked_until IS NULL OR locked_until <= UTC_TIMESTAMP())
                           AND (%s IS NULL OR phone = %s)""",
                        (session_id, verified_phone, username, password_hash, verified_phone, verified_phone),
                    )
                    return cursor.rowcount == 1
        except Exception as exc:
            logger.error("保存登录会话失败 type=%s", type(exc).__name__)
            return False

    async def revoke_user_session(self, username: str, session_id: str) -> bool:
        """并发切换设备时，旧会话只可注销自身。"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        "UPDATE users SET session_id = '' WHERE username = %s AND BINARY session_id = %s",
                        (username, session_id),
                    )
                    return cursor.rowcount == 1
        except Exception as exc:
            logger.error("注销会话失败 type=%s", type(exc).__name__)
            return False

    async def record_password_failure(self, username: str, password_hash: str) -> bool:
        """递增失败次数并设置锁定时间，同一账号的并发失败不会覆盖计数。"""
        try:
            async with self.pool.acquire() as conn, conn.cursor() as cursor:
                await cursor.execute(
                    """UPDATE users SET
                         locked_until = CASE
                           WHEN COALESCE(failed_attempts, 0) + 1 >= 10 THEN UTC_TIMESTAMP() + INTERVAL 60 MINUTE
                           WHEN COALESCE(failed_attempts, 0) + 1 >= 5 THEN UTC_TIMESTAMP() + INTERVAL 15 MINUTE
                           ELSE NULL END,
                         failed_attempts = COALESCE(failed_attempts, 0) + 1
                       WHERE username = %s AND BINARY password_hash = %s
                         AND (locked_until IS NULL OR locked_until <= UTC_TIMESTAMP())""",
                    (username, password_hash),
                )
                return cursor.rowcount == 1
        except Exception as exc:
            logger.error("记录登录失败 type=%s", type(exc).__name__)
            return False

    async def lock_user(self, username: str, duration_minutes: int) -> bool:
        """锁定用户账号指定分钟数"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        "UPDATE users SET locked_until = DATE_ADD(UTC_TIMESTAMP(), INTERVAL %s MINUTE) WHERE username = %s",
                        (duration_minutes, username),
                    )
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"锁定用户失败 ({username}): {e}")

    # ══════════════════════════════════════════════════════════
    #  板块涨停聚合分析（涨幅分析页面）
    # ══════════════════════════════════════════════════════════

    async def save_sector_limit_up_analysis(self, items: list, trade_date: date = None) -> bool:
        """保存板块涨停聚合数据（全量替换当日数据）"""
        if not items:
            return False
        if trade_date is None:
            trade_date = datetime.now().date()
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "DELETE FROM sector_limit_up_analysis WHERE trade_date = %s",
                        (trade_date,),
                    )
                    for item in items:
                        await cursor.execute(
                            """INSERT INTO sector_limit_up_analysis
                               (trade_date, sector_code, sector_name, change_pct,
                                up_count, down_count, stock_count, leader_stock,
                                leader_code, leader_change, turnover, main_net_flow,
                                limit_up_count, max_increase, min_increase,
                                total_volume, win_rate)
                               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                            (
                                trade_date,
                                item.get("sector_code", ""),
                                item.get("sector_name", ""),
                                item.get("change_pct", 0),
                                item.get("up_count", 0),
                                item.get("down_count", 0),
                                item.get("stock_count", 0),
                                item.get("leader_stock", ""),
                                item.get("leader_code", ""),
                                item.get("leader_change", 0),
                                item.get("turnover", 0),
                                item.get("main_net_flow", 0),
                                item.get("limit_up_count", 0),
                                item.get("max_increase", 0),
                                item.get("min_increase", 0),
                                item.get("total_volume", 0),
                                item.get("win_rate", 0),
                            ),
                        )
                await conn.commit()
            logger.info(f"板块涨停聚合已入库: {len(items)} 条 ({trade_date})")
            return True
        except Exception as e:
            logger.error(f"保存板块涨停聚合失败: {e}")
            return False

    async def get_sector_limit_up_analysis(
        self, trade_date: date = None, order_by: str = "limit_up_count", limit: int = 500
    ) -> list:
        """获取指定日期的板块涨停聚合数据"""
        if trade_date is None:
            trade_date = datetime.now().date()
        sort_field = {
            "limit_up_count": "limit_up_count DESC",
            "change_pct": "change_pct DESC",
        }.get(order_by, "limit_up_count DESC")
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        f"SELECT * FROM sector_limit_up_analysis "
                        f"WHERE trade_date = %s ORDER BY {sort_field} LIMIT %s",
                        (trade_date, limit),
                    )
                    rows = await cursor.fetchall()
            result = []
            for row in rows:
                result.append({
                    "sector_code": row["sector_code"],
                    "sector_name": row["sector_name"],
                    "change_pct": float(row["change_pct"]),
                    "up_count": int(row["up_count"]),
                    "down_count": int(row["down_count"]),
                    "stock_count": int(row["stock_count"]),
                    "leader_stock": row["leader_stock"],
                    "leader_code": row["leader_code"],
                    "leader_change": float(row["leader_change"]),
                    "turnover": float(row["turnover"]),
                    "main_net_flow": float(row["main_net_flow"]),
                    "limit_up_count": int(row["limit_up_count"]),
                    "max_increase": float(row["max_increase"]),
                    "min_increase": float(row["min_increase"]),
                    "total_volume": float(row["total_volume"]),
                    "win_rate": float(row["win_rate"]),
                    "trade_date": str(row["trade_date"]),
                })
            return result
        except Exception as e:
            logger.error(f"查询板块涨停聚合失败: {e}")
            return []

    async def get_sector_limit_up_curve_data(
        self, start_date: date, end_date: date
    ) -> list:
        """获取日期范围内的板块涨停聚合数据（曲线图用）"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """SELECT trade_date, sector_name, limit_up_count
                           FROM sector_limit_up_analysis
                           WHERE trade_date BETWEEN %s AND %s
                           ORDER BY trade_date ASC, limit_up_count DESC""",
                        (start_date, end_date),
                    )
                    rows = await cursor.fetchall()
            result = []
            for row in rows:
                result.append({
                    "trade_date": str(row["trade_date"]),
                    "sector_name": row["sector_name"],
                    "limit_up_count": int(row["limit_up_count"]),
                })
            return result
        except Exception as e:
            logger.error(f"查询板块涨停曲线数据失败: {e}")
            return []

    async def get_sector_limit_up_dates(self, limit: int = 60) -> list:
        """获取有板块涨停聚合数据的日期列表"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT DISTINCT trade_date FROM sector_limit_up_analysis "
                        "ORDER BY trade_date DESC LIMIT %s",
                        (limit,),
                    )
                    dates = [str(row["trade_date"]) for row in await cursor.fetchall()]
            return dates
        except Exception as e:
            logger.error(f"查询板块涨停日期列表失败: {e}")
            return []
            return False

    # ══════════════════════════════════════════════════════════
    #  连板晋级与表现趋势 (图表2专用)
    # ══════════════════════════════════════════════════════════

    async def save_limit_promotion_trend(self, data: dict) -> bool:
        """保存连板晋级与表现趋势数据"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        """INSERT INTO limit_promotion_trend
                           (trade_date, yesterday_limit_up_avg, rate_1_to_2, rate_2_to_3)
                           VALUES (%s, %s, %s, %s) AS new
                           ON DUPLICATE KEY UPDATE
                           yesterday_limit_up_avg=new.yesterday_limit_up_avg,
                           rate_1_to_2=new.rate_1_to_2,
                           rate_2_to_3=new.rate_2_to_3
                        """,
                        (data['trade_date'], data['yesterday_limit_up_avg'], data['rate_1_to_2'], data['rate_2_to_3'])
                    )
                await conn.commit()
            return True
        except Exception as e:
            import logging
            logging.error(f"Error saving limit promotion trend: {e}")
            return False

    async def get_limit_promotion_trend_history(self, limit: int = 30, end_date: str = None) -> list:
        """获取历史连板晋级趋势数据"""
        try:
            async with self.pool.acquire() as conn:
                import asyncmy
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    if end_date:
                        await cursor.execute(
                            """SELECT trade_date, yesterday_limit_up_avg, rate_1_to_2, rate_2_to_3
                               FROM limit_promotion_trend
                               WHERE trade_date <= %s
                               ORDER BY trade_date DESC LIMIT %s""",
                            (end_date, limit)
                        )
                    else:
                        await cursor.execute(
                            """SELECT trade_date, yesterday_limit_up_avg, rate_1_to_2, rate_2_to_3
                               FROM limit_promotion_trend
                               ORDER BY trade_date DESC LIMIT %s""",
                            (limit,)
                        )
                    results = await cursor.fetchall()
            
            # 倒序返回，让日期递增
            return list(reversed(results))
        except Exception as e:
            import logging
            logging.error(f"Error getting limit promotion trend: {e}")
            return []

    # ══════════════════════════════════════════════════════════
    #  个股日 K 线
    # ══════════════════════════════════════════════════════════

    async def get_stock_kline_daily(
        self, code: str, start_date: str, end_date: str
    ) -> list:
        """按代码与日期区间读取个股日 K 线"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """
                        SELECT trade_date, open_price, high_price, low_price, close_price,
                               volume, amount, amplitude, change_pct, change_val, turnover
                        FROM stock_kline_daily
                        WHERE code = %s AND trade_date >= %s AND trade_date <= %s
                        ORDER BY trade_date ASC
                        """,
                        (code, start_date, end_date),
                    )
                    rows = await cursor.fetchall()
            result = []
            for row in rows:
                result.append({
                    "date": str(row["trade_date"]),
                    "open": round(float(row.get("open_price") or 0), 2),
                    "close": round(float(row.get("close_price") or 0), 2),
                    "high": round(float(row.get("high_price") or 0), 2),
                    "low": round(float(row.get("low_price") or 0), 2),
                    "volume": int(row.get("volume") or 0),
                    "amount": round(float(row.get("amount") or 0), 2),
                    "amplitude": round(float(row.get("amplitude") or 0), 4),
                    "changePct": round(float(row.get("change_pct") or 0), 4),
                    "changeVal": round(float(row.get("change_val") or 0), 2),
                    "turnover": round(float(row.get("turnover") or 0), 4),
                })
            return result
        except Exception as e:
            logger.error(f"读取个股K线失败 ({code}): {e}")
            return []

    async def get_stock_kline_daily_batch(
        self,
        codes: list,
        days: int = 15,
        lookback_calendar_days: int = 90,
    ) -> dict:
        """批量读取多只股票最近 N 个交易日的 OHLC 日 K 线（纯读本地，按日期升序）。"""
        clean_codes = []
        seen = set()
        for raw in codes or []:
            code = str(raw or "").strip()
            if len(code) == 6 and code.isdigit() and code not in seen:
                seen.add(code)
                clean_codes.append(code)
        if not clean_codes:
            return {}

        limit_days = max(1, min(int(days or 15), 60))
        start_date = (datetime.now().date() - timedelta(days=max(30, int(lookback_calendar_days)))).strftime("%Y-%m-%d")
        placeholders = ",".join(["%s"] * len(clean_codes))
        sql = (
            f"SELECT code, trade_date, open_price, high_price, low_price, close_price "
            f"FROM stock_kline_daily "
            f"WHERE code IN ({placeholders}) AND trade_date >= %s "
            f"ORDER BY code ASC, trade_date DESC"
        )
        params = clean_codes + [start_date]
        grouped: dict = {}
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(sql, params)
                    rows = await cursor.fetchall()
            for row in rows:
                code = str(row.get("code") or "").strip()
                if not code:
                    continue
                bucket = grouped.setdefault(code, [])
                if len(bucket) >= limit_days:
                    continue
                close_v = row.get("close_price")
                open_v = row.get("open_price")
                high_v = row.get("high_price")
                low_v = row.get("low_price")
                if close_v is None or open_v is None or high_v is None or low_v is None:
                    continue
                o, h, l, c = float(open_v), float(high_v), float(low_v), float(close_v)
                if c <= 0 or h <= 0 or l <= 0:
                    continue
                bucket.append({
                    "date": str(row["trade_date"])[:10],
                    "open": round(o, 2),
                    "high": round(h, 2),
                    "low": round(l, 2),
                    "close": round(c, 2),
                })
            for code in list(grouped.keys()):
                grouped[code].reverse()
            return grouped
        except Exception as e:
            logger.error(f"批量读取个股日K线失败 (count={len(clean_codes)}): {e}")
            raise

    async def get_stock_kline_latest_date(self, code: str):
        """获取某只股票已入库的最新交易日"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT MAX(trade_date) AS max_date FROM stock_kline_daily WHERE code = %s",
                        (code,),
                    )
                    row = await cursor.fetchone()
            if row and row.get("max_date"):
                return str(row["max_date"])
            return None
        except Exception as e:
            logger.error(f"查询个股K线最新日期失败 ({code}): {e}")
            return None

    async def save_stock_kline_daily_batch(self, code: str, rows: list) -> int:
        """批量保存个股日 K 线（存在则更新）"""
        if not rows:
            return 0
        
        sql = """
            INSERT INTO stock_kline_daily
            (code, trade_date, open_price, high_price, low_price, close_price,
             volume, amount, amplitude, change_pct, change_val, turnover)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON DUPLICATE KEY UPDATE
            open_price=VALUES(open_price), high_price=VALUES(high_price),
            low_price=VALUES(low_price), close_price=VALUES(close_price),
            volume=VALUES(volume), amount=VALUES(amount),
            amplitude=VALUES(amplitude), change_pct=VALUES(change_pct),
            change_val=VALUES(change_val), turnover=VALUES(turnover)
        """
        params = []
        for row in rows:
            params.append((
                code,
                row.get("date"),
                row.get("open", 0),
                row.get("high", 0),
                row.get("low", 0),
                row.get("close", 0),
                row.get("volume", 0),
                row.get("amount", 0),
                row.get("amplitude", 0),
                row.get("changePct", 0),
                row.get("changeVal", 0),
                row.get("turnover", 0),
            ))
            
        max_retries = 3
        for attempt in range(max_retries):
            try:
                async with self.pool.acquire() as conn:
                    async with conn.cursor() as cursor:
                        await cursor.execute("SET SESSION TRANSACTION ISOLATION LEVEL READ COMMITTED")
                        await cursor.executemany(sql, params)
                    await conn.commit()
                return len(params)
            except Exception as e:
                if len(e.args) > 0 and e.args[0] == 1213:
                    if attempt < max_retries - 1:
                        import asyncio, random
                        sleep_time = random.uniform(0.05, 0.2)
                        await asyncio.sleep(sleep_time)
                        continue
                logger.error(f"保存个股K线失败 ({code}): {e}")
                return 0
        return 0

    async def count_stock_kline_codes(self) -> int:
        """统计已入库的股票数量"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute("SELECT COUNT(DISTINCT code) AS cnt FROM stock_kline_daily")
                    row = await cursor.fetchone()
            return int(row.get("cnt") or 0) if row else 0
        except Exception as e:
            logger.error(f"统计个股K线数量失败: {e}")
            return 0

    # ══════════════════════════════════════════════════════════
    #  宏观指标时序
    # ══════════════════════════════════════════════════════════

    async def delete_macro_indicator_series(self, indicator_key: str) -> int:
        """删除某指标的全部时序（用于全量替换，避免旧日频残留尖刺）"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        "DELETE FROM macro_indicator_series WHERE indicator_key = %s",
                        (indicator_key,),
                    )
                    deleted = cursor.rowcount or 0
                await conn.commit()
            return int(deleted)
        except Exception as e:
            logger.error(f"删除宏观指标失败 ({indicator_key}): {e}")
            return 0

    async def upsert_macro_indicator_series(
        self, indicator_key: str, rows: list, replace: bool = False
    ) -> int:
        """批量 upsert 宏观指标时序，rows: [{trade_date, value, extra?}]
        replace=True 时先删后插，避免旧数据残留形成尖刺。
        """
        if not rows:
            return 0
        try:
            sql = """
                INSERT INTO macro_indicator_series (indicator_key, trade_date, value, extra_json)
                VALUES (%s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    value=VALUES(value),
                    extra_json=VALUES(extra_json),
                    updated_at=CURRENT_TIMESTAMP
            """
            params = []
            for row in rows:
                try:
                    val = float(row.get("value", 0) or 0)
                except (TypeError, ValueError):
                    continue
                if val != val:  # NaN
                    continue
                extra = row.get("extra")
                extra_json = json.dumps(extra, ensure_ascii=False) if extra else None
                params.append((
                    indicator_key,
                    row.get("trade_date"),
                    val,
                    extra_json,
                ))
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    if replace:
                        await cursor.execute(
                            "DELETE FROM macro_indicator_series WHERE indicator_key = %s",
                            (indicator_key,),
                        )
                    await cursor.executemany(sql, params)
                await conn.commit()
            return len(params)
        except Exception as e:
            logger.error(f"保存宏观指标失败 ({indicator_key}): {e}")
            return 0

    async def get_macro_indicator_series(
        self, indicator_key: str, limit: int = 365, since: Optional[date] = None
    ) -> list:
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    if since is not None:
                        await cursor.execute(
                            """
                            SELECT trade_date, value, extra_json
                            FROM macro_indicator_series
                            WHERE indicator_key = %s AND trade_date >= %s
                            ORDER BY trade_date DESC
                            LIMIT %s
                            """,
                            (indicator_key, since, limit),
                        )
                    else:
                        await cursor.execute(
                            """
                            SELECT trade_date, value, extra_json
                            FROM macro_indicator_series
                            WHERE indicator_key = %s
                            ORDER BY trade_date DESC
                            LIMIT %s
                            """,
                            (indicator_key, limit),
                        )
                    rows = await cursor.fetchall()
            result = []
            for row in reversed(rows or []):
                extra = row.get("extra_json")
                if isinstance(extra, str):
                    try:
                        extra = json.loads(extra)
                    except Exception:
                        extra = None
                result.append({
                    "tradeDate": str(row.get("trade_date", ""))[:10],
                    "value": float(row.get("value", 0) or 0),
                    "extra": extra,
                })
            return result
        except Exception as e:
            logger.error(f"读取宏观指标失败 ({indicator_key}): {e}")
            return []

    async def get_macro_last_sync_time(self) -> str:
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT MAX(updated_at) AS ts FROM macro_indicator_series"
                    )
                    row = await cursor.fetchone()
            if row and row.get("ts"):
                return str(row["ts"])
            return ""
        except Exception as e:
            logger.error(f"读取宏观指标更新时间失败: {e}")
            return ""

    async def count_macro_indicator_keys(self) -> int:
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT COUNT(DISTINCT indicator_key) AS cnt FROM macro_indicator_series"
                    )
                    row = await cursor.fetchone()
            return int(row.get("cnt") or 0) if row else 0
        except Exception as e:
            logger.error(f"统计宏观指标数量失败: {e}")
            return 0

    # -------------------------------------------------------------------------
    # 热点追踪(财联社电报)
    # -------------------------------------------------------------------------

    async def save_hot_tomorrow_news(self, news_list: List[Dict[str, Any]]) -> bool:
        """批量保存或更新财联社电报新闻"""
        if not news_list:
            return True
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    sql = """
                        INSERT INTO hot_tomorrow_news 
                        (news_id, date, time, title, content, heat, fires, source, stock_list)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON DUPLICATE KEY UPDATE 
                            title = VALUES(title),
                            heat = VALUES(heat),
                            fires = VALUES(fires),
                            stock_list = VALUES(stock_list)
                    """
                    values = []
                    for item in news_list:
                        stock_list_str = json.dumps(item.get("stock_list", []), ensure_ascii=False)
                        values.append((
                            item["news_id"],
                            item["date"],
                            item["time"],
                            item["title"],
                            item["content"],
                            item.get("heat", 0),
                            item.get("fires", 1),
                            item.get("source", "财联社"),
                            stock_list_str
                        ))
                    await cursor.executemany(sql, values)
                    await conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存热点追踪新闻失败: {e}")
            return False

    async def get_hot_tomorrow_news_grouped(self, days: int = 5, target_date: str = None) -> List[Dict[str, Any]]:
        """获取最近几天的热点追踪数据并按日期分组，同日内按热度倒序排列。可传入 target_date 查询特定日期"""
        try:
            safe_days = max(1, int(days or 5))
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    if target_date:
                        await cursor.execute(
                            """
                            SELECT * FROM hot_tomorrow_news
                            WHERE date = %s
                            ORDER BY heat DESC
                            """,
                            (target_date,)
                        )
                        rows = await cursor.fetchall()
                    else:
                        await cursor.execute(
                            """
                            SELECT * FROM hot_tomorrow_news
                            WHERE date >= DATE_SUB(CURDATE(), INTERVAL %s DAY)
                            ORDER BY date DESC, heat DESC
                            """,
                            (safe_days,)
                        )
                        rows = await cursor.fetchall()
                        # 近 N 个自然日无数据时（如长假或停机），回退至库内最近 N 个有数据的日期
                        if not rows:
                            await cursor.execute(
                                """
                                SELECT DISTINCT date FROM hot_tomorrow_news
                                ORDER BY date DESC
                                LIMIT %s
                                """,
                                (safe_days,)
                            )
                            recent_dates = [r["date"] for r in (await cursor.fetchall() or []) if r.get("date") is not None]
                            if recent_dates:
                                placeholders = ", ".join(["%s"] * len(recent_dates))
                                await cursor.execute(
                                    f"""
                                    SELECT * FROM hot_tomorrow_news
                                    WHERE date IN ({placeholders})
                                    ORDER BY date DESC, heat DESC
                                    """,
                                    tuple(recent_dates)
                                )
                                rows = await cursor.fetchall()

            grouped = {}
            for row in rows:
                dt_str = row["date"].strftime("%Y-%m-%d") if isinstance(row["date"], date) else str(row["date"])
                if dt_str not in grouped:
                    grouped[dt_str] = []
                
                stock_list = []
                if row.get("stock_list"):
                    try:
                        stock_list = json.loads(row["stock_list"])
                    except:
                        pass

                grouped[dt_str].append({
                    "id": row["id"],
                    "news_id": row["news_id"],
                    "title": row["title"],
                    "content": row["content"],
                    "heat": float(row["heat"]),
                    "fires": row["fires"],
                    "source": row["source"],
                    "time": row["time"].strftime("%Y-%m-%d %H:%M:%S") if isinstance(row["time"], datetime) else str(row["time"]),
                    "stock_list": stock_list
                })

            result = []
            for dt_str, items in grouped.items():
                for i, item in enumerate(items):
                    item["rank"] = i + 1
                result.append({
                    "date": dt_str,
                    "items": items
                })
            
            return result
        except Exception as e:
            logger.error(f"获取热点追踪新闻分组失败: {e}")
            return []

    # ══════════════════════════════════════════════════════════
    #  同花顺热股与热门板块
    # ══════════════════════════════════════════════════════════

    async def save_ths_hot_stocks(self, stocks_data: List[Dict[str, Any]]) -> bool:
        """批量保存同花顺热股排行数据"""
        if not stocks_data:
            return False
        try:
            sql = """
                INSERT INTO ths_hot_stocks 
                (trade_date, update_time, type, `rank`, code, name, tags_json, reason, change_rate, heat, raw_json)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                `rank` = VALUES(`rank`),
                name = VALUES(name),
                tags_json = VALUES(tags_json),
                reason = VALUES(reason),
                change_rate = VALUES(change_rate),
                heat = VALUES(heat),
                raw_json = VALUES(raw_json)
            """
            values = []
            for item in stocks_data:
                values.append((
                    item["trade_date"],
                    item["update_time"],
                    item.get("type", "hour"),
                    item.get("rank", 0),
                    item["code"],
                    item["name"],
                    json.dumps(item.get("tags", []), ensure_ascii=False) if isinstance(item.get("tags"), list) else item.get("tags_json"),
                    item.get("reason", ""),
                    item.get("change_rate", 0),
                    item.get("heat", 0),
                    json.dumps(item.get("raw", {}), ensure_ascii=False)
                ))
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.executemany(sql, values)
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存同花顺热股失败: {e}")
            return False

    async def save_ths_hot_sectors(self, sectors_data: List[Dict[str, Any]]) -> bool:
        """批量保存同花顺热门板块排行数据"""
        if not sectors_data:
            return False
        try:
            sql = """
                INSERT INTO ths_hot_sectors 
                (trade_date, update_time, `rank`, code, name, tags_json, etf_info, change_rate, heat, raw_json)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                `rank` = VALUES(`rank`),
                name = VALUES(name),
                tags_json = VALUES(tags_json),
                etf_info = VALUES(etf_info),
                change_rate = VALUES(change_rate),
                heat = VALUES(heat),
                raw_json = VALUES(raw_json)
            """
            values = []
            for item in sectors_data:
                values.append((
                    item["trade_date"],
                    item["update_time"],
                    item.get("rank", 0),
                    item["code"],
                    item["name"],
                    json.dumps(item.get("tags", []), ensure_ascii=False) if isinstance(item.get("tags"), list) else item.get("tags_json"),
                    item.get("etf_info", ""),
                    item.get("change_rate", 0),
                    item.get("heat", 0),
                    json.dumps(item.get("raw", {}), ensure_ascii=False)
                ))
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.executemany(sql, values)
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"保存同花顺热门板块失败: {e}")
            return False

    async def get_ths_hot_stocks(self, query_type: str = 'hour', limit: int = 50, target_date: Optional[str] = None) -> List[Dict[str, Any]]:
        """获取最新时间的同花顺热股排行"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    # 先查最近的 update_time
                    if target_date:
                        await cursor.execute(
                            "SELECT MAX(update_time) as max_time FROM ths_hot_stocks WHERE type = %s AND trade_date = %s", 
                            (query_type, target_date)
                        )
                    else:
                        await cursor.execute(
                            "SELECT MAX(update_time) as max_time FROM ths_hot_stocks WHERE type = %s", 
                            (query_type,)
                        )
                    res = await cursor.fetchone()
                    if not res or not res["max_time"]:
                        return []
                    
                    max_time = res["max_time"]
                    await cursor.execute(
                        """
                        SELECT * FROM ths_hot_stocks
                        WHERE type = %s AND update_time = %s
                        ORDER BY `rank` ASC
                        LIMIT %s
                        """,
                        (query_type, max_time, limit)
                    )
                    rows = await cursor.fetchall()
                    
                    # 格式化处理
                    for row in rows:
                        if row.get("tags_json"):
                            try:
                                row["tags"] = json.loads(row["tags_json"])
                            except:
                                row["tags"] = []
                        else:
                            row["tags"] = []
                    return rows
        except Exception as e:
            logger.error(f"获取同花顺热股失败: {e}")
            return []

    async def get_ths_hot_sectors(self, limit: int = 20, target_date: Optional[str] = None) -> List[Dict[str, Any]]:
        """获取最新时间的同花顺热门板块排行"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    # 先查最近的 update_time
                    if target_date:
                        await cursor.execute("SELECT MAX(update_time) as max_time FROM ths_hot_sectors WHERE trade_date = %s", (target_date,))
                    else:
                        await cursor.execute("SELECT MAX(update_time) as max_time FROM ths_hot_sectors")
                    res = await cursor.fetchone()
                    if not res or not res["max_time"]:
                        return []
                    
                    max_time = res["max_time"]
                    await cursor.execute(
                        """
                        SELECT * FROM ths_hot_sectors
                        WHERE update_time = %s
                        ORDER BY `rank` ASC
                        LIMIT %s
                        """,
                        (max_time, limit)
                    )
                    rows = await cursor.fetchall()
                    
                    # 格式化处理
                    for row in rows:
                        if row.get("tags_json"):
                            try:
                                row["tags"] = json.loads(row["tags_json"])
                            except:
                                row["tags"] = []
                        else:
                            row["tags"] = []
                    return rows
        except Exception as e:
            logger.error(f"获取同花顺热门板块失败: {e}")
            return []


    # ══════════════════════════════════════════════════════════
    #  后台管理日志与统计
    # ══════════════════════════════════════════════════════════

    async def log_user_activity(self, user_id: Optional[int], username: Optional[str], action_type: str, ip_address: Optional[str], status: str, detail: Optional[str] = None) -> bool:
        """记录用户活动日志 (后台管理用)"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        """
                        INSERT INTO user_activity_logs 
                        (user_id, username, action_type, ip_address, status, detail) 
                        VALUES (%s, %s, %s, %s, %s, %s)
                        """,
                        (user_id, username, action_type, ip_address, status, detail)
                    )
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"记录用户活动日志失败: {e}")
            return False

    async def get_admin_overview_stats(self) -> Dict[str, Any]:
        """获取后台概览统计数据"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    # 1. 统计总用户数
                    await cursor.execute("SELECT COUNT(*) as cnt FROM users")
                    res_total = await cursor.fetchone()
                    total_users = res_total["cnt"] if res_total else 0
                    
                    # 2. 今日活跃用户 (今日有登录动作的独立用户)
                    today_str = datetime.now().strftime("%Y-%m-%d")
                    await cursor.execute(
                        """
                        SELECT COUNT(DISTINCT user_id) as cnt 
                        FROM user_activity_logs 
                        WHERE action_type = 'login' AND DATE(created_at) = %s AND status = 'success'
                        """, (today_str,)
                    )
                    res_active = await cursor.fetchone()
                    active_today = res_active["cnt"] if res_active else 0
                    
                    # 3. 今日新增注册
                    await cursor.execute(
                        """
                        SELECT COUNT(*) as cnt 
                        FROM users 
                        WHERE DATE(created_at) = %s
                        """, (today_str,)
                    )
                    res_new = await cursor.fetchone()
                    new_registers = res_new["cnt"] if res_new else 0
                    
                    # 4. 近10天登录与注册趋势 (MySQL DATE 语法)
                    ten_days_ago = (datetime.now() - timedelta(days=9)).strftime("%Y-%m-%d")
                    
                    # 每天的登录次数
                    await cursor.execute(
                        """
                        SELECT DATE(created_at) as date, COUNT(*) as logins
                        FROM user_activity_logs
                        WHERE action_type = 'login' AND status = 'success' AND DATE(created_at) >= %s
                        GROUP BY DATE(created_at)
                        ORDER BY date ASC
                        """, (ten_days_ago,)
                    )
                    login_rows = await cursor.fetchall()
                    
                    # 每天的注册人数
                    await cursor.execute(
                        """
                        SELECT DATE(created_at) as date, COUNT(*) as registers
                        FROM users
                        WHERE DATE(created_at) >= %s
                        GROUP BY DATE(created_at)
                        ORDER BY date ASC
                        """, (ten_days_ago,)
                    )
                    register_rows = await cursor.fetchall()
                    
                    # 整合趋势图数据 (补全空日期)
                    date_list = [(datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(9, -1, -1)]
                    trend_data = {
                        "dates": date_list,
                        "logins": [0] * 10,
                        "registers": [0] * 10
                    }
                    
                    login_map = {str(row["date"]): row["logins"] for row in login_rows} if login_rows else {}
                    register_map = {str(row["date"]): row["registers"] for row in register_rows} if register_rows else {}
                    
                    for i, d in enumerate(date_list):
                        trend_data["logins"][i] = login_map.get(d, 0)
                        trend_data["registers"][i] = register_map.get(d, 0)
                        
                    # 用户角色占比 (简化: 管理员 vs 普通用户)
                    await cursor.execute("SELECT role, COUNT(*) as cnt FROM users GROUP BY role")
                    role_rows = await cursor.fetchall()
                    role_distribution = []
                    if role_rows:
                        for r in role_rows:
                            role_distribution.append({"name": "管理员" if r["role"] == "admin" else "普通用户", "value": r["cnt"]})
                    else:
                        role_distribution = [{"name": "普通用户", "value": total_users}]

            return {
                "totalUsers": total_users,
                "activeToday": active_today,
                "newRegisters": new_registers,
                "systemStatus": "健康",
                "trendData": trend_data,
                "roleDistribution": role_distribution
            }
        except Exception as e:
            logger.error(f"获取后台统计数据失败: {e}")
            return {
                "totalUsers": 0, "activeToday": 0, "newRegisters": 0, "systemStatus": "异常",
                "trendData": {"dates": [], "logins": [], "registers": []}, "roleDistribution": []
            }

    async def get_user_activity_logs(self, limit: int = 10, offset: int = 0) -> List[Dict[str, Any]]:
        """获取最新用户活动日志"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """
                        SELECT a.*, u.email 
                        FROM user_activity_logs a
                        LEFT JOIN users u ON a.user_id = u.id
                        ORDER BY a.created_at DESC
                        LIMIT %s OFFSET %s
                        """,
                        (limit, offset)
                    )
                    rows = await cursor.fetchall()
                    # 格式化
                    result = []
                    for r in rows:
                        result.append({
                            "id": r["id"],
                            "username": r["username"] or "未知用户",
                            "email": r["email"] or "",
                            "action_type": "登录" if r["action_type"] == "login" else ("注册" if r["action_type"] == "register" else r["action_type"]),
                            "ip_address": r["ip_address"] or "127.0.0.1",
                            "status": "成功" if r["status"] == "success" else f"失败({r['detail']})",
                            "created_at": str(r["created_at"])
                        })
                    return result
        except Exception as e:
            logger.error(f"获取活动日志失败: {e}")
            return []

    async def get_user_security_logs(self, user_id: int, limit: int = 12) -> List[Dict[str, Any]]:
        """获取指定登录用户自己的近期安全/登录日志（严格按 user_id 隔离）"""
        safe_limit = min(max(1, int(limit or 12)), 30)
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """
                        SELECT id, action_type, ip_address, status, detail, created_at
                        FROM user_activity_logs
                        WHERE user_id = %s
                        ORDER BY created_at DESC, id DESC
                        LIMIT %s
                        """,
                        (int(user_id), safe_limit),
                    )
                    rows = await cursor.fetchall() or []
            return [
                {
                    "id": r.get("id"),
                    "action_type": str(r.get("action_type") or ""),
                    "ip_address": str(r.get("ip_address") or ""),
                    "status": str(r.get("status") or ""),
                    "detail": str(r.get("detail") or ""),
                    "created_at": str(r.get("created_at") or ""),
                }
                for r in rows
            ]
        except Exception as e:
            logger.error("获取个人安全日志失败 type=%s", type(e).__name__)
            return []

    async def get_admin_cdk_list(self, limit: int = 20, offset: int = 0, is_used: str = "", keyword: str = "") -> Dict[str, Any]:
        """获取后台卡密列表"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    where_clauses = []
                    params = []

                    if is_used != "":
                        where_clauses.append("c.is_used = %s")
                        params.append(1 if str(is_used) == "1" else 0)
                        
                    if keyword:
                        where_clauses.append("c.cdk_code LIKE %s")
                        params.append(f"%{keyword}%")
                        
                    where_sql = " AND ".join(where_clauses)
                    if where_sql:
                        where_sql = f"WHERE {where_sql}"

                    count_sql = f"SELECT COUNT(*) as total FROM vip_cdks c {where_sql}"
                    await cursor.execute(count_sql, params)
                    total_res = await cursor.fetchone()
                    total = total_res["total"] if total_res else 0

                    data_sql = f"""
                        SELECT c.id, c.cdk_code, c.vip_level, c.duration_days, c.is_used, c.used_at, c.created_at,
                               u.username as used_by_username
                        FROM vip_cdks c
                        LEFT JOIN users u ON c.used_by = u.id
                        {where_sql}
                        ORDER BY c.created_at DESC
                        LIMIT %s OFFSET %s
                    """
                    params.extend([limit, offset])
                    await cursor.execute(data_sql, params)
                    rows = await cursor.fetchall()
                    
                    for r in rows:
                        r["created_at"] = str(r["created_at"]) if r["created_at"] else ""
                        r["used_at"] = str(r["used_at"]) if r["used_at"] else ""

                    return {"total": total, "list": rows}
        except Exception as e:
            logger.error(f"获取卡密列表失败: {e}")
            return {"total": 0, "list": []}

    async def get_admin_user_list(self, limit: int = 20, offset: int = 0, keyword: str = "", status: str = "", role: str = "", vip_level: str = "") -> Dict[str, Any]:
        """获取管理员后台用户列表"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    where_clauses = []
                    params = []

                    if keyword:
                        where_clauses.append("(username LIKE %s OR email LIKE %s OR phone LIKE %s)")
                        kw = f"%{keyword}%"
                        params.extend([kw, kw, kw])
                    
                    if status != "":
                        where_clauses.append("is_active = %s")
                        params.append(1 if str(status) == "1" else 0)
                        
                    if role != "":
                        if role == "admin":
                            where_clauses.append("(role = 'admin')")
                        else:
                            where_clauses.append("(role != 'admin')")
                            
                    if vip_level != "":
                        where_clauses.append("vip_level = %s")
                        params.append(int(vip_level))
                            
                    where_sql = " AND ".join(where_clauses)
                    if where_sql:
                        where_sql = f"WHERE {where_sql}"

                    # Count total
                    count_sql = f"SELECT COUNT(*) as total FROM users {where_sql}"
                    await cursor.execute(count_sql, params)
                    total_res = await cursor.fetchone()
                    total = total_res["total"] if total_res else 0

                    # Get data (removed is_admin since it does not exist)
                    data_sql = f"SELECT id, username, nickname, email, phone, avatar, role, is_active, vip_level, vip_expire_at, created_at, last_login_at FROM users {where_sql} ORDER BY created_at DESC LIMIT %s OFFSET %s"
                    params.extend([limit, offset])
                    await cursor.execute(data_sql, params)
                    rows = await cursor.fetchall()
                    
                    # Convert datetimes to string
                    for r in rows:
                        r["created_at"] = str(r["created_at"]) if r["created_at"] else ""
                        r["last_login_at"] = str(r["last_login_at"]) if r["last_login_at"] else ""
                        r["vip_expire_at"] = str(r["vip_expire_at"])[:10] if r["vip_expire_at"] else ""

                    return {"total": total, "list": rows}
        except Exception as e:
            logger.error(f"获取管理员后台用户列表失败: {e}")
            return {"total": 0, "list": []}

    async def update_admin_user(self, user_id: int, updates: Dict[str, Any]) -> bool:
        """后台管理员修改用户信息"""
        if not updates:
            return True
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    set_clauses = []
                    params = []
                    for k, v in updates.items():
                        set_clauses.append(f"{k} = %s")
                        params.append(v)
                    params.append(user_id)
                    
                    sql = f"UPDATE users SET {', '.join(set_clauses)} WHERE id = %s"
                    await cursor.execute(sql, params)
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"后台修改用户信息失败 ({user_id}): {e}")
            return False

    async def delete_user_hard(self, user_id: int) -> bool:
        """硬删除用户 (管理员用)"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute("DELETE FROM users WHERE id = %s", (user_id,))
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"删除用户失败 ({user_id}): {e}")
            return False

    # -------------------------------------------------------------------------
    # 资金快讯要闻（只读查询；写入留给调度器步骤4）
    # -------------------------------------------------------------------------

    async def list_flash_news_items(self, source: str, limit: int = 40) -> List[Dict[str, Any]]:
        """按来源取最近快讯，供看板单列读取"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """
                        SELECT source, external_id, title, content, url, publish_time,
                               stocks_json, extra_json, fetched_at
                        FROM flash_news_item
                        WHERE source = %s
                        ORDER BY publish_time DESC, id DESC
                        LIMIT %s
                        """,
                        (source, int(limit)),
                    )
                    rows = await cursor.fetchall() or []
            for row in rows:
                for key in ("stocks_json", "extra_json"):
                    raw = row.get(key)
                    if isinstance(raw, str):
                        try:
                            row[key] = json.loads(raw)
                        except Exception:
                            row[key] = [] if key == "stocks_json" else {}
                    elif raw is None:
                        row[key] = [] if key == "stocks_json" else {}
                if row.get("publish_time"):
                    row["publish_time"] = str(row["publish_time"])
                if row.get("fetched_at"):
                    row["fetched_at"] = str(row["fetched_at"])
            return rows
        except Exception as e:
            logger.error(f"读取快讯要闻失败 source={source}: {e}")
            return []

    async def list_flash_news_source_states(self) -> Dict[str, Dict[str, Any]]:
        """返回 source -> 状态行，找不到表时当作全空"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """
                        SELECT source, status, last_ok_at, last_error, last_count, updated_at
                        FROM flash_news_source_state
                        """
                    )
                    rows = await cursor.fetchall() or []
            states = {}
            for row in rows:
                if row.get("last_ok_at"):
                    row["last_ok_at"] = str(row["last_ok_at"])
                if row.get("updated_at"):
                    row["updated_at"] = str(row["updated_at"])
                states[row["source"]] = row
            return states
        except Exception as e:
            logger.error(f"读取快讯源状态失败: {e}")
            return {}

    async def upsert_flash_news_items(self, items: List[Dict[str, Any]]) -> bool:
        """调度器写入快讯条目，按 source+external_id 去重"""
        if not items:
            return True
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    sql = """
                        INSERT INTO flash_news_item
                        (source, external_id, title, content, url, publish_time, stocks_json, extra_json)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        ON DUPLICATE KEY UPDATE
                            title = VALUES(title),
                            content = VALUES(content),
                            url = VALUES(url),
                            publish_time = VALUES(publish_time),
                            stocks_json = VALUES(stocks_json),
                            extra_json = VALUES(extra_json),
                            fetched_at = CURRENT_TIMESTAMP
                    """
                    values = []
                    for item in items:
                        values.append((
                            item.get("source"),
                            str(item.get("external_id")),
                            (item.get("title") or "")[:512],
                            item.get("content") or "",
                            item.get("url") or "",
                            item.get("publish_time"),
                            json.dumps(item.get("stocks") or [], ensure_ascii=False),
                            json.dumps(item.get("extra") or {}, ensure_ascii=False),
                        ))
                    await cursor.executemany(sql, values)
                    await conn.commit()
            return True
        except Exception as e:
            logger.error(f"写入快讯要闻失败: {e}")
            return False

    async def upsert_flash_news_source_state(
        self,
        source: str,
        status: str,
        last_error: str = "",
        last_count: int = 0,
    ) -> bool:
        """更新单源抓取状态，供列头展示"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        """
                        INSERT INTO flash_news_source_state
                        (source, status, last_ok_at, last_error, last_count)
                        VALUES (%s, %s, IF(%s = 'ok', NOW(), NULL), %s, %s)
                        ON DUPLICATE KEY UPDATE
                            status = VALUES(status),
                            last_ok_at = IF(VALUES(status) = 'ok', NOW(), last_ok_at),
                            last_error = VALUES(last_error),
                            last_count = VALUES(last_count)
                        """,
                        (source, status, status, last_error or "", int(last_count or 0)),
                    )
                    await conn.commit()
            return True
        except Exception as e:
            logger.error(f"写入快讯源状态失败 source={source}: {e}")
            return False

    # -------------------------------------------------------------------------
    # 统一新闻数据源引擎（unified_news_item / news_source_state）
    # -------------------------------------------------------------------------

    async def upsert_unified_news_items(self, items: List[Dict[str, Any]]) -> Dict[str, Any]:
        """串行批量 upsert 统一新闻条目，按 (source, external_id) 去重并保留既有非空富字段。"""
        if not items:
            return {"saved": True, "affected": 0}
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    sql = """
                        INSERT INTO unified_news_item
                        (source, channel, content_type, include_in_stats, external_id,
                         title, title_hash, content, url, publish_time, trade_date,
                         heat, fires, stocks_json, sentiment, sentiment_score, extra_json)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        AS new
                        ON DUPLICATE KEY UPDATE
                            channel = new.channel,
                            content_type = new.content_type,
                            include_in_stats = new.include_in_stats,
                            title = new.title,
                            title_hash = new.title_hash,
                            content = IF(CHAR_LENGTH(new.content) >= CHAR_LENGTH(COALESCE(unified_news_item.content, '')), new.content, unified_news_item.content),
                            url = IF(new.url <> '', new.url, unified_news_item.url),
                            publish_time = new.publish_time,
                            trade_date = new.trade_date,
                            heat = COALESCE(new.heat, unified_news_item.heat),
                            fires = COALESCE(new.fires, unified_news_item.fires),
                            stocks_json = IF(JSON_LENGTH(new.stocks_json) > 0, new.stocks_json, unified_news_item.stocks_json),
                            sentiment = new.sentiment,
                            sentiment_score = new.sentiment_score,
                            extra_json = new.extra_json,
                            fetched_at = CURRENT_TIMESTAMP
                    """
                    values = []
                    for item in items:
                        values.append((
                            str(item.get("source") or "")[:32],
                            str(item.get("channel") or "default")[:32],
                            str(item.get("content_type") or "flash")[:16],
                            1 if item.get("include_in_stats", True) else 0,
                            str(item.get("external_id") or "")[:128],
                            str(item.get("title") or "")[:512],
                            str(item.get("title_hash") or "")[:32],
                            str(item.get("content") or ""),
                            str(item.get("url") or "")[:1024],
                            item.get("publish_time"),
                            item.get("trade_date"),
                            item.get("heat"),
                            item.get("fires"),
                            json.dumps(item.get("stocks") or [], ensure_ascii=False),
                            str(item.get("sentiment") or "neutral")[:16],
                            float(item.get("sentiment_score") or 0.0),
                            json.dumps(item.get("extra") or {}, ensure_ascii=False),
                        ))
                    await cursor.execute("SELECT GET_LOCK('unified_news_writer', 30)")
                    locked = (await cursor.fetchone() or (0,))[0]
                    if locked != 1:
                        return {"saved": False, "affected": 0, "error": "未能获取 unified_news_writer 写锁"}
                    try:
                        await cursor.executemany(sql, values)
                        affected = int(cursor.rowcount or 0)
                        await conn.commit()
                    finally:
                        await cursor.execute("SELECT RELEASE_LOCK('unified_news_writer')")
            return {"saved": True, "affected": affected}
        except Exception as e:
            logger.error(f"写入统一新闻表失败: {e}")
            return {"saved": False, "affected": 0, "error": str(e)}

    async def list_news_source_states(self) -> Dict[str, Dict[str, Any]]:
        """返回 adapter_key -> 状态行"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """
                        SELECT adapter_key, source, status, last_ok_at, last_error,
                               last_count, latency_ms, updated_at
                        FROM news_source_state
                        """
                    )
                    rows = await cursor.fetchall() or []
            states: Dict[str, Dict[str, Any]] = {}
            for row in rows:
                if row.get("last_ok_at"):
                    row["last_ok_at"] = str(row["last_ok_at"])
                if row.get("updated_at"):
                    row["updated_at"] = str(row["updated_at"])
                states[row["adapter_key"]] = row
            return states
        except Exception as e:
            logger.error(f"读取统一新闻源状态失败: {e}")
            return {}

    async def upsert_news_source_state(
        self,
        adapter_key: str,
        source: str,
        status: str,
        last_error: str = "",
        last_count: int = 0,
        latency_ms: int = 0,
    ) -> bool:
        """更新统一新闻适配器健康状态"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        """
                        INSERT INTO news_source_state
                        (adapter_key, source, status, last_ok_at, last_error, last_count, latency_ms)
                        VALUES (%s, %s, %s, %s, %s, %s, %s) AS new
                        ON DUPLICATE KEY UPDATE
                            source = new.source,
                            status = new.status,
                            last_ok_at = COALESCE(new.last_ok_at, news_source_state.last_ok_at),
                            last_error = new.last_error,
                            last_count = new.last_count,
                            latency_ms = new.latency_ms
                        """,
                        (
                            str(adapter_key)[:32],
                            str(source)[:32],
                            str(status)[:32],
                            shanghai_now() if status == "ok" else None,
                            str(last_error or "")[:500],
                            int(last_count or 0),
                            max(0, int(latency_ms or 0)),
                        ),
                    )
                    await conn.commit()
            return True
        except Exception as e:
            logger.error(f"写入统一新闻源状态失败 adapter={adapter_key}: {e}")
            return False

    @staticmethod
    def _decode_unified_news_row(row: Dict[str, Any]) -> Dict[str, Any]:
        for key, fallback in (("stocks_json", []), ("extra_json", {})):
            raw = row.get(key)
            if isinstance(raw, str):
                try:
                    row[key] = json.loads(raw)
                except Exception:
                    row[key] = fallback
            elif raw is None:
                row[key] = fallback
        if row.get("publish_time") is not None:
            row["publish_time"] = str(row["publish_time"])
        if row.get("trade_date") is not None:
            row["trade_date"] = str(row["trade_date"])
        if row.get("fetched_at") is not None:
            row["fetched_at"] = str(row["fetched_at"])
        if row.get("heat") is not None:
            row["heat"] = float(row["heat"])
        if row.get("fires") is not None:
            row["fires"] = int(row["fires"])
        if row.get("sentiment_score") is not None:
            row["sentiment_score"] = float(row["sentiment_score"])
        return row

    async def list_unified_news_by_source(
        self,
        source: str,
        limit: int = 40,
        content_type: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """按来源直读最近条目（快讯要闻分桶用，可选 content_type 与健康状态口径严格对齐）"""
        try:
            clauses = ["source = %s"]
            params: List[Any] = [source]
            if content_type:
                clauses.append("content_type = %s")
                params.append(content_type)
            params.append(int(limit))
            where_sql = " AND ".join(clauses)
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        f"""
                        SELECT source, channel, content_type, include_in_stats, external_id,
                               title, title_hash, content, url, publish_time, trade_date,
                               heat, fires, stocks_json, sentiment, sentiment_score, extra_json, fetched_at
                        FROM unified_news_item
                        WHERE {where_sql}
                        ORDER BY publish_time DESC, id DESC
                        LIMIT %s
                        """,
                        tuple(params),
                    )
                    rows = await cursor.fetchall() or []
            return [self._decode_unified_news_row(row) for row in rows]
        except Exception as e:
            logger.error(f"按源读取统一新闻失败 source={source}: {e}")
            return []

    async def list_unified_news_dedup(
        self,
        trade_date: date,
        include_in_stats: Optional[int] = 1,
        sentiment: Optional[str] = None,
        keyword: Optional[str] = None,
        source: Optional[str] = None,
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """
        按交易日查询并按 title_hash 跨源去重。
        重要：sentiment / keyword 过滤置于去重之后（外层 WHERE），代表行排序与统计 SQL 严格一致。
        limit=None 时返回当天全量去重记录（无隐式截断）。
        """
        try:
            inner_clauses = ["trade_date = %s"]
            params: List[Any] = [trade_date]
            if include_in_stats is not None:
                inner_clauses.append("include_in_stats = %s")
                params.append(int(include_in_stats))
            if source:
                inner_clauses.append("source = %s")
                params.append(source)
            inner_where_sql = " AND ".join(inner_clauses)

            outer_clauses = ["rn = 1"]
            if sentiment:
                outer_clauses.append("sentiment = %s")
                params.append(sentiment)
            if keyword:
                outer_clauses.append("(title LIKE %s OR content LIKE %s)")
                like = f"%{keyword}%"
                params.extend([like, like])
            outer_where_sql = " AND ".join(outer_clauses)

            limit_sql = ""
            if limit is not None:
                limit_sql = "LIMIT %s OFFSET %s"
                params.extend([max(1, int(limit)), max(0, int(offset))])

            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        f"""
                        SELECT source, channel, content_type, include_in_stats, external_id,
                               title, title_hash, content, url, publish_time, trade_date,
                               heat, fires, stocks_json, sentiment, sentiment_score, extra_json, fetched_at
                        FROM (
                            SELECT *,
                                   ROW_NUMBER() OVER (
                                       PARTITION BY title_hash
                                       ORDER BY {_UNIFIED_DEDUP_ORDER_BY}
                                   ) AS rn
                            FROM unified_news_item
                            WHERE {inner_where_sql}
                        ) deduped
                        WHERE {outer_where_sql}
                        ORDER BY publish_time DESC, external_id DESC
                        {limit_sql}
                        """,
                        tuple(params),
                    )
                    rows = await cursor.fetchall() or []
            return [self._decode_unified_news_row(row) for row in rows]
        except Exception as e:
            logger.error(f"跨源去重读取统一新闻失败 date={trade_date}: {e}")
            return []

    async def search_unified_news_recent(
        self,
        keywords: List[str],
        days: int = 14,
        limit: int = 30,
    ) -> List[Dict[str, Any]]:
        """检索近 N 日统一新闻（按 title_hash 跨源去重，只读本地 unified_news_item）。"""
        clean_keywords: List[str] = []
        seen_kw = set()
        for raw in keywords or []:
            kw = str(raw or "").strip()
            if not kw or kw.lower() in seen_kw:
                continue
            seen_kw.add(kw.lower())
            clean_keywords.append(kw)
            if len(clean_keywords) >= 12:
                break

        if not clean_keywords:
            return []

        lookback_days = max(1, min(int(days or 14), 60))
        safe_limit = max(1, min(int(limit or 30), 100))
        start_date = shanghai_now().date() - timedelta(days=lookback_days - 1)

        kw_clauses: List[str] = []
        params: List[Any] = [start_date]
        for kw in clean_keywords:
            escaped = kw.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            like = f"%{escaped}%"
            kw_clauses.append("(title LIKE %s OR content LIKE %s)")
            params.extend([like, like])

        params.append(safe_limit)
        kw_sql = " OR ".join(kw_clauses)

        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        f"""
                        SELECT source, channel, content_type, include_in_stats, external_id,
                               title, title_hash, content, url, publish_time, trade_date,
                               heat, fires, stocks_json, sentiment, sentiment_score, extra_json, fetched_at
                        FROM (
                            SELECT *,
                                   ROW_NUMBER() OVER (
                                       PARTITION BY title_hash
                                       ORDER BY {_UNIFIED_DEDUP_ORDER_BY}
                                   ) AS rn
                            FROM unified_news_item
                            WHERE trade_date >= %s AND ({kw_sql})
                        ) deduped
                        WHERE rn = 1
                        ORDER BY publish_time DESC, external_id DESC
                        LIMIT %s
                        """,
                        tuple(params),
                    )
                    rows = await cursor.fetchall() or []
            return [self._decode_unified_news_row(row) for row in rows]
        except Exception as e:
            logger.error(f"按关键词检索近期统一新闻失败: {e}")
            raise

    async def get_unified_daily_sentiment_stats(
        self,
        target_date: date,
        include_in_stats: int = 1,
    ) -> Optional[Dict[str, Any]]:
        """按 title_hash 跨源去重统计指定日期情绪分布（代表行排序与列表 SQL 严格一致）。"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        f"""
                        SELECT COUNT(*) AS total_count,
                               SUM(CASE WHEN sentiment = 'positive' THEN 1 ELSE 0 END) AS positive_count,
                               SUM(CASE WHEN sentiment = 'neutral' THEN 1 ELSE 0 END) AS neutral_count,
                               SUM(CASE WHEN sentiment = 'negative' THEN 1 ELSE 0 END) AS negative_count
                        FROM (
                            SELECT sentiment,
                                   ROW_NUMBER() OVER (
                                       PARTITION BY title_hash
                                       ORDER BY {_UNIFIED_DEDUP_ORDER_BY}
                                   ) AS rn
                            FROM unified_news_item
                            WHERE trade_date = %s AND include_in_stats = %s
                        ) deduped
                        WHERE rn = 1
                        """,
                        (target_date, int(include_in_stats)),
                    )
                    row = await cursor.fetchone()
            if not row or int(row.get("total_count") or 0) == 0:
                return None
            total = int(row["total_count"])
            pos = int(row["positive_count"] or 0)
            neu = int(row["neutral_count"] or 0)
            neg = int(row["negative_count"] or 0)
            return {
                "total_count": total,
                "positive_count": pos,
                "neutral_count": neu,
                "negative_count": neg,
                "positive_pct": round(pos / total * 100, 1) if total else 0.0,
                "neutral_pct": round(neu / total * 100, 1) if total else 0.0,
                "negative_pct": round(neg / total * 100, 1) if total else 0.0,
                "avg_sentiment_score": round((pos - neg) / total, 3) if total else 0.0,
            }
        except Exception as e:
            logger.error(f"获取统一新闻 {target_date} 情绪统计失败: {e}")
            return None

    async def list_unified_cls_news_grouped(
        self,
        days: int = 5,
        target_date: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """按日期分组读取财联社统一新闻（供热点追踪 / focus_guide 阶段3切读）。"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    if target_date:
                        await cursor.execute(
                            """
                            SELECT external_id AS news_id, trade_date AS date, publish_time AS time,
                                   title, content, heat, fires, '财联社' AS source, stocks_json AS stock_list
                            FROM unified_news_item
                            WHERE source = 'cls' AND trade_date = %s
                            ORDER BY COALESCE(heat, -1) DESC, publish_time DESC
                            """,
                            (target_date,),
                        )
                    else:
                        await cursor.execute(
                            """
                            SELECT DISTINCT trade_date FROM unified_news_item
                            WHERE source = 'cls'
                            ORDER BY trade_date DESC
                            LIMIT %s
                            """,
                            (int(days),),
                        )
                        date_rows = await cursor.fetchall() or []
                        dates = [r["trade_date"] for r in date_rows if r.get("trade_date")]
                        if not dates:
                            return []
                        placeholders = ",".join(["%s"] * len(dates))
                        await cursor.execute(
                            f"""
                            SELECT external_id AS news_id, trade_date AS date, publish_time AS time,
                                   title, content, heat, fires, '财联社' AS source, stocks_json AS stock_list
                            FROM unified_news_item
                            WHERE source = 'cls' AND trade_date IN ({placeholders})
                            ORDER BY trade_date DESC, COALESCE(heat, -1) DESC, publish_time DESC
                            """,
                            tuple(dates),
                        )
                    rows = await cursor.fetchall() or []
            grouped: Dict[str, List[Dict[str, Any]]] = {}
            for row in rows:
                d_str = str(row.get("date") or "")
                raw_stocks = row.get("stock_list")
                if isinstance(raw_stocks, str):
                    try:
                        stocks = json.loads(raw_stocks)
                    except Exception:
                        stocks = []
                else:
                    stocks = raw_stocks or []
                grouped.setdefault(d_str, []).append({
                    "news_id": str(row.get("news_id") or ""),
                    "date": d_str,
                    "time": str(row.get("time") or ""),
                    "title": str(row.get("title") or ""),
                    "content": str(row.get("content") or ""),
                    "heat": float(row["heat"]) if row.get("heat") is not None else None,
                    "fires": int(row["fires"]) if row.get("fires") is not None else None,
                    "source": "财联社",
                    "stock_list": stocks,
                })
            result = []
            for d_str in sorted(grouped.keys(), reverse=True):
                items = grouped[d_str]
                for idx, item in enumerate(items, start=1):
                    item["rank"] = idx
                result.append({"date": d_str, "items": items})
            return result
        except Exception as e:
            logger.error(f"分组读取财联社统一新闻失败: {e}")
            return []

    # ── 大模型 Token 用量统计与日志 ─────────────────────────────────

    async def ensure_token_usage_table(self):
        """确保 token_usage_logs 表已创建"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        """
                        CREATE TABLE IF NOT EXISTS token_usage_logs (
                            id BIGINT AUTO_INCREMENT PRIMARY KEY,
                            call_type VARCHAR(64) NOT NULL COMMENT '调用场景',
                            model VARCHAR(64) NOT NULL DEFAULT 'mimo-v2.5' COMMENT '模型标识',
                            prompt_tokens INT NOT NULL DEFAULT 0 COMMENT '输入Token数',
                            completion_tokens INT NOT NULL DEFAULT 0 COMMENT '输出Token数',
                            total_tokens INT NOT NULL DEFAULT 0 COMMENT '总Token数',
                            cost DECIMAL(12, 6) NOT NULL DEFAULT 0.000000 COMMENT '折算费用(元)',
                            operator VARCHAR(64) NOT NULL DEFAULT 'system' COMMENT '操作人或触发来源',
                            status VARCHAR(20) NOT NULL DEFAULT 'success' COMMENT '状态',
                            duration_ms INT NOT NULL DEFAULT 0 COMMENT '耗时(毫秒)',
                            error_message VARCHAR(500) DEFAULT NULL COMMENT '错误信息',
                            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
                            INDEX idx_created_at (created_at),
                            INDEX idx_call_type (call_type),
                            INDEX idx_status (status)
                        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                        """
                    )
                    await conn.commit()
        except Exception as e:
            logger.error(f"ensure_token_usage_table 异常: {e}")

    async def reserve_ai_budget(self, quota_date: date, tokens: int, limit: int) -> bool:
        """按上海日历日期，为一次模型调用原子预留全站额度。"""
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cursor:
                await cursor.execute(
                    "INSERT IGNORE INTO ai_daily_token_budget (quota_date) VALUES (%s)",
                    (quota_date,),
                )
                await cursor.execute(
                    """
                    UPDATE ai_daily_token_budget
                    SET committed_tokens = committed_tokens + %s
                    WHERE quota_date = %s AND admission_closed = FALSE AND committed_tokens <= %s
                    """,
                    (tokens, quota_date, limit - tokens),
                )
                reserved = cursor.rowcount == 1
            await conn.commit()
        return reserved

    async def settle_ai_budget(self, quota_date: date, reserved: int, actual: int) -> None:
        """按供应商报告的用量结算一次已提交的预留。"""
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cursor:
                if actual > reserved:
                    await cursor.execute(
                        "UPDATE ai_daily_token_budget SET admission_closed = TRUE WHERE quota_date = %s",
                        (quota_date,),
                    )
                else:
                    await cursor.execute(
                        """
                        UPDATE ai_daily_token_budget
                        SET committed_tokens = committed_tokens - %s
                        WHERE quota_date = %s AND committed_tokens >= %s
                        """,
                        (reserved - actual, quota_date, reserved),
                    )
            await conn.commit()

    async def get_ai_runtime_config(self) -> Optional[Dict[str, Any]]:
        """读取后台保存的 AI 预算与 VIP 日配额配置（单行 id=1）。"""
        async with self.pool.acquire() as conn:
            async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                await cursor.execute(
                    """
                    SELECT daily_token_limit, vip0_daily_quota, vip1_daily_quota,
                           vip2_daily_quota, vip3_daily_quota, updated_by, updated_at
                    FROM ai_runtime_config
                    WHERE id = 1
                    LIMIT 1
                    """
                )
                row = await cursor.fetchone()
        if not row:
            return None
        return {
            "daily_token_limit": int(row["daily_token_limit"]),
            "vip_quotas": {
                0: int(row["vip0_daily_quota"]),
                1: int(row["vip1_daily_quota"]),
                2: int(row["vip2_daily_quota"]),
                3: int(row["vip3_daily_quota"]),
            },
            "updated_by": str(row.get("updated_by") or ""),
            "updated_at": str(row["updated_at"])[:19] if row.get("updated_at") else "",
        }

    async def save_ai_runtime_config(
        self,
        daily_token_limit: int,
        vip_quotas: Dict[int, int],
        updated_by: str,
    ) -> Dict[str, Any]:
        """写入或更新后台 AI 预算与 VIP 日配额配置（单行 id=1）。"""
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cursor:
                await cursor.execute(
                    """
                    INSERT INTO ai_runtime_config (
                        id, daily_token_limit, vip0_daily_quota, vip1_daily_quota,
                        vip2_daily_quota, vip3_daily_quota, updated_by
                    ) VALUES (1, %s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                        daily_token_limit = VALUES(daily_token_limit),
                        vip0_daily_quota = VALUES(vip0_daily_quota),
                        vip1_daily_quota = VALUES(vip1_daily_quota),
                        vip2_daily_quota = VALUES(vip2_daily_quota),
                        vip3_daily_quota = VALUES(vip3_daily_quota),
                        updated_by = VALUES(updated_by)
                    """,
                    (
                        int(daily_token_limit),
                        int(vip_quotas[0]),
                        int(vip_quotas[1]),
                        int(vip_quotas[2]),
                        int(vip_quotas[3]),
                        str(updated_by or "")[:64],
                    ),
                )
            await conn.commit()
        saved = await self.get_ai_runtime_config()
        return saved or {
            "daily_token_limit": int(daily_token_limit),
            "vip_quotas": {k: int(vip_quotas[k]) for k in (0, 1, 2, 3)},
            "updated_by": str(updated_by or ""),
            "updated_at": "",
        }

    async def get_ai_daily_budget_status(self, quota_date: date) -> Dict[str, Any]:
        """读取指定日期的全站 Token 预留与熔断状态。"""
        async with self.pool.acquire() as conn:
            async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                await cursor.execute(
                    """
                    SELECT committed_tokens, admission_closed
                    FROM ai_daily_token_budget
                    WHERE quota_date = %s
                    LIMIT 1
                    """,
                    (quota_date,),
                )
                row = await cursor.fetchone()
        if not row:
            return {
                "quota_date": quota_date.isoformat(),
                "committed_tokens": 0,
                "admission_closed": False,
            }
        return {
            "quota_date": quota_date.isoformat(),
            "committed_tokens": int(row["committed_tokens"]),
            "admission_closed": bool(row["admission_closed"]),
        }

    async def reset_ai_daily_budget_circuit(self, quota_date: date) -> None:
        """解除当日熔断标志，但保留已预留/消耗的 committed_tokens。"""
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cursor:
                await cursor.execute(
                    """
                    INSERT INTO ai_daily_token_budget (quota_date, committed_tokens, admission_closed)
                    VALUES (%s, 0, FALSE)
                    ON DUPLICATE KEY UPDATE admission_closed = FALSE
                    """,
                    (quota_date,),
                )
            await conn.commit()

    async def record_token_usage(
        self,
        call_type: str,
        model: str = "mimo-v2.6-flash",
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        total_tokens: int = 0,
        cost: float = 0.0,
        operator: str = "system",
        status: str = "success",
        duration_ms: int = 0,
        error_message: Optional[str] = None
    ) -> bool:
        """记录一次大模型 Token 用量及折算费用"""
        try:
            if not total_tokens:
                total_tokens = prompt_tokens + completion_tokens
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    sql = """
                        INSERT INTO token_usage_logs
                        (call_type, model, prompt_tokens, completion_tokens, total_tokens, cost, operator, status, duration_ms, error_message)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """
                    await cursor.execute(
                        sql,
                        (
                            call_type,
                            model,
                            int(prompt_tokens),
                            int(completion_tokens),
                            int(total_tokens),
                            float(cost),
                            operator,
                            status,
                            int(duration_ms),
                            error_message[:500] if error_message else None
                        )
                    )
                    await conn.commit()
            return True
        except Exception as e:
            logger.error(f"记录 Token 用量日志失败: {e}")
            return False

    async def get_token_usage_stats(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        call_type: Optional[str] = None
    ) -> Dict[str, Any]:
        """获取 Token 消耗统计数据 (KPI + 趋势图 + 场景分布)"""
        try:
            today_str = datetime.now().strftime("%Y-%m-%d")
            first_day_of_month = datetime.now().strftime("%Y-%m-01")

            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    # 1. KPI 概览数据
                    # 1.1 今日数据
                    await cursor.execute(
                        """
                        SELECT 
                            COALESCE(SUM(total_tokens), 0) AS today_tokens,
                            COALESCE(SUM(cost), 0.0) AS today_cost,
                            COUNT(*) AS today_calls
                        FROM token_usage_logs
                        WHERE DATE(created_at) = %s AND status = 'success'
                        """, (today_str,)
                    )
                    kpi_today = await cursor.fetchone() or {}

                    # 1.2 本月数据
                    await cursor.execute(
                        """
                        SELECT 
                            COALESCE(SUM(total_tokens), 0) AS month_tokens,
                            COALESCE(SUM(cost), 0.0) AS month_cost,
                            COUNT(*) AS month_calls
                        FROM token_usage_logs
                        WHERE DATE(created_at) >= %s AND status = 'success'
                        """, (first_day_of_month,)
                    )
                    kpi_month = await cursor.fetchone() or {}

                    # 1.3 累计总用量 (全部)
                    await cursor.execute(
                        """
                        SELECT 
                            COALESCE(SUM(total_tokens), 0) AS total_tokens,
                            COALESCE(SUM(prompt_tokens), 0) AS total_prompt_tokens,
                            COALESCE(SUM(completion_tokens), 0) AS total_completion_tokens,
                            COALESCE(SUM(cost), 0.0) AS total_cost,
                            COUNT(*) AS total_calls
                        FROM token_usage_logs
                        WHERE status = 'success'
                        """
                    )
                    kpi_total = await cursor.fetchone() or {}

                    # 2. 趋势数据 (根据传入的时间范围，默认近 15 天)
                    trend_where = ["status = 'success'"]
                    trend_params = []
                    if start_date:
                        trend_where.append("DATE(created_at) >= %s")
                        trend_params.append(start_date)
                    else:
                        default_start = (datetime.now() - timedelta(days=14)).strftime("%Y-%m-%d")
                        trend_where.append("DATE(created_at) >= %s")
                        trend_params.append(default_start)

                    if end_date:
                        trend_where.append("DATE(created_at) <= %s")
                        trend_params.append(end_date)
                    if call_type:
                        trend_where.append("call_type = %s")
                        trend_params.append(call_type)

                    trend_sql = f"""
                        SELECT 
                            DATE(created_at) AS stat_date,
                            COALESCE(SUM(prompt_tokens), 0) AS prompt_tokens,
                            COALESCE(SUM(completion_tokens), 0) AS completion_tokens,
                            COALESCE(SUM(total_tokens), 0) AS total_tokens,
                            COALESCE(SUM(cost), 0.0) AS cost,
                            COUNT(*) AS call_count
                        FROM token_usage_logs
                        WHERE {' AND '.join(trend_where)}
                        GROUP BY DATE(created_at)
                        ORDER BY stat_date ASC
                    """
                    await cursor.execute(trend_sql, tuple(trend_params))
                    trend_rows = await cursor.fetchall() or []
                    trend_data = []
                    for r in trend_rows:
                        trend_data.append({
                            "date": str(r["stat_date"]),
                            "prompt_tokens": int(r["prompt_tokens"]),
                            "completion_tokens": int(r["completion_tokens"]),
                            "total_tokens": int(r["total_tokens"]),
                            "cost": round(float(r["cost"]), 6),
                            "call_count": int(r["call_count"])
                        })

                    # 3. 场景分布数据
                    dist_where = ["status = 'success'"]
                    dist_params = []
                    if start_date:
                        dist_where.append("DATE(created_at) >= %s")
                        dist_params.append(start_date)
                    if end_date:
                        dist_where.append("DATE(created_at) <= %s")
                        dist_params.append(end_date)

                    dist_sql = f"""
                        SELECT 
                            call_type,
                            COALESCE(SUM(total_tokens), 0) AS total_tokens,
                            COALESCE(SUM(cost), 0.0) AS cost,
                            COUNT(*) AS call_count
                        FROM token_usage_logs
                        WHERE {' AND '.join(dist_where)}
                        GROUP BY call_type
                        ORDER BY total_tokens DESC
                    """
                    await cursor.execute(dist_sql, tuple(dist_params))
                    dist_rows = await cursor.fetchall() or []
                    distribution = []
                    for r in dist_rows:
                        distribution.append({
                            "call_type": str(r["call_type"]),
                            "total_tokens": int(r["total_tokens"]),
                            "cost": round(float(r["cost"]), 6),
                            "call_count": int(r["call_count"])
                        })

            return {
                "kpi": {
                    "today_tokens": int(kpi_today.get("today_tokens") or 0),
                    "today_cost": round(float(kpi_today.get("today_cost") or 0.0), 6),
                    "today_calls": int(kpi_today.get("today_calls") or 0),
                    "month_tokens": int(kpi_month.get("month_tokens") or 0),
                    "month_cost": round(float(kpi_month.get("month_cost") or 0.0), 6),
                    "month_calls": int(kpi_month.get("month_calls") or 0),
                    "total_tokens": int(kpi_total.get("total_tokens") or 0),
                    "total_prompt_tokens": int(kpi_total.get("total_prompt_tokens") or 0),
                    "total_completion_tokens": int(kpi_total.get("total_completion_tokens") or 0),
                    "total_cost": round(float(kpi_total.get("total_cost") or 0.0), 6),
                    "total_calls": int(kpi_total.get("total_calls") or 0),
                },
                "trend": trend_data,
                "distribution": distribution
            }
        except Exception as e:
            logger.error(f"获取 Token 用量统计失败: {e}")
            return {
                "kpi": {
                    "today_tokens": 0, "today_cost": 0.0, "today_calls": 0,
                    "month_tokens": 0, "month_cost": 0.0, "month_calls": 0,
                    "total_tokens": 0, "total_prompt_tokens": 0, "total_completion_tokens": 0,
                    "total_cost": 0.0, "total_calls": 0
                },
                "trend": [],
                "distribution": []
            }

    async def get_token_usage_logs(
        self,
        limit: int = 20,
        offset: int = 0,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        call_type: Optional[str] = None,
        status: Optional[str] = None
    ) -> Dict[str, Any]:
        """获取 Token 用量流水明细分页"""
        try:
            where_clauses = []
            params = []
            if start_date:
                where_clauses.append("DATE(created_at) >= %s")
                params.append(start_date)
            if end_date:
                where_clauses.append("DATE(created_at) <= %s")
                params.append(end_date)
            if call_type:
                where_clauses.append("call_type = %s")
                params.append(call_type)
            if status:
                where_clauses.append("status = %s")
                params.append(status)

            where_str = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    # 查总数
                    count_sql = f"SELECT COUNT(*) AS cnt FROM token_usage_logs {where_str}"
                    await cursor.execute(count_sql, tuple(params))
                    res_cnt = await cursor.fetchone()
                    total = res_cnt["cnt"] if res_cnt else 0

                    # 查列表
                    list_sql = f"""
                        SELECT id, call_type, model, prompt_tokens, completion_tokens, 
                               total_tokens, cost, operator, status, duration_ms, error_message, created_at
                        FROM token_usage_logs
                        {where_str}
                        ORDER BY id DESC
                        LIMIT %s OFFSET %s
                    """
                    list_params = list(params) + [limit, offset]
                    await cursor.execute(list_sql, tuple(list_params))
                    rows = await cursor.fetchall() or []

                    formatted_list = []
                    for row in rows:
                        formatted_list.append({
                            "id": row["id"],
                            "call_type": row["call_type"],
                            "model": row["model"],
                            "prompt_tokens": int(row["prompt_tokens"]),
                            "completion_tokens": int(row["completion_tokens"]),
                            "total_tokens": int(row["total_tokens"]),
                            "cost": round(float(row["cost"]), 6),
                            "operator": row["operator"] or "system",
                            "status": row["status"],
                            "duration_ms": int(row["duration_ms"] or 0),
                            "error_message": row["error_message"],
                            "created_at": str(row["created_at"]) if row.get("created_at") else ""
                        })

                    return {"list": formatted_list, "total": total}
        except Exception as e:
            logger.error(f"获取 Token 用量流水明细失败: {e}")
            return {"list": [], "total": 0}

    # ══════════════════════════════════════════════════════════
    #  用户自选股与个股诊断查询
    # ══════════════════════════════════════════════════════════

    async def get_user_watchlist(self, user_id: int) -> list:
        """获取指定用户的自选股列表（仅返回该 user_id 所属记录）"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT id, user_id, stock_code, stock_name, group_name, created_at "
                        "FROM user_watchlist WHERE user_id = %s ORDER BY id DESC",
                        (user_id,),
                    )
                    rows = await cursor.fetchall() or []
            return [
                {
                    "id": r["id"],
                    "user_id": r["user_id"],
                    "code": r["stock_code"],
                    "name": r["stock_name"] or "",
                    "groupName": r["group_name"] or "主线核心",
                    "createdAt": str(r["created_at"]) if r.get("created_at") else "",
                }
                for r in rows
            ]
        except Exception as e:
            logger.error(f"查询用户自选股失败: {e}")
            return []

    async def add_user_watchlist(
        self, user_id: int, stock_code: str, stock_name: str = "", group_name: str = "主线核心"
    ) -> bool:
        """新增或更新用户自选股"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        """INSERT INTO user_watchlist (user_id, stock_code, stock_name, group_name)
                           VALUES (%s, %s, %s, %s)
                           ON DUPLICATE KEY UPDATE
                             stock_name = IF(VALUES(stock_name) != '', VALUES(stock_name), stock_name),
                             group_name = VALUES(group_name)""",
                        (user_id, stock_code, stock_name, group_name),
                    )
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"添加自选股失败: {e}")
            return False

    async def get_user_sector_watchlist(self, user_id: int) -> list:
        """获取指定用户的自选板块列表"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT id, user_id, sector_code, sector_name, created_at "
                        "FROM user_sector_watchlist WHERE user_id = %s ORDER BY id DESC",
                        (user_id,),
                    )
                    rows = await cursor.fetchall() or []
            return [
                {
                    "id": r["id"],
                    "user_id": r["user_id"],
                    "sector_code": r["sector_code"],
                    "sector_name": r["sector_name"] or "",
                    "createdAt": str(r["created_at"]) if r.get("created_at") else "",
                }
                for r in rows
            ]
        except Exception as e:
            logger.error("查询用户自选板块失败: %s", type(e).__name__)
            raise

    async def add_user_sector_watchlist(
        self, user_id: int, sector_code: str, sector_name: str = ""
    ) -> bool:
        """新增用户自选板块"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        """INSERT INTO user_sector_watchlist (user_id, sector_code, sector_name)
                           VALUES (%s, %s, %s)
                           ON DUPLICATE KEY UPDATE
                             sector_name = IF(VALUES(sector_name) != '', VALUES(sector_name), sector_name)""",
                        (user_id, sector_code, sector_name),
                    )
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"添加自选板块失败: {e}")
            return False

    async def remove_user_sector_watchlist(self, user_id: int, sector_code: str) -> bool:
        """删除用户自选板块"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        "DELETE FROM user_sector_watchlist WHERE user_id = %s AND sector_code = %s",
                        (user_id, sector_code),
                    )
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"删除自选板块失败: {e}")
            return False

    async def batch_add_user_watchlist(
        self, user_id: int, items: list, group_name: str = "hold"
    ) -> int:
        """批量新增自选股（使用 executemany 避免 N+1）"""
        if not items:
            return 0
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.executemany(
                        """INSERT INTO user_watchlist (user_id, stock_code, stock_name, group_name)
                           VALUES (%s, %s, %s, %s)
                           ON DUPLICATE KEY UPDATE
                             stock_name = IF(VALUES(stock_name) != '', VALUES(stock_name), stock_name)""",
                        [(user_id, it["code"], it.get("name", ""), group_name) for it in items],
                    )
                await conn.commit()
            return len(items)
        except Exception as e:
            logger.error(f"批量添加自选股失败: {e}")
            return 0

    async def remove_user_watchlist(self, user_id: int, stock_code: str) -> bool:
        """删除用户自选股（严格校验 user_id 防越权）"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        "DELETE FROM user_watchlist WHERE user_id = %s AND stock_code = %s",
                        (user_id, stock_code),
                    )
                    affected = cursor.rowcount
                await conn.commit()
            return affected > 0
        except Exception as e:
            logger.error(f"删除自选股失败: {e}")
            return False

    async def update_user_watchlist_group(
        self, user_id: int, stock_code: str, group_name: str
    ) -> bool:
        """更新自选股分组（严格校验 user_id 防越权）"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        "UPDATE user_watchlist SET group_name = %s WHERE user_id = %s AND stock_code = %s",
                        (group_name, user_id, stock_code),
                    )
                    affected = cursor.rowcount
                await conn.commit()
            return affected > 0
        except Exception as e:
            logger.error(f"更新自选股分组失败: {e}")
            return False

    async def batch_remove_user_watchlist(self, user_id: int, stock_codes: list) -> int:
        """批量删除用户自选股（严格校验 user_id 防越权）"""
        clean_codes = [str(c).strip() for c in (stock_codes or []) if str(c).strip()]
        if not clean_codes:
            return 0
        try:
            placeholders = ", ".join(["%s"] * len(clean_codes))
            sql = f"DELETE FROM user_watchlist WHERE user_id = %s AND stock_code IN ({placeholders})"
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(sql, (user_id, *clean_codes))
                    affected = cursor.rowcount
                await conn.commit()
            return int(affected or 0)
        except Exception as e:
            logger.error(f"批量删除自选股失败: {e}")
            return 0

    async def batch_update_user_watchlist_group(
        self, user_id: int, stock_codes: list, group_name: str
    ) -> int:
        """批量更新自选股分组（严格校验 user_id 防越权）"""
        clean_codes = [str(c).strip() for c in (stock_codes or []) if str(c).strip()]
        if not clean_codes:
            return 0
        try:
            placeholders = ", ".join(["%s"] * len(clean_codes))
            sql = f"UPDATE user_watchlist SET group_name = %s WHERE user_id = %s AND stock_code IN ({placeholders})"
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(sql, (group_name, user_id, *clean_codes))
                    affected = cursor.rowcount
                await conn.commit()
            return int(affected or 0)
        except Exception as e:
            logger.error(f"批量更新自选股分组失败: {e}")
            return 0

    async def get_stock_recent_lhb(self, stock_code: str, days: int = 10) -> list:
        """查询某只个股近 N 天的龙虎榜明细记录"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """SELECT trade_date, code, name, net_buy_amount, buy_amount,
                                  sell_amount, reason, buy_seats, sell_seats
                           FROM lhb_detail
                           WHERE code = %s AND trade_date >= DATE_SUB(CURDATE(), INTERVAL %s DAY)
                           ORDER BY trade_date DESC LIMIT 20""",
                        (stock_code, days),
                    )
                    rows = await cursor.fetchall() or []
            result = []
            for r in rows:
                buy_seats = r.get("buy_seats")
                if isinstance(buy_seats, str):
                    try:
                        buy_seats = json.loads(buy_seats)
                    except Exception:
                        buy_seats = []
                result.append({
                    "tradeDate": str(r["trade_date"]),
                    "code": r["code"],
                    "name": r["name"],
                    "netBuyAmount": float(r["net_buy_amount"] or 0),
                    "buyAmount": float(r["buy_amount"] or 0),
                    "sellAmount": float(r["sell_amount"] or 0),
                    "reason": r.get("reason") or "",
                    "buySeats": buy_seats if isinstance(buy_seats, list) else [],
                })
            return result
        except Exception as e:
            logger.error(f"查询个股近{days}日龙虎榜失败: {e}")
            return []

    @staticmethod
    def _extract_limit_reason_from_groups(groups_data: Any, target_code: str) -> str:
        """从 news_limit_stocks_cache.groups_data 中按股票代码提取当日涨停归因"""
        if not groups_data:
            return ""
        payload = groups_data
        if isinstance(payload, str):
            try:
                payload = json.loads(payload)
            except Exception:
                return ""
        if not isinstance(payload, dict):
            return ""
        for grp in payload.get("groups") or []:
            if not isinstance(grp, dict):
                continue
            for st in grp.get("stocks") or []:
                if not isinstance(st, dict):
                    continue
                if str(st.get("code") or "").strip() == target_code:
                    reason = str(st.get("reason") or "").strip()
                    if reason:
                        return reason
        return ""

    async def get_stock_limit_up_history(self, stock_code: str, days: int = 120) -> Dict[str, Any]:
        """查询个股在最近 N 个本地已归档交易日内的涨停历史记录"""
        clean_code = str(stock_code or "").strip()
        lookback_days = max(1, min(int(days or 120), 365))

        def _opt_float(val: Any) -> Optional[float]:
            if val is None or val == "":
                return None
            return float(val)

        def _opt_int(val: Any) -> Optional[int]:
            if val is None or val == "":
                return None
            return int(val)

        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """SELECT MIN(trade_date) AS range_start,
                                  MAX(trade_date) AS range_end,
                                  COUNT(*) AS archived_days
                           FROM (
                               SELECT DISTINCT trade_date
                               FROM limit_up_stocks
                               ORDER BY trade_date DESC
                               LIMIT %s
                           ) AS win""",
                        (lookback_days,),
                    )
                    win = await cursor.fetchone() or {}
                    archived_days = int(win.get("archived_days") or 0)
                    range_start = win.get("range_start")
                    range_end = win.get("range_end")
                    if archived_days <= 0 or range_start is None or range_end is None:
                        return {
                            "rangeStart": None,
                            "rangeEnd": None,
                            "archivedDays": 0,
                            "items": [],
                        }

                    await cursor.execute(
                        """SELECT trade_date, code, name, latest_price, change_pct,
                                  first_limit_time, last_limit_time, open_times,
                                  board_count, limit_stat, turnover_rate, amount,
                                  seal_amount, circulation_value, industry, reason
                           FROM limit_up_stocks
                           WHERE code = %s AND trade_date >= %s AND trade_date <= %s
                           ORDER BY trade_date DESC""",
                        (clean_code, range_start, range_end),
                    )
                    rows = await cursor.fetchall() or []

                    missing_dates = []
                    seen_dates = set()
                    for r in rows:
                        if not str(r.get("reason") or "").strip():
                            td = r.get("trade_date")
                            if td is not None and td not in seen_dates:
                                seen_dates.add(td)
                                missing_dates.append(td)

                    cache_reasons_by_date: Dict[str, str] = {}
                    if missing_dates:
                        placeholders = ", ".join(["%s"] * len(missing_dates))
                        await cursor.execute(
                            f"""SELECT c.trade_date, MAX(jt.reason) AS reason
                                FROM news_limit_stocks_cache c,
                                JSON_TABLE(
                                    CAST(c.groups_data AS JSON),
                                    '$.groups[*].stocks[*]' COLUMNS (
                                        code VARCHAR(20) PATH '$.code',
                                        reason VARCHAR(500) PATH '$.reason'
                                    )
                                ) AS jt
                                WHERE c.trade_date IN ({placeholders})
                                  AND JSON_VALID(c.groups_data)
                                  AND jt.code = %s
                                  AND jt.reason IS NOT NULL
                                  AND TRIM(jt.reason) != ''
                                GROUP BY c.trade_date""",
                            (*missing_dates, clean_code),
                        )
                        cache_rows = await cursor.fetchall() or []
                        for cr in cache_rows:
                            td_str = str(cr.get("trade_date"))
                            extracted = str(cr.get("reason") or "").strip() or self._extract_limit_reason_from_groups(
                                cr.get("groups_data"), clean_code
                            )
                            if extracted:
                                cache_reasons_by_date[td_str] = extracted

            items: List[Dict[str, Any]] = []
            for r in rows:
                td_str = str(r.get("trade_date"))
                direct_reason = str(r.get("reason") or "").strip()
                industry = str(r.get("industry") or "").strip()
                cache_reason = cache_reasons_by_date.get(td_str, "")
                if direct_reason:
                    final_reason, reason_source = direct_reason, "limit_up"
                elif cache_reason:
                    final_reason, reason_source = cache_reason, "news_cache"
                elif industry:
                    final_reason, reason_source = industry, "industry"
                else:
                    final_reason, reason_source = "", ""

                items.append({
                    "tradeDate": td_str,
                    "code": str(r.get("code") or clean_code).strip(),
                    "name": str(r.get("name") or "").strip(),
                    "latestPrice": _opt_float(r.get("latest_price")),
                    "changePct": _opt_float(r.get("change_pct")),
                    "firstLimitTime": str(r.get("first_limit_time") or "").strip(),
                    "lastLimitTime": str(r.get("last_limit_time") or "").strip(),
                    "openTimes": _opt_int(r.get("open_times")),
                    "boardCount": _opt_int(r.get("board_count")),
                    "limitStat": str(r.get("limit_stat") or "").strip(),
                    "turnoverRate": _opt_float(r.get("turnover_rate")),
                    "amount": _opt_float(r.get("amount")),
                    "sealAmount": _opt_float(r.get("seal_amount")),
                    "circulationValue": _opt_float(r.get("circulation_value")),
                    "industry": industry,
                    "reason": final_reason,
                    "reasonSource": reason_source,
                })

            return {
                "rangeStart": str(range_start),
                "rangeEnd": str(range_end),
                "archivedDays": archived_days,
                "items": items,
            }
        except Exception as e:
            logger.error(f"查询个股近{lookback_days}个交易日涨停历史失败 ({clean_code}): {e}")
            raise

    # ══════════════════════════════════════════════════════════
    #  国家队宽基 ETF 申赎净流入
    # ══════════════════════════════════════════════════════════

    async def save_etf_daily_flows(self, items: list) -> int:
        """批量写入或更新 ETF 每日份额与净流入数据"""
        if not items:
            return 0
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.executemany(
                        """INSERT INTO etf_daily_flow
                           (trade_date, etf_code, etf_name, category, exchange, shares, nav,
                            net_inflow, share_delta, flow_status)
                           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                           ON DUPLICATE KEY UPDATE
                             etf_name = VALUES(etf_name),
                             category = VALUES(category),
                             share_delta = IF(flow_status = 'verified' AND shares = VALUES(shares)
                                 AND VALUES(flow_status) <> 'verified', share_delta, VALUES(share_delta)),
                             net_inflow = IF(flow_status = 'verified' AND shares = VALUES(shares)
                                 AND VALUES(flow_status) <> 'verified', net_inflow, VALUES(net_inflow)),
                             nav = COALESCE(VALUES(nav), IF(flow_status <> 'legacy', nav, NULL)),
                             flow_status = IF(flow_status = 'verified' AND shares = VALUES(shares)
                                 AND VALUES(flow_status) <> 'verified', flow_status, VALUES(flow_status)),
                             shares = VALUES(shares)""",
                        [
                            (
                                it["trade_date"],
                                it["etf_code"],
                                it["etf_name"],
                                it["category"],
                                it["exchange"],
                                it["shares"],
                                it["nav"],
                                it["net_inflow"],
                                it["share_delta"],
                                it["flow_status"],
                            )
                            for it in items
                        ],
                    )
                await conn.commit()
            return len(items)
        except Exception as e:
            logger.error(f"保存 ETF 每日净流入失败: {e}")
            return 0

    async def get_etf_daily_flows(self, start_date: str = None, end_date: str = None) -> list:
        """查询区间内的宽基 ETF 每日份额与净流入"""
        try:
            conds = []
            params = []
            if start_date:
                conds.append("trade_date >= %s")
                params.append(start_date)
            if end_date:
                conds.append("trade_date <= %s")
                params.append(end_date)
            where_sql = f"WHERE {' AND '.join(conds)}" if conds else ""
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        f"SELECT trade_date, etf_code, etf_name, category, exchange, shares, nav, net_inflow, "
                        f"share_delta, flow_status "
                        f"FROM etf_daily_flow {where_sql} ORDER BY trade_date ASC, etf_code ASC",
                        tuple(params),
                    )
                    rows = await cursor.fetchall() or []
            return [
                {
                    "tradeDate": str(r["trade_date"]),
                    "etfCode": r["etf_code"],
                    "etfName": r["etf_name"],
                    "category": r["category"],
                    "exchange": r["exchange"],
                    "shares": float(r["shares"] or 0),
                    "nav": float(r["nav"]) if r["nav"] is not None and r["flow_status"] != "legacy" else None,
                    "netInflow": float(r["net_inflow"]) if r["flow_status"] == "verified" and r["net_inflow"] is not None else None,
                    "shareDelta": float(r["share_delta"]) if r["share_delta"] is not None else None,
                    "flowStatus": r["flow_status"],
                }
                for r in rows
            ]
        except Exception as e:
            logger.error(f"查询 ETF 每日净流入失败: {e}")
            return []

    async def get_etf_existing_dates(self, exchange: str = "SSE") -> set:
        """获取指定交易所已有记录的交易日集合（用于断点续传跳过）"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        "SELECT DISTINCT trade_date FROM etf_daily_flow WHERE exchange = %s",
                        (exchange,),
                    )
                    rows = await cursor.fetchall() or []
            return {str(r[0]) for r in rows}
        except Exception as e:
            logger.error(f"查询已有 ETF 交易日失败: {e}")
            return set()

    async def get_etf_previous_session_shares(self, trade_date: str) -> dict:
        """Use a preceding market session, never the latest available row per ETF."""
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cursor:
                await cursor.execute(
                    """SELECT etf_code, shares FROM etf_daily_flow
                       WHERE trade_date = (
                           SELECT MAX(trade_date) FROM (
                               SELECT trade_date FROM sh_index_kline WHERE trade_date < %s AND close_price > 0
                               UNION ALL
                               SELECT trade_date FROM etf_daily_flow WHERE trade_date < %s AND exchange = 'SSE'
                           ) AS confirmed_days
                           WHERE WEEKDAY(trade_date) < 5
                       )""",
                    (trade_date, trade_date),
                )
                return {code: float(shares) for code, shares in await cursor.fetchall()}

    async def get_latest_etf_shares_before(self, trade_date: str, max_gap_days: int = 15) -> dict:
        """获取某日之前最近一次（限定 max_gap_days 天内）每只 ETF 的份额 {etf_code: shares}"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """SELECT t1.etf_code, t1.shares
                           FROM etf_daily_flow t1
                           INNER JOIN (
                               SELECT etf_code, MAX(trade_date) AS max_d
                               FROM etf_daily_flow
                               WHERE trade_date < %s AND trade_date >= DATE_SUB(%s, INTERVAL %s DAY)
                               GROUP BY etf_code
                           ) t2 ON t1.etf_code = t2.etf_code AND t1.trade_date = t2.max_d""",
                        (trade_date, trade_date, max_gap_days),
                    )
                    rows = await cursor.fetchall() or []
            return {r["etf_code"]: float(r["shares"] or 0) for r in rows}
        except Exception as e:
            logger.error(f"查询前一日 ETF 份额失败: {e}")
            return {}

    async def save_sh_index_kline_batch(self, items: list) -> int:
        """批量写入上证指数日 K 线到 sh_index_kline"""
        if not items:
            return 0
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.executemany(
                        """INSERT INTO sh_index_kline
                           (trade_date, open_price, high_price, low_price, close_price, volume)
                           VALUES (%s, %s, %s, %s, %s, %s)
                           ON DUPLICATE KEY UPDATE
                             open_price = VALUES(open_price),
                             high_price = VALUES(high_price),
                             low_price = VALUES(low_price),
                             close_price = VALUES(close_price),
                             volume = VALUES(volume)""",
                        [
                            (
                                it["trade_date"],
                                it["open_price"],
                                it["high_price"],
                                it["low_price"],
                                it["close_price"],
                                it["volume"],
                            )
                            for it in items
                        ],
                    )
                await conn.commit()
            return len(items)
        except Exception as e:
            logger.error(f"批量保存上证指数 K 线失败: {e}")
            return 0

    async def get_sh_index_close_map(self, start_date: str = None) -> dict:
        """从 sh_index_kline 读取上证指数收盘价映射 {YYYY-MM-DD: close_price}"""
        try:
            where_sql = "WHERE trade_date >= %s" if start_date else ""
            params = (start_date,) if start_date else ()
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        f"SELECT trade_date, close_price FROM sh_index_kline {where_sql} ORDER BY trade_date ASC",
                        params,
                    )
                    rows = await cursor.fetchall() or []
            return {str(r["trade_date"]): float(r["close_price"] or 0) for r in rows}
        except Exception as e:
            logger.error(f"查询上证指数收盘价失败: {e}")
            return {}

    async def save_etf_daily_market_batch(self, items: list) -> int:
        """批量写入或更新 ETF 日频行情（收盘价、成交额、IOPV 折溢价）"""
        if not items:
            return 0
        sql = """INSERT INTO etf_daily_market
                 (trade_date, etf_code, close_price, turnover, iopv, premium_pct, premium_source)
                 VALUES (%s, %s, %s, %s, %s, %s, %s)
                 ON DUPLICATE KEY UPDATE
                   close_price = COALESCE(VALUES(close_price), close_price),
                   turnover = COALESCE(VALUES(turnover), turnover),
                   iopv = COALESCE(VALUES(iopv), iopv),
                   premium_pct = COALESCE(VALUES(premium_pct), premium_pct),
                   premium_source = COALESCE(VALUES(premium_source), premium_source)"""
        saved = 0
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    for i in range(0, len(items), 1000):
                        chunk = items[i:i + 1000]
                        await cursor.executemany(
                            sql,
                            [
                                (
                                    it["trade_date"],
                                    it["etf_code"],
                                    it.get("close_price"),
                                    it.get("turnover"),
                                    it.get("iopv"),
                                    it.get("premium_pct"),
                                    it.get("premium_source"),
                                )
                                for it in chunk
                            ],
                        )
                        saved += len(chunk)
                await conn.commit()
            return saved
        except Exception as e:
            logger.error(f"批量保存 ETF 日频行情失败: {e}")
            return 0

    async def get_etf_daily_market(self, start_date: str = None, end_date: str = None) -> list:
        """查询区间内宽基 ETF 日频行情（收盘价、成交额、IOPV 折溢价）"""
        try:
            conds = []
            params = []
            if start_date:
                conds.append("trade_date >= %s")
                params.append(start_date)
            if end_date:
                conds.append("trade_date <= %s")
                params.append(end_date)
            where_sql = f"WHERE {' AND '.join(conds)}" if conds else ""
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        f"SELECT trade_date, etf_code, close_price, turnover, iopv, premium_pct, premium_source "
                        f"FROM etf_daily_market {where_sql} ORDER BY trade_date ASC, etf_code ASC",
                        tuple(params),
                    )
                    rows = await cursor.fetchall() or []
            return [
                {
                    "tradeDate": str(r["trade_date"]),
                    "etfCode": r["etf_code"],
                    "closePrice": float(r["close_price"]) if r["close_price"] is not None else None,
                    "turnover": float(r["turnover"]) if r["turnover"] is not None else None,
                    "iopv": float(r["iopv"]) if r["iopv"] is not None else None,
                    "premiumPct": float(r["premium_pct"]) if r["premium_pct"] is not None else None,
                    "premiumSource": r["premium_source"],
                }
                for r in rows
            ]
        except Exception as e:
            logger.error(f"查询 ETF 日频行情失败: {e}")
            return []

    async def save_nt_index_daily_batch(self, items: list) -> int:
        """批量写入或更新国家队研究宽基指数日线收盘数据"""
        if not items:
            return 0
        sql = """INSERT INTO nt_index_daily
                 (index_name, trade_date, index_code, close_price, change_pct)
                 VALUES (%s, %s, %s, %s, %s)
                 ON DUPLICATE KEY UPDATE
                   index_code = VALUES(index_code),
                   close_price = VALUES(close_price),
                   change_pct = VALUES(change_pct)"""
        saved = 0
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    for i in range(0, len(items), 1000):
                        chunk = items[i:i + 1000]
                        await cursor.executemany(
                            sql,
                            [
                                (
                                    it["index_name"],
                                    it["trade_date"],
                                    it["index_code"],
                                    it["close_price"],
                                    it.get("change_pct"),
                                )
                                for it in chunk
                            ],
                        )
                        saved += len(chunk)
                await conn.commit()
            return saved
        except Exception as e:
            logger.error(f"批量保存宽基指数日线失败: {e}")
            return 0

    async def get_nt_index_daily(self, start_date: str = None, end_date: str = None) -> dict:
        """查询宽基指数日线收盘点位 {index_name: {YYYY-MM-DD: close_price}}"""
        try:
            conds = []
            params = []
            if start_date:
                conds.append("trade_date >= %s")
                params.append(start_date)
            if end_date:
                conds.append("trade_date <= %s")
                params.append(end_date)
            where_sql = f"WHERE {' AND '.join(conds)}" if conds else ""
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        f"SELECT index_name, trade_date, close_price FROM nt_index_daily {where_sql} ORDER BY trade_date ASC",
                        tuple(params),
                    )
                    rows = await cursor.fetchall() or []
            res: Dict[str, Dict[str, float]] = {}
            for r in rows:
                if r["close_price"] is None:
                    continue
                res.setdefault(r["index_name"], {})[str(r["trade_date"])] = float(r["close_price"])
            return res
        except Exception as e:
            logger.error(f"查询宽基指数日线失败: {e}")
            return {}

    async def save_nt_public_holdings_batch(self, items: list, disclosures: Optional[list] = None) -> int:
        """批量写入或更新国家队公开持仓记录"""
        if not items and not disclosures:
            return 0
        sql = """INSERT INTO nt_public_holdings
                 (holding_kind, period_id, period_label, period_end, pub_date,
                  sec_code, sec_name, industry, inst_name, raw_holder_name,
                  shares_yi, ratio_pct, ref_price, market_value_yi, source_url)
                 VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                 ON DUPLICATE KEY UPDATE
                   period_label = VALUES(period_label),
                   period_end = VALUES(period_end),
                   pub_date = IF(holding_kind = 'stock' AND shares_yi <=> VALUES(shares_yi)
                       AND valuation_basis IS NOT NULL, pub_date, VALUES(pub_date)),
                   sec_name = VALUES(sec_name),
                   industry = VALUES(industry),
                   inst_name = VALUES(inst_name),
                   ratio_pct = VALUES(ratio_pct),
                   ref_price = IF(holding_kind = 'stock' AND shares_yi <=> VALUES(shares_yi)
                       AND valuation_basis IS NOT NULL, ref_price, VALUES(ref_price)),
                   market_value_yi = IF(holding_kind = 'stock' AND shares_yi <=> VALUES(shares_yi)
                       AND valuation_basis IS NOT NULL, market_value_yi, VALUES(market_value_yi)),
                   source_url = IF(holding_kind = 'stock' AND shares_yi <=> VALUES(shares_yi)
                       AND valuation_basis IS NOT NULL, source_url, VALUES(source_url)),
                   shares_a_yi = IF(shares_yi <=> VALUES(shares_yi), shares_a_yi, NULL),
                   shares_h_yi = IF(shares_yi <=> VALUES(shares_yi), shares_h_yi, NULL),
                   valuation_basis = IF(shares_yi <=> VALUES(shares_yi), valuation_basis, NULL),
                   shares_yi = VALUES(shares_yi)"""
        saved = 0
        try:
            async with self.pool.acquire() as conn:
                await conn.begin()
                async with conn.cursor() as cursor:
                    if disclosures:
                        # Lock the report row before replacing the matching original snapshot.
                        accepted = set()
                        for item in sorted(disclosures, key=lambda r: (r["holding_kind"], r["period_id"], r["sec_code"])):
                            key = (item["holding_kind"], item["period_id"], item["sec_code"])
                            await cursor.execute(
                                """INSERT INTO nt_holding_disclosures
                                   (holding_kind,period_id,sec_code,period_end,period_label,pub_date,status,source_url)
                                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                                   ON DUPLICATE KEY UPDATE sec_code=VALUES(sec_code)""",
                                (*key, item["period_end"], item["period_label"], item["pub_date"],
                                 item["status"], item["source_url"]),
                            )
                            await cursor.execute(
                                """SELECT pub_date,status,source_url FROM nt_holding_disclosures
                                   WHERE holding_kind=%s AND period_id=%s AND sec_code=%s FOR UPDATE""", key,
                            )
                            pub_date, status, source_url = await cursor.fetchone()
                            if str(pub_date) != item["pub_date"] or source_url != item["source_url"]:
                                continue
                            if status == "complete" and item["status"] != "complete":
                                continue
                            await cursor.execute(
                                """UPDATE nt_holding_disclosures SET status=%s
                                   WHERE holding_kind=%s AND period_id=%s AND sec_code=%s""",
                                (item["status"], *key),
                            )
                            if item["status"] == "complete":
                                await cursor.execute(
                                    "DELETE FROM nt_public_holdings WHERE holding_kind=%s AND period_id=%s AND sec_code=%s",
                                    key,
                                )
                                accepted.add(key)
                        items = [row for row in items if (row["holding_kind"], row["period_id"], row["sec_code"]) in accepted]
                    for i in range(0, len(items), 500):
                        chunk = items[i:i + 500]
                        await cursor.executemany(
                            sql,
                            [
                                (
                                    it["holding_kind"],
                                    it["period_id"],
                                    it["period_label"],
                                    it["period_end"],
                                    it["pub_date"],
                                    it["sec_code"],
                                    it["sec_name"],
                                    it.get("industry") or "",
                                    it["inst_name"],
                                    it["raw_holder_name"],
                                    it.get("shares_yi"),
                                    it.get("ratio_pct"),
                                    it.get("ref_price"),
                                    it.get("market_value_yi"),
                                    it.get("source_url"),
                                )
                                for it in chunk
                            ],
                        )
                        saved += len(chunk)
                await conn.commit()
            return saved
        except Exception as e:
            logger.error(f"批量保存国家队公开持仓失败: {e}")
            return 0

    async def get_nt_public_holdings(self, holding_kind: str, max_pub_date: str = None) -> list:
        """按持有类型与截止披露日查询公开持仓记录（防未来函数过滤）"""
        try:
            conds = ["holding_kind = %s"]
            params: list = [holding_kind]
            if max_pub_date:
                conds.append("pub_date <= %s")
                params.append(max_pub_date)
            where_sql = f"WHERE {' AND '.join(conds)}"
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        f"SELECT holding_kind, period_id, period_label, period_end, pub_date, "
                        f"sec_code, sec_name, industry, inst_name, raw_holder_name, "
                        f"shares_yi, ratio_pct, ref_price, market_value_yi, source_url, "
                        f"shares_a_yi, shares_h_yi, valuation_basis "
                        f"FROM nt_public_holdings {where_sql} "
                        f"ORDER BY period_end ASC, market_value_yi DESC, sec_code ASC",
                        tuple(params),
                    )
                    rows = await cursor.fetchall() or []
            return [
                {
                    "holdingKind": r["holding_kind"],
                    "periodId": r["period_id"],
                    "periodLabel": r["period_label"],
                    "periodEnd": str(r["period_end"]),
                    "pubDate": str(r["pub_date"]),
                    "secCode": r["sec_code"],
                    "secName": r["sec_name"],
                    "industry": r["industry"] or "未分类",
                    "instName": r["inst_name"],
                    "rawHolderName": r["raw_holder_name"],
                    "sharesYi": float(r["shares_yi"]) if r["shares_yi"] is not None else None,
                    "ratioPct": float(r["ratio_pct"]) if r["ratio_pct"] is not None else None,
                    "refPrice": float(r["ref_price"]) if r["ref_price"] is not None else None,
                    "marketValueYi": float(r["market_value_yi"]) if r["market_value_yi"] is not None else None,
                    "sourceUrl": r["source_url"],
                    "sharesAYi": float(r["shares_a_yi"]) if r["shares_a_yi"] is not None else None,
                    "sharesHYi": float(r["shares_h_yi"]) if r["shares_h_yi"] is not None else None,
                    "valuationBasis": r["valuation_basis"],
                }
                for r in rows
            ]
        except Exception as e:
            logger.error(f"查询国家队公开持仓失败: {e}")
            return []

    async def get_nt_holding_disclosures(self) -> list:
        async with self.pool.acquire() as conn:
            async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                await cursor.execute("SELECT * FROM nt_holding_disclosures")
                return [
                    {"holdingKind": r["holding_kind"], "periodId": r["period_id"], "secCode": r["sec_code"],
                     "periodEnd": str(r["period_end"]), "periodLabel": r["period_label"],
                     "pubDate": str(r["pub_date"]), "status": r["status"], "sourceUrl": r["source_url"]}
                    for r in await cursor.fetchall()
                ]

    # ── 市场分析每日归档缓存 ─────────────────────────────────

    async def get_market_analysis_cache(self, days: int = 20) -> List[Dict[str, Any]]:
        """获取最近 N 个交易日的市场分析归档缓存（按日期降序）"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """SELECT trade_date, data_json, has_fund8, updated_at
                           FROM market_analysis_daily_cache
                           WHERE DAYOFWEEK(trade_date) NOT IN (1, 7)
                           ORDER BY trade_date DESC
                           LIMIT %s""",
                        (int(days),),
                    )
                    rows = await cursor.fetchall() or []
            result = []
            for r in rows:
                try:
                    item = json.loads(r["data_json"])
                    if isinstance(item, dict) and (item.get("limitUp", 0) > 0 or item.get("marketAmount", 0) > 0):
                        item["hasFund8"] = bool(r.get("has_fund8"))
                        result.append(item)
                except Exception:
                    continue
            return result
        except Exception as e:
            logger.error(f"读取市场分析缓存失败: {e}")
            return []

    async def save_market_analysis_cache(self, items: List[Dict[str, Any]]) -> int:
        """批量写入市场分析每日归档缓存（过滤全零脏数据）"""
        valid_items = []
        for it in (items or []):
            if not isinstance(it, dict) or not it.get("date"):
                continue
            if it.get("limitUp", 0) <= 0 and it.get("marketAmount", 0) <= 0:
                continue
            try:
                if datetime.strptime(str(it["date"]), "%Y-%m-%d").weekday() >= 5:
                    continue
            except Exception:
                continue
            valid_items.append(it)
        if not valid_items:
            return 0
        try:
            params = []
            for it in valid_items:
                has_f8 = 1 if it.get("hasFund8") else 0
                params.append((it["date"], json.dumps(it, ensure_ascii=False), has_f8))
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.executemany(
                        """INSERT INTO market_analysis_daily_cache (trade_date, data_json, has_fund8)
                           VALUES (%s, %s, %s)
                           ON DUPLICATE KEY UPDATE
                             data_json = VALUES(data_json),
                             has_fund8 = VALUES(has_fund8),
                             updated_at = CURRENT_TIMESTAMP""",
                        params,
                    )
                await conn.commit()
            return len(params)
        except Exception as e:
            logger.error(f"写入市场分析缓存失败: {e}")
            return 0

    # ── 行业全景缓存 ──────────────────────────────────────────

    async def get_industry_panorama_cache(self, cache_key: str) -> Optional[Dict[str, Any]]:
        """读取行业全景缓存"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT data_json, updated_at FROM industry_panorama_cache WHERE cache_key = %s",
                        (cache_key,),
                    )
                    row = await cursor.fetchone()
            if not row:
                return None
            data = json.loads(row["data_json"])
            return data if isinstance(data, dict) else None
        except Exception as e:
            logger.error(f"读取行业全景缓存失败({cache_key}): {e}")
            return None

    async def save_industry_panorama_cache(self, cache_key: str, data: Dict[str, Any]) -> bool:
        """写入行业全景缓存（校验有效性，拒绝空数据入库）"""
        if not isinstance(data, dict):
            return False
        if cache_key == "overview" and not data.get("aSectors"):
            return False
        if cache_key.startswith("detail:") and not data.get("stocks") and not data.get("history"):
            return False
        try:
            payload = json.dumps(data, ensure_ascii=False)
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute(
                        """INSERT INTO industry_panorama_cache (cache_key, data_json)
                           VALUES (%s, %s)
                           ON DUPLICATE KEY UPDATE
                             data_json = VALUES(data_json),
                             updated_at = CURRENT_TIMESTAMP""",
                        (cache_key, payload),
                    )
                await conn.commit()
            return True
        except Exception as e:
            logger.error(f"写入行业全景缓存失败({cache_key}): {e}")
            return False

    # ══════════════════════════════════════════════════════════
    #  推荐拉新与手机号奖励台账
    # ══════════════════════════════════════════════════════════

    @staticmethod
    def _normalize_referral_config_row(row: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        if not isinstance(row, dict):
            return {**DEFAULT_REFERRAL_CONFIG, "updated_by": "", "updated_at": ""}
        return {
            "enabled": bool(row.get("enabled", 1)),
            "inviter_reward_days": int(row.get("inviter_reward_days", DEFAULT_REFERRAL_CONFIG["inviter_reward_days"])),
            "invitee_reward_days": int(row.get("invitee_reward_days", DEFAULT_REFERRAL_CONFIG["invitee_reward_days"])),
            "max_rewards_per_user": int(row.get("max_rewards_per_user", DEFAULT_REFERRAL_CONFIG["max_rewards_per_user"])),
            "ip_daily_limit": int(row.get("ip_daily_limit", DEFAULT_REFERRAL_CONFIG["ip_daily_limit"])),
            "inviter_cooldown_hours": int(row.get("inviter_cooldown_hours", DEFAULT_REFERRAL_CONFIG["inviter_cooldown_hours"])),
            "bind_grace_hours": int(row.get("bind_grace_hours", DEFAULT_REFERRAL_CONFIG["bind_grace_hours"])),
            "gift_vip3_daily_quota": int(row.get("gift_vip3_daily_quota", DEFAULT_REFERRAL_CONFIG["gift_vip3_daily_quota"])),
            "updated_by": str(row.get("updated_by") or ""),
            "updated_at": str(row.get("updated_at") or "")[:19],
        }

    async def get_referral_config(self, *, required: bool = False) -> Dict[str, Any]:
        """读取推荐活动配置（单行 id=1）。"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute("SELECT * FROM referral_config WHERE id = 1 LIMIT 1")
                    row = await cursor.fetchone()
            if required and not row:
                raise RuntimeError("推荐活动配置未初始化")
            return self._normalize_referral_config_row(row)
        except Exception as exc:
            logger.warning("读取推荐配置失败 type=%s", type(exc).__name__)
            if required:
                raise
            return self._normalize_referral_config_row(None)

    async def save_referral_config(self, cfg: Dict[str, Any], updated_by: str) -> Dict[str, Any]:
        """保存推荐活动配置（单行 id=1）。"""
        async with self.pool.acquire() as conn:
            async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                await cursor.execute(
                    """
                    INSERT INTO referral_config (
                        id, enabled, inviter_reward_days, invitee_reward_days,
                        max_rewards_per_user, ip_daily_limit, inviter_cooldown_hours,
                        bind_grace_hours, gift_vip3_daily_quota, updated_by
                    ) VALUES (1, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                        enabled = VALUES(enabled),
                        inviter_reward_days = VALUES(inviter_reward_days),
                        invitee_reward_days = VALUES(invitee_reward_days),
                        max_rewards_per_user = VALUES(max_rewards_per_user),
                        ip_daily_limit = VALUES(ip_daily_limit),
                        inviter_cooldown_hours = VALUES(inviter_cooldown_hours),
                        bind_grace_hours = VALUES(bind_grace_hours),
                        gift_vip3_daily_quota = VALUES(gift_vip3_daily_quota),
                        updated_by = VALUES(updated_by)
                    """,
                    (
                        1 if cfg.get("enabled", True) else 0,
                        int(cfg["inviter_reward_days"]),
                        int(cfg["invitee_reward_days"]),
                        int(cfg["max_rewards_per_user"]),
                        int(cfg["ip_daily_limit"]),
                        int(cfg["inviter_cooldown_hours"]),
                        int(cfg["bind_grace_hours"]),
                        int(cfg["gift_vip3_daily_quota"]),
                        str(updated_by or "admin")[:64],
                    ),
                )
                await cursor.execute("SELECT * FROM referral_config WHERE id = 1 LIMIT 1")
                row = await cursor.fetchone()
            await conn.commit()
        return self._normalize_referral_config_row(row)

    async def get_user_by_id(self, user_id: int) -> Optional[Dict[str, Any]]:
        """按用户 ID 查询用户及距今注册秒数。"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """SELECT u.*, TIMESTAMPDIFF(SECOND, u.created_at, NOW()) AS age_seconds,
                                  r.status AS referral_bind_status FROM users u
                           LEFT JOIN referral_records r ON r.invitee_user_id = u.id WHERE u.id = %s LIMIT 1""",
                        (int(user_id),),
                    )
                    row = await cursor.fetchone()
            return dict(row) if row else None
        except Exception as exc:
            logger.error("按ID查询用户失败 type=%s", type(exc).__name__)
            return None

    async def get_user_by_referral_code(self, code: str) -> Optional[Dict[str, Any]]:
        """按专属推荐码精确查询用户。"""
        clean = str(code or "").strip().upper()
        if not clean:
            return None
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT *, TIMESTAMPDIFF(SECOND, created_at, NOW()) AS age_seconds FROM users WHERE referral_code = %s LIMIT 1",
                        (clean,),
                    )
                    row = await cursor.fetchone()
            return dict(row) if row else None
        except Exception as exc:
            logger.error("按推荐码查询用户失败 type=%s", type(exc).__name__)
            return None

    async def ensure_user_referral_code(self, user_id: int) -> Optional[str]:
        """确保指定用户拥有唯一 8 位推荐码（老用户懒加载兜底）。"""
        uid = int(user_id)
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute("SELECT referral_code FROM users WHERE id = %s LIMIT 1", (uid,))
                    row = await cursor.fetchone()
                    if not row:
                        return None
                    existing = str(row.get("referral_code") or "").strip()
                    if existing:
                        return existing
                    for _ in range(5):
                        code = self._generate_referral_code()
                        try:
                            await cursor.execute(
                                "UPDATE users SET referral_code = %s WHERE id = %s AND (referral_code IS NULL OR referral_code = '')",
                                (code, uid),
                            )
                            await conn.commit()
                            return code
                        except Exception:
                            await conn.rollback()
                            continue
            return None
        except Exception as exc:
            logger.error("补全推荐码失败 type=%s", type(exc).__name__)
            return None

    async def has_phone_claimed_trial(self, phone_hmac: str) -> bool:
        """检查该手机号哈希是否已领取过新人试用特权（防换绑/删号重注白嫖）。"""
        if not phone_hmac:
            return False
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT trial_granted_at FROM phone_reward_ledger WHERE phone_hmac = %s LIMIT 1",
                        (phone_hmac,),
                    )
                    row = await cursor.fetchone()
            return bool(row and row.get("trial_granted_at") is not None)
        except Exception as exc:
            logger.warning("查询手机号台账失败 type=%s", type(exc).__name__)
            raise

    async def grant_new_user_trial(self, user_id: int) -> Dict[str, Any]:
        """锁定当前手机号，将新人试用与手机号台账一起提交。"""
        from core.referral_phone import verified_phone_ledger_hmac

        try:
            async with self.pool.acquire() as conn:
                await conn.begin()
                try:
                    async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                        await cursor.execute(
                            """SELECT id, phone, phone_verified_at, vip_level, is_active, trial_claimed,
                                      trial_vip_level, trial_expire_at FROM users WHERE id = %s FOR UPDATE""",
                            (int(user_id),),
                        )
                        user = await cursor.fetchone()
                        if not user:
                            await conn.rollback()
                            return {}
                        phone_hmac = verified_phone_ledger_hmac(user)
                        now = datetime.now(UTC).replace(tzinfo=None, microsecond=0)
                        await self._grant_locked_user_trial(cursor, user, phone_hmac, now)
                    await conn.commit()
                    return {key: user[key] for key in ("trial_claimed", "trial_vip_level", "trial_expire_at")}
                except BaseException:
                    await conn.rollback()
                    raise
        except Exception as exc:
            logger.warning("发放手机号试用事务失败 type=%s", type(exc).__name__)
            return {}

    @staticmethod
    async def _grant_locked_user_trial(cursor, user: dict, phone_hmac: str, now: datetime) -> None:
        if not phone_hmac or not user.get("is_active") or user.get("trial_claimed") or int(user.get("vip_level") or 0) > 1:
            return

        # 先写入或锁定唯一键，避免对不存在的台账行做 gap lock 后再争抢插入。
        await cursor.execute(
            """INSERT INTO phone_reward_ledger (phone_hmac, first_user_id, created_at)
               VALUES (%s, %s, UTC_TIMESTAMP()) ON DUPLICATE KEY UPDATE phone_hmac = phone_hmac""",
            (phone_hmac, user["id"]),
        )
        await cursor.execute(
            "SELECT trial_granted_at FROM phone_reward_ledger WHERE phone_hmac = %s FOR UPDATE",
            (phone_hmac,),
        )
        if (await cursor.fetchone())["trial_granted_at"] is None:
            await cursor.execute(
                "UPDATE phone_reward_ledger SET trial_granted_at = %s WHERE phone_hmac = %s",
                (now, phone_hmac),
            )
            trial_expiry = max(now, AsyncDatabaseManager._parse_utc_dt(user.get("trial_expire_at")) or now)
            await cursor.execute(
                """UPDATE users SET trial_claimed = 1, trial_vip_level = GREATEST(COALESCE(trial_vip_level, 0), 3),
                                    trial_expire_at = %s WHERE id = %s""",
                (trial_expiry + timedelta(days=7), user["id"]),
            )
            user["trial_expire_at"] = trial_expiry + timedelta(days=7)
            user["trial_vip_level"] = max(3, int(user.get("trial_vip_level") or 0))
        else:
            await cursor.execute("UPDATE users SET trial_claimed = 1 WHERE id = %s", (user["id"],))
        user["trial_claimed"] = 1

    async def _lock_referral_pair(
        self, cursor, user_a: int, user_b: int, *, require_both: bool = True,
    ) -> Optional[Dict[int, Dict[str, Any]]]:
        """按 user_id 升序加行锁，防止并发互相邀请或死锁。"""
        first_id, second_id = sorted((int(user_a), int(user_b)))
        await cursor.execute(
            """
            SELECT id, username, role, is_active, phone, phone_verified_at, vip_level, vip_expire_at,
                   paid_vip_expire_at, trial_vip_level, trial_expire_at, trial_claimed,
                   invited_by_user_id, referral_disabled, referral_violation_count,
                   TIMESTAMPDIFF(SECOND, created_at, NOW()) AS age_seconds
            FROM users
            WHERE id IN (%s, %s)
            ORDER BY id ASC
            FOR UPDATE
            """,
            (first_id, second_id),
        )
        rows = await cursor.fetchall()
        mapped = {int(r["id"]): dict(r) for r in rows}
        if require_both and (int(user_a) not in mapped or int(user_b) not in mapped):
            return None
        return mapped

    async def _lock_referral_config(self, cursor) -> Dict[str, Any]:
        # 所有推荐写事务先锁同一行。锁定读不建立 RR 快照，后续计数可看到前一笔提交。
        await cursor.execute("SELECT * FROM referral_config WHERE id = 1 FOR UPDATE")
        row = await cursor.fetchone()
        if not row:
            raise RuntimeError("推荐配置未初始化")
        return self._normalize_referral_config_row(row)

    @staticmethod
    def _normalize_referral_ip(reward_ip: str) -> str:
        try:
            address = ip_address(str(reward_ip or "").strip())
        except ValueError:
            return ""
        if isinstance(address, IPv6Address):
            address = address.ipv4_mapped or IPv6Address(int(address))
        return str(address)

    async def _validate_referral_eligibility(
        self,
        cursor,
        cfg: Dict[str, Any],
        inviter: Dict[str, Any],
        invitee: Dict[str, Any],
        phone_hmac: str,
        reward_ip: str,
        *,
        enforce_grace_window: bool,
    ) -> Optional[str]:
        """统一校验推荐奖励发放条件，返回拒绝 reason 或 None。"""
        inviter_id = int(inviter["id"])
        invitee_id = int(invitee["id"])
        if inviter_id == invitee_id:
            return "self_invite"
        if not int(inviter.get("is_active") or 0) or not int(invitee.get("is_active") or 0):
            return "inactive_user"
        if int(inviter.get("referral_disabled") or 0):
            return "inviter_disabled"
        if inviter.get("invited_by_user_id") is not None and int(inviter["invited_by_user_id"]) == invitee_id:
            return "mutual_invite"

        cooldown_sec = max(0, int(cfg.get("inviter_cooldown_hours") or 0)) * 3600
        if cooldown_sec > 0 and int(inviter.get("age_seconds") or 0) < cooldown_sec:
            return "inviter_cooldown"

        if enforce_grace_window:
            grace_sec = max(0, int(cfg.get("bind_grace_hours") or 0)) * 3600
            if int(invitee.get("age_seconds") or 0) > grace_sec:
                return "grace_expired"

        if not phone_hmac:
            return "phone_verification_required"
        await cursor.execute(
            "SELECT referral_rewarded_at FROM phone_reward_ledger WHERE phone_hmac = %s",
            (phone_hmac,),
        )
        ledger_row = await cursor.fetchone()
        if ledger_row and ledger_row.get("referral_rewarded_at") is not None:
            return "phone_already_rewarded"

        max_rewards = int(cfg.get("max_rewards_per_user") or 0)
        if max_rewards > 0:
            await cursor.execute(
                "SELECT COUNT(*) AS cnt FROM referral_records "
                "WHERE inviter_user_id = %s AND status IN ('rewarded', 'revoked')",
                (inviter_id,),
            )
            cnt_row = await cursor.fetchone()
            if int((cnt_row or {}).get("cnt") or 0) >= max_rewards:
                return "inviter_limit_reached"

        ip_limit = int(cfg.get("ip_daily_limit") or 0)
        if ip_limit > 0:
            if not reward_ip:
                return "invalid_reward_ip"
            await cursor.execute(
                """
                SELECT COUNT(*) AS cnt
                FROM referral_records
                WHERE reward_ip = %s AND status IN ('rewarded', 'revoked')
                  AND rewarded_at >= UTC_TIMESTAMP() - INTERVAL 24 HOUR
                """,
                (reward_ip,),
            )
            ip_row = await cursor.fetchone()
            if int((ip_row or {}).get("cnt") or 0) >= ip_limit:
                return "ip_limit_reached"

        return None

    def _compute_inviter_reward_update(self, inviter: Dict[str, Any], days: int, now: datetime) -> Dict[str, Any]:
        """计算推荐人 +N 天 VIP3 后的更新字段（试用不重叠，不降级 VIP1/2，不改付费基线）。"""
        if days <= 0 or str(inviter.get("role") or "") == "admin":
            return {}
        curr_lv = int(inviter.get("vip_level") or 0)
        curr_vip_exp = self._parse_utc_dt(inviter.get("vip_expire_at"))
        curr_trial_exp = self._parse_utc_dt(inviter.get("trial_expire_at"))
        curr_trial_lv = int(inviter.get("trial_vip_level") or 0)

        # SVIP4 或永久 VIP3 不调整有效期
        if curr_lv >= 4 and (curr_vip_exp is None or curr_vip_exp > now):
            return {}
        if curr_lv == 3 and curr_vip_exp is None:
            return {}

        # 在期 VIP1/VIP2：不覆写原等级与到期时间，改为叠加到试用 VIP3 有效期上
        if curr_lv in (1, 2) and (curr_vip_exp is None or curr_vip_exp > now):
            base_trial = curr_trial_exp if (curr_trial_exp is not None and curr_trial_exp > now and curr_trial_lv >= 3) else now
            new_trial_exp = (base_trial + timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
            return {"trial_vip_level": 3, "trial_expire_at": new_trial_exp}

        # VIP0 / VIP3（含已过期）：顺延至正式 vip_expire_at，且与在期试用顺延不重叠
        candidates = [now]
        if curr_lv == 3 and curr_vip_exp is not None and curr_vip_exp > now:
            candidates.append(curr_vip_exp)
        if curr_trial_exp is not None and curr_trial_exp > now and curr_trial_lv >= 3:
            candidates.append(curr_trial_exp)
        base_end = max(candidates)
        new_vip_exp = (base_end + timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
        return {"vip_level": 3, "vip_expire_at": new_vip_exp}

    async def create_pending_referral_tx(
        self,
        inviter_user_id: int,
        invitee_user_id: int,
        referral_code: str,
        bind_source: str,
        reward_ip: str,
    ) -> Dict[str, Any]:
        """密码注册阶段：校验并写入 pending 状态推荐关系，待首次登录成功时激活发奖。"""
        from core.referral_phone import verified_phone_ledger_hmac

        if int(inviter_user_id) == int(invitee_user_id):
            return {"success": False, "reason": "self_invite"}
        clean_ip = self._normalize_referral_ip(reward_ip)
        try:
            async with self.pool.acquire() as conn:
                await conn.begin()
                try:
                    async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                        cfg = await self._lock_referral_config(cursor)
                        if not cfg["enabled"]:
                            await conn.rollback()
                            return {"success": False, "reason": "disabled"}

                        users_map = await self._lock_referral_pair(cursor, inviter_user_id, invitee_user_id)
                        if not users_map:
                            await conn.rollback()
                            return {"success": False, "reason": "user_not_found"}

                        inviter = users_map[int(inviter_user_id)]
                        invitee = users_map[int(invitee_user_id)]
                        if invitee.get("invited_by_user_id") is not None:
                            await conn.rollback()
                            return {"success": False, "reason": "already_bound"}

                        reason = await self._validate_referral_eligibility(
                            cursor,
                            cfg,
                            inviter,
                            invitee,
                            verified_phone_ledger_hmac(invitee),
                            clean_ip,
                            enforce_grace_window=False,
                        )
                        if reason:
                            await conn.rollback()
                            return {"success": False, "reason": reason}

                        await cursor.execute(
                            """
                            INSERT INTO referral_records (
                                inviter_user_id, invitee_user_id, referral_code,
                                bind_source, status, reward_ip, created_at
                            ) VALUES (%s, %s, %s, %s, 'pending', %s, UTC_TIMESTAMP())
                            """,
                            (
                                int(inviter_user_id),
                                int(invitee_user_id),
                                str(referral_code).strip().upper(),
                                bind_source,
                                clean_ip,
                            ),
                        )
                        await cursor.execute(
                            "UPDATE users SET invited_by_user_id = %s, invited_at = UTC_TIMESTAMP() WHERE id = %s",
                            (int(inviter_user_id), int(invitee_user_id)),
                        )
                    await conn.commit()
                    return {"success": True, "status": "pending"}
                except Exception as exc:
                    await conn.rollback()
                    logger.error("创建待激活推荐关系失败 type=%s", type(exc).__name__)
                    return {"success": False, "reason": "error"}
        except Exception as exc:
            logger.error("连接数据库失败(create_pending_referral_tx) type=%s", type(exc).__name__)
            return {"success": False, "reason": "error"}

    async def activate_referral_reward_tx(
        self,
        invitee_user_id: int,
        reward_ip: str,
        inviter_user_id: Optional[int] = None,
        referral_code: Optional[str] = None,
        bind_source: str = "login",
        enforce_grace_window: bool = False,
    ) -> Dict[str, Any]:
        """
        事务激活推荐奖励：
        - 传 inviter_user_id=None：用于密码注册后首次登录激活既有 pending 记录；
        - 传 inviter_user_id!=None：用于短信自动注册或 24h 补填一步绑定并激活。
        """
        from core.referral_phone import verified_phone_ledger_hmac

        clean_ip = self._normalize_referral_ip(reward_ip)
        try:
            async with self.pool.acquire() as conn:
                await conn.begin()
                try:
                    async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                        cfg = await self._lock_referral_config(cursor)

                        await cursor.execute(
                            "SELECT * FROM referral_records WHERE invitee_user_id = %s FOR UPDATE",
                            (int(invitee_user_id),),
                        )
                        existing_rec = await cursor.fetchone()

                        existing_rec_id: Optional[int] = None
                        if existing_rec:
                            rec_status = str(existing_rec.get("status") or "")
                            if rec_status == "rewarded":
                                await conn.rollback()
                                return {
                                    "success": False,
                                    "reason": "already_bound" if inviter_user_id is not None else "already_rewarded",
                                }
                            if rec_status in ("revoked", "rejected"):
                                await conn.rollback()
                                return {
                                    "success": False,
                                    "reason": "already_bound" if inviter_user_id is not None else "no_pending",
                                }
                            if rec_status == "pending":
                                if inviter_user_id is not None and bind_source == "manual_bind":
                                    await conn.rollback()
                                    return {"success": False, "reason": "already_bound"}
                                target_inviter_id = int(existing_rec["inviter_user_id"])
                                target_code = str(existing_rec["referral_code"])
                                existing_rec_id = int(existing_rec["id"])
                            else:
                                await conn.rollback()
                                return {"success": False, "reason": "no_pending"}
                        else:
                            if inviter_user_id is None:
                                await conn.rollback()
                                return {"success": False, "reason": "no_pending"}
                            target_inviter_id = int(inviter_user_id)
                            target_code = str(referral_code or "").strip().upper()

                        if not cfg["enabled"]:
                            if existing_rec_id is not None:
                                await cursor.execute(
                                    "UPDATE referral_records SET status = 'rejected', revoke_reason = 'disabled' WHERE id = %s",
                                    (existing_rec_id,),
                                )
                                await conn.commit()
                            else:
                                await conn.rollback()
                            return {"success": False, "reason": "disabled"}

                        if target_inviter_id == int(invitee_user_id):
                            await conn.rollback()
                            return {"success": False, "reason": "self_invite"}

                        users_map = await self._lock_referral_pair(cursor, target_inviter_id, invitee_user_id)
                        if not users_map:
                            await conn.rollback()
                            return {"success": False, "reason": "user_not_found"}

                        inviter = users_map[target_inviter_id]
                        invitee = users_map[int(invitee_user_id)]
                        phone_hmac = verified_phone_ledger_hmac(invitee)

                        if existing_rec_id is None and invitee.get("invited_by_user_id") is not None:
                            await conn.rollback()
                            return {"success": False, "reason": "already_bound"}

                        reason = await self._validate_referral_eligibility(
                            cursor,
                            cfg,
                            inviter,
                            invitee,
                            phone_hmac,
                            clean_ip,
                            enforce_grace_window=enforce_grace_window,
                        )
                        if reason:
                            # 存量 pending 可能来自启用核验字段之前，保留给后续短信核验后的登录。
                            if existing_rec_id is not None and reason != "phone_verification_required":
                                await cursor.execute(
                                    "UPDATE referral_records SET status = 'rejected', revoke_reason = %s WHERE id = %s",
                                    (reason[:255], existing_rec_id),
                                )
                                await conn.commit()
                            else:
                                await conn.rollback()
                            return {"success": False, "reason": reason}

                        now = datetime.now(UTC).replace(tzinfo=None, microsecond=0)
                        inviter_days = int(cfg["inviter_reward_days"])
                        invitee_days = int(cfg["invitee_reward_days"])
                        await self._grant_locked_user_trial(cursor, invitee, phone_hmac, now)

                        # 1. 更新推荐人会员有效期
                        inviter_updates = self._compute_inviter_reward_update(inviter, inviter_days, now)
                        if inviter_updates:
                            set_sql = ", ".join(f"{k} = %s" for k in inviter_updates)
                            await cursor.execute(
                                f"UPDATE users SET {set_sql} WHERE id = %s",
                                (*inviter_updates.values(), target_inviter_id),
                            )

                        # 2. 更新被推荐人试用天数 + 推荐绑定关系
                        inv_trial_exp = self._parse_utc_dt(invitee.get("trial_expire_at"))
                        base_trial = inv_trial_exp if (inv_trial_exp is not None and inv_trial_exp > now) else now
                        new_invitee_trial_exp = (base_trial + timedelta(days=invitee_days)).strftime("%Y-%m-%d %H:%M:%S")
                        entitlements = {
                            "invitee": {"kind": "trial", "expires_at": new_invitee_trial_exp},
                            "inviter": None,
                        }
                        if inviter_updates:
                            vip_expiry = inviter_updates.get("vip_expire_at")
                            entitlements["inviter"] = {
                                "kind": "vip" if vip_expiry else "trial",
                                "expires_at": vip_expiry or inviter_updates["trial_expire_at"],
                            }
                        entitlement_json = json.dumps(entitlements)
                        await cursor.execute(
                            """
                            UPDATE users
                            SET trial_vip_level = GREATEST(COALESCE(trial_vip_level, 0), 3),
                                trial_expire_at = %s,
                                trial_claimed = 1,
                                invited_by_user_id = %s,
                                invited_at = COALESCE(invited_at, UTC_TIMESTAMP())
                            WHERE id = %s
                            """,
                            (new_invitee_trial_exp, target_inviter_id, int(invitee_user_id)),
                        )

                        # 3. 写入或更新手机号终身台账
                        await cursor.execute(
                            """
                            INSERT INTO phone_reward_ledger (
                                phone_hmac, first_user_id, referral_rewarded_at, created_at
                            ) VALUES (%s, %s, UTC_TIMESTAMP(), UTC_TIMESTAMP())
                            ON DUPLICATE KEY UPDATE referral_rewarded_at = UTC_TIMESTAMP()
                            """,
                            (phone_hmac, int(invitee_user_id)),
                        )

                        # 4. 落库 rewarded 流水
                        if existing_rec_id is not None:
                            await cursor.execute(
                                """
                                UPDATE referral_records
                                SET status = 'rewarded',
                                    inviter_reward_days = %s,
                                    invitee_reward_days = %s,
                                    reward_ip = %s,
                                    reward_entitlements = %s,
                                    rewarded_at = UTC_TIMESTAMP()
                                WHERE id = %s
                                """,
                                (inviter_days, invitee_days, clean_ip, entitlement_json, existing_rec_id),
                            )
                            record_id = existing_rec_id
                        else:
                            await cursor.execute(
                                """
                                INSERT INTO referral_records (
                                    inviter_user_id, invitee_user_id, referral_code,
                                    bind_source, status, inviter_reward_days, invitee_reward_days,
                                    reward_ip, reward_entitlements, created_at, rewarded_at
                                ) VALUES (%s, %s, %s, %s, 'rewarded', %s, %s, %s, %s, UTC_TIMESTAMP(), UTC_TIMESTAMP())
                                """,
                                (
                                    target_inviter_id,
                                    int(invitee_user_id),
                                    target_code,
                                    bind_source,
                                    inviter_days,
                                    invitee_days,
                                    clean_ip,
                                    entitlement_json,
                                ),
                            )
                            record_id = cursor.lastrowid
                    await conn.commit()
                    return {
                        "success": True,
                        "record_id": record_id,
                        "inviter_user_id": target_inviter_id,
                        "inviter_reward_days": inviter_days,
                        "invitee_reward_days": invitee_days,
                    }
                except Exception as exc:
                    await conn.rollback()
                    logger.error("激活推荐奖励事务失败 type=%s", type(exc).__name__)
                    return {"success": False, "reason": "error"}
        except Exception as exc:
            logger.error("连接数据库失败(activate_referral_reward_tx) type=%s", type(exc).__name__)
            return {"success": False, "reason": "error"}

    async def _deduct_referral_entitlement(self, cursor, user, grant, days: int, now: datetime) -> dict:
        details = {"deducted_seconds": 0, "before": None, "after": None}
        if not user or not grant or days <= 0 or user.get("role") == "admin":
            return details
        kind = grant.get("kind")
        if kind == "vip" and int(user.get("vip_level") or 0) == 3:
            expiry_column, level_column = "vip_expire_at", "vip_level"
            floor = max(now, self._parse_utc_dt(user.get("paid_vip_expire_at")) or now)
        elif kind == "trial" and int(user.get("trial_vip_level") or 0) == 3:
            expiry_column, level_column = "trial_expire_at", "trial_vip_level"
            floor = now
        else:
            return details

        current = self._parse_utc_dt(user.get(expiry_column))
        grant_end = self._parse_utc_dt(grant.get("expires_at"))
        details.update(kind=kind, before=str(current) if current else None, after=str(current) if current else None)
        if not current or not grant_end or current <= floor or grant_end <= now:
            return details

        remaining = min(timedelta(days=days), grant_end - now)
        new_expiry = max(floor, current - remaining)
        stored_expiry = new_expiry if new_expiry > now else None
        await cursor.execute(
            f"UPDATE users SET {expiry_column} = %s, {level_column} = %s WHERE id = %s",
            (stored_expiry, 3 if stored_expiry else 0, user["id"]),
        )
        details.update(deducted_seconds=int((current - new_expiry).total_seconds()),
                       after=str(stored_expiry) if stored_expiry else None)
        return details

    async def revoke_referral_reward_tx(
        self, record_id: int, reason: str = "风控作废", *, operator: str = "system",
    ) -> Dict[str, Any]:
        """作废单笔流水，扣回双方可追溯的未用赠送权益，并保留完整审计。"""
        try:
            async with self.pool.acquire() as conn:
                await conn.begin()
                try:
                    async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                        await self._lock_referral_config(cursor)
                        await cursor.execute("SELECT * FROM referral_records WHERE id = %s FOR UPDATE", (int(record_id),))
                        rec = await cursor.fetchone()
                        if not rec or rec.get("status") != "rewarded":
                            await conn.rollback()
                            return {"success": False, "reason": "invalid_status" if rec else "not_found"}

                        inviter_id = int(rec["inviter_user_id"])
                        invitee_id = int(rec["invitee_user_id"])
                        users = await self._lock_referral_pair(cursor, inviter_id, invitee_id, require_both=False)
                        inviter = users.get(inviter_id)
                        if not inviter:
                            await conn.rollback()
                            return {"success": False, "reason": "inviter_not_found"}

                        entitlements = rec.get("reward_entitlements")
                        if isinstance(entitlements, (str, bytes)):
                            entitlements = json.loads(entitlements)
                        grants = entitlements or {}
                        now = datetime.now(UTC).replace(tzinfo=None, microsecond=0)
                        inviter_details = await self._deduct_referral_entitlement(
                            cursor, inviter, grants.get("inviter"), int(rec.get("inviter_reward_days") or 0), now,
                        )
                        invitee_details = await self._deduct_referral_entitlement(
                            cursor, users.get(invitee_id), grants.get("invitee"), int(rec.get("invitee_reward_days") or 0), now,
                        )
                        audit = {
                            "legacy_untracked": not entitlements,
                            "inviter": inviter_details,
                            "invitee": invitee_details,
                        }
                        new_violations = int(inviter.get("referral_violation_count") or 0) + 1
                        freeze_flag = new_violations >= 3
                        await cursor.execute(
                            """UPDATE users SET referral_violation_count = %s,
                               referral_disabled = CASE WHEN %s THEN 1 ELSE referral_disabled END WHERE id = %s""",
                            (new_violations, freeze_flag, inviter_id),
                        )
                        await cursor.execute(
                            """UPDATE referral_records SET status = 'revoked', revoke_reason = %s, revoked_at = %s,
                               revoked_by = %s, revocation_details = %s WHERE id = %s""",
                            (str(reason or "风控作废")[:255], now, str(operator or "system")[:64],
                             json.dumps(audit), int(record_id)),
                        )
                    await conn.commit()
                    return {
                        "success": True,
                        "inviter_user_id": inviter_id,
                        "deducted_days": inviter_details["deducted_seconds"] / 86400,
                        "revocation_details": audit,
                        "violation_count": new_violations,
                        "referral_disabled": freeze_flag,
                    }
                except BaseException:
                    await conn.rollback()
                    raise
        except Exception as exc:
            logger.error("作废推荐记录失败 type=%s", type(exc).__name__)
            return {"success": False, "reason": "error"}

    async def list_user_referral_records(self, inviter_user_id: int, limit: int = 30) -> Dict[str, Any]:
        """按当前用户隔离查询邀请统计与流水明细。"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """
                        SELECT
                            COUNT(CASE WHEN status = 'rewarded' THEN 1 END) AS rewarded_count,
                            COUNT(CASE WHEN status IN ('rewarded', 'revoked') THEN 1 END) AS issued_count,
                            COALESCE(SUM(CASE WHEN status = 'rewarded' THEN inviter_reward_days ELSE 0 END), 0) AS total_reward_days
                        FROM referral_records
                        WHERE inviter_user_id = %s
                        """,
                        (int(inviter_user_id),),
                    )
                    stats = await cursor.fetchone() or {}
                    await cursor.execute(
                        """
                        SELECT r.id, r.status, r.inviter_reward_days, r.created_at, r.rewarded_at,
                               u.phone AS invitee_phone, u.username AS invitee_username
                        FROM referral_records r
                        LEFT JOIN users u ON u.id = r.invitee_user_id
                        WHERE r.inviter_user_id = %s
                        ORDER BY r.id DESC
                        LIMIT %s
                        """,
                        (int(inviter_user_id), int(limit)),
                    )
                    rows = await cursor.fetchall()
            return {
                "rewarded_count": int(stats.get("rewarded_count") or 0),
                "issued_count": int(stats.get("issued_count") or 0),
                "total_reward_days": int(stats.get("total_reward_days") or 0),
                "records": [dict(r) for r in rows],
            }
        except Exception as exc:
            logger.error("查询用户邀请记录失败 type=%s", type(exc).__name__)
            raise

    async def list_admin_referral_records(
        self,
        limit: int = 20,
        offset: int = 0,
        status: str = "",
        keyword: str = "",
        reward_ip: str = "",
    ) -> Dict[str, Any]:
        """管理员分页检索推荐流水。"""
        try:
            async with self.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    where = []
                    params: List[Any] = []
                    if status:
                        where.append("r.status = %s")
                        params.append(status)
                    if reward_ip:
                        where.append("r.reward_ip = %s")
                        params.append(reward_ip.strip())
                    if keyword:
                        kw = f"%{keyword.strip()}%"
                        where.append(
                            "(r.referral_code LIKE %s OR inv.username LIKE %s OR inv.phone LIKE %s OR ee.username LIKE %s OR ee.phone LIKE %s)"
                        )
                        params.extend([kw, kw, kw, kw, kw])
                    where_sql = f"WHERE {' AND '.join(where)}" if where else ""

                    await cursor.execute(
                        f"""
                        SELECT COUNT(*) AS total
                        FROM referral_records r
                        LEFT JOIN users inv ON inv.id = r.inviter_user_id
                        LEFT JOIN users ee ON ee.id = r.invitee_user_id
                        {where_sql}
                        """,
                        params,
                    )
                    total = int(((await cursor.fetchone()) or {}).get("total") or 0)

                    await cursor.execute(
                        f"""
                        SELECT r.*,
                               inv.username AS inviter_username, inv.phone AS inviter_phone,
                               inv.referral_disabled AS inviter_referral_disabled,
                               ee.username AS invitee_username, ee.phone AS invitee_phone, ee.is_active AS invitee_is_active
                        FROM referral_records r
                        LEFT JOIN users inv ON inv.id = r.inviter_user_id
                        LEFT JOIN users ee ON ee.id = r.invitee_user_id
                        {where_sql}
                        ORDER BY r.id DESC
                        LIMIT %s OFFSET %s
                        """,
                        [*params, int(limit), int(offset)],
                    )
                    rows = await cursor.fetchall()
            return {"total": total, "list": [dict(r) for r in rows]}
        except Exception as exc:
            logger.error("管理员查询推荐流水失败 type=%s", type(exc).__name__)
            return {"total": 0, "list": []}

"""
数据库管理模块
负责数据的存储和读取
"""
import mysql.connector
from mysql.connector import Error
import pandas as pd
import json
from datetime import datetime, date,timedelta
from typing import Optional, Dict, Any
import warnings
from db_config import DB_CONFIG


class DatabaseManager:
    """数据库管理类"""
    _instance = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super(DatabaseManager, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        warnings.warn("DatabaseManager is deprecated! Please use db_manager_async instead.", DeprecationWarning, stacklevel=2)
        self.config = DB_CONFIG

    def get_connection(self):
        """获取数据库连接"""
        try:
            connection = mysql.connector.connect(**self.config)
            connection.autocommit = True
            return connection
        except Error as e:
            print(f"数据库连接错误: {e}")
            return None

    def init_database(self):
        """初始化数据库和表结构"""
        try:
            # 创建数据库
            connection = mysql.connector.connect(
                host=self.config['host'],
                user=self.config['user'],
                password=self.config['password']
            )
            cursor = connection.cursor()
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS {self.config['database']} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
            cursor.close()
            connection.close()

            # 创建表
            connection = self.get_connection()
            if connection:
                cursor = connection.cursor()

                # 分时数据表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS index_intraday_data (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        index_name VARCHAR(50) NOT NULL,
                        trade_date DATE NOT NULL,
                        trade_time TIME NOT NULL,
                        open_price DECIMAL(10, 2),
                        high_price DECIMAL(10, 2),
                        low_price DECIMAL(10, 2),
                        close_price DECIMAL(10, 2),
                        volume BIGINT,
                        amount DECIMAL(15, 2),
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_index_datetime (index_name, trade_date, trade_time),
                        INDEX idx_index_date (index_name, trade_date)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)

                # QMT 专属分时数据表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS qmt_intraday_data (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        symbol VARCHAR(20) NOT NULL,
                        index_name VARCHAR(50),
                        trade_date DATE NOT NULL,
                        trade_time TIME NOT NULL,
                        open_price DECIMAL(12, 4),
                        high_price DECIMAL(12, 4),
                        low_price DECIMAL(12, 4),
                        close_price DECIMAL(12, 4),
                        volume BIGINT,
                        amount DECIMAL(20, 2),
                        period VARCHAR(10),
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_symbol_date_time (symbol, trade_date, trade_time, period),
                        INDEX idx_symbol_date (symbol, trade_date)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)

                # QMT 全市场指标表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS qmt_market_metrics (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        trade_date DATE NOT NULL,
                        trade_time DATETIME NOT NULL,
                        total_amount DECIMAL(20, 2),
                        up_count INT,
                        down_count INT,
                        flat_count INT,
                        limit_up_count INT,
                        limit_down_count INT,
                        sentiment_score DECIMAL(5, 2),
                        avg_limit_up_strength DECIMAL(10, 4),
                        distribution_json JSON,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_trade_datetime (trade_date, trade_time),
                        INDEX idx_trade_date (trade_date)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)

                # 市场涨跌分布表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS market_distribution (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        trade_date DATE NOT NULL,
                        trade_time DATETIME NOT NULL,
                        data_source VARCHAR(50),
                        total_stocks INT,
                        limit_down INT,
                        down_5_to_limit INT,
                        down_1_to_5 INT,
                        down_0_to_1 INT,
                        flat INT,
                        up_0_to_1 INT,
                        up_1_to_5 INT,
                        up_5_to_limit INT,
                        limit_up INT,
                        total_up INT,
                        total_down INT,
                        total_flat INT,
                        up_ratio DECIMAL(5, 2),
                        down_ratio DECIMAL(5, 2),
                        flat_ratio DECIMAL(5, 2),
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_trade_datetime (trade_date, trade_time),
                        INDEX idx_trade_date (trade_date)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)

                # 市场情绪表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS market_sentiment (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        trade_date DATE NOT NULL,
                        trade_time DATETIME NOT NULL,
                        data_source VARCHAR(50),
                        sentiment_score DECIMAL(5, 1),
                        yesterday_avg_change DECIMAL(10, 2),
                        max_continuous_board INT,
                        limit_up_count INT,
                        limit_down_count INT,
                        continuous_board_rate DECIMAL(5, 2),
                        bomb_rate DECIMAL(5, 2),
                        yesterday_up_count INT,
                        yesterday_down_count INT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_trade_datetime (trade_date, trade_time),
                        INDEX idx_trade_date (trade_date)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)

                # 涨跌停分时数据表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS limit_timeseries (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        trade_date DATE NOT NULL,
                        time_point TIME NOT NULL,
                        limit_up_count INT,
                        limit_down_count INT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_date_time (trade_date, time_point),
                        INDEX idx_trade_date (trade_date)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)

                # 涨停板统计数据表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS limit_board_statistics (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        trade_date DATE NOT NULL,
                        trade_time DATETIME NOT NULL,
                        data_source VARCHAR(50),
                        bomb_rate DECIMAL(5, 2),
                        seal_amount DECIMAL(15, 2),
                        max_board_stock VARCHAR(50),
                        max_board_count INT,
                        max_board_change DECIMAL(10, 2),
                        one_board INT,
                        two_board INT,
                        three_board INT,
                        high_board INT,
                        one_board_rate DECIMAL(5, 2),
                        two_board_rate DECIMAL(5, 2),
                        three_board_rate DECIMAL(5, 2),
                        high_board_rate DECIMAL(5, 2),
                        limit_up_count INT,
                        bomb_count INT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_trade_datetime (trade_date, trade_time),
                        INDEX idx_trade_date (trade_date)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)

                # 每日涨停股完整明细表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS limit_up_stocks (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        trade_date DATE NOT NULL,
                        trade_time DATETIME NOT NULL,
                        data_source VARCHAR(50),
                        code VARCHAR(20) NOT NULL,
                        name VARCHAR(50) NOT NULL,
                        latest_price DECIMAL(12, 2),
                        change_pct DECIMAL(10, 2),
                        first_limit_time VARCHAR(20),
                        last_limit_time VARCHAR(20),
                        open_times INT DEFAULT 0,
                        board_count INT DEFAULT 1,
                        limit_stat VARCHAR(100),
                        turnover_rate DECIMAL(10, 2),
                        amount DECIMAL(20, 2),
                        seal_amount DECIMAL(20, 2),
                        circulation_value DECIMAL(20, 2),
                        industry VARCHAR(100),
                        reason VARCHAR(500),
                        raw_json TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_limit_stock_date_code (trade_date, code),
                        INDEX idx_limit_trade_date (trade_date),
                        INDEX idx_limit_board_count (trade_date, board_count),
                        INDEX idx_limit_industry (trade_date, industry)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)
                
                # 打板效应数据表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS limit_board_effect (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        trade_date DATE NOT NULL,
                        trade_time DATETIME NOT NULL,
                        data_source VARCHAR(50),
                        non_yizi_count INT,
                        success_rate DECIMAL(5, 2),
                        profit_rate DECIMAL(10, 2),
                        comprehensive_score DECIMAL(5, 1),
                        dist_down_10 INT,
                        dist_down_8 INT,
                        dist_down_6 INT,
                        dist_down_4 INT,
                        dist_down_2 INT,
                        dist_flat INT,
                        dist_up_2 INT,
                        dist_up_4 INT,
                        dist_up_6 INT,
                        dist_up_8 INT,
                        dist_up_10 INT,
                        success_count INT,
                        total_count INT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_trade_datetime (trade_date, trade_time),
                        INDEX idx_trade_date (trade_date)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)

                # 热点题材板块数据表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS hot_sectors (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        trade_date DATE NOT NULL,
                        trade_time DATETIME NOT NULL,
                        data_source VARCHAR(50),
                        sector_name VARCHAR(100) NOT NULL,
                        concept_code VARCHAR(20),
                        avg_change DECIMAL(10, 2),
                        limit_up_count INT,
                        leader_stock VARCHAR(50),
                        leader_code VARCHAR(20),
                        leader_change DECIMAL(10, 2),
                        strength VARCHAR(20),
                        stock_count INT,
                        `rank` INT,
                        up_count INT,
                        down_count INT,
                        net_money_flow DECIMAL(20, 2),
                        turnover DECIMAL(20, 2),
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_trade_sector (trade_date, trade_time, sector_name),
                        INDEX idx_trade_date (trade_date),
                        INDEX idx_strength (strength),
                        INDEX idx_avg_change (avg_change)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)
                # 兼容旧表：尝试添加新字段（表已存在时字段会被忽略）
                new_cols = [
                    "ADD COLUMN concept_code VARCHAR(20) AFTER sector_name",
                    "ADD COLUMN `rank` INT AFTER stock_count",
                    "ADD COLUMN up_count INT AFTER `rank`",
                    "ADD COLUMN down_count INT AFTER up_count",
                    "ADD COLUMN net_money_flow DECIMAL(10, 2) AFTER down_count",
                    "ADD COLUMN turnover DECIMAL(10, 2) AFTER net_money_flow",
                ]
                for col in new_cols:
                    try:
                        cursor.execute(f"ALTER TABLE hot_sectors {col}")
                    except Exception:
                        pass  # 字段已存在则跳过

                # 兼容旧表：扩大资金字段精度（net_money_flow/turnover 可能存储亿级数值）
                for alter_sql in [
                    "MODIFY COLUMN net_money_flow DECIMAL(20, 2)",
                    "MODIFY COLUMN turnover DECIMAL(20, 2)",
                ]:
                    try:
                        cursor.execute(f"ALTER TABLE hot_sectors {alter_sql}")
                    except Exception:
                        pass

                # 概念板块每日完整快照（含多日涨跌幅 + 资金流）
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS concept_board_daily (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        trade_date DATE NOT NULL,
                        sector_code VARCHAR(20) NOT NULL,
                        sector_name VARCHAR(100) NOT NULL,
                        `rank` INT DEFAULT 0,
                        change_pct DECIMAL(10, 2) DEFAULT 0 COMMENT '今日涨跌幅',
                        five_day_change DECIMAL(10, 2) DEFAULT 0 COMMENT '5日涨跌幅',
                        ten_day_change DECIMAL(10, 2) DEFAULT 0 COMMENT '10日涨跌幅',
                        board_index DECIMAL(15, 2) DEFAULT 0 COMMENT '板块指数点位',
                        up_count INT DEFAULT 0 COMMENT '上涨家数',
                        down_count INT DEFAULT 0 COMMENT '下跌家数',
                        limit_up_count INT DEFAULT 0 COMMENT '涨停家数',
                        leader_stock VARCHAR(50) DEFAULT '',
                        leader_code VARCHAR(20) DEFAULT '',
                        leader_change DECIMAL(10, 2) DEFAULT 0,
                        laggard_stock VARCHAR(50) DEFAULT '' COMMENT '领跌股名称',
                        laggard_code VARCHAR(20) DEFAULT '' COMMENT '领跌股代码',
                        laggard_change DECIMAL(10, 2) DEFAULT 0 COMMENT '领跌股涨跌幅',
                        net_money_flow DECIMAL(20, 2) DEFAULT 0 COMMENT '今日主力净流入',
                        five_day_flow DECIMAL(20, 2) DEFAULT 0 COMMENT '5日主力净流入',
                        ten_day_flow DECIMAL(20, 2) DEFAULT 0 COMMENT '10日主力净流入',
                        stock_count INT DEFAULT 0 COMMENT '成分股数量',
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_date_code (trade_date, sector_code),
                        INDEX idx_trade_date (trade_date),
                        INDEX idx_change (trade_date, change_pct)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)

                # 板块领涨/领跌股明细表（前4+后4）
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS board_leader_stocks (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        trade_date DATE NOT NULL,
                        board_code VARCHAR(20) NOT NULL,
                        stock_code VARCHAR(20) NOT NULL,
                        stock_name VARCHAR(50) NOT NULL,
                        change_pct DECIMAL(10, 2) DEFAULT 0,
                        stock_type ENUM('leader', 'laggard') NOT NULL COMMENT 'leader=领涨股, laggard=领跌股',
                        sort_order TINYINT NOT NULL COMMENT '排序 1-4',
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_date_board_type_order (trade_date, board_code, stock_type, sort_order),
                        INDEX idx_date_board (trade_date, board_code)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)

                # 市场成交额和资金流向数据表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS market_volume_data (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        trade_date DATE NOT NULL,
                        trade_time DATETIME NOT NULL,
                        data_source VARCHAR(50),
                        sh_volume DECIMAL(15, 2),
                        sz_volume DECIMAL(15, 2),
                        total_volume DECIMAL(15, 2),
                        yesterday_volume DECIMAL(15, 2),
                        volume_change DECIMAL(15, 2),
                        volume_change_pct DECIMAL(10, 2),
                        sh_connect_net DECIMAL(15, 2),
                        sz_connect_net DECIMAL(15, 2),
                        north_net DECIMAL(15, 2),
                        main_net DECIMAL(15, 2),
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_trade_datetime (trade_date, trade_time),
                        INDEX idx_trade_date (trade_date)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)

                # 成交额趋势数据表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS volume_trend_data (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        trade_date DATE NOT NULL,
                        sh_volume DECIMAL(15, 2),
                        sz_volume DECIMAL(15, 2),
                        total_volume DECIMAL(15, 2),
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_trade_date (trade_date),
                        INDEX idx_trade_date (trade_date)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)

                # 新闻概览数据表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS news_overview (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        trade_date DATE NOT NULL,
                        total_count INT DEFAULT 0,
                        positive_count INT DEFAULT 0,
                        neutral_count INT DEFAULT 0,
                        negative_count INT DEFAULT 0,
                        positive_pct DECIMAL(5, 1) DEFAULT 0,
                        neutral_pct DECIMAL(5, 1) DEFAULT 0,
                        negative_pct DECIMAL(5, 1) DEFAULT 0,
                        keywords_json JSON,
                        top_negative_json JSON,
                        trend_json JSON,
                        update_time DATETIME,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_trade_date (trade_date),
                        INDEX idx_trade_date (trade_date)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)

                # 北向资金净流入数据表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS north_flow_data (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        trade_date DATE NOT NULL,
                        north_net DECIMAL(15, 4) DEFAULT 0,
                        sh_net DECIMAL(15, 4) DEFAULT 0,
                        sz_net DECIMAL(15, 4) DEFAULT 0,
                        north_buy DECIMAL(15, 4) DEFAULT 0,
                        north_sell DECIMAL(15, 4) DEFAULT 0,
                        data_source VARCHAR(50),
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_trade_date (trade_date),
                        INDEX idx_trade_date (trade_date)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)

                # 新闻列表数据表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS news_list (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        trade_date DATE NOT NULL,
                        title VARCHAR(500) NOT NULL,
                        content TEXT,
                        source VARCHAR(100),
                        publish_time VARCHAR(50),
                        url VARCHAR(500),
                        sentiment VARCHAR(20) DEFAULT 'neutral',
                        sentiment_score DECIMAL(5, 3) DEFAULT 0,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        INDEX idx_trade_date (trade_date),
                        INDEX idx_sentiment (sentiment),
                        UNIQUE KEY uk_title_date (title(200), trade_date)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)

                # 核心龙头表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS core_leader (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        trade_date DATE NOT NULL,
                        trade_time DATETIME NOT NULL,
                        `rank` INT DEFAULT 0,
                        code VARCHAR(20) NOT NULL,
                        name VARCHAR(50) NOT NULL,
                        change_pct DECIMAL(8, 2) DEFAULT 0,
                        board_count INT DEFAULT 1,
                        seal_time VARCHAR(20),
                        turnover DECIMAL(15, 2),
                        market_cap DECIMAL(15, 2),
                        turnover_rate DECIMAL(8, 2),
                        title_stats VARCHAR(100),
                        industry VARCHAR(100),
                        latest_price DECIMAL(10, 2),
                        is_yizi TINYINT(1) DEFAULT 0,
                        is_new_high TINYINT(1) DEFAULT 0,
                        score DECIMAL(5, 1) DEFAULT 0,
                        leader_type VARCHAR(20),
                        label VARCHAR(50),
                        theme VARCHAR(20),
                        total_limit_up INT DEFAULT 0,
                        review TEXT,
                        data_source VARCHAR(50) DEFAULT '东方财富',
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        INDEX idx_trade_date (trade_date),
                        INDEX idx_rank (trade_date, `rank`)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)

                #龙虎榜数据表
                cursor.execute("""
CREATE TABLE IF NOT EXISTS `lhb_detail` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `trade_date` DATE NOT NULL COMMENT '上榜日',
    `index` INT NOT NULL COMMENT '序号',
    `code` VARCHAR(20) NOT NULL COMMENT '股票代码',
    `name` VARCHAR(50) NOT NULL COMMENT '股票名称',
    `analysis` VARCHAR(500) DEFAULT NULL COMMENT '解读',
    `close_price` DECIMAL(10, 2) DEFAULT NULL COMMENT '收盘价',
    `change_pct` DECIMAL(10, 4) DEFAULT NULL COMMENT '涨跌幅(%)',
    `net_buy_amount` DECIMAL(20, 2) DEFAULT NULL COMMENT '龙虎榜净买额(元)',
    `buy_amount` DECIMAL(20, 2) DEFAULT NULL COMMENT '龙虎榜买入额(元)',
    `sell_amount` DECIMAL(20, 2) DEFAULT NULL COMMENT '龙虎榜卖出额(元)',
    `lhb_turnover` DECIMAL(20, 2) DEFAULT NULL COMMENT '龙虎榜成交额(元)',
    `market_turnover` DECIMAL(20, 2) DEFAULT NULL COMMENT '市场总成交额(元)',
    `net_buy_ratio` DECIMAL(10, 4) DEFAULT NULL COMMENT '净买额占总成交比(%)',
    `turnover_ratio` DECIMAL(10, 4) DEFAULT NULL COMMENT '成交额占总成交比(%)',
    `turnover_rate` DECIMAL(10, 4) DEFAULT NULL COMMENT '换手率(%)',
    `circulating_market_cap` DECIMAL(25, 2) DEFAULT NULL COMMENT '流通市值(元)',
    `reason` VARCHAR(500) DEFAULT NULL COMMENT '上榜原因',
    `post_1d` DECIMAL(10, 4) DEFAULT NULL COMMENT '上榜后1日涨幅(%)',
    `post_2d` DECIMAL(10, 4) DEFAULT NULL COMMENT '上榜后2日涨幅(%)',
    `post_5d` DECIMAL(10, 4) DEFAULT NULL COMMENT '上榜后5日涨幅(%)',
    `post_10d` DECIMAL(10, 4) DEFAULT NULL COMMENT '上榜后10日涨幅(%)',
    `buy_seats` JSON DEFAULT NULL COMMENT '买入席位',
    `sell_seats` JSON DEFAULT NULL COMMENT '卖出席位',
    `max_buy_amount` DECIMAL(20, 2) DEFAULT NULL COMMENT '最大买入金额',
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT '系统入库时间',
    -- 联合唯一键：防重过滤。一只股票在同一天可能因为多种原因(reason)多次上榜。
    UNIQUE KEY `uk_date_code_reason` (`trade_date`, `code`, `reason`(100)),
    INDEX `idx_trade_date` (`trade_date`),
    INDEX `idx_code` (`code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='龙虎榜每日明细数据表';
                """)

                # 龙虎榜营业部列表表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS `lhb_yyb_list` (
                        `id` INT AUTO_INCREMENT PRIMARY KEY,
                        `trade_date` DATE NOT NULL COMMENT '上榜日',
                        `yyb_code` VARCHAR(50) NOT NULL COMMENT '营业部代码',
                        `yyb_name` VARCHAR(100) NOT NULL COMMENT '营业部名称',
                        `buy_stock_count` INT DEFAULT 0 COMMENT '买入个股数',
                        `sell_stock_count` INT DEFAULT 0 COMMENT '卖出个股数',
                        `buy_amount` DECIMAL(20, 2) DEFAULT NULL COMMENT '买入总金额(元)',
                        `sell_amount` DECIMAL(20, 2) DEFAULT NULL COMMENT '卖出总金额(元)',
                        `net_amount` DECIMAL(20, 2) DEFAULT NULL COMMENT '总买卖净额(元)',
                        `buy_stocks` TEXT DEFAULT NULL COMMENT '买入股票',
                        `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT '系统入库时间',
                        UNIQUE KEY `uk_date_code` (`trade_date`, `yyb_code`),
                        INDEX `idx_trade_date` (`trade_date`),
                        INDEX `idx_yyb_name` (`yyb_name`)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='龙虎榜营业部列表数据表'
                """)

                # 龙虎榜营业部明细表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS `lhb_yyb_detail` (
                        `id` INT AUTO_INCREMENT PRIMARY KEY,
                        `trade_date` DATE NOT NULL COMMENT '交易日期',
                        `yyb_code` VARCHAR(50) NOT NULL COMMENT '营业部代码',
                        `yyb_name` VARCHAR(100) NOT NULL COMMENT '营业部名称',
                        `yyb_short_name` VARCHAR(50) DEFAULT NULL COMMENT '营业部简称',
                        `stock_code` VARCHAR(20) NOT NULL COMMENT '股票代码',
                        `stock_name` VARCHAR(50) DEFAULT NULL COMMENT '股票名称',
                        `change_pct` DECIMAL(10, 4) DEFAULT NULL COMMENT '涨跌幅(%)',
                        `buy_amount` DECIMAL(20, 2) DEFAULT NULL COMMENT '买入金额(元)',
                        `sell_amount` DECIMAL(20, 2) DEFAULT NULL COMMENT '卖出金额(元)',
                        `net_amount` DECIMAL(20, 2) DEFAULT NULL COMMENT '净额(元)',
                        `reason` VARCHAR(500) DEFAULT NULL COMMENT '上榜原因',
                        `post_1d` DECIMAL(10, 4) DEFAULT NULL COMMENT '上榜后1日涨幅(%)',
                        `post_2d` DECIMAL(10, 4) DEFAULT NULL COMMENT '上榜后2日涨幅(%)',
                        `post_3d` DECIMAL(10, 4) DEFAULT NULL COMMENT '上榜后3日涨幅(%)',
                        `post_5d` DECIMAL(10, 4) DEFAULT NULL COMMENT '上榜后5日涨幅(%)',
                        `post_10d` DECIMAL(10, 4) DEFAULT NULL COMMENT '上榜后10日涨幅(%)',
                        `post_20d` DECIMAL(10, 4) DEFAULT NULL COMMENT '上榜后20日涨幅(%)',
                        `post_30d` DECIMAL(10, 4) DEFAULT NULL COMMENT '上榜后30日涨幅(%)',
                        `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT '系统入库时间',
                        UNIQUE KEY `uk_date_code_stock_reason` (`trade_date`, `yyb_code`, `stock_code`, `reason`(100)),
                        INDEX `idx_trade_date` (`trade_date`),
                        INDEX `idx_yyb_code` (`yyb_code`),
                        INDEX `idx_stock_code` (`stock_code`)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='龙虎榜营业部明细数据表'
                """)

                # 人气排行榜表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS popularity_rank (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        trade_date DATE NOT NULL,
                        platform VARCHAR(10) NOT NULL COMMENT 'em=东方财富 ths=同花顺',
                        `rank` INT DEFAULT 0,
                        code VARCHAR(20) NOT NULL,
                        name VARCHAR(50) NOT NULL,
                        price DECIMAL(10, 2) DEFAULT 0,
                        change_pct DECIMAL(8, 2) DEFAULT 0,
                        change_amount DECIMAL(8, 2) DEFAULT 0,
                        hot_value VARCHAR(20),
                        concept VARCHAR(200),
                        reason VARCHAR(500),
                        board_status VARCHAR(50),
                        update_time DATETIME,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        INDEX idx_pop_date (trade_date, platform),
                        INDEX idx_pop_code (code)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)

                # 迁移：扩大 reason 字段 (从 VARCHAR(200) → VARCHAR(500))
                try:
                    cursor.execute("ALTER TABLE popularity_rank MODIFY reason VARCHAR(500)")
                except Exception:
                    pass

                # 概念映射缓存表 (股票代码→概念板块)
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS stock_concept_map (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        code VARCHAR(20) NOT NULL,
                        concept_name VARCHAR(100) NOT NULL,
                        update_date DATE NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uk_code_concept_date (code, concept_name, update_date),
                        INDEX idx_code (code),
                        INDEX idx_update_date (update_date)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)

                # 迁移旧索引：概念映射是按日期缓存的，唯一键必须包含 update_date
                try:
                    cursor.execute("ALTER TABLE stock_concept_map DROP INDEX uk_code_concept")
                except Exception:
                    pass
                try:
                    cursor.execute("ALTER TABLE stock_concept_map ADD UNIQUE KEY uk_code_concept_date (code, concept_name, update_date)")
                except Exception:
                    pass

                connection.commit()
                cursor.close()
                connection.close()
                return True
        except Error as e:
            print(f"初始化数据库错误: {e}")
            return False

    def save_intraday_data(self, index_name: str, df: pd.DataFrame) -> bool:
        """保存分时数据"""
        if df is None or df.empty:
            return False

        try:
            connection = self.get_connection()
            if not connection:
                return False

            cursor = connection.cursor()

            for _, row in df.iterrows():
                trade_datetime = pd.to_datetime(row['时间'])
                trade_date = trade_datetime.date()
                trade_time = trade_datetime.time()

                sql = """
                    INSERT INTO index_intraday_data 
                    (index_name, trade_date, trade_time, open_price, high_price, low_price, close_price, volume, amount)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                    open_price=VALUES(open_price), high_price=VALUES(high_price),
                    low_price=VALUES(low_price), close_price=VALUES(close_price),
                    volume=VALUES(volume), amount=VALUES(amount)
                """

                cursor.execute(sql, (
                    index_name, trade_date, trade_time,
                    float(row['开盘']), float(row['最高']), float(row['最低']), float(row['收盘']),
                    int(row['成交量']) if '成交量' in row else 0,
                    float(row['成交额']) if '成交额' in row else 0
                ))

            connection.commit()
            cursor.close()
            connection.close()
            return True
        except Error as e:
            print(f"保存分时数据错误: {e}")
            return False

    def save_qmt_intraday_data(self, symbol: str, index_name: str, df: pd.DataFrame, period: str = "1m") -> bool:
        """保存 QMT 专属分时数据"""
        if df is None or df.empty:
            return False

        try:
            connection = self.get_connection()
            if not connection:
                return False

            cursor = connection.cursor()

            for _, row in df.iterrows():
                trade_datetime = pd.to_datetime(row['时间'])
                trade_date = trade_datetime.date()
                trade_time = trade_datetime.time()

                sql = """
                    INSERT INTO qmt_intraday_data 
                    (symbol, index_name, trade_date, trade_time, open_price, high_price, low_price, close_price, volume, amount, period)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                    open_price=VALUES(open_price), high_price=VALUES(high_price),
                    low_price=VALUES(low_price), close_price=VALUES(close_price),
                    volume=VALUES(volume), amount=VALUES(amount)
                """

                cursor.execute(sql, (
                    symbol, index_name, trade_date, trade_time,
                    float(row['开盘']), float(row['最高']), float(row['最低']), float(row['收盘']),
                    int(row['成交量']) if '成交量' in row else 0,
                    float(row['成交额']) if '成交额' in row else 0,
                    period
                ))

            connection.commit()
            cursor.close()
            connection.close()
            return True
        except Error as e:
            print(f"保存 QMT 分时数据错误: {e}")
            return False

    def get_intraday_data(self, index_name: str, trade_date: date = None) -> Optional[pd.DataFrame]:
        """从数据库获取分时数据"""
        if trade_date is None:
            trade_date = datetime.now().date()

        try:
            connection = self.get_connection()
            if not connection:
                return None

            cursor = connection.cursor()
            query = """
                SELECT trade_date, trade_time, open_price, high_price, low_price, close_price, volume, amount
                FROM index_intraday_data
                WHERE index_name = %s AND trade_date = %s
                ORDER BY trade_time
            """

            cursor.execute(query, (index_name, trade_date))
            rows = cursor.fetchall()
            cursor.close()
            connection.close()

            if not rows:
                return None

            # 手动构建DataFrame
            df = pd.DataFrame(rows, columns=['trade_date', 'trade_time', 'open_price', 'high_price', 'low_price',
                                             'close_price', 'volume', 'amount'])

            # 转换为与API相同的格式 - 正确处理datetime格式
            datetime_strings = []
            for _, row in df.iterrows():
                date_str = str(row['trade_date'])
                time_str = str(row['trade_time'])
                # 确保时间格式正确
                if isinstance(row['trade_time'], timedelta):
                    # 如果是timedelta对象，转换为时间字符串
                    total_seconds = int(row['trade_time'].total_seconds())
                    hours = total_seconds // 3600
                    minutes = (total_seconds % 3600) // 60
                    seconds = total_seconds % 60
                    time_str = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
                datetime_str = f"{date_str} {time_str}"
                datetime_strings.append(datetime_str)

            df['时间'] = pd.to_datetime(datetime_strings)
            df['开盘'] = df['open_price']
            df['最高'] = df['high_price']
            df['最低'] = df['low_price']
            df['收盘'] = df['close_price']
            df['成交量'] = df['volume']
            df['成交额'] = df['amount']

            return df[['时间', '开盘', '最高', '最低', '收盘', '成交量', '成交额']]
        except Error as e:
            print(f"读取分时数据错误: {e}")
            return None

    def save_qmt_market_metrics(self, data: Dict[str, Any]) -> bool:
        """保存 QMT 全市场指标数据"""
        try:
            connection = self.get_connection()
            if not connection:
                return False

            cursor = connection.cursor()
            now = datetime.now()
            trade_date = now.date()
            trade_time = now

            import json

            sql = """
                INSERT INTO qmt_market_metrics 
                (trade_date, trade_time, total_amount, up_count, down_count, flat_count, 
                 limit_up_count, limit_down_count, sentiment_score, avg_limit_up_strength, distribution_json)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                total_amount=VALUES(total_amount), up_count=VALUES(up_count),
                down_count=VALUES(down_count), flat_count=VALUES(flat_count),
                limit_up_count=VALUES(limit_up_count), limit_down_count=VALUES(limit_down_count),
                sentiment_score=VALUES(sentiment_score), avg_limit_up_strength=VALUES(avg_limit_up_strength),
                distribution_json=VALUES(distribution_json)
            """

            cursor.execute(sql, (
                trade_date, trade_time,
                data['volume']['total_amount'],
                data['distribution']['up_count'],
                data['distribution']['down_count'],
                data['distribution']['flat_count'],
                data['sentiment']['limit_up_count'],
                data['sentiment']['limit_down_count'],
                data['sentiment']['sentiment_score'],
                data['sentiment']['avg_limit_up_strength'],
                json.dumps(data['distribution']['bins'])
            ))

            connection.commit()
            cursor.close()
            connection.close()
            return True
        except Error as e:
            print(f"保存 QMT 市场指标错误: {e}")
            return False

    def save_market_distribution(self, distribution: Dict[str, Any]) -> bool:
        """保存市场涨跌分布数据"""
        try:
            connection = self.get_connection()
            if not connection:
                return False

            cursor = connection.cursor()

            trade_datetime = datetime.strptime(distribution['date'], '%Y-%m-%d %H:%M:%S')
            trade_date = trade_datetime.date()

            sql = """
                INSERT INTO market_distribution 
                (trade_date, trade_time, data_source, total_stocks,
                 limit_down, down_5_to_limit, down_1_to_5, down_0_to_1, flat,
                 up_0_to_1, up_1_to_5, up_5_to_limit, limit_up,
                 total_up, total_down, total_flat,
                 up_ratio, down_ratio, flat_ratio)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                data_source=VALUES(data_source), total_stocks=VALUES(total_stocks),
                limit_down=VALUES(limit_down), down_5_to_limit=VALUES(down_5_to_limit),
                down_1_to_5=VALUES(down_1_to_5), down_0_to_1=VALUES(down_0_to_1),
                flat=VALUES(flat), up_0_to_1=VALUES(up_0_to_1),
                up_1_to_5=VALUES(up_1_to_5), up_5_to_limit=VALUES(up_5_to_limit),
                limit_up=VALUES(limit_up), total_up=VALUES(total_up),
                total_down=VALUES(total_down), total_flat=VALUES(total_flat),
                up_ratio=VALUES(up_ratio), down_ratio=VALUES(down_ratio),
                flat_ratio=VALUES(flat_ratio)
            """

            cursor.execute(sql, (
                trade_date, trade_datetime, distribution['data_source'], distribution['total_stocks'],
                distribution['limit_down'], distribution['down_5_to_limit'],
                distribution['down_1_to_5'], distribution['down_0_to_1'], distribution['flat'],
                distribution['up_0_to_1'], distribution['up_1_to_5'],
                distribution['up_5_to_limit'], distribution['limit_up'],
                distribution['total_up'], distribution['total_down'], distribution['total_flat'],
                distribution['up_ratio'], distribution['down_ratio'], distribution['flat_ratio']
            ))

            connection.commit()
            cursor.close()
            connection.close()
            return True
        except Error as e:
            print(f"保存市场分布数据错误: {e}")
            return False

    def get_market_distribution(self, trade_date: date = None) -> Optional[Dict[str, Any]]:
        """从数据库获取市场涨跌分布数据"""
        if trade_date is None:
            trade_date = datetime.now().date()

        try:
            connection = self.get_connection()
            if not connection:
                return None

            cursor = connection.cursor(dictionary=True)
            query = """
                SELECT * FROM market_distribution
                WHERE trade_date = %s
                ORDER BY trade_time DESC
                LIMIT 1
            """

            cursor.execute(query, (trade_date,))
            result = cursor.fetchone()
            cursor.close()
            connection.close()

            if result:
                # 确保数据类型转换，避免 Decimal 类型问题
                converted_result = {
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
                    'from_database': True
                }
                return converted_result
            return None
        except Error as e:
            print(f"读取市场分布数据错误: {e}")
            return None

    def save_market_sentiment(self, sentiment: Dict[str, Any]) -> bool:
        """保存市场情绪数据"""
        try:
            connection = self.get_connection()
            if not connection:
                return False

            cursor = connection.cursor()

            trade_datetime = datetime.strptime(sentiment['date'], '%Y-%m-%d %H:%M:%S')
            trade_date = trade_datetime.date()

            sql = """
                INSERT INTO market_sentiment 
                (trade_date, trade_time, data_source, sentiment_score,
                 yesterday_avg_change, max_continuous_board,
                 limit_up_count, limit_down_count,
                 continuous_board_rate, bomb_rate, yesterday_up_count, yesterday_down_count)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                data_source=VALUES(data_source), sentiment_score=VALUES(sentiment_score),
                yesterday_avg_change=VALUES(yesterday_avg_change),
                max_continuous_board=VALUES(max_continuous_board),
                limit_up_count=VALUES(limit_up_count), limit_down_count=VALUES(limit_down_count),
                continuous_board_rate=VALUES(continuous_board_rate),
                bomb_rate=VALUES(bomb_rate), yesterday_up_count=VALUES(yesterday_up_count),
                yesterday_down_count=VALUES(yesterday_down_count)
            """

            cursor.execute(sql, (
                trade_date, trade_datetime, sentiment['data_source'],
                sentiment['sentiment_score'], sentiment['yesterday_avg_change'],
                sentiment['max_continuous_board'], sentiment['limit_up_count'],
                sentiment['limit_down_count'], sentiment['continuous_board_rate'],
                sentiment['bomb_rate'], sentiment['yesterday_up_count'],
                sentiment['yesterday_down_count']
            ))

            connection.commit()
            cursor.close()
            connection.close()
            return True
        except Error as e:
            print(f"保存市场情绪数据错误: {e}")
            return False

    def get_market_sentiment(self, trade_date: date = None) -> Optional[Dict[str, Any]]:
        """从数据库获取市场情绪数据"""
        if trade_date is None:
            trade_date = datetime.now().date()

        try:
            connection = self.get_connection()
            if not connection:
                return None

            cursor = connection.cursor(dictionary=True)
            query = """
                SELECT * FROM market_sentiment
                WHERE trade_date = %s
                ORDER BY trade_time DESC
                LIMIT 1
            """

            cursor.execute(query, (trade_date,))
            result = cursor.fetchone()
            cursor.close()
            connection.close()

            if result:
                result['date'] = result['trade_time'].strftime('%Y-%m-%d %H:%M:%S')
                return result
            return None
        except Error as e:
            print(f"读取市场情绪数据错误: {e}")
            return None

    def save_limit_timeseries(self, timeseries_data: list, trade_date: date) -> bool:
        """保存涨跌停分时数据"""
        if not timeseries_data:
            return False

        try:
            connection = self.get_connection()
            if not connection:
                return False

            cursor = connection.cursor()

            for point in timeseries_data:
                time_str = point['time']
                time_obj = datetime.strptime(time_str, '%H:%M').time()

                sql = """
                    INSERT INTO limit_timeseries 
                    (trade_date, time_point, limit_up_count, limit_down_count, average_price, up_count, down_5_count)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                    limit_up_count=VALUES(limit_up_count),
                    limit_down_count=VALUES(limit_down_count),
                    average_price=VALUES(average_price),
                    up_count=VALUES(up_count),
                    down_5_count=VALUES(down_5_count)
                """

                cursor.execute(sql, (
                    trade_date, time_obj,
                    point['limit_up_count'], point['limit_down_count'],
                    point.get('average_price', 0), point.get('up_count', 0),
                    point.get('down_5_count', 0)
                ))

            connection.commit()
            return True
        except Error as e:
            print(f"保存涨跌停分时数据错误: {e}")
            return False
        finally:
            if 'cursor' in locals() and cursor:
                cursor.close()
            if 'connection' in locals() and connection:
                connection.close()

    def get_limit_timeseries(self, trade_date: date = None) -> list:
        """从数据库获取涨跌停分时数据"""
        if trade_date is None:
            trade_date = datetime.now().date()

        try:
            connection = self.get_connection()
            if not connection:
                return []

            cursor = connection.cursor(dictionary=True)
            query = """
                SELECT time_point, limit_up_count, limit_down_count, average_price, up_count, down_5_count
                FROM limit_timeseries
                WHERE trade_date = %s
                ORDER BY time_point
            """

            cursor.execute(query, (trade_date,))
            rows = cursor.fetchall()
            cursor.close()
            connection.close()

            result = []
            for row in rows:
                time_obj = row['time_point']
                if isinstance(time_obj, timedelta):
                    hours = time_obj.seconds // 3600
                    minutes = (time_obj.seconds % 3600) // 60
                    time_str = f"{hours:02d}:{minutes:02d}"
                else:
                    time_str = time_obj.strftime('%H:%M')

                result.append({
                    'time': time_str,
                    'limit_up_count': row['limit_up_count'],
                    'limit_down_count': row['limit_down_count'],
                    'average_price': float(row.get('average_price', 0)),
                    'up_count': row.get('up_count', 0),
                    'down_5_count': row.get('down_5_count', 0)
                })

            return result
        except Error as e:
            print(f"读取涨跌停分时数据错误: {e}")
            return []

    def save_limit_board_statistics(self, statistics: Dict[str, Any]) -> bool:
        """保存涨停板统计数据"""
        try:
            connection = self.get_connection()
            if not connection:
                return False

            cursor = connection.cursor()

            trade_datetime = datetime.strptime(statistics['date'], '%Y-%m-%d %H:%M:%S')
            trade_date = trade_datetime.date()

            sql = """
                INSERT INTO limit_board_statistics 
                (trade_date, trade_time, data_source, bomb_rate, seal_amount,
                 max_board_stock, max_board_count, max_board_change,
                 one_board, two_board, three_board, high_board,
                 one_board_rate, two_board_rate, three_board_rate, high_board_rate,
                 limit_up_count, bomb_count)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                data_source=VALUES(data_source), bomb_rate=VALUES(bomb_rate),
                seal_amount=VALUES(seal_amount), max_board_stock=VALUES(max_board_stock),
                max_board_count=VALUES(max_board_count), max_board_change=VALUES(max_board_change),
                one_board=VALUES(one_board), two_board=VALUES(two_board),
                three_board=VALUES(three_board), high_board=VALUES(high_board),
                one_board_rate=VALUES(one_board_rate), two_board_rate=VALUES(two_board_rate),
                three_board_rate=VALUES(three_board_rate), high_board_rate=VALUES(high_board_rate),
                limit_up_count=VALUES(limit_up_count), bomb_count=VALUES(bomb_count)
            """

            cursor.execute(sql, (
                trade_date, trade_datetime, statistics['data_source'],
                statistics['bomb_rate'], statistics['seal_amount'],
                statistics['max_board_stock'], statistics['max_board_count'],
                statistics['max_board_change'], statistics['one_board'],
                statistics['two_board'], statistics['three_board'], statistics['high_board'],
                statistics['one_board_rate'], statistics['two_board_rate'],
                statistics['three_board_rate'], statistics['high_board_rate'],
                statistics['limit_up_count'], statistics['bomb_count']
            ))

            connection.commit()
            cursor.close()
            connection.close()
            return True
        except Error as e:
            print(f"保存涨停板统计数据错误: {e}")
            return False

    def get_limit_board_statistics(self, trade_date: date = None) -> Optional[Dict[str, Any]]:
        """从数据库获取涨停板统计数据"""
        if trade_date is None:
            trade_date = datetime.now().date()

        try:
            connection = self.get_connection()
            if not connection:
                return None

            cursor = connection.cursor(dictionary=True)
            query = """
                SELECT * FROM limit_board_statistics
                WHERE trade_date = %s
                ORDER BY trade_time DESC
                LIMIT 1
            """

            cursor.execute(query, (trade_date,))
            result = cursor.fetchone()
            cursor.close()
            connection.close()

            if result:
                result['date'] = result['trade_time'].strftime('%Y-%m-%d %H:%M:%S')
                return result
            return None
        except Error as e:
            print(f"读取涨停板统计数据错误: {e}")
            return None

    def _ensure_limit_up_stocks_table(self, cursor) -> None:
        """确保每日涨停股完整明细表存在。"""
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS limit_up_stocks (
                id INT AUTO_INCREMENT PRIMARY KEY,
                trade_date DATE NOT NULL,
                trade_time DATETIME NOT NULL,
                data_source VARCHAR(50),
                code VARCHAR(20) NOT NULL,
                name VARCHAR(50) NOT NULL,
                latest_price DECIMAL(12, 2),
                change_pct DECIMAL(10, 2),
                first_limit_time VARCHAR(20),
                last_limit_time VARCHAR(20),
                open_times INT DEFAULT 0,
                board_count INT DEFAULT 1,
                limit_stat VARCHAR(100),
                turnover_rate DECIMAL(10, 2),
                amount DECIMAL(20, 2),
                seal_amount DECIMAL(20, 2),
                circulation_value DECIMAL(20, 2),
                industry VARCHAR(100),
                reason VARCHAR(500),
                raw_json TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_limit_stock_date_code (trade_date, code),
                INDEX idx_limit_trade_date (trade_date),
                INDEX idx_limit_board_count (trade_date, board_count),
                INDEX idx_limit_industry (trade_date, industry)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

    def save_limit_up_stocks(self, stocks: list, trade_date: date = None, replace: bool = True) -> bool:
        """保存每日涨停股完整明细。"""
        if trade_date is None:
            trade_date = datetime.now().date()

        try:
            connection = self.get_connection()
            if not connection:
                return False

            cursor = connection.cursor()
            self._ensure_limit_up_stocks_table(cursor)

            if replace:
                cursor.execute("DELETE FROM limit_up_stocks WHERE trade_date = %s", (trade_date,))

            now = datetime.now()
            sql = """
                INSERT INTO limit_up_stocks
                (trade_date, trade_time, data_source, code, name, latest_price, change_pct,
                 first_limit_time, last_limit_time, open_times, board_count, limit_stat,
                 turnover_rate, amount, seal_amount, circulation_value, industry, reason, raw_json)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                trade_time=VALUES(trade_time), data_source=VALUES(data_source),
                name=VALUES(name), latest_price=VALUES(latest_price), change_pct=VALUES(change_pct),
                first_limit_time=VALUES(first_limit_time), last_limit_time=VALUES(last_limit_time),
                open_times=VALUES(open_times), board_count=VALUES(board_count),
                limit_stat=VALUES(limit_stat), turnover_rate=VALUES(turnover_rate),
                amount=VALUES(amount), seal_amount=VALUES(seal_amount),
                circulation_value=VALUES(circulation_value), industry=VALUES(industry),
                reason=VALUES(reason), raw_json=VALUES(raw_json)
            """

            for item in stocks or []:
                raw = item.get("raw") if isinstance(item, dict) else None
                raw_json = json.dumps(raw, ensure_ascii=False, default=str) if raw else None
                cursor.execute(sql, (
                    trade_date,
                    item.get("trade_time") or now,
                    item.get("data_source", "东方财富"),
                    str(item.get("code", "")),
                    str(item.get("name", "")),
                    item.get("latest_price"),
                    item.get("change_pct"),
                    item.get("first_limit_time", ""),
                    item.get("last_limit_time", ""),
                    int(item.get("open_times", 0) or 0),
                    int(item.get("board_count", 1) or 1),
                    item.get("limit_stat", ""),
                    item.get("turnover_rate"),
                    item.get("amount"),
                    item.get("seal_amount"),
                    item.get("circulation_value"),
                    item.get("industry", ""),
                    item.get("reason", ""),
                    raw_json,
                ))

            connection.commit()
            cursor.close()
            connection.close()
            return True
        except Error as e:
            print(f"保存每日涨停股明细错误: {e}")
            return False

    def get_limit_up_stocks(self, trade_date: date = None) -> list:
        """从数据库读取每日涨停股完整明细。"""
        if trade_date is None:
            trade_date = datetime.now().date()

        try:
            connection = self.get_connection()
            if not connection:
                return []

            cursor = connection.cursor(dictionary=True)
            self._ensure_limit_up_stocks_table(cursor)
            query = """
                SELECT *
                FROM limit_up_stocks
                WHERE trade_date = %s
                ORDER BY board_count DESC, first_limit_time ASC, code ASC
            """
            cursor.execute(query, (trade_date,))
            rows = cursor.fetchall()
            cursor.close()
            connection.close()

            result = []
            for row in rows:
                item = dict(row)
                for key in ("latest_price", "change_pct", "turnover_rate", "amount", "seal_amount", "circulation_value"):
                    if item.get(key) is not None:
                        item[key] = float(item[key])
                item["date"] = str(item.get("trade_date", ""))
                result.append(item)
            return result
        except Error as e:
            print(f"读取每日涨停股明细错误: {e}")
            return []

    def save_limit_board_effect(self, effect: Dict[str, Any]) -> bool:
        """保存打板效应数据"""
        try:
            connection = self.get_connection()
            if not connection:
                return False

            cursor = connection.cursor()

            trade_datetime = datetime.strptime(effect['date'], '%Y-%m-%d %H:%M:%S')
            trade_date = trade_datetime.date()

            sql = """
                INSERT INTO limit_board_effect 
                (trade_date, trade_time, data_source, non_yizi_count,
                 success_rate, profit_rate, comprehensive_score,
                 dist_down_10, dist_down_8, dist_down_6, dist_down_4, dist_down_2,
                 dist_flat, dist_up_2, dist_up_4, dist_up_6, dist_up_8, dist_up_10,
                 success_count, total_count)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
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
                total_count=VALUES(total_count)
            """

            cursor.execute(sql, (
                trade_date, trade_datetime, effect['data_source'],
                effect['non_yizi_count'], effect['success_rate'],
                effect['profit_rate'], effect['comprehensive_score'],
                effect['dist_down_10'], effect['dist_down_8'], effect['dist_down_6'],
                effect['dist_down_4'], effect['dist_down_2'], effect['dist_flat'],
                effect['dist_up_2'], effect['dist_up_4'], effect['dist_up_6'],
                effect['dist_up_8'], effect['dist_up_10'],
                effect['success_count'], effect['total_count']
            ))

            connection.commit()
            cursor.close()
            connection.close()
            return True
        except Error as e:
            print(f"保存打板效应数据错误: {e}")
            return False

    def get_limit_board_effect(self, trade_date: date = None) -> Optional[Dict[str, Any]]:
        """从数据库获取打板效应数据"""
        if trade_date is None:
            trade_date = datetime.now().date()

        try:
            connection = self.get_connection()
            if not connection:
                return None

            cursor = connection.cursor(dictionary=True)
            query = """
                SELECT * FROM limit_board_effect
                WHERE trade_date = %s
                ORDER BY trade_time DESC
                LIMIT 1
            """

            cursor.execute(query, (trade_date,))
            result = cursor.fetchone()
            cursor.close()
            connection.close()

            if result:
                result['date'] = result['trade_time'].strftime('%Y-%m-%d %H:%M:%S')
                return result
            return None
        except Error as e:
            print(f"读取打板效应数据错误: {e}")
            return None

    def save_hot_sectors(self, sectors: list) -> bool:
        """保存热点题材板块数据（同一天同一板块只保留最新一条）"""
        if not sectors:
            return False

        try:
            connection = self.get_connection()
            if not connection:
                return False

            cursor = connection.cursor()

            # 先删除当天的旧数据，避免重复
            trade_date = datetime.strptime(sectors[0]['date'], '%Y-%m-%d %H:%M:%S').date()
            cursor.execute("DELETE FROM hot_sectors WHERE trade_date = %s AND data_source = '同花顺'", (trade_date,))

            for sector in sectors:
                trade_datetime = datetime.strptime(sector['date'], '%Y-%m-%d %H:%M:%S')

                sql = """
                    INSERT INTO hot_sectors
                    (trade_date, trade_time, data_source, sector_name, concept_code,
                     avg_change, limit_up_count,
                     leader_stock, leader_code, leader_change,
                     strength, stock_count, `rank`, up_count, down_count,
                     net_money_flow, turnover, main_inflow, main_outflow)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """

                cursor.execute(sql, (
                    trade_date, trade_datetime, sector['data_source'],
                    sector['sector_name'], sector.get('concept_code', ''),
                    sector['avg_change'], sector['limit_up_count'],
                    sector['leader_stock'], sector['leader_code'],
                    sector['leader_change'], sector['strength'],
                    sector['stock_count'], sector.get('rank', 0),
                    sector.get('up_count', 0), sector.get('down_count', 0),
                    sector.get('net_money_flow', 0), sector.get('turnover', 0),
                    sector.get('main_inflow', 0), sector.get('main_outflow', 0),
                ))

            connection.commit()
            cursor.close()
            connection.close()
            return True
        except Error as e:
            print(f"保存热点题材数据错误: {e}")
            return False

    def get_hot_sectors(self, trade_date: date = None, limit: int = 50) -> list:
        """从数据库获取热点题材板块数据"""
        if trade_date is None:
            trade_date = datetime.now().date()

        try:
            connection = self.get_connection()
            if not connection:
                return []

            cursor = connection.cursor(dictionary=True)
            query = """
                SELECT * FROM hot_sectors
                WHERE trade_date = %s
                ORDER BY avg_change DESC
                LIMIT %s
            """

            cursor.execute(query, (trade_date, limit))
            results = cursor.fetchall()
            cursor.close()
            connection.close()

            for result in results:
                result['date'] = result['trade_time'].strftime('%Y-%m-%d %H:%M:%S')
                # 转换 Decimal 到 float
                for key in ('avg_change', 'leader_change', 'net_money_flow', 'turnover'):
                    if key in result and result[key] is not None:
                        result[key] = float(result[key])

            return results
        except Error as e:
            print(f"读取热点题材数据错误: {e}")
            return []

    def save_market_volume_data(self, volume_data: Dict[str, Any]) -> bool:
        """保存市场成交额和资金流向数据"""
        try:
            import math

            connection = self.get_connection()
            if not connection:
                return False

            cursor = connection.cursor()

            trade_datetime = datetime.strptime(volume_data['date'], '%Y-%m-%d %H:%M:%S')
            trade_date = trade_datetime.date()

            # 清理NaN值，将NaN转换为None或0
            def clean_value(value, default=0):
                """清理数值，将NaN转换为默认值"""
                if value is None:
                    return default
                if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
                    return default
                return value

            sql = """
                INSERT INTO market_volume_data 
                (trade_date, trade_time, data_source, sh_volume, sz_volume, total_volume,
                 yesterday_volume, volume_change, volume_change_pct,
                 sh_connect_net, sz_connect_net, north_net, main_net)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                data_source=VALUES(data_source), sh_volume=VALUES(sh_volume),
                sz_volume=VALUES(sz_volume), total_volume=VALUES(total_volume),
                yesterday_volume=VALUES(yesterday_volume), volume_change=VALUES(volume_change),
                volume_change_pct=VALUES(volume_change_pct), sh_connect_net=VALUES(sh_connect_net),
                sz_connect_net=VALUES(sz_connect_net), north_net=VALUES(north_net),
                main_net=IF(VALUES(main_net) != 0, VALUES(main_net), main_net)
            """

            cursor.execute(sql, (
                trade_date, trade_datetime, volume_data['data_source'],
                clean_value(volume_data.get('sh_volume', 0)),
                clean_value(volume_data.get('sz_volume', 0)),
                clean_value(volume_data.get('total_volume', 0)),
                clean_value(volume_data.get('yesterday_volume', 0)),
                clean_value(volume_data.get('volume_change', 0)),
                clean_value(volume_data.get('volume_change_pct', 0)),
                clean_value(volume_data.get('sh_connect_net', 0)),
                clean_value(volume_data.get('sz_connect_net', 0)),
                clean_value(volume_data.get('north_net', 0)),
                clean_value(volume_data.get('main_net', 0))
            ))

            connection.commit()
            cursor.close()
            connection.close()
            return True
        except Error as e:
            print(f"保存市场成交额数据错误: {e}")
            return False

    def get_market_volume_data(self, trade_date: date = None) -> Optional[Dict[str, Any]]:
        """从数据库获取市场成交额和资金流向数据"""
        if trade_date is None:
            trade_date = datetime.now().date()

        try:
            connection = self.get_connection()
            if not connection:
                return None

            cursor = connection.cursor(dictionary=True)
            query = """
                SELECT * FROM market_volume_data
                WHERE trade_date = %s
                ORDER BY trade_time DESC
                LIMIT 1
            """

            cursor.execute(query, (trade_date,))
            result = cursor.fetchone()
            cursor.close()
            connection.close()

            if result:
                result['date'] = result['trade_time'].strftime('%Y-%m-%d %H:%M:%S')
                # 获取趋势数据
                result['trend_data'] = self.get_volume_trend_data(days=30)
                return result
            return None
        except Error as e:
            print(f"读取市场成交额数据错误: {e}")
            return None

    def save_volume_trend_data(self, trend_data: list) -> bool:
        """保存成交额趋势数据"""
        if not trend_data:
            print("  [FAIL] 趋势数据为空，无法保存")
            return False

        print(f"  → 开始保存 {len(trend_data)} 条趋势数据到数据库...")

        try:
            connection = self.get_connection()
            if not connection:
                print("  [FAIL] 数据库连接失败")
                return False

            cursor = connection.cursor()
            saved_count = 0

            for i, data_point in enumerate(trend_data):
                # 解析日期
                date_str = data_point.get('date', '')
                if not date_str:
                    print(f"    跳过第 {i + 1} 条数据：日期为空")
                    continue

                # 尝试不同的日期格式
                trade_date = None
                try:
                    # 尝试 YYYY-MM-DD 格式
                    if len(date_str) == 10 and '-' in date_str:
                        trade_date = datetime.strptime(date_str, '%Y-%m-%d').date()
                    # 尝试 MM/DD 格式（需要加上当前年份）
                    elif '/' in date_str:
                        current_year = datetime.now().year
                        trade_date = datetime.strptime(f"{current_year}/{date_str}", '%Y/%m/%d').date()
                    # 尝试其他格式
                    else:
                        # 尝试直接解析
                        trade_date = datetime.strptime(date_str, '%Y-%m-%d').date()
                except Exception as e:
                    print(f"    跳过第 {i + 1} 条数据：日期格式错误 '{date_str}' - {e}")
                    continue

                sql = """
                    INSERT INTO volume_trend_data 
                    (trade_date,sh_volume, sz_volume, total_volume)
                    VALUES (%s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                    sh_volume=VALUES(sh_volume),
                    sz_volume=VALUES(sz_volume), total_volume=VALUES(total_volume)
                """

                try:
                    cursor.execute(sql, (
                        trade_date,
                        data_point.get('sh_volume', 0),
                        data_point.get('sz_volume', 0),
                        data_point.get('total_volume', 0)
                    ))
                    saved_count += 1
                    print(f"    [OK] 保存 {trade_date}: 总成交额 {data_point.get('total_volume', 0):.2f}亿")
                except Exception as e:
                    print(f"    [FAIL] 保存第 {i + 1} 条数据失败: {e}")

            connection.commit()
            cursor.close()
            connection.close()

            print(f"  [OK] 成功保存 {saved_count}/{len(trend_data)} 条趋势数据")
            return saved_count > 0
        except Error as e:
            print(f"  [FAIL] 保存成交额趋势数据错误: {e}")
            return False

    def get_volume_trend_data(self, days: int = 30) -> list:
        """从数据库获取成交额趋势数据"""
        try:
            connection = self.get_connection()
            if not connection:
                return []

            cursor = connection.cursor(dictionary=True)
            query = """
                SELECT trade_date, sh_volume, sz_volume, total_volume
                FROM volume_trend_data
                ORDER BY trade_date DESC
                LIMIT %s
            """

            cursor.execute(query, (days,))
            rows = cursor.fetchall()
            cursor.close()
            connection.close()

            # 转换为与API相同的格式
            result = []
            for row in rows:
                result.append({
                    'date': row['trade_date'].strftime('%Y-%m-%d'),
                    'sh_volume': float(row['sh_volume']) if row['sh_volume'] else 0,
                    'sz_volume': float(row['sz_volume']) if row['sz_volume'] else 0,
                    'total_volume': float(row['total_volume']) if row['total_volume'] else 0
                })

            # 按日期正序排列
            result.reverse()
            return result
        except Error as e:
            print(f"读取成交额趋势数据错误: {e}")
            return []

    # ============================================================
    # 新闻相关数据库操作
    # ============================================================

    def save_news_overview(self, overview: Dict[str, Any], trade_date: date = None) -> bool:
        """保存新闻概览数据"""
        try:
            connection = self.get_connection()
            if not connection:
                return False

            cursor = connection.cursor()
            if trade_date is None:
                trade_date = datetime.now().date()

            import json

            sql = """
                INSERT INTO news_overview 
                (trade_date, total_count, positive_count, neutral_count, negative_count,
                 positive_pct, neutral_pct, negative_pct, keywords_json, top_negative_json, 
                 trend_json, update_time)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                total_count=VALUES(total_count), positive_count=VALUES(positive_count),
                neutral_count=VALUES(neutral_count), negative_count=VALUES(negative_count),
                positive_pct=VALUES(positive_pct), neutral_pct=VALUES(neutral_pct),
                negative_pct=VALUES(negative_pct), keywords_json=VALUES(keywords_json),
                top_negative_json=VALUES(top_negative_json), trend_json=VALUES(trend_json),
                update_time=VALUES(update_time)
            """

            cursor.execute(sql, (
                trade_date,
                overview.get('total_count', 0),
                overview.get('positive_count', 0),
                overview.get('neutral_count', 0),
                overview.get('negative_count', 0),
                overview.get('positive_pct', 0),
                overview.get('neutral_pct', 0),
                overview.get('negative_pct', 0),
                json.dumps(overview.get('keywords', []), ensure_ascii=False),
                json.dumps(overview.get('top_negative', []), ensure_ascii=False),
                json.dumps(overview.get('trend', []), ensure_ascii=False),
                datetime.now(),
            ))

            connection.commit()
            cursor.close()
            connection.close()
            return True
        except Error as e:
            print(f"保存新闻概览数据错误: {e}")
            return False

    def get_news_overview(self, trade_date: date = None) -> Optional[Dict[str, Any]]:
        """从数据库获取新闻概览数据"""
        if trade_date is None:
            trade_date = datetime.now().date()

        try:
            connection = self.get_connection()
            if not connection:
                return None

            cursor = connection.cursor(dictionary=True)
            query = """
                SELECT * FROM news_overview
                WHERE trade_date = %s
                LIMIT 1
            """

            cursor.execute(query, (trade_date,))
            result = cursor.fetchone()
            cursor.close()
            connection.close()

            if not result:
                return None

            import json

            # 解析JSON字段
            keywords_json = result.get('keywords_json', '[]')
            top_negative_json = result.get('top_negative_json', '[]')
            trend_json = result.get('trend_json', '[]')

            if isinstance(keywords_json, str):
                keywords = json.loads(keywords_json)
            else:
                keywords = keywords_json or []

            if isinstance(top_negative_json, str):
                top_negative = json.loads(top_negative_json)
            else:
                top_negative = top_negative_json or []

            if isinstance(trend_json, str):
                trend = json.loads(trend_json)
            else:
                trend = trend_json or []

            return {
                'total_count': int(result.get('total_count', 0)),
                'positive_count': int(result.get('positive_count', 0)),
                'neutral_count': int(result.get('neutral_count', 0)),
                'negative_count': int(result.get('negative_count', 0)),
                'positive_pct': float(result.get('positive_pct', 0)),
                'neutral_pct': float(result.get('neutral_pct', 0)),
                'negative_pct': float(result.get('negative_pct', 0)),
                'keywords': keywords,
                'top_negative': top_negative,
                'trend': trend,
                'update_time': str(result.get('update_time', '')),
                'from_database': True,
            }
        except Error as e:
            print(f"读取新闻概览数据错误: {e}")
            return None

    @staticmethod
    def _parse_date_from_publish_time(publish_time: str) -> date:
        """从 publish_time 字符串中解析日期"""
        if not publish_time:
            return datetime.now().date()
        publish_time = str(publish_time).strip()
        # 常见格式依次尝试
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%Y%m%d", "%Y/%m/%d %H:%M:%S", "%Y/%m/%d"):
            try:
                return datetime.strptime(publish_time, fmt).date()
            except ValueError:
                continue
        # 尝试截取前10个字符
        try:
            return datetime.strptime(publish_time[:10], "%Y-%m-%d").date()
        except Exception:
            pass
        return datetime.now().date()

    def save_news_list(self, news_list: list) -> bool:
        """保存新闻列表数据"""
        if not news_list:
            return False

        try:
            connection = self.get_connection()
            if not connection:
                return False

            cursor = connection.cursor()
            saved_count = 0

            for item in news_list:
                trade_date = self._parse_date_from_publish_time(item.get('publish_time', ''))
                sql = """
                    INSERT INTO news_list 
                    (trade_date, title, content, source, publish_time, url, sentiment, sentiment_score)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                    content=VALUES(content), source=VALUES(source),
                    publish_time=VALUES(publish_time), url=VALUES(url),
                    sentiment=VALUES(sentiment), sentiment_score=VALUES(sentiment_score)
                """

                try:
                    cursor.execute(sql, (
                        trade_date,
                        item.get('title', '')[:500],
                        item.get('content', ''),
                        item.get('source', ''),
                        item.get('publish_time', ''),
                        item.get('url', ''),
                        item.get('sentiment', 'neutral'),
                        item.get('sentiment_score', 0),
                    ))
                    saved_count += 1
                except Exception as e:
                    print(f"保存新闻条目失败: {e}")
                    continue

            connection.commit()
            cursor.close()
            connection.close()
            print(f"保存新闻列表完成: {saved_count}/{len(news_list)}")
            return saved_count > 0
        except Error as e:
            print(f"保存新闻列表数据错误: {e}")
            return False

    def get_news_list(self, trade_date: date = None, sentiment: str = None, keyword: str = None) -> list:
        """从数据库获取新闻列表"""
        if trade_date is None:
            trade_date = datetime.now().date()

        try:
            connection = self.get_connection()
            if not connection:
                return []

            cursor = connection.cursor(dictionary=True)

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

            cursor.execute(query, tuple(params))

            rows = cursor.fetchall()
            cursor.close()
            connection.close()

            result = []
            for row in rows:
                result.append({
                    'title': str(row.get('title', '')),
                    'content': str(row.get('content', '')),
                    'source': str(row.get('source', '')),
                    'publish_time': str(row.get('publish_time', '')),
                    'url': str(row.get('url', '')),
                    'sentiment': str(row.get('sentiment', 'neutral')),
                    'sentiment_score': float(row.get('sentiment_score', 0)),
                })

            return result
        except Error as e:
            print(f"读取新闻列表数据错误: {e}")
            return []

    def get_daily_sentiment_stats(self, target_date: date) -> Optional[Dict[str, Any]]:
        """从 news_list 表按日期统计当天情绪数据（trade_date 基于发布时间）"""
        try:
            connection = self.get_connection()
            if not connection:
                return None

            cursor = connection.cursor(dictionary=True)
            query = """
                SELECT
                    COUNT(*) AS total_count,
                    SUM(CASE WHEN sentiment = 'positive' THEN 1 ELSE 0 END) AS positive_count,
                    SUM(CASE WHEN sentiment = 'neutral' THEN 1 ELSE 0 END) AS neutral_count,
                    SUM(CASE WHEN sentiment = 'negative' THEN 1 ELSE 0 END) AS negative_count
                FROM news_list
                WHERE trade_date = %s
            """
            cursor.execute(query, (target_date,))
            row = cursor.fetchone()
            cursor.close()
            connection.close()

            if not row or int(row.get('total_count', 0)) == 0:
                return None

            total = int(row['total_count'])
            positive = int(row['positive_count'])
            neutral = int(row['neutral_count'])
            negative = int(row['negative_count'])

            return {
                'total_count': total,
                'positive_count': positive,
                'neutral_count': neutral,
                'negative_count': negative,
                'positive_pct': round(positive / total * 100, 1) if total > 0 else 0,
                'neutral_pct': round(neutral / total * 100, 1) if total > 0 else 0,
                'negative_pct': round(negative / total * 100, 1) if total > 0 else 0,
                'avg_sentiment_score': round((positive - negative) / total, 3) if total > 0 else 0.0,
            }
        except Error as e:
            print(f"获取 {target_date} 情绪统计失败: {e}")
            return None

    # ----------------------------------------------------------------
    #  北向资金净流入
    # ----------------------------------------------------------------

    def save_north_flow_data(self, flow_list: list) -> bool:
        """保存北向资金净流入数据（同一天覆盖）"""
        if not flow_list:
            return False

        try:
            connection = self.get_connection()
            if not connection:
                return False

            cursor = connection.cursor()

            # 收集所有需要覆盖的日期，先删除旧数据
            dates = set()
            for item in flow_list:
                d = item.get('trade_date', '')
                if d:
                    dates.add(d)

            for d in dates:
                cursor.execute("DELETE FROM north_flow_data WHERE trade_date = %s", (d,))

            for item in flow_list:
                d = item.get('trade_date', '')
                if not d:
                    continue
                sql = """
                    INSERT INTO north_flow_data
                    (trade_date, north_net, sh_net, sz_net, north_buy, north_sell, data_source)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                """
                cursor.execute(sql, (
                    d,
                    float(item.get('north_net', 0)),
                    float(item.get('sh_net', 0)),
                    float(item.get('sz_net', 0)),
                    float(item.get('north_buy', 0)),
                    float(item.get('north_sell', 0)),
                    item.get('data_source', ''),
                ))

            connection.commit()
            cursor.close()
            connection.close()
            return True
        except Error as e:
            print(f"保存北向资金数据错误: {e}")
            return False

    def get_north_flow_data(self, days: int = 30) -> list:
        """从数据库获取最近 N 天的北向资金数据"""
        try:
            connection = self.get_connection()
            if not connection:
                return []

            cursor = connection.cursor(dictionary=True)
            query = """
                SELECT * FROM north_flow_data
                ORDER BY trade_date DESC
                LIMIT %s
            """
            cursor.execute(query, (days,))
            rows = cursor.fetchall()
            cursor.close()
            connection.close()

            result = []
            for row in rows:
                result.append({
                    'trade_date': str(row.get('trade_date', '')),
                    'north_net': float(row.get('north_net', 0)),
                    'sh_net': float(row.get('sh_net', 0)),
                    'sz_net': float(row.get('sz_net', 0)),
                    'north_buy': float(row.get('north_buy', 0)),
                    'north_sell': float(row.get('north_sell', 0)),
                    'data_source': row.get('data_source', ''),
                })

            # 按日期正序返回
            result.sort(key=lambda x: x['trade_date'])
            return result
        except Error as e:
            print(f"读取北向资金数据错误: {e}")
            return []

    def save_core_leader(self, data: Dict[str, Any]) -> bool:
        """保存核心龙头数据（同一天覆盖）"""
        leaders = data.get("leaders", [])
        if not leaders:
            return False

        try:
            connection = self.get_connection()
            if not connection:
                return False

            cursor = connection.cursor()
            now = datetime.now()
            trade_date = now.date()

            # 先删除当天旧数据
            cursor.execute("DELETE FROM core_leader WHERE trade_date = %s", (trade_date,))

            for item in leaders:
                sql = """
                    INSERT INTO core_leader
                    (trade_date, trade_time, `rank`, code, name, change_pct, board_count,
                     seal_time, turnover, market_cap, turnover_rate, title_stats, industry,
                     latest_price, is_yizi, is_new_high, score, leader_type, label, theme,
                     total_limit_up, review, data_source)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """
                cursor.execute(sql, (
                    trade_date, now,
                    item.get("rank", 0),
                    item.get("code", ""),
                    item.get("name", ""),
                    float(item.get("change_pct", 0)),
                    int(item.get("board_count", 1)),
                    item.get("seal_time", ""),
                    float(item.get("turnover", 0)) if item.get("turnover") else 0,
                    float(item.get("market_cap", 0)) if item.get("market_cap") else 0,
                    float(item.get("turnover_rate", 0)) if item.get("turnover_rate") else 0,
                    item.get("title_stats", ""),
                    item.get("industry", ""),
                    float(item.get("latest_price", 0)) if item.get("latest_price") else 0,
                    1 if item.get("is_yizi") else 0,
                    1 if item.get("is_new_high") else 0,
                    float(item.get("score", 0)),
                    item.get("leader_type", ""),
                    item.get("label", ""),
                    item.get("theme", ""),
                    int(data.get("total_limit_up", 0)),
                    data.get("review", ""),
                    "东方财富",
                ))

            connection.commit()
            cursor.close()
            connection.close()
            return True
        except Error as e:
            print(f"保存核心龙头数据错误: {e}")
            return False

    def get_core_leader(self, trade_date: date = None) -> Optional[Dict[str, Any]]:
        """从数据库获取核心龙头数据"""
        if trade_date is None:
            trade_date = datetime.now().date()

        try:
            connection = self.get_connection()
            if not connection:
                return None

            cursor = connection.cursor(dictionary=True)
            query = """
                SELECT * FROM core_leader
                WHERE trade_date = %s
                ORDER BY `rank` ASC
            """
            cursor.execute(query, (trade_date,))
            rows = cursor.fetchall()
            cursor.close()
            connection.close()

            if not rows:
                return None

            leaders = []
            for row in rows:
                leaders.append({
                    "rank": row["rank"],
                    "code": row["code"],
                    "name": row["name"],
                    "change_pct": float(row["change_pct"]) if row["change_pct"] else 0,
                    "board_count": row["board_count"],
                    "seal_time": row.get("seal_time", ""),
                    "turnover": float(row["turnover"]) if row["turnover"] else None,
                    "market_cap": float(row["market_cap"]) if row["market_cap"] else None,
                    "turnover_rate": float(row["turnover_rate"]) if row["turnover_rate"] else None,
                    "title_stats": row.get("title_stats", ""),
                    "industry": row.get("industry", ""),
                    "latest_price": float(row["latest_price"]) if row["latest_price"] else None,
                    "is_yizi": bool(row.get("is_yizi", 0)),
                    "is_new_high": bool(row.get("is_new_high", 0)),
                    "score": float(row["score"]) if row["score"] else 0,
                    "leader_type": row.get("leader_type", ""),
                    "label": row.get("label", ""),
                    "theme": row.get("theme", ""),
                })

            return {
                "leaders": leaders,
                "review": rows[0].get("review", "") if rows else "",
                "total_limit_up": rows[0].get("total_limit_up", 0) if rows else 0,
                "update_time": rows[0].get("trade_time", "").strftime("%Y-%m-%d %H:%M:%S") if rows and rows[0].get(
                    "trade_time") else "",
            }
        except Error as e:
            print(f"读取核心龙头数据错误: {e}")
            return None

    # ── 概念映射缓存 ──────────────────────────────────────────

    def save_stock_concept_map(self, code_concept_map: dict) -> bool:
        """保存股票→概念板块映射 (先清空当日数据再批量写入)"""
        try:
            conn = self.get_connection()
            if not conn:
                return False
            cursor = conn.cursor()
            today = date.today()

            # 清理7天前的旧数据
            from datetime import timedelta
            cutoff = today - timedelta(days=7)
            cursor.execute("DELETE FROM stock_concept_map WHERE update_date < %s", (cutoff,))
            cursor.execute("DELETE FROM stock_concept_map WHERE update_date = %s", (today,))

            rows = []
            for code, concepts in code_concept_map.items():
                if not code or not concepts:
                    continue
                for c in concepts:
                    if c and str(c).strip():
                        rows.append((code, str(c).strip(), today))

            if rows:
                cursor.executemany(
                    "INSERT IGNORE INTO stock_concept_map (code, concept_name, update_date) VALUES (%s, %s, %s)",
                    rows
                )

            conn.commit()
            cursor.close()
            conn.close()
            return True
        except Error as e:
            print(f"保存概念映射错误: {e}")
            return False

    # ── 概念板块实时快照 ──────────────────────────────────────────

    def save_concept_board_snapshot(self, items: list, trade_date: date = None) -> bool:
        """
        保存概念板块实时行情快照（同一天覆盖）

        参数:
            items: [{sectorCode, sectorName, changePct, fiveDayChange, upCount, downCount,
                    stockCount, leaderStock, leaderCode, leaderChange, turnover, mainNetFlow}, ...]
            trade_date: 交易日，默认今天
        """
        if not items:
            return False

        if trade_date is None:
            trade_date = datetime.now().date()

        try:
            connection = self.get_connection()
            if not connection:
                return False

            cursor = connection.cursor()
            now = datetime.now()

            # 先删除当天旧数据
            cursor.execute("DELETE FROM hot_sectors WHERE trade_date = %s AND data_source = %s",
                           (trade_date, "concept_board_realtime"))

            for idx, item in enumerate(items):
                sql = """
                    INSERT INTO hot_sectors
                    (trade_date, trade_time, data_source, sector_name, concept_code,
                     avg_change, limit_up_count,
                     leader_stock, leader_code, leader_change,
                     strength, stock_count, `rank`, up_count, down_count,
                     net_money_flow, turnover, main_inflow, main_outflow)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """

                cursor.execute(sql, (
                    trade_date, now, "concept_board_realtime",
                    item.get("sectorName", ""),
                    item.get("sectorCode", ""),
                    item.get("changePct", 0),
                    int(item.get("limitUpCount", 0)),
                    item.get("leaderStock", ""),
                    item.get("leaderCode", ""),
                    item.get("leaderChange", 0),
                    item.get("strength", "轮动"),
                    int(item.get("stockCount", 0)),
                    idx + 1,  # rank = 排序序号
                    int(item.get("upCount", 0)),
                    int(item.get("downCount", 0)),
                    item.get("mainNetFlow", 0),
                    item.get("turnover", 0),
                    item.get("mainInflow", 0),
                    item.get("mainOutflow", 0),
                ))

            connection.commit()
            cursor.close()
            connection.close()
            print(f"概念板块实时快照保存完成: {len(items)} 条 ({trade_date})")
            return True
        except Error as e:
            print(f"保存概念板块实时快照失败: {e}")
            return False

    def get_concept_board_snapshot(self, trade_date: date = None, limit: int = 500) -> list:
        """
        从数据库获取概念板块实时行情快照

        参数:
            trade_date: 交易日，默认今天
            limit: 返回数量
        """
        if trade_date is None:
            trade_date = datetime.now().date()

        try:
            connection = self.get_connection()
            if not connection:
                return []

            cursor = connection.cursor(dictionary=True)
            query = """
                SELECT * FROM hot_sectors
                WHERE trade_date = %s AND data_source = 'concept_board_realtime'
                ORDER BY `rank` ASC
                LIMIT %s
            """
            cursor.execute(query, (trade_date, limit))
            rows = cursor.fetchall()
            cursor.close()
            connection.close()

            result = []
            for row in rows:
                result.append({
                    "sectorCode": str(row.get("concept_code", "")),
                    "sectorName": str(row.get("sector_name", "")),
                    "changePct": float(row.get("avg_change", 0)),
                    "fiveDayChange": 0,  # DB未存储，用实时API补
                    "upCount": int(row.get("up_count", 0)),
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
        except Error as e:
            print(f"读取概念板块实时快照失败: {e}")
            return []

    # ── 概念板块每日完整快照（含多日数据） ──────────────────────────

    def save_concept_board_daily(self, items: list, trade_date: date = None) -> bool:
        """保存概念板块每日完整快照（同一天覆盖）"""
        if not items:
            return False
        if trade_date is None:
            trade_date = datetime.now().date()

        try:
            connection = self.get_connection()
            if not connection:
                return False
            cursor = connection.cursor()

            # Remove DELETE statement to avoid concurrent transaction issues
            sql = """
                INSERT INTO concept_board_daily
                (trade_date, sector_code, sector_name, `rank`, change_pct, five_day_change,
                 ten_day_change, board_index, up_count, down_count, limit_up_count,
                 leader_stock, leader_code, leader_change,
                 laggard_stock, laggard_code, laggard_change,
                 net_money_flow, main_inflow, main_outflow,
                 five_day_flow, ten_day_flow, turnover, stock_count)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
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
                turnover=VALUES(turnover), stock_count=VALUES(stock_count)
            """
            for item in items:
                cursor.execute(sql, (
                    trade_date,
                    item.get("sectorCode", ""),
                    item.get("sectorName", ""),
                    item.get("rank", 0),
                    item.get("changePct", 0),
                    item.get("fiveDayChange", 0),
                    item.get("tenDayChange", 0),
                    item.get("boardIndex", 0),
                    item.get("upCount", 0),
                    item.get("downCount", 0),
                    item.get("limitUpCount", 0),
                    item.get("leaderStock", ""),
                    item.get("leaderCode", ""),
                    item.get("leaderChange", 0),
                    item.get("laggardStock", ""),
                    item.get("laggardCode", ""),
                    item.get("laggardChange", 0),
                    item.get("netMoneyFlow", 0),
                    item.get("mainInflow", 0),
                    item.get("mainOutflow", 0),
                    item.get("fiveDayFlow", 0),
                    item.get("tenDayFlow", 0),
                    item.get("turnover", 0),
                    item.get("stockCount", 0),
                ))

            connection.commit()
            cursor.close()
            connection.close()
            print(f"概念板块每日快照保存完成: {len(items)} 条 ({trade_date})")
            return True
        except Error as e:
            print(f"保存概念板块每日快照失败: {e}")
            return False

    def get_concept_board_daily(
        self, trade_date: date = None, window: str = "今日", limit: int = 500
    ) -> list:
        """从数据库获取概念板块每日快照，按 window 对应字段排序"""
        if trade_date is None:
            trade_date = datetime.now().date()

        sort_field = {
            "今日": "change_pct",
            "5日": "five_day_change",
            "10日": "ten_day_change",
        }.get(window, "change_pct")

        try:
            connection = self.get_connection()
            if not connection:
                return []
            cursor = connection.cursor(dictionary=True)
            query = f"""
                SELECT * FROM concept_board_daily
                WHERE trade_date = %s
                ORDER BY {sort_field} DESC
                LIMIT %s
            """
            cursor.execute(query, (trade_date, limit))
            rows = cursor.fetchall()
            cursor.close()
            connection.close()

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
                    "stockCount": int(row.get("stock_count", 0)),
                    "tradeDate": str(row.get("trade_date", "")),
                })
            return result
        except Error as e:
            print(f"读取概念板块每日快照失败: {e}")
            return []

    def get_concept_board_dates(self, limit: int = 60) -> list:
        """获取有概念板块数据的日期列表"""
        try:
            connection = self.get_connection()
            if not connection:
                return []
            cursor = connection.cursor()
            cursor.execute(
                "SELECT DISTINCT trade_date FROM concept_board_daily ORDER BY trade_date DESC LIMIT %s",
                (limit,),
            )
            dates = [str(row[0]) for row in cursor.fetchall()]
            cursor.close()
            connection.close()
            return dates
        except Error as e:
            print(f"获取概念板块日期列表失败: {e}")
            return []

    # ── 板块领涨/领跌股明细 ──────────────────────────────────────

    def save_board_leader_stocks(self, board_code: str, leader_stocks: list,
                                  laggard_stocks: list, trade_date: date = None) -> bool:
        """保存单个板块的领涨/领跌股（先删后插）"""
        if trade_date is None:
            trade_date = datetime.now().date()
        try:
            connection = self.get_connection()
            if not connection:
                return False
            cursor = connection.cursor()

            cursor.execute(
                "DELETE FROM board_leader_stocks WHERE trade_date = %s AND board_code = %s",
                (trade_date, board_code),
            )

            for i, s in enumerate(leader_stocks or []):
                cursor.execute(
                    "INSERT INTO board_leader_stocks (trade_date, board_code, stock_code, stock_name, change_pct, stock_type, sort_order) "
                    "VALUES (%s, %s, %s, %s, %s, 'leader', %s)",
                    (trade_date, board_code, s.get("code", ""), s.get("name", ""),
                     s.get("changePct", 0), i + 1),
                )

            for i, s in enumerate(laggard_stocks or []):
                cursor.execute(
                    "INSERT INTO board_leader_stocks (trade_date, board_code, stock_code, stock_name, change_pct, stock_type, sort_order) "
                    "VALUES (%s, %s, %s, %s, %s, 'laggard', %s)",
                    (trade_date, board_code, s.get("code", ""), s.get("name", ""),
                     s.get("changePct", 0), i + 1),
                )

            connection.commit()
            cursor.close()
            connection.close()
            return True
        except Error as e:
            print(f"保存板块领涨/领跌股失败 ({board_code}): {e}")
            return False

    def save_board_leader_stocks_batch(self, data_map: dict, trade_date: date = None) -> bool:
        """批量保存所有板块的领涨/领跌股"""
        if trade_date is None:
            trade_date = datetime.now().date()
        if not data_map:
            return False
        try:
            connection = self.get_connection()
            if not connection:
                return False
            cursor = connection.cursor()

            cursor.execute("DELETE FROM board_leader_stocks WHERE trade_date = %s", (trade_date,))
            rows = []

            for board_code, stocks in data_map.items():
                for i, s in enumerate(stocks.get("leaderStocks", []) or []):
                    rows.append((trade_date, board_code, s.get("code", ""),
                                 s.get("name", ""), s.get("changePct", 0),
                                 "leader", i + 1))
                for i, s in enumerate(stocks.get("laggardStocks", []) or []):
                    rows.append((trade_date, board_code, s.get("code", ""),
                                 s.get("name", ""), s.get("changePct", 0),
                                 "laggard", i + 1))

            if rows:
                cursor.executemany(
                    "INSERT INTO board_leader_stocks (trade_date, board_code, stock_code, stock_name, change_pct, stock_type, sort_order) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                    rows,
                )

            connection.commit()
            cursor.close()
            connection.close()
            print(f"板块领涨/领跌股批量保存: {len(rows)} 条 ({trade_date})")
            return True
        except Error as e:
            print(f"批量保存板块领涨/领跌股失败: {e}")
            return False

    def get_board_leader_stocks(self, trade_date: date = None, board_code: str = None) -> dict:
        """
        读取板块领涨/领跌股

        参数:
            trade_date: 交易日
            board_code: 指定板块代码返回 {leaderStocks:[], laggardStocks:[]}；
                       不指定返回 {board_code: {leaderStocks:[], laggardStocks:[]}}

        返回:
            dict
        """
        if trade_date is None:
            trade_date = datetime.now().date()
        try:
            connection = self.get_connection()
            if not connection:
                return {} if board_code else {}
            cursor = connection.cursor(dictionary=True)

            if board_code:
                cursor.execute(
                    "SELECT stock_code, stock_name, change_pct, stock_type, sort_order "
                    "FROM board_leader_stocks WHERE trade_date = %s AND board_code = %s "
                    "ORDER BY stock_type, sort_order",
                    (trade_date, board_code),
                )
                rows = cursor.fetchall()
                cursor.close()
                connection.close()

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
                cursor.execute(
                    "SELECT board_code, stock_code, stock_name, change_pct, stock_type, sort_order "
                    "FROM board_leader_stocks WHERE trade_date = %s "
                    "ORDER BY board_code, stock_type, sort_order",
                    (trade_date,),
                )
                rows = cursor.fetchall()
                cursor.close()
                connection.close()

                result = {}
                for row in rows:
                    bc = str(row["board_code"])
                    if bc not in result:
                        result[bc] = {"leaderStocks": [], "laggardStocks": []}
                    item = {"code": row["stock_code"], "name": row["stock_name"],
                            "changePct": float(row["change_pct"]) if row["change_pct"] else 0}
                    if row["stock_type"] == "leader":
                        result[bc]["leaderStocks"].append(item)
                    else:
                        result[bc]["laggardStocks"].append(item)
                return result
        except Error as e:
            print(f"读取板块领涨/领跌股失败: {e}")
            return {} if board_code else {}

    def get_stock_concept_map(self, code: str = None) -> dict:
        """
        获取股票→概念板块映射
        若指定 code 返回 {concept_name, ...} 集合
        若 code=None 返回完整 {code: [concept_name, ...]} 字典
        """
        try:
            conn = self.get_connection()
            if not conn:
                return {} if code else {}
            cursor = conn.cursor()

            today = date.today()
            if code:
                cursor.execute(
                    "SELECT concept_name FROM stock_concept_map WHERE code = %s AND update_date = %s",
                    (code, today)
                )
                result = {str(row[0]) for row in cursor.fetchall() if row[0]}
                cursor.close()
                conn.close()
                return result
            else:
                cursor.execute(
                    "SELECT code, concept_name FROM stock_concept_map WHERE update_date = %s ORDER BY code",
                    (today,)
                )
                result = {}
                for row in cursor.fetchall():
                    stock_code = str(row[0]) if row[0] else ""
                    concept_name = str(row[1]) if row[1] else ""
                    if stock_code and concept_name:
                        result.setdefault(stock_code, []).append(concept_name)
                cursor.close()
                conn.close()
                return result
        except Error as e:
            print(f"读取概念映射错误: {e}")
            return {} if code else {}

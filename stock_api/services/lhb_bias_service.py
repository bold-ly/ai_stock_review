import logging
import asyncio
import json
import traceback
from datetime import datetime
from collections import defaultdict
import akshare as ak

from stock_ai_system.db_manager_async import get_async_db
from stock_ai_system.concept_map_cache import load_concept_map

logger = logging.getLogger(__name__)

async def calculate_and_save_daily_bias(trade_date: str):
    """
    计算并保存每日的龙虎榜净额归因及机构偏向
    trade_date: "YYYY-MM-DD"
    """
    logger.info(f"开始计算 {trade_date} 的龙虎榜净额与机构净额偏向...")
    db = get_async_db()
    
    try:
        # 1. 提取 LHB Detail
        async with db.pool.acquire() as conn:
            async with conn.cursor() as cursor:
                await cursor.execute(
                    "SELECT code, name, net_buy_amount FROM lhb_detail WHERE trade_date = %s",
                    (trade_date,)
                )
                lhb_records = await cursor.fetchall()
                
        if not lhb_records:
            logger.warning(f"{trade_date} lhb_detail 无数据，跳过")
            return
            
        lhb_stocks = {str(row[0]): {"name": str(row[1]), "net_buy_amount": float(row[2] or 0)} for row in lhb_records}
        
        # 2. 提取同日的 limit_up_stocks
        async with db.pool.acquire() as conn:
            async with conn.cursor() as cursor:
                await cursor.execute(
                    "SELECT code FROM limit_up_stocks WHERE trade_date = %s",
                    (trade_date,)
                )
                zt_records = await cursor.fetchall()
                
        zt_pool_codes = {str(row[0]) for row in zt_records}
        
        # 3. 概念映射与净额归因
        concept_map = load_concept_map()
        sector_net_amounts = defaultdict(float)
        
        # 龙虎榜总绝对净买额 (元)
        total_lhb_net_abs = sum(abs(info["net_buy_amount"]) for info in lhb_stocks.values())
        
        for code, info in lhb_stocks.items():
            net_amount = info["net_buy_amount"]
            if code in zt_pool_codes:
                # 匹配成功，说明当天涨停
                concepts = concept_map.get(code, [])
                if concepts:
                    sector = concepts[0]
                    sector_net_amounts[sector] += net_amount
                else:
                    sector_net_amounts["其他(已匹配)"] += net_amount
            else:
                # 匹配失败
                sector_net_amounts["未匹配资金"] += net_amount
                
        # 归因排序处理 Top 4 板块，其余归为 其他(已匹配)
        YI = 100_000_000.0  # 转换为亿元
        
        exclude_keys = {"其他(已匹配)", "未匹配资金"}
        actual_sectors = {k: v for k, v in sector_net_amounts.items() if k not in exclude_keys}
        
        sorted_sectors = sorted(actual_sectors.items(), key=lambda x: abs(x[1]), reverse=True)
        top_n = 4
        top_sectors = sorted_sectors[:top_n]
        
        other_matched_amount = sum(v for k, v in sorted_sectors[top_n:]) + sector_net_amounts.get("其他(已匹配)", 0.0)
        
        final_sector_json = {}
        for k, v in top_sectors:
            final_sector_json[k] = round(v / YI, 4)
            
        if abs(other_matched_amount) > 0:
            final_sector_json["其他(已匹配)"] = round(other_matched_amount / YI, 4)
            
        unmatched = sector_net_amounts.get("未匹配资金", 0.0)
        if abs(unmatched) > 0:
            final_sector_json["未匹配资金"] = round(unmatched / YI, 4)
            
        # 4. 计算机构偏向
        ak_date = trade_date.replace("-", "")
        inst_net_amount = 0.0
        try:
            # 获取机构买卖每日明细
            jg_df = await asyncio.to_thread(ak.stock_lhb_jgmmtj_em, start_date=ak_date, end_date=ak_date)
            if jg_df is not None and not jg_df.empty:
                if "机构买入净额" in jg_df.columns:
                    inst_net_amount = float(jg_df["机构买入净额"].sum())
                elif "买入净额" in jg_df.columns:
                    inst_net_amount = float(jg_df["买入净额"].sum())
                elif "净额" in jg_df.columns:
                    inst_net_amount = float(jg_df["净额"].sum())
                # 注意单位问题。若 inst_net_amount 和 total_lhb_net_abs 单位差太大（例如一个是万，一个是元），我们自动识别
                if abs(inst_net_amount) > 0 and total_lhb_net_abs > 0:
                    ratio = abs(inst_net_amount) / total_lhb_net_abs
                    # 假如有万倍差距，纠正它
                    if ratio < 0.0001:
                        inst_net_amount *= 10000.0
                    elif ratio > 1000:
                        inst_net_amount /= 10000.0
        except Exception as e:
            logger.error(f"获取 {trade_date} 机构明细异常: {e}")
            
        bias_rate = 0.0
        if total_lhb_net_abs > 0:
            bias_rate = round((inst_net_amount / total_lhb_net_abs) * 100.0, 2)
            
        logger.info(f"{trade_date} 计算完毕: 偏向率 {bias_rate}%, 机构净额 {inst_net_amount}, 龙虎榜绝对总额 {total_lhb_net_abs}")
        
        # 5. 入库
        sector_json_str = json.dumps(final_sector_json, ensure_ascii=False)
        async with db.pool.acquire() as conn:
            async with conn.cursor() as cursor:
                await cursor.execute(
                    """
                    INSERT INTO lhb_bias_trend (trade_date, sector_json, inst_bias_rate)
                    VALUES (%s, %s, %s)
                    ON DUPLICATE KEY UPDATE 
                    sector_json=VALUES(sector_json), inst_bias_rate=VALUES(inst_bias_rate)
                    """,
                    (trade_date, sector_json_str, bias_rate)
                )
                await conn.commit()
                
        logger.info(f"{trade_date} 龙虎榜机构偏向数据已保存入库。")

    except Exception as e:
        logger.error(f"calculate_and_save_daily_bias 执行异常: {e}\n{traceback.format_exc()}")

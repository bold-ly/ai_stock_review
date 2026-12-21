import logging
import json
import traceback
from collections import defaultdict

from stock_ai_system.db_manager_async import get_async_db
from stock_ai_system.concept_map_cache import load_concept_map
from services.lhb_detail_service import deduplicate_lhb_stock_days
from services.lhb_jg_service import get_jg_daily_inst_net

logger = logging.getLogger(__name__)

async def calculate_and_save_daily_bias(trade_date: str):
    """
    计算并保存每日的龙虎榜净额归因及机构偏向
    trade_date: "YYYY-MM-DD"
    """
    logger.info(f"开始计算 {trade_date} 的龙虎榜净额与机构净额偏向...")
    db = get_async_db()
    
    try:
        inst_net_amount = await get_jg_daily_inst_net(trade_date)
        if inst_net_amount is None:
            logger.info("%s 机构龙虎榜尚未就绪，保留上次偏向归因", trade_date)
            return
        # 1. 提取 LHB Detail 并按 (trade_date, code) 披露口径去重，避免同日多原因重复/覆盖
        async with db.pool.acquire() as conn:
            async with conn.cursor() as cursor:
                await cursor.execute(
                    "SELECT trade_date, code, name, net_buy_amount, buy_amount, sell_amount, lhb_turnover, reason "
                    "FROM lhb_detail WHERE trade_date = %s",
                    (trade_date,)
                )
                lhb_records = await cursor.fetchall()
                
        if not lhb_records:
            logger.warning(f"{trade_date} lhb_detail 无数据，跳过")
            return

        raw_dicts = [
            {
                "trade_date": str(row[0]),
                "code": str(row[1]).zfill(6),
                "name": str(row[2]),
                "net_buy_amount": float(row[3]) if row[3] is not None else None,
                "buy_amount": float(row[4]) if row[4] is not None else None,
                "sell_amount": float(row[5]) if row[5] is not None else None,
                "lhb_turnover": float(row[6]) if row[6] is not None else None,
                "reason": row[7],
            }
            for row in lhb_records
        ]
        deduped = deduplicate_lhb_stock_days(raw_dicts)
        lhb_stocks = {
            item["code"]: {"name": item["name"], "net_buy_amount": float(item.get("net_buy_amount") or 0)}
            for item in deduped
        }
        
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
            
        # 4. 计算机构偏向，统一人民币元单位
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

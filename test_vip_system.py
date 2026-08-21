import asyncio
import logging
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), "stock_api"))
sys.path.append(os.path.join(os.path.dirname(__file__), "stock_api", "stock_ai_system"))

from datetime import datetime
from stock_ai_system.db_manager_async import AsyncDatabaseManager, get_async_db, init_async_db
from services.auth_service import AuthService
from services.vip_service import VipService

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("TEST")

async def run_tests():
    logger.info("初始化数据库...")
    await init_async_db()
    db = get_async_db()
    
    # 确保有 vip_cdks 表
    await db.init_database()
    
    auth_service = AuthService()
    
    logger.info("1. 测试卡密生成...")
    gen_res = await auth_service.generate_cdks(count=2, vip_level=3, duration_days=30)
    assert gen_res["success"], "卡密生成失败"
    codes = gen_res["data"]
    logger.info(f"生成成功，卡密: {codes}")
    
    logger.info("2. 创建测试用户...")
    # 用时间戳避免重复
    test_user = f"test_vip_{int(datetime.now().timestamp())}"
    await auth_service.register(test_user, "123456")
    
    logger.info("3. 测试卡密核销...")
    code_to_use = codes[0]
    redeem_res = await auth_service.redeem_cdk(test_user, code_to_use)
    assert redeem_res["success"], f"核销失败: {redeem_res['message']}"
    logger.info("核销成功！")
    
    logger.info("4. 验证用户VIP状态...")
    user_info = await auth_service.get_member_info(test_user)
    vip_level = user_info["data"]["vip_level"]
    assert vip_level == 3, f"VIP等级未更新，当前: {vip_level}"
    logger.info(f"验证成功，当前等级: VIP{vip_level}, 到期时间: {user_info['data']['validity']}")
    
    logger.info("5. 测试重复核销...")
    redeem_res_2 = await auth_service.redeem_cdk(test_user, code_to_use)
    assert not redeem_res_2["success"], "重复核销居然成功了，存在BUG"
    logger.info("重复核销被正确拦截。")
    
    logger.info("6. 测试节假日提权逻辑...")
    is_trading = await VipService.is_trading_day_cached()
    logger.info(f"今天是否是交易日: {is_trading}")
    if not is_trading:
        logger.info("今天是休市日，普通用户也会被提权到VIP3")
    else:
        logger.info("今天是交易日，无提权。")

    await db.close()
    logger.info("所有测试通过！")

if __name__ == "__main__":
    asyncio.run(run_tests())

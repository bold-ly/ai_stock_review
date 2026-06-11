import os

path = r'e:\ai_stock\stock_api\stock_ai_system\get_anomaly_data.py'
with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

methods_str = '''
async def build_anomaly_monitor_cache(db_manager):
    """
    后台任务: 并发拉取 10日频率榜、重点监控池、严重偏离监控卡片，并存入数据库缓存
    """
    logger.info("开始构建严重异动监控缓存...")
    import time
    start_time = time.time()
    
    date_str = datetime.now().strftime('%Y-%m-%d')
    
    # 1. 获取 10日频率榜
    try:
        radar_raw = fetch_radar_rank_from_api()
        if radar_raw:
            radar_data = transform_radar_rank(radar_raw)
            await db_manager.save_anomaly_cache(date_str, 'radar_rank', {
                'updateTime': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'list': radar_data
            })
    except Exception as e:
        logger.error(f"构建 radar_rank 缓存失败: {e}")

    # 2. 获取重点监控池
    try:
        pool_raw = fetch_monitor_pool_from_api("002")
        if pool_raw:
            pool_data = transform_monitor_pool(pool_raw)
            await db_manager.save_anomaly_cache(date_str, 'monitor_pool', pool_data)
    except Exception as e:
        logger.error(f"构建 monitor_pool 缓存失败: {e}")

    # 3. 获取严重偏离监控卡片 (重算)
    try:
        cards_data = fetch_severe_cards_data()
        if cards_data:
            await db_manager.save_anomaly_cache(date_str, 'severe_cards', cards_data)
    except Exception as e:
        logger.error(f"构建 severe_cards 缓存失败: {e}")
        
    logger.info(f"严重异动监控缓存构建完毕，耗时 {time.time()-start_time:.1f}s")
'''

if 'build_anomaly_monitor_cache' not in content:
    content = content.rstrip() + '\n\n' + methods_str + '\n'

with open(path, 'w', encoding='utf-8') as f:
    f.write(content)
print('Patched get_anomaly_data.py successfully!')

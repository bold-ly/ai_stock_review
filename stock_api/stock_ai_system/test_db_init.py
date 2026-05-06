"""
测试数据库初始化
"""
from db_manager import DatabaseManager

def test_database_init():
    """测试数据库初始化"""
    print("测试数据库初始化...")
    
    db_manager = DatabaseManager()
    
    # 初始化数据库
    if db_manager.init_database():
        print("✓ 数据库初始化成功")
        
        # 测试连接
        connection = db_manager.get_connection()
        if connection:
            cursor = connection.cursor()
            
            # 检查market_volume_data表是否存在
            cursor.execute("SHOW TABLES LIKE 'market_volume_data'")
            result = cursor.fetchone()
            
            if result:
                print("✓ market_volume_data表已创建")
                
                # 查看表结构
                cursor.execute("DESCRIBE market_volume_data")
                columns = cursor.fetchall()
                print("表结构:")
                for col in columns:
                    print(f"  {col[0]} - {col[1]}")
            else:
                print("✗ market_volume_data表未找到")
            
            cursor.close()
            connection.close()
        else:
            print("✗ 数据库连接失败")
    else:
        print("✗ 数据库初始化失败")

if __name__ == "__main__":
    test_database_init()
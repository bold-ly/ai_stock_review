"""
打板效应数据服务
"""
import sys
import os

# 添加stock_ai_system路径
current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, '../stock_ai_system')
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from datetime import datetime, date
from typing import Optional, Dict, Any

# 直接导入原有的函数
from get_limit_board_effect import (
    get_limit_board_effect,
    add_anti_crawler_delay
)

try:
    from db_manager import DatabaseManager
except ImportError:
    # 如果无法导入，创建一个简单的替代类
    class DatabaseManager:
        def __init__(self):
            pass
        
        def init_database(self):
            pass
        
        def get_limit_board_effect(self, trade_date=None):
            return None
        
        def save_limit_board_effect(self, data):
            return True


class LimitBoardEffectService:
    """打板效应数据服务类"""
    
    def __init__(self):
        self.db_manager = DatabaseManager()
        self.db_manager.init_database()
    
    def get_limit_board_effect(self, retry_count: int = 3, force_refresh: bool = False, trade_date: str = None) -> Optional[Dict[str, Any]]:
        """
        获取打板效应数据
        
        参数:
            retry_count: 重试次数
            force_refresh: 是否强制刷新数据
            trade_date: 指定交易日期
        
        返回:
            dict: 打板效应数据
        """
        # 如果指定了日期，从数据库获取
        if trade_date:
            try:
                date_obj = datetime.strptime(trade_date, '%Y-%m-%d').date()
                return self.db_manager.get_limit_board_effect(trade_date=date_obj)
            except Exception as e:
                print(f"获取指定日期打板效应数据失败: {e}")
                return None
        
        # 如果不强制刷新，先尝试从数据库获取今日数据
        if not force_refresh:
            existing_data = self.db_manager.get_limit_board_effect()
            if existing_data:
                return existing_data
        
        # 调用原有函数获取数据
        return get_limit_board_effect(retry_count)
    
    def get_limit_board_effect_summary(self, retry_count: int = 3, force_refresh: bool = False) -> Optional[Dict[str, Any]]:
        """
        获取打板效应摘要
        
        返回:
            dict: 打板效应摘要
        """
        effect_data = self.get_limit_board_effect(retry_count, force_refresh)
        if not effect_data:
            return None
        
        # 计算效应等级
        comprehensive_score = effect_data.get('comprehensive_score', 0)
        if comprehensive_score >= 80:
            effect_level = "极强"
            risk_level = "低"
        elif comprehensive_score >= 60:
            effect_level = "强"
            risk_level = "较低"
        elif comprehensive_score >= 40:
            effect_level = "中等"
            risk_level = "中等"
        elif comprehensive_score >= 20:
            effect_level = "弱"
            risk_level = "较高"
        else:
            effect_level = "极弱"
            risk_level = "高"
        
        # 构造开盘收益分布
        opening_distribution = {
            'down_10': effect_data.get('dist_down_10', 0),
            'down_8': effect_data.get('dist_down_8', 0),
            'down_6': effect_data.get('dist_down_6', 0),
            'down_4': effect_data.get('dist_down_4', 0),
            'down_2': effect_data.get('dist_down_2', 0),
            'flat': effect_data.get('dist_flat', 0),
            'up_2': effect_data.get('dist_up_2', 0),
            'up_4': effect_data.get('dist_up_4', 0),
            'up_6': effect_data.get('dist_up_6', 0),
            'up_8': effect_data.get('dist_up_8', 0),
            'up_10': effect_data.get('dist_up_10', 0)
        }
        
        # 生成分析文本
        success_rate = effect_data.get('success_rate', 0)
        profit_rate = effect_data.get('profit_rate', 0)
        analysis = f"打板成功率{success_rate:.1f}%，平均盈利率{profit_rate:.2f}%，综合评分{comprehensive_score:.1f}分，效应等级{effect_level}，操作风险{risk_level}"
        
        # 构造摘要数据
        summary = {
            'non_yizi_count': effect_data.get('non_yizi_count', 0),
            'success_rate': success_rate,
            'profit_rate': profit_rate,
            'comprehensive_score': comprehensive_score,
            'effect_level': effect_level,
            'risk_level': risk_level,
            'opening_distribution': opening_distribution,
            'analysis': analysis,
            'date': effect_data.get('date', '')
        }
        
        return summary
    
    def get_opening_distribution_analysis(self, retry_count: int = 3, force_refresh: bool = False) -> Optional[Dict[str, Any]]:
        """
        获取开盘收益分布分析
        
        返回:
            dict: 开盘收益分布分析数据
        """
        effect_data = self.get_limit_board_effect(retry_count, force_refresh)
        if not effect_data:
            return None
        
        # 计算各区间占比
        total_count = effect_data.get('total_count', 0)
        if total_count == 0:
            return None
        
        distribution_analysis = {
            'total_count': total_count,
            'distribution': {
                'down_10': {
                    'count': effect_data.get('dist_down_10', 0),
                    'rate': (effect_data.get('dist_down_10', 0) / total_count * 100) if total_count > 0 else 0,
                    'description': '大幅下跌，风险极高'
                },
                'down_8': {
                    'count': effect_data.get('dist_down_8', 0),
                    'rate': (effect_data.get('dist_down_8', 0) / total_count * 100) if total_count > 0 else 0,
                    'description': '明显下跌，风险较高'
                },
                'down_6': {
                    'count': effect_data.get('dist_down_6', 0),
                    'rate': (effect_data.get('dist_down_6', 0) / total_count * 100) if total_count > 0 else 0,
                    'description': '中度下跌，有一定风险'
                },
                'down_4': {
                    'count': effect_data.get('dist_down_4', 0),
                    'rate': (effect_data.get('dist_down_4', 0) / total_count * 100) if total_count > 0 else 0,
                    'description': '小幅下跌，风险可控'
                },
                'down_2': {
                    'count': effect_data.get('dist_down_2', 0),
                    'rate': (effect_data.get('dist_down_2', 0) / total_count * 100) if total_count > 0 else 0,
                    'description': '微幅下跌，接近平盘'
                },
                'flat': {
                    'count': effect_data.get('dist_flat', 0),
                    'rate': (effect_data.get('dist_flat', 0) / total_count * 100) if total_count > 0 else 0,
                    'description': '基本平盘，观望情绪'
                },
                'up_2': {
                    'count': effect_data.get('dist_up_2', 0),
                    'rate': (effect_data.get('dist_up_2', 0) / total_count * 100) if total_count > 0 else 0,
                    'description': '小幅上涨，情绪回暖'
                },
                'up_4': {
                    'count': effect_data.get('dist_up_4', 0),
                    'rate': (effect_data.get('dist_up_4', 0) / total_count * 100) if total_count > 0 else 0,
                    'description': '中度上涨，效应显现'
                },
                'up_6': {
                    'count': effect_data.get('dist_up_6', 0),
                    'rate': (effect_data.get('dist_up_6', 0) / total_count * 100) if total_count > 0 else 0,
                    'description': '明显上涨，效应较强'
                },
                'up_8': {
                    'count': effect_data.get('dist_up_8', 0),
                    'rate': (effect_data.get('dist_up_8', 0) / total_count * 100) if total_count > 0 else 0,
                    'description': '大幅上涨，效应强劲'
                },
                'up_10': {
                    'count': effect_data.get('dist_up_10', 0),
                    'rate': (effect_data.get('dist_up_10', 0) / total_count * 100) if total_count > 0 else 0,
                    'description': '涨停或接近涨停，效应极强'
                }
            },
            'date': effect_data.get('date', '')
        }
        
        return distribution_analysis
    
    def get_effect_from_db(self, trade_date: date = None) -> Optional[Dict[str, Any]]:
        """从数据库获取打板效应数据"""
        return self.db_manager.get_limit_board_effect(trade_date)
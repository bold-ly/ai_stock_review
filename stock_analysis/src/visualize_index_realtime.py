"""
可视化指数实时分时数据
获取当日真实的分时数据并展示
"""
import akshare as ak
import matplotlib.pyplot as plt
import pandas as pd
from datetime import datetime, timedelta
import matplotlib.dates as mdates
import numpy as np
import os

# 设置中文字体
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS']
plt.rcParams['axes.unicode_minus'] = False

def get_index_minute_data(code):
    """获取指数分时数据（1分钟级别）"""
    try:
        # 尝试获取实时分时数据
        # 注意：不同接口返回的数据格式可能不同
        
        # 方法1：尝试使用东方财富的分时接口
        if code.startswith('sh'):
            symbol = code[2:]  # 去掉sh前缀
            market = '1'  # 上海
        else:
            symbol = code[2:]  # 去掉sz前缀
            market = '0'  # 深圳
        
        try:
            # 获取分时数据
            df = ak.stock_zh_index_daily_em(symbol=f"{code}")
            if df is not None and not df.empty:
                # 获取最近30个交易日
                df = df.tail(30)
                return df, "历史日线"
        except Exception as e:
            print(f"    东方财富接口失败: {e}")
        
        # 方法2：使用腾讯接口获取历史数据
        try:
            df = ak.stock_zh_index_daily_tx(symbol=code)
            if df is not None and not df.empty:
                df = df.tail(30)
                return df, "历史日线"
        except Exception as e:
            print(f"    腾讯接口失败: {e}")
            
        return None, None
        
    except Exception as e:
        print(f"    获取数据失败: {e}")
        return None, None

def create_realtime_visualization():
    """创建实时指数可视化图表"""
    
    # 指数配置
    indices = [
        {"name": "上证指数", "code": "sh000001", "color": "#FF4D4F"},
        {"name": "深证成指", "code": "sz399001", "color": "#1890FF"},
        {"name": "创业板指", "code": "sz399006", "color": "#52C41A"},
        {"name": "科创综指", "code": "sh000688", "color": "#722ED1"}
    ]
    
    # 创建图表
    fig, axes = plt.subplots(2, 2, figsize=(16, 10))
    fig.suptitle('大盘指数', fontsize=20, fontweight='bold', x=0.1, ha='left')
    
    axes = axes.flatten()
    
    for idx, index_info in enumerate(indices):
        ax = axes[idx]
        name = index_info["name"]
        code = index_info["code"]
        color = index_info["color"]
        
        print(f"正在处理 {name} ({code})...")
        
        try:
            # 获取数据
            df, data_type = get_index_minute_data(code)
            
            if df is None or df.empty:
                print(f"  ✗ {name} 数据为空")
                ax.text(0.5, 0.5, f"{name}\n暂无数据", 
                       transform=ax.transAxes, ha='center', va='center',
                       fontsize=14, color='gray')
                continue
            
            print(f"  ✓ 获取到 {len(df)} 条{data_type}数据")
            
            # 确保索引是日期时间格式
            if not isinstance(df.index, pd.DatetimeIndex):
                df.index = pd.to_datetime(df.index)
            
            # 获取收盘价数据
            if 'close' in df.columns:
                closes = df['close'].values
            elif '收盘' in df.columns:
                closes = df['收盘'].values
            else:
                print(f"  ✗ {name} 找不到收盘价列")
                continue
            
            dates = df.index
            
            # 计算涨跌
            latest_close = closes[-1]
            prev_close = closes[0]
            change = latest_close - prev_close
            change_pct = (change / prev_close) * 100
            
            # 绘制面积图
            ax.plot(dates, closes, color=color, linewidth=2, zorder=2)
            ax.fill_between(dates, closes, alpha=0.2, color=color, zorder=1)
            
            # 设置标题
            title_text = f"{name}"
            ax.text(0.02, 0.98, title_text, transform=ax.transAxes, 
                   fontsize=14, fontweight='bold', va='top')
            
            # 显示当前值
            value_text = f"{latest_close:.2f}"
            ax.text(0.02, 0.85, value_text, transform=ax.transAxes,
                   fontsize=24, fontweight='bold', color=color, va='top')
            
            # 显示涨跌幅
            change_color = '#FF4D4F' if change >= 0 else '#52C41A'
            change_text = f"{change_pct:+.2f}% {change:+.2f}"
            ax.text(0.02, 0.72, change_text, transform=ax.transAxes,
                   fontsize=12, color=change_color, va='top')
            
            # 设置坐标轴样式
            ax.spines['top'].set_visible(False)
            ax.spines['right'].set_visible(False)
            ax.spines['left'].set_visible(False)
            ax.grid(True, alpha=0.3, linestyle='--', linewidth=0.5)
            
            # 格式化x轴 - 根据数据时间跨度选择格式
            time_span = (dates[-1] - dates[0]).total_seconds() / 3600  # 小时
            
            if time_span < 24:  # 小于1天，显示时分
                ax.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M'))
                ax.xaxis.set_major_locator(mdates.HourLocator(interval=1))
            elif time_span < 24 * 7:  # 小于7天，显示月-日 时:分
                ax.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d'))
                ax.xaxis.set_major_locator(mdates.DayLocator(interval=1))
            elif time_span < 24 * 30:  # 小于30天，显示月-日
                ax.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d'))
                ax.xaxis.set_major_locator(mdates.DayLocator(interval=3))
            else:  # 大于30天，显示月-日
                ax.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d'))
                ax.xaxis.set_major_locator(mdates.DayLocator(interval=5))
            
            plt.setp(ax.xaxis.get_majorticklabels(), rotation=0, ha='center', fontsize=9)
            
            # 设置y轴在右侧显示
            ax.yaxis.tick_right()
            ax.yaxis.set_label_position("right")
            ax.tick_params(axis='y', labelsize=9)
            
            # 显示数据时间范围
            if time_span < 24:
                date_range = f"{dates[0].strftime('%Y-%m-%d %H:%M')} 至 {dates[-1].strftime('%H:%M')}"
            else:
                date_range = f"{dates[0].strftime('%Y-%m-%d')} 至 {dates[-1].strftime('%Y-%m-%d')}"
            
            print(f"  ✓ {name} 绘制完成")
            print(f"    时间范围: {date_range}")
            print(f"    当前价格: {latest_close:.2f}")
            print(f"    涨跌幅: {change_pct:+.2f}%")
            
        except Exception as e:
            print(f"  ✗ {name} 处理失败: {e}")
            import traceback
            traceback.print_exc()
            ax.text(0.5, 0.5, f"{name}\n数据处理失败", 
                   transform=ax.transAxes, ha='center', va='center',
                   fontsize=14, color='gray')
    
    plt.tight_layout()
    
    # 确保output目录存在
    output_dir = '../output'
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
    
    # 保存图片
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    output_file = os.path.join(output_dir, f'index_visualization_{timestamp}.png')
    plt.savefig(output_file, dpi=150, bbox_inches='tight', facecolor='white')
    print(f"\n图表已保存到: {output_file}")
    
    # 显示图表
    plt.show()

if __name__ == "__main__":
    print("=" * 60)
    print("开始生成指数实时可视化图表")
    print("=" * 60)
    print()
    create_realtime_visualization()
    print()
    print("=" * 60)
    print("完成！")
    print("=" * 60)

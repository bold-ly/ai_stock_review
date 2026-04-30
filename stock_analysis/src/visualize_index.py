"""
可视化指数数据，生成类似图片的效果
"""
import akshare as ak
import matplotlib.pyplot as plt
import pandas as pd
from datetime import datetime, timedelta
import matplotlib.dates as mdates
import os

# 设置中文字体
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS']
plt.rcParams['axes.unicode_minus'] = False

def get_index_intraday_data(symbol):
    """获取指数分时数据（当日实时数据）"""
    try:
        # 使用腾讯的分时数据接口
        df = ak.stock_zh_index_daily_em(symbol=symbol)
        if df is not None and not df.empty:
            # 获取最近一个交易日的数据
            df = df.tail(1)
            return df
    except Exception as e:
        print(f"    腾讯接口失败: {e}")
    
    # 备用：尝试使用新浪分时接口
    try:
        df = ak.stock_zh_index_daily_tx(symbol=symbol)
        return df
    except Exception as e:
        print(f"    新浪接口失败: {e}")
        return None

def create_index_visualization():
    """创建指数可视化图表"""
    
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
        
        print(f"正在处理 {name}...")
        
        try:
            # 尝试获取分时数据
            df_minute = None
            
            # 方法1: 尝试东方财富分时接口
            try:
                df_minute = ak.stock_zh_index_daily_em(symbol=code)
                if df_minute is not None and not df_minute.empty:
                    # 获取最近30个交易日数据用于展示
                    df_minute = df_minute.tail(30)
                    print(f"  ✓ 使用东方财富接口，获取 {len(df_minute)} 条数据")
            except Exception as e:
                print(f"  东方财富接口失败: {e}")
            
            # 方法2: 如果方法1失败，使用腾讯接口
            if df_minute is None or df_minute.empty:
                try:
                    df_minute = ak.stock_zh_index_daily_tx(symbol=code)
                    if df_minute is not None and not df_minute.empty:
                        df_minute = df_minute.tail(30)
                        print(f"  ✓ 使用腾讯接口，获取 {len(df_minute)} 条数据")
                except Exception as e:
                    print(f"  腾讯接口失败: {e}")
            
            if df_minute is None or df_minute.empty:
                print(f"  ✗ {name} 数据为空")
                ax.text(0.5, 0.5, f"{name}\n暂无数据", 
                       transform=ax.transAxes, ha='center', va='center',
                       fontsize=14, color='gray')
                continue
            
            # 确保索引是日期时间格式
            if not isinstance(df_minute.index, pd.DatetimeIndex):
                df_minute.index = pd.to_datetime(df_minute.index)
            
            # 获取最新数据
            latest_close = df_minute['close'].iloc[-1]
            prev_close = df_minute['close'].iloc[0]
            change = latest_close - prev_close
            change_pct = (change / prev_close) * 100
            
            # 绘制面积图
            dates = df_minute.index
            closes = df_minute['close'].values
            
            ax.plot(dates, closes, color=color, linewidth=2)
            ax.fill_between(dates, closes, alpha=0.2, color=color)
            
            # 设置标题和数据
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
            
            # 设置坐标轴
            ax.spines['top'].set_visible(False)
            ax.spines['right'].set_visible(False)
            ax.spines['left'].set_visible(False)
            ax.grid(True, alpha=0.3, linestyle='--')
            
            # 格式化x轴 - 根据数据时间跨度选择格式
            time_span = (dates[-1] - dates[0]).days
            if time_span < 1:  # 小于1天，显示时分
                ax.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M'))
            elif time_span < 30:  # 小于30天，显示月-日
                ax.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d'))
            else:  # 大于30天，显示年-月
                ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
            
            # 自动调整x轴刻度
            ax.xaxis.set_major_locator(plt.MaxNLocator(6))
            plt.setp(ax.xaxis.get_majorticklabels(), rotation=0, ha='center')
            
            # 设置y轴在右侧显示
            ax.yaxis.tick_right()
            ax.yaxis.set_label_position("right")
            
            # 显示数据时间范围
            date_range = f"{dates[0].strftime('%Y-%m-%d')} 至 {dates[-1].strftime('%Y-%m-%d')}"
            print(f"  ✓ {name} 绘制完成 ({date_range})")
            
        except Exception as e:
            print(f"  ✗ {name} 处理失败: {e}")
            ax.text(0.5, 0.5, f"{name}\n数据获取失败", 
                   transform=ax.transAxes, ha='center', va='center',
                   fontsize=14, color='gray')
    
    plt.tight_layout()
    
    # 确保output目录存在
    output_dir = '../output'
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
    
    # 保存图片
    output_file = os.path.join(output_dir, 'index_visualization.png')
    plt.savefig(output_file, dpi=150, bbox_inches='tight', facecolor='white')
    print(f"\n图表已保存到: {output_file}")
    
    plt.show()

if __name__ == "__main__":
    print("开始生成指数可视化图表...\n")
    create_index_visualization()

"""
股票指数数据可视化 Streamlit 应用
展示上证指数、深证成指、创业板指、科创综指
"""
import streamlit as st
import akshare as ak
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime, timedelta
import time
import sys
import os

# 添加 src 目录到路径，以便导入 get_index_data
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))
from get_index_data import get_index_realtime

# 导入数据库管理器
try:
    from db_manager import DatabaseManager
    db_manager = DatabaseManager()
    db_manager.init_database()
    DB_ENABLED = True
except Exception as e:
    print(f"数据库初始化失败: {e}")
    DB_ENABLED = False




# ---------- 指数配置（全局，供多处使用） ----------
INDICES = {
    "上证指数": {"code": "sh000001", "em_code": "000001", "color": "#e84b4b"},
    "深证成指": {"code": "sz399001", "em_code": "399001", "color": "#1677ff"},
    "创业板指": {"code": "sz399006", "em_code": "399006", "color": "#52c41a"},
    "科创综指": {"code": "sh000688", "em_code": "000688", "color": "#722ed1"},
}

# 页面配置
st.set_page_config(
    page_title="中国股市指数监控",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 自定义CSS样式
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
        text-align: center;
        padding: 1rem 0;
        border-bottom: 3px solid #1f77b4;
        margin-bottom: 2rem;
    }
    .metric-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1.5rem;
        border-radius: 10px;
        color: white;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
    }
    .metric-up {
        color: #ff4444;
        font-weight: bold;
    }
    .metric-down {
        color: #00C851;
        font-weight: bold;
    }
    .stTabs [data-baseweb="tab-list"] {
        gap: 2rem;
    }
    .stTabs [data-baseweb="tab"] {
        height: 3rem;
        padding: 0 2rem;
        font-size: 1.1rem;
    }
    /* 指数切换按钮行 */
    .index-btn-row {
        display: flex;
        gap: 8px;
        margin-bottom: 16px;
    }
</style>
""", unsafe_allow_html=True)


# ================================================================
#  数据获取
# ================================================================

@st.cache_data(ttl=60)   # 分时数据 1 分钟缓存
def get_intraday_data(em_code: str, name: str) -> pd.DataFrame | None:
    """获取今日分时数据（1 分钟 K 线），横跨 09:30-15:00。"""
    today = datetime.now().strftime("%Y-%m-%d")
    start_dt = f"{today} 09:30:00"
    end_dt   = f"{today} 15:00:00"
    try:
        df = ak.index_zh_a_hist_min_em(
            symbol=em_code,
            period="1",
            start_date=start_dt,
            end_date=end_dt,
        )
        if df is None or df.empty:
            if DB_ENABLED:
                return db_manager.get_intraday_data(name, datetime.now().date())
            return None
        df["时间"] = pd.to_datetime(df["时间"])
        df = df.sort_values("时间").reset_index(drop=True)
        if DB_ENABLED:
            db_manager.save_intraday_data(name, df)
        return df
    except Exception as e:
        if DB_ENABLED:
            return db_manager.get_intraday_data(name, datetime.now().date())
        st.warning(f"获取 {name} 分时数据失败: {e}")
        return None


@st.cache_data(ttl=300)   # 日线数据 5 分钟缓存
def get_daily_data(code: str, name: str) -> pd.DataFrame | None:
    """获取指数历史日线数据。"""
    try:
        df = ak.stock_zh_index_daily_tx(symbol=code)
        if df is not None and not df.empty:
            # date 列转为 datetime 并设为索引，避免横坐标显示为整数序号
            df["date"] = pd.to_datetime(df["date"])
            df = df.set_index("date")
            df.index.name = "date"
            if DB_ENABLED:
                db_manager.save_daily_data(name, df)
            return df
        if DB_ENABLED:
            return db_manager.get_daily_data(name, days=365)
        return None
    except Exception as e:
        if DB_ENABLED:
            return db_manager.get_daily_data(name, days=365)
        st.warning(f"获取 {name} 日线数据失败: {e}")
        return None

def calculate_change(df):
    """计算涨跌幅和涨跌额（日线 DataFrame）"""
    if df is None or df.empty or len(df) < 2:
        return 0, 0
    latest_close = df['close'].iloc[-1]
    prev_close   = df['close'].iloc[-2]
    change       = latest_close - prev_close
    change_pct   = (change / prev_close) * 100
    return change, change_pct


def intraday_change(df_intraday: pd.DataFrame, df_daily: pd.DataFrame | None):
    """用昨日收盘价计算今日分时的涨跌。"""
    if df_intraday is None or df_intraday.empty:
        return 0, 0
    latest = df_intraday["收盘"].iloc[-1]
    # 昨日收盘：取日线数据中日期早于今日的最后一条
    prev_close = None
    if df_daily is not None and not df_daily.empty:
        today = pd.Timestamp(datetime.now().date())
        past = df_daily[df_daily.index < today]
        if not past.empty:
            prev_close = past["close"].iloc[-1]
        elif len(df_daily) >= 2:
            # 日线数据全是今日及以后，取倒数第二条兜底
            prev_close = df_daily["close"].iloc[-2]
    if prev_close is None:
        prev_close = df_intraday["开盘"].iloc[0]
    change     = latest - prev_close
    change_pct = (change / prev_close) * 100 if prev_close else 0
    return change, change_pct


# ================================================================
#  分时图
# ================================================================

# A 股交易时段：上午 09:30-11:30，下午 13:00-15:00
AM_START  = "09:30"
AM_END    = "11:30"
PM_START  = "13:00"
PM_END    = "15:00"


def _trading_minutes() -> list[str]:
    """生成完整交易日的分钟序列（字符串 HH:MM）。"""
    slots = []
    for h in range(9, 12):
        start_m = 30 if h == 9 else 0
        end_m   = 30 if h == 11 else 60
        for m in range(start_m, end_m):
            slots.append(f"{h:02d}:{m:02d}")
    for h in range(13, 15):
        for m in range(0, 60):
            slots.append(f"{h:02d}:{m:02d}")
    slots.append("15:00")
    return slots


def create_intraday_chart(df: pd.DataFrame, name: str, color: str,
                          prev_close: float | None = None) -> go.Figure:
    """
    绘制今日分时面积图，完全还原图例样式：
    - X 轴只显示 09:30 / 11:30 / 15:00 三个刻度
    - 午休缺口被隐藏（使用虚拟连续坐标）
    - 昨收虚线参考线
    - 面积填充
    """
    if df is None or df.empty:
        fig = go.Figure()
        fig.update_layout(title=f"{name} 暂无今日数据", height=320)
        return fig

    # ---- 构造连续 X 轴（去除午休间隔） ----
    all_slots  = _trading_minutes()          # 标准交易分钟序列（字符串）
    slot_index = {s: i for i, s in enumerate(all_slots)}

    time_strs = df["时间"].dt.strftime("%H:%M").tolist()
    x_idx     = [slot_index.get(t) for t in time_strs]   # 连续整数坐标
    y_vals    = df["收盘"].tolist()

    # 过滤掉未能映射的点（不在交易时段的数据）
    pairs = [(xi, yi) for xi, yi in zip(x_idx, y_vals) if xi is not None]
    if not pairs:
        fig = go.Figure()
        fig.update_layout(title=f"{name} 暂无交易数据", height=320)
        return fig
    x_clean, y_clean = zip(*pairs)

    # ---- 涨跌色（相比昨收） ----
    fill_color = f"rgba({int(color[1:3],16)},{int(color[3:5],16)},{int(color[5:7],16)},0.12)"
    line_color = color

    fig = go.Figure()

    # 昨收参考线
    if prev_close is not None:
        fig.add_hline(
            y=prev_close,
            line_dash="dot",
            line_color="#aaaaaa",
            line_width=1,
            annotation_text=f"昨收 {prev_close:.2f}",
            annotation_position="right",
            annotation_font_size=11,
            annotation_font_color="#999",
        )

    # 面积折线
    fig.add_trace(go.Scatter(
        x=list(x_clean),
        y=list(y_clean),
        mode="lines",
        line=dict(color=line_color, width=1.5, shape="spline", smoothing=0.3),
        fill="tozeroy",
        fillcolor=fill_color,
        hovertemplate="%{customdata}<br>%{y:.2f}<extra></extra>",
        customdata=[df["时间"].dt.strftime("%H:%M").tolist()[i]
                    for i, (xi, _) in enumerate(zip(x_idx, y_vals)) if xi is not None],
    ))

    # ---- X 轴刻度：只标 09:30 / 11:30 / 15:00 ----
    tick_labels = {"09:30": "09:30", "11:30": "11:30", "15:00": "15:00"}
    tickvals = [slot_index[t] for t in tick_labels if t in slot_index]
    ticktext = [tick_labels[t] for t in tick_labels if t in slot_index]

    # Y 轴范围
    y_min = min(y_clean)
    y_max = max(y_clean)
    y_pad = (y_max - y_min) * 0.15 or y_min * 0.005

    fig.update_layout(
        height=280,
        margin=dict(l=10, r=70, t=10, b=30),
        template="plotly_white",
        hovermode="x unified",
        plot_bgcolor="white",
        paper_bgcolor="white",
        xaxis=dict(
            tickvals=tickvals,
            ticktext=ticktext,
            tickfont=dict(size=12, color="#666"),
            showgrid=False,
            zeroline=False,
            showline=False,
        ),
        yaxis=dict(
            range=[y_min - y_pad, y_max + y_pad],
            side="right",
            tickfont=dict(size=11, color="#666"),
            showgrid=True,
            gridcolor="#f0f0f0",
            zeroline=False,
            showline=False,
            nticks=5,
        ),
        showlegend=False,
    )
    return fig

def main():
    """主函数"""

    # ---- 标题 ----
    st.markdown('<div class="main-header">📈 中国股市指数实时监控</div>',
                unsafe_allow_html=True)

    # ---- 侧边栏 ----
    st.sidebar.title("⚙️ 配置选项")
    time_range = st.sidebar.selectbox(
        "历史走势时间范围",
        ["最近30天", "最近60天", "最近90天", "最近180天", "最近一年", "全部数据"],
        index=2
    )
    chart_type = st.sidebar.radio(
        "历史图表类型",
        ["折线图", "K线图", "K线图+成交量"],
        index=0
    )
    auto_refresh = st.sidebar.checkbox("自动刷新 (每分钟)", value=False)
    if st.sidebar.button("🔄 立即刷新数据"):
        st.cache_data.clear()
        st.rerun()
    st.sidebar.markdown("---")
    st.sidebar.caption(f"最后更新: {datetime.now().strftime('%H:%M:%S')}")

    # ================================================================
    #  一、今日大盘分时图（仿参考图样式）
    # ================================================================
    st.subheader("📊 今日大盘分时")

    # 用 session_state 记录当前选中的指数
    if "selected_index" not in st.session_state:
        st.session_state.selected_index = "上证指数"

    # 指数切换按钮（水平排列）
    btn_cols = st.columns(len(INDICES))
    for i, iname in enumerate(INDICES):
        with btn_cols[i]:
            btn_type = "primary" if st.session_state.selected_index == iname else "secondary"
            if st.button(iname, key=f"btn_{iname}", type=btn_type, use_container_width=True):
                st.session_state.selected_index = iname
                st.rerun()

    selected = st.session_state.selected_index
    cfg      = INDICES[selected]

    # 获取分时 + 日线数据
    with st.spinner(f"加载 {selected} 分时数据..."):
        df_intra = get_intraday_data(cfg["em_code"], selected)
        df_daily = get_daily_data(cfg["code"], selected)

    # 昨收价（用于参考线和涨跌计算）
    if df_daily is not None and not df_daily.empty:
        today = pd.Timestamp(datetime.now().date())
        past_daily = df_daily[df_daily.index < today]
        if not past_daily.empty:
            prev_close = past_daily["close"].iloc[-1]
        elif len(df_daily) >= 2:
            prev_close = df_daily["close"].iloc[-2]
        else:
            prev_close = df_daily["close"].iloc[-1]
    else:
        prev_close = None

    # 价格 + 涨跌头部信息
    if df_intra is not None and not df_intra.empty:
        latest_price = df_intra["收盘"].iloc[-1]
        change, change_pct = intraday_change(df_intra, df_daily)
        price_color  = "#e84b4b" if change >= 0 else "#00b96b"
        change_sign  = "+" if change >= 0 else ""
        arrow        = "▲" if change >= 0 else "▼"

        header_col1, header_col2 = st.columns([1, 3])
        with header_col1:
            st.markdown(
                f"<div style='padding:8px 0'>"
                f"<div style='font-size:2.2rem;font-weight:700;color:{price_color};line-height:1'>"
                f"{latest_price:.2f}</div>"
                f"<div style='font-size:1rem;color:{price_color};margin-top:4px'>"
                f"{arrow} {change_sign}{change:.2f}&nbsp;&nbsp;{change_sign}{change_pct:.2f}%</div>"
                f"</div>",
                unsafe_allow_html=True
            )
        with header_col2:
            pass   # 右侧留空或放额外信息

        # 分时图
        fig_intra = create_intraday_chart(df_intra, selected, cfg["color"], prev_close)
        st.plotly_chart(fig_intra, use_container_width=True, config={"displayModeBar": False})

    else:
        st.info(f"⚠️ {selected} 今日分时数据暂不可用（非交易时间或数据未更新）")

    st.markdown("---")

    # ================================================================
    #  二、四大指数今日概览卡片（使用多数据源切换）
    # ================================================================
    st.subheader("📊 四大指数今日概览")

    overview_cols = st.columns(4)
    for idx, (iname, icfg) in enumerate(INDICES.items()):
        with overview_cols[idx]:
            # 优先使用实时行情接口（多数据源切换）
            realtime_data = get_index_realtime(iname)

            if realtime_data:
                # 使用实时数据
                price = realtime_data["price"]
                chg = realtime_data["change"]
                pct = realtime_data["change_pct"]
                source_badge = f"🔄 {realtime_data['source']}"
                # 保存到数据库
                if DB_ENABLED:
                    db_manager.save_realtime_data(iname, realtime_data)
            else:
                # 降级1：从数据库读取实时数据
                db_realtime = None
                if DB_ENABLED:
                    db_realtime = db_manager.get_realtime_data(iname)

                if db_realtime:
                    price = db_realtime["price"]
                    chg = db_realtime["change"]
                    pct = db_realtime["change_pct"]
                    source_badge = f"💾 数据库备用 · {db_realtime['update_date_str']}"
                else:
                    # 降级2：使用分时或日线数据
                    with st.spinner(""):
                        d_intra = get_intraday_data(icfg["em_code"], iname)
                        d_daily = get_daily_data(icfg["code"], iname)

                    if d_intra is not None and not d_intra.empty:
                        price = d_intra["收盘"].iloc[-1]
                        chg, pct = intraday_change(d_intra, d_daily)
                        source_badge = "📊 分时"
                    elif d_daily is not None and not d_daily.empty:
                        price = d_daily["close"].iloc[-1]
                        chg, pct = calculate_change(d_daily)
                        source_badge = "📅 日线"
                    else:
                        price, chg, pct = 0, 0, 0
                        source_badge = "❌ 无数据"

            st.metric(
                label=iname,
                value=f"{price:.2f}",
                delta=f"{chg:+.2f}  ({pct:+.2f}%)",
                delta_color="normal" if chg >= 0 else "inverse"
            )
            st.caption(source_badge)

    st.markdown("---")

    # ================================================================
    #  三、历史走势（日线）
    # ================================================================
    st.subheader("📈 历史走势")

    days_map = {
        "最近30天": 30, "最近60天": 60, "最近90天": 90,
        "最近180天": 180, "最近一年": 365
    }

    tabs = st.tabs([f"📊 {n}" for n in INDICES])

    for idx, (iname, icfg) in enumerate(INDICES.items()):
        with tabs[idx]:
            df_d = get_daily_data(icfg["code"], iname)
            if df_d is None or df_d.empty:
                st.warning(f"{iname} 历史数据不可用")
                continue

            if time_range != "全部数据":
                df_d = df_d.tail(days_map[time_range])

            color = icfg["color"]

            # 统计行
            c1, c2, c3, c4, c5 = st.columns(5)
            chg, pct = calculate_change(df_d)
            with c1: st.metric("最新价", f"{df_d['close'].iloc[-1]:.2f}")
            with c2: st.metric("区间最高", f"{df_d['high'].max():.2f}")
            with c3: st.metric("区间最低", f"{df_d['low'].min():.2f}")
            with c4: st.metric("均价", f"{df_d['close'].mean():.2f}")
            with c5: st.metric("涨跌幅", f"{pct:+.2f}%")

            # 图表
            if chart_type == "折线图":
                r, g, b = int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)
                fig = go.Figure()
                fig.add_trace(go.Scatter(
                    x=df_d.index, y=df_d["close"],
                    mode="lines", name="收盘价",
                    line=dict(color=color, width=2),
                    fill="tozeroy",
                    fillcolor=f"rgba({r},{g},{b},0.10)"
                ))
                fig.update_layout(
                    xaxis_title="日期", yaxis_title="点位",
                    hovermode="x unified", template="plotly_white",
                    height=380, margin=dict(l=40, r=40, t=20, b=40),
                    xaxis=dict(
                        tickformat="%Y年%m月%d日",
                        tickangle=-45
                    )
                )
                st.plotly_chart(fig, use_container_width=True)

            elif chart_type == "K线图":
                fig = go.Figure(go.Candlestick(
                    x=df_d.index,
                    open=df_d["open"], high=df_d["high"],
                    low=df_d["low"],  close=df_d["close"],
                    increasing_line_color="#e84b4b",
                    decreasing_line_color="#00b96b"
                ))
                fig.update_layout(
                    xaxis_rangeslider_visible=False,
                    template="plotly_white", height=450,
                    margin=dict(l=40, r=40, t=20, b=40),
                    xaxis=dict(
                        tickformat="%Y年%m月%d日",
                        tickangle=-45
                    )
                )
                st.plotly_chart(fig, use_container_width=True)

            else:  # K线 + 成交量
                fig = make_subplots(
                    rows=2, cols=1, shared_xaxes=True,
                    row_heights=[0.7, 0.3], vertical_spacing=0.02
                )
                fig.add_trace(go.Candlestick(
                    x=df_d.index,
                    open=df_d["open"], high=df_d["high"],
                    low=df_d["low"],  close=df_d["close"],
                    increasing_line_color="#e84b4b",
                    decreasing_line_color="#00b96b",
                    name="K线"
                ), row=1, col=1)
                if "volume" in df_d.columns:
                    vol_colors = [
                        "#e84b4b" if df_d["close"].iloc[i] >= df_d["open"].iloc[i] else "#00b96b"
                        for i in range(len(df_d))
                    ]
                    fig.add_trace(go.Bar(
                        x=df_d.index, y=df_d["volume"],
                        marker_color=vol_colors, name="成交量"
                    ), row=2, col=1)
                fig.update_layout(
                    xaxis_rangeslider_visible=False,
                    template="plotly_white", height=500,
                    margin=dict(l=40, r=40, t=20, b=40),
                    showlegend=False
                )
                # 为 K线+成交量 的 X 轴添加中文日期格式
                fig.update_xaxes(tickformat="%Y年%m月%d日", tickangle=-45, row=2, col=1)
                st.plotly_chart(fig, use_container_width=True)

            with st.expander("📋 查看原始数据"):
                st.dataframe(df_d.tail(20).sort_index(ascending=False),
                             use_container_width=True)

    st.markdown("---")

    # ================================================================
    #  四、四大指数对比
    # ================================================================
    st.subheader("📊 四大指数走势对比")

    fig_cmp = go.Figure()
    for iname, icfg in INDICES.items():
        df_d = get_daily_data(icfg["code"], iname)
        if df_d is None or df_d.empty:
            continue
        if time_range != "全部数据":
            df_d = df_d.tail(days_map.get(time_range, 90))
        norm = (df_d["close"] / df_d["close"].iloc[0]) * 100
        fig_cmp.add_trace(go.Scatter(
            x=df_d.index, y=norm,
            mode="lines", name=iname,
            line=dict(color=icfg["color"], width=2)
        ))

    fig_cmp.update_layout(
        title="相对涨跌幅对比（基准=100）",
        xaxis_title="日期", yaxis_title="相对指数",
        hovermode="x unified", template="plotly_white",
        height=420,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=40, r=40, t=60, b=40),
        xaxis=dict(
            tickformat="%Y年%m月%d日",
            tickangle=-45
        )
    )
    st.plotly_chart(fig_cmp, use_container_width=True)

    # ---- 页脚 ----
    st.markdown("---")
    st.markdown(
        "<div style='text-align:center;color:#aaa;font-size:.85rem'>"
        "数据来源：AKShare · 东方财富 | 仅供参考，不构成投资建议"
        "</div>",
        unsafe_allow_html=True
    )

    # 自动刷新
    if auto_refresh:
        time.sleep(60)
        st.rerun()

if __name__ == "__main__":
    main()

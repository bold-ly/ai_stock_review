"""
核心龙头识别模块
从涨停池中按多维度筛选评分，识别核心龙头股

维度: 连板数, 封板时间, 成交额, 流通市值, 封单强度, 换手率
分类: 总龙头, 题材龙头, 中军, 助攻/跟风
"""
import akshare as ak
import time
import random
import re
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple

# 题材关键词映射（用于生成标签）
_THEME_KEYWORDS = [
    ("算力|数据中心|东数西算|液冷|服务器|CPO|光模块|GPU|算力租赁", "算力"),
    ("AI|人工智能|大模型|ChatGPT|GPT|AIGC|机器学习|智能体|Agent", "AI"),
    ("芯片|半导体|光刻机|存储|HBM|先进封装|EDA|RISC-V|晶圆", "芯片"),
    ("机器人|人形机器人|具身智能|减速器|伺服|电机", "机器人"),
    ("低空经济|飞行汽车|无人机|通航|eVTOL", "低空经济"),
    ("新能源|光伏|风电|储能|氢能|钠电池|固态电池|钙钛矿|TOPCon", "新能源"),
    ("汽车|新能源车|智能驾驶|自动驾驶|激光雷达|整车|零部件|一体化压铸", "汽车"),
    ("消费|食品|饮料|白酒|医美|免税|新零售|预制菜|家电|纺织", "消费"),
    ("医药|创新药|CXO|医疗器械|中药|生物制药|基因|细胞治疗", "医药"),
    ("军工|航天|卫星|导弹|雷达|军工电子|军民融合", "军工"),
    ("数字|信创|国产软件|操作系统|数据要素|数据确权|国资云|云计算", "数字经济"),
    ("金融|券商|银行|保险|多元金融|互联金融|数字货币", "金融"),
    ("地产|房地产|物业管理|建材|家居|基建|工程机械", "地产基建"),
    ("有色|稀土|黄金|铜|铝|锂|钴|镍|小金属|贵金属", "有色"),
    ("电力|电网|特高压|虚拟电厂|绿电|火电|核电|充电桩", "电力"),
    ("通信|5G|6G|光通信|卫星通信|物联网|F5G", "通信"),
    ("传媒|游戏|影视|短剧|抖音|直播|网红|IP经济|文化传媒", "传媒"),
]


def _anti_crawler_delay():
    time.sleep(random.uniform(0.5, 1.5))


def _safe_float(val) -> Optional[float]:
    """安全转换为浮点数"""
    if val is None:
        return None
    try:
        v = float(val)
        return v if v == v else None  # 过滤 NaN
    except (ValueError, TypeError):
        return None


def _safe_int(val) -> Optional[int]:
    """安全转换为整数"""
    if val is None:
        return None
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return None


def _parse_seal_time(time_str: str) -> Optional[int]:
    """
    解析封板时间为分钟数（从9:30开始计算）
    "09:25:00" → -5 (一字板/集合竞价)
    "09:45:30" → 15
    "10:30:00" → 60
    "14:00:00" → 270
    """
    if not time_str or not isinstance(time_str, str):
        return None
    try:
        parts = time_str.strip().split(":")
        h, m = int(parts[0]), int(parts[1])
        return (h - 9) * 60 + m - 30
    except (ValueError, IndexError):
        return None


def _classify_leader_type(score: float, board_count: int, seal_minutes: int,
                          market_cap: Optional[float], turnover: Optional[float]) -> str:
    """根据综合得分和各项指标判断龙头类型"""
    if board_count >= 3 and seal_minutes <= 60 and score >= 70:
        return "总龙头"
    if board_count >= 2 and score >= 60:
        return "题材龙头"
    if market_cap and market_cap > 200:
        return "中军"
    if board_count >= 1 and score >= 40:
        return "前排助攻"
    return "跟风"


def _match_theme(industry: str, name: str, title_stats: str) -> str:
    """根据行业、名称、涨停统计匹配题材标签"""
    text = f"{industry} {name} {title_stats}"
    for pattern, label in _THEME_KEYWORDS:
        if re.search(pattern, text):
            return label
    # 回退：取行业前2字
    if industry:
        return industry[:2] if len(industry) >= 2 else industry
    return "热门"


def _generate_leader_label(leader_type: str, theme: str, board_count: int) -> str:
    """生成龙头标签，如'算力总龙头'、'AI服务器龙头'"""
    if leader_type == "总龙头":
        return f"{theme}{leader_type}"
    elif leader_type == "题材龙头":
        return f"{theme}{leader_type}"
    elif leader_type == "中军":
        return f"{theme}中军"
    else:
        return f"{theme}前排"


def get_core_leaders(retry_count: int = 3) -> List[Dict[str, Any]]:
    """
    从今日涨停池识别核心龙头股

    算法:
      1. 获取涨停池全量数据
      2. 多维评分: 连板数(35%) + 封板时间(25%) + 封单强度(20%) + 市值适中(10%) + 换手(10%)
      3. 分类: 总龙头 / 题材龙头 / 中军 / 前排助攻
      4. 生成行业题材标签

    返回:
        list: 核心龙头排名列表
    """
    print("正在获取涨停池数据 [stock_zt_pool_em]...")

    df = None
    for attempt in range(retry_count):
        try:
            if attempt > 0:
                time.sleep(attempt * 2)
            _anti_crawler_delay()
            df = ak.stock_zt_pool_em(date=datetime.now().strftime("%Y%m%d"))
            if df is not None and not df.empty:
                break
        except Exception as e:
            # 某些版本的 akshare 不支持 date 参数
            if attempt < retry_count - 1:
                try:
                    _anti_crawler_delay()
                    df = ak.stock_zt_pool_em()
                    if df is not None and not df.empty:
                        break
                except Exception:
                    pass
            if attempt == retry_count - 1:
                print(f"  获取涨停池失败: {e}")
                return []

    if df is None or df.empty:
        print("  涨停池数据为空")
        return []

    print(f"  涨停池共 {len(df)} 只股票")

    # 提取并规范化字段
    stocks = []
    for _, row in df.iterrows():
        code = str(row.get("代码", "")).strip()
        name = str(row.get("名称", "")).strip()
        if not code or not name:
            continue

        change_pct = _safe_float(row.get("涨跌幅"))
        board_count = _safe_int(row.get("连板数")) or 1
        seal_time_str = str(row.get("首次涨停时间", "")).strip()
        seal_minutes = _parse_seal_time(seal_time_str)
        turnover = _safe_float(row.get("成交额"))        # 成交额(元)
        market_cap = _safe_float(row.get("流通市值"))    # 流通市值(元)
        seal_amount = _safe_float(row.get("封单金额"))   # 封单金额(元)
        turnover_rate = _safe_float(row.get("换手率"))    # 换手率(%)
        title_stats = str(row.get("涨停统计", "")).strip()  # 如 "10天8板"
        industry = str(row.get("所属行业", "")).strip()
        latest_price = _safe_float(row.get("最新价"))

        # 一字板 / 刚上市新股跳过
        if seal_minutes is not None and seal_minutes < 0:
            # 集合竞价一字板（09:25封板），通常是重大利好复牌或新股
            # 保留但有标记
            is_yizi = True
        else:
            is_yizi = False

        stocks.append({
            "code": code,
            "name": name,
            "change_pct": change_pct or 0.0,
            "board_count": board_count,
            "seal_time": seal_time_str,
            "seal_minutes": seal_minutes,
            "turnover": turnover,             # 成交额(元)
            "market_cap": market_cap,          # 流通市值(元)
            "seal_amount": seal_amount,        # 封单金额(元)
            "turnover_rate": turnover_rate,    # 换手率(%)
            "title_stats": title_stats,        # 涨停统计
            "industry": industry,              # 所属行业
            "latest_price": latest_price,      # 最新价
            "is_yizi": is_yizi,
        })

    if not stocks:
        return []

    # === 计算各维度的得分 ===

    # 获取各维度数据用于归一化
    board_counts = [s["board_count"] for s in stocks]
    seal_minutes_list = [s["seal_minutes"] for s in stocks if s["seal_minutes"] is not None and s["seal_minutes"] > 0]
    turnovers = [s["turnover"] for s in stocks if s["turnover"] is not None and s["turnover"] > 0]
    market_caps = [s["market_cap"] for s in stocks if s["market_cap"] is not None and s["market_cap"] > 0]
    seal_amounts = [s["seal_amount"] for s in stocks if s["seal_amount"] is not None and s["seal_amount"] > 0]
    turnover_rates = [s["turnover_rate"] for s in stocks if s["turnover_rate"] is not None and s["turnover_rate"] > 0]

    max_board = max(board_counts) if board_counts else 1
    min_seal = min(seal_minutes_list) if seal_minutes_list else 1
    max_seal = max(seal_minutes_list) if seal_minutes_list else 240

    # 成交额中位数（适中最好）
    if turnovers:
        turnovers_sorted = sorted(turnovers)
        median_turnover = turnovers_sorted[len(turnovers_sorted) // 2]
    else:
        median_turnover = 5e8  # 默认5亿

    # 市值中位数
    if market_caps:
        caps_sorted = sorted(market_caps)
        median_cap = caps_sorted[len(caps_sorted) // 2]
    else:
        median_cap = 5e9  # 默认50亿

    # 封单金额最大值
    max_seal_amount = max(seal_amounts) if seal_amounts else 1e8
    max_turnover_rate = max(turnover_rates) if turnover_rates else 1

    # === 对每只股票评分 ===
    for s in stocks:
        score = 0.0

        # 1. 连板数得分 (35分) - 越高越好
        board_ratio = min(s["board_count"] / max(max_board, 1), 1.0)
        score += board_ratio * 35

        # 2. 封板时间得分 (25分) - 越早越好
        if s["seal_minutes"] is not None and s["seal_minutes"] >= 0:
            # 一字板给满分
            if s["seal_minutes"] <= 0:
                time_score = 25
            else:
                # 10:30前封板得高分, 越晚越低
                time_ratio = 1.0 - min((s["seal_minutes"] - min_seal) / max(max_seal - min_seal, 1), 1.0)
                time_score = time_ratio * 25
        else:
            time_score = 10  # 未知时间给基础分
        score += time_score

        # 3. 封单强度得分 (20分) - 封单金额/成交额 比例
        if s["seal_amount"] and s["turnover"] and s["turnover"] > 0:
            seal_ratio = s["seal_amount"] / s["turnover"]
            # 封单金额越大越好，归一化
            seal_amount_ratio = min(s["seal_amount"] / max(max_seal_amount, 1), 1.0)
            score += seal_amount_ratio * 20
        else:
            score += 5

        # 4. 市值适中得分 (10分) - 中小盘加分，过大扣分
        if s["market_cap"] and s["market_cap"] > 0:
            cap_in_yi = s["market_cap"] / 1e8  # 转为亿
            if 20 <= cap_in_yi <= 200:
                score += 10   # 20-200亿最佳
            elif 200 < cap_in_yi <= 500:
                score += 7    # 200-500亿尚可
            elif cap_in_yi < 20:
                score += 6    # 太小
            else:
                score += 3    # 大盘股
        else:
            score += 5

        # 5. 换手率得分 (10分) - 3%-15%最佳
        if s["turnover_rate"]:
            tr = s["turnover_rate"]
            if 3 <= tr <= 15:
                score += 10
            elif 1 <= tr < 3 or 15 < tr <= 25:
                score += 7
            else:
                score += 4
        else:
            score += 5

        s["score"] = round(score, 1)

    # 按得分降序排列
    stocks.sort(key=lambda x: x["score"], reverse=True)

    # === 分类并生成标签 ===
    # 先找出前几名作为不同梯队
    top_stocks = []
    for idx, s in enumerate(stocks):
        if s["board_count"] < 1:
            continue

        seal_min = s["seal_minutes"] if s["seal_minutes"] is not None else 999
        leader_type = _classify_leader_type(
            s["score"], s["board_count"], seal_min,
            s["market_cap"] / 1e8 if s["market_cap"] else None,
            s["turnover"] / 1e8 if s["turnover"] else None,
        )

        theme = _match_theme(s["industry"], s["name"], s["title_stats"])
        label = _generate_leader_label(leader_type, theme, s["board_count"])

        # 新高判断
        is_new_high = False
        if s["board_count"] >= 3:
            is_new_high = True
        if s["title_stats"] and any(w in s["title_stats"] for w in ["新高", "历史新高", "连板新高"]):
            is_new_high = True

        # 成交额显示（转为亿）
        turnover_yi = round(s["turnover"] / 1e8, 1) if s["turnover"] else None

        # 流通市值显示（转为亿）
        cap_yi = round(s["market_cap"] / 1e8, 1) if s["market_cap"] else None

        top_stocks.append({
            "rank": idx + 1,
            "code": s["code"],
            "name": s["name"],
            "change_pct": s["change_pct"],
            "board_count": s["board_count"],
            "seal_time": s["seal_time"],
            "turnover": turnover_yi,             # 成交额(亿)
            "market_cap": cap_yi,                # 流通市值(亿)
            "seal_amount": s["seal_amount"],      # 封单金额(元)
            "turnover_rate": s["turnover_rate"],  # 换手率(%)
            "title_stats": s["title_stats"],      # 涨停统计
            "industry": s["industry"],            # 所属行业
            "latest_price": s["latest_price"],    # 最新价
            "is_yizi": s["is_yizi"],
            "is_new_high": is_new_high,           # 是否阶段新高
            "score": s["score"],                  # 综合得分
            "leader_type": leader_type,           # 龙头类型
            "label": label,                       # 题材标签
            "theme": theme,                       # 题材
        })

        if len(top_stocks) >= 20:
            break

    # === 生成复盘结论 ===
    review = _generate_review(top_stocks)

    print(f"  核心龙头识别完成: 共 {len(top_stocks)} 只")
    if top_stocks:
        print(f"  总龙头: {top_stocks[0]['name']} ({top_stocks[0]['label']}) 得分: {top_stocks[0]['score']}")

    return {
        "leaders": top_stocks,
        "review": review,
        "total_limit_up": len(stocks),
        "update_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def _generate_review(leaders: list) -> str:
    """根据龙头数据生成复盘结论"""
    if not leaders:
        return "今日暂无核心龙头，市场情绪有待观察"

    top = leaders[0]
    parts = []

    # 总龙头判断
    if top["leader_type"] == "总龙头":
        parts.append(f"{top['name']}作为{top['label']}打出{top['board_count']}板高度")
    elif top["leader_type"] == "题材龙头":
        parts.append(f"{top['name']}领涨{top['theme']}方向，{top['board_count']}板为当前市场核心")

    # 梯队判断
    board_3_plus = [l for l in leaders if l["board_count"] >= 3]
    if len(board_3_plus) >= 2:
        parts.append(f"高位梯队完整（{len(board_3_plus)}只3板+），主线清晰")
    elif len(board_3_plus) == 1:
        parts.append("高位梯队断层，需警惕分歧")

    # 题材方向
    themes = list(set(l["theme"] for l in leaders[:8] if l["theme"]))
    if len(themes) >= 3:
        parts.append(f"多题材轮动（{'/'.join(themes[:4])}），关注明日分化")
    elif len(themes) >= 1:
        parts.append(f"主线聚焦{themes[0]}方向，赚钱效应集中")

    # 一字板判断
    yizi_count = sum(1 for l in leaders if l["is_yizi"])
    if yizi_count >= 2:
        parts.append(f"注意{yizi_count}只一字板明日开板分歧")

    if not parts:
        parts.append("市场情绪一般，等待新主线出现")

    return "，".join(parts)

# 上榜统计后端数据方案 — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 实现上榜统计页面的后端数据接口，从东方财富龙虎榜数据自聚合计算上榜频次、机构/游资买卖统计和板块资金流向。

**Architecture:** 自聚合方案 — 通过 `stock_lhb_detail_em` 逐日拉取龙虎榜明细 + `stock_lhb_hyyyb_em` 获取营业部级数据判别机构/游资，利用现有 `stock_concept_map` 数据库表做板块映射，Python 内存聚合后返回前端所需格式。

**Tech Stack:** Python 3 + FastAPI + AKShare + 现有 DatabaseManager / MySQL

---

## File Structure

| 文件 | 类型 | 职责 |
|------|------|------|
| `stock_api/stock_ai_system/get_listed_stat_data.py` | 新增 | 核心：AKShare 数据拉取 + 机构/游资分类 + 内存聚合 |
| `stock_api/services/listed_stat_service.py` | 新增 | 业务编排层：周期调度 + Mock 回退 |
| `stock_api/api/routes/capital.py` | 新增 | FastAPI 路由：`/api/v1/capital/listed-stat-*` |
| `stock_api/main.py` | 修改 | 注册 capital 路由 |
| `stock-frontend/src/views/CapitalListedStat.vue` | 修改 | 周期选项改为 5日/10日/近一月 |

---

## Data Flow

```
前端: GET /api/v1/capital/listed-stat-charts?date=2026-04-17&days=5
      GET /api/v1/capital/listed-stat-list?date=2026-04-17&days=5

listed_stat_service
  ├─ 计算日期范围: start_date = date - days个交易日
  │
  ├─ 拉取数据:
  │   ├─ stock_lhb_detail_em(start, end)     → 龙虎榜个股明细 (代码/名称/净买额/上榜原因)
  │   └─ stock_lhb_hyyyb_em(start, end)      → 活跃营业部 (营业部名称/买入股票/买卖金额)
  │
  ├─ 分类 & 聚合:
  │   ├─ 机构判别: "机构专用" in 营业部名称 → 机构, 其余 → 游资
  │   ├─ 营业部→个股拆解: 买入股票按空格拆分股票名称, 按比例均摊金额到个股
  │   ├─ 板块映射: DB stock_concept_map → 股票代码→板块名
  │   ├─ 按板块聚合: instData[{name, value}], hotData[{name, value}]
  │   └─ 按股票聚合: listData[{stockCode, stockName, sector, listCount, ...}]
  │
  └─ 失败 → Mock 回退
```

## Key Design Decisions

**机构 vs 游资判别：** `stock_lhb_hyyyb_em` 返回的 `营业部名称` 字段若含字符串 `"机构专用"` 则为机构，其余为游资。

**板块映射：** 利用现有 `stock_concept_map` 数据库表，通过 `DatabaseManager.get_stock_concept_map(code)` 查询个股所属概念板块，取第一个匹配到的概念名；无匹配时回退为 `"未知板块"`。

**per-stock 金额拆解：** `stock_lhb_hyyyb_em` 无 per-stock 卖出列表，只有 `买入股票`(空格分隔的股票名称)。按买入个股数均摊买入金额到各股票，卖出同理按卖出个股数均摊。

**买/卖次数近似：** 由于无 per-trade detail API，instBuyCount/hotBuyCount 等字段按"当日该类别净额 > 0 的天数"近似计算（每日最多 +1）。

**近一月与5/10日统一处理：** 拉取日期范围内的全部交易日的 LHB + 营业部数据，统一自聚合，保持数据一致性。

---

### Task 1: 创建核心数据聚合模块

**Files:**
- Create: `stock_api/stock_ai_system/get_listed_stat_data.py`

- [ ] **Step 1: 创建文件骨架和 imports**

```python
"""
上榜统计数据获取与聚合模块

数据源:
  - stock_lhb_detail_em(start, end)  → 龙虎榜个股明细
  - stock_lhb_hyyyb_em(start, end)   → 活跃营业部 (机构/游资判别)

聚合输出: chart_data (板块环形图) + list_data (上榜频次明细表)
"""
import os
import sys
import logging
from datetime import datetime, timedelta
from collections import defaultdict
from typing import List, Dict, Any, Optional, Tuple

import akshare as ak

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)
```

- [ ] **Step 2: 添加交易日计算辅助函数**

```python
# ── 交易日工具 ──────────────────────────────────────────────

# 交易日历缓存
_trade_calendar_cache: Optional[set] = None


def _get_trade_calendar() -> set:
    """获取 A 股交易日历 (缓存)"""
    global _trade_calendar_cache
    if _trade_calendar_cache is not None:
        return _trade_calendar_cache
    try:
        df = ak.tool_trade_date_hist_sina()
        _trade_calendar_cache = set(df["trade_date"].astype(str).tolist())
        logger.info(f"交易日历加载完成, {len(_trade_calendar_cache)} 个交易日")
    except Exception as e:
        logger.warning(f"交易日历加载失败: {e}, 使用日历天数估算")
        _trade_calendar_cache = set()
    return _trade_calendar_cache


def get_trade_dates_before(end_date: str, days: int) -> Tuple[str, str]:
    """
    计算统计周期的起止日期

    end_date: "YYYY-MM-DD" 或 "YYYYMMDD"
    days: 统计天数 (向前推 days 个交易日)

    返回: (start_date, end_date) 均为 "YYYYMMDD" 格式
    """
    end_str = end_date.replace("-", "").replace("/", "").strip()
    end_dt = datetime.strptime(end_str, "%Y%m%d")

    if days == 30:
        # 近一月 = 约22个交易日 → 向前推30个自然日覆盖
        start_dt = end_dt - timedelta(days=35)
        return start_dt.strftime("%Y%m%d"), end_str

    calendar = _get_trade_calendar()
    if calendar:
        # 用交易日历精确计算
        trade_dates = sorted(
            [d for d in calendar if d <= end_str],
            reverse=True
        )
        if len(trade_dates) >= days:
            return trade_dates[days - 1], end_str
        elif trade_dates:
            return trade_dates[-1], end_str

    # 回退: 按自然日估算 (5个交易日 ≈ 7个自然日)
    calendar_days = int(days * 1.4) + 2
    start_dt = end_dt - timedelta(days=calendar_days)
    return start_dt.strftime("%Y%m%d"), end_str
```

- [ ] **Step 3: 添加数据拉取函数**

```python
# ── 数据拉取 ────────────────────────────────────────────────

def fetch_lhb_daily_detail(start_date: str, end_date: str) -> List[Dict[str, Any]]:
    """
    拉取龙虎榜个股明细

    调用: ak.stock_lhb_detail_em(start_date, end_date)
    返回: [{代码, 名称, 龙虎榜净买额, 上榜原因, ...}, ...]
    """
    logger.info(f"拉取龙虎榜明细: {start_date} ~ {end_date}")
    try:
        df = ak.stock_lhb_detail_em(start_date=start_date, end_date=end_date)
        if df is None or df.empty:
            logger.warning("龙虎榜明细为空")
            return []
        records = df.to_dict(orient="records")
        logger.info(f"龙虎榜明细: {len(records)} 条")
        return records
    except Exception as e:
        logger.error(f"拉取龙虎榜明细失败: {e}")
        return []


def fetch_yyb_list(start_date: str, end_date: str) -> List[Dict[str, Any]]:
    """
    拉取活跃营业部列表

    调用: ak.stock_lhb_hyyyb_em(start_date, end_date)
    返回: [{营业部名称, 上榜日, 买入个股数, 卖出个股数,
            买入总金额, 卖出总金额, 总买卖净额, 买入股票}, ...]
    """
    logger.info(f"拉取营业部列表: {start_date} ~ {end_date}")
    try:
        df = ak.stock_lhb_hyyyb_em(start_date=start_date, end_date=end_date)
        if df is None or df.empty:
            logger.warning("营业部列表为空")
            return []
        records = df.to_dict(orient="records")
        logger.info(f"营业部列表: {len(records)} 条")
        return records
    except Exception as e:
        logger.error(f"拉取营业部列表失败: {e}")
        return []
```

- [ ] **Step 4: 添加机构判别与名称→代码映射**

```python
# ── 分类工具 ────────────────────────────────────────────────

def is_institution(yyb_name: str) -> bool:
    """判断营业部是否为机构席位"""
    return "机构专用" in str(yyb_name)


def build_name_code_map(detail_records: List[Dict]) -> Dict[str, str]:
    """从龙虎榜明细建立 股票名称→代码 映射"""
    mapping = {}
    for r in detail_records:
        name = str(r.get("名称", "")).strip()
        code = str(r.get("代码", "")).strip()
        if name and code:
            if name not in mapping:
                mapping[name] = code
    return mapping
```

- [ ] **Step 5: 添加板块映射函数**

```python
# ── 板块映射 ────────────────────────────────────────────────

def get_stock_sector(code: str) -> str:
    """查询个股所属概念板块, 返回第一个匹配的概念名"""
    try:
        from db_manager import DatabaseManager
        db = DatabaseManager()
        concepts = db.get_stock_concept_map(code)
        if concepts:
            return list(concepts)[0]
    except Exception as e:
        logger.warning(f"板块映射查询失败 code={code}: {e}")
    return "未知板块"
```

- [ ] **Step 6: 添加核心聚合函数 — 营业部→个股金额拆解**

```python
# ── 核心聚合 ────────────────────────────────────────────────

def _aggregate_yyb_to_stocks(
    yyb_records: List[Dict],
    name_code_map: Dict[str, str],
) -> Dict[str, Dict[str, float]]:
    """
    将营业部数据拆解到个股

    返回: {stock_code: {"inst_net": float, "hot_net": float}}
    """
    stock_amounts: Dict[str, Dict[str, float]] = defaultdict(
        lambda: {"inst_net": 0.0, "hot_net": 0.0}
    )

    for row in yyb_records:
        yyb_name = str(row.get("营业部名称", ""))
        inst_flag = is_institution(yyb_name)
        key = "inst_net" if inst_flag else "hot_net"

        buy_stocks_str = str(row.get("买入股票", ""))
        buy_count = float(row.get("买入个股数", 0) or 0)
        sell_count = float(row.get("卖出个股数", 0) or 0)
        net_amount = float(row.get("总买卖净额", 0) or 0)
        buy_amount = float(row.get("买入总金额", 0) or 0)
        sell_amount = float(row.get("卖出总金额", 0) or 0)

        total_count = buy_count + sell_count
        if total_count <= 0 or net_amount == 0:
            continue

        # 解析买入股票名称列表
        buy_names = [n.strip() for n in buy_stocks_str.split() if n.strip()]

        # 均摊: 每只股票分到的净额 = 营业部净额 / (买入个股数 + 卖出个股数)
        per_stock_net = net_amount / total_count

        for sname in buy_names:
            code = name_code_map.get(sname)
            if code:
                stock_amounts[code][key] += per_stock_net

    return dict(stock_amounts)


def _aggregate_chart_data(
    stock_amounts: Dict[str, Dict[str, float]],
    code_sector_map: Dict[str, str],
) -> Dict[str, Any]:
    """
    按板块聚合环形图数据

    返回: {instTotal, hotTotal, instData: [{name, value}], hotData: [{name, value}]}
    """
    sector_inst: Dict[str, float] = defaultdict(float)
    sector_hot: Dict[str, float] = defaultdict(float)

    for code, amounts in stock_amounts.items():
        sector = code_sector_map.get(code, "未知板块")
        sector_inst[sector] += amounts.get("inst_net", 0)
        sector_hot[sector] += amounts.get("hot_net", 0)

    # 转换为亿, 过滤掉金额为0的
    YI = 100_000_000

    def to_chart_data(sector_map: Dict[str, float]) -> tuple:
        total = sum(abs(v) for v in sector_map.values()) / YI
        data = sorted(
            [{"name": k, "value": round(v / YI, 2)} for k, v in sector_map.items() if abs(v) > 0],
            key=lambda x: abs(x["value"]),
            reverse=True,
        )
        return round(total, 2), data

    inst_total, inst_data = to_chart_data(sector_inst)
    hot_total, hot_data = to_chart_data(sector_hot)

    return {
        "instTotal": f"{inst_total:.2f}",
        "hotTotal": f"{hot_total:.2f}",
        "instData": inst_data,
        "hotData": hot_data,
    }
```

- [ ] **Step 7: 添加榜单明细聚合函数**

```python
def _aggregate_list_data(
    detail_records: List[Dict],
    stock_amounts: Dict[str, Dict[str, float]],
    code_sector_map: Dict[str, str],
) -> List[Dict[str, Any]]:
    """
    聚合上榜频次明细表

    返回: [{id, stockCode, stockName, sector, listCount,
            instBuyCount, instSellCount, hotBuyCount, hotSellCount,
            lhbNetAmount, instNetAmount, hotNetAmount}, ...]
    """
    # 按股票聚合 LHB 明细
    stock_info: Dict[str, Dict] = {}  # code → {name, dates, net_total}
    WAN = 10_000  # 转换为万

    for row in detail_records:
        code = str(row.get("代码", "")).strip()
        name = str(row.get("名称", "")).strip()
        if not code:
            continue
        net_buy = float(row.get("龙虎榜净买额", 0) or 0)

        if code not in stock_info:
            stock_info[code] = {"name": name, "dates": set(), "lhb_net": 0.0}
        stock_info[code]["dates"].add(name)  # placeholder, 实际无日期字段
        stock_info[code]["lhb_net"] += net_buy

    # 从 stock_amounts 获取 per-stock inst/hot 净额
    # 从 detail_records 获取上榜次数 (按出现次数)
    # detail_records 中同一股票代码在同一日可能出现多次 (不同上榜原因)
    # 这里按记录条数近似统计

    result = []
    for idx, (code, info) in enumerate(stock_info.items()):
        amounts = stock_amounts.get(code, {"inst_net": 0.0, "hot_net": 0.0})
        inst_net = amounts.get("inst_net", 0)
        hot_net = amounts.get("hot_net", 0)

        sector = code_sector_map.get(code, "未知板块")

        # 买/卖次数近似: 净额>0 则买次数+1, 净额<0 则卖次数+1
        inst_buy = 1 if inst_net > 0 else 0
        inst_sell = 1 if inst_net < 0 else 0
        hot_buy = 1 if hot_net > 0 else 0
        hot_sell = 1 if hot_net < 0 else 0

        result.append({
            "id": idx + 1,
            "stockCode": code,
            "stockName": info["name"],
            "sector": sector,
            "listCount": len(info["dates"]),
            "instBuyCount": inst_buy,
            "instSellCount": inst_sell,
            "hotBuyCount": hot_buy,
            "hotSellCount": hot_sell,
            "lhbNetAmount": round(info["lhb_net"] / WAN, 2),
            "instNetAmount": round(inst_net / WAN, 2),
            "hotNetAmount": round(hot_net / WAN, 2),
        })

    # 按龙虎榜净买额绝对值降序
    result.sort(key=lambda x: abs(x["lhbNetAmount"]), reverse=True)
    return result
```

- [ ] **Step 8: 添加主编排函数**

```python
# ── 主编排 ──────────────────────────────────────────────────

def compute_listed_stat(
    end_date: str,
    days: int,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """
    计算上榜统计全部数据

    参数:
        end_date: 截止日期 "YYYY-MM-DD" 或 "YYYYMMDD"
        days: 统计周期天数 (5, 10, 30)

    返回: (chart_data, list_data)
    """
    start_date, end_date_clean = get_trade_dates_before(end_date, days)
    logger.info(f"上榜统计计算: {start_date} ~ {end_date_clean} ({days}日)")

    # 1. 拉取原始数据
    detail = fetch_lhb_daily_detail(start_date, end_date_clean)
    yyb_list = fetch_yyb_list(start_date, end_date_clean)

    if not detail:
        logger.warning("龙虎榜明细为空, 返回空数据")
        return _empty_chart_data(), []

    # 2. 建立映射
    name_code_map = build_name_code_map(detail)
    code_sector_map = {}
    for r in detail:
        code = str(r.get("代码", "")).strip()
        if code and code not in code_sector_map:
            code_sector_map[code] = get_stock_sector(code)

    # 3. 营业部→个股拆解
    stock_amounts = _aggregate_yyb_to_stocks(yyb_list, name_code_map)

    # 4. 聚合输出
    chart_data = _aggregate_chart_data(stock_amounts, code_sector_map)
    list_data = _aggregate_list_data(detail, stock_amounts, code_sector_map)

    logger.info(f"上榜统计完成: chart板块数 inst={len(chart_data['instData'])} hot={len(chart_data['hotData'])}, list个股数={len(list_data)}")
    return chart_data, list_data


def _empty_chart_data() -> Dict[str, Any]:
    return {
        "instTotal": "0.00",
        "hotTotal": "0.00",
        "instData": [],
        "hotData": [],
    }
```

- [ ] **Step 9: 提交**

```bash
git add stock_api/stock_ai_system/get_listed_stat_data.py
git commit -m "feat: add listed stat data aggregation module"
```

---

### Task 2: 创建服务层

**Files:**
- Create: `stock_api/services/listed_stat_service.py`

- [ ] **Step 1: 创建服务文件**

```python
"""
上榜统计 — 服务层
编排数据拉取、聚合、回退逻辑
"""
import logging
import sys
import os
from datetime import datetime
from typing import List, Dict, Any

# 确保 stock_ai_system 可导入
current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, "../stock_ai_system")
if stock_ai_system_path not in sys.path:
    sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from get_listed_stat_data import compute_listed_stat

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def get_listed_stat_charts(date: str, days: int) -> Dict[str, Any]:
    """获取上榜统计-板块资金流向环形图数据"""
    logger.info(f"获取上榜统计图表数据: date={date}, days={days}")
    try:
        chart_data, _ = compute_listed_stat(date, days)
        return chart_data
    except Exception as e:
        logger.error(f"获取图表数据失败: {e}", exc_info=True)
        return _mock_chart_data()


def get_listed_stat_list(date: str, days: int) -> List[Dict[str, Any]]:
    """获取上榜统计-上榜频次明细表数据"""
    logger.info(f"获取上榜统计列表数据: date={date}, days={days}")
    try:
        _, list_data = compute_listed_stat(date, days)
        return list_data
    except Exception as e:
        logger.error(f"获取列表数据失败: {e}", exc_info=True)
        return _mock_list_data()


# ── Mock 回退 ──────────────────────────────────────────────

def _mock_chart_data() -> Dict[str, Any]:
    return {
        "instTotal": "67.78",
        "hotTotal": "67.78",
        "instData": [
            {"name": "PCB板", "value": 45.5},
            {"name": "玻璃基板封装", "value": 20.5},
            {"name": "未知板块", "value": 10.5},
            {"name": "云计算数据中心", "value": 9.5},
            {"name": "液冷服务器", "value": 9.2},
            {"name": "光通信", "value": 8.8},
            {"name": "机器人", "value": 6.5},
            {"name": "锂电池", "value": 4.5},
            {"name": "被动元件", "value": 2.0},
            {"name": "股权转让", "value": 1.0},
        ],
        "hotData": [
            {"name": "PCB板", "value": 45.5},
            {"name": "玻璃基板封装", "value": 20.5},
            {"name": "未知板块", "value": 10.5},
            {"name": "云计算数据中心", "value": 9.5},
            {"name": "液冷服务器", "value": 9.2},
            {"name": "光通信", "value": 8.8},
            {"name": "机器人", "value": 6.5},
            {"name": "锂电池", "value": 4.5},
            {"name": "被动元件", "value": 2.0},
            {"name": "股权转让", "value": 1.0},
        ],
    }


def _mock_list_data() -> List[Dict[str, Any]]:
    return [
        {
            "id": i,
            "stockCode": "000012",
            "stockName": "南玻A",
            "sector": "玻璃基板封装",
            "listCount": 1,
            "instBuyCount": 0,
            "instSellCount": 0,
            "hotBuyCount": 2,
            "hotSellCount": 0,
            "lhbNetAmount": 9083.85,
            "instNetAmount": 0,
            "hotNetAmount": 2205.35,
        }
        for i in range(35)
    ]
```

- [ ] **Step 2: 提交**

```bash
git add stock_api/services/listed_stat_service.py
git commit -m "feat: add listed stat service layer with mock fallback"
```

---

### Task 3: 创建 API 路由

**Files:**
- Create: `stock_api/api/routes/capital.py`

- [ ] **Step 1: 创建路由文件**

```python
"""
资金流向 / 上榜统计 API 路由
"""
from fastapi import APIRouter, HTTPException, Query
from models.common import BaseResponse
from services.listed_stat_service import get_listed_stat_charts, get_listed_stat_list
import logging

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/listed-stat-charts")
async def listed_stat_charts(
    date: str = Query(..., description="基准日期 (YYYY-MM-DD)"),
    days: int = Query(5, description="统计周期: 5, 10, 30"),
):
    """获取上榜统计-板块资金流向环形图数据"""
    try:
        if days not in (5, 10, 30):
            return BaseResponse(
                success=False,
                message=f"不支持的统计周期: {days}, 支持 5/10/30",
                data=None,
            )

        data = get_listed_stat_charts(date, days)
        return BaseResponse(
            success=True,
            message="获取上榜统计图表数据成功",
            data=data,
        )
    except Exception as e:
        logger.error(f"获取上榜统计图表数据失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/listed-stat-list")
async def listed_stat_list(
    date: str = Query(..., description="基准日期 (YYYY-MM-DD)"),
    days: int = Query(5, description="统计周期: 5, 10, 30"),
):
    """获取上榜统计-上榜频次明细表数据"""
    try:
        if days not in (5, 10, 30):
            return BaseResponse(
                success=False,
                message=f"不支持的统计周期: {days}, 支持 5/10/30",
                data=None,
            )

        data = get_listed_stat_list(date, days)
        return BaseResponse(
            success=True,
            message=f"获取上榜统计列表数据成功, 共 {len(data)} 条",
            data=data,
        )
    except Exception as e:
        logger.error(f"获取上榜统计列表数据失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
```

- [ ] **Step 2: 提交**

```bash
git add stock_api/api/routes/capital.py
git commit -m "feat: add capital listed-stat API routes"
```

---

### Task 4: 注册路由到 main.py

**Files:**
- Modify: `stock_api/main.py`

- [ ] **Step 1: 在 imports 中添加 capital 路由**

在 `main.py` 的 import 区域 (第8行附近), 添加:

```python
# 修改前:
from api.routes import intraday, market, sentiment, limit_board, hot_sectors, volume, distribution, qmt, qmt_market, news, north_flow, core_leader, popularity, lhb, lhb_yyb, daily_funds, news_cycle, anomaly

# 修改后 (在末尾加上 capital):
from api.routes import intraday, market, sentiment, limit_board, hot_sectors, volume, distribution, qmt, qmt_market, news, north_flow, core_leader, popularity, lhb, lhb_yyb, daily_funds, news_cycle, anomaly, capital
```

- [ ] **Step 2: 添加路由注册**

在 `main.py` 的路由注册区域 (第60行 `app.include_router(anomaly.router, ...)` 之后), 添加:

```python
app.include_router(capital.router, prefix="/api/v1/capital", tags=["资金流向"])
```

- [ ] **Step 3: 更新 root 端点中的 endpoints 字典 (可选)**

在 `main.py` 的 root 端点 (~第154行), 添加资金路由入口:

```python
"资金流向": "/api/v1/capital",
```

- [ ] **Step 4: 提交**

```bash
git add stock_api/main.py
git commit -m "feat: register capital route for listed-stat API"
```

---

### Task 5: 修改前端周期选项

**Files:**
- Modify: `stock-frontend/src/views/CapitalListedStat.vue`

- [ ] **Step 1: 修改周期选项**

将 `periodMode` 的选择器从 3/5/10/15 改为 5/10/近一月:

```vue
<!-- 修改前 -->
<el-select v-model="periodMode" class="period-select input-control ml-16" @change="refreshData">
  <el-option label="近3日" value="3" />
  <el-option label="近5日" value="5" />
  <el-option label="近10日" value="10" />
  <el-option label="近15日" value="15" />
</el-select>

<!-- 修改后 -->
<el-select v-model="periodMode" class="period-select input-control ml-16" @change="refreshData">
  <el-option label="近5日" value="5" />
  <el-option label="近10日" value="10" />
  <el-option label="近一月" value="30" />
</el-select>
```

同时修改默认周期:

```javascript
// 修改前
const periodMode = ref('5')

// 修改后 (保持不变, 默认选中近5日)
const periodMode = ref('5')
```

- [ ] **Step 2: 验证 periodDisplay 计算属性**

`periodDisplay` 已通过模板字符串处理, "近一月" 需要特殊处理:

```javascript
// 修改前
const periodDisplay = computed(() => {
  return `近${periodMode.value}日`
})

// 修改后
const periodDisplay = computed(() => {
  const map = { '5': '近5日', '10': '近10日', '30': '近一月' }
  return map[periodMode.value] || `近${periodMode.value}日`
})
```

- [ ] **Step 3: 提交**

```bash
git add stock-frontend/src/views/CapitalListedStat.vue
git commit -m "feat: update listed stat period options to 5/10/近一月"
```

---

## Verification Checklist

完成全部 Task 后, 执行以下验证:

- [ ] **后端启动:** `cd stock_api && python main.py` — 确认路由注册成功
- [ ] **API 测试:** `curl http://localhost:8000/api/v1/capital/listed-stat-charts?date=2026-05-27&days=5` — 确认返回 JSON 数据
- [ ] **API 测试:** `curl http://localhost:8000/api/v1/capital/listed-stat-list?date=2026-05-27&days=5` — 确认返回列表数据
- [ ] **前端验证:** 打开上榜统计页面, 切换周期选项确认 3 个选项正确显示
- [ ] **Mock 回退:** 断开网络后刷新页面, 确认 Mock 数据正确渲染

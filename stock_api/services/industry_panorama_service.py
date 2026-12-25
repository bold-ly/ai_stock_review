"""
行业全景服务层 (Industry Panorama Service)

聚焦 A 股全市场 90 个同花顺标准一级行业：
- 概览：0.11s 实时拉取同花顺全量 90 个行业涨跌幅、主力净流入、领涨股与公司家数；
- 纵深明细：同花顺官方行业历史指数 + 行业成分股（16 个高频行业直取精细细分池，其余行业通过新浪行业成分接口动态获取）+ 腾讯估值 + 新浪个股主力净流 + 本地日线 5/20 日涨幅。
严格遵守异步非阻塞、singleflight 防击穿与先写库再清缓存规范。
"""
import asyncio
import json
import logging
import re
from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

import akshare as ak
import asyncmy
import httpx

from core.cache_utils import dashboard_cache
from stock_ai_system.db_manager_async import get_async_db

logger = logging.getLogger(__name__)
_THS_CODE_MAP: Dict[str, str] = {}


def _is_trading_session() -> bool:
    now = datetime.now()
    if now.weekday() >= 5:
        return False
    hm = now.hour * 100 + now.minute
    return 925 <= hm <= 1510


def _remaining_cache_ttl(data: Dict[str, Any], max_age_seconds: int) -> Optional[int]:
    """校验缓存时效并返回剩余有效 TTL（秒）；过期或未来时间戳返回 None，休市/盘前返回 1800"""
    now = datetime.now()
    if now.weekday() >= 5:
        return 1800
    hm = now.hour * 100 + now.minute
    if hm < 925:
        return 1800

    updated_raw = str(data.get("updatedAt") or "").strip()
    if not updated_raw:
        return None
    try:
        updated_dt = datetime.strptime(updated_raw[:19], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None

    age = (now - updated_dt).total_seconds()
    if age < 0:
        return None

    if 925 <= hm <= 1510:
        if age > max_age_seconds:
            return None
        return max(1, int(max_age_seconds - age))

    # 15:10 之后：需为今日 15:05 以后产出的收盘快照
    if updated_dt.date() == now.date() and (updated_dt.hour * 100 + updated_dt.minute) >= 1505:
        return 1800
    return None


def _is_db_cache_fresh(data: Dict[str, Any], max_age_seconds: int) -> bool:
    return _remaining_cache_ttl(data, max_age_seconds) is not None


def _has_valid_kline(data: Optional[Dict[str, Any]]) -> bool:
    """校验详情缓存是否包含非空日线 K 线数据，防止 {"day": []} 空字典误判为有效缓存。"""
    if not isinstance(data, dict):
        return False
    kline = data.get("kline")
    if not isinstance(kline, dict):
        return False
    day_bars = kline.get("day")
    return isinstance(day_bars, list) and len(day_bars) > 0


def _qt_symbol(code: str) -> str:
    c = str(code).strip()
    if c.startswith(("4", "8", "92")):
        return f"bj{c}"
    if c.startswith(("6", "9", "5")):
        return f"sh{c}"
    return f"sz{c}"


# 高频核心行业精细细分与龙头池（其余 74 个行业由新浪行业成分接口动态拉取）
CORE_SEED_MAP: Dict[str, List[Dict[str, str]]] = {
    "元件": [
        {"code": "002916", "name": "深南电路", "sub": "印制电路板"},
        {"code": "002463", "name": "沪电股份", "sub": "印制电路板"},
        {"code": "600183", "name": "生益科技", "sub": "覆铜板"},
        {"code": "300476", "name": "胜宏科技", "sub": "印制电路板"},
        {"code": "002384", "name": "东山精密", "sub": "FPC/精密组件"},
        {"code": "300408", "name": "三环集团", "sub": "被动元件"},
    ],
    "通信设备": [
        {"code": "300308", "name": "中际旭创", "sub": "光模块"},
        {"code": "300502", "name": "新易盛", "sub": "光模块"},
        {"code": "300394", "name": "天孚通信", "sub": "光器件"},
        {"code": "000063", "name": "中兴通讯", "sub": "通信主设备"},
        {"code": "600498", "name": "烽火通信", "sub": "光通信设备"},
        {"code": "002281", "name": "光迅科技", "sub": "光器件"},
    ],
    "半导体": [
        {"code": "688981", "name": "中芯国际", "sub": "晶圆代工"},
        {"code": "002371", "name": "北方华创", "sub": "半导体设备"},
        {"code": "688012", "name": "中微公司", "sub": "半导体设备"},
        {"code": "603501", "name": "韦尔股份", "sub": "芯片设计"},
        {"code": "688041", "name": "海光信息", "sub": "算力芯片"},
        {"code": "603986", "name": "兆易创新", "sub": "存储芯片设计"},
    ],
    "消费电子": [
        {"code": "002475", "name": "立讯精密", "sub": "精密制造"},
        {"code": "002241", "name": "歌尔股份", "sub": "声学/XR"},
        {"code": "300433", "name": "蓝思科技", "sub": "结构件"},
        {"code": "601138", "name": "工业富联", "sub": "AI服务器/终端"},
        {"code": "002600", "name": "领益智造", "sub": "功能件"},
    ],
    "软件开发": [
        {"code": "688111", "name": "金山办公", "sub": "办公软件"},
        {"code": "002230", "name": "科大讯飞", "sub": "AI大模型"},
        {"code": "300033", "name": "同花顺", "sub": "金融IT"},
        {"code": "600570", "name": "恒生电子", "sub": "金融IT"},
        {"code": "600588", "name": "用友网络", "sub": "企业ERP"},
    ],
    "自动化设备": [
        {"code": "300124", "name": "汇川技术", "sub": "工控伺服"},
        {"code": "002050", "name": "三花智控", "sub": "热管理/执行器"},
        {"code": "002747", "name": "埃斯顿", "sub": "工业机器人"},
        {"code": "688017", "name": "绿的谐波", "sub": "减速器"},
        {"code": "603666", "name": "亿嘉和", "sub": "特种机器人"},
    ],
    "电池": [
        {"code": "300750", "name": "宁德时代", "sub": "动力/储能电池"},
        {"code": "300014", "name": "亿纬锂能", "sub": "动力/储能电池"},
        {"code": "002074", "name": "国轩高科", "sub": "动力电池"},
        {"code": "300207", "name": "欣旺达", "sub": "消费/动力电池"},
        {"code": "688005", "name": "容百科技", "sub": "正极材料"},
    ],
    "电网设备": [
        {"code": "600406", "name": "国电南瑞", "sub": "电网自动化"},
        {"code": "600089", "name": "特变电工", "sub": "变压器"},
        {"code": "601179", "name": "中国西电", "sub": "一次设备"},
        {"code": "002028", "name": "思源电气", "sub": "高压开关"},
        {"code": "601877", "name": "正泰电器", "sub": "低压电器"},
    ],
    "汽车零部件": [
        {"code": "601689", "name": "拓普集团", "sub": "底盘/内饰"},
        {"code": "002920", "name": "德赛西威", "sub": "智能座舱"},
        {"code": "603596", "name": "伯特利", "sub": "线控制动"},
        {"code": "600660", "name": "福耀玻璃", "sub": "汽车玻璃"},
        {"code": "601799", "name": "星宇股份", "sub": "车灯系统"},
    ],
    "军工装备": [
        {"code": "600760", "name": "中航沈飞", "sub": "航空主机厂"},
        {"code": "000768", "name": "中航西飞", "sub": "大飞机/运输机"},
        {"code": "600893", "name": "航发动力", "sub": "航空发动机"},
        {"code": "002179", "name": "中航光电", "sub": "军工连接器"},
        {"code": "600150", "name": "中国船舶", "sub": "船舶制造"},
    ],
    "钢铁": [
        {"code": "600019", "name": "宝钢股份", "sub": "板材/普钢"},
        {"code": "000932", "name": "华菱钢铁", "sub": "特钢"},
        {"code": "000709", "name": "河钢股份", "sub": "普钢"},
        {"code": "000778", "name": "新兴铸管", "sub": "特钢"},
        {"code": "600507", "name": "方大特钢", "sub": "特钢"},
    ],
    "贵金属": [
        {"code": "600547", "name": "山东黄金", "sub": "黄金采选"},
        {"code": "600489", "name": "中金黄金", "sub": "黄金采选"},
        {"code": "000975", "name": "山金国际", "sub": "黄金冶炼"},
        {"code": "600988", "name": "赤峰黄金", "sub": "黄金采选"},
        {"code": "601899", "name": "紫金矿业", "sub": "金铜资源"},
    ],
    "油气开采及服务": [
        {"code": "600938", "name": "中国海油", "sub": "油气开采"},
        {"code": "601857", "name": "中国石油", "sub": "油气全链"},
        {"code": "600028", "name": "中国石化", "sub": "炼油化工"},
        {"code": "601808", "name": "中海油服", "sub": "油服工程"},
        {"code": "600583", "name": "海油工程", "sub": "海工装备"},
    ],
    "化学制药": [
        {"code": "600276", "name": "恒瑞医药", "sub": "创新药"},
        {"code": "002422", "name": "科伦药业", "sub": "ADC/制剂"},
        {"code": "000963", "name": "华东医药", "sub": "医美/制剂"},
        {"code": "600196", "name": "复星医药", "sub": "综合制药"},
        {"code": "600521", "name": "华海药业", "sub": "特色原料药"},
    ],
    "银行": [
        {"code": "600036", "name": "招商银行", "sub": "股份制银行"},
        {"code": "601398", "name": "工商银行", "sub": "国有大行"},
        {"code": "601288", "name": "农业银行", "sub": "国有大行"},
        {"code": "601166", "name": "兴业银行", "sub": "股份制银行"},
        {"code": "601009", "name": "南京银行", "sub": "城商行"},
    ],
    "证券": [
        {"code": "600030", "name": "中信证券", "sub": "头部券商"},
        {"code": "300059", "name": "东方财富", "sub": "互联网券商"},
        {"code": "601688", "name": "华泰证券", "sub": "头部券商"},
        {"code": "601211", "name": "国泰君安", "sub": "头部券商"},
        {"code": "601881", "name": "中国银河", "sub": "头部券商"},
    ],
}

LEGACY_ID_ALIAS = {
    "COMP": "元件", "PCB": "元件", "COMM": "通信设备", "CPO": "通信设备",
    "SEMI": "半导体", "CE": "消费电子", "SOFT": "软件开发", "AUTO": "自动化设备",
    "BATT": "电池", "GRID": "电网设备", "AUTO_PARTS": "汽车零部件",
    "MIL": "军工装备", "STEEL": "钢铁", "GOLD": "贵金属",
    "OIL": "油气开采及服务", "PHARMA": "化学制药", "BANK": "银行", "BROKER": "证券",
}

# 同花顺行业名 -> 新浪行业关键字映射（用于动态拉取其余 74 个行业成分股）
THS_TO_SINA_KEYWORDS: Dict[str, List[str]] = {
    "白酒": ["酿酒"], "饮料制造": ["酿酒", "食品"], "食品加工制造": ["食品"],
    "煤炭开采加工": ["煤炭"], "电力": ["电力"], "燃气": ["供水供气"],
    "建筑材料": ["水泥", "玻璃", "建材"], "建筑装饰": ["建筑"],
    "房地产": ["房地产"], "工程机械": ["机械"], "通用设备": ["机械"],
    "专用设备": ["机械"], "医药商业": ["医药"], "生物制品": ["生物制药"],
    "医疗器械": ["医疗器械"], "中药": ["生物制药", "医药"],
    "汽车整车": ["汽车制造"], "白色家电": ["家电"], "黑色家电": ["家电"],
    "服装家纺": ["服装"], "造纸": ["造纸"], "化工": ["化工"],
    "化学原料": ["化工"], "化学制品": ["化工"], "农化制品": ["农药化肥", "化工"],
    "有色金属": ["有色金属"], "小金属": ["有色金属"], "工业金属": ["有色金属"],
    "保险": ["金融"], "多元金融": ["金融"], "机场航运": ["交通运输"],
    "物流": ["交通运输"], "港口航运": ["交通运输"], "传媒": ["传媒娱乐"],
    "影视院线": ["传媒娱乐"], "游戏": ["传媒娱乐", "电子信息"],
    "教育": ["传媒娱乐"], "旅游及酒店": ["酒店旅游"], "零售": ["商业百货"],
    "养殖业": ["农林牧渔"], "种植业与林业": ["农林牧渔"], "农产品加工": ["农林牧渔"],
    "环保": ["环保"], "纺织制造": ["纺织"], "家具家居": ["家具"],
    "美容护理": ["日用化工", "医疗"], "厨卫电器": ["家电"], "小家电": ["家电"],
    "家居用品": ["家具"], "互联网电商": ["商业百货"], "其他社会服务": ["酒店旅游"],
    "其他电源设备": ["发电设备", "电力"], "光伏设备": ["发电设备", "电力"],
    "风电设备": ["发电设备", "电力"], "电机": ["发电设备", "机械"],
    "轨交设备": ["交通设施", "机械"], "通信服务": ["电子信息"],
    "IT服务": ["电子信息"], "计算机设备": ["电子信息"],
    "非金属材料": ["建材", "玻璃", "化工"], "医疗服务": ["医疗", "医药"],
    "塑料制品": ["化工"], "化学纤维": ["化纤", "化工"],
}


class IndustryPanoramaService:
    """行业全景服务（A股全量 90 个一级标准行业）"""

    def __init__(self) -> None:
        self._inflight: Dict[str, asyncio.Task] = {}
        # 同花顺 akshare 内部依赖 PyMiniRacer V8 与反爬频控，必须串行请求防 Length mismatch / 空表
        self._ths_fetch_lock: Optional[asyncio.Lock] = None

    def _get_ths_lock(self) -> asyncio.Lock:
        if self._ths_fetch_lock is None:
            self._ths_fetch_lock = asyncio.Lock()
        return self._ths_fetch_lock

    @property
    def db_manager(self):
        return get_async_db()

    async def get_overview(self, force_refresh: bool = False) -> Dict[str, Any]:
        """获取 A 股全量 90 个一级行业实时热力矩阵（含涨跌幅、主力净流入、涨跌家数与领涨股）"""
        cache_key = "industry_panorama:overview_v3"
        stale_db_data = None
        if not force_refresh:
            mem = dashboard_cache.get(cache_key)
            if mem is not None and _remaining_cache_ttl(mem, 60) is not None:
                return mem
            db_data = await self.db_manager.get_industry_panorama_cache("overview_v3")
            if db_data and db_data.get("aSectors"):
                ttl = _remaining_cache_ttl(db_data, max_age_seconds=60)
                if ttl is not None:
                    dashboard_cache.set(cache_key, db_data, ttl_seconds=ttl)
                    return db_data
                stale_db_data = db_data
            elif mem is not None:
                stale_db_data = mem

        try:
            fresh = await self._run_singleflight("overview_v3", self._compute_overview)
        except Exception as e:
            if stale_db_data is not None:
                logger.warning(f"行业全景概览回源异常，降级返回旧快照: {e}")
                return stale_db_data
            raise
        if fresh and fresh.get("aSectors"):
            return fresh
        return stale_db_data or fresh

    async def get_detail(self, sector_id: str = "半导体", force_refresh: bool = False) -> Dict[str, Any]:
        """获取任意 A 股一级行业的纵深走势与关联上市公司估值明细"""
        sector_name = LEGACY_ID_ALIAS.get(sector_id, sector_id).strip() or "半导体"
        cache_key = f"industry_panorama:detail_v4:{sector_name}"
        stale_db_data = None
        mem = dashboard_cache.get(cache_key)
        db_data = await self.db_manager.get_industry_panorama_cache(f"detail_v4:{sector_name}")
        if _has_valid_kline(db_data):
            stale_db_data = db_data
        elif _has_valid_kline(mem):
            stale_db_data = mem

        if not force_refresh:
            if _has_valid_kline(mem) and _remaining_cache_ttl(mem, 60) is not None:
                return mem
            if (
                _has_valid_kline(db_data)
                and (db_data.get("summary") or {}).get("upCount") is not None
            ):
                ttl = _remaining_cache_ttl(db_data, max_age_seconds=60)
                if ttl is not None:
                    dashboard_cache.set(cache_key, db_data, ttl_seconds=ttl)
                    return db_data

        try:
            fresh = await self._run_singleflight(f"detail_v4:{sector_name}", lambda: self._compute_detail(sector_name))
        except Exception as e:
            if stale_db_data is not None:
                logger.warning(f"行业纵深详情回源异常({sector_name})，降级返回旧有效快照: {e}")
                return stale_db_data
            raise
        if _has_valid_kline(fresh):
            return fresh
        if stale_db_data is not None:
            logger.warning(f"行业纵深详情({sector_name})回源 K 线为空，保留上次有效快照")
            return stale_db_data
        return fresh

    async def _run_singleflight(self, key: str, coro_fn) -> Dict[str, Any]:
        task = self._inflight.get(key)
        if task is None or task.done():
            task = asyncio.create_task(coro_fn())
            self._inflight[key] = task
        try:
            return await task
        finally:
            if self._inflight.get(key) is task and task.done():
                self._inflight.pop(key, None)

    async def _compute_overview(self) -> Dict[str, Any]:
        """实时拉取同花顺全量 90 个 A 股一级行业"""
        industries = await self._fetch_ths_all_industries()
        payload = {
            "isMock": False,
            "updatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "aSectors": industries,
        }
        if industries:
            saved = await self.db_manager.save_industry_panorama_cache("overview_v3", payload)
            if saved:
                dashboard_cache.delete_prefix("industry_panorama:overview_v3")
                ttl = 60 if _is_trading_session() else 1800
                dashboard_cache.set("industry_panorama:overview_v3", payload, ttl_seconds=ttl)
            else:
                logger.warning("行业全景概览写库失败，跳过内存缓存刷新以保留最近成功快照")
        return payload

    async def _compute_detail(self, sector_name: str) -> Dict[str, Any]:
        """构建任意 A 股一级行业的官方指数走势与成分股估值明细"""
        # 1. 解析该行业的成分股清单（优先核心白名单，否则动态查新浪行业成分）
        seed_stocks = await self._resolve_sector_stocks(sector_name)
        stock_codes = [s["code"] for s in seed_stocks]

        # 2. 并发拉取：同花顺官方行业K线、腾讯估值、本地K线5/20日涨幅、新浪个股主力净流、概览快照(取当日涨跌家数与资金流排名)
        hist_task = self._fetch_sector_history(sector_name)
        qt_task = self._fetch_tencent_quotes([_qt_symbol(c) for c in stock_codes])
        kline_task = self._fetch_stocks_week_month_pct(stock_codes)
        flow_task = self._fetch_stocks_fund_flow(stock_codes)
        overview_task = self.get_overview(force_refresh=False)

        kline_data, qt_map, wm_map, flow_map, overview_data = await asyncio.gather(
            hist_task, qt_task, kline_task, flow_task, overview_task
        )

        # 3. 组装关联上市公司估值与涨跌明细（若本地日线未到今日，用腾讯今日现价拼接计算5/20日涨幅）
        today_str = datetime.now().strftime("%Y-%m-%d")
        stocks = []
        for s in seed_stocks:
            q = qt_map.get(_qt_symbol(s["code"]), {})
            wm = wm_map.get(s["code"], {})
            live_price = float(q.get("price") or 0.0)
            w1_val = wm.get("w1", 0.0)
            m1_val = wm.get("m1", 0.0)
            if live_price > 0 and wm.get("lastDate") and wm["lastDate"] < today_str:
                w_base_live = wm.get("wBaseLive") or wm.get("wBase") or 0.0
                m_base_live = wm.get("mBaseLive") or wm.get("mBase") or 0.0
                if w_base_live > 0:
                    w1_val = round((live_price - w_base_live) / w_base_live * 100.0, 2)
                if m_base_live > 0:
                    m1_val = round((live_price - m_base_live) / m_base_live * 100.0, 2)
            stocks.append({
                "code": s["code"],
                "name": q.get("name") or s["name"],
                "sub": s.get("sub") or sector_name,
                "price": round(live_price, 2),
                "pct": round(float(q.get("pct", 0.0)), 2),
                "pe": q.get("pe"),
                "pb": q.get("pb"),
                "mv": round(float(q.get("mv", 0.0)), 2),
                "w1": round(float(w1_val), 2),
                "m1": round(float(m1_val), 2),
                "flow": round(float(flow_map.get(s["code"], 0.0)), 1),
                "returnDate": today_str if live_price > 0 else wm.get("lastDate"),
            })

        # 4. 构建同花顺风格行业概览指标条（最新OHLCV + 今日同花顺涨跌家数/净流/排名）
        day_bars = kline_data.get("day", [])
        latest_bar = day_bars[-1] if day_bars else {}
        prev_bar = day_bars[-2] if len(day_bars) >= 2 else {}
        a_sectors = overview_data.get("aSectors", []) if isinstance(overview_data, dict) else []
        sorted_by_pct = sorted(a_sectors, key=lambda x: -(x.get("pct") or 0))
        rank_idx = next((idx + 1 for idx, x in enumerate(sorted_by_pct) if x.get("name") == sector_name), None)
        sector_ov = next((x for x in a_sectors if x.get("name") == sector_name), {})

        today_str = datetime.now().strftime("%Y-%m-%d")
        is_today_bar = latest_bar.get("date") == today_str
        summary = {
            "name": sector_name,
            "date": latest_bar.get("date") or "",
            "close": latest_bar.get("close", 0.0),
            "open": latest_bar.get("open", 0.0),
            "high": latest_bar.get("high", 0.0),
            "low": latest_bar.get("low", 0.0),
            "preClose": prev_bar.get("close", latest_bar.get("open", 0.0)),
            "chg": latest_bar.get("chg", 0.0),
            "pct": sector_ov.get("pct") if (is_today_bar and sector_ov.get("pct") is not None) else latest_bar.get("pct", 0.0),
            "volumeWan": latest_bar.get("volumeWan", 0.0),
            "amountYi": latest_bar.get("amountYi", 0.0),
            "upCount": sector_ov.get("upCount"),
            "downCount": sector_ov.get("downCount"),
            "mainNetYi": sector_ov.get("flow"),
            "rank": rank_idx,
            "totalSectors": len(a_sectors) or None,
        }

        history = list(reversed(day_bars[-15:]))

        # 5. 细分胶囊（核心行业展示多细分，动态行业展示「全部」）
        sub_groups: Dict[str, List[float]] = defaultdict(list)
        for st in stocks:
            sub_groups[st["sub"]].append(st["pct"])
        avg_all = round(sum(st["pct"] for st in stocks) / len(stocks), 2) if stocks else 0.0
        sub_sectors = [{"name": "全部", "pct": avg_all}]
        if len(sub_groups) > 1:
            for sub_name, pcts in sub_groups.items():
                sub_sectors.append({"name": sub_name, "pct": round(sum(pcts) / len(pcts), 2)})

        payload = {
            "isMock": False,
            "updatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "id": sector_name,
            "title": f"{sector_name} · 行业纵深投研",
            "summary": summary,
            "subSectors": sub_sectors,
            "kline": kline_data,
            "history": history,
            "stocks": stocks,
        }
        if day_bars:
            existing_db = None
            try:
                existing_db = await self.db_manager.get_industry_panorama_cache(f"detail_v4:{sector_name}")
            except Exception:
                existing_db = None
            new_last_date = str(day_bars[-1].get("date") or "")
            old_bars = ((existing_db or {}).get("kline") or {}).get("day") or []
            old_last_date = str(old_bars[-1].get("date") or "") if old_bars else ""
            # 防止同花顺分年分片部分 403 导致 2023/2025 截断旧片覆写更新或更完整的快照
            if old_last_date and new_last_date < old_last_date:
                logger.warning(
                    f"行业纵深详情({sector_name}) 新 K 线最新日 {new_last_date} 早于库内 {old_last_date}，疑似分片限流截断，拒绝覆写"
                )
                return existing_db or payload
            if len(old_bars) >= 100 and len(day_bars) < 100:
                logger.warning(
                    f"行业纵深详情({sector_name}) 新 K 线仅 {len(day_bars)} 根（库内 {len(old_bars)} 根），疑似截断，拒绝覆写"
                )
                return existing_db or payload

            saved = await self.db_manager.save_industry_panorama_cache(f"detail_v4:{sector_name}", payload)
            if saved:
                dashboard_cache.delete_prefix(f"industry_panorama:detail_v4:{sector_name}")
                ttl = 60 if _is_trading_session() else 1800
                dashboard_cache.set(f"industry_panorama:detail_v4:{sector_name}", payload, ttl_seconds=ttl)
            else:
                logger.warning(f"行业纵深详情写库失败({sector_name})，跳过内存缓存刷新以保留最近成功快照")
        else:
            logger.warning(f"行业纵深详情({sector_name}) K 线为空，拒绝覆写数据库与内存缓存（红线3/4）")
        return payload

    async def _resolve_sector_stocks(self, sector_name: str) -> List[Dict[str, str]]:
        """解析行业成分股：16 个核心行业走精细池，其余 74 个行业动态查新浪行业成分（Top 12）"""
        if sector_name in CORE_SEED_MAP:
            return CORE_SEED_MAP[sector_name]

        try:
            df_spot = await asyncio.wait_for(
                asyncio.to_thread(ak.stock_sector_spot, indicator="新浪行业"),
                timeout=6.0,
            )
            if df_spot is not None and not df_spot.empty:
                kws = THS_TO_SINA_KEYWORDS.get(sector_name, []) + [sector_name[:2], sector_name]
                matched_label = None
                for _, row in df_spot.iterrows():
                    b_name = str(row.get("板块") or "")
                    if any(k and k in b_name for k in kws):
                        matched_label = str(row.get("label") or "")
                        break
                if matched_label:
                    df_cons = await asyncio.wait_for(
                        asyncio.to_thread(ak.stock_sector_detail, sector=matched_label),
                        timeout=6.0,
                    )
                    if df_cons is not None and not df_cons.empty:
                        if "amount" in df_cons.columns:
                            df_cons = df_cons.sort_values("amount", ascending=False)
                        out = []
                        for _, r in df_cons.head(12).iterrows():
                            code = str(r.get("code") or "").strip().zfill(6)
                            name = str(r.get("name") or "").strip()
                            if code and name:
                                out.append({"code": code, "name": name, "sub": sector_name})
                        if out:
                            return out
        except Exception as e:
            logger.warning(f"动态获取行业({sector_name})成分股失败: {e}")

        # 兜底：从同花顺行业领涨股 + 本地 stock_code_dict 匹配至少返回该行业领涨龙头
        try:
            ov = await self.get_overview(force_refresh=False)
            hit = next((x for x in ov.get("aSectors", []) if x.get("name") == sector_name), None)
            leader_name = (hit or {}).get("leader", "").strip()
            if leader_name:
                async with self.db_manager.pool.acquire() as conn:
                    async with conn.cursor(asyncmy.cursors.DictCursor) as cur:
                        await cur.execute(
                            "SELECT code, name FROM stock_code_dict WHERE REPLACE(name, ' ', '') = %s LIMIT 1",
                            (leader_name.replace(" ", ""),),
                        )
                        row = await cur.fetchone()
                        if row:
                            return [{"code": str(row["code"]).zfill(6), "name": row["name"], "sub": sector_name}]
        except Exception as e:
            logger.warning(f"领涨股兜底({sector_name})失败: {e}")

        return []

    async def _fetch_ths_all_industries(self) -> List[Dict[str, Any]]:
        """拉取同花顺行业资金流 + 行业涨跌汇总（单线程依次执行防 MiniRacer V8 并发冲突，~0.25s）"""
        def _sync_fetch():
            df_flow = ak.stock_fund_flow_industry(symbol="即时")
            df_sum = None
            try:
                df_sum = ak.stock_board_industry_summary_ths()
            except Exception:
                df_sum = None
            return df_flow, df_sum

        try:
            df_flow, df_sum = await asyncio.wait_for(asyncio.to_thread(_sync_fetch), timeout=8.0)

            sum_map: Dict[str, Dict[str, Any]] = {}
            if df_sum is not None and not df_sum.empty:
                for srow in df_sum.to_dict("records"):
                    bname = str(srow.get("板块") or "").strip()
                    if not bname:
                        continue
                    sum_map[bname] = {
                        "upCount": int(srow.get("上涨家数") or 0),
                        "downCount": int(srow.get("下跌家数") or 0),
                    }

            if df_flow is None or df_flow.empty:
                return []

            out = []
            for row in df_flow.to_dict("records"):
                name = str(row.get("行业") or "").strip()
                if not name:
                    continue
                counts = sum_map.get(name, {})
                out.append({
                    "id": name,
                    "name": name,
                    "pct": round(float(row.get("行业-涨跌幅") or 0.0), 2),
                    "flow": round(float(row.get("净额") or 0.0), 2),
                    "inflow": round(float(row.get("流入资金") or 0.0), 2),
                    "outflow": round(float(row.get("流出资金") or 0.0), 2),
                    "stockCount": int(row.get("公司家数") or 0),
                    "upCount": counts.get("upCount"),
                    "downCount": counts.get("downCount"),
                    "leader": str(row.get("领涨股") or "").strip(),
                    "leaderPct": round(float(row.get("领涨股-涨跌幅") or 0.0), 2),
                })
            return out
        except Exception as e:
            logger.warning(f"同花顺全量行业获取失败: {e}")
            return []

    async def _fetch_tencent_quotes(self, symbols: List[str]) -> Dict[str, Dict[str, Any]]:
        """批量请求腾讯行情接口"""
        if not symbols:
            return {}
        out: Dict[str, Dict[str, Any]] = {}
        try:
            url = f"https://qt.gtimg.cn/q={','.join(symbols)}"
            async with httpx.AsyncClient(timeout=4.0, trust_env=False) as client:
                resp = await client.get(url)
            for line in resp.text.split(";"):
                if "=" not in line or "~" not in line:
                    continue
                lhs, rhs = line.split("=", 1)
                sym = lhs.strip().replace("v_", "")
                parts = rhs.strip().strip('"').split("~")
                if len(parts) < 35:
                    continue
                pe_val = None
                pb_val = None
                mv_val = 0.0
                if len(parts) > 46:
                    try:
                        pe_val = float(parts[39]) if parts[39] else None
                    except ValueError:
                        pe_val = None
                    try:
                        mv_val = float(parts[44]) if parts[44] else 0.0
                    except ValueError:
                        mv_val = 0.0
                    try:
                        pb_val = float(parts[46]) if parts[46] else None
                    except ValueError:
                        pb_val = None
                out[sym] = {
                    "name": parts[1].strip(),
                    "price": float(parts[3] or 0.0),
                    "pct": float(parts[32] or 0.0),
                    "pe": pe_val,
                    "mv": mv_val,
                    "pb": pb_val,
                }
        except Exception as e:
            logger.warning(f"腾讯批量行情请求失败: {e}")
        return out

    async def _fetch_ths_today_bar(self, sector_name: str) -> Dict[str, Any]:
        """拉取同花顺行业当日实时/收盘 K 线（today.js），补齐 2026.js 历史归档延迟"""
        try:
            code = _THS_CODE_MAP.get(sector_name)
            if not code:
                async with self._get_ths_lock():
                    if sector_name not in _THS_CODE_MAP:
                        df_codes = await asyncio.wait_for(asyncio.to_thread(ak.stock_board_industry_name_ths), timeout=3.0)
                        if df_codes is not None and not df_codes.empty:
                            for _, r in df_codes.iterrows():
                                n, c = str(r.get("name") or "").strip(), str(r.get("code") or "").strip()
                                if n and c:
                                    _THS_CODE_MAP[n] = c
                code = _THS_CODE_MAP.get(sector_name)
            if not code:
                return {}
            url = f"https://d.10jqka.com.cn/v4/line/bk_{code}/01/today.js"
            async with httpx.AsyncClient(timeout=2.5, trust_env=False) as client:
                resp = await client.get(
                    url,
                    headers={"Referer": "http://q.10jqka.com.cn", "User-Agent": "Mozilla/5.0"},
                )
            if resp.status_code != 200:
                return {}
            m = re.search(r"\((\{.*\})\)", resp.text)
            if not m:
                return {}
            payload = json.loads(m.group(1))
            raw = payload.get(f"bk_{code}")
            if not isinstance(raw, dict):
                return {}
            d_raw = str(raw.get("1") or "").strip()
            if len(d_raw) != 8 or not d_raw.isdigit():
                return {}
            dt_str = f"{d_raw[:4]}-{d_raw[4:6]}-{d_raw[6:8]}"
            open_v = float(raw.get("7") or 0.0)
            high_v = float(raw.get("8") or 0.0)
            low_v = float(raw.get("9") or 0.0)
            close_v = float(raw.get("11") or 0.0)
            vol_raw = float(raw.get("13") or 0.0)
            amt_raw = float(raw.get("19") or 0.0)
            if close_v <= 0:
                return {}
            return {
                "date": dt_str,
                "open": round(open_v if open_v > 0 else close_v, 2),
                "high": round(high_v if high_v > 0 else close_v, 2),
                "low": round(low_v if low_v > 0 else close_v, 2),
                "close": round(close_v, 2),
                "volumeWan": round(vol_raw / 1e6, 2),
                "amountYi": round(amt_raw / 1e8, 2),
            }
        except Exception as e:
            logger.debug(f"同花顺今日K线(today.js)获取跳过({sector_name}): {e}")
            return {}

    async def _fetch_sector_history(self, sector_name: str) -> Dict[str, List[Dict[str, Any]]]:
        """拉取同花顺官方一级行业多年历史K线（日线/周线/月线 OHLCV）并合并今日 today.js"""
        start_str = (datetime.now() - timedelta(days=1150)).strftime("%Y%m%d")
        end_str = datetime.now().strftime("%Y%m%d")

        def _sync_fetch_and_parse():
            if not _THS_CODE_MAP:
                df_codes = ak.stock_board_industry_name_ths()
                if df_codes is not None and not df_codes.empty:
                    for r in df_codes.to_dict("records"):
                        n, c = str(r.get("name") or "").strip(), str(r.get("code") or "").strip()
                        if n and c:
                            _THS_CODE_MAP[n] = c
            df = ak.stock_board_industry_index_ths(
                symbol=sector_name,
                start_date=start_str,
                end_date=end_str,
            )
            if df is None or df.empty:
                return []
            records = df.sort_values("日期").to_dict("records")
            bars: List[Dict[str, Any]] = []
            prev_close = None
            for rec in records:
                dt_str = str(rec.get("日期") or "")[:10]
                open_v = float(rec.get("开盘价") or 0.0)
                high_v = float(rec.get("最高价") or 0.0)
                low_v = float(rec.get("最低价") or 0.0)
                close_v = float(rec.get("收盘价") or 0.0)
                vol_raw = float(rec.get("成交量") or 0.0)
                amt_raw = float(rec.get("成交额") or 0.0)
                if not dt_str or close_v <= 0:
                    continue
                open_v = open_v if open_v > 0 else close_v
                high_v = high_v if high_v > 0 else max(open_v, close_v)
                low_v = low_v if low_v > 0 else min(open_v, close_v)
                chg_v = round(close_v - prev_close, 2) if prev_close else round(close_v - open_v, 2)
                pct_v = round((close_v - prev_close) / prev_close * 100.0, 2) if prev_close else (
                    round((close_v - open_v) / open_v * 100.0, 2) if open_v > 0 else 0.0
                )
                prev_close = close_v
                bars.append({
                    "date": dt_str,
                    "open": round(open_v, 2),
                    "high": round(high_v, 2),
                    "low": round(low_v, 2),
                    "close": round(close_v, 2),
                    "idx": round(close_v, 2),
                    "chg": chg_v,
                    "pct": pct_v,
                    "volumeWan": round(vol_raw / 1e6, 2),
                    "amountYi": round(amt_raw / 1e8, 2),
                })
            return bars

        def _sync_aggregate_all(day_bars: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
            def _aggregate_bars(bars: List[Dict[str, Any]], key_fn) -> List[Dict[str, Any]]:
                grouped: Dict[str, List[Dict[str, Any]]] = {}
                for b in bars:
                    k = key_fn(b["date"])
                    grouped.setdefault(k, []).append(b)
                out: List[Dict[str, Any]] = []
                p_close = None
                for k in sorted(grouped.keys()):
                    chunk = grouped[k]
                    o = chunk[0]["open"]
                    c = chunk[-1]["close"]
                    h = max(x["high"] for x in chunk)
                    l = min(x["low"] for x in chunk)
                    v = round(sum(x["volumeWan"] for x in chunk), 2)
                    a = round(sum(x["amountYi"] for x in chunk), 2)
                    chg = round(c - p_close, 2) if p_close else round(c - o, 2)
                    pct = round((c - p_close) / p_close * 100.0, 2) if p_close else (
                        round((c - o) / o * 100.0, 2) if o > 0 else 0.0
                    )
                    p_close = c
                    out.append({
                        "date": chunk[-1]["date"],
                        "open": o,
                        "high": h,
                        "low": l,
                        "close": c,
                        "idx": c,
                        "chg": chg,
                        "pct": pct,
                        "volumeWan": v,
                        "amountYi": a,
                    })
                return out

            week_bars = _aggregate_bars(
                day_bars,
                lambda d: f"{date.fromisoformat(d).isocalendar()[0]}-W{date.fromisoformat(d).isocalendar()[1]:02d}"
            )
            month_bars = _aggregate_bars(day_bars, lambda d: d[:7])
            return {
                "day": day_bars[-250:],
                "week": week_bars[-150:],
                "month": month_bars[-60:],
            }

        try:
            async with self._get_ths_lock():
                day_bars = await asyncio.wait_for(asyncio.to_thread(_sync_fetch_and_parse), timeout=10.0)
            today_bar = await self._fetch_ths_today_bar(sector_name)
            if not day_bars:
                logger.warning(f"同花顺行业K线返回空表({sector_name}), today_bar={'ok' if today_bar else 'empty'}")
            if not day_bars and not today_bar:
                return {"day": [], "week": [], "month": []}

            if today_bar and today_bar.get("date"):
                if day_bars and day_bars[-1]["date"] == today_bar["date"]:
                    base_prev = day_bars[-2]["close"] if len(day_bars) >= 2 else today_bar["open"]
                    day_bars[-1] = {
                        **today_bar,
                        "idx": today_bar["close"],
                        "chg": round(today_bar["close"] - base_prev, 2),
                        "pct": round((today_bar["close"] - base_prev) / base_prev * 100.0, 2) if base_prev > 0 else 0.0,
                    }
                elif not day_bars or today_bar["date"] > day_bars[-1]["date"]:
                    base_prev = day_bars[-1]["close"] if day_bars else today_bar["open"]
                    day_bars.append({
                        **today_bar,
                        "idx": today_bar["close"],
                        "chg": round(today_bar["close"] - base_prev, 2),
                        "pct": round((today_bar["close"] - base_prev) / base_prev * 100.0, 2) if base_prev > 0 else 0.0,
                    })

            if len(day_bars) > 1:
                day_bars = day_bars[1:]

            return await asyncio.to_thread(_sync_aggregate_all, day_bars)
        except Exception as e:
            logger.warning(f"同花顺行业K线获取失败({sector_name}): {e}")
        return {"day": [], "week": [], "month": []}

    async def _fetch_stocks_week_month_pct(self, codes: List[str]) -> Dict[str, Dict[str, float]]:
        """批量查本地 stock_kline_daily 计算近一周(5日)、近一月(20日)真实涨幅"""
        if not codes:
            return {}
        placeholders = ",".join(["%s"] * len(codes))
        min_dt = (datetime.now() - timedelta(days=50)).strftime("%Y-%m-%d")

        async with self.db_manager.pool.acquire() as conn:
            async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                await cursor.execute(
                    f"""SELECT code, trade_date, close_price
                        FROM stock_kline_daily
                        WHERE code IN ({placeholders}) AND trade_date >= %s
                        ORDER BY code ASC, trade_date ASC""",
                    tuple(codes) + (min_dt,),
                )
                rows = await cursor.fetchall() or []

        grouped: Dict[str, List[tuple[str, float]]] = defaultdict(list)
        for r in rows:
            c = float(r.get("close_price") or 0.0)
            dt_val = str(r.get("trade_date") or "")[:10]
            if c > 0 and dt_val:
                series = grouped[str(r["code"])]
                if not series or series[-1][0] != dt_val:
                    series.append((dt_val, c))

        out: Dict[str, Dict[str, Any]] = {}
        for code, items in grouped.items():
            if not items:
                continue
            closes = [p for _, p in items]
            latest = closes[-1]
            w_base = closes[-6] if len(closes) >= 6 else closes[0]
            m_base = closes[-21] if len(closes) >= 21 else closes[0]
            # When appending live today price on top of yesterday-latest local kline, base shifts by 1.
            w_base_live = closes[-5] if len(closes) >= 5 else closes[0]
            m_base_live = closes[-20] if len(closes) >= 20 else closes[0]
            out[code] = {
                "w1": round((latest - w_base) / w_base * 100.0, 2) if len(closes) >= 2 and w_base > 0 else 0.0,
                "m1": round((latest - m_base) / m_base * 100.0, 2) if len(closes) >= 2 and m_base > 0 else 0.0,
                "wBase": w_base,
                "mBase": m_base,
                "wBaseLive": w_base_live,
                "mBaseLive": m_base_live,
                "lastDate": items[-1][0],
            }
        return out

    async def _fetch_stocks_fund_flow(self, codes: List[str]) -> Dict[str, float]:
        """并发请求新浪财经个股主力净流入（单位：万元）"""
        if not codes:
            return {}

        async def _fetch_one(client: httpx.AsyncClient, code: str) -> tuple[str, float]:
            sym = _qt_symbol(code)
            url = "https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/MoneyFlow.ssi_ssfx_flzjtj"
            try:
                resp = await client.get(
                    url,
                    params={"daima": sym},
                    headers={"User-Agent": "Mozilla/5.0", "Referer": "https://finance.sina.com.cn/"},
                )
                data = resp.json()
                item = data[0] if isinstance(data, list) and data else (data if isinstance(data, dict) else None)
                if isinstance(item, dict) and item:
                    if "r0_in" in item or "r1_in" in item:
                        r0_net = float(item.get("r0_in") or 0) - float(item.get("r0_out") or 0)
                        r1_net = float(item.get("r1_in") or 0) - float(item.get("r1_out") or 0)
                        net_yuan = r0_net + r1_net
                    else:
                        net_yuan = float(item.get("r0x_net") or item.get("r0_net") or 0.0)
                    return code, round(net_yuan / 10000.0, 1)
            except Exception:
                pass
            return code, 0.0

        async with httpx.AsyncClient(timeout=2.5, trust_env=False) as client:
            pairs = await asyncio.gather(*[_fetch_one(client, c) for c in codes], return_exceptions=True)

        return {p[0]: p[1] for p in pairs if isinstance(p, tuple)}


industry_panorama_service = IndustryPanoramaService()

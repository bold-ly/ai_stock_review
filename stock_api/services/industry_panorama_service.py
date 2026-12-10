"""
行业全景服务层 (Industry Panorama Service)

聚焦 A 股全市场 90 个同花顺标准一级行业：
- 概览：0.11s 实时拉取同花顺全量 90 个行业涨跌幅、主力净流入、领涨股与公司家数；
- 纵深明细：同花顺官方行业历史指数 + 行业成分股（16 个高频行业直取精细细分池，其余行业通过新浪行业成分接口动态获取）+ 腾讯估值 + 新浪个股主力净流 + 本地日线 5/20 日涨幅。
严格遵守异步非阻塞、singleflight 防击穿与先写库再清缓存规范。
"""
import asyncio
import logging
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any, Dict, List

import akshare as ak
import asyncmy
import httpx

from core.cache_utils import dashboard_cache
from stock_ai_system.db_manager_async import get_async_db

logger = logging.getLogger(__name__)


def _is_trading_session() -> bool:
    now = datetime.now()
    if now.weekday() >= 5:
        return False
    hm = now.hour * 100 + now.minute
    return 925 <= hm <= 1510


def _qt_symbol(code: str) -> str:
    c = str(code).strip()
    if c.startswith(("6", "9", "5")):
        return f"sh{c}"
    if c.startswith(("4", "8", "92")):
        return f"bj{c}"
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

    @property
    def db_manager(self):
        return get_async_db()

    async def get_overview(self, force_refresh: bool = False) -> Dict[str, Any]:
        """获取 A 股全量 90 个一级行业实时热力矩阵（含涨跌幅、主力净流入、领涨股与公司家数）"""
        cache_key = "industry_panorama:overview_v2"
        if not force_refresh:
            mem = dashboard_cache.get(cache_key)
            if mem is not None:
                return mem
            db_data = await self.db_manager.get_industry_panorama_cache("overview_v2")
            if db_data and db_data.get("aSectors"):
                ttl = 60 if _is_trading_session() else 1800
                dashboard_cache.set(cache_key, db_data, ttl_seconds=ttl)
                return db_data

        return await self._run_singleflight("overview_v2", self._compute_overview)

    async def get_detail(self, sector_id: str = "半导体", force_refresh: bool = False) -> Dict[str, Any]:
        """获取任意 A 股一级行业的纵深走势与关联上市公司估值明细"""
        sector_name = LEGACY_ID_ALIAS.get(sector_id, sector_id).strip() or "半导体"
        cache_key = f"industry_panorama:detail_v2:{sector_name}"
        if not force_refresh:
            mem = dashboard_cache.get(cache_key)
            if mem is not None:
                return mem
            db_data = await self.db_manager.get_industry_panorama_cache(f"detail_v2:{sector_name}")
            if db_data and (db_data.get("stocks") or db_data.get("history")):
                ttl = 90 if _is_trading_session() else 1800
                dashboard_cache.set(cache_key, db_data, ttl_seconds=ttl)
                return db_data

        return await self._run_singleflight(f"detail_v2:{sector_name}", lambda: self._compute_detail(sector_name))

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
            await self.db_manager.save_industry_panorama_cache("overview_v2", payload)
            dashboard_cache.delete_prefix("industry_panorama:overview_v2")
            ttl = 60 if _is_trading_session() else 1800
            dashboard_cache.set("industry_panorama:overview_v2", payload, ttl_seconds=ttl)
        return payload

    async def _compute_detail(self, sector_name: str) -> Dict[str, Any]:
        """构建任意 A 股一级行业的官方指数走势与成分股估值明细"""
        # 1. 解析该行业的成分股清单（优先核心白名单，否则动态查新浪行业成分）
        seed_stocks = await self._resolve_sector_stocks(sector_name)
        stock_codes = [s["code"] for s in seed_stocks]

        # 2. 并发拉取：同花顺官方行业历史指数、腾讯估值、本地K线5/20日涨幅、新浪个股主力净流
        hist_task = self._fetch_sector_history(sector_name)
        qt_task = self._fetch_tencent_quotes([_qt_symbol(c) for c in stock_codes])
        kline_task = self._fetch_stocks_week_month_pct(stock_codes)
        flow_task = self._fetch_stocks_fund_flow(stock_codes)

        history, qt_map, wm_map, flow_map = await asyncio.gather(
            hist_task, qt_task, kline_task, flow_task
        )

        # 3. 组装关联上市公司估值与涨跌明细
        stocks = []
        for s in seed_stocks:
            q = qt_map.get(_qt_symbol(s["code"]), {})
            wm = wm_map.get(s["code"], {})
            stocks.append({
                "code": s["code"],
                "name": q.get("name") or s["name"],
                "sub": s.get("sub") or sector_name,
                "price": round(float(q.get("price", 0.0)), 2),
                "pct": round(float(q.get("pct", 0.0)), 2),
                "pe": q.get("pe"),
                "pb": q.get("pb"),
                "mv": round(float(q.get("mv", 0.0)), 2),
                "w1": round(float(wm.get("w1", 0.0)), 2),
                "m1": round(float(wm.get("m1", 0.0)), 2),
                "flow": round(float(flow_map.get(s["code"], 0.0)), 1),
            })

        # 4. 最新一日行业净流入若为 0，用成分股新浪资金流聚合兜底
        if history and all(h.get("flow", 0) == 0 for h in history):
            total_flow_yi = round(sum(st["flow"] for st in stocks) / 10000.0, 2)
            history[0]["flow"] = total_flow_yi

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
            "id": sector_name,
            "title": f"{sector_name} · 行业纵深投研",
            "subSectors": sub_sectors,
            "history": history[:15],
            "stocks": stocks,
        }
        await self.db_manager.save_industry_panorama_cache(f"detail_v2:{sector_name}", payload)
        dashboard_cache.delete_prefix(f"industry_panorama:detail_v2:{sector_name}")
        ttl = 90 if _is_trading_session() else 1800
        dashboard_cache.set(f"industry_panorama:detail_v2:{sector_name}", payload, ttl_seconds=ttl)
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
        """同花顺行业资金流实时汇总（0.11s 覆盖全部 90 个一级行业）"""
        try:
            df = await asyncio.wait_for(
                asyncio.to_thread(ak.stock_fund_flow_industry, symbol="即时"),
                timeout=6.0,
            )
            if df is None or df.empty:
                return []
            out = []
            for _, row in df.iterrows():
                name = str(row.get("行业") or "").strip()
                if not name:
                    continue
                out.append({
                    "id": name,
                    "name": name,
                    "pct": round(float(row.get("行业-涨跌幅") or 0.0), 2),
                    "flow": round(float(row.get("净额") or 0.0), 2),
                    "inflow": round(float(row.get("流入资金") or 0.0), 2),
                    "outflow": round(float(row.get("流出资金") or 0.0), 2),
                    "stockCount": int(row.get("公司家数") or 0),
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

    async def _fetch_sector_history(self, sector_name: str) -> List[Dict[str, Any]]:
        """拉取同花顺官方一级行业历史指数（0.14s~0.24s）"""
        history_map: Dict[str, Dict[str, Any]] = {}
        start_str = (datetime.now() - timedelta(days=35)).strftime("%Y%m%d")
        end_str = datetime.now().strftime("%Y%m%d")
        try:
            df = await asyncio.wait_for(
                asyncio.to_thread(
                    ak.stock_board_industry_index_ths,
                    symbol=sector_name,
                    start_date=start_str,
                    end_date=end_str,
                ),
                timeout=6.0,
            )
            if df is not None and not df.empty:
                records = df.sort_values("日期").to_dict("records")
                prev_close = None
                for rec in records:
                    dt = str(rec.get("日期") or "")[:10]
                    close_v = float(rec.get("收盘价") or 0.0)
                    if not dt or close_v <= 0:
                        continue
                    chg_v = round(close_v - prev_close, 2) if prev_close else 0.0
                    pct_v = round((close_v - prev_close) / prev_close * 100.0, 2) if prev_close else 0.0
                    prev_close = close_v
                    history_map[dt] = {
                        "date": dt,
                        "idx": round(close_v, 2),
                        "chg": chg_v,
                        "pct": pct_v,
                        "flow": 0.0,
                    }
                sorted_keys = sorted(history_map.keys())
                if len(sorted_keys) > 1:
                    history_map.pop(sorted_keys[0], None)
                return [history_map[d] for d in sorted(history_map.keys(), reverse=True)[:15]]
        except Exception as e:
            logger.warning(f"同花顺行业指数获取失败({sector_name}): {e}")
        return []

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

        grouped: Dict[str, List[float]] = defaultdict(list)
        for r in rows:
            c = float(r.get("close_price") or 0.0)
            if c > 0:
                grouped[str(r["code"])].append(c)

        out: Dict[str, Dict[str, float]] = {}
        for code, closes in grouped.items():
            if len(closes) < 2:
                continue
            latest = closes[-1]
            w_base = closes[-6] if len(closes) >= 6 else closes[0]
            m_base = closes[-21] if len(closes) >= 21 else closes[0]
            out[code] = {
                "w1": round((latest - w_base) / w_base * 100.0, 2) if w_base > 0 else 0.0,
                "m1": round((latest - m_base) / m_base * 100.0, 2) if m_base > 0 else 0.0,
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

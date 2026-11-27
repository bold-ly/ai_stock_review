import logging
import time
import asyncio
from typing import Dict, List, Any, Optional
from asyncmy.cursors import DictCursor
from stock_ai_system.db_manager_async import get_async_db
from stock_ai_system.eastmoney_api import fetch_all_stocks_snapshot_cached

logger = logging.getLogger(__name__)


def _finite(val, default: float = 0.0) -> float:
    """把行情字段收成有限浮点，避免 None/NaN 传到前端。"""
    try:
        number = float(val)
    except (TypeError, ValueError):
        return default
    if number != number or number in (float("inf"), float("-inf")):
        return default
    return number


# 热门风口经典产业链知识拓扑（作为高可靠投研骨架，保障核心主线 100% 具备高质量三段结构）
CANONICAL_CHAINS = {
    "cpo": {
        "id": "cpo",
        "name": "CPO / 光模块",
        "category": "电子",
        "icon": "⚡",
        "hotLevel": 98,
        "isHot": True,
        "tags": ["AI算力基建", "高景气", "800G/1.6T"],
        "summary": "AI算力爆发直接带动800G/1.6T高速光模块需求倍增，中游光模块与上游光芯片为核心价值量环节。",
        "swimlanes": [
            {
                "level": "upstream",
                "name": "上游 · 核心部件与原材料",
                "subSegments": [
                    {
                        "name": "光芯片/激光器 (EML/CW/VCSEL)",
                        "desc": "技术壁垒最高，占成本30%~40%，国产替代核心攻坚点",
                        "stocks": ["688048"]
                    },
                    {
                        "name": "光器件/光引擎/结构件",
                        "desc": "光纤阵列、光隔离器、高精密陶瓷插芯及结构组件",
                        "stocks": ["300394", "300548", "300502", "002281", "600487"]
                    },
                    {
                        "name": "高频高速PCB/基板",
                        "desc": "M7/M8高多层高频高速印制电路板",
                        "stocks": ["002463", "603386", "002916", "600183"]
                    }
                ]
            },
            {
                "level": "midstream",
                "name": "中游 · 制造封装与模组集成",
                "subSegments": [
                    {
                        "name": "数通高速光模块 (400G/800G/1.6T)",
                        "desc": "全球出货量主力，头部厂商直供海外北美云巨头与算力中枢",
                        "stocks": ["300308", "300502", "603083"]
                    },
                    {
                        "name": "电信级光模块 / 综合光器件",
                        "desc": "面向5G-A承载网、固网接入及数据中心互联",
                        "stocks": ["002281", "002792", "300620", "600498", "688205"]
                    },
                    {
                        "name": "CPO光电共封装技术方案",
                        "desc": "突破传统铜连接与功耗瓶颈的下一代颠覆性光电融合封装架构",
                        "stocks": ["300308", "300394", "603083", "002281"]
                    }
                ]
            },
            {
                "level": "downstream",
                "name": "下游 · 算力中心与终端场景",
                "subSegments": [
                    {
                        "name": "AI智算中心 / 云计算基础设施",
                        "desc": "大模型训练集群直接拉动万卡互联与大规模光互连",
                        "stocks": ["601138", "000977", "603881"]
                    },
                    {
                        "name": "数据中心交换机 / 路由器设备",
                        "desc": "51.2T/102.4T大容量交换机是高速光模块的核心承载载体",
                        "stocks": ["000063", "300504", "002396"]
                    },
                    {
                        "name": "电信运营商与专网算力网络",
                        "desc": "中国移动、中国电信等全光算力网及算力调度枢纽",
                        "stocks": ["600941", "601728", "600050"]
                    }
                ]
            }
        ]
    },
    "storage": {
        "id": "storage",
        "name": "存储芯片",
        "category": "电子",
        "icon": "💾",
        "hotLevel": 95,
        "isHot": True,
        "tags": ["半导体周期", "HBM", "自主可控"],
        "summary": "全球原厂挺价与AI端侧落地推升存储周期景气度，利基存储与模组封测率先迎来业绩修复。",
        "swimlanes": [
            {
                "level": "upstream",
                "name": "上游 · 材料与半导体设备",
                "subSegments": [
                    {
                        "name": "硅片/电子特气/靶材",
                        "desc": "大硅片与超高纯特气等关键晶圆原材料",
                        "stocks": ["688126", "688268", "300655"]
                    },
                    {
                        "name": "存储制造与量测设备",
                        "desc": "薄膜沉积、刻蚀与存储专用测试分选机",
                        "stocks": ["002371", "688012", "688072", "688200"]
                    }
                ]
            },
            {
                "level": "midstream",
                "name": "中游 · 芯片设计与封测模组",
                "subSegments": [
                    {
                        "name": "NOR Flash / SLC NAND 利基存储",
                        "desc": "汽车电子、工业物联网及端侧AI高景气利基存储芯片",
                        "stocks": ["603986", "300223", "688123"]
                    },
                    {
                        "name": "DRAM / 内存接口与配套芯片",
                        "desc": "DDR5渗透率与子代迭代加速，服务器主内存高毛利核心标的",
                        "stocks": ["688008", "603986"]
                    },
                    {
                        "name": "SSD / 存储模组与先进封测",
                        "desc": "企业级SSD放量与自主封测基地建设",
                        "stocks": ["688525", "301308", "600584", "002156"]
                    }
                ]
            },
            {
                "level": "downstream",
                "name": "下游 · 场景与终端应用",
                "subSegments": [
                    {
                        "name": "AI 服务器与数据中心存储",
                        "desc": "高吞吐海量算力训练对全闪存储与HBM需求迫切",
                        "stocks": ["601138", "000977", "603019"]
                    },
                    {
                        "name": "智能手机 / PC / 穿戴消费电子",
                        "desc": "端侧AI Agent催化单机DRAM/NAND容量提升50%以上",
                        "stocks": ["002475", "688036", "300433"]
                    },
                    {
                        "name": "智能汽车与工业物联网",
                        "desc": "车规级存储芯片在智能座舱与高阶智驾中不可或缺",
                        "stocks": ["002920", "600699", "603596"]
                    }
                ]
            }
        ]
    },
    "computing": {
        "id": "computing",
        "name": "算力 / 服务器",
        "category": "计算机",
        "icon": "🖥️",
        "hotLevel": 96,
        "isHot": True,
        "tags": ["国产GPU", "服务器整机", "液冷温控"],
        "summary": "AI算力为数字经济与国家战略底座，自主算力芯片突破与绿色液冷温控成为确定性主线。",
        "swimlanes": [
            {
                "level": "upstream",
                "name": "上游 · 算力芯片与基础组件",
                "subSegments": [
                    {
                        "name": "AI 加速芯片 (GPU/NPU/DCU)",
                        "desc": "算力核心大脑，国产大模型训推一体化核心底座",
                        "stocks": ["688256", "688041", "300474"]
                    },
                    {
                        "name": "服务器电源与高速互联铜缆",
                        "desc": "大功率高转换率钛金电源与DAC/ACC高速铜互连",
                        "stocks": ["300870", "300679"]
                    },
                    {
                        "name": "液冷温控系统 (冷板/浸没)",
                        "desc": "单机柜功率突破40kW必备，PUE严控驱动液冷渗透加速",
                        "stocks": ["002837", "300499"]
                    }
                ]
            },
            {
                "level": "midstream",
                "name": "中游 · 服务器整机与系统集成",
                "subSegments": [
                    {
                        "name": "AI 算力服务器整机",
                        "desc": "高集成度8卡/16卡AI服务器系统设计与量产交付",
                        "stocks": ["000977", "601138", "000066"]
                    },
                    {
                        "name": "自主算力架构与超算集群",
                        "desc": "安全可靠信创算力平台与国家级超算中心承建商",
                        "stocks": ["603019"]
                    }
                ]
            },
            {
                "level": "downstream",
                "name": "下游 · 算力租用与行业大模型应用",
                "subSegments": [
                    {
                        "name": "算力租赁与运营调度服务",
                        "desc": "跨区域算力调度网与公共算力开放平台运营",
                        "stocks": ["603881", "300383"]
                    },
                    {
                        "name": "垂直行业 AI 行业赋能 (金融/政务/工业)",
                        "desc": "工业视觉质检、金融大模型决策与智慧政务落地",
                        "stocks": ["300418", "688158", "002410", "002230"]
                    }
                ]
            }
        ]
    },
    "robot": {
        "id": "robot",
        "name": "人形机器人",
        "category": "机械设备",
        "icon": "🤖",
        "hotLevel": 93,
        "isHot": True,
        "tags": ["具身智能", "精密传动", "灵巧手"],
        "summary": "人形机器人步入量产前夜，减速器、丝杠、无框力矩电机与六维力传感器构筑核心价值堡垒。",
        "swimlanes": [
            {
                "level": "upstream",
                "name": "上游 · 核心零部件与传感器",
                "subSegments": [
                    {
                        "name": "行星滚柱丝杠 / 梯形丝杠",
                        "desc": "线性执行器核心传动部件，加工精度要求极高",
                        "stocks": []
                    },
                    {
                        "name": "谐波 / RV精密减速器",
                        "desc": "旋转关节核心部件，轻量化与高扭矩刚性",
                        "stocks": ["688017", "002896", "002472"]
                    },
                    {
                        "name": "空心杯电机 / 无框力矩电机",
                        "desc": "灵巧手与高动态关节驱动心脏，响应速度极快",
                        "stocks": ["300124"]
                    },
                    {
                        "name": "六维力矩传感器与触觉感知",
                        "desc": "末端触觉与关节受力反馈关键传感器",
                        "stocks": ["688322"]
                    }
                ]
            },
            {
                "level": "midstream",
                "name": "中游 · 关节总成与本体制造",
                "subSegments": [
                    {
                        "name": "旋转/直线关节模组总成",
                        "desc": "电机+减速器+编码器高度一体化集成关节总成",
                        "stocks": ["002896"]
                    },
                    {
                        "name": "人形机器人本体组装与结构件",
                        "desc": "轻量化铝镁合金骨架、PEEK特种工程塑料与本体装配",
                        "stocks": ["002896"]
                    }
                ]
            },
            {
                "level": "downstream",
                "name": "下游 · 场景示范与产业落地",
                "subSegments": [
                    {
                        "name": "智能制造 / 汽车产线巡检搬运",
                        "desc": "工厂结构化产线率先试点物料搬运与精密装配",
                        "stocks": []
                    },
                    {
                        "name": "特种作业 / 巡防与仓储物流",
                        "desc": "电网变电站巡检、应急救援与无人自动化仓储",
                        "stocks": ["300486"]
                    }
                ]
            }
        ]
    },
    "low_altitude": {
        "id": "low_altitude",
        "name": "低空经济 / eVTOL",
        "category": "国防军工",
        "icon": "🚁",
        "hotLevel": 91,
        "isHot": True,
        "tags": ["eVTOL", "空管系统", "碳纤维"],
        "summary": "空域管理政策全面松绑，eVTOL整机取证提速，空管雷达与复材机身先行受益。",
        "swimlanes": [
            {
                "level": "upstream",
                "name": "上游 · 航空材料与动力能源",
                "subSegments": [
                    {
                        "name": "航空级碳纤维复合材料",
                        "desc": "轻量化高强度机身主承力结构必备复材",
                        "stocks": ["600862", "688295"]
                    },
                    {
                        "name": "航空高倍率动力电池与混动系统",
                        "desc": "高能量密度（400Wh/kg+）与高放电倍率航空动力源",
                        "stocks": ["300750", "002074", "001696"]
                    }
                ]
            },
            {
                "level": "midstream",
                "name": "中游 · 飞行器整机与航电系统",
                "subSegments": [
                    {
                        "name": "eVTOL / 通用航空飞行器整机",
                        "desc": "载人级/物流级电动垂直起降飞行器设计与试飞取证",
                        "stocks": ["002085", "000099", "002097", "600316"]
                    },
                    {
                        "name": "机载航电系统与飞控计算机",
                        "desc": "三余度/四余度高可靠自主飞行控制与导航系统",
                        "stocks": ["600372", "688282"]
                    }
                ]
            },
            {
                "level": "downstream",
                "name": "下游 · 低空基建与运营航线",
                "subSegments": [
                    {
                        "name": "空管系统与低空智联网 (5G-A/雷达)",
                        "desc": "低空监视雷达、ADS-B基站与通感一体空域管理平台",
                        "stocks": ["688631"]
                    },
                    {
                        "name": "低空物流与文旅载人运营",
                        "desc": "城市空中交通(UAM)、跨海海岛物流与低空观光",
                        "stocks": ["000099", "600115", "600009"]
                    }
                ]
            }
        ]
    },
    "huawei": {
        "id": "huawei",
        "name": "华为产业链 / 昇腾鸿蒙",
        "category": "综合",
        "icon": "🌺",
        "hotLevel": 97,
        "isHot": True,
        "tags": ["昇腾算力", "纯血鸿蒙", "智能汽车"],
        "summary": "华为全栈自主可控生态，昇腾AI芯片、纯血鸿蒙OS与鸿蒙智行形成三大飞轮。",
        "swimlanes": [
            {
                "level": "upstream",
                "name": "上游 · 核心部件与供应链代工",
                "subSegments": [
                    {
                        "name": "华为智选车零部件与车身",
                        "desc": "智能座舱、激光雷达驱动与底盘总成供应",
                        "stocks": ["601127", "600699", "601689", "002085"]
                    },
                    {
                        "name": "华为手机与穿戴精密结构件",
                        "desc": "折叠屏铰链、钛合金中框与高阶光学模组",
                        "stocks": ["002475", "300433", "002241"]
                    }
                ]
            },
            {
                "level": "midstream",
                "name": "中游 · 昇腾算力生态与整机制造",
                "subSegments": [
                    {
                        "name": "昇腾 AI 服务器整机金牌伙伴",
                        "desc": "基于昇腾910B/910C处理器的AI服务器制造与销售",
                        "stocks": ["000034", "002261", "600797", "000977"]
                    },
                    {
                        "name": "鲲鹏计算与数据基础设施",
                        "desc": "鲲鹏主板整机与通用计算自主品牌",
                        "stocks": ["002261", "000034", "600602"]
                    }
                ]
            },
            {
                "level": "downstream",
                "name": "下游 · 纯血鸿蒙应用与行业方案",
                "subSegments": [
                    {
                        "name": "开源鸿蒙 / 鸿蒙原生应用开发",
                        "desc": "金融、政务、电力等行业鸿蒙OS商业发行版与应用重构",
                        "stocks": ["301236", "300339", "000158", "600588"]
                    },
                    {
                        "name": "智慧政务与央国企数字化转型",
                        "desc": "全国产化信创底座落地解决方案与集成交付",
                        "stocks": ["000158", "600797", "002261"]
                    }
                ]
            }
        ]
    },
    "solid_state_battery": {
        "id": "solid_state_battery",
        "name": "固态电池",
        "category": "电力设备",
        "icon": "🔋",
        "hotLevel": 89,
        "isHot": True,
        "tags": ["固态电解质", "高能量密度", "锂电革新"],
        "summary": "全固态电池产业化进程提速，硫化物/氧化物固态电解质与高镍正极/硅碳负极迎材料革命。",
        "swimlanes": [
            {
                "level": "upstream",
                "name": "上游 · 关键原材料与电解质",
                "subSegments": [
                    {
                        "name": "固态电解质 (硫化物/聚合物/氧化物)",
                        "desc": "取代传统有机液态电解液的核心壁垒材料",
                        "stocks": []
                    },
                    {
                        "name": "高镍三元正极与富锂锰基",
                        "desc": "超高容量正极匹配固态电解质高工作电压",
                        "stocks": ["688779", "300073", "688005"]
                    },
                    {
                        "name": "硅基负极与金属锂负极",
                        "desc": "比容量提升数倍的下一代负极终极形态",
                        "stocks": ["603659", "600884", "002460"]
                    }
                ]
            },
            {
                "level": "midstream",
                "name": "中游 · 固态电芯制造与专用设备",
                "subSegments": [
                    {
                        "name": "固态/半固态电池电芯制造",
                        "desc": "首批装车验证的半固态电芯与中试线布局",
                        "stocks": ["300750", "002074", "002460", "300014"]
                    },
                    {
                        "name": "干法电极与等静压专用设备",
                        "desc": "干法制膜与高压成型固化等全新工艺装备",
                        "stocks": ["300450"]
                    }
                ]
            },
            {
                "level": "downstream",
                "name": "下游 · 高端车规装车与低空eVTOL",
                "subSegments": [
                    {
                        "name": "高端纯电旗舰车型装车测试",
                        "desc": "续航超1000公里与超级快充高端旗舰首发搭载",
                        "stocks": ["002594", "601127", "600104"]
                    },
                    {
                        "name": "低空载人飞行器动力电源",
                        "desc": "追求极致能量密度与热失控安全的高门槛低空场景",
                        "stocks": ["002085", "300750"]
                    }
                ]
            }
        ]
    }
}


class IndustryChainService:
    def __init__(self):
        self._briefing_cache: Dict[str, Dict[str, Any]] = {}
        self._board_cache: Dict[str, Dict[str, Any]] = {}
        self._stock_insight_cache: Dict[str, Dict[str, Any]] = {}

    def get_hot_industry_chains(self) -> List[Dict[str, Any]]:
        """获取系统推荐的顶级热门风口产业链列表"""
        hot_list = []
        for key, val in CANONICAL_CHAINS.items():
            hot_list.append({
                "id": val["id"],
                "name": val["name"],
                "category": val["category"],
                "icon": val["icon"],
                "hotLevel": val["hotLevel"],
                "isHot": val["isHot"],
                "tags": val["tags"],
                "summary": val["summary"],
            })
        return hot_list

    async def get_structured_chain_board(self, keyword: str) -> Dict[str, Any]:
        """
        获取产业链三段泳道看板数据 (上游 ➔ 中游 ➔ 下游)。
        自动融合东方财富实时快照行情、主力净额与涨停统计。
        """
        clean_kw = keyword.strip()
        kw_lower = clean_kw.lower()

        # 1. 查找是否有 canonical 预设产业链
        canonical_key = None
        for k, v in CANONICAL_CHAINS.items():
            if k == kw_lower or v["name"].lower().find(kw_lower) != -1 or kw_lower in v["name"].lower():
                canonical_key = k
                break
        
        # 别名映射
        if not canonical_key:
            alias_map = {
                "cpo": "cpo", "光模块": "cpo", "光芯片": "cpo", "800g": "cpo", "1.6t": "cpo",
                "存储": "storage", "存储芯片": "storage", "闪存": "storage", "dram": "storage", "nand": "storage", "hbm": "storage",
                "算力": "computing", "服务器": "computing", "gpu": "computing", "液冷": "computing", "数据中心": "computing",
                "机器人": "robot", "人形机器人": "robot", "减速器": "robot", "丝杠": "robot", "灵巧手": "robot",
                "低空经济": "low_altitude", "低空": "low_altitude", "evtol": "low_altitude", "飞行汽车": "low_altitude",
                "华为": "huawei", "昇腾": "huawei", "鸿蒙": "huawei", "华为链": "huawei",
                "固态电池": "solid_state_battery", "半固态": "solid_state_battery", "固态": "solid_state_battery"
            }
            canonical_key = alias_map.get(kw_lower)

        # 2. 获取全市场个股实时行情快照 (带主力净额 f62 与最新行情)
        snapshot_map = {}
        try:
            snapshot_map = await fetch_all_stocks_snapshot_cached(ttl_seconds=30)
        except Exception as e:
            logger.warning(f"获取全A股行情快照失败: {e}")

        # 辅助格式化函数
        def _format_money(val: Optional[float]) -> str:
            if val is None or val == 0:
                return "--"
            abs_v = abs(val)
            sign = "+" if val > 0 else "-"
            if abs_v >= 100000000:
                return f"{sign}{abs_v / 100000000:.2f}亿"
            elif abs_v >= 10000:
                return f"{sign}{abs_v / 10000:.1f}万"
            return f"{sign}{abs_v:.0f}"

        # 3. 如果命中 canonical 经典链条，直接构建高质量结构
        if canonical_key and canonical_key in CANONICAL_CHAINS:
            template = CANONICAL_CHAINS[canonical_key]
            chain_title = template["name"]
            summary_desc = template["summary"]
            
            swimlanes_result = []
            all_chain_stocks = []

            for lane in template["swimlanes"]:
                level = lane["level"]
                lane_name = lane["name"]
                sub_segments_res = []
                lane_stocks = []

                for sub in lane["subSegments"]:
                    sub_name = sub["name"]
                    sub_desc = sub.get("desc", "")
                    stock_codes = sub.get("stocks", [])
                    stocks_data = []

                    for raw_code in stock_codes:
                        code_pure = raw_code.split('.')[0]
                        snap = snapshot_map.get(code_pure, {})
                        
                        price = _finite(snap.get("price"))
                        pct = _finite(snap.get("changePct", snap.get("pct_change")))
                        net_inflow = _finite(snap.get("netMoneyFlow"))
                        turnover = _finite(snap.get("turnoverRate", snap.get("turnover_rate")))
                        amount = _finite(snap.get("amount"))
                        stock_name = snap.get("name") or code_pure

                        is_limit_up = pct >= 9.85

                        stock_item = {
                            "code": code_pure,
                            "name": stock_name,
                            "price": round(price, 2) if price else "--",
                            "changePct": round(pct, 2),
                            "mainNetInflow": net_inflow,
                            "mainNetText": _format_money(net_inflow),
                            "turnoverRate": round(turnover, 2),
                            "amount": amount,
                            "isLimitUp": is_limit_up,
                            "productRole": sub_name.split('(')[0].strip(),
                            "level": level
                        }
                        stocks_data.append(stock_item)
                        lane_stocks.append(stock_item)
                        all_chain_stocks.append(stock_item)

                    # 环节内标的按主力净额倒序排
                    stocks_data.sort(key=lambda s: s.get("mainNetInflow", -99999999), reverse=True)
                    sub_segments_res.append({
                        "name": sub_name,
                        "desc": sub_desc,
                        "stocks": stocks_data
                    })

                # 计算泳道级汇总数据
                valid_stocks = [s for s in lane_stocks if s["price"] != "--"]
                lane_avg_pct = round(sum(s["changePct"] for s in valid_stocks) / len(valid_stocks), 2) if valid_stocks else 0.0
                lane_total_net = sum(s["mainNetInflow"] for s in lane_stocks)
                lane_up_count = sum(1 for s in lane_stocks if s["changePct"] > 0)
                lane_limit_count = sum(1 for s in lane_stocks if s["isLimitUp"])

                swimlanes_result.append({
                    "level": level,
                    "name": lane_name,
                    "avgChangePct": lane_avg_pct,
                    "totalNetMoneyFlow": lane_total_net,
                    "totalNetText": _format_money(lane_total_net),
                    "stockCount": len(lane_stocks),
                    "upCount": lane_up_count,
                    "limitUpCount": lane_limit_count,
                    "subSegments": sub_segments_res,
                    "topStocks": sorted(lane_stocks, key=lambda s: s.get("mainNetInflow", -99999999), reverse=True)[:5]
                })

            # 计算全产业链汇总
            valid_all = [s for s in all_chain_stocks if s["price"] != "--"]
            chain_avg_pct = round(sum(s["changePct"] for s in valid_all) / len(valid_all), 2) if valid_all else 0.0
            chain_total_net = sum(s["mainNetInflow"] for s in all_chain_stocks)
            
            # 最热环节 (主力净额流入最大者)
            hottest_lane = max(swimlanes_result, key=lambda l: l.get("totalNetMoneyFlow", -99999999), default=swimlanes_result[0])
            
            # 全链领头羊 (主力净额前 3，同一代码只保留一次)
            top_leaders = []
            seen_codes = set()
            for stock in sorted(all_chain_stocks, key=lambda s: (s["isLimitUp"], s.get("mainNetInflow", 0)), reverse=True):
                if stock["code"] in seen_codes:
                    continue
                seen_codes.add(stock["code"])
                top_leaders.append(stock)
                if len(top_leaders) == 3:
                    break

            return {
                "keyword": chain_title,
                "summary": summary_desc,
                "isCanonical": True,
                "totalStocks": len(all_chain_stocks),
                "avgChangePct": chain_avg_pct,
                "totalNetMoneyFlow": chain_total_net,
                "totalNetText": _format_money(chain_total_net),
                "hottestSegment": hottest_lane["name"],
                "topLeaders": top_leaders,
                "swimlanes": swimlanes_result
            }

        # 4. 若非预设热门链，从知识图谱动态构建
        return await self._build_dynamic_chain_board(clean_kw, snapshot_map)

    async def _build_dynamic_chain_board(self, keyword: str, snapshot_map: Dict[str, Any]) -> Dict[str, Any]:
        """从 MySQL 知识图谱 (kg_entity, kg_relation) 动态构建三段泳道"""
        db = get_async_db()
        upstream_companies = []
        midstream_companies = []
        downstream_companies = []

        def _format_money(val: Optional[float]) -> str:
            if val is None or val == 0:
                return "--"
            abs_v = abs(val)
            sign = "+" if val > 0 else "-"
            if abs_v >= 100000000:
                return f"{sign}{abs_v / 100000000:.2f}亿"
            elif abs_v >= 10000:
                return f"{sign}{abs_v / 10000:.1f}万"
            return f"{sign}{abs_v:.0f}"

        async with db.pool.acquire() as conn:
            async with conn.cursor(DictCursor) as cursor:
                # 寻找核心产品/行业实体
                await cursor.execute(
                    "SELECT entity_id, name, type, code FROM kg_entity WHERE name = %s LIMIT 1",
                    (keyword,)
                )
                start_entity = await cursor.fetchone()
                if not start_entity:
                    await cursor.execute(
                        "SELECT entity_id, name, type, code FROM kg_entity WHERE name LIKE %s LIMIT 1",
                        (f"%{keyword}%",)
                    )
                    start_entity = await cursor.fetchone()

                if not start_entity:
                    # 降级：未在知识图谱找到该词，返回友好空看板
                    return {
                        "keyword": keyword,
                        "summary": f"知识图谱中暂无【{keyword}】的完整上下游关系，建议在上方搜索框尝试‘光模块’、‘存储芯片’、‘算力’、‘机器人’等热门链条。",
                        "isCanonical": False,
                        "totalStocks": 0,
                        "avgChangePct": 0.0,
                        "totalNetMoneyFlow": 0.0,
                        "totalNetText": "--",
                        "hottestSegment": "中游制造",
                        "topLeaders": [],
                        "swimlanes": [
                            {"level": "upstream", "name": "上游 · 核心部件与原材料", "avgChangePct": 0.0, "totalNetMoneyFlow": 0.0, "totalNetText": "--", "stockCount": 0, "subSegments": [], "topStocks": []},
                            {"level": "midstream", "name": "中游 · 制造与集成模组", "avgChangePct": 0.0, "totalNetMoneyFlow": 0.0, "totalNetText": "--", "stockCount": 0, "subSegments": [], "topStocks": []},
                            {"level": "downstream", "name": "下游 · 场景与终端应用", "avgChangePct": 0.0, "totalNetMoneyFlow": 0.0, "totalNetText": "--", "stockCount": 0, "subSegments": [], "topStocks": []}
                        ]
                    }

                core_id = start_entity["entity_id"]
                core_name = start_entity["name"]

                # 1. 查找生产核心产品的公司 (作为中游)
                await cursor.execute("""
                    SELECT DISTINCT e.code, e.name, r.target_name as product
                    FROM kg_relation r
                    JOIN kg_entity e ON r.source_id = e.entity_id
                    WHERE r.target_id = %s AND r.relation_type = 'Main_Product' AND e.type = 'Company'
                    LIMIT 20
                """, (core_id,))
                mid_rows = await cursor.fetchall()
                midstream_companies = [dict(r) for r in mid_rows]

                # 2. 查找上游原料/部件 (Downstream_Product 指向 core_id 的源，或 Supplier)
                await cursor.execute("""
                    SELECT DISTINCT r.source_id, r.source_name
                    FROM kg_relation r
                    WHERE r.target_id = %s AND r.relation_type = 'Downstream_Product'
                    LIMIT 10
                """, (core_id,))
                up_products = await cursor.fetchall()
                
                async def _companies_for(product_id):
                    async with db.pool.acquire() as conn2:
                        async with conn2.cursor(DictCursor) as cur2:
                            await cur2.execute("""
                                SELECT DISTINCT e.code, e.name, r.target_name as product
                                FROM kg_relation r
                                JOIN kg_entity e ON r.source_id = e.entity_id
                                WHERE r.target_id = %s AND r.relation_type = 'Main_Product' AND e.type = 'Company'
                                LIMIT 5
                            """, (product_id,))
                            return [dict(c) for c in await cur2.fetchall()]

                up_groups = await asyncio.gather(
                    *[_companies_for(p["source_id"]) for p in up_products],
                    return_exceptions=True,
                )
                for group in up_groups:
                    if isinstance(group, Exception):
                        logger.warning(f"上游公司查询失败: {group}")
                        continue
                    upstream_companies.extend(group)

                # 3. 查找下游应用/终端 (core_id 为源的 Downstream_Product)
                await cursor.execute("""
                    SELECT DISTINCT r.target_id, r.target_name
                    FROM kg_relation r
                    WHERE r.source_id = %s AND r.relation_type = 'Downstream_Product'
                    LIMIT 10
                """, (core_id,))
                down_products = await cursor.fetchall()
                
                down_groups = await asyncio.gather(
                    *[_companies_for(p["target_id"]) for p in down_products],
                    return_exceptions=True,
                )
                for group in down_groups:
                    if isinstance(group, Exception):
                        logger.warning(f"下游公司查询失败: {group}")
                        continue
                    downstream_companies.extend(group)

        # 对提取出的公司组装实时行情
        def _build_stock_list(companies, level_name):
            res = []
            seen = set()
            for c in companies:
                raw_code = c.get("code") or ""
                pure_code = raw_code.split('.')[0]
                if not pure_code or pure_code in seen:
                    continue
                seen.add(pure_code)
                snap = snapshot_map.get(pure_code, {})
                price = _finite(snap.get("price"))
                pct = _finite(snap.get("changePct", snap.get("pct_change")))
                net_inflow = _finite(snap.get("netMoneyFlow"))
                turnover = _finite(snap.get("turnoverRate", snap.get("turnover_rate")))
                name = snap.get("name") or c.get("name") or pure_code

                res.append({
                    "code": pure_code,
                    "name": name,
                    "price": round(price, 2) if price else "--",
                    "changePct": round(pct, 2),
                    "mainNetInflow": net_inflow,
                    "mainNetText": _format_money(net_inflow),
                    "turnoverRate": round(turnover, 2),
                    "amount": _finite(snap.get("amount")),
                    "isLimitUp": pct >= 9.85,
                    "productRole": c.get("product") or core_name,
                    "level": level_name
                })
            res.sort(key=lambda s: s.get("mainNetInflow", -99999999), reverse=True)
            return res

        up_stocks = _build_stock_list(upstream_companies, "upstream")
        mid_stocks = _build_stock_list(midstream_companies, "midstream")
        down_stocks = _build_stock_list(downstream_companies, "downstream")
        all_stocks = up_stocks + mid_stocks + down_stocks

        def _calc_lane(stocks, name, level):
            valid = [s for s in stocks if s["price"] != "--"]
            avg_p = round(sum(s["changePct"] for s in valid) / len(valid), 2) if valid else 0.0
            total_net = sum(s["mainNetInflow"] for s in stocks)
            return {
                "level": level,
                "name": name,
                "avgChangePct": avg_p,
                "totalNetMoneyFlow": total_net,
                "totalNetText": _format_money(total_net),
                "stockCount": len(stocks),
                "upCount": sum(1 for s in stocks if s["changePct"] > 0),
                "limitUpCount": sum(1 for s in stocks if s["isLimitUp"]),
                "subSegments": [{"name": f"{name}核心标的", "desc": "基于主营业务关联", "stocks": stocks}],
                "topStocks": stocks[:5]
            }

        swimlanes = [
            _calc_lane(up_stocks, "上游 · 核心部件与原材料", "upstream"),
            _calc_lane(mid_stocks, "中游 · 制造与集成模组", "midstream"),
            _calc_lane(down_stocks, "下游 · 场景与终端应用", "downstream")
        ]

        valid_all = [s for s in all_stocks if s["price"] != "--"]
        chain_avg_pct = round(sum(s["changePct"] for s in valid_all) / len(valid_all), 2) if valid_all else 0.0
        chain_total_net = sum(s["mainNetInflow"] for s in all_stocks)
        hottest_lane = max(swimlanes, key=lambda l: l.get("totalNetMoneyFlow", -99999999), default=swimlanes[1])
        top_leaders = []
        seen_codes = set()
        for stock in sorted(all_stocks, key=lambda s: (s["isLimitUp"], s.get("mainNetInflow", 0)), reverse=True):
            if stock["code"] in seen_codes:
                continue
            seen_codes.add(stock["code"])
            top_leaders.append(stock)
            if len(top_leaders) == 3:
                break

        return {
            "keyword": core_name,
            "summary": f"【{core_name}】基于知识图谱动态穿透，全链覆盖 {len(all_stocks)} 只核心标的，关联上下游供需链路。",
            "isCanonical": False,
            "totalStocks": len(all_stocks),
            "avgChangePct": chain_avg_pct,
            "totalNetMoneyFlow": chain_total_net,
            "totalNetText": _format_money(chain_total_net),
            "hottestSegment": hottest_lane["name"],
            "topLeaders": top_leaders,
            "swimlanes": swimlanes
        }

    async def get_chain_ai_briefing(self, keyword: str) -> Dict[str, Any]:
        """
        生成/获取当前产业链的 AI 战情速览 (2~3 句话精炼研判)。
        带 10 分钟内存缓存，优先基于结构化量化数据与大模型产出。
        """
        cache_key = keyword.strip().lower()
        now = time.time()
        
        # 命中内存缓存 (10分钟)
        if cache_key in self._briefing_cache:
            entry = self._briefing_cache[cache_key]
            if now - entry["time"] < 600:
                return entry["data"]

        # 先获取结构化看板基础数据
        board = await self.get_structured_chain_board(keyword)
        kw = board.get("keyword", keyword)
        total_net_txt = board.get("totalNetText", "--")
        avg_pct = board.get("avgChangePct", 0.0)
        hottest = board.get("hottestSegment", "中游")
        leaders = board.get("topLeaders", [])
        leader_names = "、".join([f"{l['name']}({l['changePct']:+.2f}%)" for l in leaders[:3]]) if leaders else "核心龙头"

        # 尝试调用大模型服务
        from services.ai_llm_service import ai_llm_service
        prompt = (
            f"你是A股顶级量化投研专家。针对【{kw}】产业链今日盘口表现：\n"
            f"- 全链平均涨幅：{avg_pct:+.2f}%\n"
            f"- 全链主力净流入：{total_net_txt}\n"
            f"- 最受主力资金抢筹环节：【{hottest}】\n"
            f"- 领涨领头羊标的：{leader_names}\n"
            f"请用极其专业且精炼的投研口吻输出3条研判（直接以JSON返回，不要输出markdown或废话）：\n"
            "{\n"
            "  \"catalyst\": \"一句话揭示今日核心催化逻辑与行业景气背景(40字以内)\",\n"
            "  \"capitalFlow\": \"指出主力资金主攻方向与哪个细分环节最具备弹性(40字以内)\",\n"
            "  \"keyTakeaway\": \"给出后市选股策略与最核心关注标的(40字以内)\",\n"
            "  \"risk\": \"简要风险提示(20字以内)\"\n"
            "}"
        )

        ai_res = None
        start_t = time.perf_counter()
        try:
            if ai_llm_service.api_key:
                import httpx
                payload = {
                    "model": ai_llm_service.model,
                    "messages": [{"role": "system", "content": prompt}],
                    "temperature": 0.3,
                    "response_format": {"type": "json_object"}
                }
                async with httpx.AsyncClient(timeout=8.0) as client:
                    resp = await client.post(
                        f"{ai_llm_service.base_url}/chat/completions",
                        headers=ai_llm_service.headers,
                        json=payload
                    )
                    if resp.status_code == 200:
                        raw_json = resp.json()
                        duration_ms = int((time.perf_counter() - start_t) * 1000)
                        usage = raw_json.get("usage") or {}
                        prompt_tokens = usage.get("prompt_tokens") or 0
                        completion_tokens = usage.get("completion_tokens") or 0
                        total_tokens = usage.get("total_tokens") or (prompt_tokens + completion_tokens)
                        asyncio.create_task(ai_llm_service._async_record_usage(
                            call_type="chain_briefing",
                            prompt_tokens=prompt_tokens,
                            completion_tokens=completion_tokens,
                            total_tokens=total_tokens,
                            duration_ms=duration_ms,
                            operator="system",
                            status="success"
                        ))

                        content = raw_json['choices'][0]['message']['content'].strip()
                        if content.startswith("```json"): content = content[7:]
                        if content.startswith("```"): content = content[3:]
                        if content.endswith("```"): content = content[:-3]
                        import json
                        ai_res = json.loads(content.strip())
        except Exception as e:
            logger.info(f"AI 产业链战情大模型调用跳过或超时: {e}")
            duration_ms = int((time.perf_counter() - start_t) * 1000)
            asyncio.create_task(ai_llm_service._async_record_usage(
                call_type="chain_briefing",
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
                duration_ms=duration_ms,
                operator="system",
                status="failed",
                error_message=str(e)[:500]
            ))

        # 若大模型不可用或超时，采用高可用规则量化合成
        if not ai_res or not ai_res.get("catalyst"):
            trend_word = "共振拉升" if avg_pct > 2.0 else ("温和上涨" if avg_pct > 0 else "震荡整理")
            ai_res = {
                "catalyst": f"受全球产业周期与底层技术突破双轮驱动，【{kw}】全链呈现{trend_word}态势。",
                "capitalFlow": f"主力资金重点抢筹【{hottest}】环节（净买额居首），呈现典型资金沿主线链条进攻特征。",
                "keyTakeaway": f"重点围绕领跑标的【{leader_names}】布局，关注业绩兑现与出货弹性环节。",
                "risk": "警惕下游终端需求不及预期或上游扩产超预期降价风险。"
            }

        result = {
            "keyword": kw,
            "catalyst": ai_res.get("catalyst", ""),
            "capitalFlow": ai_res.get("capitalFlow", ""),
            "keyTakeaway": ai_res.get("keyTakeaway", ""),
            "risk": ai_res.get("risk", ""),
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
        }

        # 写入缓存
        self._briefing_cache[cache_key] = {
            "time": now,
            "data": result
        }

        return result

    async def get_stock_chain_insight(
        self,
        code: str,
        name: str = "",
        chain: str = "",
        segment: str = "",
        product_role: str = ""
    ) -> Dict[str, Any]:
        """
        基于大模型实时针对特定个股在其产业链细分环节的投研透视：
        技术壁垒/卡脖子、业务弹性、主力博弈意图、核心风险。
        带 15 分钟内存缓存。
        """
        pure_code = code.split('.')[0].strip()
        cache_key = f"{pure_code}_{chain.strip()}_{segment.strip()}"
        now = time.time()

        if cache_key in self._stock_insight_cache:
            entry = self._stock_insight_cache[cache_key]
            if now - entry["time"] < 900:  # 15分钟缓存
                return entry["data"]

        snapshot_map = {}
        try:
            snapshot_map = await fetch_all_stocks_snapshot_cached(ttl_seconds=30)
        except Exception as e:
            logger.warning(f"获取股票快照失败: {e}")

        snap = snapshot_map.get(pure_code, {})
        stock_name = name or snap.get("name") or pure_code
        price = snap.get("price", 0.0)
        pct = snap.get("changePct", snap.get("pct_change", 0.0)) or 0.0
        net_flow = snap.get("netMoneyFlow", 0.0) or 0.0

        def _fmt(val):
            if not val:
                return "--"
            abs_v = abs(val)
            sign = "+" if val > 0 else "-"
            if abs_v >= 100000000:
                return f"{sign}{abs_v / 100000000:.2f}亿"
            elif abs_v >= 10000:
                return f"{sign}{abs_v / 10000:.1f}万"
            return f"{sign}{abs_v:.0f}"

        net_txt = _fmt(net_flow)
        chain_name = chain or "主线产业"
        seg_name = segment or "核心制造"
        role_name = product_role or seg_name

        from services.ai_llm_service import ai_llm_service
        prompt = (
            f"你是一个A股资深产业链量化投研专家。请针对【{chain_name}】产业链中，处于【{seg_name}】环节的核心标的【{stock_name}（代码: {pure_code}）】进行精准、深度的专业投研剖析。\n"
            f"当前盘口实时数据：\n"
            f"- 最新价：{price} 元\n"
            f"- 今日涨跌幅：{pct:+.2f}%\n"
            f"- 主力资金净流入：{net_txt}\n"
            f"- 主营细分定位：{role_name}\n\n"
            "请严格以 JSON 格式输出 4 条极度专业的独家投研结论（直接输出有效 JSON，禁止附带任何 Markdown 标记或多余解释）：\n"
            "{\n"
            "  \"bottleneck\": \"技术壁垒与卡脖子分析：说明该标的在所属环节的核心技术门槛、国产替代紧迫性或稀缺度地位(60字以内)\",\n"
            "  \"businessAdvantage\": \"业务看点与放量弹性：揭示核心出货逻辑、下游客户粘性或产能放量驱动(60字以内)\",\n"
            "  \"capitalIntent\": \"主力资金博弈意图：结合今日主力净流入及涨跌幅，剖析机构/游资筹码承接与后市进攻意图(60字以内)\",\n"
            "  \"risk\": \"关键证伪指标与风险提示(30字以内)\"\n"
            "}"
        )

        ai_res = None
        start_t = time.perf_counter()
        try:
            if ai_llm_service.api_key:
                import httpx
                payload = {
                    "model": ai_llm_service.model,
                    "messages": [{"role": "system", "content": prompt}],
                    "temperature": 0.25,
                    "response_format": {"type": "json_object"}
                }
                async with httpx.AsyncClient(timeout=8.0) as client:
                    resp = await client.post(
                        f"{ai_llm_service.base_url}/chat/completions",
                        headers=ai_llm_service.headers,
                        json=payload
                    )
                    if resp.status_code == 200:
                        raw_json = resp.json()
                        duration_ms = int((time.perf_counter() - start_t) * 1000)
                        usage = raw_json.get("usage") or {}
                        prompt_tokens = usage.get("prompt_tokens") or 0
                        completion_tokens = usage.get("completion_tokens") or 0
                        total_tokens = usage.get("total_tokens") or (prompt_tokens + completion_tokens)
                        asyncio.create_task(ai_llm_service._async_record_usage(
                            call_type="chain_stock_insight",
                            prompt_tokens=prompt_tokens,
                            completion_tokens=completion_tokens,
                            total_tokens=total_tokens,
                            duration_ms=duration_ms,
                            operator="system",
                            status="success"
                        ))

                        content = raw_json['choices'][0]['message']['content'].strip()
                        if content.startswith("```json"): content = content[7:]
                        if content.startswith("```"): content = content[3:]
                        if content.endswith("```"): content = content[:-3]
                        import json
                        ai_res = json.loads(content.strip())
        except Exception as e:
            logger.info(f"AI 标的透视大模型调用跳过或超时: {e}")
            duration_ms = int((time.perf_counter() - start_t) * 1000)
            asyncio.create_task(ai_llm_service._async_record_usage(
                call_type="chain_stock_insight",
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
                duration_ms=duration_ms,
                operator="system",
                status="failed",
                error_message=str(e)[:500]
            ))

        # 规则量化降级兜底
        if not ai_res or not ai_res.get("bottleneck"):
            flow_desc = "主力资金积极主买承接，筹码结构良性" if net_flow > 0 else "主力高位分歧分批兑现，短线注意回踩消化"
            ai_res = {
                "bottleneck": f"该标的深度卡位【{seg_name}】关键环节，具备较高的制程工艺与客户准入门槛，是{chain_name}国产替代的核心一环。",
                "businessAdvantage": f"受益于行业整体景气度上行与下游订单高确定性放量，主营产品【{role_name}】出货具备较高业绩弹性。",
                "capitalIntent": f"今日主力净流入达 {net_txt}（涨跌 {pct:+.2f}%），{flow_desc}。",
                "risk": "警惕下游终端订单波动或行业扩产过快引发的价格竞争。"
            }

        result = {
            "code": pure_code,
            "name": stock_name,
            "chain": chain_name,
            "segment": seg_name,
            "bottleneck": ai_res.get("bottleneck", ""),
            "businessAdvantage": ai_res.get("businessAdvantage", ""),
            "capitalIntent": ai_res.get("capitalIntent", ""),
            "risk": ai_res.get("risk", ""),
            "isLLM": bool(ai_res and "深度卡位" not in ai_res.get("bottleneck", "")),
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
        }

        self._stock_insight_cache[cache_key] = {
            "time": now,
            "data": result
        }

        return result

    async def get_graph_data(self, keyword: str, max_depth: int = 2) -> Dict[str, Any]:
        """
        原接口增强：支持更好的上下游判定与分类
        """
        db = get_async_db()
        nodes = {}
        links = []
        
        async with db.pool.acquire() as conn:
            async with conn.cursor(DictCursor) as cursor:
                await cursor.execute(
                    "SELECT entity_id, name, type, code FROM kg_entity WHERE name = %s LIMIT 1",
                    (keyword,)
                )
                start_node = await cursor.fetchone()
                
                if not start_node:
                    await cursor.execute(
                        "SELECT entity_id, name, type, code FROM kg_entity WHERE name LIKE %s LIMIT 1",
                        (f"%{keyword}%",)
                    )
                    start_node = await cursor.fetchone()
                
                if not start_node:
                    return {"nodes": [], "links": [], "categories": [{"name": "公司"}, {"name": "产品"}, {"name": "行业"}]}
                
                start_node['level'] = 'midstream'
                nodes[start_node['entity_id']] = start_node
                
                current_level_ids = [start_node['entity_id']]
                visited_ids = set([start_node['entity_id']])
                
                def get_semantic_level(rel_type, is_outgoing):
                    if rel_type in ('Downstream_Product', 'Customer'):
                        return 'downstream' if is_outgoing else 'upstream'
                    elif rel_type in ('Supplier',):
                        return 'upstream' if is_outgoing else 'downstream'
                    return 'midstream'
                
                MAX_NODES = 200
                
                for depth_idx in range(max_depth):
                    if not current_level_ids or len(nodes) >= MAX_NODES:
                        break
                        
                    format_strings = ','.join(['%s'] * len(current_level_ids))
                    
                    await cursor.execute(
                        f"""SELECT r.source_id, r.target_id, r.relation_type, e.name, e.type, e.code 
                            FROM kg_relation r
                            JOIN kg_entity e ON r.target_id = e.entity_id
                            WHERE r.source_id IN ({format_strings}) LIMIT 400""",
                        tuple(current_level_ids)
                    )
                    out_rels = await cursor.fetchall()
                    
                    await cursor.execute(
                        f"""SELECT r.source_id, r.target_id, r.relation_type, e.name, e.type, e.code 
                            FROM kg_relation r
                            JOIN kg_entity e ON r.source_id = e.entity_id
                            WHERE r.target_id IN ({format_strings}) LIMIT 400""",
                        tuple(current_level_ids)
                    )
                    in_rels = await cursor.fetchall()
                    
                    next_level_ids = []
                    
                    for r in out_rels:
                        if len(nodes) >= MAX_NODES: break
                        links.append({
                            "source": r['source_id'],
                            "target": r['target_id'],
                            "value": r['relation_type']
                        })
                        target_id = r['target_id']
                        if target_id not in visited_ids:
                            node_level = get_semantic_level(r['relation_type'], is_outgoing=True)
                            visited_ids.add(target_id)
                            next_level_ids.append(target_id)
                            nodes[target_id] = {
                                'entity_id': target_id,
                                'name': r['name'],
                                'type': r['type'],
                                'code': r['code'],
                                'level': node_level
                            }
                            
                    for r in in_rels:
                        if len(nodes) >= MAX_NODES: break
                        links.append({
                            "source": r['source_id'],
                            "target": r['target_id'],
                            "value": r['relation_type']
                        })
                        source_id = r['source_id']
                        if source_id not in visited_ids:
                            node_level = get_semantic_level(r['relation_type'], is_outgoing=False)
                            visited_ids.add(source_id)
                            next_level_ids.append(source_id)
                            nodes[source_id] = {
                                'entity_id': source_id,
                                'name': r['name'],
                                'type': r['type'],
                                'code': r['code'],
                                'level': node_level
                            }
                            
                    current_level_ids = next_level_ids[:80]
                    
        unique_links = []
        seen_links = set()
        for link in links:
            tup = (link['source'], link['target'], link['value'])
            if tup not in seen_links:
                seen_links.add(tup)
                unique_links.append(link)
                
        echarts_nodes = []
        cat_map = {'Company': 0, 'Product': 1, 'Industry': 2}
        
        for n in nodes.values():
            echarts_nodes.append({
                "id": n['entity_id'],
                "name": n['name'],
                "category": cat_map.get(n['type'], 0),
                "symbolSize": 32 if n['type'] == 'Company' else (42 if n['type'] == 'Product' else 52),
                "code": n['code'],
                "level": n.get('level', 'midstream'),
                "stocks": n['code'] if n['type'] == 'Company' else None
            })
            
        return {
            "nodes": echarts_nodes,
            "links": unique_links,
            "categories": [{"name": "公司"}, {"name": "产品"}, {"name": "行业"}]
        }

    async def get_companies_by_product(self, product_name: str) -> List[Dict[str, Any]]:
        """Find all companies related to a specific product (Main_Product)."""
        db = get_async_db()
        async with db.pool.acquire() as conn:
            async with conn.cursor(DictCursor) as cursor:
                await cursor.execute("""
                    SELECT DISTINCT e.code, e.name 
                    FROM kg_relation r
                    JOIN kg_entity e ON r.source_id = e.entity_id
                    WHERE r.target_name LIKE %s AND r.relation_type = 'Main_Product' AND e.type = 'Company'
                """, (f"%{product_name}%",))
                rows = await cursor.fetchall()
                return [dict(r) for r in rows]

    async def get_realtime_prices(self, codes: List[str]) -> Dict[str, Any]:
        """优先利用系统内部 60s 内存快照，若无则回退新浪直连"""
        if not codes:
            return {"data": {}}

        snapshot_map = {}
        try:
            snapshot_map = await fetch_all_stocks_snapshot_cached(ttl_seconds=30)
        except Exception as e:
            logger.warning(f"获取全市场快照失败，回退外部: {e}")

        result = {}
        missing_codes = []

        for code in set(codes):
            if not code: continue
            pure_code = code.split('.')[0]
            if pure_code in snapshot_map:
                s = snapshot_map[pure_code]
                price = s.get("price", 0.0)
                pct = s.get("pct_change", 0.0)
                amount = s.get("amount", 0.0)
                turnover_yi = round(amount / 100000000.0, 2) if amount else 0.0
                result[code] = {
                    "name": s.get("name", pure_code),
                    "price": round(price, 2) if price else 0.0,
                    "change_pct": round(pct, 2) if pct is not None else 0.0,
                    "turnover": f"{turnover_yi}亿" if turnover_yi else "--"
                }
            else:
                missing_codes.append(code)

        if not missing_codes:
            return {"data": result}

        # 缺失的从新浪获取
        import httpx
        import re
        sina_codes = []
        code_map = {}
        for code in missing_codes:
            parts = code.split('.')
            if len(parts) == 2:
                raw_code, suffix = parts
                sina_code = f"{suffix.lower()}{raw_code}"
            else:
                sina_code = code
            sina_codes.append(sina_code)
            code_map[sina_code] = code

        headers = {
            "Referer": "https://finance.sina.com.cn/",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }

        chunk_size = 100
        chunks = [sina_codes[i:i + chunk_size] for i in range(0, len(sina_codes), chunk_size)]

        async def fetch_chunk(client, chunk):
            url = "http://hq.sinajs.cn/list=" + ",".join(chunk)
            try:
                resp = await client.get(url, headers=headers)
                return resp.text
            except Exception as e:
                logger.error(f"Sina chunk fetch failed: {e}")
                return ""

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                tasks = [fetch_chunk(client, chunk) for chunk in chunks]
                texts = await asyncio.gather(*tasks)
                
                for text in texts:
                    if not text: continue
                    for line in text.splitlines():
                        if not line.startswith("var hq_str_"): continue
                        match = re.search(r'var hq_str_(\w+)="(.*)";', line)
                        if not match: continue
                        
                        sina_code = match.group(1)
                        data_str = match.group(2)
                        original_code = code_map.get(sina_code)
                        if not original_code or not data_str: continue
                        
                        fields = data_str.split(',')
                        if len(fields) < 32: continue
                        
                        name = fields[0]
                        price = float(fields[3])
                        prev_close = float(fields[2])
                        turnover = float(fields[9]) / 100000000
                        change_pct = (price - prev_close) / prev_close * 100 if prev_close > 0 else 0
                        
                        result[original_code] = {
                            "name": name,
                            "price": round(price, 2),
                            "change_pct": round(change_pct, 2),
                            "turnover": f"{round(turnover, 2)}亿"
                        }
        except Exception as e:
            logger.error(f"Sina fallback failed: {e}")

        return {"data": result}


industry_chain_service = IndustryChainService()

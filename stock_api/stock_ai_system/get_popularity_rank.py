"""
A股人气排行榜数据抓取
- 东方财富人气榜: 使用 akshare stock_hot_rank_em()
- 同花顺人气榜: 自定义HTTP爬虫, 多渠道fallback
"""
import requests
import time
import random
import json
import re
import logging
from datetime import datetime
from typing import Optional, Dict, Any, List

logger = logging.getLogger(__name__)

# ── 同花顺爬虫配置 ────────────────────────────────────────────

# Cookie (需定期更新，从浏览器登录同花顺后复制)
THS_COOKIE = (
    'userid=ths_gu_41995f689fc42d54683fa954910c1351; '
    '_ga=GA1.1.1255134848.1778749572; '
    'search_history=[{%22keyword%22:%22%E9%BE%99%E5%A4%B4%22%2C%22timestamp%22:1778904203869%2C%22type%22:%22general%22}%2C{%22keyword%22:%22%E5%8C%97%E5%90%91%E5%87%80%E6%B5%81%E5%85%A5%22%2C%22timestamp%22:1778836910986%2C%22type%22:%22general%22}]; '
    '_clck=1qs0qvk%7C2%7Cg63%7C0%7C0; '
    'Hm_lvt_69929b9dce4c22a060bd22d703b2a280=1778749570,1778836895,1778904097,1779069277; '
    'Hm_lpvt_69929b9dce4c22a060bd22d703b2a280=1779069277; '
    'HMACCOUNT=0B7FB0D81B860B45; '
    '_ga_H2RK0R0681=GS2.1.s1779069279$o3$g0$t1779069279$j60$l0$h0; '
    'Hm_lvt_78c58f01938e4d85eaf619eae71b4ed1=1778838958,1778904102,1779069292; '
    'Hm_lpvt_78c58f01938e4d85eaf619eae71b4ed1=1779069292; '
    'v=A3IolfhpTIe5q3C7HT1zonihw7NRA3adqAdqwTxLniUQzxxtJJPGrXiXutYP'
)

THS_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Safari/537.36 Edg/148.0.0.0',
    'Accept': 'application/json, text/plain, */*',
    'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
    'Accept-Encoding': 'gzip, deflate, br',
    'Referer': 'https://eq.10jqka.com.cn/',
    'Origin': 'https://eq.10jqka.com.cn',
    'Connection': 'keep-alive',
    'Cookie': THS_COOKIE,
}

# 同花顺人气榜 API
THS_API_CANDIDATES = [
    {
        'url': 'https://dq.10jqka.com.cn/fuyao/hot_list_data/out/hot_list/v1/stock',
        'params': {'stock_type': 'a', 'type': 'day', 'list_type': 'value'},
        'key_path': ['data'],
    },
]


def _safe_request(url: str, params: dict = None, headers: dict = None,
                  timeout: int = 15, retries: int = 2) -> Optional[requests.Response]:
    """带重试的HTTP GET"""
    h = headers or THS_HEADERS
    for attempt in range(retries):
        try:
            resp = requests.get(url, params=params, headers=h, timeout=timeout)
            if resp.status_code == 200:
                return resp
            logger.warning(f"请求返回 {resp.status_code}: {url} (尝试 {attempt+1}/{retries})")
        except requests.RequestException as e:
            logger.warning(f"请求异常: {e} (尝试 {attempt+1}/{retries})")
            if attempt < retries - 1:
                time.sleep(random.uniform(0.5, 1.5))
    return None


def fetch_tonghuashun_hot_rank(retry_count: int = 3, concept_map: Dict[str, List[str]] = None) -> List[Dict[str, Any]]:
    """
    爬取同花顺人气榜前100

    API: dq.10jqka.com.cn/fuyao/hot_list_data/out/hot_list/v1/stock
    需要有效的 Cookie 登录态
    """
    url = THS_API_CANDIDATES[0]['url']
    params = THS_API_CANDIDATES[0]['params']

    logger.info(f"请求同花顺人气榜: {url}?{_params_to_str(params)}")
    resp = _safe_request(url, params=params, retries=2)
    if not resp:
        logger.warning("同花顺人气榜请求失败")
        return []

    text = resp.text.strip()
    if not text:
        logger.warning("同花顺人气榜返回空内容")
        return []

    try:
        data = resp.json()
    except json.JSONDecodeError:
        logger.warning("同花顺人气榜 JSON 解析失败")
        return []

    if not isinstance(data, dict):
        logger.warning("同花顺人气榜返回格式异常")
        return []

    # 检查状态码
    status = data.get('status_code', data.get('code', 0))
    if status and int(status) != 0:
        logger.warning(f"同花顺API错误: status={status}, msg={data.get('status_msg', data.get('msg', ''))}")
        return []

    # 提取股票列表: data.data 可能是 list 或 dict
    stock_list = None
    inner = data.get('data')
    if isinstance(inner, list):
        stock_list = inner
    elif isinstance(inner, dict):
        for list_key in ['stock_list', 'list', 'items', 'rank_list', 'hot_list', 'records']:
            val = inner.get(list_key)
            if isinstance(val, list) and val:
                stock_list = val
                break

    if not stock_list:
        logger.warning("同花顺人气榜未找到股票列表")
        logger.debug(f"响应: {json.dumps(data, ensure_ascii=False)[:500]}")
        return []

    result = _parse_ths_stock_list(stock_list)
    logger.info(f"同花顺人气榜抓取成功: {len(result)}条")
    return _enrich_concepts(result[:100], concept_map)


def _params_to_str(params: dict) -> str:
    """参数dict转URL查询字符串 (用于日志)"""
    if not params:
        return ''
    return '&'.join(f'{k}={v}' for k, v in params.items())


def _parse_ths_stock_list(stock_list: list, rank_offset: int = 0) -> List[Dict[str, Any]]:
    """
    解析同花顺API返回的股票列表

    已知字段 (dq.10jqka.com.cn):
      code, name, order(排名), rise_and_fall(涨跌幅%),
      rate(热度值), tag.concept_tag(概念标签), market, search_cnt,
      hot_rank_chg, display_order, update_time
    """
    result = []
    for idx, item in enumerate(stock_list):
        if not isinstance(item, dict):
            continue

        code = _pick_str(item, ['code', 'stockCode', 'stock_code', 'ts_code'])
        name = _pick_str(item, ['name', 'stockName', 'stock_name', 'ts_name'])
        if not code or not name:
            continue

        code = _format_code(code)

        # 同花顺 API 不返回 price，后续可从东方财富数据补全
        price = _safe_float(_pick_first(item, ['price', 'currentPrice', 'latestPrice', 'current_price', 'close']))

        # 涨跌幅: rise_and_fall 是百分比数值，如 4.7476 表示 +4.75%
        change_pct = _safe_float(_pick_first(item, [
            'rise_and_fall', 'changePct', 'pctChange', 'change', 'pct_change',
            'change_pct', 'changePercent'
        ]))

        change_amount = _safe_float(_pick_first(item, [
            'changeAmount', 'changeAmt', 'change_amount'
        ]))

        # 排名: order 字段
        rank = int(_pick_first(item, [
            'order', 'rank', 'ranking', 'sort', 'sort_order', 'display_order'
        ], default=idx + 1 + rank_offset))

        # 热度值: rate 是字符串如 "23870.0"
        hot_val = str(_pick_first(item, [
            'rate', 'hot', 'hotScore', 'hotValue', 'hot_score', 'heat', 'score'
        ], default=''))

        # 概念标签: tag.concept_tag 是数组，如 ["超超临界发电", "绿色电力"]
        concept = _extract_concept_tags(item)

        # 上榜原因
        reason = _pick_str(item, [
            'reason', 'rankReason', 'rank_reason', 'desc', 'description', 'intro', 'topic'
        ])

        result.append({
            'code': code,
            'name': name,
            'price': price,
            'changePct': round(change_pct, 2),
            'changeAmount': round(change_amount, 2),
            'rank': rank,
            'hot': hot_val,
            'concept': concept,
            'reason': reason,
            'status': _parse_board_status(name, reason),
            'source': '同花顺',
        })

    return result


def _extract_concept_tags(item: dict) -> str:
    """
    提取概念标签，支持嵌套结构

    同花顺API: {"tag": {"concept_tag": ["超超临界发电", "绿色电力"]}}
    其他格式: {"concept": "AI算力,CPO"}, {"concepts": [...]}
    """
    # 1. tag.concept_tag (同花顺新版API)
    tag = item.get('tag')
    if isinstance(tag, dict):
        ct = tag.get('concept_tag') or tag.get('conceptTag') or tag.get('tags')
        if isinstance(ct, list):
            return ','.join(str(t) for t in ct if t)
        if isinstance(ct, str) and ct:
            return ct

    # 2. 直接的concept字段
    for key in ['concept', 'concepts', 'tags', 'plate', 'industry', 'plate_name']:
        val = item.get(key)
        if isinstance(val, list):
            return ','.join(str(t) for t in val if t)
        if isinstance(val, str) and val:
            return val

    return ''


def _pick_first(item: dict, keys: List[str], default=None):
    """从dict中按优先级取第一个存在的值"""
    for k in keys:
        v = item.get(k)
        if v is not None and v != '':
            return v
    return default


def _pick_str(item: dict, keys: List[str]) -> str:
    """从dict中按优先级取第一个存在的字符串值"""
    v = _pick_first(item, keys, default='')
    return str(v).strip() if v else ''


def _safe_float(val) -> float:
    """安全转float"""
    if val is None:
        return 0.0
    try:
        return float(val)
    except (ValueError, TypeError):
        return 0.0


def _parse_board_status(name: str, reason: str) -> str:
    """从reason字段解析连板状态"""
    combined = f"{reason} {name}"
    # 匹配 "N天N板" 模式
    m = re.search(r'(\d+)天(\d+)板', combined)
    if m:
        return f"{m.group(1)}天{m.group(2)}板"
    # 匹配涨停/跌停
    if '涨停' in combined:
        return '涨停'
    if '跌停' in combined:
        return '跌停'
    if '持续' in combined or '连续' in combined:
        if '上榜' in combined:
            return '持续上榜'
    # 匹配 N连板
    m = re.search(r'(\d+)连板', combined)
    if m:
        return f"{m.group(1)}连板"
    return ''


# ── 行业分类映射 (快速回退, ~5秒) ─────────────────────────────

def build_stock_industry_map(db_manager=None) -> Dict[str, List[str]]:
    """
    快速扫描申万行业分类 (~30个行业板块)，构建 股票代码→行业 映射

    耗时约3-5秒，作为概念映射不可用时的快速回退方案。
    结果缓存到 stock_concept_map 表（industry: 前缀区分）。

    返回:
        dict: {code: ['行业名', ...]}
    """
    from collections import defaultdict

    logger.info("开始构建行业分类映射 (申万行业)...")
    start_time = time.time()

    try:
        import akshare as ak
    except ImportError:
        logger.warning("akshare 不可用")
        return {}

    try:
        industry_df = ak.stock_board_industry_name_em()
        if industry_df is None or industry_df.empty:
            logger.warning("行业板块列表为空")
            return {}
    except Exception as e:
        logger.error(f"获取行业板块列表失败: {e}")
        return {}

    industry_names = industry_df['板块名称'].tolist()
    logger.info(f"将扫描 {len(industry_names)} 个行业板块")

    stock_map = defaultdict(set)
    success_count = 0

    for i, name in enumerate(industry_names):
        if not name or not str(name).strip():
            continue
        try:
            df = ak.stock_board_industry_cons_em(symbol=str(name).strip())
            if df is None or df.empty:
                continue

            code_col = None
            for col in ['代码', 'code', '股票代码']:
                if col in df.columns:
                    code_col = col
                    break
            if not code_col:
                continue

            for _, row in df.iterrows():
                raw_code = str(row[code_col]).strip()
                clean = _format_code(raw_code)
                if clean and len(clean) == 6:
                    stock_map[clean].add(str(name).strip())

            success_count += 1
        except Exception:
            continue

        time.sleep(random.uniform(0.06, 0.12))

    elapsed = time.time() - start_time
    result = {k: list(v)[:5] for k, v in stock_map.items()}
    logger.info(f"行业映射构建完成: {len(result)} 只股票, {success_count}/{len(industry_names)} 个行业, 耗时 {elapsed:.1f}s")

    # 写入数据库 (与概念映射共用 stock_concept_map 表)
    if db_manager and result:
        try:
            db_manager.save_stock_concept_map(result)
            logger.info("行业映射已缓存到数据库")
        except Exception as e:
            logger.warning(f"行业映射缓存失败: {e}")

    return result


# ── 概念板块映射构建 ──────────────────────────────────────────

def build_stock_concept_map(max_concepts: int = 150, db_manager=None) -> Dict[str, List[str]]:
    """
    扫描全量概念板块，构建 股票代码→概念列表 反向映射

    通过 akshare 获取所有概念名称，逐个获取成分股，构建反向索引。
    结果缓存到数据库 stock_concept_map 表，每日刷新一次。

    参数:
        max_concepts: 最多扫描的概念数量（按行情活跃度排序）
        db_manager: DatabaseManager 实例，用于缓存写入

    返回:
        dict: {code: [concept_name, ...]}
    """
    from collections import defaultdict

    logger.info(f"开始构建概念板块映射 (最多 {max_concepts} 个概念)...")
    start_time = time.time()

    try:
        import akshare as ak
    except ImportError:
        logger.warning("akshare 不可用，无法构建概念映射")
        return {}

    # 1. 获取所有概念板块名称
    try:
        concept_df = ak.stock_board_concept_name_em()
        if concept_df is None or concept_df.empty:
            logger.warning("概念板块列表为空")
            return {}
    except Exception as e:
        logger.error(f"获取概念板块列表失败: {e}")
        return {}

    # 按涨跌幅绝对值排序，优先扫描最活跃的概念
    if '涨跌幅' in concept_df.columns:
        concept_df['_sort_key'] = concept_df['涨跌幅'].astype(float).abs()
        concept_df = concept_df.sort_values('_sort_key', ascending=False)

    concept_names = concept_df['板块名称'].tolist()[:max_concepts]
    logger.info(f"将扫描 {len(concept_names)} 个概念板块")

    stock_map = defaultdict(set)
    success_count = 0
    fail_count = 0

    for i, name in enumerate(concept_names):
        if not name or not str(name).strip():
            continue

        try:
            df = ak.stock_board_concept_cons_em(symbol=str(name).strip())
            if df is None or df.empty:
                fail_count += 1
                continue

            code_col = None
            for col in ['代码', 'code', '股票代码']:
                if col in df.columns:
                    code_col = col
                    break
            if not code_col:
                fail_count += 1
                continue

            for _, row in df.iterrows():
                raw_code = str(row[code_col]).strip()
                clean = _format_code(raw_code)
                if clean and len(clean) == 6:
                    stock_map[clean].add(str(name).strip())

            success_count += 1

        except Exception as e:
            fail_count += 1
            if fail_count <= 3:
                logger.debug(f"概念 '{name}' 获取失败: {e}")
            continue

        # 进度日志 + 速率控制
        if (i + 1) % 30 == 0:
            elapsed = time.time() - start_time
            logger.info(f"概念扫描进度: {i+1}/{len(concept_names)} (成功 {success_count}), 已耗时 {elapsed:.1f}s")

        time.sleep(random.uniform(0.08, 0.20))

    elapsed = time.time() - start_time
    result = {k: list(v)[:10] for k, v in stock_map.items()}
    logger.info(f"概念映射构建完成: {len(result)} 只股票, 成功 {success_count}/{len(concept_names)} 个概念, 耗时 {elapsed:.1f}s")

    # 写入数据库缓存
    if db_manager and result:
        try:
            db_manager.save_stock_concept_map(result)
            logger.info("概念映射已缓存到数据库")
        except Exception as e:
            logger.warning(f"概念映射缓存到数据库失败: {e}")

    return result


def _load_concept_map_from_db(db_manager) -> Dict[str, List[str]]:
    """从数据库加载当日概念映射缓存"""
    if not db_manager:
        return {}
    try:
        return db_manager.get_stock_concept_map()
    except Exception as e:
        logger.debug(f"从数据库加载概念映射失败: {e}")
        return {}


# ── 概念标签增强 ──────────────────────────────────────────────
# 热门概念关键词映射 (作为概念映射不可用时的回退方案)
HOT_CONCEPT_KEYWORDS = {
    'AI算力': ['算力', 'AI', '人工智能', '英伟达', 'GPU', 'CPO', '光模块', '服务器', '数据中心', '芯片', '半导体'],
    '机器人': ['机器人', '人形机器人', '自动化', '减速器', '伺服'],
    '新能源': ['光伏', '锂电', '储能', '风电', '新能源', '充电桩', '固态电池'],
    '低空经济': ['低空', '飞行汽车', 'eVTOL', '无人机', '通航'],
    '汽车': ['汽车', '智能驾驶', '无人驾驶', '车联网', '零部件', '整车'],
    '消费电子': ['消费电子', '手机', 'MR', 'VR', 'AR', '苹果', '华为'],
    '煤炭电力': ['煤炭', '电力', '发电', '超超临界', '火电', '水电', '核电'],
    '有色金属': ['有色', '黄金', '铜', '铝', '稀土', '小金属', '贵金属'],
    '化工': ['化工', '磷化工', '氟化工', '钛白粉', '染料'],
    '医药': ['医药', '创新药', '中药', '医疗器械', 'CXO'],
    '军工': ['军工', '航天', '卫星', '导航', '军民融合'],
    '地产': ['地产', '房地产', '基建', '建材', '装修'],
    '金融': ['券商', '银行', '保险', '金融科技', '数字货币'],
    '消费': ['食品', '饮料', '白酒', '家电', '零售', '旅游'],
    '通信': ['5G', '6G', '通信', '卫星互联网', '光纤'],
    '传媒': ['传媒', '游戏', '影视', '出版', '短剧'],
    '环保': ['环保', '碳中和', '碳交易', '节能'],
}


def _enrich_concepts(stocks: List[Dict], concept_map: Dict[str, List[str]] = None) -> List[Dict]:
    """
    为股票补充概念标签
    优先级: 1) API原生标签 (同花顺 tag.concept_tag)  2) DB概念/行业映射  3) 关键词回退
    """
    cmap = concept_map or {}

    for stock in stocks:
        code = stock.get('code', '')
        name = stock.get('name', '')
        reason = stock.get('reason', '')

        # ① 同花顺API原生概念标签 (最权威)
        raw_concept = stock.get('concept', '')
        api_tags = set(c.strip() for c in raw_concept.split(',') if c.strip())

        # ② DB概念/行业映射 (补全)
        mapped = set(cmap.get(code, []))

        # ③ 关键词回退 (仅在以上都为空时使用)
        keyword_matched = set()
        if not api_tags and not mapped:
            search_text = f"{name} {reason}"
            for concept_name, keywords in HOT_CONCEPT_KEYWORDS.items():
                for kw in keywords:
                    if kw in search_text:
                        keyword_matched.add(concept_name)
                        break

        # 合并: API原生标签优先，再补DB映射，最后兜底关键词
        all_concepts = list(api_tags)[:3] + list(mapped - api_tags)[:4] + list(keyword_matched - api_tags - mapped)[:2]
        # 去重保序
        seen = set()
        ordered = []
        for c in all_concepts:
            if c and c not in seen:
                ordered.append(c)
                seen.add(c)

        stock['concept'] = ','.join(ordered[:5])

    return stocks


# ── 东方财富人气榜 ─────────────────────────────────────────────

def fetch_eastmoney_hot_rank() -> List[Dict[str, Any]]:
    """
    获取东方财富人气榜前100
    使用 akshare stock_hot_rank_em()

    返回:
        list[dict]: 每项包含 code, name, price, changePct, changeAmount, rank
    """
    try:
        import akshare as ak
        df = ak.stock_hot_rank_em()
        if df is None or df.empty:
            logger.warning("akshare stock_hot_rank_em 返回空数据")
            return []

        result = []
        for idx, row in df.iterrows():
            code = str(row.get('代码', '')).strip()
            name = str(row.get('股票名称', '')).strip()
            if not code or not name:
                continue

            rank = int(row.get('当前排名', idx + 1))
            price = _safe_float(row.get('最新价', 0))
            change_pct = _safe_float(row.get('涨跌幅', 0))
            change_amount = _safe_float(row.get('涨跌额', 0))

            result.append({
                'code': _format_code(code),
                'name': name,
                'price': price,
                'changePct': round(change_pct, 2),
                'changeAmount': round(change_amount, 2),
                'rank': rank,
                'hot': '',  # 东方财富人气榜暂不提供热度值
                'concept': '',
                'reason': '',
                'status': '',
                'source': '东方财富',
            })

        logger.info(f"东方财富人气榜抓取成功: {len(result)}条")
        return result[:100]

    except ImportError:
        logger.warning("akshare 不可用，跳过东方财富人气榜")
        return []
    except Exception as e:
        logger.warning(f"东方财富人气榜抓取失败: {e}")
        return []


def _format_code(raw: str) -> str:
    """标准化股票代码 (去掉SH/SZ/BJ前缀, 6位)"""
    raw = raw.strip().upper()
    raw = raw.replace('SH', '').replace('SZ', '').replace('BJ', '')
    return raw[:6]


# ── 聚合入口 ──────────────────────────────────────────────────

def get_all_popularity_rank(retry_count: int = 3, db_manager=None) -> Dict[str, Any]:
    """
    获取双平台人气排行榜

    返回:
        {
            'eastmoney': [...],    # 东方财富 100条
            'tonghuashun': [...],  # 同花顺 100条
            'updateTime': str,
            'totalUp': int,
            'totalDown': int,
        }
    """
    logger.info("开始抓取双平台人气排行榜...")

    # 加载概念映射缓存
    concept_map = _load_concept_map_from_db(db_manager)
    if concept_map:
        logger.info(f"已加载概念映射缓存: {len(concept_map)} 只股票")
    else:
        logger.info("概念映射缓存为空，将使用关键词回退匹配")

    # 并发抓取（可优化为线程池，当前顺序执行以降低反爬风险）
    em_data = fetch_eastmoney_hot_rank()
    time.sleep(random.uniform(0.3, 0.8))
    ths_data = fetch_tonghuashun_hot_rank(concept_map=concept_map)

    # 价格交叉补全 (同花顺API不返回price，从东方财富数据补)
    em_price_map = {s['code']: s['price'] for s in em_data if s.get('price')}
    ths_price_map = {s['code']: s['price'] for s in ths_data if s.get('price')}
    for s in ths_data:
        if not s.get('price') and s['code'] in em_price_map:
            s['price'] = em_price_map[s['code']]
    for s in em_data:
        if not s.get('price') and s['code'] in ths_price_map:
            s['price'] = ths_price_map[s['code']]

    # 概念标签从同花顺补全到东方财富 (同花顺API返回真实概念标签)
    ths_concept_map = {s['code']: s.get('concept', '') for s in ths_data if s.get('concept')}
    for s in em_data:
        ths_concept = ths_concept_map.get(s['code'], '')
        if ths_concept:
            em_existing = s.get('concept', '')
            # 同花顺概念权威性最高，放在前面
            if em_existing:
                s['concept'] = ths_concept + ',' + em_existing
            else:
                s['concept'] = ths_concept

    # 统计涨跌
    all_stocks = em_data + ths_data
    up_count = sum(1 for s in all_stocks if s['changePct'] > 0)
    down_count = sum(1 for s in all_stocks if s['changePct'] < 0)

    return {
        'eastmoney': em_data,
        'tonghuashun': ths_data,
        'updateTime': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'totalUp': up_count,
        'totalDown': down_count,
        'emCount': len(em_data),
        'thsCount': len(ths_data),
    }

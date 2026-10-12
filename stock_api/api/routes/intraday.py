"""
分时数据API路由
"""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional, List
from datetime import date, datetime

from models.intraday import (
    IntradayRequest, IntradayDataResponse, 
    BatchIntradayRequest, BatchIntradayResponse
)
from models.common import BaseResponse, ErrorResponse
from services.intraday_service import IntradayService
from services.qmt_service import QMTService

router = APIRouter()
intraday_service = IntradayService()
qmt_service = QMTService()


async def _get_intraday_from_index_table(db_manager, index_name: str):
    """从 index_intraday_data 表回溯获取最近交易日分时数据，返回 (df, trade_date)"""
    from datetime import timedelta
    current_date = date.today()
    for i in range(16):
        check_date = current_date - timedelta(days=i)
        if check_date.weekday() >= 5:
            continue
        try:
            db_df = await db_manager.get_intraday_data(index_name, check_date)
            if db_df is not None and not db_df.empty:
                return db_df, check_date
        except Exception:
            continue
    return None, None


@router.get("/", response_model=BaseResponse)
async def get_intraday_info():
    """获取分时数据API信息"""
    return BaseResponse(
        success=True,
        message="分时数据API",
        data={
            "description": "提供股票指数分时数据获取功能",
            "endpoints": [
                "GET /single - 获取单个指数分时数据",
                "POST /single - 获取单个指数分时数据（POST方式）",
                "GET /fallback - 获取分时数据（带回溯）",
                "POST /batch - 批量获取多个指数分时数据",
                "GET /default - 获取默认指数分时数据"
            ]
        }
    )


@router.get("/single", response_model=IntradayDataResponse)
async def get_single_intraday_data(
    em_code: str = Query(..., description="东方财富指数代码"),
    name: str = Query(..., description="指数名称"),
    target_date: Optional[str] = Query(None, description="目标日期 YYYY-MM-DD"),
    retry_count: int = Query(3, description="重试次数", ge=1, le=10)
):
    """获取单个指数的分时数据（GET方式）"""
    try:
        # 解析日期
        parsed_date = None
        if target_date:
            try:
                parsed_date = datetime.strptime(target_date, "%Y-%m-%d").date()
            except ValueError:
                raise HTTPException(status_code=400, detail="日期格式错误，请使用 YYYY-MM-DD 格式")
        
        result = intraday_service.get_single_intraday_data(
            em_code=em_code,
            name=name,
            target_date=parsed_date,
            retry_count=retry_count
        )

        return IntradayDataResponse(**result)

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取分时数据失败: {str(e)}")


@router.post("/single", response_model=IntradayDataResponse)
async def post_single_intraday_data(request: IntradayRequest):
    """获取单个指数的分时数据（POST方式）"""
    try:
        result = intraday_service.get_single_intraday_data(
            em_code=request.em_code,
            name=request.name,
            target_date=request.target_date,
            retry_count=3
        )
        
        return IntradayDataResponse(**result)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取分时数据失败: {str(e)}")


@router.get("/fallback", response_model=IntradayDataResponse)
async def get_intraday_data_with_fallback(
    em_code: str = Query(..., description="东方财富指数代码"),
    name: str = Query(..., description="指数名称"),
    max_days_back: int = Query(10, description="最大回溯天数", ge=1, le=30)
):
    """获取分时数据（带回溯功能）"""
    try:
        result = await intraday_service.get_intraday_data_with_fallback_service(
            em_code=em_code,
            name=name,
            max_days_back=max_days_back
        )
        
        return IntradayDataResponse(**result)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取分时数据失败: {str(e)}")


@router.post("/batch", response_model=BatchIntradayResponse)
async def get_batch_intraday_data(request: BatchIntradayRequest):
    """批量获取多个指数的分时数据"""
    try:
        if not request.indices:
            raise HTTPException(status_code=400, detail="指数列表不能为空")
        
        # 验证指数列表格式
        for i, index_info in enumerate(request.indices):
            if not isinstance(index_info, dict):
                raise HTTPException(status_code=400, detail=f"第 {i+1} 个指数配置格式错误")
            if "em_code" not in index_info or "name" not in index_info:
                raise HTTPException(status_code=400, detail=f"第 {i+1} 个指数配置缺少必要字段 em_code 或 name")
        
        result = await intraday_service.get_batch_intraday_data(
            indices=request.indices,
            target_date=request.target_date,
            max_days_back=request.max_days_back
        )
        
        return BatchIntradayResponse(**result)
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"批量获取分时数据失败: {str(e)}")


@router.get("/{index_code}", response_model=BaseResponse)
async def get_intraday_by_code(
    index_code: str,
    max_days_back: int = Query(10, description="最大回溯天数", ge=1, le=30)
):
    """根据指数代码获取分时数据"""
    try:
        # 指数代码映射
        index_mapping = {
            "000001": "上证指数",
            "399001": "深证成指", 
            "399006": "创业板指",
            "000688": "科创综指"
        }
        
        # QMT 简称映射
        qmt_mapping = {
            "000001": "sh",
            "399001": "sz",
            "399006": "cyb",
            "000688": "kc50"
        }
        
        if index_code not in index_mapping:
            raise HTTPException(status_code=404, detail=f"不支持的指数代码: {index_code}")
        
        index_name = index_mapping[index_code]
        # ==========================================
        # 1. 优先查本地数据库当日分时数据
        # ==========================================
        result = None
        data_source = "数据库"
        is_from_db = True
        today_date = date.today()
        
        db_manager = qmt_service.db_manager
        
        qmt_symbol = qmt_mapping.get(index_code, "")
        qmt_symbol_full = qmt_service.INDEX_MAP.get(qmt_symbol, "") if qmt_symbol else ""

        # 尝试查数据库中最新分时数据
        if qmt_symbol_full:
            db_df, db_date = await db_manager.get_qmt_intraday_data(qmt_symbol_full)
            # 如果数据库中确实是今天的数据，直接使用
            if db_df is not None and not db_df.empty and db_date == today_date:
                result = intraday_service._convert_dataframe_to_response(
                    db_df, index_name, db_date, from_db=True,
                    is_historical=False
                )
                data_source = "数据库(QMT)"

        # ==========================================
        # 2. 如果今天是工作日且数据库中尚无今日数据，主动触发一次实时拉取（内部会自动落库）
        # ==========================================
        if not result and qmt_symbol and today_date.weekday() < 5:
            try:
                live_res = await qmt_service.get_index_intraday(name=qmt_symbol, period="1m", count=240)
                if live_res and live_res.get("success") and live_res.get("data"):
                    result = live_res
                    data_source = "实时引擎(QMT/Tencent)"
                    is_from_db = False
            except Exception as e:
                logger.warning(f"主动触发拉取实时分时失败 ({index_name}): {e}")

        # ==========================================
        # 3. 若实时未取到（如非交易日、周末或接口异常），再回退读取最近历史交易日数据
        # ==========================================
        if not result:
            if qmt_symbol_full:
                db_df, db_date = await db_manager.get_qmt_intraday_data(qmt_symbol_full)
                if db_df is not None and not db_df.empty:
                    result = intraday_service._convert_dataframe_to_response(
                        db_df, index_name, db_date, from_db=True,
                        is_historical=(db_date != today_date)
                    )
                    data_source = "数据库(QMT历史)"

            if not result:
                db_df, db_date = await _get_intraday_from_index_table(db_manager, index_name)
                if db_df is not None and not db_date is None:
                    result = intraday_service._convert_dataframe_to_response(
                        db_df, index_name, db_date, from_db=True,
                        is_historical=(db_date != today_date)
                    )
                    data_source = "数据库(历史)"
                    
        # 4. 彻底无数据，构造空的合法结构
        if not result:
            result = {
                "success": True,
                "message": "数据库中暂无数据",
                "data": [],
                "trade_date": today_date
            }
        
        # 构造响应数据，确保格式正确
        data_list = result.get('data', [])
        
        # ==========================================
        # 计算当前价格和涨跌幅 (支持别名匹配 + 分时最后价格兜底)
        # ==========================================
        current_price = 0
        change = 0
        change_percent = 0
        
        topbar_name_map = {
            "000001": ["上证指数", "上证"],
            "399001": ["深证成指", "深成指"],
            "399006": ["创业板指", "创业板"],
            "000688": ["科创50", "科创综指", "科创"]
        }
        target_names = topbar_name_map.get(index_code, [index_name])

        from services.sh_index_service import sh_index_service
        try:
            topbar_data = await sh_index_service.get_topbar_indices()
            for item in topbar_data:
                if item.get("name") in target_names:
                    current_price = item.get("price", 0)
                    change = item.get("change", 0)
                    change_percent = item.get("changePct", 0)
                    break
        except Exception as e:
            pass

        # 兜底：若顶栏未匹配到但分时数据存在，从分时数据计算
        if (not current_price or current_price == 0) and data_list:
            last_item = data_list[-1]
            first_item = data_list[0]
            current_price = last_item.get('close_price', 0)
            pre_close = result.get('pre_close', 0) or first_item.get('close_price', 0)
            if pre_close and pre_close > 0:
                change = round(current_price - pre_close, 2)
                change_percent = round((change / pre_close) * 100, 2)


        # 转换分时数据格式为前端期望的驼峰格式
        intraday_data = []
        for item in data_list:
            # 统一时间格式
            time_val = item.get('time', '')
            formatted_time = ""
            
            if isinstance(time_val, datetime):
                formatted_time = time_val.strftime("%H:%M")
            elif isinstance(time_val, str):
                try:
                    if ' ' in time_val: # YYYY-MM-DD HH:MM:SS
                        formatted_time = time_val.split(' ')[1][:5]
                    else:
                        formatted_time = time_val[:5]
                except:
                    formatted_time = str(time_val)
            else:
                formatted_time = str(time_val)
            
            intraday_data.append({
                "time": formatted_time,
                "close": item.get('close_price', 0)
            })
        
        calc_pre_close = result.get('pre_close', 0.0)
        if not calc_pre_close or calc_pre_close == 0.0:
            if current_price and change is not None:
                calc_pre_close = round(current_price - change, 2)

        response_data = {
            "current": current_price,
            "change": change,
            "changePercent": change_percent,
            "preClose": calc_pre_close,
            "pre_close": calc_pre_close,
            "intradayData": intraday_data,
            "date": result.get('trade_date', date.today()),
            "dataSource": data_source,
            "fromDatabase": is_from_db
        }
        
        return BaseResponse(
            success=True,
            message=f"获取{index_name}数据成功 ({data_source})",
            data=response_data
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取指数 {index_code} 分时数据失败: {str(e)}")


@router.get("/{index_code}/from-db", response_model=BaseResponse)
async def get_intraday_from_db(
    index_code: str,
    trade_date: Optional[str] = Query(None, description="交易日期(YYYY-MM-DD)")
):
    """从数据库获取历史指数分时数据（不走 AKShare）"""
    try:
        # 指数代码映射
        index_mapping = {
            "000001": "上证指数",
            "399001": "深证成指",
            "399006": "创业板指",
            "000688": "科创综指"
        }

        # QMT symbol 映射
        qmt_mapping = {
            "000001": "sh",
            "399001": "sz",
            "399006": "cyb",
            "000688": "kc50"
        }

        if index_code not in index_mapping:
            raise HTTPException(status_code=404, detail=f"不支持的指数代码: {index_code}")

        index_name = index_mapping[index_code]
        db_manager = qmt_service.db_manager

        # 解析目标日期
        target_date = None
        if trade_date:
            try:
                target_date = datetime.strptime(trade_date, "%Y-%m-%d").date()
            except ValueError:
                raise HTTPException(status_code=400, detail="日期格式错误，请使用 YYYY-MM-DD")

        # 1. 优先从 qmt_intraday_data 表读取
        result = None
        data_source = "数据库"
        qmt_symbol = qmt_mapping.get(index_code, "")
        if qmt_symbol:
            qmt_symbol_full = qmt_service.INDEX_MAP.get(qmt_symbol, "")
            if qmt_symbol_full:
                if target_date:
                    db_df, db_date = await db_manager.get_qmt_intraday_data(qmt_symbol_full, target_date)
                else:
                    db_df, db_date = await db_manager.get_qmt_intraday_data(qmt_symbol_full)
                if db_df is not None and not db_df.empty:
                    result = intraday_service._convert_dataframe_to_response(
                        db_df, index_name, db_date, from_db=True,
                        is_historical=(db_date != date.today())
                    )
                    data_source = "数据库(QMT)"

        # 2. qmt_intraday_data 无数据，再查 index_intraday_data 表
        if not result:
            if target_date:
                db_df = await db_manager.get_intraday_data(index_name, target_date)
                if db_df is not None and not db_df.empty:
                    result = intraday_service._convert_dataframe_to_response(
                        db_df, index_name, target_date, from_db=True,
                        is_historical=(target_date != date.today())
                    )
                    data_source = "数据库"
            else:
                db_df, db_date = await _get_intraday_from_index_table(db_manager, index_name)
                if db_df is not None and db_date is not None:
                    result = intraday_service._convert_dataframe_to_response(
                        db_df, index_name, db_date, from_db=True,
                        is_historical=(db_date != date.today())
                    )
                    data_source = "数据库"

        if not result or not result.get('success'):
            result = {
                "success": True,
                "message": "数据库中暂无数据",
                "data": [],
                "trade_date": date.today()
            }

        # ==========================================
        # 计算当前价格和涨跌幅 (支持别名匹配 + 分时最后价格兜底)
        # ==========================================
        current_price = 0
        change = 0
        change_percent = 0
        
        topbar_name_map = {
            "000001": ["上证指数", "上证"],
            "399001": ["深证成指", "深成指"],
            "399006": ["创业板指", "创业板"],
            "000688": ["科创50", "科创综指", "科创"]
        }
        target_names = topbar_name_map.get(index_code, [index_name])

        from services.sh_index_service import sh_index_service
        try:
            topbar_data = await sh_index_service.get_topbar_indices()
            for item in topbar_data:
                if item.get("name") in target_names:
                    current_price = item.get("price", 0)
                    change = item.get("change", 0)
                    change_percent = item.get("changePct", 0)
                    break
        except Exception as e:
            pass

        data_list = result.get('data', [])
        # 兜底：若顶栏未匹配到但分时数据存在，从分时数据计算
        if (not current_price or current_price == 0) and data_list:
            last_item = data_list[-1]
            first_item = data_list[0]
            current_price = last_item.get('close_price', 0)
            pre_close = result.get('pre_close', 0) or first_item.get('close_price', 0)
            if pre_close and pre_close > 0:
                change = round(current_price - pre_close, 2)
                change_percent = round((change / pre_close) * 100, 2)
        # 转换分时数据格式为前端期望的驼峰格式
        intraday_data = []
        for item in data_list:
            time_str = item.get('time', '')
            if isinstance(time_str, str):
                try:
                    if 'days' in time_str:
                        parts = time_str.split(' days ')
                        if len(parts) == 2:
                            date_part = parts[0].split()[-1]
                            time_part = parts[1]
                            time_str = f"{date_part} {time_part}"

                    dt = datetime.strptime(time_str, "%Y-%m-%d %H:%M:%S")
                    formatted_time = dt.strftime("%H:%M")
                except:
                    formatted_time = time_str
            else:
                formatted_time = str(time_str)

            intraday_data.append({
                "time": formatted_time,
                "close": item.get('close_price', 0)
            })

        actual_date = result.get('trade_date', '')
        response_data = {
            "current": current_price,
            "change": change,
            "changePercent": change_percent,
            "intradayData": intraday_data,
            "date": actual_date,
            "dataSource": data_source,
            "fromDatabase": True,
            "isHistorical": True,
            "historicalDate": str(actual_date) if actual_date else ''
        }

        return BaseResponse(
            success=True,
            message=f"从数据库获取{index_name}历史数据成功 ({data_source})",
            data=response_data
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"从数据库获取指数 {index_code} 分时数据失败: {str(e)}")


@router.get("/default", response_model=BatchIntradayResponse)
async def get_default_intraday_data(
    max_days_back: int = Query(10, description="最大回溯天数", ge=1, le=30)
):
    """获取默认指数的分时数据"""
    try:
        # 默认指数配置
        default_indices = [
            {"em_code": "000001", "name": "上证指数"},
            {"em_code": "399001", "name": "深证成指"},
            {"em_code": "399006", "name": "创业板指"},
            {"em_code": "000688", "name": "科创综指"},
        ]
        
        result = await intraday_service.get_batch_intraday_data(
            indices=default_indices,
            target_date=None,
            max_days_back=max_days_back
        )
        
        return BatchIntradayResponse(**result)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取默认指数分时数据失败: {str(e)}")
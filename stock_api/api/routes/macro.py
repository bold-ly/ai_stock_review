"""
宏观数据 API（P0）
"""
from fastapi import APIRouter, Depends, HTTPException, Query

from api.dependencies import get_current_admin_user
from models.common import BaseResponse
from services.macro_service import macro_service

router = APIRouter()


@router.get("/", response_model=BaseResponse)
async def macro_info():
    return BaseResponse(
        success=True,
        message="宏观数据 API",
        data={
            "endpoints": [
                "GET /p0-dashboard",
                "GET /series",
                "POST /sync",
            ],
            "indicators": [
                "m1_yoy", "m2_yoy", "pmi_man", "pmi_nman",
                "export_yoy", "import_yoy", "export_mom", "import_mom",
                "bond_10y", "dxy",
                "usd_cny", "usd_cnh", "pe_sh", "pe_sz", "pb_sh", "pb_sz",
                "crb", "idx_sh", "idx_sz", "idx_kc",
                "oil", "copper", "fund_pos_stock", "fund_pos_mix",
            ],
        },
    )


@router.get("/p0-dashboard", response_model=BaseResponse)
async def get_p0_dashboard():
    try:
        data = await macro_service.get_p0_dashboard()
        data["syncInProgress"] = macro_service.sync_in_progress
        return BaseResponse(success=True, message="获取宏观 P0 看板成功", data=data)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取宏观看板失败: {str(e)}")


@router.get("/series", response_model=BaseResponse)
async def get_macro_series(
    key: str = Query(..., description="指标键"),
    limit: int = Query(365, ge=10, le=1000),
):
    try:
        data = await macro_service.get_series(key=key, limit=limit)
        return BaseResponse(success=True, message="获取宏观时序成功", data=data)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取宏观时序失败: {str(e)}")


@router.post("/sync", response_model=BaseResponse)
async def sync_macro_data(
    force: bool = Query(True, description="是否强制全量同步"),
    background: bool = Query(False, description="是否后台异步同步（推荐，不阻塞页面）"),
    admin_user: dict = Depends(get_current_admin_user),
):
    try:
        if background:
            started = await macro_service.schedule_sync(force=force)
            msg = "宏观数据已在后台同步" if started else "同步任务已在进行中"
            return BaseResponse(
                success=True,
                message=msg,
                data={"background": True, "started": started},
            )

        stats = await macro_service.sync_all(force=force)
        if stats.get("reason") == "running":
            return BaseResponse(
                success=True,
                message="同步任务已在进行中，请稍后再试",
                data=stats,
            )
        return BaseResponse(success=True, message="宏观数据同步完成", data=stats)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"宏观数据同步失败: {str(e)}")

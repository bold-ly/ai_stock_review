"""
后台管理相关的 Pydantic 模型
"""
from pydantic import BaseModel
from typing import Optional

class CreateAdminUserReq(BaseModel):
    username: str
    password: str
    email: Optional[str] = ""
    phone: Optional[str] = ""
    role: Optional[str] = "user"
    is_admin: Optional[int] = 0

class UpdateAdminUserReq(BaseModel):
    username: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    role: Optional[str] = None
    is_admin: Optional[int] = None
    is_active: Optional[int] = None
    password: Optional[str] = None

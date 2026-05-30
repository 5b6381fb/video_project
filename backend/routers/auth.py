"""
认证路由 —— 用户登录、状态检查、修改密码

所有接口基于 JWT Token 认证。
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db
from models import User
from schemas import LoginRequest, TokenResponse, PasswordChangeRequest
from auth import hash_password, verify_password, create_access_token, get_current_user

# 创建路由对象，URL 前缀 /api/auth
router = APIRouter(prefix="/api/auth", tags=["Auth"])


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    """
    用户登录

    验证用户名和密码，成功则返回 JWT Token（有效期 24h）。
    """
    # 按用户名查找用户
    result = await db.execute(select(User).where(User.username == body.username))
    user = result.scalar_one_or_none()

    # 用户不存在或密码不匹配 → 401
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password"
        )

    # 生成 Token（sub 存用户 ID，username 存用户名）
    token = create_access_token({"sub": str(user.id), "username": user.username})
    return {"access_token": token, "token_type": "bearer"}


@router.get("/check")
async def check(current_user: User = Depends(get_current_user)):
    """
    验证 Token 有效性

    由 get_current_user 依赖自动完成验证，此处仅返回用户信息。
    用于前端页面刷新时判断登录态是否有效。
    """
    return {"username": current_user.username, "valid": True}


@router.put("/password")
async def change_password(
    body: PasswordChangeRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    修改当前用户密码

    需提供旧密码验证身份，新密码至少 4 位。
    """
    # 验证旧密码
    if not verify_password(body.old_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Old password is incorrect"
        )

    # 更新为新密码哈希
    current_user.password_hash = hash_password(body.new_password)
    await db.commit()
    return {"message": "Password changed successfully"}

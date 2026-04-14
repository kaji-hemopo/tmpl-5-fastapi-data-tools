"""Auth router — /auth/login, /auth/me."""
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from app.services.auth_service import AuthService, authenticate_user

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserInfo(BaseModel):
    username: str


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest):
    """Authenticate and return a JWT token."""
    if authenticate_user(body.username, body.password):
        token = AuthService.create_access_token(body.username)
        return LoginResponse(access_token=token)
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Incorrect username or password",
    )


@router.get("/me", response_model=UserInfo)
def me(user: UserInfo = Depends(get_current_user)):
    """Return current authenticated user."""
    return UserInfo(username=user.username)


# Lazy import to avoid circular dependency
from app.services.auth_deps import get_current_user

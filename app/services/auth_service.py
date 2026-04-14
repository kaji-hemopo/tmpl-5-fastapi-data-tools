"""JWT authentication service for TMPL-5."""
import os
from datetime import datetime, timedelta
from typing import Optional

from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel

# Use a strong secret — override via JWT_SECRET env var in production
JWT_SECRET = os.getenv("JWT_SECRET", "tmpl5-dev-secret-change-in-production")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class TokenData(BaseModel):
    username: str
    exp: Optional[datetime] = None


class AuthService:
    """Handles JWT token creation and verification."""

    @staticmethod
    def hash_password(password: str) -> str:
        return pwd_context.hash(password)

    @staticmethod
    def verify_password(plain: str, hashed: str) -> bool:
        return pwd_context.verify(plain, hashed)

    @staticmethod
    def create_access_token(username: str, expires_delta: Optional[timedelta] = None) -> str:
        expire = datetime.utcnow() + (expires_delta or timedelta(minutes=JWT_EXPIRE_MINUTES))
        to_encode = {"sub": username, "exp": expire}
        return jwt.encode(to_encode, JWT_SECRET, algorithm=JWT_ALGORITHM)

    @staticmethod
    def verify_token(token: str) -> Optional[TokenData]:
        try:
            payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
            username = payload.get("sub")
            exp = payload.get("exp")
            if not username:
                return None
            return TokenData(username=username, exp=datetime.fromtimestamp(exp) if exp else None)
        except JWTError:
            return None


# Pre-seeded demo credentials — replace with DB-backed users in production
DEMO_USERS = {
    "admin": AuthService.hash_password("tmpl5-demo-2026"),
}


def authenticate_user(username: str, password: str) -> bool:
    """Check credentials against demo user store."""
    hashed = DEMO_USERS.get(username)
    if not hashed:
        return False
    return AuthService.verify_password(password, hashed)

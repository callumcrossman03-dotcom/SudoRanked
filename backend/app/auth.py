import datetime
import hashlib
import logging
import os

import bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from . import models
from .database import get_db
from .schemas import MAX_PASSWORD_BYTES

# Signs session tokens. The fallback is only for running on your own computer:
# anyone who knows it can forge a login, so set SUDORANK_SECRET_KEY to deploy.
SECRET_KEY = os.environ.get("SUDORANK_SECRET_KEY")
if not SECRET_KEY:
    logging.getLogger("uvicorn.error").warning("SUDORANK_SECRET_KEY is not set; using the development key.")
    SECRET_KEY = "dev-secret-change-me"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 1 day

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

# bcrypt is called directly: passlib 1.7.4 does not work with bcrypt >= 4.1.


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        secret = plain_password.encode("utf-8")
    except UnicodeEncodeError:
        return False
    if len(secret) > MAX_PASSWORD_BYTES:
        return False  # no stored password can be this long, and bcrypt would raise
    return bcrypt.checkpw(secret, hashed_password.encode("utf-8"))


def _password_stamp(user: models.User) -> str:
    """Changes whenever the password does, so older logins stop working."""
    return hashlib.sha256(user.hashed_password.encode("utf-8")).hexdigest()[:16]


def create_access_token(user: models.User) -> str:
    expire = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )
    payload = {"sub": user.username, "pwd": _password_stamp(user), "exp": expire}
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(
    token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)
) -> models.User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    user = db.query(models.User).filter(models.User.username == username).first()
    if user is None or payload.get("pwd") != _password_stamp(user):
        raise credentials_exception
    return user

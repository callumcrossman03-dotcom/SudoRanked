from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import auth, models, ratelimit, schemas
from ..database import get_db

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _find_by_username(db: Session, username: str):
    """
    The exact name, or failing that the only name differing in capitals. Phones
    capitalise the first letter, and sign-up already treats the two as one name.
    """
    exact = db.query(models.User).filter(models.User.username == username).first()
    if exact:
        return exact
    matches = db.query(models.User).filter(func.lower(models.User.username) == username.lower()).limit(2).all()
    return matches[0] if len(matches) == 1 else None


@router.post("/register", response_model=schemas.UserOut, status_code=status.HTTP_201_CREATED)
def register(payload: schemas.UserCreate, db: Session = Depends(get_db)):
    name_taken = HTTPException(status_code=400, detail="Username already taken")
    # "Maya" and "maya" would look like the same player on a leaderboard.
    same_name = func.lower(models.User.username) == payload.username.lower()
    if db.query(models.User).filter(same_name).first():
        raise name_taken

    user = models.User(
        username=payload.username,
        hashed_password=auth.hash_password(payload.password),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        # Another sign-up took the exact name between the check and the save.
        db.rollback()
        raise name_taken
    db.refresh(user)
    return user


@router.post("/login", response_model=schemas.Token)
def login(request: Request, form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    username = form_data.username.strip()
    address = ratelimit.client_address(request)
    by_name = (address, username.lower())
    # Checked before the password, so a blocked person learns nothing from the answer.
    waiting = max(ratelimit.LOGIN_BY_NAME.wait_time(by_name), ratelimit.LOGIN_BY_ADDRESS.wait_time(address))
    if waiting:
        raise ratelimit.refuse(waiting, "login attempts")

    user = _find_by_username(db, username)
    if not auth.verify_password(form_data.password, user.hashed_password if user else auth.DUMMY_HASH) or not user:
        ratelimit.LOGIN_BY_NAME.record(by_name)
        ratelimit.LOGIN_BY_ADDRESS.record(address)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
        )
    ratelimit.LOGIN_BY_NAME.clear(by_name)
    token = auth.create_access_token(user)
    return schemas.Token(access_token=token)


@router.post("/password", response_model=schemas.Token)
def change_password(
    payload: schemas.PasswordChange,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    """Change the password and return a fresh token; all older tokens stop working."""
    if not auth.verify_password(payload.current_password, current_user.hashed_password):
        # Not a 401: the login itself is fine, only this one field is wrong.
        raise HTTPException(status_code=400, detail="Your current password is incorrect")
    current_user.hashed_password = auth.hash_password(payload.new_password)
    db.commit()
    return schemas.Token(access_token=auth.create_access_token(current_user))


@router.get("/me", response_model=schemas.UserOut)
def me(current_user: models.User = Depends(auth.get_current_user)):
    return current_user

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import auth, models, schemas, services
from ..database import get_db

router = APIRouter(prefix="/api/stats", tags=["stats"])


@router.get("/me", response_model=schemas.StatsOut)
def my_stats(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    return services.user_stats(db, current_user.id, services.utc_today())

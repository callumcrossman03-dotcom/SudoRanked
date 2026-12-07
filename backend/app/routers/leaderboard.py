from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import schemas, services
from ..database import get_db

router = APIRouter(prefix="/api/leaderboard", tags=["leaderboard"])


@router.get("/daily", response_model=List[schemas.DailyLeaderboardEntry])
def daily_leaderboard(db: Session = Depends(get_db)):
    return services.daily_standings(db, services.utc_today())


@router.get("/alltime", response_model=List[schemas.AllTimeLeaderboardEntry])
def alltime_leaderboard(db: Session = Depends(get_db)):
    return services.alltime_standings(db)

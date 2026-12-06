from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from backend.api.deps import csrf_protect, get_current_user
from backend.db.session import get_db
from backend.models import User
from backend.schemas.analysis import AnalysisKind, AnalysisPage, AnalysisStats
from backend.services import analysis_service

router = APIRouter(prefix="/analyses", tags=["analyses"], dependencies=[Depends(csrf_protect)])


@router.get("", response_model=AnalysisPage)
def list_analyses(
    page: int = Query(1, ge=1, le=100000),
    page_size: int = Query(10, ge=1, le=100),
    kind: AnalysisKind | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return analysis_service.list_analyses(db, user_id=user.id, page=page, page_size=page_size, kind=kind)


@router.get("/stats", response_model=AnalysisStats)
def stats(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return analysis_service.get_stats(db, user_id=user.id)


@router.delete("/{analysis_id}", status_code=204)
def delete_analysis(analysis_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    analysis_service.delete_analysis(db, user_id=user.id, analysis_id=analysis_id)
    return Response(status_code=204)

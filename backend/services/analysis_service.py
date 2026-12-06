import math

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from backend.core.errors import NotFoundError
from backend.core.security import utcnow
from backend.models import Analysis


def save_analysis(
    db: Session, *, user_id: int, kind: str, result: dict, details: dict | None = None
) -> Analysis:
    row = Analysis(
        user_id=user_id,
        kind=kind,
        prediction=result["prediction"],
        confidence=float(result["confidence"]),
        scores=result["scores"],
        details=details,
    )
    db.add(row)
    db.commit()
    return row


def list_analyses(db: Session, *, user_id: int, page: int, page_size: int, kind: str | None):
    filters = [Analysis.user_id == user_id]
    if kind:
        filters.append(Analysis.kind == kind)
    total = db.scalar(select(func.count()).select_from(Analysis).where(*filters)) or 0
    items = db.scalars(
        select(Analysis)
        .where(*filters)
        .order_by(Analysis.created_at.desc(), Analysis.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": max(1, math.ceil(total / page_size)),
    }


def delete_analysis(db: Session, *, user_id: int, analysis_id: int) -> None:
    # Scoped by user_id so one user can never delete another's records.
    result = db.execute(
        delete(Analysis).where(Analysis.id == analysis_id, Analysis.user_id == user_id)
    )
    db.commit()
    if result.rowcount == 0:
        raise NotFoundError("Analysis not found.")


def get_stats(db: Session, *, user_id: int) -> dict:
    mine = Analysis.user_id == user_id
    total = db.scalar(select(func.count()).select_from(Analysis).where(mine)) or 0
    month_start = utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    this_month = (
        db.scalar(
            select(func.count()).select_from(Analysis).where(mine, Analysis.created_at >= month_start)
        )
        or 0
    )
    by_kind = dict(
        db.execute(
            select(Analysis.kind, func.count()).where(mine).group_by(Analysis.kind)
        ).all()
    )
    dist = db.execute(
        select(Analysis.prediction, func.count().label("n"))
        .where(mine)
        .group_by(Analysis.prediction)
        .order_by(func.count().desc(), Analysis.prediction)
    ).all()
    recent = db.scalars(
        select(Analysis).where(mine).order_by(Analysis.created_at.desc(), Analysis.id.desc()).limit(5)
    ).all()
    return {
        "total": total,
        "this_month": this_month,
        "by_kind": by_kind,
        "top_emotion": dist[0][0] if dist else None,
        "distribution": [{"emotion": e, "count": n} for e, n in dist],
        "recent": recent,
    }


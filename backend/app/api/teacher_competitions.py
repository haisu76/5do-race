"""TeacherCompetition (teachers self-participating) routes."""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.models.teacher_competition import TeacherCompetition
from app.models.competition import Competition
from app.schemas.teacher_competition import (
    TeacherCompetitionCreate,
    TeacherCompetitionOut,
    TeacherCompetitionUpdate,
    TeacherCompetitionWithRelations,
)


router = APIRouter(prefix="/teacher-competitions", tags=["教师参赛"])


def _enrich(record: TeacherCompetition, user: User = None, comp: Competition = None) -> TeacherCompetitionWithRelations:
    out = TeacherCompetitionWithRelations.model_validate(record)
    if user:
        out.user_name = user.name
    if comp:
        out.competition_title = comp.title
        out.competition_status = comp.status
    return out


@router.get("", response_model=List[TeacherCompetitionWithRelations])
def list_teacher_competitions(
    user_id: Optional[int] = Query(None, description="按教师筛选，不传则查全部"),
    competition_id: Optional[int] = Query(None),
    mine: bool = Query(False, description="只看我的"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(TeacherCompetition, User, Competition).join(
        User, User.id == TeacherCompetition.user_id
    ).join(Competition, Competition.id == TeacherCompetition.competition_id)
    if mine:
        query = query.filter(TeacherCompetition.user_id == current_user.id)
    elif user_id:
        query = query.filter(TeacherCompetition.user_id == user_id)
    if competition_id:
        query = query.filter(TeacherCompetition.competition_id == competition_id)
    query = query.order_by(TeacherCompetition.created_at.desc())
    rows = query.all()
    return [_enrich(r, u, c) for r, u, c in rows]


@router.post("", response_model=TeacherCompetitionOut, status_code=201)
def create_teacher_competition(
    payload: TeacherCompetitionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    exists = (
        db.query(TeacherCompetition)
        .filter(
            TeacherCompetition.user_id == payload.user_id,
            TeacherCompetition.competition_id == payload.competition_id,
        )
        .first()
    )
    if exists:
        raise HTTPException(status_code=400, detail="该教师已参与此比赛")
    if not db.query(User).filter(User.id == payload.user_id).first():
        raise HTTPException(status_code=404, detail="用户不存在")
    if not db.query(Competition).filter(Competition.id == payload.competition_id).first():
        raise HTTPException(status_code=404, detail="比赛不存在")
    record = TeacherCompetition(**payload.model_dump())
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@router.put("/{record_id}", response_model=TeacherCompetitionOut)
def update_teacher_competition(
    record_id: int,
    payload: TeacherCompetitionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = db.query(TeacherCompetition).filter(TeacherCompetition.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")
    if record.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="无权修改此记录")
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(record, k, v)
    db.commit()
    db.refresh(record)
    return record


@router.delete("/{record_id}", status_code=204)
def delete_teacher_competition(
    record_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = db.query(TeacherCompetition).filter(TeacherCompetition.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")
    if record.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="无权删除此记录")
    db.delete(record)
    db.commit()
    return None

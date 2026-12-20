"""教师档案（教师名册）路由。

教师档案是独立名录，不绑定登录账号：管理员可新增/编辑/删除，教师只读查看。
"""
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.deps import get_current_admin, get_current_user
from app.db.session import get_db
from app.models.teacher_profile import TeacherProfile
from app.models.user import User
from app.schemas.teacher_profile import (
    TeacherProfileCreate,
    TeacherProfileOut,
    TeacherProfileUpdate,
)


router = APIRouter(prefix="/teacher-profiles", tags=["教师档案"])


def _normalize(text: Optional[str]) -> str:
    return (text or "").strip()


@router.get("/departments", response_model=List[str])
def list_departments(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """返回已录入的工作部门列表，供筛选下拉使用。"""
    rows = (
        db.query(TeacherProfile.department)
        .filter(TeacherProfile.department.isnot(None))
        .distinct()
        .all()
    )
    return sorted({_normalize(department) for (department,) in rows if _normalize(department)})


@router.get("", response_model=List[TeacherProfileOut])
def list_teacher_profiles(
    keyword: Optional[str] = Query(None, description="按姓名/工作部门/联系方式/研究方向搜索"),
    department: Optional[str] = Query(None),
    gender: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(TeacherProfile)
    if keyword:
        query = query.filter(
            or_(
                TeacherProfile.name.contains(keyword),
                TeacherProfile.department.contains(keyword),
                TeacherProfile.contact.contains(keyword),
                TeacherProfile.research_area.contains(keyword),
            )
        )
    if department:
        query = query.filter(TeacherProfile.department == department)
    if gender:
        query = query.filter(TeacherProfile.gender == gender)

    return query.order_by(TeacherProfile.created_at.desc(), TeacherProfile.id.desc()).all()


@router.post("", response_model=TeacherProfileOut, status_code=201)
def create_teacher_profile(
    payload: TeacherProfileCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    name = _normalize(payload.name)
    if not name:
        raise HTTPException(status_code=400, detail="教师姓名不能为空")

    profile = TeacherProfile(
        name=name,
        gender=payload.gender or None,
        department=_normalize(payload.department) or None,
        contact=_normalize(payload.contact) or None,
        research_area=_normalize(payload.research_area) or None,
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


@router.put("/{profile_id}", response_model=TeacherProfileOut)
def update_teacher_profile(
    profile_id: int,
    payload: TeacherProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    profile = db.query(TeacherProfile).filter(TeacherProfile.id == profile_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="教师档案不存在")

    data = payload.model_dump(exclude_unset=True)
    if "name" in data:
        name = _normalize(data.pop("name"))
        if not name:
            raise HTTPException(status_code=400, detail="教师姓名不能为空")
        profile.name = name
    if "gender" in data:
        profile.gender = data.pop("gender") or None
    for field in ("department", "contact", "research_area"):
        if field in data:
            setattr(profile, field, _normalize(data.pop(field)) or None)

    db.commit()
    db.refresh(profile)
    return profile


@router.delete("/{profile_id}", status_code=204)
def delete_teacher_profile(
    profile_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    profile = db.query(TeacherProfile).filter(TeacherProfile.id == profile_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="教师档案不存在")
    db.delete(profile)
    db.commit()
    return None

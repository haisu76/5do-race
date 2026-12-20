"""Project (past project library with iteration) routes."""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.models.project import Project, ProjectCompetition
from app.models.competition import Competition
from app.schemas.project import (
    ProjectCompetitionCreate,
    ProjectCompetitionOut,
    ProjectCreate,
    ProjectDetail,
    ProjectOut,
    ProjectUpdate,
)


router = APIRouter(prefix="/projects", tags=["建设项目"])


@router.get("", response_model=List[ProjectOut])
def list_projects(
    keyword: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    query = db.query(Project)
    if keyword:
        query = query.filter(
            (Project.title.contains(keyword)) | (Project.summary.contains(keyword))
        )
    if category:
        query = query.filter(Project.category == category)
    if status_filter:
        query = query.filter(Project.status == status_filter)
    return query.order_by(Project.updated_at.desc()).all()


@router.post("", response_model=ProjectOut, status_code=201)
def create_project(
    payload: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = Project(
        title=payload.title,
        summary=payload.summary,
        description=payload.description,
        category=payload.category,
        tags=payload.tags,
        status=payload.status,
        source=payload.source,
        created_by=current_user.id,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.get("/{project_id}", response_model=ProjectDetail)
def get_project(
    project_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    out = ProjectDetail.model_validate(project)
    out.project_competitions = []
    for pc in project.project_competitions:
        comp = db.query(Competition).filter(Competition.id == pc.competition_id).first()
        item = ProjectCompetitionOut.model_validate(pc)
        item.competition_title = comp.title if comp else None
        item.competition_start_date = comp.preliminary_date if comp else None
        out.project_competitions.append(item)
    out.project_competitions.sort(key=lambda x: x.created_at, reverse=True)
    return out


@router.put("/{project_id}", response_model=ProjectOut)
def update_project(
    project_id: int,
    payload: ProjectUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")
    if project.created_by != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="无权修改此项目")
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(project, k, v)
    db.commit()
    db.refresh(project)
    return project


@router.delete("/{project_id}", status_code=204)
def delete_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")
    if project.created_by != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="无权删除此项目")
    db.delete(project)
    db.commit()
    return None


@router.post("/{project_id}/competitions", response_model=ProjectCompetitionOut, status_code=201)
def link_competition_to_project(
    project_id: int,
    payload: ProjectCompetitionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Associate a project with a competition - for iteration tracking."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")
    if not db.query(Competition).filter(Competition.id == payload.competition_id).first():
        raise HTTPException(status_code=404, detail="比赛不存在")
    if project.created_by != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="无权修改此项目")
    record = ProjectCompetition(
        project_id=project_id,
        competition_id=payload.competition_id,
        participation_type=payload.participation_type,
        evolution_notes=payload.evolution_notes,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    comp = db.query(Competition).filter(Competition.id == record.competition_id).first()
    out = ProjectCompetitionOut.model_validate(record)
    out.competition_title = comp.title if comp else None
    out.competition_start_date = comp.start_date if comp else None
    return out


@router.delete("/{project_id}/competitions/{link_id}", status_code=204)
def unlink_competition(
    project_id: int,
    link_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")
    if project.created_by != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="无权修改此项目")
    record = db.query(ProjectCompetition).filter(
        ProjectCompetition.id == link_id,
        ProjectCompetition.project_id == project_id,
    ).first()
    if not record:
        raise HTTPException(status_code=404, detail="关联记录不存在")
    db.delete(record)
    db.commit()
    return None

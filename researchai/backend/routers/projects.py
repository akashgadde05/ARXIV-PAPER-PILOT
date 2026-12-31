from fastapi import APIRouter, Depends, HTTPException, Header
from sqlalchemy.orm import Session
from typing import List, Optional
from database import get_db
from models.entities import Project
from schemas.research import ProjectCreate, ProjectResponse, ProjectStatus

router = APIRouter()

@router.post("/", response_model=ProjectResponse)
def create_project(
    data: ProjectCreate,
    x_user_id: str = Header(default="anonymous"),
    db: Session = Depends(get_db)
):
    project = Project(
        user_id=x_user_id,
        title=data.title,
        research_question=data.research_question,
        domain=data.domain or "Artificial Intelligence",
        status=ProjectStatus.CREATED.value
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project

@router.get("/", response_model=List[ProjectResponse])
def list_projects(
    x_user_id: str = Header(default="anonymous"),
    db: Session = Depends(get_db)
):
    return db.query(Project).filter(Project.user_id == x_user_id).order_by(Project.created_at.desc()).all()

@router.get("/{project_id}")
def get_project(
    project_id: str,
    x_user_id: str = Header(default="anonymous"),
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
        
    return {
        "id": project.id,
        "user_id": project.user_id,
        "title": project.title,
        "research_question": project.research_question,
        "domain": project.domain,
        "status": project.status,
        "plan": project.plan,
        "quality_score": project.quality_score,
        "created_at": project.created_at,
        "updated_at": project.updated_at,
        "papers_count": len(project.papers),
        "evidence_count": len(project.evidence),
        "gaps_count": len(project.gaps),
        "hypotheses_count": len(project.hypotheses),
        "experiments_count": len(project.experiments),
    }

@router.patch("/{project_id}/status")
def update_project_status(
    project_id: str,
    status: ProjectStatus,
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
        
    project.status = status.value
    db.commit()
    db.refresh(project)
    return {"id": project.id, "status": project.status}

@router.delete("/{project_id}")
def delete_project(
    project_id: str,
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
        
    db.delete(project)
    db.commit()
    return {"message": "Project deleted successfully"}

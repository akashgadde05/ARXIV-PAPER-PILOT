from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import Optional, Dict, Any

from database import get_db
from models.entities import Project, Paper, Evidence, ResearchGap, Hypothesis, Experiment, AgentRun
from schemas.research import ProjectStatus
from agents.orchestrator import AutonomousResearchOrchestrator, ResearchState

router = APIRouter()
orchestrator = AutonomousResearchOrchestrator()

# In-memory active states cache for live frontend tracing
active_project_states: Dict[str, Dict[str, Any]] = {}

class RunCycleRequest(BaseModel):
    project_id: str

class ApprovalRequest(BaseModel):
    project_id: str
    decision: str  # "APPROVE" or "REJECT"
    comments: Optional[str] = None

async def _run_autonomous_loop(project_id: str, db_factory):
    db: Session = db_factory()
    try:
        project = db.query(Project).filter(Project.id == project_id).first()
        if not project:
            return

        initial_state: ResearchState = {
            "project_id": project.id,
            "research_question": project.research_question,
            "domain": project.domain,
            "status": project.status,
            "plan": project.plan,
            "papers": [],
            "evidence": [],
            "gaps": [],
            "hypotheses": [],
            "approved_hypothesis": None,
            "experiment_spec": None,
            "experiment_result": None,
            "verification_report": None,
            "iteration_count": 0,
            "requires_human_approval": False,
            "error": None
        }

        active_project_states[project_id] = initial_state
        final_state = await orchestrator.execute_cycle(initial_state)
        active_project_states[project_id] = final_state

        # Persist results into database
        project.status = final_state.get("status", ProjectStatus.AWAITING_APPROVAL.value)
        if final_state.get("plan"):
            project.plan = final_state["plan"]
        if final_state.get("verification_report"):
            project.quality_score = final_state["verification_report"].get("quality_score")

        # Persist discovered papers
        for p in final_state.get("papers", []):
            if not db.query(Paper).filter(Paper.id == p["id"], Paper.project_id == project.id).first():
                db.add(Paper(
                    id=p["id"],
                    project_id=project.id,
                    title=p["title"],
                    authors=p["authors"],
                    abstract=p["abstract"],
                    year=p["year"],
                    doi=p.get("doi"),
                    url=p["url"],
                    venue=p.get("venue"),
                    citation_count=p.get("citation_count", 0),
                    source=p.get("source", "arxiv")
                ))

        # Persist gaps
        for g in final_state.get("gaps", []):
            db.add(ResearchGap(
                project_id=project.id,
                category=g.get("category", "General"),
                description=g.get("description", ""),
                supporting_paper_ids=g.get("supporting_paper_ids", []),
                supporting_evidence=g.get("supporting_evidence", []),
                why_unresolved=g.get("why_unresolved"),
                potential_contribution=g.get("potential_contribution"),
                novelty_score=g.get("novelty_score", 0.8),
                confidence=g.get("confidence", 0.8)
            ))

        # Persist hypotheses
        for h in final_state.get("hypotheses", []):
            db.add(Hypothesis(
                project_id=project.id,
                statement=h.get("statement", ""),
                motivation=h.get("motivation", ""),
                expected_outcome=h.get("expected_outcome", ""),
                null_hypothesis=h.get("null_hypothesis", ""),
                independent_variables=h.get("independent_variables", []),
                dependent_variables=h.get("dependent_variables", []),
                control_variables=h.get("control_variables", []),
                required_dataset=h.get("required_dataset"),
                required_baselines=h.get("required_baselines", []),
                evaluation_metrics=h.get("evaluation_metrics", []),
                confidence=h.get("novelty", 0.85),
                status="APPROVED" if final_state.get("approved_hypothesis", {}).get("statement") == h.get("statement") else "PROPOSED"
            ))

        # Record Agent Run
        db.add(AgentRun(
            project_id=project.id,
            agent_name="AutonomousResearchOrchestrator",
            status="SUCCESS",
            input_data={"research_question": project.research_question},
            output_data={"status": project.status, "quality_score": project.quality_score}
        ))

        db.commit()
    except Exception as e:
        db.rollback()
        if project_id in active_project_states:
            active_project_states[project_id]["error"] = str(e)
            active_project_states[project_id]["status"] = ProjectStatus.FAILED.value
    finally:
        db.close()


@router.post("/run-cycle")
async def run_autonomous_cycle(
    data: RunCycleRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Triggers an asynchronous autonomous research cycle loop."""
    project = db.query(Project).filter(Project.id == data.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    from database import SessionLocal
    background_tasks.add_task(_run_autonomous_loop, data.project_id, SessionLocal)
    return {"message": "Autonomous research loop started in background", "project_id": data.project_id}


@router.get("/trace/{project_id}")
def get_agent_trace(
    project_id: str,
    db: Session = Depends(get_db)
):
    """Fetches real-time agent execution trace and research state for UI."""
    live_state = active_project_states.get(project_id)
    if live_state:
        return {"live": True, "state": live_state}

    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    return {
        "live": False,
        "state": {
            "project_id": project.id,
            "research_question": project.research_question,
            "domain": project.domain,
            "status": project.status,
            "plan": project.plan,
            "quality_score": project.quality_score,
            "papers_count": len(project.papers),
            "evidence_count": len(project.evidence),
            "gaps_count": len(project.gaps),
            "hypotheses_count": len(project.hypotheses),
            "experiments_count": len(project.experiments),
        }
    }


@router.post("/approve")
def submit_human_approval(
    data: ApprovalRequest,
    db: Session = Depends(get_db)
):
    """Human-in-the-loop approval gate for experiment execution and hypothesis publication."""
    project = db.query(Project).filter(Project.id == data.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if data.decision == "APPROVE":
        project.status = ProjectStatus.EXECUTING.value
    else:
        project.status = ProjectStatus.PAUSED.value

    db.commit()
    return {"project_id": project.id, "decision": data.decision, "new_status": project.status}

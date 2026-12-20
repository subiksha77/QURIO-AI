from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models
from ..database import get_db
from ..dependencies import current_user
from ..schemas import PlanCreate, TaskCreate, TaskUpdate
from ..services import award_daily_challenge_xp, award_xp, touch_activity

router = APIRouter(tags=["planner"])


def public_task(task: models.Task) -> dict:
    return {
        "id": task.id,
        "title": task.title,
        "description": task.description,
        "due_date": task.due_date.isoformat() if task.due_date else None,
        "priority": task.priority,
        "completed": task.completed,
        "status": task.status,
    }


@router.get("/api/planner")
def list_plans(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    plans = db.scalars(select(models.StudyPlan).where(models.StudyPlan.user_id == user.id)).all()
    return {"plans": [{"id": plan.id, "title": plan.title, "description": plan.description, "created_at": plan.created_at.isoformat()} for plan in plans]}


@router.post("/api/planner", status_code=201)
def create_plan(payload: PlanCreate, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    plan = models.StudyPlan(user_id=user.id, title=payload.title.strip(), description=payload.description.strip())
    db.add(plan)
    db.commit()
    db.refresh(plan)
    return {"id": plan.id, "title": plan.title, "description": plan.description, "created_at": plan.created_at.isoformat()}


@router.put("/api/planner/{plan_id}")
def update_plan(plan_id: str, payload: PlanCreate, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    plan = db.scalar(select(models.StudyPlan).where(models.StudyPlan.id == plan_id, models.StudyPlan.user_id == user.id))
    if not plan:
        raise HTTPException(status_code=404, detail="Study plan not found.")
    plan.title = payload.title.strip()
    plan.description = payload.description.strip()
    db.commit()
    return {"id": plan.id, "title": plan.title, "description": plan.description, "created_at": plan.created_at.isoformat()}


@router.delete("/api/planner/{plan_id}")
def delete_plan(plan_id: str, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    plan = db.scalar(select(models.StudyPlan).where(models.StudyPlan.id == plan_id, models.StudyPlan.user_id == user.id))
    if not plan:
        raise HTTPException(status_code=404, detail="Study plan not found.")
    db.delete(plan)
    db.commit()
    return {"message": "Study plan deleted"}


@router.get("/api/planner/tasks")
def list_tasks(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    tasks = db.scalars(select(models.Task).where(
        models.Task.user_id == user.id
    ).order_by(models.Task.due_date.is_(None), models.Task.due_date)).all()
    return {"tasks": [public_task(task) for task in tasks]}


@router.post("/api/planner/tasks", status_code=201)
def create_task(payload: TaskCreate, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    task = models.Task(
        user_id=user.id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        due_date=payload.due_date,
        priority=payload.priority,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return public_task(task)


@router.put("/api/planner/tasks/{task_id}")
def update_task(
    task_id: str,
    payload: TaskUpdate,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    task = db.scalar(select(models.Task).where(models.Task.id == task_id, models.Task.user_id == user.id))
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    previous_completed = task.completed
    for field in payload.model_fields_set:
        value = getattr(payload, field)
        if value is None:
            continue
        if field == "title":
            value = value.strip()
        setattr(task, field, value)
    if "completed" in payload.model_fields_set or "status" in payload.model_fields_set:
        task.completed = payload.completed if "completed" in payload.model_fields_set else payload.status == "completed"
        task.status = "completed" if task.completed else "pending"
    if task.completed and not previous_completed:
        task.completed_at = models.utcnow()
        touch_activity(db, user.id, tasks_completed=1)
        award_xp(db, user.id, f"task-completed:{task.id}", "task_completed", 10)
        award_daily_challenge_xp(db, user.id)
    elif not task.completed and previous_completed:
        task.completed_at = None
    db.commit()
    db.refresh(task)
    return public_task(task)


@router.delete("/api/planner/tasks/{task_id}")
def delete_task(task_id: str, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    task = db.scalar(select(models.Task).where(models.Task.id == task_id, models.Task.user_id == user.id))
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    db.delete(task)
    db.commit()
    return {"message": "Task deleted"}

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import record_event
from app.database import get_db
from app.dependencies import Actor, get_actor
from app.models import Employee
from app.policies import require
from app.schemas import EmployeeCreate, EmployeeOut, EmployeeUpdate, LifecycleLeave, LifecycleMove
from app.services.lifecycle import move_employee, offboard_employee, onboard_employee

router = APIRouter(prefix="/employees", tags=["employees"])


@router.get("", response_model=list[EmployeeOut])
def list_employees(db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    require(actor, "employee:read")
    return db.scalars(select(Employee).order_by(Employee.full_name)).all()


@router.get("/{employee_id}", response_model=EmployeeOut)
def get_employee(employee_id: int, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    require(actor, "employee:read")
    employee = db.get(Employee, employee_id)
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")
    return employee


@router.post("", response_model=EmployeeOut, status_code=status.HTTP_201_CREATED)
def create_employee(payload: EmployeeCreate, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    require(actor, "*")
    existing = db.scalar(select(Employee).where((Employee.email == payload.email) | (Employee.employee_number == payload.employee_number)))
    if existing:
        raise HTTPException(status_code=409, detail="Employee email or employee number already exists")
    employee = Employee(**payload.model_dump())
    db.add(employee)
    db.flush()
    record_event(db, actor=actor.identity, action="employee.created", entity_type="employee", entity_id=employee.id, details=payload.model_dump())
    db.commit()
    db.refresh(employee)
    return employee


@router.patch("/{employee_id}", response_model=EmployeeOut)
def update_employee(employee_id: int, payload: EmployeeUpdate, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    require(actor, "*")
    employee = db.get(Employee, employee_id)
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(employee, field, value)
    record_event(db, actor=actor.identity, action="employee.updated", entity_type="employee", entity_id=employee.id, details=changes)
    db.commit()
    db.refresh(employee)
    return employee


@router.post("/{employee_id}/join", response_model=EmployeeOut)
def join_employee(employee_id: int, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    require(actor, "*")
    employee = db.get(Employee, employee_id)
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")
    return onboard_employee(db, employee, actor.identity)


@router.post("/{employee_id}/move", response_model=EmployeeOut)
def employee_move(employee_id: int, payload: LifecycleMove, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    require(actor, "*")
    employee = db.get(Employee, employee_id)
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")
    return move_employee(db, employee, actor=actor.identity, **payload.model_dump())


@router.post("/{employee_id}/leave", response_model=EmployeeOut)
def employee_leave(employee_id: int, payload: LifecycleLeave, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    require(actor, "*")
    employee = db.get(Employee, employee_id)
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")
    return offboard_employee(db, employee, actor=actor.identity, **payload.model_dump())

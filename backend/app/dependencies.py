from fastapi import Depends, Request
from sqlalchemy.orm import Session

from .database import get_db
from .models import User
from .security import require_user


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    return require_user(request, db)

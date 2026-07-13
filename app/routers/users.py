from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.order import OrderOut
from app.schemas.user import UserOut
from app.services.user_service import UserService

router = APIRouter(prefix="/api/v1/users", tags=["Users"])


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.get("/me/orders", response_model=List[OrderOut])
def get_my_orders(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return UserService(db).get_orders_for_user(current_user)

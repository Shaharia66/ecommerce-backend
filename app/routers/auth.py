from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.user import UserCreate, UserOut, UserLogin, Token
from app.services.user_service import UserService

router = APIRouter(prefix="/api/v1/auth", tags=["Auth"])


@router.post("/register", response_model=UserOut, status_code=201)
def register(payload: UserCreate, db: Session = Depends(get_db)):
    return UserService(db).register(payload)


@router.post("/login", response_model=Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """
    Uses OAuth2PasswordRequestForm (username + password fields) so this
    endpoint works directly with Swagger UI's 'Authorize' button and
    standard OAuth2 client libraries. 'username' should be the user's email.
    """
    login_payload = UserLogin(email=form_data.username, password=form_data.password)
    token = UserService(db).authenticate(login_payload)
    return Token(access_token=token)

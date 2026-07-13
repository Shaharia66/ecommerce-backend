from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.security import hash_password, verify_password, create_access_token
from app.models.user import User
from app.schemas.user import UserCreate, UserLogin


class UserService:
    """
    Encapsulates all user-related business rules (2.2.1 OOP requirement).
    Routers stay thin and only translate HTTP <-> service calls.
    """

    def __init__(self, db: Session):
        self.db = db

    def register(self, payload: UserCreate) -> User:
        existing = self.db.query(User).filter(User.email == payload.email).first()
        if existing:
            raise ConflictError("Email already registered")

        user = User(
            name=payload.name,
            email=payload.email,
            hashed_password=hash_password(payload.password),
        )
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user

    def authenticate(self, payload: UserLogin) -> str:
        user = self.db.query(User).filter(User.email == payload.email).first()
        if not user or not verify_password(payload.password, user.hashed_password):
            raise UnauthorizedError("Incorrect email or password")
        return create_access_token(subject=user.email)

    def get_orders_for_user(self, user: User):
        return user.orders

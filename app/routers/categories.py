from typing import List, Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_current_admin
from app.database import get_db
from app.models.category import Category
from app.schemas.category import CategoryCreate, CategoryOut, CategoryTreeNode
from app.schemas.product import ProductOut
from app.services.category_service import CategoryService

router = APIRouter(prefix="/api/v1/categories", tags=["Categories"])


@router.post("", response_model=CategoryOut, status_code=201, dependencies=[Depends(get_current_admin)])
def create_category(payload: CategoryCreate, db: Session = Depends(get_db)):
    category = Category(name=payload.name, parent_id=payload.parent_id)
    db.add(category)
    db.commit()
    db.refresh(category)
    CategoryService(db).invalidate_cache()
    return category


@router.get("", response_model=List[CategoryOut])
def list_categories(db: Session = Depends(get_db)):
    return db.query(Category).all()


@router.get("/{category_id}/tree", response_model=CategoryTreeNode)
def get_category_tree(category_id: int, db: Session = Depends(get_db)):
    """Returns the full subtree rooted at category_id, built via DFS over the
    (Redis-cached) category adjacency map."""
    return CategoryService(db).get_subtree(category_id)


@router.get("/{category_id}/recommendations", response_model=List[ProductOut])
def get_recommendations(category_id: int, exclude_product_id: Optional[int] = None,
                         limit: int = 10, db: Session = Depends(get_db)):
    """Related-product recommendations: DFS over the category subtree,
    then a single query for active products across all descendant categories."""
    return CategoryService(db).recommend_products(category_id, exclude_product_id, limit)

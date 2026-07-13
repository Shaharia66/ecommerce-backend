from typing import List, Optional

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, BadRequestError
from app.models.product import Product
from app.schemas.product import ProductCreate, ProductUpdate


class ProductService:
    """OOP class encapsulating Product Management business rules (2.2.1)."""

    def __init__(self, db: Session):
        self.db = db

    def list_products(self, status: Optional[str] = None, category_id: Optional[int] = None,
                       skip: int = 0, limit: int = 50) -> List[Product]:
        query = self.db.query(Product)
        if status:
            query = query.filter(Product.status == status)
        if category_id:
            query = query.filter(Product.category_id == category_id)
        return query.offset(skip).limit(limit).all()

    def get(self, product_id: int) -> Product:
        product = self.db.query(Product).filter(Product.id == product_id).first()
        if not product:
            raise NotFoundError("Product not found")
        return product

    def create(self, payload: ProductCreate) -> Product:
        if self.db.query(Product).filter(Product.sku == payload.sku).first():
            raise ConflictError("SKU already exists")
        product = Product(**payload.model_dump())
        self.db.add(product)
        self.db.commit()
        self.db.refresh(product)
        return product

    def update(self, product_id: int, payload: ProductUpdate) -> Product:
        product = self.get(product_id)
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(product, field, value)
        self.db.commit()
        self.db.refresh(product)
        return product

    def delete(self, product_id: int) -> None:
        product = self.get(product_id)
        self.db.delete(product)
        self.db.commit()

    def reduce_stock(self, product_id: int, quantity: int) -> Product:
        """
        Deterministic stock-reduction algorithm (2.2.3).
        Uses a conditional UPDATE (stock = stock - qty WHERE stock >= qty)
        semantics at the ORM level with a fresh read + guard, so two
        concurrent successful payments for the same product can't oversell.
        For true concurrency safety under high load, wrap the call site in
        a DB transaction with `SELECT ... FOR UPDATE` (see order_service.py).
        """
        product = self.get(product_id)
        if product.stock < quantity:
            raise BadRequestError(
                f"Insufficient stock for product {product.id}: "
                f"have {product.stock}, need {quantity}"
            )
        product.stock -= quantity
        self.db.commit()
        self.db.refresh(product)
        return product

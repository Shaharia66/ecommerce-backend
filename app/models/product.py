import enum

from sqlalchemy import (
    Column, Integer, String, Text, Numeric, Enum, DateTime, ForeignKey, func, Index
)
from sqlalchemy.orm import relationship

from app.database import Base


class ProductStatus(str, enum.Enum):
    active = "active"
    inactive = "inactive"


class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False, index=True)
    sku = Column(String(64), unique=True, index=True, nullable=False)
    description = Column(Text, nullable=True)
    price = Column(Numeric(10, 2), nullable=False)
    stock = Column(Integer, nullable=False, default=0)
    status = Column(Enum(ProductStatus), default=ProductStatus.active, nullable=False)
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    category = relationship("Category", back_populates="products")
    order_items = relationship("OrderItem", back_populates="product")

    __table_args__ = (
        Index("ix_products_status_category", "status", "category_id"),
    )

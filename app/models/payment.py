import enum

from sqlalchemy import (
    Column, Integer, String, Enum, DateTime, ForeignKey, func, JSON, Index
)
from sqlalchemy.orm import relationship

from app.database import Base


class PaymentProvider(str, enum.Enum):
    stripe = "stripe"
    bkash = "bkash"


class PaymentStatus(str, enum.Enum):
    pending = "pending"
    success = "success"
    failed = "failed"


class Payment(Base):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False, index=True)
    provider = Column(Enum(PaymentProvider), nullable=False)
    transaction_id = Column(String(191), unique=True, index=True, nullable=False)
    status = Column(Enum(PaymentStatus), default=PaymentStatus.pending, nullable=False, index=True)
    raw_response = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    order = relationship("Order", back_populates="payments")

    __table_args__ = (Index("ix_payments_provider_status", "provider", "status"),)

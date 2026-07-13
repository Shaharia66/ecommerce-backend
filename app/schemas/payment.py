from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, ConfigDict

from app.models.payment import PaymentProvider, PaymentStatus


class CheckoutRequest(BaseModel):
    order_id: int
    provider: PaymentProvider


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int
    provider: PaymentProvider
    transaction_id: str
    status: PaymentStatus
    created_at: datetime


class CheckoutResponse(BaseModel):
    payment: PaymentOut
    # Provider-specific data the frontend needs to continue the flow, e.g.
    # Stripe's client_secret or bKash's bkashURL redirect link.
    provider_payload: Optional[Any] = None


class BkashExecuteRequest(BaseModel):
    payment_id: str  # bKash's paymentID returned at checkout-create time

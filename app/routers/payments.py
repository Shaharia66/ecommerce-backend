from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.payment import CheckoutRequest, CheckoutResponse, PaymentOut
from app.services.order_service import OrderService
from app.services.payment.payment_service import PaymentService

router = APIRouter(prefix="/api/v1/payments", tags=["Payments"])


@router.post("/checkout", response_model=CheckoutResponse, status_code=201)
def checkout(payload: CheckoutRequest, current_user: User = Depends(get_current_user),
             db: Session = Depends(get_db)):
    """
    Step 2-3 of the order flow: user picks a provider, we hand off to that
    provider's strategy implementation to initiate payment. Works
    identically for 'stripe' or 'bkash' -- the router/service never branch
    on provider name.
    """
    order = OrderService(db).get_order(payload.order_id, current_user)
    payment, provider_payload = PaymentService(db).checkout(order, payload.provider.value)
    return CheckoutResponse(payment=payment, provider_payload=provider_payload)


@router.post("/{payment_id}/verify", response_model=PaymentOut)
def verify_payment(payment_id: int, current_user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    """
    Client-driven verification (e.g. after redirect back from bKash, or after
    confirming a Stripe PaymentIntent client-side). Complements webhooks so
    the order can be updated even if a webhook is delayed or missed.
    """
    return PaymentService(db).verify_payment(payment_id)

import logging

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.payment.payment_service import PaymentService

logger = logging.getLogger("webhooks")

router = APIRouter(prefix="/api/v1/webhooks", tags=["Webhooks"])


@router.post("/stripe")
async def stripe_webhook(request: Request, db: Session = Depends(get_db)):
    payload = await request.body()
    headers = {k.lower(): v for k, v in request.headers.items()}
    payment = PaymentService(db).handle_webhook("stripe", payload, headers)
    logger.info("Stripe webhook processed for payment %s -> %s", payment.id, payment.status)
    return {"received": True}


@router.post("/bkash")
async def bkash_webhook(request: Request, db: Session = Depends(get_db)):
    """
    bKash's Tokenized Checkout typically redirects the *browser* to
    callbackURL with paymentID + status query params rather than firing a
    pure server-to-server webhook. We accept either a JSON body or query
    params here and re-verify authoritatively against the bKash API inside
    BkashProvider.parse_webhook before trusting anything.
    """
    body = await request.body()
    if not body:
        # Fallback: some integrations only send query params on redirect.
        import json
        body = json.dumps(dict(request.query_params)).encode()

    headers = {k.lower(): v for k, v in request.headers.items()}
    payment = PaymentService(db).handle_webhook("bkash", body, headers)
    logger.info("bKash webhook processed for payment %s -> %s", payment.id, payment.status)
    return {"received": True}

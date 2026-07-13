from typing import Any, Dict, Tuple

from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, NotFoundError
from app.models.order import Order, OrderStatus
from app.models.payment import Payment, PaymentProvider, PaymentStatus
from app.services.order_service import OrderService
from app.services.payment.base import PaymentProviderStrategy
from app.services.payment.bkash_provider import BkashProvider
from app.services.payment.stripe_provider import StripeProvider


class PaymentService:
    """
    Orchestrates the Payment System (2.1.4) using the Strategy pattern
    (2.2.4): STRATEGIES maps a provider name to its implementation, and every
    method below delegates to `strategy.initiate/verify/parse_webhook`
    without any provider-specific branching in the order flow.

    To add a new provider (Nagad, SSLCommerz, ...):
      1. Create app/services/payment/nagad_provider.py implementing
         PaymentProviderStrategy.
      2. Add it to STRATEGIES below.
      3. Add "nagad" to PaymentProvider enum + DB migration.
    No other code changes needed.
    """

    STRATEGIES: Dict[str, PaymentProviderStrategy] = {
        "stripe": StripeProvider(),
        "bkash": BkashProvider(),
    }

    def __init__(self, db: Session):
        self.db = db
        self.order_service = OrderService(db)

    def _get_strategy(self, provider: str) -> PaymentProviderStrategy:
        strategy = self.STRATEGIES.get(provider)
        if not strategy:
            raise BadRequestError(f"Unsupported payment provider: {provider}")
        return strategy

    def checkout(self, order: Order, provider: str) -> Tuple[Payment, Dict[str, Any]]:
        if order.status != OrderStatus.pending:
            raise BadRequestError(f"Order is not payable in status '{order.status.value}'")

        strategy = self._get_strategy(provider)
        transaction_id, provider_payload = strategy.initiate(order, float(order.total_amount))

        payment = Payment(
            order_id=order.id,
            provider=PaymentProvider(provider),
            transaction_id=transaction_id,
            status=PaymentStatus.pending,
            raw_response=provider_payload,
        )
        self.db.add(payment)
        self.db.commit()
        self.db.refresh(payment)
        return payment, provider_payload

    def verify_payment(self, payment_id: int) -> Payment:
        payment = self.db.query(Payment).filter(Payment.id == payment_id).first()
        if not payment:
            raise NotFoundError("Payment not found")

        strategy = self._get_strategy(payment.provider.value)
        status, raw_response = strategy.verify(payment.transaction_id)
        self._apply_status(payment, status, raw_response)
        return payment

    def handle_webhook(self, provider: str, payload: bytes, headers: Dict[str, str]) -> Payment:
        strategy = self._get_strategy(provider)
        transaction_id, status, raw_response = strategy.parse_webhook(payload, headers)

        payment = self.db.query(Payment).filter(Payment.transaction_id == transaction_id).first()
        if not payment:
            raise NotFoundError(f"No payment found for transaction {transaction_id}")

        self._apply_status(payment, status, raw_response)
        return payment

    def _apply_status(self, payment: Payment, status: str, raw_response: Dict[str, Any]) -> None:
        payment.status = PaymentStatus(status)
        payment.raw_response = raw_response
        self.db.commit()
        self.db.refresh(payment)

        order = self.db.query(Order).filter(Order.id == payment.order_id).first()
        if status == "success":
            self.order_service.mark_paid_and_reduce_stock(order)
        elif status == "failed":
            self.order_service.mark_failed(order)

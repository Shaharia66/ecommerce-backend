from typing import Any, Dict, Tuple

import stripe

from app.config import settings
from app.core.exceptions import PaymentError
from app.services.payment.base import PaymentProviderStrategy

stripe.api_key = settings.STRIPE_SECRET_KEY


class StripeProvider(PaymentProviderStrategy):
    """
    Stripe implementation of the payment strategy.
    Uses PaymentIntents (https://docs.stripe.com/api/payment_intents), which
    is Stripe's recommended integration path for card + wallet payments.
    Works in test mode out of the box with a STRIPE_SECRET_KEY starting
    with sk_test_...; swap for an sk_live_... key to go live.
    """

    name = "stripe"

    def initiate(self, order, amount: float) -> Tuple[str, Dict[str, Any]]:
        try:
            intent = stripe.PaymentIntent.create(
                amount=int(round(amount * 100)),  # Stripe expects the smallest currency unit
                currency="usd",
                metadata={"order_id": str(order.id)},
                automatic_payment_methods={"enabled": True},
            )
        except stripe.error.StripeError as e:  # pragma: no cover - network dependent
            raise PaymentError(f"Stripe error: {e.user_message or str(e)}")

        return intent.id, {"client_secret": intent.client_secret, "publishable_key_hint":
                            "Use your STRIPE_PUBLISHABLE_KEY on the frontend with this client_secret"}

    def verify(self, transaction_id: str, extra: Dict[str, Any] = None) -> Tuple[str, Dict[str, Any]]:
        try:
            intent = stripe.PaymentIntent.retrieve(transaction_id)
        except stripe.error.StripeError as e:  # pragma: no cover
            raise PaymentError(f"Stripe error: {e.user_message or str(e)}")

        status_map = {
            "succeeded": "success",
            "processing": "pending",
            "requires_payment_method": "failed",
            "requires_confirmation": "pending",
            "requires_action": "pending",
            "canceled": "failed",
        }
        status = status_map.get(intent.status, "pending")
        return status, intent.to_dict()

    def parse_webhook(self, payload: bytes, headers: Dict[str, str]) -> Tuple[str, str, Dict[str, Any]]:
        sig_header = headers.get("stripe-signature", "")
        try:
            event = stripe.Webhook.construct_event(
                payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
            )
        except (ValueError, stripe.error.SignatureVerificationError) as e:
            raise PaymentError(f"Invalid Stripe webhook: {e}")

        data_object = event["data"]["object"]
        transaction_id = data_object["id"]

        event_status_map = {
            "payment_intent.succeeded": "success",
            "payment_intent.payment_failed": "failed",
            "payment_intent.processing": "pending",
        }
        status = event_status_map.get(event["type"], "pending")
        return transaction_id, status, event

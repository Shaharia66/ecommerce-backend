import time
from typing import Any, Dict, Optional, Tuple

import httpx

from app.config import settings
from app.core.exceptions import PaymentError
from app.services.payment.base import PaymentProviderStrategy


class BkashProvider(PaymentProviderStrategy):
    """
    bKash implementation of the payment strategy, following the Tokenized
    Checkout (URL-based) flow documented at https://developer.bka.sh/:
      1. grant token (app key/secret + username/password)
      2. create payment -> returns paymentID + bkashURL to redirect the user to
      3. user completes payment on bKash's hosted page
      4. execute payment (server-side, using paymentID) to finalize
      5. query payment to check/re-check status idempotently

    Credentials (BKASH_APP_KEY/SECRET/USERNAME/PASSWORD) must be supplied via
    .env; sandbox credentials are issued at https://developer.bka.sh/.
    This class targets the sandbox base URL by default -- swap
    BKASH_BASE_URL for the production endpoint to go live.
    """

    name = "bkash"

    def __init__(self):
        self._token: Optional[str] = None
        self._token_expires_at: float = 0

    def _client(self) -> httpx.Client:
        return httpx.Client(base_url=settings.BKASH_BASE_URL, timeout=15.0)

    def _get_token(self) -> str:
        if self._token and time.time() < self._token_expires_at:
            return self._token

        with self._client() as client:
            resp = client.post(
                "/tokenized/checkout/token/grant",
                headers={
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "username": settings.BKASH_USERNAME,
                    "password": settings.BKASH_PASSWORD,
                },
                json={
                    "app_key": settings.BKASH_APP_KEY,
                    "app_secret": settings.BKASH_APP_SECRET,
                },
            )
        data = resp.json()
        if "id_token" not in data:
            raise PaymentError(f"bKash token grant failed: {data}")

        self._token = data["id_token"]
        # bKash tokens are typically valid ~1 hour; refresh a bit early.
        self._token_expires_at = time.time() + int(data.get("expires_in", 3300)) - 60
        return self._token

    def _auth_headers(self) -> Dict[str, str]:
        return {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": self._get_token(),
            "X-App-Key": settings.BKASH_APP_KEY,
        }

    def initiate(self, order, amount: float) -> Tuple[str, Dict[str, Any]]:
        callback_url = f"{settings.BACKEND_PUBLIC_URL}/api/v1/webhooks/bkash"
        with self._client() as client:
            resp = client.post(
                "/tokenized/checkout/create",
                headers=self._auth_headers(),
                json={
                    "mode": "0011",
                    "payerReference": str(order.id),
                    "callbackURL": callback_url,
                    "amount": f"{amount:.2f}",
                    "currency": "BDT",
                    "intent": "sale",
                    "merchantInvoiceNumber": f"ORDER-{order.id}",
                },
            )
        data = resp.json()
        payment_id = data.get("paymentID")
        if not payment_id:
            raise PaymentError(f"bKash checkout create failed: {data}")

        return payment_id, {"bkashURL": data.get("bkashURL"), "paymentID": payment_id}

    def verify(self, transaction_id: str, extra: Dict[str, Any] = None) -> Tuple[str, Dict[str, Any]]:
        """
        For bKash, 'verify' after redirect means calling execute (first time)
        then query (subsequent idempotent re-checks). We try execute first;
        if bKash reports it's already completed, we fall back to query.
        """
        with self._client() as client:
            resp = client.post(
                "/tokenized/checkout/execute",
                headers=self._auth_headers(),
                json={"paymentID": transaction_id},
            )
        data = resp.json()

        if data.get("statusCode") == "2062":  # already executed -> query instead
            with self._client() as client:
                resp = client.post(
                    "/tokenized/checkout/payment/status",
                    headers=self._auth_headers(),
                    json={"paymentID": transaction_id},
                )
            data = resp.json()

        status_map = {
            "Completed": "success",
            "Initiated": "pending",
            "Cancelled": "failed",
            "Failed": "failed",
        }
        status = status_map.get(data.get("transactionStatus"), "pending")
        return status, data

    def parse_webhook(self, payload: bytes, headers: Dict[str, str]) -> Tuple[str, str, Dict[str, Any]]:
        """
        bKash's tokenized checkout does not sign webhooks the way Stripe
        does; the callbackURL simply receives paymentID + status as query
        params/body, and the server is expected to call execute/query itself
        to get an authoritative status rather than trusting the callback
        payload directly. This method re-verifies via the API before
        reporting a status back to the caller.
        """
        import json

        try:
            body = json.loads(payload or b"{}")
        except json.JSONDecodeError:
            body = {}

        payment_id = body.get("paymentID")
        if not payment_id:
            raise PaymentError("bKash callback missing paymentID")

        status, raw = self.verify(payment_id)
        return payment_id, status, raw

from abc import ABC, abstractmethod
from typing import Any, Dict, Tuple


class PaymentProviderStrategy(ABC):
    """
    Strategy pattern (2.2.4): every payment provider implements this same
    interface, so PaymentService and the order/checkout logic never need to
    know which provider is behind a given payment. Adding a new provider
    (e.g. Nagad, SSLCommerz) later just means adding one more class here and
    registering it in PaymentService.STRATEGIES -- no changes to order logic.
    """

    name: str

    @abstractmethod
    def initiate(self, order, amount: float) -> Tuple[str, Dict[str, Any]]:
        """
        Start a payment for the given order/amount.
        Returns (transaction_id, provider_payload) where provider_payload is
        whatever the frontend needs to continue (e.g. Stripe client_secret,
        bKash bkashURL).
        """
        raise NotImplementedError

    @abstractmethod
    def verify(self, transaction_id: str, extra: Dict[str, Any] = None) -> Tuple[str, Dict[str, Any]]:
        """
        Confirm/query a payment's current status with the provider.
        Returns (status, raw_response) where status is one of
        'pending' | 'success' | 'failed'.
        """
        raise NotImplementedError

    @abstractmethod
    def parse_webhook(self, payload: bytes, headers: Dict[str, str]) -> Tuple[str, str, Dict[str, Any]]:
        """
        Validate and parse an incoming webhook.
        Returns (transaction_id, status, raw_response).
        """
        raise NotImplementedError

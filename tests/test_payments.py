from app.services.payment.payment_service import PaymentService
from app.services.payment.base import PaymentProviderStrategy


class FakeSuccessProvider(PaymentProviderStrategy):
    name = "fake"

    def initiate(self, order, amount):
        return f"fake-txn-{order.id}", {"redirect_url": "https://fake-provider.test/pay"}

    def verify(self, transaction_id, extra=None):
        return "success", {"fake": True}

    def parse_webhook(self, payload, headers):
        return "fake-txn-1", "success", {"fake": True}


def _create_product(client, admin_headers, sku, price, stock):
    resp = client.post(
        "/api/v1/products",
        json={"name": "Widget", "sku": sku, "price": price, "stock": stock},
        headers=admin_headers,
    )
    return resp.json()


def _create_order(client, auth_headers, product_id, quantity=1):
    return client.post(
        "/api/v1/orders",
        json={"items": [{"product_id": product_id, "quantity": quantity}]},
        headers=auth_headers,
    ).json()


def test_checkout_uses_registered_strategy(client, admin_headers, auth_headers, monkeypatch):
    """Verifies the Strategy pattern: swapping in a fake provider requires
    zero changes to router/service code, only registering it here."""
    monkeypatch.setitem(PaymentService.STRATEGIES, "stripe", FakeSuccessProvider())

    product = _create_product(client, admin_headers, "PAY-SKU-1", "50.00", 5)
    order = _create_order(client, auth_headers, product["id"])

    resp = client.post(
        "/api/v1/payments/checkout",
        json={"order_id": order["id"], "provider": "stripe"},
        headers=auth_headers,
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["payment"]["status"] == "pending"
    assert body["provider_payload"]["redirect_url"] == "https://fake-provider.test/pay"


def test_verify_payment_marks_order_paid_and_reduces_stock(client, admin_headers, auth_headers, monkeypatch):
    monkeypatch.setitem(PaymentService.STRATEGIES, "stripe", FakeSuccessProvider())

    product = _create_product(client, admin_headers, "PAY-SKU-2", "50.00", 5)
    order = _create_order(client, auth_headers, product["id"], quantity=2)

    checkout_resp = client.post(
        "/api/v1/payments/checkout",
        json={"order_id": order["id"], "provider": "stripe"},
        headers=auth_headers,
    ).json()
    payment_id = checkout_resp["payment"]["id"]

    verify_resp = client.post(f"/api/v1/payments/{payment_id}/verify", headers=auth_headers)
    assert verify_resp.status_code == 200
    assert verify_resp.json()["status"] == "success"

    order_resp = client.get(f"/api/v1/orders/{order['id']}", headers=auth_headers)
    assert order_resp.json()["status"] == "paid"

    product_resp = client.get(f"/api/v1/products/{product['id']}")
    assert product_resp.json()["stock"] == 3  # 5 - 2

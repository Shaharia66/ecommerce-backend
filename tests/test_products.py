def _create_product(client, admin_headers, sku="SKU-001", stock=10):
    return client.post(
        "/api/v1/products",
        json={"name": "Test Widget", "sku": sku, "price": "19.99", "stock": stock},
        headers=admin_headers,
    )


def test_admin_can_create_product(client, admin_headers):
    resp = _create_product(client, admin_headers)
    assert resp.status_code == 201
    assert resp.json()["sku"] == "SKU-001"


def test_non_admin_cannot_create_product(client, auth_headers):
    resp = client.post(
        "/api/v1/products",
        json={"name": "Test Widget", "sku": "SKU-002", "price": "19.99", "stock": 10},
        headers=auth_headers,
    )
    assert resp.status_code == 403


def test_duplicate_sku_rejected(client, admin_headers):
    _create_product(client, admin_headers, sku="SKU-DUP")
    resp = _create_product(client, admin_headers, sku="SKU-DUP")
    assert resp.status_code == 409


def test_list_and_get_product(client, admin_headers):
    created = _create_product(client, admin_headers, sku="SKU-003").json()
    resp = client.get("/api/v1/products")
    assert resp.status_code == 200
    assert any(p["sku"] == "SKU-003" for p in resp.json())

    resp = client.get(f"/api/v1/products/{created['id']}")
    assert resp.status_code == 200
    assert resp.json()["id"] == created["id"]


def test_update_product_stock(client, admin_headers):
    created = _create_product(client, admin_headers, sku="SKU-004", stock=5).json()
    resp = client.patch(
        f"/api/v1/products/{created['id']}", json={"stock": 20}, headers=admin_headers
    )
    assert resp.status_code == 200
    assert resp.json()["stock"] == 20

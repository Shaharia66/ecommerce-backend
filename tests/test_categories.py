def test_category_tree_and_recommendations(client, admin_headers):
    electronics = client.post(
        "/api/v1/categories", json={"name": "Electronics"}, headers=admin_headers
    ).json()
    laptops = client.post(
        "/api/v1/categories",
        json={"name": "Laptops", "parent_id": electronics["id"]},
        headers=admin_headers,
    ).json()
    gaming = client.post(
        "/api/v1/categories",
        json={"name": "Gaming Laptops", "parent_id": laptops["id"]},
        headers=admin_headers,
    ).json()

    # Product filed directly under the leaf "Gaming Laptops" category
    client.post(
        "/api/v1/products",
        json={"name": "RTX Beast", "sku": "DFS-SKU-1", "price": "999.00",
              "stock": 3, "category_id": gaming["id"]},
        headers=admin_headers,
    )

    # DFS from the top-level "Electronics" category should still surface it,
    # because DFS walks Electronics -> Laptops -> Gaming Laptops.
    resp = client.get(f"/api/v1/categories/{electronics['id']}/recommendations")
    assert resp.status_code == 200
    skus = [p["sku"] for p in resp.json()]
    assert "DFS-SKU-1" in skus

    tree_resp = client.get(f"/api/v1/categories/{electronics['id']}/tree")
    assert tree_resp.status_code == 200
    tree = tree_resp.json()
    assert tree["name"] == "Electronics"
    assert tree["children"][0]["name"] == "Laptops"
    assert tree["children"][0]["children"][0]["name"] == "Gaming Laptops"

# Entity-Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ ORDERS : places
    ORDERS ||--o{ ORDER_ITEMS : contains
    ORDERS ||--o{ PAYMENTS : "paid via"
    PRODUCTS ||--o{ ORDER_ITEMS : "ordered as"
    CATEGORIES ||--o{ PRODUCTS : classifies
    CATEGORIES ||--o{ CATEGORIES : "parent of"

    USERS {
        int id PK
        string name
        string email UK
        string hashed_password
        enum role "admin|customer"
        datetime created_at
        datetime updated_at
    }

    CATEGORIES {
        int id PK
        string name
        int parent_id FK "self-reference, nullable"
        datetime created_at
    }

    PRODUCTS {
        int id PK
        string name
        string sku UK
        text description
        decimal price
        int stock
        enum status "active|inactive"
        int category_id FK
        datetime created_at
        datetime updated_at
    }

    ORDERS {
        int id PK
        int user_id FK
        decimal total_amount
        enum status "pending|paid|canceled"
        datetime created_at
        datetime updated_at
    }

    ORDER_ITEMS {
        int id PK
        int order_id FK
        int product_id FK
        int quantity
        decimal price "unit price at order time"
        decimal subtotal
    }

    PAYMENTS {
        int id PK
        int order_id FK
        enum provider "stripe|bkash"
        string transaction_id UK
        enum status "pending|success|failed"
        json raw_response
        datetime created_at
        datetime updated_at
    }
```

## Notes

- `order_items.price` freezes the unit price at order time, so later product
  price changes never retroactively alter historical order totals.
- `categories.parent_id` is a self-reference, forming the tree that
  `CategoryService` walks with DFS for recommendations (see architecture.md).
- `payments.transaction_id` is unique across both providers -- Stripe's
  `payment_intent_id` and bKash's `paymentID` occupy the same column, since
  each provider generates its own opaque, globally-unique identifier.
- Indexes: `users.email`, `products.sku`, `payments.transaction_id` are
  unique-indexed for fast, correctness-critical lookups; `orders.user_id`,
  `order_items.order_id/product_id`, `payments.order_id`, and
  `categories.parent_id` are indexed for the FK-join queries the API runs
  most often.

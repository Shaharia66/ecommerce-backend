# System Architecture

## 1. Overview

The backend is a FastAPI application organized in layers:

```
Router (HTTP)  -->  Service (business logic, OOP classes)  -->  Model (SQLAlchemy ORM)  -->  MySQL
                              |
                              +--> Redis (category tree cache)
                              +--> Payment Strategy (Stripe / bKash)
```

- **Routers** (`app/routers/`) only translate HTTP requests into service calls and
  service results into HTTP responses. No business logic lives here.
- **Services** (`app/services/`) contain all business rules as OOP classes:
  `UserService`, `ProductService`, `OrderService`, `CategoryService`,
  `PaymentService` (2.2.1 OOP requirement).
- **Models** (`app/models/`) are SQLAlchemy ORM classes mapped to MySQL tables,
  kept intentionally "thin" (data + relationships only).
- **Core** (`app/core/`) holds cross-cutting concerns: JWT/password security,
  Redis cache wrapper, custom HTTP exceptions, auth dependencies.

## 2. High-level component diagram

```mermaid
flowchart TB
    subgraph Client
        FE[Frontend / Postman]
    end

    subgraph API["FastAPI App"]
        AuthR[Auth Router]
        UserR[Users Router]
        ProdR[Products Router]
        CatR[Categories Router]
        OrderR[Orders Router]
        PayR[Payments Router]
        WebhookR[Webhooks Router]
    end

    subgraph Services
        US[UserService]
        PS[ProductService]
        CS[CategoryService]
        OS[OrderService]
        PayS[PaymentService]
    end

    subgraph Strategy["Payment Strategy Pattern"]
        Stripe[StripeProvider]
        Bkash[BkashProvider]
    end

    DB[(MySQL)]
    Cache[(Redis)]
    StripeAPI[[Stripe API]]
    BkashAPI[[bKash API]]

    FE --> AuthR & UserR & ProdR & CatR & OrderR & PayR
    StripeAPI -. webhook .-> WebhookR
    BkashAPI -. callback .-> WebhookR

    AuthR --> US
    UserR --> US
    ProdR --> PS
    CatR --> CS
    OrderR --> OS
    PayR --> PayS
    WebhookR --> PayS

    US --> DB
    PS --> DB
    OS --> DB
    OS --> PS
    CS --> DB
    CS <--> Cache
    PayS --> OS
    PayS --> Strategy
    Stripe --> StripeAPI
    Bkash --> BkashAPI
    PayS --> DB
```

## 3. Design pattern & algorithm notes (mapped to requirements)

| Requirement | Where implemented |
|---|---|
| 2.2.1 OOP classes | `UserService`, `ProductService`, `OrderService`, `PaymentService` in `app/services/` |
| 2.2.2 Relational tables + indexes | `app/models/*.py` -- indexed FKs (`user_id`, `product_id`, `order_id`, `category_id`, `parent_id`), unique indexes on `email`, `sku`, `transaction_id` |
| 2.2.3 Deterministic algorithms | `OrderService._calculate_subtotal/_calculate_total` (quantized Decimal math); `ProductService.reduce_stock` (guarded conditional decrement) |
| 2.2.4 Strategy pattern | `app/services/payment/base.py` (`PaymentProviderStrategy`), implemented by `StripeProvider` / `BkashProvider`, registered in `PaymentService.STRATEGIES` |
| 2.2.5 DFS + caching | `CategoryService.dfs_descendant_ids` (iterative DFS), `CategoryService.get_tree_map` (Redis-cached adjacency map, `Cache` wrapper in `app/core/cache.py`) |

## 4. Request flow: placing and paying for an order

1. `POST /api/v1/orders` -> `OrderService.create_order` validates stock,
   computes subtotals/total deterministically, persists `Order` + `OrderItem`s
   with status `pending`.
2. `POST /api/v1/payments/checkout` -> `PaymentService.checkout` picks the
   strategy for the chosen provider and calls `strategy.initiate(...)`,
   storing a `Payment` row with status `pending`.
3. The provider (Stripe or bKash) confirms payment out-of-band (client SDK
   for Stripe, redirect + callback for bKash).
4. Either the provider's webhook (`/api/v1/webhooks/{provider}`) or an
   explicit client call to `/api/v1/payments/{id}/verify` triggers
   `PaymentService._apply_status`, which updates the `Payment` row and calls
   `OrderService.mark_paid_and_reduce_stock` (idempotent) on success.
5. Stock is decremented via `ProductService.reduce_stock` at that point --
   never earlier -- so abandoned/failed checkouts don't lock up inventory.

## 5. Caching strategy

The category tree changes rarely but `recommend_products` (used on every
product detail page) needs it for DFS traversal on nearly every request.
`CategoryService` caches the whole adjacency map as one Redis key
(`category:tree`, 10 minute TTL) instead of caching per-node, so a single
`GET` replaces what would otherwise be a recursive N+1 query pattern. The
cache is invalidated on any category write (see `categories.py` router).

## 6. Scalability notes for adding new payment providers

Because of the Strategy pattern, adding e.g. Nagad or SSLCommerz support is:
1. Add `NAGAD` to `PaymentProvider` enum (+ a migration to extend the DB enum).
2. Implement `NagadProvider(PaymentProviderStrategy)`.
3. Register it in `PaymentService.STRATEGIES`.

No changes to `OrderService`, routers, or existing provider code are needed.

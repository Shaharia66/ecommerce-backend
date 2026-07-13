# Payment Flow Diagrams

## Stripe (PaymentIntents)

```mermaid
sequenceDiagram
    participant U as User (Frontend)
    participant API as Backend API
    participant S as Stripe

    U->>API: POST /orders (cart items)
    API-->>U: Order (status=pending, total_amount)

    U->>API: POST /payments/checkout {order_id, provider: stripe}
    API->>S: PaymentIntent.create(amount, metadata.order_id)
    S-->>API: {id, client_secret}
    API-->>U: {payment, provider_payload: {client_secret}}

    U->>S: Confirm card payment (Stripe.js, using client_secret)
    S-->>U: Payment result (client-side)

    par Webhook path
        S-->>API: POST /webhooks/stripe (payment_intent.succeeded)
        API->>API: verify signature, update Payment, mark Order paid, reduce stock
    and Client-verify path (fallback)
        U->>API: POST /payments/{id}/verify
        API->>S: PaymentIntent.retrieve(id)
        S-->>API: status
        API->>API: update Payment, mark Order paid, reduce stock
    end

    API-->>U: Order status = paid
```

## bKash (Tokenized Checkout)

```mermaid
sequenceDiagram
    participant U as User (Frontend)
    participant API as Backend API
    participant B as bKash

    U->>API: POST /orders (cart items)
    API-->>U: Order (status=pending, total_amount)

    U->>API: POST /payments/checkout {order_id, provider: bkash}
    API->>B: POST /token/grant (app key/secret, username/password)
    B-->>API: id_token
    API->>B: POST /checkout/create (amount, callbackURL, payerReference)
    B-->>API: {paymentID, bkashURL}
    API-->>U: {payment, provider_payload: {bkashURL, paymentID}}

    U->>B: Redirect to bkashURL, complete payment in bKash app/page
    B-->>API: Redirect/callback to callbackURL (paymentID, status)

    API->>B: POST /checkout/execute {paymentID}
    B-->>API: {transactionStatus: Completed|...}
    alt already executed
        API->>B: POST /payment/status {paymentID}
        B-->>API: {transactionStatus}
    end
    API->>API: update Payment, mark Order paid, reduce stock

    U->>API: (optional) POST /payments/{id}/verify for a client-driven re-check
    API-->>U: Order status = paid
```

## Common failure/idempotency notes

- Both flows can end in `failed` (declined card, cancelled bKash checkout) --
  `PaymentService._apply_status` routes to `OrderService.mark_failed`, which
  cancels the order without touching stock (stock is only ever deducted on
  a *successful* payment).
- `OrderService.mark_paid_and_reduce_stock` is idempotent: if a webhook fires
  twice (common with both providers under retry policies), the order's
  `status` is checked first so stock is never double-deducted.

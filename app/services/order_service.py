from decimal import Decimal
from typing import List

from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import BadRequestError, NotFoundError
from app.models.order import Order, OrderItem, OrderStatus
from app.models.product import Product, ProductStatus
from app.models.user import User
from app.schemas.order import OrderCreate
from app.services.product_service import ProductService


class OrderService:
    """OOP class encapsulating Order Management business rules (2.2.1)."""

    def __init__(self, db: Session):
        self.db = db
        self.product_service = ProductService(db)

    # ---------- Deterministic total/subtotal algorithm (2.2.3) ----------

    @staticmethod
    def _calculate_subtotal(unit_price: Decimal, quantity: int) -> Decimal:
        return (unit_price * quantity).quantize(Decimal("0.01"))

    @staticmethod
    def _calculate_total(subtotals: List[Decimal]) -> Decimal:
        return sum(subtotals, Decimal("0.00")).quantize(Decimal("0.01"))

    # ---------- Order creation ----------

    def create_order(self, user: User, payload: OrderCreate) -> Order:
        if not payload.items:
            raise BadRequestError("Order must contain at least one item")

        order = Order(user_id=user.id, status=OrderStatus.pending, total_amount=Decimal("0.00"))
        subtotals: List[Decimal] = []

        for item in payload.items:
            product = (
                self.db.query(Product)
                .filter(Product.id == item.product_id, Product.status == ProductStatus.active)
                .first()
            )
            if not product:
                raise NotFoundError(f"Product {item.product_id} not found or inactive")
            if product.stock < item.quantity:
                raise BadRequestError(
                    f"Insufficient stock for '{product.name}': "
                    f"have {product.stock}, requested {item.quantity}"
                )

            subtotal = self._calculate_subtotal(product.price, item.quantity)
            subtotals.append(subtotal)
            order.items.append(
                OrderItem(
                    product_id=product.id,
                    quantity=item.quantity,
                    price=product.price,
                    subtotal=subtotal,
                )
            )

        order.total_amount = self._calculate_total(subtotals)
        self.db.add(order)
        self.db.commit()
        self.db.refresh(order)
        return order

    def get_order(self, order_id: int, user: User = None) -> Order:
        query = self.db.query(Order).options(joinedload(Order.items)).filter(Order.id == order_id)
        order = query.first()
        if not order:
            raise NotFoundError("Order not found")
        if user is not None and order.user_id != user.id and user.role.value != "admin":
            raise NotFoundError("Order not found")
        return order

    def list_orders_for_user(self, user: User) -> List[Order]:
        return (
            self.db.query(Order)
            .options(joinedload(Order.items))
            .filter(Order.user_id == user.id)
            .order_by(Order.created_at.desc())
            .all()
        )

    # ---------- Order flow: called once payment succeeds (2.1.6) ----------

    def mark_paid_and_reduce_stock(self, order: Order) -> Order:
        """
        Step 5 of the order flow: once a provider confirms payment, flip the
        order to 'paid' and deduct stock for every line item. Uses the same
        deterministic reduce_stock() algorithm as ProductService so stock
        never goes negative even if this were called twice (defensive check
        on order.status prevents double-processing from duplicate webhooks).
        """
        if order.status == OrderStatus.paid:
            return order  # idempotent: webhook retries shouldn't double-deduct

        for item in order.items:
            self.product_service.reduce_stock(item.product_id, item.quantity)

        order.status = OrderStatus.paid
        self.db.commit()
        self.db.refresh(order)
        return order

    def mark_failed(self, order: Order) -> Order:
        if order.status == OrderStatus.pending:
            order.status = OrderStatus.canceled
            self.db.commit()
            self.db.refresh(order)
        return order

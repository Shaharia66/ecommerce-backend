"""
Seeds the database with an admin user, a small category tree, and sample
products so the API is immediately explorable after migrations.

Usage:
    python -m seeders.seed
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.security import hash_password  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.models.category import Category  # noqa: E402
from app.models.product import Product, ProductStatus  # noqa: E402
from app.models.user import User, UserRole  # noqa: E402


def seed():
    db = SessionLocal()
    try:
        # ---- Admin user ----
        admin = db.query(User).filter(User.email == "admin@example.com").first()
        if not admin:
            admin = User(
                name="Admin",
                email="admin@example.com",
                hashed_password=hash_password("Admin@12345"),
                role=UserRole.admin,
            )
            db.add(admin)
            db.commit()
            print("Created admin user: admin@example.com / Admin@12345")
        else:
            print("Admin user already exists, skipping.")

        # ---- Sample customer ----
        customer = db.query(User).filter(User.email == "customer@example.com").first()
        if not customer:
            customer = User(
                name="Sample Customer",
                email="customer@example.com",
                hashed_password=hash_password("Customer@123"),
                role=UserRole.customer,
            )
            db.add(customer)
            db.commit()
            print("Created sample customer: customer@example.com / Customer@123")

        # ---- Category tree ----
        def get_or_create_category(name: str, parent: Category = None) -> Category:
            query = db.query(Category).filter(Category.name == name)
            if parent:
                query = query.filter(Category.parent_id == parent.id)
            else:
                query = query.filter(Category.parent_id.is_(None))
            existing = query.first()
            if existing:
                return existing
            cat = Category(name=name, parent_id=parent.id if parent else None)
            db.add(cat)
            db.commit()
            db.refresh(cat)
            return cat

        electronics = get_or_create_category("Electronics")
        laptops = get_or_create_category("Laptops", electronics)
        gaming_laptops = get_or_create_category("Gaming Laptops", laptops)
        ultrabooks = get_or_create_category("Ultrabooks", laptops)
        phones = get_or_create_category("Phones", electronics)

        print("Seeded category tree: Electronics -> Laptops -> {Gaming Laptops, Ultrabooks}, Electronics -> Phones")

        # ---- Sample products ----
        sample_products = [
            dict(name="Aorus Strike 15", sku="LAP-GAME-001", price=1499.00, stock=10,
                 category_id=gaming_laptops.id, description="15-inch gaming laptop, RTX-class GPU."),
            dict(name="ZenBook Air 13", sku="LAP-ULTRA-001", price=1099.00, stock=15,
                 category_id=ultrabooks.id, description="Lightweight 13-inch ultrabook."),
            dict(name="Pixel Fold 2", sku="PHN-001", price=1799.00, stock=8,
                 category_id=phones.id, description="Foldable flagship phone."),
            dict(name="Galaxy A15", sku="PHN-002", price=249.00, stock=30,
                 category_id=phones.id, description="Budget-friendly Android phone."),
        ]
        for data in sample_products:
            if not db.query(Product).filter(Product.sku == data["sku"]).first():
                db.add(Product(status=ProductStatus.active, **data))
        db.commit()
        print(f"Seeded {len(sample_products)} sample products (skipping any that already exist).")

    finally:
        db.close()


if __name__ == "__main__":
    seed()

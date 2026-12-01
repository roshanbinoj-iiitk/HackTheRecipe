import csv
import os
from pathlib import Path
from sqlalchemy import Float, cast, create_engine, func
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from typing import List

from models import ProductDB, Base
import images  # imported before create_all so the image_cache table is created

BASE_DIR = Path(__file__).resolve().parent
CSV_PATH = BASE_DIR / "bigbasket_products.csv"

def _get_database_url() -> str:
    db_dir = Path(os.environ.get("DB_DIR", "/tmp/fastapi"))
    db_dir.mkdir(parents=True, exist_ok=True)
    db_path = db_dir / "products.db"
    return f"sqlite:///{db_path}"

DATABASE_URL = _get_database_url()

def _create_engine():
    try:
        engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
        with engine.connect():
            pass
        return engine
    except OperationalError:
        # Fallback to in-memory SQLite if filesystem is not writable in the runtime.
        return create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

engine = _create_engine()
SessionLocal = sessionmaker(bind=engine)
Base.metadata.create_all(bind=engine)

class DBStorage:
    def __init__(self):
        self.load_csv_data()

    def load_csv_data(self):
        session = SessionLocal()
        try:
            # Only load if table is empty
            if session.query(ProductDB).first():
                return
            with open(CSV_PATH, newline='', encoding='utf-8') as csvfile:
                reader = csv.DictReader(csvfile)
                products = [
                    ProductDB(
                        id=row['ProductID'],
                        productName=row['ProductName'].strip(),
                        brand=row['Brand'],
                        price=row['Price'],
                        discountPrice=row['DiscountPrice'],
                        imageUrl=row['Image_Url'],
                        category=row['Category'],
                        subCategory=row['SubCategory'],
                        absoluteUrl=row['Absolute_Url'],
                    )
                    for row in reader
                    # Skip rows without a product name; they render as blank cards.
                    if (row.get('ProductName') or '').strip()
                ]
            if not products:
                raise RuntimeError(f"No products loaded from {CSV_PATH}")
            session.bulk_save_objects(products)
            session.commit()
        finally:
            session.close()

    def get_all_products(self) -> List[ProductDB]:
        with SessionLocal() as session:
            return session.query(ProductDB).all()

    def search_products(self, query: str) -> List[ProductDB]:
        with SessionLocal() as session:
            base_query = self._build_products_query(session, query, None)
            base_query = self._apply_sort(base_query, "name")
            return base_query.all()

    def get_products_by_category(self, category: str) -> List[ProductDB]:
        with SessionLocal() as session:
            base_query = self._build_products_query(session, None, category)
            base_query = self._apply_sort(base_query, "name")
            return base_query.all()

    def get_products_page(
        self,
        page: int,
        page_size: int,
        q: str | None = None,
        category: str | None = None,
        sort: str | None = None,
    ):
        with SessionLocal() as session:
            base_query = self._build_products_query(session, q, category)
            total = base_query.count()
            sorted_query = self._apply_sort(base_query, sort)
            items = (
                sorted_query.offset((page - 1) * page_size)
                .limit(page_size)
                .all()
            )
            return items, total

    def get_product(self, product_id: str) -> ProductDB | None:
        with SessionLocal() as session:
            return session.get(ProductDB, product_id)

    def get_categories(self) -> List[str]:
        with SessionLocal() as session:
            rows: list[tuple[str]] = (
                session.query(ProductDB.category)
                .distinct()
                .order_by(ProductDB.category)
                .all()
            )
            return [row[0] for row in rows if row[0]]

    def create_product(self, product_data) -> ProductDB:
        with SessionLocal() as session:
            product = ProductDB(**product_data)
            session.add(product)
            session.commit()
            session.refresh(product)
            return product

    def _build_products_query(self, session, q: str | None, category: str | None):
        query = session.query(ProductDB)
        if q:
            like_query = f"%{q.lower()}%"
            query = query.filter(
                ProductDB.productName.ilike(like_query)
                | ProductDB.brand.ilike(like_query)
                | ProductDB.category.ilike(like_query)
            )
        if category:
            query = query.filter(ProductDB.category == category)
        return query

    def _apply_sort(self, query, sort: str | None):
        if sort == "price-low":
            return query.order_by(cast(ProductDB.discountPrice, Float).asc())
        if sort == "price-high":
            return query.order_by(cast(ProductDB.discountPrice, Float).desc())
        if sort == "discount":
            price = cast(ProductDB.price, Float)
            discount = cast(ProductDB.discountPrice, Float)
            discount_ratio = (price - discount) / func.nullif(price, 0)
            return query.order_by(discount_ratio.desc())
        return query.order_by(ProductDB.productName.asc())

storage = DBStorage()
image_resolver = images.ImageResolver(SessionLocal)

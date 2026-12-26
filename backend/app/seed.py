"""Load the dataset. Run: python -m app.seed (safe to re-run)."""
import json

from sqlalchemy import select

from .config import DATA_DIR
from .db import Base, SessionLocal, engine
from .models import Dish, Restaurant


def seed() -> tuple[int, int]:
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        counts = []
        for model, filename in ((Restaurant, "restaurants.json"), (Dish, "dishes.json")):
            rows = json.loads((DATA_DIR / filename).read_text(encoding="utf-8"))
            for row in rows:
                db.merge(model(**row))  # insert or update by id
            db.flush()  # restaurants must exist before dishes
            counts.append(len(rows))
        db.commit()
    return counts[0], counts[1]


def seed_if_empty() -> None:
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        empty = db.scalar(select(Dish.id).limit(1)) is None
    if empty:
        seed()


if __name__ == "__main__":
    print("Seeded %d restaurants, %d dishes" % seed())

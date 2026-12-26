from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from . import service
from .db import get_db
from .models import User
from .security import current_user

router = APIRouter(prefix="/api")


class CartChange(BaseModel):
    dish_id: str
    quantity: int = 1
    mode: Literal["add", "set"] = "add"
    replace_cart: bool = False


class PlaceOrder(BaseModel):
    confirmation_id: str
    confirm_high_value: bool = False


U = Depends(current_user)
D = Depends(get_db)


@router.get("/restaurants")
def restaurants(cuisine: str | None = None, diet: Literal["veg", "jain", "eggetarian", "nonveg"] | None = None,
                max_price: int | None = None, min_rating: float | None = None,
                max_eta: int | None = None, user: User = U, db: Session = D):
    return service.search_restaurants(db, user, cuisine, diet, max_price, min_rating, max_eta)


@router.get("/restaurants/{restaurant_id}/menu")
def menu(restaurant_id: str, user: User = U, db: Session = D):
    return service.get_menu(db, user, restaurant_id)


@router.get("/cart")
def cart(user: User = U, db: Session = D):
    return service.view_cart(db, user)


@router.post("/cart/items")
def change_cart(body: CartChange, user: User = U, db: Session = D):
    return service.add_to_cart(db, user, **body.model_dump())


@router.post("/orders/preview")
def preview(user: User = U, db: Session = D):
    return service.preview_order(db, user)


@router.post("/orders")
def place(body: PlaceOrder, user: User = U, db: Session = D):
    return service.place_order(db, user, **body.model_dump())


@router.get("/orders/{order_id}")
def track(order_id: int, user: User = U, db: Session = D):
    return service.track_order(db, user, order_id)


@router.post("/orders/{order_id}/cancel")
def cancel(order_id: int, user: User = U, db: Session = D):
    return service.cancel_order(db, user, order_id)

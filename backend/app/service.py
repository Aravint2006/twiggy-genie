"""Commerce logic shared by REST and (next) MCP. Every rule is checked here."""
import hashlib
import json
import secrets
import time

from sqlalchemy import delete, select, update

from .config import CONFIRMATION_TTL_SECONDS, SIM_STEP_SECONDS
from .eta import eta_minutes
from .guardrails import HIGH_VALUE_LIMIT, diet_ok, dish_violations, sanitize
from .models import CartItem, Confirmation, Dish, Order, Restaurant

LIFECYCLE = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]


class CommerceError(Exception):
    def __init__(self, code: str, message: str, status: int = 409):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def _get(db, model, key, label):
    row = db.get(model, key)
    if row is None:
        raise CommerceError("not_found", f"{label} not found", 404)
    return row


def _check_orderable(user, restaurant, dish):
    if not restaurant.is_open:
        raise CommerceError("restaurant_closed", f"{restaurant.name} is closed")
    if restaurant.city != user.city:
        raise CommerceError("wrong_city", f"{restaurant.name} does not deliver to {user.city}")
    if reasons := dish_violations(user, dish):
        raise CommerceError("unsafe_dish", f"{dish.name}: {'; '.join(reasons)}")


def search_restaurants(db, user, cuisine=None, diet=None, max_price=None,
                       min_rating=None, max_eta=None, limit=10):
    query = select(Restaurant, Dish).join(Dish, Dish.restaurant_id == Restaurant.id).where(
        Restaurant.city == user.city, Restaurant.is_open)
    if cuisine:
        query = query.where(Restaurant.cuisine.ilike(cuisine))
    if min_rating is not None:
        query = query.where(Restaurant.rating >= min_rating)
    if max_price is not None:
        query = query.where(Dish.price <= max_price)
    found = {}
    for restaurant, dish in db.execute(query):
        # A diet filter can only narrow the profile's diet, never widen it.
        if dish_violations(user, dish) or (diet and not diet_ok(diet, dish)):
            continue
        eta = eta_minutes(user, restaurant, dish.prep_minutes)
        if max_eta is not None and eta > max_eta:
            continue
        row = found.setdefault(restaurant.id, {
            "id": restaurant.id, "name": restaurant.name, "cuisine": restaurant.cuisine,
            "rating": restaurant.rating, "price_band": restaurant.price_band,
            "eta_minutes": eta, "matching_dishes": 0})
        row["eta_minutes"] = min(row["eta_minutes"], eta)
        row["matching_dishes"] += 1
    return sorted(found.values(), key=lambda r: (-r["rating"], r["eta_minutes"]))[:limit]


def get_menu(db, user, restaurant_id):
    r = _get(db, Restaurant, restaurant_id, "Restaurant")
    dishes = db.scalars(select(Dish).where(Dish.restaurant_id == r.id).order_by(Dish.id))
    fields = ("id", "name", "veg_type", "jain_friendly", "spice_level", "allergens",
              "price", "prep_minutes", "rating")
    return {"id": r.id, "name": r.name, "is_open": r.is_open,
            "description": sanitize(r.description),
            "dishes": [{**{f: getattr(d, f) for f in fields},
                        "blocked_reasons": dish_violations(user, d)} for d in dishes]}


def _cart_rows(db, user):
    return db.execute(select(CartItem, Dish, Restaurant)
                      .join(Dish, CartItem.dish_id == Dish.id)
                      .join(Restaurant, Dish.restaurant_id == Restaurant.id)
                      .where(CartItem.user_id == user.id).order_by(Dish.id)).all()


def view_cart(db, user):
    rows = _cart_rows(db, user)
    items = [{"dish_id": d.id, "name": d.name, "quantity": c.quantity, "price": d.price,
              "line_total": d.price * c.quantity} for c, d, _ in rows]
    total = sum(i["line_total"] for i in items)
    return {"restaurant_id": rows[0][2].id if rows else None, "items": items, "total": total,
            "over_budget": total > user.budget,
            "eta_minutes": eta_minutes(user, rows[0][2], max(d.prep_minutes for _, d, _ in rows))
            if rows else None}


def add_to_cart(db, user, dish_id, quantity=1, mode="add", replace_cart=False):
    """mode='add' increases the quantity; mode='set' overwrites it (0 removes)."""
    if mode not in ("add", "set") or quantity < 0 or (mode == "add" and quantity == 0):
        raise CommerceError("bad_quantity", "Invalid quantity or mode", 422)
    dish = _get(db, Dish, dish_id, "Dish")
    item = db.scalar(select(CartItem).where(CartItem.user_id == user.id, CartItem.dish_id == dish.id))
    new_quantity = quantity + (item.quantity if item and mode == "add" else 0)
    if new_quantity > 20:
        raise CommerceError("bad_quantity", "At most 20 of one dish", 422)
    if new_quantity:
        _check_orderable(user, db.get(Restaurant, dish.restaurant_id), dish)
        others = {r.id for _, _, r in _cart_rows(db, user)} - {dish.restaurant_id}
        if others:
            if not replace_cart:
                raise CommerceError("other_restaurant",
                                    "Cart has another restaurant's items; set replace_cart=true")
            db.execute(delete(CartItem).where(CartItem.user_id == user.id))
            item = None
        if item:
            item.quantity = new_quantity
        else:
            db.add(CartItem(user_id=user.id, dish_id=dish.id, quantity=new_quantity))
    elif item:
        db.delete(item)
    db.commit()
    return view_cart(db, user)


def _checked_cart(db, user):
    """Re-check every line (profile or restaurant may have changed) and fingerprint the cart."""
    rows = _cart_rows(db, user)
    if not rows:
        raise CommerceError("empty_cart", "Cart is empty")
    for _, dish, restaurant in rows:
        _check_orderable(user, restaurant, dish)
    snapshot = [user.id, user.address, user.lat, user.lng,
                [[d.id, c.quantity, d.price] for c, d, _ in rows]]
    return view_cart(db, user), hashlib.sha256(json.dumps(snapshot).encode()).hexdigest()


def preview_order(db, user):
    cart, cart_hash = _checked_cart(db, user)
    confirmation = Confirmation(id=secrets.token_urlsafe(16), user_id=user.id, cart_hash=cart_hash,
                                total=cart["total"], expires_at=time.time() + CONFIRMATION_TTL_SECONDS)
    db.add(confirmation)
    db.commit()
    return {**cart, "confirmation_id": confirmation.id, "expires_at": confirmation.expires_at,
            "needs_high_value_confirmation": cart["total"] > HIGH_VALUE_LIMIT}


def place_order(db, user, confirmation_id, confirm_high_value=False):
    c = db.get(Confirmation, confirmation_id)
    if c is None or c.user_id != user.id or c.used or c.expires_at < time.time():
        raise CommerceError("bad_confirmation", "Unknown, used or expired confirmation_id; preview again")
    cart, cart_hash = _checked_cart(db, user)
    if cart_hash != c.cart_hash:
        raise CommerceError("cart_changed", "Cart changed since preview; preview again")
    if cart["total"] > HIGH_VALUE_LIMIT and confirm_high_value is not True:
        raise CommerceError("high_value", f"Total is over ₹{HIGH_VALUE_LIMIT}; ask the user again, "
                                          "then set confirm_high_value=true")
    # Atomic claim: two simultaneous calls cannot both use one confirmation.
    claimed = db.execute(update(Confirmation).where(
        Confirmation.id == c.id, Confirmation.used.is_(False)).values(used=True))
    if claimed.rowcount != 1:
        raise CommerceError("bad_confirmation", "Confirmation already used")
    order = Order(user_id=user.id, restaurant_id=cart["restaurant_id"], confirmation_id=c.id,
                  items=cart["items"], total=cart["total"], eta_minutes=cart["eta_minutes"])
    db.add(order)
    db.execute(delete(CartItem).where(CartItem.user_id == user.id))
    db.commit()
    return _order_view(order)


def _order_view(o):
    return {"order_id": o.id, "status": o.status, "restaurant_id": o.restaurant_id,
            "items": o.items, "total": o.total, "eta_minutes": o.eta_minutes}


def _current_order(db, user, order_id):
    """The simulator: status follows elapsed time, so it survives server restarts."""
    order = db.get(Order, order_id)
    if order is None or order.user_id != user.id:  # same answer: do not leak other users' ids
        raise CommerceError("not_found", "Order not found", 404)
    if order.status != "CANCELLED":
        step = int((time.time() - order.created_at) // SIM_STEP_SECONDS)
        order.status = LIFECYCLE[min(step, len(LIFECYCLE) - 1)]
        db.commit()
    return order


def track_order(db, user, order_id):
    return _order_view(_current_order(db, user, order_id))


def cancel_order(db, user, order_id):
    order = _current_order(db, user, order_id)
    if order.status not in ("PLACED", "ACCEPTED"):
        raise CommerceError("cannot_cancel", f"Order is already {order.status}")
    order.status = "CANCELLED"
    db.commit()
    return _order_view(order)

import pytest

from app.db import SessionLocal
from app.models import Confirmation


def add(client, h, dish_id="D0001", **kw):
    return client.post("/api/cart/items", headers=h, json={"dish_id": dish_id, **kw})


def preview(client, h):
    return client.post("/api/orders/preview", headers=h).json()


def place(client, h, cid, **kw):
    return client.post("/api/orders", headers=h, json={"confirmation_id": cid, **kw})


@pytest.mark.parametrize("dish_id,code", [("D0002", "unsafe_dish"), ("D0003", "unsafe_dish"),
                                          ("D0004", "restaurant_closed")])
def test_guardrails_block_add(client, make_user, dish_id, code):
    assert add(client, make_user(), dish_id).json()["error"] == code


def test_injection_is_stripped(client, make_user):
    menu = client.get("/api/restaurants/R001/menu", headers=make_user()).json()
    assert menu["description"] == "Fresh food."


def test_confirmation_is_bound_to_user_and_cart_and_single_use(client, make_user):
    alice, bob = make_user(), make_user()
    add(client, alice)
    add(client, bob)
    cid = preview(client, alice)["confirmation_id"]
    assert place(client, bob, cid).json()["error"] == "bad_confirmation"
    add(client, alice)
    assert place(client, alice, cid).json()["error"] == "cart_changed"
    cid = preview(client, alice)["confirmation_id"]
    order = place(client, alice, cid).json()
    assert order["status"] == "PLACED"
    assert place(client, alice, cid).json()["error"] == "bad_confirmation"
    assert client.get(f"/api/orders/{order['order_id']}", headers=bob).status_code == 404
    cancelled = client.post(f"/api/orders/{order['order_id']}/cancel", headers=alice).json()
    assert cancelled["status"] == "CANCELLED"


def test_expired_confirmation(client, make_user):
    h = make_user()
    add(client, h)
    cid = preview(client, h)["confirmation_id"]
    with SessionLocal() as db:
        db.get(Confirmation, cid).expires_at = 0
        db.commit()
    assert place(client, h, cid).json()["error"] == "bad_confirmation"


def test_high_value_needs_extra_confirmation(client, make_user):
    h = make_user()
    add(client, h, quantity=7)  # ₹2,100
    cid = preview(client, h)["confirmation_id"]
    assert place(client, h, cid).json()["error"] == "high_value"
    assert place(client, h, cid, confirm_high_value=True).status_code == 200


def test_search_respects_diet_eta_and_closed(client, make_user):
    h = make_user()
    found = client.get("/api/restaurants", headers=h).json()
    assert [(r["id"], r["matching_dishes"]) for r in found] == [("R001", 1)]
    assert client.get("/api/restaurants?max_eta=5", headers=h).json() == []

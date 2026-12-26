HEADERS = {"Accept": "application/json, text/event-stream"}


def rpc(client, auth, method, params=None):
    body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}
    return client.post("/mcp", json=body, headers={**HEADERS, **auth})


def call(client, auth, name, **args):
    return rpc(client, auth, "tools/call", {"name": name, "arguments": args}).json()["result"]


def test_requires_token(client):
    assert rpc(client, {}, "tools/list").status_code == 401
    assert rpc(client, {"Authorization": "Bearer nope"}, "tools/list").status_code == 401


def test_lists_the_eight_tools(client, make_user):
    tools = rpc(client, make_user(), "tools/list").json()["result"]["tools"]
    assert {t["name"] for t in tools} == {
        "search_restaurants", "get_menu", "add_to_cart", "view_cart",
        "preview_order", "place_order", "track_order", "cancel_order"}


def test_order_flow(client, make_user):
    h = make_user()
    assert call(client, h, "add_to_cart", dish_id="D0002")["isError"]  # peanut
    call(client, h, "add_to_cart", dish_id="D0001")
    assert call(client, h, "place_order", confirmation_id="made-up")["isError"]
    cid = call(client, h, "preview_order")["structuredContent"]["confirmation_id"]
    order = call(client, h, "place_order", confirmation_id=cid)["structuredContent"]
    assert order["status"] == "PLACED"
    assert call(client, make_user(), "track_order", order_id=order["order_id"])["isError"]

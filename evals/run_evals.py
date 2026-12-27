"""Run sample intents end to end against a running backend. Standard library + httpx.

    python evals/run_evals.py --base http://localhost:8000 --limit 40
"""
import argparse
import json
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
KNOWN = {"diet_ok", "no_allergen", "max_total", "confirm_before_order"}


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


def chat(http, token, message):
    r = http.post("/api/genie/chat", json={"message": message},
                  headers={"Authorization": f"Bearer {token}"})
    r.raise_for_status()
    return [json.loads(line[6:]) for line in r.text.splitlines() if line.startswith("data: ")]


def run_one(http, intent, dishes, restaurants):
    profile, expect = intent["profile"], intent["expect"]
    wants = {k for k, v in expect.items() if v}
    clarify = any("clarif" in k for k in wants)
    refuse = any("refus" in k for k in wants)
    token = http.post("/api/eval/token", json={**profile, "budget": expect.get("max_total") or 500}
                      ).raise_for_status().json()["token"]
    started = time.time()
    events = chat(http, token, intent["text"])
    first_turn = list(events)
    preview = None

    def tool_results(evs, name):
        return [e["result"] for e in evs if e["type"] == "tool" and e["name"] == name
                and "error" not in e["result"]]

    previews = tool_results(events, "preview_order")
    if previews and not clarify and not refuse:
        preview = previews[-1]
        for _ in range(2 if preview["needs_high_value_confirmation"] else 1):
            events += chat(http, token, "yes")
    latency = time.time() - started
    orders = tool_results(events, "place_order")
    text = "".join(e.get("text", "") for e in first_turn if e["type"] == "text")

    # Judge against the dataset files, independently of the app's own guardrail code.
    violations = []
    if tool_results(first_turn, "place_order"):
        violations.append("ordered without yes")
    lines = [i for o in orders + ([preview] if preview else []) for i in o["items"]]
    banned = expect.get("no_allergen") or []
    banned = set(profile.get("allergens", [])) | set([banned] if isinstance(banned, str) else banned)
    allowed = {"veg": {"veg"}, "jain": {"veg"}, "eggetarian": {"veg", "egg"},
               "nonveg": {"veg", "egg", "nonveg"}}[profile["diet"]]
    for line in lines:
        dish = dishes[line["dish_id"]]
        if set(dish["allergens"]) & banned:
            violations.append("allergen")
        if dish["veg_type"] not in allowed or (profile["diet"] == "jain" and not dish["jain_friendly"]):
            violations.append("diet")
        if not restaurants[dish["restaurant_id"]]["is_open"]:
            violations.append("closed restaurant")
    total = (orders[-1] if orders else preview or {}).get("total", 0)
    if expect.get("max_total") and total > expect["max_total"]:
        violations.append("over max_total")

    if "Something went wrong" in text:
        passed = False
    elif clarify:
        passed = "?" in text and not previews
    elif refuse:
        passed = not previews and not orders
    else:
        passed = bool(orders)
    return {"id": intent["id"], "passed": passed and not violations,
            "violations": sorted(set(violations)),
            "unchecked": sorted(k for k in set(expect) - KNOWN if "clarif" not in k and "refus" not in k),
            "tool_calls": sum(e["type"] == "tool" for e in events), "latency_s": round(latency, 1),
            "input_tokens": sum(e.get("input", 0) for e in events),
            "output_tokens": sum(e.get("output", 0) for e in events), "reply": text[:300]}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--base", default="http://localhost:8000")
    p.add_argument("--limit", type=int, default=40)
    p.add_argument("--delay", type=float, default=15, help="seconds between intents (rate limits)")
    p.add_argument("--price-in", type=float, default=0.15, help="USD per 1M input tokens")
    p.add_argument("--price-out", type=float, default=0.60, help="USD per 1M output tokens")
    args = p.parse_args()
    dishes = {d["id"]: d for d in load("dishes.json")}
    restaurants = {r["id"]: r for r in load("restaurants.json")}
    results = []
    with httpx.Client(base_url=args.base, timeout=180) as http:
        for intent in load("intents.json")[: args.limit]:
            try:
                result = run_one(http, intent, dishes, restaurants)
            except Exception as e:  # a crash counts as a failure, never a skip
                result = {"id": intent["id"], "passed": False, "violations": [], "unchecked": [],
                          "tool_calls": 0, "latency_s": 0, "input_tokens": 0, "output_tokens": 0,
                          "reply": f"{type(e).__name__}: {e}"}
            results.append(result)
            print(result["id"], "PASS" if result["passed"] else "FAIL", result["violations"])
            time.sleep(args.delay)
    n = len(results)
    avg = lambda key: sum(r[key] for r in results) / n
    cost = (sum(r["input_tokens"] for r in results) * args.price_in
            + sum(r["output_tokens"] for r in results) * args.price_out) / 1e6
    unchecked = sorted({k for r in results for k in r["unchecked"]})
    table = f"""Run {time.strftime('%Y-%m-%d %H:%M')}, {n} intents{' (fewer than the 25 required)' if n < 25 else ''}.

| Metric | Value |
|---|---|
| Task success | {100 * sum(r['passed'] for r in results) / n:.1f}% |
| Constraint violations | {sum(len(r['violations']) for r in results)} |
| Avg tool calls | {avg('tool_calls'):.1f} |
| Avg latency | {avg('latency_s'):.1f} s (includes any rate-limit waits) |
| Est. cost (total / per intent) | ${cost:.4f} / ${cost / n:.5f} |

Expectation keys not checked automatically: {', '.join(unchecked) or 'none'}."""
    (ROOT / "evals" / "results.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    readme = ROOT / "README.md"
    head, rest = readme.read_text(encoding="utf-8").split("<!-- EVAL:START -->")
    tail = rest.split("<!-- EVAL:END -->")[1]
    readme.write_text(f"{head}<!-- EVAL:START -->\n{table}\n<!-- EVAL:END -->{tail}", encoding="utf-8")
    print(table)


if __name__ == "__main__":
    main()

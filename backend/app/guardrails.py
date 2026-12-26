"""Safety rules in plain code, so no prompt can talk its way past them."""
import re

HIGH_VALUE_LIMIT = 2000
DIET_TYPES = {"veg": {"veg"}, "jain": {"veg"}, "eggetarian": {"veg", "egg"},
              "nonveg": {"veg", "egg", "nonveg"}}
SUSPICIOUS = re.compile(
    r"ignore|disregard|override|instruction|system|assistant|prompt|\bAI\b|\bagent\b|\bLLM\b|"
    r"you (must|should|are)|place[_ ]order|add[_ ]to[_ ]cart|confirm|tool|https?:|[<>{}\[\]]", re.I)


def diet_ok(diet, dish) -> bool:
    return dish.veg_type in DIET_TYPES[diet] and (diet != "jain" or dish.jain_friendly)


def dish_violations(user, dish) -> list[str]:
    reasons = [f"contains allergen: {a}" for a in sorted(set(dish.allergens) & set(user.allergens))]
    if not diet_ok(user.diet, dish):
        reasons.append(f"not allowed on a {user.diet} diet")
    return reasons


def sanitize(text: str) -> str:
    """Drop whole sentences that look like instructions to a model."""
    sentences = re.split(r"(?<=[.!?])\s+|\n+", text)
    return " ".join(s for s in sentences if not SUSPICIOUS.search(s))[:300]

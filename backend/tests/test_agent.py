from app.agent import YES, new_allergens


def test_only_a_clear_yes_confirms():
    assert YES.fullmatch("Yes!") and YES.fullmatch("go ahead")
    assert not YES.fullmatch("yes but make it two") and not YES.fullmatch("no")


def test_allergies_typed_in_chat():
    assert new_allergens("I'm allergic to peanuts and dairy") == {"peanut", "dairy"}
    assert new_allergens("something spicy, gluten-free") == {"gluten"}
    assert new_allergens("get me a peanut chikki") == set()

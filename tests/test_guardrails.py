from app.core import safe
P = {"diet": "veg", "allergens": ["peanuts"]}
def test_allergen(): assert not safe({"veg_type": "veg", "allergens": ["peanut"]}, P)
def test_diet(): assert not safe({"veg_type": "non-veg"}, P)
def test_unknown_blocked(): assert not safe({}, P)
def test_ok(): assert safe({"veg_type": "veg", "allergens": []}, P)

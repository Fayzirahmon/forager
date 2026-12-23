"""Indicative shelf prices for the demo shop.

The Instacart dataset has no prices. To make the demo look like a real shop, every product gets an
indicative price for a typical pack. Prices are DISPLAY ONLY: no model, ranking or evaluation reads them.

How a price is set (first rule that applies):

1. BLS average price. Where the U.S. Bureau of Labor Statistics publishes an average retail price for
   the item type (CPI Average Price Data, U.S. city average, series APU0000<code>), the price is the
   2017 annual mean of that series x a typical pack size. 2017 matches the Instacart data (released 2017).
   Values below were taken from the BLS public API (api.bls.gov, v1) on 2026-12-07: the mean of the
   monthly 2017 values of each series.
2. Estimate. Aisles with no matching BLS series (household, personal care, most snacks, ...) get a
   typical shelf price chosen by hand. These are marked source="estimate".
3. Organic. Products with "organic" in the name cost 20% more. USDA ERS (Carlson & Jaenicke 2016,
   ERR-209) found 2010 retail organic premiums above 20% for 16 of the 17 foods studied (7% to 82%),
   so 20% is a conservative premium.
"""
from __future__ import annotations

import re

# BLS series code -> (2017 U.S. city average, unit). Source: api.bls.gov, series APU0000<code>.
BLS_2017 = {
    "701111": (0.507, "lb"),    # Flour, white, all purpose
    "701312": (0.721, "lb"),    # Rice, white, long grain, uncooked
    "701322": (1.277, "lb"),    # Spaghetti and macaroni
    "702111": (1.333, "lb"),    # Bread, white, pan
    "702212": (1.991, "lb"),    # Bread, whole wheat, pan
    "702421": (3.491, "lb"),    # Cookies, chocolate chip
    "703112": (3.643, "lb"),    # Ground beef, 100% beef
    "703613": (8.048, "lb"),    # Steak, sirloin, USDA Choice, boneless
    "704111": (5.769, "lb"),    # Bacon, sliced
    "704312": (3.869, "lb"),    # Ham, boneless, excluding canned
    "705111": (2.851, "lb"),    # Frankfurters, all meat or all beef
    "706111": (1.472, "lb"),    # Chicken, fresh, whole
    "706212": (1.454, "lb"),    # Chicken legs, bone-in
    "708111": (1.467, "doz"),   # Eggs, Grade A, large
    "709112": (3.225, "gal"),   # Milk, fresh, whole, fortified
    "710212": (4.895, "lb"),    # Cheddar cheese, natural
    "710411": (4.694, "1/2 gal"),  # Ice cream, prepackaged, bulk, regular
    "711211": (0.563, "lb"),    # Bananas
    "711311": (1.341, "lb"),    # Oranges, Navel
    "711411": (1.279, "lb"),    # Grapefruit
    "711412": (2.007, "lb"),    # Lemons
    "711413": (1.603, "lb"),    # Pears, Anjou
    "711414": (2.020, "lb"),    # Peaches
    "711415": (2.339, "12 oz"),  # Strawberries, dry pint
    "711417": (2.641, "lb"),    # Grapes, Thompson Seedless
    "711418": (3.771, "lb"),    # Cherries
    "712112": (0.724, "lb"),    # Potatoes, white
    "712211": (1.029, "lb"),    # Lettuce, iceberg
    "712311": (1.931, "lb"),    # Tomatoes, field grown
    "712406": (2.220, "lb"),    # Peppers, sweet
    "712412": (1.812, "lb"),    # Broccoli
    "713111": (2.654, "16 oz"),  # Orange juice, frozen concentrate
    "714233": (1.358, "lb"),    # Beans, dried, any type
    "715211": (0.648, "lb"),    # Sugar, white, all sizes
    "717311": (4.453, "lb"),    # Coffee, 100%, ground roast
    "718311": (4.409, "16 oz"),  # Potato chips
    "720111": (1.387, "16 oz"),  # Malt beverages (beer)
    "720222": (14.881, "liter"),  # Vodka
    "720311": (12.655, "liter"),  # Wine, red and white table
    "FC1101": (4.119, "lb"),    # All uncooked ground beef
    "FD3101": (3.413, "lb"),    # All pork chops
    "FF1101": (3.204, "lb"),    # Chicken breast, boneless
    "FL2101": (2.109, "lb"),    # Lettuce, romaine
}

ORGANIC_PREMIUM = 0.20

# (departments it applies to, name pattern, BLS code, pack size in the series' unit, pack label)
NAME_RULES = [
    ({"produce"}, r"banana.*\bbag\b|\bbag\b.*banana", "711211", 3.0, "3 lb bag"),
    ({"produce"}, r"banana", "711211", 0.4, "each"),
    ({"produce"}, r"\bbag\b.*lemon|lemons?\b.*\bbag\b", "711412", 2.0, "2 lb bag"),
    ({"produce"}, r"lemon", "711412", 0.25, "each"),
    ({"produce"}, r"\blimes?\b", "711412", 0.15, "each"),
    ({"produce"}, r"grapefruit", "711411", 1.0, "each"),
    ({"produce"}, r"clementine|mandarin|cuties|\bbag\b.*orange", "711311", 3.0, "3 lb bag"),
    ({"produce"}, r"orange", "711311", 0.5, "each"),
    ({"produce"}, r"\bpears?\b", "711413", 0.5, "each"),
    ({"produce"}, r"peach|nectarine", "711414", 0.4, "each"),
    ({"produce"}, r"\bbag\b.*apple|apples?\b.*\bbag\b", "711413", 3.0, "3 lb bag"),
    ({"produce"}, r"\bapples?\b", "711413", 0.45, "each"),
    ({"produce"}, r"strawberr|raspberr|blueberr|blackberr", "711415", 1.0, "1 pack"),
    ({"produce"}, r"tomato", "712311", 1.0, "1 lb"),
    ({"produce"}, r"\bgrapes?\b", "711417", 2.0, "2 lb bag"),
    ({"produce"}, r"cherr(y|ies)\b", "711418", 1.0, "1 lb"),
    ({"produce"}, r"potato.*\bbag\b|\bbag\b.*potato", "712112", 5.0, "5 lb bag"),
    ({"produce"}, r"potato", "712112", 0.5, "each"),
    ({"produce"}, r"romaine", "FL2101", 1.2, "per head"),
    ({"produce"}, r"lettuce", "712211", 1.2, "per head"),
    ({"produce"}, r"bell pepper|(red|green|yellow|orange) pepper", "712406", 0.4, "each"),
    ({"produce"}, r"broccoli", "712412", 1.0, "1 lb"),
    ({"dairy eggs"}, r"\beggs?\b", "708111", 1.0, "dozen"),
    ({"dairy eggs"}, r"cheddar|cheese", "710212", 0.5, "8 oz"),
    ({"meat seafood", "frozen"}, r"chicken breast", "FF1101", 1.25, "1.25 lb"),
    ({"meat seafood"}, r"whole chicken", "706111", 4.0, "4 lb"),
    ({"meat seafood"}, r"thigh|drumstick|chicken leg", "706212", 1.5, "1.5 lb"),
    ({"meat seafood"}, r"ground beef", "703112", 1.0, "1 lb"),
    ({"meat seafood"}, r"steak|sirloin", "703613", 1.0, "1 lb"),
    ({"meat seafood"}, r"bacon", "704111", 0.75, "12 oz"),
    ({"meat seafood"}, r"\bham\b", "704312", 1.0, "1 lb"),
    ({"meat seafood"}, r"pork chop", "FD3101", 1.25, "1.25 lb"),
    ({"meat seafood"}, r"hot dog|frank|sausage", "705111", 0.75, "12 oz"),
    ({"bakery"}, r"whole wheat|wheat|multigrain|grain", "702212", 1.25, "20 oz loaf"),
    ({"pantry"}, r"\bflour\b", "701111", 5.0, "5 lb bag"),
    ({"pantry"}, r"\bsugar\b", "715211", 4.0, "4 lb bag"),
    ({"alcohol"}, r"vodka|gin\b|whiskey|bourbon|tequila|rum\b", "720222", 0.75, "750 ml"),
]

# aisle -> (BLS code, pack size, pack label)
AISLE_RULES = {
    "milk": ("709112", 0.5, "half gallon"),
    "eggs": ("708111", 1.0, "dozen"),
    "packaged cheese": ("710212", 0.5, "8 oz"),
    "specialty cheeses": ("710212", 0.5, "8 oz"),
    "ice cream ice": ("710411", 1.0, "1.5 qt tub"),
    "bread": ("702111", 1.25, "20 oz loaf"),
    "buns rolls": ("702111", 1.0, "8 pack"),
    "breakfast bakery": ("702111", 1.0, "pack"),
    "cookies cakes": ("702421", 0.75, "12 oz"),
    "packaged poultry": ("FF1101", 1.25, "1.25 lb"),
    "poultry counter": ("FF1101", 1.0, "1 lb"),
    "meat counter": ("FC1101", 1.0, "1 lb"),
    "packaged meat": ("FC1101", 1.0, "1 lb"),
    "hot dogs bacon sausage": ("705111", 0.75, "12 oz"),
    "dry pasta": ("701322", 1.0, "1 lb"),
    "grains rice dried goods": ("701312", 2.0, "2 lb bag"),
    "bulk grains rice dried goods": ("701312", 1.0, "1 lb"),
    "coffee": ("717311", 0.75, "12 oz"),
    "chips pretzels": ("718311", 0.5, "8 oz bag"),
    "frozen juice": ("713111", 0.75, "12 oz can"),
    "beers coolers": ("720111", 4.5, "6 x 12 oz"),
    "red wines": ("720311", 0.75, "750 ml"),
    "white wines": ("720311", 0.75, "750 ml"),
    "specialty wines champagnes": ("720311", 0.75, "750 ml"),
    "spirits": ("720222", 0.75, "750 ml"),
}

# aisle -> (estimated price, pack label) for aisles with no BLS series
ESTIMATES = {
    "fresh fruits": (1.29, "each"), "fresh vegetables": (1.49, "each"), "fresh herbs": (1.99, "bunch"),
    "packaged produce": (2.99, "pack"), "packaged vegetables fruits": (3.49, "5 oz pack"),
    "butter": (3.79, "1 lb"), "yogurt": (1.19, "cup"), "cream": (2.49, "pint"), "soy lactosefree": (3.29, "half gallon"),
    "other creams cheeses": (2.99, "8 oz"), "refrigerated pudding desserts": (3.49, "pack"),
    "bakery desserts": (4.99, "each"), "tortillas flat bread": (2.99, "pack"),
    "packaged seafood": (7.99, "12 oz"), "seafood counter": (9.99, "1 lb"),
    "water seltzer sparkling water": (4.49, "12 pack"), "juice nectars": (3.49, "52 oz"), "soft drinks": (4.99, "12 pack"),
    "energy sports drinks": (1.99, "bottle"), "refrigerated": (3.49, "bottle"), "tea": (3.99, "20 bags"),
    "cocoa drink mixes": (3.99, "box"),
    "candy chocolate": (2.49, "bar"), "crackers": (3.29, "box"), "energy granola bars": (4.29, "box"),
    "fruit vegetable snacks": (3.49, "box"), "ice cream toppings": (3.29, "jar"), "mint gum": (1.49, "pack"),
    "nuts seeds dried fruit": (5.49, "bag"), "popcorn jerky": (3.99, "bag"), "trail mix snack mix": (4.49, "bag"),
    "canned fruit applesauce": (2.49, "pack"), "canned jarred vegetables": (1.29, "can"), "canned meals beans": (1.39, "can"),
    "canned meat seafood": (1.79, "can"), "soup broth bouillon": (2.49, "carton"),
    "fresh pasta": (3.99, "pack"), "instant foods": (1.99, "pack"), "pasta sauce": (2.99, "jar"),
    "baking ingredients": (3.49, "pack"), "baking supplies decor": (3.99, "pack"), "condiments": (2.79, "bottle"),
    "doughs gelatins bake mixes": (2.49, "box"), "honeys syrups nectars": (5.99, "bottle"),
    "marinades meat preparation": (3.49, "bottle"), "oils vinegars": (5.49, "bottle"), "pickled goods olives": (3.49, "jar"),
    "preserved dips spreads": (3.99, "jar"), "salad dressing toppings": (3.49, "bottle"), "spices seasonings": (3.99, "jar"),
    "spreads": (3.99, "jar"),
    "cereal": (3.99, "box"), "granola": (4.49, "bag"), "breakfast bars pastries": (3.49, "box"),
    "hot cereal pancake mixes": (3.49, "box"), "bulk dried fruits vegetables": (4.99, "1 lb"),
    "fresh dips tapenades": (3.99, "tub"), "lunch meat": (4.49, "8 oz"), "prepared meals": (6.99, "each"),
    "prepared soups salads": (5.49, "each"), "tofu meat alternatives": (2.99, "pack"),
    "frozen appetizers sides": (4.49, "box"), "frozen breads doughs": (3.99, "pack"), "frozen breakfast": (3.99, "box"),
    "frozen dessert": (4.49, "box"), "frozen meals": (3.99, "each"), "frozen meat seafood": (7.99, "bag"),
    "frozen pizza": (5.99, "each"), "frozen produce": (2.49, "bag"), "frozen vegan vegetarian": (4.49, "box"),
    "asian foods": (2.99, "pack"), "indian foods": (3.49, "pack"), "kosher foods": (3.49, "pack"), "latino foods": (2.49, "pack"),
    "baby accessories": (6.99, "each"), "baby bath body care": (6.99, "bottle"), "baby food formula": (1.79, "pouch"),
    "diapers wipes": (12.99, "pack"),
    "cat food care": (4.99, "pack"), "dog food care": (9.99, "bag"),
    "air fresheners candles": (4.99, "each"), "cleaning products": (3.99, "bottle"), "dish detergents": (3.99, "bottle"),
    "food storage": (3.99, "box"), "kitchen supplies": (4.99, "each"), "laundry": (11.99, "bottle"),
    "more household": (5.99, "each"), "paper goods": (8.99, "pack"), "plates bowls cups flatware": (4.99, "pack"),
    "trash bags liners": (7.99, "box"),
    "beauty": (7.99, "each"), "body lotions soap": (6.99, "bottle"), "cold flu allergy": (8.99, "box"),
    "deodorants": (4.99, "each"), "digestion": (7.99, "box"), "eye ear care": (7.99, "each"), "facial care": (9.99, "each"),
    "feminine care": (6.99, "box"), "first aid": (5.99, "box"), "hair care": (5.99, "bottle"),
    "muscles joints pain relief": (8.99, "box"), "oral hygiene": (3.99, "each"), "protein meal replacements": (2.99, "each"),
    "shave needs": (7.99, "pack"), "skin care": (8.99, "each"), "soap": (3.99, "pack"), "vitamins supplements": (9.99, "bottle"),
}
DEFAULT_ESTIMATE = (3.49, "each")

_COMPILED = [(depts, re.compile(pattern), code, qty, label) for depts, pattern, code, qty, label in NAME_RULES]


def price_for(name: str, aisle: str, department: str) -> dict:
    """Indicative price for one product: {"price", "unit", "source"}; display only."""
    n, a, d = str(name).lower(), str(aisle).lower(), str(department).lower()
    rule = next(((code, qty, label) for depts, pattern, code, qty, label in _COMPILED
                 if d in depts and pattern.search(n)), None)
    if rule is None and a in AISLE_RULES:
        rule = AISLE_RULES[a]
    if rule is not None:
        code, qty, label = rule
        base, source = BLS_2017[code][0] * qty, f"BLS APU0000{code}, 2017"
    else:
        base, label = ESTIMATES.get(a, DEFAULT_ESTIMATE)
        source = "estimate"
    if "organic" in n:
        base *= 1 + ORGANIC_PREMIUM
    return {"price": round(max(base, 0.19), 2), "unit": label, "source": source}

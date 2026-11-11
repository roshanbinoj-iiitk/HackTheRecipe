"""Derive the labels for tests/ranking_benchmark.json from written rules.

Each query has a rule saying which catalogue products are a correct
purchase for that ingredient when cooking. A product is acceptable when:
  * its Category is a food category,
  * its SubCategory is in the rule's `subcats` (if given),
  * its name matches every `include` pattern and no `exclude` pattern,
  * or its ID is listed in `extra`; IDs in `drop` are always rejected.
Patterns are case-insensitive regular expressions on ProductName.

General principles applied to every rule:
  * the ingredient itself, raw or minimally processed (any brand, pack size,
    organic or not) is correct;
  * products that merely contain or are flavoured with it (snacks, sauces,
    pickles, ready mixes, drinks) are not;
  * a different product sharing a word is not (peanut butter for butter,
    almond milk for milk);
  * multi-item combo packs ("A + B") are not, because the shopper would be
    buying something else as well.

The query list was fixed before any ranking results were looked at. Rules
may be tightened when a review finds a mislabel, but never to suit the
ranking code. Usage (from fastapi_server/):

    venv/bin/python scripts/label_ranking.py            # write labels
    venv/bin/python scripts/label_ranking.py --review   # print samples
"""
import argparse
import csv
import json
import re
from pathlib import Path

SERVER_DIR = Path(__file__).resolve().parents[1]
CSV_PATH = SERVER_DIR / "bigbasket_products.csv"
BENCH_PATH = SERVER_DIR / "tests" / "ranking_benchmark.json"

FOOD_CATEGORIES = {
    "Fruits & Vegetables", "Foodgrains, Oil & Masala", "Eggs, Meat & Fish",
    "Bakery, Cakes & Dairy", "Gourmet & World Food", "Snacks & Branded Foods",
    "Beverages",
}
VEG = ["Fresh Vegetables", "Organic Fruits & Vegetables", "Exotic Fruits & Veggies",
       "Cuts & Sprouts", "Herbs & Seasonings"]
FRUIT = ["Fresh Fruits", "Organic Fruits & Vegetables", "Exotic Fruits & Veggies", "Cuts & Sprouts"]
SPICES = ["Masalas & Spices", "Organic Staples", "Cooking & Baking Needs"]
DAIRY = ["Dairy", "Dairy & Cheese"]
COMBO = r"\+|\bcombo\b|\bpack of\b.*\band\b|\beach\b"

RULES = [
    # ---- staples -------------------------------------------------------
    dict(query="onion", group="staple", subcats=VEG, include=[r"\bonions?\b"],
         exclude=[COMBO, r"spring|powder|flakes|paste|fried"],
         notes="Whole onions of any variety (red, white, sambar/small). Not spring onions, onion powder/flakes/paste or combos."),
    dict(query="tomato", group="staple", subcats=VEG, include=[r"\btomato(es)?\b"],
         exclude=[COMBO, r"cherry|puree|ketchup|sauce|paste|soup|powder|dried"],
         notes="Regular cooking tomatoes (hybrid, local, organic). Not cherry tomatoes, puree, ketchup, sauces or combos."),
    dict(query="potato", group="staple", subcats=VEG, include=[r"\bpotato(es)?\b"],
         exclude=[COMBO, r"sweet|chips|fries|wedges|flakes"],
         notes="Potatoes of any size including baby potatoes. Not sweet potato, chips, fries or combos."),
    dict(query="rice", group="staple", subcats=["Rice & Rice Products", "Organic Staples"],
         include=[r"\brice\b"],
         exclude=[COMBO, r"beaten|rawa|millet|\bkit\b|masala|flour|poha|flakes|puffed|murmura|bran|noodle|vermicelli|papad|rava|sooji|idli|dosa|batter|cake|vinegar|paper|mix|kheer|ready|instant|sevai"],
         notes="Uncooked rice grains of any variety (basmati, sona masoori, brown, ponni, red). Not rice flour, poha, puffed rice, rava, noodles, mixes or rice bran oil."),
    dict(query="salt", group="staple", subcats=["Salt, Sugar & Jaggery", "Organic Staples", "Masalas & Spices", "Cooking & Baking Needs"],
         include=[r"\bsalt\b"],
         exclude=[COMBO, r"\bblack\b|infused|rosemary|digestive|black salt|kala namak|chaat|celery|garlic|lemon|seasoning|herb|chilli|pepper|onion|truffle|smoked|flavou?r"],
         notes="Plain cooking/table salt: iodised, rock, sea, crystal, Himalayan pink, low-sodium. Not black salt (kala namak), flavoured salts, seasonings or combos."),
    dict(query="oil", group="staple", subcats=["Edible Oils & Ghee", "Oils & Vinegar", "Organic Staples"],
         include=[r"\boil\b"],
         exclude=[COMBO, r"citronella|black ?seed|castor|hair|skin|vinegar|ghee|truffle|infused|flavou?red|chilli|garlic|basil|rosemary|lemon|spray|dressing|essential"],
         notes="Any edible cooking oil (sunflower, groundnut, mustard, rice bran, olive, soyabean, coconut, blended, sesame/gingelly). Not vinegar, ghee, flavoured/infused oils, sprays or combos."),
    dict(query="sugar", group="staple", subcats=["Salt, Sugar & Jaggery", "Organic Staples", "Cooking & Baking Needs"],
         include=[r"\bsugar\b"],
         exclude=[COMBO, r"chai|misri|fondant|paste|low gi|herbal|diabet|coconut|atta|less calorie|free|substitute|stevia|sucralose|candy|icing|cube|syrup|sweetener|cinnamon|vanilla|decorat|sprinkle|coloured"],
         notes="Granulated white, brown, raw/demerara or sulphurless sugar. Not sugar-free sweeteners, icing sugar, cubes, candy, syrups, flavoured or decorating sugar."),
    dict(query="milk", group="staple", subcats=DAIRY, include=[r"\bmilk\b"],
         exclude=[COMBO, r"elaichi|tulsi|camel|dahi|ginger|haldi|turmeric|spread|fat\b|cocoa|malt|beverage|almond|soy|oat|coconut|chocolate|choco|flavou?r|shake|powder|condensed|badam|kesar|strawberry|mango|rose|coffee|cold|tea|butter ?milk|lassi|doodh shot|cookie|bar|kulfi|cream|cheese|paneer|curd|ghee|khoa|khova"],
         notes="Plain liquid dairy milk (toned, double toned, full cream, skimmed, cow, buffalo, UHT). Not plant milks, flavoured milks, milk powder, condensed milk or milk-based products."),
    dict(query="butter", group="staple", subcats=DAIRY, include=[r"\bbutter\b"],
         exclude=[COMBO, r"vegan|peanut|almond|cashew|nut|cocoa|shea|body|apple|milk|cookie|biscuit|garlic|herb|chicken|spread|popcorn|scotch|cake"],
         notes="Dairy table/cooking butter, salted or unsalted, including white butter. Not peanut/nut butters, garlic/herb butters, buttermilk, cookies or spreads."),
    dict(query="paneer", group="staple", subcats=DAIRY + ["Organic Staples"], include=[r"\bpaneer\b"],
         exclude=[COMBO, r"tofu|soy|tikka|masala|frozen|ready|makhani|kebab|kabab|bhurji|curry"],
         notes="Plain paneer (cottage cheese) blocks or cubes, including malai/low-fat. Not paneer tikka, ready-to-eat curries or combos."),
    dict(query="ginger", group="staple", subcats=VEG, include=[r"\bginger\b"],
         exclude=[COMBO, r"paste|powder|candy|tea|pickle|garlic|juice"],
         notes="Fresh ginger root (any grade, organic, peeled/chopped). Not ginger-garlic paste, powder, candy or combos."),
    dict(query="garlic", group="staple", subcats=VEG, include=[r"\bgarlic\b"],
         exclude=[COMBO, r"paste|powder|ginger|pickle|bread|flakes|sauce|chutney"],
         notes="Fresh garlic bulbs or peeled garlic. Not ginger-garlic paste, powder, flakes or combos."),
    dict(query="cumin", group="staple", subcats=["Masalas & Spices", "Organic Staples"],
         include=[r"\bcumin\b|\bjeera\b"],
         exclude=[COMBO, r"drop|bitter|kadu|black|shahi|kala|rice|jal ?jeera|masala|biscuit|digestive"],
         notes="Cumin (jeera) seeds or ground cumin. Not black/shahi cumin, jeera rice, jaljeera, masalas or combos."),
    dict(query="turmeric", group="staple", subcats=["Masalas & Spices", "Organic Staples"] + VEG,
         include=[r"\bturmeric\b|\bhaldi\b"],
         exclude=[COMBO, r"drink|mix|face|cream|latte|milk|capsule|tea|pickle|chilli|coriander"],
         notes="Turmeric (haldi) powder, whole dried or fresh root. Not turmeric lattes/milk, supplements, pickles or combos."),
    dict(query="wheat flour", group="staple", subcats=["Atta, Flours & Sooji", "Organic Staples"],
         include=[r"\batta\b|wheat flour|\bwheat\b.*\bflour\b"],
         exclude=[COMBO, r"maize|makka|\bdal\b|urad|masoor|powermix|sugar|control|barley|buckwheat|singhad|grain|low gi|diabetic|amaranth|quinoa|chana|moong|potato|plantain|banana|almond|coconut|tapioca|ragi|bajra|jowar|rice|multi|millet|maida|besan|gram|soya|corn|singhara|kuttu|rajgira|oats|gluten|bread|cake|dosa|idli|chakki fresh mix|sattu|instant"],
         notes="Whole-wheat atta or plain wheat flour (chakki, sharbati, organic). Not multigrain or millet attas, maida, besan, mixes or combos."),
    dict(query="curd", group="staple", subcats=DAIRY, include=[r"\bcurd\b|\bdahi\b|\byog(h)?urt\b"],
         exclude=[COMBO, r"peanut|coconut|dairy free|flavou?r|mango|strawberry|blueberry|fruit|drink|lassi|smoothie|frozen|berry|vanilla|honey|chocolate|mishti|sweet|raita|shrikhand|ice cream|bar|peach|mix"],
         notes="Plain curd/dahi or plain unsweetened yogurt (including plain Greek). Not flavoured or sweetened yogurts, drinks, raita or desserts."),
    dict(query="eggs", group="staple", subcats=["Eggs"], include=[r"\beggs?\b"],
         exclude=[COMBO, r"quail|duck"],
         notes="Hen eggs of any kind (white, brown, country, omega-enriched). Not quail/duck eggs."),
    dict(query="chicken", group="staple",
         subcats=["Sausages, Bacon & Salami", "Frozen Veggies & Snacks", "Marinades", "Pork & Other Meats", "Mutton & Lamb"],
         include=[r"\bchicken\b", r"curry cut|boneless|breast|thigh|drumstick|\blegs?\b|whole chicken|wings?|mince|keema|raw"],
         exclude=[COMBO, r"spicy|strips|sausage|salami|nugget|kebab|kabab|patty|ham|frankfurter|popcorn|finger|fries|ready|marinated|tikka|pizza|meatball|bacon|spread|soup|masala|seasoning|stock|cube|cooked|smoked|roast"],
         notes="Raw chicken pieces (curry cut, boneless, breast, thigh, drumstick, wings, mince, whole). Not sausages, salami, nuggets, kebabs, marinated or ready-to-cook items. The catalogue may have none."),
    dict(query="toor dal", group="staple", subcats=["Dals & Pulses", "Organic Staples"],
         include=[r"\btoor\b|\btur\b|\barhar\b|pigeon pea"],
         exclude=[COMBO, r"ready|instant|khichdi|mix|papad|fry|fried"],
         notes="Toor/tur/arhar dal (split pigeon peas), plain or oily. Not ready mixes, khichdi or combos."),
    dict(query="green chili", group="staple", subcats=VEG,
         include=[r"green chil+[iy]e?s?|hari mirch|chil+[iy]e?s? ?-? ?green"],
         exclude=[COMBO, r"sauce|pickle|paste|powder"],
         notes="Fresh green chillies of any variety. Not sauces, pickles, pastes or combos."),
    dict(query="lemon", group="staple", subcats=FRUIT + VEG, include=[r"\blemons?\b|\bnimbu\b"],
         exclude=[COMBO, r"juice|pickle|grass|squash|tea|cordial|salt|soda|leaves"],
         notes="Fresh lemons (any size, organic). Not lemon juice, pickles, lemongrass, squash or combos."),
    dict(query="ghee", group="staple", subcats=["Edible Oils & Ghee", "Dairy", "Dairy & Cheese", "Organic Staples"],
         include=[r"\bghee\b"],
         exclude=[COMBO, r"tadka|detox|vegan|palm|turmeric|brahmi|amla|vanaspati|dalda|biscuit|cookie|ladoo|laddu|sweet|mysore pak"],
         notes="Pure cow or buffalo ghee, any brand. Not vanaspati, ghee-based sweets or biscuits, or combos."),
    dict(query="honey", group="staple", include=[r"\bhoney\b"],
         exclude=[COMBO, r"curcumin|imbued|ashwagandha|turmeric|saffron|crab|cracker|marinade|soy|infused|clove|\bwith\b(?! no)|dry fruit|milkshake|protein|snack|cluster|taste of|sugar free|flavou?r|seeds|vanilla|cereal|oats|loops|\bnut|almond|lemon|ginger|tea|chilli|mustard|roasted|bar\b|cookie|flakes|muesli|granola|chips|candy|cake|syrup|cinnamon|comb|dip|sauce|glaze|chocolate|wafer|biscuit|drink|bread|yogurt|curd|jam|spread|vinegar|butter|cashew|apple|orange|rose|tulsi"],
         notes="Plain honey (any floral source, raw or processed). Not honey-flavoured foods, honey-lemon mixes, cereals or combos."),
    dict(query="carrot", group="staple", subcats=VEG, include=[r"\bcarrots?\b"],
         exclude=[COMBO, r"juice|halwa|cake|pickle|mix|beans|broccoli|beetroot|cucumber"],
         notes="Fresh carrots of any variety (orange, red/Delhi, baby, organic, chopped). Not juice, halwa, pickles or mixed-veg packs."),
    dict(query="cauliflower", group="staple", subcats=VEG, include=[r"\bcauliflower\b"],
         exclude=[COMBO, r"broccoli|carrot|rice|pickle|manchurian"],
         notes="Fresh cauliflower, whole or florets. Not cauliflower rice, pickles or combos."),
    # ---- spices and Indian names ---------------------------------------
    dict(query="garam masala", group="spice_indian", subcats=["Masalas & Spices", "Organic Staples"],
         include=[r"garam masala"], exclude=[COMBO, r"rice|drop"],
         notes="Garam masala, ground or whole. Not other masalas or combos."),
    dict(query="kasuri methi", group="spice_indian", subcats=["Masalas & Spices", "Organic Staples", "Cooking & Baking Needs"],
         include=[r"kasuri|kasoori|fenugreek leaves|methi leaves"],
         exclude=[COMBO, r"seeds?|powder|thepla|khakhra|mathri|puri|paratha|dana|whole"],
         notes="Dried fenugreek leaves (kasuri methi). Not fenugreek seeds or powder, fresh methi, snacks or combos."),
    dict(query="hing", group="spice_indian", subcats=["Masalas & Spices", "Organic Staples", "Cooking & Baking Needs"],
         include=[r"\bhing\b|asafoetida|heeng"],
         exclude=[COMBO, r"peda|goli|digestive|candy|pachak|hajmola"],
         notes="Asafoetida (hing), powder or compounded lump. Not digestive candies or combos."),
    dict(query="ajwain", group="spice_indian", subcats=["Masalas & Spices", "Organic Staples"],
         include=[r"ajwain|ajowan|carom"],
         exclude=[COMBO, r"paratha|biscuit|mathri|namkeen|digestive|candy"],
         notes="Ajwain (carom) seeds. Not snacks, digestives or combos."),
    dict(query="mustard seeds", group="spice_indian", subcats=["Masalas & Spices", "Organic Staples"],
         include=[r"mustard|\brai\b|sarson"],
         exclude=[COMBO, r"prawn|fish|oil|sauce|paste|kasundi|dijon|powder|dal\b|split"],
         notes="Whole mustard (rai/sarson) seeds, black or yellow. Not mustard oil, sauce, powder, split mustard or combos."),
    dict(query="curry leaves", group="spice_indian", subcats=VEG + ["Masalas & Spices", "Organic Staples"],
         include=[r"curry lea(f|ves)|kadi patta|kari patta"],
         exclude=[COMBO, r"rice|mix|powder|podi|chutney"],
         notes="Fresh or dried curry leaves. Not curry-leaf powders, chutneys or combos."),
    dict(query="red chili powder", group="spice_indian", subcats=["Masalas & Spices", "Organic Staples"],
         include=[r"chil+[iy]|mirch", r"powder"],
         exclude=[COMBO, r"idl[iy]|kulambu|green|flakes|peri|garlic|chaat|pav bhaji|sambar|rasam|tikka|biryani|chicken|fish|meat|curry|masala\b(?!.*kashmiri)"],
         notes="Red chilli (lal mirch) powder including Kashmiri and Byadgi chilli powder. Not green chilli powder, chilli flakes, blended masalas or combos."),
    dict(query="coriander powder", group="spice_indian", subcats=["Masalas & Spices", "Organic Staples"],
         include=[r"coriander|dhania", r"powder"],
         exclude=[COMBO, r"green|chilli|turmeric|cumin|jeera"],
         notes="Ground coriander (dhania) seed powder. Not green coriander-leaf powder, blends or combos."),
    dict(query="jaggery", group="spice_indian", subcats=["Salt, Sugar & Jaggery", "Organic Staples", "Cooking & Baking Needs"],
         include=[r"jaggery|\bgud\b|\bgur\b|vellam|bellam|panela"],
         exclude=[COMBO, r"chai|masala|kadha|kwath|immunity|chikki|candy|cookie|biscuit|bar\b|tea|cake|laddu|ladoo|peanut|sesame|\btil\b|dates|coffee"],
         notes="Jaggery (gud), block, cube or powder, including palm/coconut jaggery. Not jaggery sweets, snacks or combos."),
    dict(query="besan", group="spice_indian", subcats=["Atta, Flours & Sooji", "Organic Staples"],
         include=[r"\bbesan\b|gram flour|chickpea flour|chana flour"],
         exclude=[COMBO, r"ladoo|laddu|mix|ready|sev|bhujia|roasted"],
         notes="Besan (Bengal gram / chickpea flour). Not ready mixes, roasted gram flour or combos."),
    # ---- known hard cases (#30) -----------------------------------------
    dict(query="cilantro", group="hard_case", subcats=VEG,
         include=[r"coriander|cilantro|dhania"],
         exclude=[COMBO, r"seeds?|powder"],
         notes="Fresh coriander leaves (cilantro), whole or chopped. Not coriander seeds/powder or leafy-veg combos."),
    dict(query="coriander", group="hard_case", subcats=VEG + ["Masalas & Spices", "Organic Staples"],
         include=[r"coriander|dhania|cilantro"],
         exclude=[COMBO, r"chilli|turmeric|cumin|jeera|tamarind|\bdal\b|chutney|masala"],
         notes="Ambiguous in recipes, so any single-ingredient coriander product: fresh leaves, seeds or powder. Not blends, dhania dal or combos."),
    dict(query="cream", group="hard_case", subcats=DAIRY + ["Cooking & Baking Needs"],
         include=[r"\bcream\b|\bmalai\b"],
         exclude=[COMBO, r"ice cream|cheese|sour|coconut|powder|tartar|biscuit|onion|mushroom|cracker|wafer|soup|kulfi|frozen|dessert|cone|vanilla|chocolate|strawberry|butterscotch|mango|paneer|curd|dahi|milk|lassi|kesar|pista"],
         notes="Fresh dairy cream for cooking or whipping (fresh, cooking, whipping, low-fat cream, malai). Not ice cream, cream cheese, sour cream, coconut cream, whipping-cream powder or flavoured products."),
    dict(query="raw mango", group="hard_case", subcats=FRUIT + VEG,
         include=[r"raw mango|kairi|green mango"], exclude=[COMBO, r"pickle"],
         notes="Unripe raw mango, whole or diced. Not ripe dessert mangoes or pickles."),
    dict(query="mixed herbs", group="hard_case", subcats=["Masalas & Spices", "Cooking & Baking Needs", "Herbs & Seasonings", "Organic Staples"],
         include=[r"mixed herbs?|italian seasoning|italian herbs?|herbes de provence"],
         exclude=[COMBO, r"cheese|bread|cracker|chips|dip"],
         notes="Dried mixed herbs or Italian seasoning (including grinder bottles). Not single herbs, herb cheeses, breads or snacks."),
    dict(query="bread roll", group="hard_case", subcats=["Breads & Buns", "Gourmet Breads"],
         include=[r"\brolls?\b|\bbuns?\b|\bpav\b"],
         exclude=[COMBO, r"croissant|sweet|cream|cake|swiss|chocolate|spring"],
         notes="Savoury bread rolls: pav, burger/hot-dog buns, dinner rolls. Not sweet buns, croissants, cream rolls or bread+bun combos."),
    dict(query="lentils", group="hard_case", subcats=["Dals & Pulses", "Organic Staples"],
         include=[r"\bdal\b|\bdhal\b|lentils?|\bmasoor\b|\bmoong\b|\bmung\b|\btoor\b|\btur\b|\barhar\b|\burad\b|chana dal"],
         exclude=[COMBO, r"atta|rice|bellar|avare|ready|instant|khichdi|mix|papad|namkeen|fried|roasted|sprout|flour|besan|vadi|bori|soup|makhani|sambar|rajma|kabuli|chickpea|peas|beans|lobia|kulthi|horse gram|chips|snack"],
         notes="Any dry lentil/dal for cooking: masoor, moong, toor, urad, chana dal, whole or split. Not beans, chickpeas, peas, flours, snacks, ready mixes or combos."),
    dict(query="black pepper", group="hard_case", subcats=["Masalas & Spices", "Organic Staples", "Cooking & Baking Needs"],
         include=[r"black pepper|kali mirch|pepper ?- ?black|peppercorn|\bpepper\b"],
         exclude=[COMBO, r"drop|three|six|medley|white|green|cashew|chips|papad|sauce|cracker|cheese|chicken|seasoning|lemon|garlic|salt|red|bell|chilli|cayenne|pink|mixed|rasam"],
         notes="Black pepper, whole peppercorns or ground, including grinder bottles. Not white/green/pink pepper, pepper blends, lemon-pepper or combos."),
    dict(query="rolled oats", group="hard_case", subcats=["Cereals & Breakfast", "Breakfast Cereals", "Organic Staples"],
         include=[r"\boats\b"],
         exclude=[COMBO, r"energy|apricot|atta|flour|multigrain|cereal|flakes|corn|cheerios|masala|flavou?r|chocolate|honey|cookie|biscuit|bar\b|muesli|granola|mix|noodle|cake|tomato|veg|berry|apple|almond|cranberry|vanilla|bran|meal|drink|steel|saffron|kesar|fruit|nut|seed|millet|savoury|pancake|upma|dosa|idli|cheela|khichdi|porridge"],
         notes="Plain rolled, quick-cooking or instant oats. Not steel-cut oats, oat bran, flavoured or savoury oats, muesli, granola or oat snacks."),
    dict(query="mint leaves", group="hard_case", subcats=VEG + ["Masalas & Spices"],
         include=[r"\bmint\b|pudina"],
         exclude=[COMBO, r"chutney|rasam|seasoning|masala|tea|candy"],
         notes="Fresh mint (pudina) leaves, whole or chopped, or plain dried mint. Not chutney masala, rasam mix, seasonings or combos."),
    # ---- rarer items ------------------------------------------------------
    dict(query="saffron", group="rare", subcats=["Masalas & Spices", "Cooking & Baking Needs", "Organic Staples"],
         include=[r"saffron|kesar"],
         exclude=[COMBO, r"milk|badam|pista|mango|cream|kulfi|drink|elaichi|cardamom|rice|peda|sweet|syrup|tea|honey|almond|biscuit|cookie|essence|colou?r"],
         notes="Saffron (kesar) strands or powder. Not saffron-flavoured drinks, sweets, essences or combos."),
    dict(query="chickpeas", group="rare", subcats=["Dals & Pulses", "Organic Staples", "Tinned & Processed Food"],
         include=[r"chickpeas?|chikpea|kabuli|\bchole\b|garbanzo"],
         exclude=[COMBO, r"sattu|drink|\bdal\b|besan|flour|masala|roasted|ready|instant|namkeen|snack|chips|sprout|black|kala|hummus|green|brown|desi"],
         notes="White chickpeas (kabuli chana), dry or tinned. Not black/brown/desi chana, chana dal, besan, roasted chana, hummus or masalas."),
    dict(query="cardamom", group="rare", subcats=["Masalas & Spices", "Organic Staples", "Cooking & Baking Needs"],
         include=[r"cardamom|elaichi|elachi"],
         exclude=[COMBO, r"drop|chai|masala|black|\bbadi\b|tea|milk|biscuit|rusk|cookie|saffron|kesar|essence"],
         notes="Green cardamom (elaichi), whole pods or ground. Not black (badi) cardamom, cardamom tea or flavoured products."),
    dict(query="star anise", group="rare", subcats=["Masalas & Spices", "Organic Staples", "Cooking & Baking Needs"],
         include=[r"star anise|chakri phool|chakra phool|badiyan|badian"],
         exclude=[COMBO],
         notes="Whole star anise (chakri phool / badiyan). The catalogue may have none."),
    dict(query="cashew nuts", group="rare", subcats=["Dry Fruits", "Snacks, Dry Fruits, Nuts", "Organic Staples"],
         include=[r"cashew|kaju"],
         exclude=[COMBO, r"chatpata|crunchy|baked|toasted|garlic|burnt|roasted|salted|masala|flavou?r|pepper|chil+[iy]|honey|coated|cookie|biscuit|butter|bar\b|mix|trail|peri|cream|katli|barfi|chikki|sweet|almond|raisin|pista|nuts? &|cranberry|dates"],
         notes="Plain raw cashew nuts, whole or split (any grade). Not roasted, salted or flavoured cashews, mixes, sweets or combos."),
]


def load_products():
    with open(CSV_PATH, newline="", encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["ProductName"].strip()]


def acceptable_ids(rule, products):
    inc = [re.compile(p, re.I) for p in rule.get("include", [])]
    exc = [re.compile(p, re.I) for p in rule.get("exclude", [])]
    subcats = set(rule.get("subcats") or [])
    drop = set(rule.get("drop", []))
    ids = []
    for p in products:
        if p["ProductID"] in drop or p["Category"] not in FOOD_CATEGORIES:
            continue
        if subcats and p["SubCategory"] not in subcats:
            continue
        name = p["ProductName"]
        if all(r.search(name) for r in inc) and not any(r.search(name) for r in exc):
            ids.append(p["ProductID"])
    for extra in rule.get("extra", []):
        if extra not in ids:
            ids.append(extra)
    return ids


def build(products):
    queries = []
    for rule in RULES:
        queries.append({
            "query": rule["query"],
            "group": rule["group"],
            "acceptable": acceptable_ids(rule, products),
            "notes": rule["notes"],
        })
    assert len(queries) == 50 and len({q["query"] for q in queries}) == 50
    return queries


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--review", action="store_true", help="print sample labels per query")
    args = parser.parse_args()
    products = load_products()
    by_id = {p["ProductID"]: p for p in products}
    queries = build(products)
    if args.review:
        for q in queries:
            names = sorted({by_id[i]["ProductName"] for i in q["acceptable"]})
            print(f"\n[{q['query']}] {len(q['acceptable'])} acceptable; e.g. {names[:12]}")
        return
    existing = json.loads(BENCH_PATH.read_text()) if BENCH_PATH.exists() else {}
    existing["queries"] = queries
    BENCH_PATH.write_text(json.dumps(existing, indent=1, ensure_ascii=False) + "\n")
    print(f"wrote {len(queries)} queries to {BENCH_PATH}")


if __name__ == "__main__":
    main()

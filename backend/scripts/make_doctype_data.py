"""Generate the document-type TRAINING set (app/nlp/data/doctype_train.tsv) from vocabulary.

Run from backend/:  python -m scripts.make_doctype_data
Fixed seed -> reproducible. The TEST set (doctype_test.tsv) is hand-written separately.
"""

import csv
import random

from app.nlp.textutil import DATA

R = random.Random(42)
AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def price():
    return f"{R.randint(3, 400)}.{R.choice(['00', '50', '25', '75'])}"


def ar_num(n):
    return str(n).translate(AR_DIGITS) if R.random() < 0.6 else str(n)


POOLS = {
    "receipt": {
        "en": [
            lambda: R.choice(["CITY MARKET", "FRESH MART", "SUPER SAVE", "CORNER SHOP", "GREEN GROCER"]),
            lambda: f"{R.choice(['Bread', 'Milk 1L', 'Eggs x12', 'Rice 1kg', 'Sugar', 'Tea', 'Cheese', 'Apples'])} {price()}",
            lambda: f"{R.choice(['Bread', 'Water', 'Butter', 'Yogurt', 'Pasta', 'Oil'])} {price()}",
            lambda: f"{R.choice(['TOTAL', 'Total', 'Subtotal', 'Amount due'])} {price()} {R.choice(['EGP', 'LE', ''])}",
            lambda: R.choice(["VAT 14%", "Cash", "Change 0.50", "Card **** 4321", "Receipt No 10234"]),
            lambda: R.choice(["Thank you!", "Thank you for shopping", "Please come again", "No refunds without receipt"]),
            lambda: R.choice(["PHARMACY", "CAFE", "BOOKSHOP", "HARDWARE STORE", "RESTAURANT", "FUEL STATION", "ELECTRONICS"]),
            lambda: f"{R.randint(1, 4)} x {R.choice(['Coffee', 'Notebook', 'Battery', 'Shampoo', 'Ticket', 'Sandwich'])} {price()}",
            lambda: R.choice(["Paid by card", "Paid cash", "Invoice", "Date 12/05/2026 14:22", "Cashier: 3", "Items: 4"]),
        ],
        "ar": [
            lambda: R.choice(["سوبر ماركت المدينة", "فاتورة", "بقالة الحي", "فاتورة ضريبية"]),
            lambda: f"{R.choice(['خبز', 'لبن', 'بيض', 'أرز', 'سكر', 'شاي', 'جبنة'])} {ar_num(R.randint(5, 200))}",
            lambda: f"{R.choice(['الإجمالي', 'المجموع', 'إجمالي الفاتورة'])} {ar_num(R.randint(50, 900))} جنيه",
            lambda: R.choice(["نقدي", "الباقي", "ضريبة القيمة المضافة", "رقم الفاتورة ١٢٣٤"]),
            lambda: R.choice(["شكرا لزيارتكم", "نتشرف بزيارتكم", "لا يرد المبلغ"]),
            lambda: R.choice(["صيدلية", "مكتبة", "محطة بنزين", "مطعم", "محل أدوات منزلية"]),
            lambda: f"{R.choice(['مياه', 'عصير', 'كراسة', 'بطارية', 'شامبو', 'تذكرة'])} {ar_num(R.randint(5, 300))}",
            lambda: R.choice(["دفع نقدا", "دفع بالبطاقة", "عدد الأصناف ٣", "الكاشير ٢"]),
        ],
    },
    "menu": {
        "en": [
            lambda: R.choice(["MENU", "Menu", "Our Menu", "Breakfast Menu", "Today's Specials"]),
            lambda: R.choice(["Starters", "Main Dishes", "Drinks", "Desserts", "Sandwiches", "Salads"]),
            lambda: f"{R.choice(['Grilled chicken', 'Beef burger', 'Caesar salad', 'Lentil soup', 'Pancakes', 'Fresh juice', 'Espresso', 'Falafel wrap'])} {R.randint(20, 250)}",
            lambda: f"{R.choice(['Pizza margherita', 'Fried rice', 'Fish and chips', 'Chocolate cake', 'Mint tea'])} {R.randint(15, 300)} EGP",
            lambda: R.choice(["Served with fries", "Add cheese +10", "Vegetarian", "Spicy"]),
            lambda: R.choice(["Hot drinks", "Cold drinks", "Grills", "Pasta", "Kids menu", "Soups"]),
            lambda: f"{R.choice(['Cappuccino', 'Lemonade', 'Steak', 'Chicken wings', 'Tiramisu', 'Omelette', 'Hummus', 'Kofta'])} {R.randint(20, 300)}",
        ],
        "ar": [
            lambda: R.choice(["قائمة الطعام", "المنيو", "قائمة الإفطار", "عروض اليوم"]),
            lambda: R.choice(["المشروبات", "الحلويات", "أطباق رئيسية", "المقبلات", "السندوتشات"]),
            lambda: f"{R.choice(['فول', 'طعمية', 'كشري', 'شاورما', 'فتة', 'ملوخية', 'كباب', 'عصير مانجو', 'شاي', 'قهوة'])} {ar_num(R.randint(10, 200))} جنيه",
            lambda: f"{R.choice(['بيتزا', 'برجر', 'سلطة', 'شوربة عدس', 'أم علي'])} {ar_num(R.randint(20, 250))}",
            lambda: R.choice(["يقدم مع البطاطس", "حار", "نباتي"]),
            lambda: R.choice(["مشروبات ساخنة", "مشروبات باردة", "المشويات", "المكرونات", "وجبات الأطفال"]),
            lambda: f"{R.choice(['كابتشينو', 'ليمون', 'كفتة', 'فراخ', 'كنافة', 'بسبوسة', 'حمص', 'مكرونة'])} {ar_num(R.randint(10, 300))}",
        ],
    },
    "sign": {
        "en": [
            lambda: R.choice(["EMERGENCY EXIT", "EXIT", "NO SMOKING", "WET FLOOR", "PUSH", "PULL", "CLOSED", "OPEN", "TOILETS", "NO PARKING", "DANGER", "STAFF ONLY"]),
            lambda: R.choice(["Keep this door clear", "Keep door closed", "Do not enter", "Caution", "Watch your step", "Authorized personnel only"]),
            lambda: R.choice(["at all times", "Thank you", "Platform 4", "Gate B", "Lift out of order", "Fire assembly point"]),
            lambda: R.choice(["Reception", "Ground floor", "Waiting area", "Silence please", "Men", "Women", "Elevator", "Stairs", "Visitors", "Entrance"]),
            lambda: R.choice(["This way", "On the right", "First floor", "Use other door", "Please wait here", "Mind the gap"]),
        ],
        "ar": [
            lambda: R.choice(["مخرج الطوارئ", "ممنوع التدخين", "خطر", "مغلق", "مفتوح", "دورات المياه", "ممنوع الانتظار", "للعاملين فقط", "مخرج"]),
            lambda: R.choice(["ممنوع الوقوف أمام الباب", "احترس الأرضية مبللة", "ممنوع الدخول", "أغلق الباب", "انتبه لخطواتك"]),
            lambda: R.choice(["شكرا", "رصيف ٤", "البوابة ب", "المصعد معطل"]),
            lambda: R.choice(["الاستقبال", "الدور الأرضي", "صالة الانتظار", "رجال", "سيدات", "المصعد", "السلم", "المدخل", "الإدارة", "الطوارئ"]),
            lambda: R.choice(["من هنا", "على اليمين", "الدور الأول", "برجاء الانتظار", "يرجى الهدوء"]),
        ],
    },
    "medicine": {
        "en": [
            lambda: f"{R.choice(['Paracetamol', 'Ibuprofen', 'Amoxicillin', 'Aspirin', 'Omeprazole', 'Cetirizine'])} {R.choice([100, 200, 250, 400, 500])} mg",
            lambda: f"Take {R.randint(1, 2)} {R.choice(['tablet', 'tablets', 'capsule'])} every {R.choice([4, 6, 8, 12])} hours",
            lambda: R.choice(["Do not exceed the stated dose", "Keep out of reach of children", "Possible side effects: nausea", "Take after meals", "Consult your doctor"]),
            lambda: f"{R.choice(['20', '24', '30'])} film-coated tablets",
            lambda: f"EXP {R.randint(1, 12):02d}/{R.randint(2026, 2029)}",
            lambda: R.choice(["Dosage: adults 1 tablet", "Children under 12: ask a doctor", "Store below 25°C"]),
            lambda: R.choice(["Eye drops", "Nasal spray", "Cough syrup", "Skin cream", "Ointment", "Antibiotic", "Vitamin supplement", "Injection"]),
            lambda: f"{R.choice(['1 drop', '5 ml', '2 puffs', 'a thin layer', '1 sachet'])} {R.choice(['twice a day', 'every 6 hours', 'once daily', 'before sleep'])}",
            lambda: R.choice(["For external use only", "May cause drowsiness", "Shake well before use", "Discard after 4 weeks", "Do not use if allergic"]),
        ],
        "ar": [
            lambda: f"{R.choice(['باراسيتامول', 'إيبوبروفين', 'أموكسيسيلين', 'أسبرين'])} {ar_num(R.choice([100, 250, 500]))} ملغ",
            lambda: f"قرص واحد كل {ar_num(R.choice([6, 8, 12]))} ساعات",
            lambda: R.choice(["لا تتجاوز الجرعة المحددة", "يحفظ بعيدا عن متناول الأطفال", "الآثار الجانبية", "يؤخذ بعد الأكل", "استشر الطبيب"]),
            lambda: R.choice(["الجرعة للبالغين", "أقراص مغلفة", "يحفظ في درجة حرارة أقل من ٢٥"]),
            lambda: R.choice(["قطرة للعين", "بخاخ للأنف", "شراب للكحة", "كريم للجلد", "مرهم", "مضاد حيوي", "مكمل غذائي", "حقن"]),
            lambda: f"{R.choice(['نقطة واحدة', '٥ مل', 'طبقة رقيقة', 'كيس واحد'])} {R.choice(['مرتين يوميا', 'كل ٦ ساعات', 'مرة يوميا', 'قبل النوم'])}",
            lambda: R.choice(["للاستعمال الخارجي فقط", "قد يسبب النعاس", "يرج جيدا قبل الاستعمال", "لا يستخدم في حالة الحساسية"]),
        ],
    },
    "product_label": {
        "en": [
            lambda: R.choice(["ORANGE JUICE", "MANGO NECTAR", "WHOLE MILK", "Olive Oil", "Strawberry Yogurt", "Wheat Crackers", "Peanut Butter"]),
            lambda: R.choice(["100% Natural", "No Sugar Added", "Low fat", "Gluten free", "Organic"]),
            lambda: f"{R.choice(['Volume', 'Net wt', 'Net weight'])}: {R.choice(['1 L', '250 ml', '500 g', '750 ml', '200 g'])}",
            lambda: f"{R.choice(['Expiry', 'Best before', 'Use by'])}: {R.randint(1, 28):02d}/{R.randint(1, 12):02d}/{R.randint(2026, 2028)}",
            lambda: R.choice(["Ingredients: water, sugar, citric acid", "Nutrition facts per 100 ml", "Energy 45 kcal", "Contains nuts", "Keep refrigerated"]),
            lambda: R.choice(["Mineral water", "Biscuits", "Canned tuna", "Honey", "Cheese spread", "Chocolate bar", "Rice", "Pasta", "Coffee beans"]),
            lambda: R.choice(["Product of Egypt", "Made in Italy", "Store in a cool dry place", "Allergens: milk, wheat", "No preservatives", "Natural spring water"]),
        ],
        "ar": [
            lambda: R.choice(["عصير مانجو", "عصير برتقال", "حليب كامل الدسم", "زيت زيتون", "زبادي فراولة"]),
            lambda: R.choice(["طبيعي ١٠٠٪", "بدون سكر مضاف", "قليل الدسم", "خالي من الجلوتين"]),
            lambda: f"{R.choice(['الحجم', 'الوزن الصافي'])}: {ar_num(R.choice([250, 500, 750, 1]))} {R.choice(['مل', 'جم', 'لتر'])}",
            lambda: f"{R.choice(['صالح حتى', 'تاريخ الانتهاء'])} {ar_num(R.randint(1, 28))}/{ar_num(R.randint(1, 12))}/{ar_num(R.randint(2026, 2028))}",
            lambda: R.choice(["المكونات: ماء، سكر", "القيمة الغذائية لكل ١٠٠ مل", "يحفظ في الثلاجة"]),
            lambda: R.choice(["مياه معدنية", "بسكويت", "تونة", "عسل", "جبنة", "شوكولاتة", "أرز", "بن"]),
            lambda: R.choice(["إنتاج مصر", "يحفظ في مكان جاف", "بدون مواد حافظة", "طبيعية"]),
        ],
    },
    "document": {
        "en": [
            lambda: R.choice(["Chapter 3: The River", "Chapter One", "Dear Mr. Hassan,", "Introduction", "Part II"]),
            lambda: R.choice([
                "The morning was quiet when Sara reached the old bridge.",
                "We are pleased to inform you that your application was accepted.",
                "The history of the city goes back more than two thousand years.",
                "She opened the window and looked at the empty street below.",
                "Please find attached the report for the last quarter.",
                "In this chapter we discuss the main causes of the problem.",
            ]),
            lambda: R.choice([
                "Nobody else was there.",
                "Yours sincerely,",
                "The results are shown in the next section.",
                "He did not answer for a long time.",
                "Thank you for your cooperation.",
            ]),
            lambda: R.choice([
                "Dear customer,", "Best regards,", "Minutes of the meeting", "Abstract", "Summary of the study",
                "Once upon a time there was a king.", "The committee agreed on the proposal.",
                "The data was collected over two years.", "I am writing to request a meeting.",
            ]),
        ],
        "ar": [
            lambda: R.choice(["الفصل الأول: البداية", "عزيزي الأستاذ أحمد،", "مقدمة", "الجزء الثاني"]),
            lambda: R.choice([
                "خرج أحمد من البيت في الصباح الباكر ومشى إلى المدرسة مع صديقه علي.",
                "يسعدنا أن نخبركم بأنه تم قبول طلبكم.",
                "يعود تاريخ المدينة إلى أكثر من ألفي عام.",
                "فتحت النافذة ونظرت إلى الشارع الهادئ.",
                "نرفق لكم التقرير الخاص بالربع الأخير.",
            ]),
            lambda: R.choice(["كان عدد الطلاب في الفصل ثلاثين طالبا.", "وتفضلوا بقبول فائق الاحترام،", "ولم يجب لفترة طويلة."]),
            lambda: R.choice([
                "تحية طيبة وبعد،", "السيد المدير", "محضر الاجتماع", "ملخص الدراسة", "في قديم الزمان كان هناك ملك.",
                "وافقت اللجنة على الاقتراح.", "تم جمع البيانات على مدى عامين.", "أكتب إليكم لطلب موعد.",
            ]),
        ],
    },
}


def sample(label: str) -> str:
    lang = R.choice(["en", "ar"])
    pool = POOLS[label][lang]
    n = R.randint(2, min(5, len(pool) + 1))
    return "\\n".join(R.choice(pool)() for _ in range(n))  # literal \n keeps one row per line


def main():
    rows = [(lab, sample(lab)) for lab in POOLS for _ in range(150)]
    R.shuffle(rows)
    with open(DATA / "doctype_train.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["label", "text"])
        w.writerows(rows)
    print(f"wrote {len(rows)} rows")


if __name__ == "__main__":
    main()

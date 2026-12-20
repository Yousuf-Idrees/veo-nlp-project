"""Generate labelled VEO-style receipts (EN + AR) to adapt the CORD-trained CRF to our domain.

CORD-v2 receipts are Indonesian/English with prices like "75,000"; VEO also sees receipts like
"Bread 15.00" and Arabic receipts ("سكر ٥٠ / الإجمالي ١٨٢ جنيه"). These synthetic receipts
(fixed seed) are ADDED to CORD's 800 training receipts. Test receipts are written separately.

Run from backend/:  python -m scripts.make_receipt_data
Writes app/nlp/data/veo_receipts_train.jsonl (same format as cord_*.jsonl).
"""

import json
import random

from app.nlp.textutil import DATA

R = random.Random(11)
AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")

EN_STORES = ["CITY MARKET", "FRESH MART", "CORNER SHOP", "BAKERY HOUSE", "PHARMACY PLUS", "CAFE NILE",
             "BOOK STOP", "QUICK FUEL", "GREEN GROCER", "TECH ZONE", "SNACK BAR"]
EN_ITEMS = ["Bread", "Milk", "Eggs", "Rice", "Sugar", "Tea", "Coffee", "Water", "Juice", "Cheese", "Butter",
            "Yogurt", "Apples", "Bananas", "Chicken", "Pasta", "Oil", "Soap", "Shampoo", "Batteries",
            "Notebook", "Pen", "Vitamin C", "Bandages", "Cough syrup", "Croissant", "Latte", "Cola",
            "Popcorn", "Ticket", "Sandwich", "Chocolate bar", "Tissues", "Tomatoes", "Onions"]
EN_SIZES = ["1L", "0.5L", "1kg", "2kg", "500g", "250 ml", "x6", "x12", "1 L"]
AR_STORES = ["سوبر ماركت المدينة", "محل الأمانة", "بقالة النور", "صيدلية الشفاء", "مخبز الأمل", "فاتورة رقم ٥٥٢"]
AR_ITEMS = ["خبز", "لبن", "بيض", "أرز", "سكر", "شاي", "قهوة", "مياه", "عصير", "جبنة", "زبدة", "زبادي",
            "تفاح", "موز", "فراخ", "مكرونة", "زيت", "صابون", "شامبو", "شيبسي", "بسكويت", "عيش", "فول", "طعمية"]
AR_SIZES = ["١ لتر", "٢ كيلو", "٥٠٠ جم", "كيلو"]


def money(v: float, decimals: bool, arabic_digits: bool) -> str:
    s = f"{v:.2f}" if decimals else str(int(round(v)))
    return s.translate(AR_DIGITS) if arabic_digits else s


def words(text: str, label: str) -> list[list[str]]:
    return [[w, label] for w in text.split()]


def receipt(lang: str) -> list[list[list[str]]]:
    ar = lang == "ar"
    decimals = (not ar) or R.random() < 0.3
    ar_digits = ar and R.random() < 0.7
    lines = [words(R.choice(AR_STORES if ar else EN_STORES), "O")]
    if R.random() < 0.4:
        lines.append(words(R.choice(["Date 12/05/2026 14:22", "Receipt No 10234", "Cashier: 3"]) if not ar
                           else R.choice(["التاريخ ١٢/٠٥/٢٠٢٦", "رقم الفاتورة ١٢٣٤"]), "O"))
    total = 0.0
    for name in R.sample(AR_ITEMS if ar else EN_ITEMS, R.randint(2, 6)):
        price = R.choice([R.randint(5, 300), R.randint(5, 300) + R.choice([0.5, 0.25, 0.75])])
        if not decimals:
            price = float(int(price))
        total += price
        line = words(name, "ITEM")
        r = R.random()
        if r < 0.2:
            line += words(R.choice(AR_SIZES if ar else EN_SIZES), "ITEM")  # size stays part of the item
        elif r < 0.35 and not ar:
            line = words(f"{R.randint(2, 4)} x", "QTY") + line
        line += words(money(price, decimals, ar_digits), "PRICE")
        lines.append(line)
    if R.random() < 0.4:
        key = "المجموع الفرعي" if ar else R.choice(["SUBTOTAL", "Subtotal", "Sub Total"])
        lines.append(words(key, "O") + words(money(total, decimals, ar_digits), "SUBTOTAL"))
        if R.random() < 0.5:
            tax = round(total * 0.14, 2)
            lines.append(words("ضريبة" if ar else "VAT 14%", "O") + words(money(tax, decimals, ar_digits), "TAX"))
            total += tax
    key = R.choice(["الإجمالي", "المجموع"]) if ar else R.choice(["TOTAL", "Total", "Amount due"])
    tail = words(R.choice(["جنيه", ""]) if ar else R.choice(["EGP", "LE", ""]), "O")
    lines.append(words(key, "O") + words(money(total, decimals, ar_digits), "TOTAL") + tail)
    if R.random() < 0.3:
        paid = (total // 50 + 1) * 50
        lines.append(words("نقدي" if ar else "CASH", "O") + words(money(paid, decimals, ar_digits), "CASH"))
        lines.append(words("الباقي" if ar else "CHANGE", "O") + words(money(paid - total, decimals, ar_digits), "CHANGE"))
    if R.random() < 0.5:
        lines.append(words(R.choice(["شكرا لزيارتكم", "نتشرف بزيارتكم"]) if ar
                           else R.choice(["Thank you!", "Please come again"]), "O"))
    return [ln for ln in lines if ln]


def main():
    rows = [{"lines": receipt(lang)} for lang in ("en", "ar") for _ in range(200)]
    path = DATA / "veo_receipts_train.jsonl"
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"wrote {len(rows)} receipts -> {path.name}")


if __name__ == "__main__":
    main()

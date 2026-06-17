"""
generate_sample_data.py — produce a large, realistic transactions CSV with a
controllable error rate. Used to test chunking and the recommendation engine
at scale.

Usage:
    python generate_sample_data.py --rows 3000 --error-rate 0.12 \
        --out sample_data/transactions_large.csv
"""
import argparse
import random

import pandas as pd
from faker import Faker

fake = Faker()

# country -> (ISO-ish label, valid national phone length, valid first digits)
COUNTRY_PHONE = {
    "India": (10, "6789"),
    "Singapore": (8, "689"),
    "United States": (10, "23456789"),
    "United Kingdom": (10, "7"),
    "Australia": (9, "4"),
    "United Arab Emirates": (9, "5"),
    "Germany": (11, "15"),
    "Japan": (10, "789"),
}
PAYMENT_MODES = ["upi", "credit_card", "debit_card", "netbanking", "paypal", "cash", "wallet", "cod"]
PRODUCTS = ["Wireless Mouse", "USB-C Cable", "Laptop Stand", "Keyboard", "Webcam",
            "Headphones", "Charger", "Power Bank", "Stylus", "SD Card", "Tripod", "Adapter"]


def valid_phone(country):
    length, firsts = COUNTRY_PHONE[country]
    return random.choice(firsts) + "".join(random.choice("0123456789") for _ in range(length - 1))


def make_row(order_id, countries):
    country = random.choice(countries)
    qty = random.randint(1, 5)
    price = round(random.uniform(5, 3000), 2)
    dt = fake.date_time_between(start_date="-180d", end_date="now")
    return {
        "order_id": order_id,
        "order_datetime": dt.strftime("%Y-%m-%d %H:%M:%S"),
        "customer_name": fake.name(),
        "phone": valid_phone(country),
        "country": country,
        "product_id": f"P-{random.randint(1, 999):03d}",
        "product_name": random.choice(PRODUCTS),
        "quantity": qty,
        "unit_price": price,
        "amount": round(qty * price, 2),
        "payment_mode": random.choice(PAYMENT_MODES),
    }


def corrupt(row):
    """Inject exactly one realistic error into a row."""
    kind = random.choice(
        ["short_phone", "bad_date", "missing_payment", "bad_payment", "neg_amount", "missing_id"]
    )
    if kind == "short_phone":
        row["phone"] = row["phone"][:-random.randint(1, 3)]
    elif kind == "bad_date":
        row["order_datetime"] = fake.date_time_between(start_date="-180d").strftime("%B %d %Y")
    elif kind == "missing_payment":
        row["payment_mode"] = ""
    elif kind == "bad_payment":
        row["payment_mode"] = random.choice(["bitcoin", "emi", "crypto", "voucher"])
    elif kind == "neg_amount":
        row["amount"] = -abs(row["amount"])
    elif kind == "missing_id":
        row["order_id"] = ""
    return row


def generate(rows, error_rate, countries, out_path, seed=42):
    random.seed(seed)
    Faker.seed(seed)
    records = []
    for i in range(rows):
        row = make_row(1000 + i, countries)
        if random.random() < error_rate:
            row = corrupt(row)
        records.append(row)
    # inject a few duplicate order_ids
    for _ in range(max(1, rows // 200)):
        records.append(dict(random.choice(records[:50])))
    df = pd.DataFrame(records)
    df.to_csv(out_path, index=False)
    print(f"Wrote {len(df)} rows to {out_path} "
          f"(~{int(error_rate * 100)}% errors, {len(countries)} countries)")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--rows", type=int, default=3000)
    p.add_argument("--error-rate", type=float, default=0.12)
    p.add_argument("--countries", type=int, default=6)
    p.add_argument("--out", default="sample_data/transactions_large.csv")
    a = p.parse_args()
    chosen = list(COUNTRY_PHONE.keys())[: a.countries]
    generate(a.rows, a.error_rate, chosen, a.out)

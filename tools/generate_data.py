#!/usr/bin/env python
"""Generate FICTIONAL raw data for the Example Logistics Co. Power BI demo.

Python 3.8+, standard library only. Fixed seed -> byte-identical output.
Usage:  python tools/generate_data.py
Writes under <repo>/data/ (raw/orders, raw/labour, master). See docs/DATA_CONTRACT.md.
"""
import csv
import datetime as dt
import os
import random

SEED = 20261130
START = dt.date(2024, 12, 1)
END = dt.date(2026, 11, 30)          # extract date
TARGET_ORDERS = 40000
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

WAREHOUSES = [
    ("WH-A", "North DC", 0.45),
    ("WH-B", "East DC", 0.30),
    ("WH-C", "South DC", 0.25),
]
CARRIERS = [
    ("CAR-P", "Swiftline Freight", 0.35),
    ("CAR-Q", "Harborway Express", 0.25),
    ("CAR-R", "Meridian Haulage", 0.25),
    ("CAR-S", "Pinecrest Logistics", 0.15),
]
REASONS = [  # name, group, weight for late orders
    ("Carrier late", "External", 0.28),
    ("Stock short", "Supply", 0.22),
    ("Picking backlog", "Internal", 0.22),
    ("Address issue", "Customer", 0.12),
    ("System downtime", "Internal", 0.16),
]
CUST_NAMES = [
    "Bluebird Retail", "Maple & Main Stores", "Cedar Grove Market", "Northwind Trading",
    "Sunrise Grocers", "Alder Home Goods", "Riverstone Supply", "Greenfield Mart",
    "Copperline Wholesale", "Juniper Living", "Oakridge Outfitters", "Starlight Electronics",
    "Willow Pharmacy Group", "Harvest Table Foods", "Blue Harbor Online", "Pinnacle Sports",
    "Lakeside Hardware", "Silverleaf Beauty", "Ironwood Tools", "Meadowbrook Pets",
    "Crestview Fashion", "Tidewater Toys", "Summit Office Supply", "Orchard Lane Kitchens",
    "Lantern Books & Gifts",
]
SEGMENTS = ["Retail", "Wholesale", "E-commerce"]
HOLIDAYS_PER_YEAR = [
    ((1, 1), "New Year Day"), ((2, 17), "Founders Day"), ((4, 14), "Spring Break Day 1"),
    ((4, 15), "Spring Break Day 2"), ((6, 3), "Company Anniversary"), ((7, 28), "Summer Day"),
    ((10, 13), "Autumn Day"), ((12, 5), "Team Day"), ((12, 25), "Year-End Day"),
]
SEASON = {1: 0.95, 2: 0.92, 3: 0.97, 4: 0.95, 5: 1.0, 6: 0.98, 7: 0.98, 8: 1.0,
          9: 1.0, 10: 1.05, 11: 1.25, 12: 1.35}
WH_VARIANTS = ["{c}", " {c} ", "{l}", "{u}"]   # filled below per code


def build_holidays():
    out = {}
    for y in (2024, 2025, 2026):
        for (m, d), name in HOLIDAYS_PER_YEAR:
            day = dt.date(y, m, d)
            if dt.date(2024, 12, 1) <= day <= dt.date(2026, 12, 31):
                assert day.weekday() != 6, day
                out[day] = name
    return out


HOLIDAYS = build_holidays()


def is_workday(d):
    return d.weekday() != 6 and d not in HOLIDAYS


def add_wd(d, k):
    one = dt.timedelta(days=1)
    while k > 0:
        d += one
        if is_workday(d):
            k -= 1
    return d


def wchoice(rng, items):
    """items: list of (value, weight) -> value."""
    r = rng.random() * sum(w for _, w in items)
    acc = 0.0
    for v, w in items:
        acc += w
        if r < acc:
            return v
    return items[-1][0]


def fmt_date(d, wh):
    if d is None:
        return ""
    if wh == "WH-A":
        return "%02d/%02d/%04d" % (d.day, d.month, d.year)
    return d.isoformat()


def fmt_units(rng, v):
    if v >= 1000 and rng.random() < 0.35:
        return "{:,}".format(v)
    return v


def wh_code_variant(rng, code):
    if rng.random() >= 0.07:
        return code
    letter = code[-1]
    return rng.choice([" %s " % code, "wh" + letter.lower(), "WH_" + letter])


def write_csv(path, header, rows, bom=False):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        if bom:
            f.write("\ufeff")
        w = csv.writer(f, lineterminator="\r\n")
        w.writerow(header)
        w.writerows(rows)


def main():
    rng = random.Random(SEED)
    days = []
    d = START
    while d <= END:
        days.append(d)
        d += dt.timedelta(days=1)
    work_days = [x for x in days if is_workday(x)]

    # growth: ~3% over the period, Saturday half volume
    def expected(day, wh_w):
        t = (day - START).days / 730.0
        return wh_w * SEASON[day.month] * (1 + 0.03 * t) * (0.5 if day.weekday() == 5 else 1.0)

    raw_sum = sum(expected(x, w) for x in work_days for _, _, w in WAREHOUSES)
    base = TARGET_ORDERS / raw_sum

    # ---- 1. orders (attributes except ship info) ----
    cust_items = []
    for i in range(len(CUST_NAMES)):
        cust_items.append(("CUST-%03d" % (i + 1), 1.0 / (i + 1) ** 0.6))
    carrier_items = [(c, w) for c, _, w in CARRIERS]
    reason_items = [(r, w) for r, _, w in REASONS]

    orders = []
    seq = 0
    daily_n = {}
    for day in work_days:
        for wh, _, w in WAREHOUSES:
            e = base * expected(day, w)
            n = max(1, int(round(e + rng.gauss(0, 1) * (e ** 0.5) * 0.5)))
            daily_n[(day, wh)] = n
            for _ in range(n):
                seq += 1
                r = rng.random()
                if r < 0.85:
                    u = rng.randint(5, 300)
                elif r < 0.97:
                    u = rng.randint(300, 900)
                else:
                    u = rng.randint(1000, 2500)
                orders.append({
                    "no": "SO-%06d" % seq, "wh": wh, "cust": wchoice(rng, cust_items),
                    "od": day, "pd": add_wd(day, 2), "carrier": wchoice(rng, carrier_items),
                    "uo": u, "us": u, "sd": None, "reason": "", "k": 1,
                })

    # ---- 2. lateness plan per warehouse x order-month (stratified counts) ----
    groups = {}
    for o in orders:
        groups.setdefault((o["wh"], o["od"].year, o["od"].month), []).append(o)
    story_cut = dt.date(2026, 8, 25)
    for key, grp in groups.items():
        wh, y, m = key
        story = (wh == "WH-B" and y == 2026 and m == 8)
        p = rng.uniform(0.040, 0.050)
        if story:
            pool_story = [o for o in grp if o["od"] <= story_cut]
            pool_rest = [o for o in grp if o["od"] > story_cut]
            late = rng.sample(pool_story, int(round(0.25 * len(pool_story))))
            late += rng.sample(pool_rest, int(round(p * len(pool_rest))))
            story_ids = set(o["no"] for o in late if o["od"] <= story_cut)
        else:
            late = rng.sample(grp, int(round(p * len(grp))))
            story_ids = set()
        late_ids = set(o["no"] for o in late)
        for o in grp:
            if o["no"] in late_ids:
                o["k"] = wchoice(rng, [(3, 0.6), (4, 0.3), (5, 0.1)])
                if o["no"] in story_ids:
                    if rng.random() < 0.90:
                        o["carrier"] = "CAR-Q"
                    if o["carrier"] == "CAR-Q" and rng.random() < 0.88:
                        o["reason"] = "Carrier late"
                    else:
                        o["reason"] = wchoice(rng, reason_items)
                else:
                    o["reason"] = wchoice(rng, reason_items)
            else:
                o["k"] = wchoice(rng, [(0, 0.05), (1, 0.60), (2, 0.35)])

    # ---- 3. ship dates, short shipments ----
    for o in orders:
        sd = add_wd(o["od"], o["k"])
        if sd > END:
            o["sd"] = None
            o["us"] = 0
            o["reason"] = ""
            continue
        o["sd"] = sd
        if rng.random() < 0.03:
            o["us"] = max(1, int(o["uo"] * rng.uniform(0.5, 0.95)))
            if o["us"] >= o["uo"]:
                o["us"] = o["uo"] - 1 if o["uo"] > 1 else o["uo"]
            if not o["reason"]:
                o["reason"] = wchoice(rng, [("Stock short", 0.85), ("Picking backlog", 0.10),
                                            ("Address issue", 0.05)])

    # ---- 4. raw order files ----
    files = {}
    for o in orders:
        fk = (o["wh"], "%04d-%02d" % (o["od"].year, o["od"].month))
        wh = o["wh"]
        row = [o["no"], wh_code_variant(rng, wh),
               o["cust"] + ("  " if rng.random() < 0.05 else (" " if rng.random() < 0.03 else "")),
               fmt_date(o["od"], wh), fmt_date(o["pd"], wh), fmt_date(o["sd"], wh),
               o["carrier"], fmt_units(rng, o["uo"]), fmt_units(rng, o["us"]), o["reason"]]
        files.setdefault(fk, []).append(row)
    keys = sorted(files)
    bom_keys = set(rng.sample(keys, 6))
    header = ["Order No", "Wh Code", "Customer Code", "Order Date", "Promised Date",
              "Ship Date", "Carrier Code", "Units Ordered", "Units Shipped", "Short Reason"]
    for fk in keys:
        rows = files[fk]
        for _ in range(int(round(len(rows) * 0.01))):
            src = rows[rng.randrange(len(rows))]
            rows.insert(rng.randrange(len(rows) + 1), list(src))
        write_csv(os.path.join(DATA, "raw", "orders", "%s_%s.csv" % fk), header, rows,
                  bom=fk in bom_keys)

    # ---- 5. labour ----
    rate = {"WH-A": 48.0, "WH-B": 44.0, "WH-C": 42.0}
    lab = []
    for day in work_days:
        for wh, _, _ in WAREHOUSES:
            picks = int(daily_n[(day, wh)] * rng.uniform(8, 12))
            hours = picks / (rate[wh] * rng.uniform(0.92, 1.08))
            lab.append([day.isoformat(), wh, "%.1f" % hours, picks])
    write_csv(os.path.join(DATA, "raw", "labour", "labour_hours.csv"),
              ["Date", "Wh Code", "Labour Hours", "Picks"], lab)

    # ---- 6. master ----
    m = os.path.join(DATA, "master")
    write_csv(os.path.join(m, "warehouses.csv"), ["Wh Code", "Warehouse Name"],
              [[c, n] for c, n, _ in WAREHOUSES])
    write_csv(os.path.join(m, "customers.csv"), ["Customer Code", "Customer Name", "Segment"],
              [[c, CUST_NAMES[i], SEGMENTS[(i * 7) % 3]] for i, (c, _) in enumerate(cust_items)])
    write_csv(os.path.join(m, "carriers.csv"), ["Carrier Code", "Carrier Name"],
              [[c, n] for c, n, _ in CARRIERS])
    write_csv(os.path.join(m, "short_reasons.csv"), ["Short Reason", "Reason Group"],
              [[n, g] for n, g, _ in REASONS])
    write_csv(os.path.join(m, "holidays.csv"), ["Holiday Date", "Holiday Name"],
              [[k.isoformat(), HOLIDAYS[k]] for k in sorted(HOLIDAYS)])

    print("order files:", len(keys), "| orders:", len(orders), "| labour rows:", len(lab))


if __name__ == "__main__":
    main()

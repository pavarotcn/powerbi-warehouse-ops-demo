# Data contract: Example Logistics Co. raw files

All data is **fictional**, produced by `tools/generate_data.py` (Python 3.8+, stdlib only, fixed seed `20261130`; re-running gives byte-identical files). Currency/money: none. Extract date: **2026-11-30**. Order Dates run **2024-12-01 .. 2026-11-30** (24 months).

## 1. File inventory

| Path | Count | Grain |
|---|---|---|
| `data/raw/orders/{WH}_{YYYY-MM}.csv` | 72 (3 WH x 24 months) | one row per order line export; `{WH}` is `WH-A`/`WH-B`/`WH-C`, `{YYYY-MM}` = month of **Order Date** |
| `data/raw/labour/labour_hours.csv` | 1 | one row per warehouse per operating day |
| `data/master/warehouses.csv` | 1 | one row per warehouse |
| `data/master/customers.csv` | 1 | one row per customer (25) |
| `data/master/carriers.csv` | 1 | one row per carrier (4) |
| `data/master/short_reasons.csv` | 1 | one row per reason (5) |
| `data/master/holidays.csv` | 1 | one row per company holiday |

Total size ~3 MB. All files: UTF-8, comma-delimited, CRLF line endings, header row, fields quoted only when they contain a comma. **6 order files start with a UTF-8 BOM** (`EF BB BF`); the rest do not. Which files is not documented; the query must tolerate both (Power Query `Csv.Document(..., [Encoding=65001])` strips the BOM; a BOM left in would corrupt the first header `Order No`).

## 2. Order files (`data/raw/orders/`)

Columns (all text on import; types below are the **target** types after cleaning):

| Column | Target type | Raw format and mess |
|---|---|---|
| `Order No` | text | `SO-000001` .. `SO-0xxxxx`, globally unique per order across all files. **Dedupe key.** |
| `Wh Code` | text | See 2.1 |
| `Customer Code` | text | `CUST-001`..`CUST-025`; ~8% have 1-2 trailing spaces. Trim. |
| `Order Date` | date | Format depends on warehouse, see 2.2. Never blank. Never a Sunday or company holiday. |
| `Promised Date` | date | Same format as Order Date in that file. Never blank. Already supplied (see rule 3.1). |
| `Ship Date` | date | Same format. **Blank = not shipped as of extract date.** |
| `Carrier Code` | text | `CAR-P`, `CAR-Q`, `CAR-R`, `CAR-S` (clean). Never blank. |
| `Units Ordered` | whole number | Integer, or text with thousands separator, e.g. `"1,200"` (quoted in CSV because of the comma) in a minority of rows with value >= 1,000. Strip `,` then convert. |
| `Units Shipped` | whole number | Same text issue. Shipped orders: `<= Units Ordered`. Unshipped orders (Ship Date blank): `0`. |
| `Short Reason` | text | Blank or one of the 5 reasons in `short_reasons.csv`. Filled **iff** the order is late or short-shipped (see 3.5). Always blank when not shipped. |

### 2.1 Wh Code variants
Canonical codes: `WH-A`, `WH-B`, `WH-C`. In ~7% of rows (any warehouse) the code is written as a variant: with surrounding spaces (` WH-B `), lower-case without separator (`whb`), or underscore (`WH_B`). Cleaning rule: trim, remove `-`/`_`, upper-case, then map `WHA`->`WH-A` etc. (or equivalently: take the last letter). The file name always carries the canonical code and agrees with the row (after cleaning).

### 2.2 Date formats
- `WH-A` files: `dd/mm/yyyy` (e.g. `01/03/2025` = 1 March 2025).
- `WH-B` and `WH-C` files: `yyyy-mm-dd`.
Parse per file (or per row by pattern) with an explicit culture/format. Do not rely on locale auto-detect.

### 2.3 Duplicates
~1% of rows in each file are **exact duplicate rows** (re-exported lines, identical in every column, inserted at a random position in the same file). Duplicates are always within the same file. Dedupe on `Order No` (keep one). After dedupe every `Order No` is unique.

### 2.4 Other facts
- A row sits in the file of its **Order Date** month, so `Ship Date` may fall in a later month (never earlier than Order Date). Ship Date is never after the extract date.
- Ship Date is always a working day (not Sunday, not company holiday). Ship Date can equal Order Date.
- Orders only exist on working days Mon-Sat excluding company holidays (Saturday volume is about half of a weekday).
- Seasonality: Nov/Dec are the peak months. WH-A is the biggest warehouse (~45% of orders), WH-B ~30%, WH-C ~25%.

## 3. Business rules (definitions the model must implement)

**3.1 Working day** = any day that is not a Sunday and not listed in `holidays.csv`. Saturday is a working day.
**Promised Date** = Order Date + 2 working days: count forward from the day after Order Date; the 2nd working day reached is the promise. Example: order Fri 2025-03-07 -> Sat 03-08 = 1, (Sun skipped), Mon 03-10 = 2 -> promised Mon 2025-03-10. **Saturday is a working day**; only Sunday and company holidays are skipped. (The raw column already holds this; the model may recompute it as a check, and the two must agree for every row.)
**3.2 Shipped** = Ship Date is not blank.
**3.3 On time** = shipped AND Ship Date <= Promised Date.
**3.4 Late** = shipped AND Ship Date > Promised Date. Unshipped orders are neither on time nor late (they are backlog).
**3.5 Short-shipped** = shipped AND Units Shipped < Units Ordered. `Short Reason` is filled iff the order is late or short-shipped (if both, the reason describes the lateness).
**3.6 SLA %** = on-time shipped orders / shipped orders, attributed to the **month of Ship Date** (not Order Date), after dedupe.
**3.7 OTIF** = shipped AND on time AND Units Shipped = Units Ordered. OTIF % = OTIF orders / shipped orders in the same Ship Date month.
**3.8 Backlog on day D** = count of orders with Order Date <= D AND (Ship Date blank OR Ship Date > D). (Orders with a blank Ship Date stay in backlog through the extract date.)
**3.9 Picks per labour hour** = sum(Picks) / sum(Labour Hours) from the labour file over the selected period / warehouse.

Fiscal calendar = calendar year. Date dimension should cover 2024-12-01 .. 2026-12-31 at least; vs-last-year is only available from 2025-12 onwards (LY blank before that).

## 4. Labour file (`data/raw/labour/labour_hours.csv`)

| Column | Type | Notes |
|---|---|---|
| `Date` | date | `yyyy-mm-dd`, one row per warehouse per working day (Mon-Sat, excluding company holidays) from 2024-12-01 to 2026-11-30 |
| `Wh Code` | text | Clean canonical codes |
| `Labour Hours` | decimal | 1 decimal place, total labour hours that day |
| `Picks` | whole number | Pick lines done that day |

Labour is synthetic and **not reconcilable to the order lines** (picks are generated from that day's order count x 8-12 lines, not from units). Use it only for productivity (Picks / Labour Hours). Roughly 41-48 picks per hour.

## 5. Master files (`data/master/`, all clean)

| File | Columns | Notes |
|---|---|---|
| `warehouses.csv` | `Wh Code`, `Warehouse Name` | WH-A North DC, WH-B East DC, WH-C South DC |
| `customers.csv` | `Customer Code`, `Customer Name`, `Segment` | Segment in Retail/Wholesale/E-commerce; codes have no trailing spaces here |
| `carriers.csv` | `Carrier Code`, `Carrier Name` | CAR-P Swiftline Freight, CAR-Q Harborway Express, CAR-R Meridian Haulage, CAR-S Pinecrest Logistics |
| `short_reasons.csv` | `Short Reason`, `Reason Group` | Carrier late, Stock short, Picking backlog, Address issue, System downtime. Group is External/Supply/Internal/Customer |
| `holidays.csv` | `Holiday Date` (`yyyy-mm-dd`), `Holiday Name` | "Company holidays" (fictional), 20 rows from 2024-12-05 to 2026-12-25 (2 in Dec 2024, 9 in 2025, 9 in 2026). None falls on a Sunday. |

## 6. The story the report should reveal

- Normal state: every warehouse has a monthly SLA % of roughly **94-97%**.
- **WH-B (East DC), Ship month 2026-08**: SLA drops to about **78-79%**. At least 60% of that month's late WH-B orders (by **Ship Date** month, same as SLA) have Short Reason **Carrier late** with carrier **CAR-Q (Harborway Express)**; the cause is a carrier problem, not the warehouse's own picking.
- WH-B in 2025-08 is normal (about 95%), so the vs-last-year view must show the gap. WH-A and WH-C are normal throughout.
- The report should answer: *which warehouse missed SLA, when, and why*, drilling Warehouse -> Short Reason -> Carrier.

## 7. Edge cases planted on purpose

- **Month-end carry-over:** orders placed on the last day(s) of a month that ship on the 1st working day of the next month. They are counted in the **ship** month for SLA, but belong to the order month for order counts and for the file they live in.
- **Pre-holiday orders:** orders placed on the day before a company holiday; the promise skips the holiday (e.g. order Mon 2025-06-02: Tue 3 June is a holiday, so Wed 4 June = 1 and Thu 5 June = 2, promise is 2025-06-05; do not assume +2 calendar days).
- **Unshipped orders** (blank Ship Date) only occur for Order Dates close to the extract date and form the open backlog at 2026-11-30.
- Same-day shipping (Ship Date = Order Date) occurs in a few percent of orders.
- Orders with Units as text (`"1,200"`), duplicates, BOM files, and WH-code/customer-code messiness as listed in section 2.

## 8. Expected cleaning steps (summary for Power Query)

1. Folder combine of `data/raw/orders/*.csv` (UTF-8, tolerate BOM), promote headers; keep source file name.
2. Trim + canonicalise `Wh Code`; trim `Customer Code`.
3. Parse the three date columns with the format that matches the warehouse (A: `dd/mm/yyyy`; B/C: ISO).
4. Convert Units columns: remove `,`, then to whole number.
5. Remove duplicates on `Order No`.
6. Treat blank `Ship Date` as null (not shipped); blank `Short Reason` as null.

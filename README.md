# Warehouse Operations: SLA analysis in Power BI

A Power BI project (Power Query, star schema, DAX, 3-page report) that finds out **which warehouse missed its delivery SLA, when, and why**. Built on fictional data.

## The business question and the answer

**Question:** Example Logistics Co. runs three distribution centres. Which one missed its ship-on-time SLA, and what caused it?

**Answer:**

- **East DC (WH-B) fell to 78.9% SLA in August 2026**, against 95.1% in August 2025 (the target is 95%). The other two warehouses stayed normal all year.
- **81% of that month's late orders (86 of 106) are "Carrier late" on one carrier, CAR-Q (Harborway Express).** Late orders for every other reason stayed at last year's level (16 vs 15), so the warehouse's own picking and stock were not the cause.
- **Recommendation:** raise the August service failure with CAR-Q, and move East DC volume to another carrier when CAR-Q's on-time rate drops. Fixing East DC's internal process would not have recovered this month.

## The report

![Overview: KPI cards, SLA trend against last year and the 95% target](docs/screenshots/01-overview.png)
*Page 1, Overview: headline KPIs and the monthly SLA trend against last year and target, with the August 2026 dip marked in red and a one-line insight strip.*

![SLA deep dive: warehouse, late reason and carrier breakdown](docs/screenshots/02-sla-deep-dive.png)
*Page 2, SLA deep dive: SLA by warehouse for the last 12 months (Dec-2025 to Nov-2026), then the late reasons and carrier behind the dip.*

![Backlog and productivity: weekly flow, backlog and picks per labour hour](docs/screenshots/03-backlog-productivity.png)
*Page 3, Backlog and productivity: weekly orders against shipments (intake never beat output by more than 79 orders in any of 104 full weeks; the 79 is the start-up week while the backlog fills from empty, and after it the largest gap is 24), open backlog and picks per labour hour.*

## What this demonstrates

| Skill | Where to look |
|---|---|
| **Power Query cleaning of messy exports**: 72 monthly CSVs combined, byte-order marks, mixed date formats per file, inconsistent warehouse codes, text numbers like `"1,200"`, duplicate rows | [docs/power-query.md](docs/power-query.md) |
| **Star schema**: two fact tables, five dimensions, one inactive relationship used on purpose | [docs/data-model.md](docs/data-model.md) |
| **DAX time intelligence with partial-period guards**: same-period-last-year, MTD/YTD, point-in-time backlog and rolling averages that stay honest when the calendar runs past the data | [docs/dax-measures.md](docs/dax-measures.md) |
| **Report design and storytelling**: three pages that move from "is there a problem" to "where" to "why", with conditional colour against the target | the screenshots above |

## How it fits together

```mermaid
flowchart LR
    A["Raw CSVs<br/>72 order files, labour, master data"] --> B["Power Query<br/>combine, clean, dedupe, flag"]
    B --> C["Star schema<br/>facts and dimensions"]
    C --> D["DAX measures<br/>SLA, OTIF, vs LY, backlog"]
    D --> E["Report<br/>3 pages"]
```

```mermaid
erDiagram
    Date ||--o{ Orders : "Ship Date - active"
    Date ||--o{ Orders : "Order Date - inactive"
    Date ||--o{ Labour : "Date"
    Warehouse ||--o{ Orders : "Wh Code"
    Warehouse ||--o{ Labour : "Wh Code"
    Customer ||--o{ Orders : "Customer Code"
    Carrier ||--o{ Orders : "Carrier Code"
    ShortReason ||--o{ Orders : "Short Reason"
```

## How to open it

1. Install a recent **Power BI Desktop** (Windows).
2. Clone or download this repository.
3. Open `WarehouseOps.pbip` in Power BI Desktop.
4. Go to **Home > Transform data > Edit parameters**, set `DataFolder` to the full path of the `data` folder in your clone (for example `C:\repos\powerbi-warehouse-ops-demo\data`), and click OK.
5. Click **Refresh**.

PBIP stores the model and report as plain text (TMDL and JSON), so a git diff shows exactly which DAX or M line changed.

To regenerate the raw files, run `python tools/generate_data.py` (Python 3.8+, standard library only, fixed seed, so the output is identical every time). The file formats and business rules are in the [data contract](docs/DATA_CONTRACT.md).

## Repository layout

```
WarehouseOps.pbip              project entry point
WarehouseOps.SemanticModel/    model as TMDL: tables, relationships, DAX, Power Query M
WarehouseOps.Report/           report as PBIR: 3 pages, theme, report-level measures
data/raw/orders/               72 messy order exports (3 warehouses x 24 months)
data/raw/labour/               daily labour hours and picks
data/master/                   warehouses, customers, carriers, reasons, holidays
docs/                          data contract, DAX, Power Query, data model, screenshots
tools/generate_data.py         regenerates all data
```

## How the numbers were checked

The key figures were recomputed independently from the raw CSV files in Python, without using the model's logic. Every DAX figure checked matched: de-duplicated order count, SLA % overall and per warehouse per month, and the August 2026 East DC result.

## All data is fictional

Company, warehouses, customers, carriers and every number are generated by `tools/generate_data.py`. Nothing here comes from a real business.

## Known limitations

- Needs **Power BI Desktop**; the project has not been published to the Power BI service.
- Some measures (the weekly flow `Orders (week)` and `Shipped (week)`, chart titles and a few display and colour helpers) are report-level measures, so they exist only in this report and not in the semantic model.
- The 7-day backlog average counts **calendar days**, not working days.
- Data starts on 2024-12-01, so the backlog in the first week climbs from zero, and last-year comparisons start in December 2025.

---

Built by Pavarot Chanok. Released under the [MIT License](LICENSE).

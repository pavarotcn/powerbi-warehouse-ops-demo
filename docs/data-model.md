# Data model

A star schema with two fact tables (`Orders`, `Labour`) sharing three dimensions, plus a hidden `Holidays` table that only feeds the Date table. Measures sit in an empty `_Measures` table. All relationships are many-to-one, single direction, from fact to dimension.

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

## Tables

| Table | Type | Grain (one row per) | Key |
|---|---|---|---|
| `Orders` | Fact | customer order, after de-duplication | `Order No` (unique) |
| `Labour` | Fact | warehouse per working day | `Date` + `Wh Code` |
| `Date` | Dimension | calendar day, 2024-12-01 to 2026-12-31 | `Date` (marked as date table) |
| `Warehouse` | Dimension | warehouse (3) | `Wh Code` |
| `Customer` | Dimension | customer (25) | `Customer Code` |
| `Carrier` | Dimension | carrier (4) | `Carrier Code` |
| `Short Reason` | Dimension | late or short reason (5) | `Short Reason` |
| `Holidays` | Helper, hidden | company holiday (20) | `Holiday Date`; no relationship, read by the Date query |
| `_Measures` | Measure home | none (no data) | none |

Fact and key columns are hidden; users work with measures and dimension attributes only.

## Relationships

| From (many) | To (one) | Active |
|---|---|---|
| `Orders[Ship Date]` | `Date[Date]` | **Yes** |
| `Orders[Order Date]` | `Date[Date]` | No |
| `Orders[Wh Code]` | `Warehouse[Wh Code]` | Yes |
| `Orders[Customer Code]` | `Customer[Customer Code]` | Yes |
| `Orders[Carrier Code]` | `Carrier[Carrier Code]` | Yes |
| `Orders[Short Reason]` | `Short Reason[Short Reason]` | Yes |
| `Labour[Date]` | `Date[Date]` | Yes |
| `Labour[Wh Code]` | `Warehouse[Wh Code]` | Yes |

## Why two date relationships

An order has two meaningful dates, and the business questions need both:

- **Ship Date (active).** SLA % is defined by the month an order was *shipped*. Making this the active relationship means every SLA measure, and any chart with a date on the axis, works without extra DAX.
- **Order Date (inactive).** Order volume belongs to the month the order was *placed*. The `Orders` and `Units Ordered` measures switch to it with `USERELATIONSHIP(Orders[Order Date], 'Date'[Date])`.

A model can have only one active path between two tables, so the second one is kept inactive and activated per measure. This is also why a month-end order counts in one month for volume and in the next month for SLA, and why `Orders` and `Shipped Orders` should not be compared month by month.

Orders that have not shipped have a blank Ship Date. They do not join to any date, so they never appear in SLA numbers. They appear only in `Backlog`, which ignores the date filter and works from the dates directly (see [dax-measures.md](dax-measures.md)).

## The Date table

Built in Power Query (see [power-query.md](power-query.md)). Besides year, quarter and month columns (with sort-by columns so months sort in calendar order), it carries `Is Holiday`, `Is Working Day` and `Has Data`. `Has Data` is true up to the last Order Date and is what the `Data End Date` helper measure reads.

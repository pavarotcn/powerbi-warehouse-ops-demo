# DAX measures

All measures live in the `_Measures` table (no data, display folders `1 Volume` to `6 Helpers`), plus the report-level measures defined in the report itself. The DAX below is copied from the model files (`WarehouseOps.SemanticModel/definition/tables/_Measures.tmdl`) and the report file (`WarehouseOps.Report/definition/reportExtensions.json`).

**Reading guide.** Counts of orders come in two flavours on purpose: by **Order Date** (`Orders`, `Units Ordered`) and by **Ship Date** (everything SLA related). A month-end order belongs to the order month for volume and to the ship month for SLA. See [data-model.md](data-model.md).

## 1 Volume

### Orders

Count of orders by Order Date (uses the inactive Orders[Order Date] relationship via USERELATIONSHIP), after de-duplication. Not comparable month by month with Shipped Orders, which is counted by Ship Date.

```dax
Orders = CALCULATE(COUNTROWS(Orders), USERELATIONSHIP(Orders[Order Date], 'Date'[Date]))
```

Format: `#,0`

**Why it is written this way.** `Orders` is counted by Order Date through the inactive relationship, whereas `Shipped Orders` uses the active Ship Date relationship. Do not compare them month by month.

### Shipped Orders

Count of shipped orders (Ship Date not blank), by Ship Date. Not comparable month by month with Orders, which is counted by Order Date (month-end orders ship in the next month).

```dax
Shipped Orders = SUM(Orders[Is Shipped])
```

Format: `#,0`

### Units Ordered

Total units ordered, by Order Date (uses the inactive Order Date relationship). Not comparable month by month with Units Shipped, which is by Ship Date; use Unit Fill Rate % for a like-for-like ratio.

```dax
Units Ordered = CALCULATE(SUM(Orders[Units Ordered]), USERELATIONSHIP(Orders[Order Date], 'Date'[Date]))
```

Format: `#,0`

### Units Shipped

Total units shipped, by Ship Date (active relationship). Unshipped orders carry 0 units. Not comparable month by month with Units Ordered, which is by Order Date.

```dax
Units Shipped = SUM(Orders[Units Shipped])
```

Format: `#,0`

### Unit Fill Rate %

Unit fill rate on shipped orders, by Ship Date = Units Shipped / Units Ordered of the same shipped orders.

```dax
Unit Fill Rate % = DIVIDE(SUM(Orders[Units Shipped]), CALCULATE(SUM(Orders[Units Ordered]), Orders[Is Shipped] = 1))
```

Format: `0.0%`

## 2 SLA

### On-time Orders

Shipped orders with Ship Date <= Promised Date, by Ship Date.

```dax
On-time Orders = SUM(Orders[OnTime Flag])
```

Format: `#,0`

### Late Orders

Shipped orders with Ship Date > Promised Date, by Ship Date. Unshipped orders are not late (they are backlog).

```dax
Late Orders = SUM(Orders[Late Flag])
```

Format: `#,0`

### Carrier-late Orders

Late orders whose Short Reason is "Carrier late", by Ship Date.

```dax
Carrier-late Orders = CALCULATE([Late Orders], 'Short Reason'[Short Reason] = "Carrier late")
```

Format: `#,0`

### Carrier-late Share

Share of late orders whose Short Reason is "Carrier late" = Carrier-late Orders / Late Orders.

```dax
Carrier-late Share = DIVIDE([Carrier-late Orders], [Late Orders])
```

Format: `0.0%`

### OTIF Orders

OTIF orders: shipped, on time and Units Shipped = Units Ordered, by Ship Date.

```dax
OTIF Orders = SUM(Orders[OTIF Flag])
```

Format: `#,0`

### SLA %

SLA % = On-time Orders / Shipped Orders, attributed to the Ship Date month.

```dax
SLA % = DIVIDE([On-time Orders], [Shipped Orders])
```

Format: `0.0%`

### OTIF %

OTIF % = OTIF Orders / Shipped Orders, attributed to the Ship Date month.

```dax
OTIF % = DIVIDE([OTIF Orders], [Shipped Orders])
```

Format: `0.0%`

### SLA Target

SLA target: 95% of shipped orders on time.

```dax
SLA Target = 0.95
```

Format: `0.0%`

### SLA Status Colour

Hex colour for conditional formatting, compared on SLA % rounded to 0.1% (as displayed): green when >= target, amber when within 2 pp below target, red otherwise; blank when no shipped orders.

```dax
SLA Status Colour =
VAR Sla = ROUND([SLA %], 3)
VAR Target = [SLA Target]
RETURN
    SWITCH(
        TRUE(),
        ISBLANK([SLA %]), BLANK(),
        Sla >= Target, "#1E8E3E",
        Sla >= Target - 0.02, "#F2A900",
        "#D93025"
    )
```

Format: text

**Why it is written this way.** Used for conditional formatting. It rounds to 0.1% first so the colour matches the number shown on the card (a value displayed as 95.0% is not red because it is really 94.96%).

## 3 Time Intelligence

### SLA % MTD

SLA % month-to-date. The date context is first capped at Data End Date, so with no date filter it returns the month-to-date of the last month with data. Blank for periods that start after the data end.

```dax
SLA % MTD =
VAR DataEnd = [Data End Date]
RETURN
    IF(
        MIN('Date'[Date]) <= DataEnd,
        CALCULATE(
            CALCULATE([SLA %], DATESMTD('Date'[Date])),
            KEEPFILTERS('Date'[Date] <= DataEnd)
        )
    )
```

Format: `0.0%`

**Why it is written this way.** Month-to-date on a calendar that runs to Dec-2026 while data stops at 2026-11-30 would otherwise include empty days. The inner `DATESMTD` builds the month-to-date range; the outer `KEEPFILTERS('Date'[Date] <= DataEnd)` intersects it with the data end instead of replacing it. The `IF` returns blank for periods that start after the data end.

### SLA % YTD

SLA % year-to-date (calendar year, Ship Date calendar). The date context is first capped at Data End Date. Blank for periods that start after the data end.

```dax
SLA % YTD =
VAR DataEnd = [Data End Date]
RETURN
    IF(
        MIN('Date'[Date]) <= DataEnd,
        CALCULATE(
            CALCULATE([SLA %], DATESYTD('Date'[Date])),
            KEEPFILTERS('Date'[Date] <= DataEnd)
        )
    )
```

Format: `0.0%`

**Why it is written this way.** Same pattern as MTD with `DATESYTD`.

### SLA % LY

SLA % for the same period last year (SAMEPERIODLASTYEAR over the dates in context capped at Data End Date). Blank unless the last-year period has the same number of dates as this year's (so partial years, Q4 2025, the grand total and months before Dec 2025 are blank).

```dax
SLA % LY =
VAR DataEnd = [Data End Date]
VAR TYDates = FILTER(VALUES('Date'[Date]), 'Date'[Date] <= DataEnd)
VAR LYDates = CALCULATETABLE(SAMEPERIODLASTYEAR('Date'[Date]), TYDates)
RETURN
    IF(
        NOT ISEMPTY(TYDates) && COUNTROWS(LYDates) = COUNTROWS(TYDates),
        CALCULATE([SLA %], REMOVEFILTERS('Date'), LYDates)
    )
```

Format: `0.0%`

**Why it is written this way.** A same-period-last-year comparison is only honest when both periods have the same number of days. `SAMEPERIODLASTYEAR` on a partial period (for example a year that stops at the data end) happily returns a full last year, which would compare 11 months with 12. The guard compares `COUNTROWS(LYDates)` with `COUNTROWS(TYDates)` and returns blank on a mismatch. `TYDates` is capped at `Data End Date` so empty future dates do not count. `REMOVEFILTERS('Date')` then swaps the current date filter for the last-year dates.

### SLA vs LY (pp)

SLA % minus SLA % LY, in percentage points (e.g. -16.2 = 16.2 pp below last year). Blank if either side is blank.

```dax
SLA vs LY (pp) =
VAR Sla = [SLA %]
VAR SlaLY = [SLA % LY]
RETURN
    IF(NOT ISBLANK(Sla) && NOT ISBLANK(SlaLY), (Sla - SlaLY) * 100)
```

Format: `+0.0" pp";-0.0" pp";0.0" pp"`

### Orders LY

Orders (by Order Date) for the same period last year (SAMEPERIODLASTYEAR over the dates in context capped at Data End Date). Blank unless the last-year period has the same number of dates as this year's (so partial years, Q4 2025, the grand total and months before Dec 2025 are blank).

```dax
Orders LY =
VAR DataEnd = [Data End Date]
VAR TYDates = FILTER(VALUES('Date'[Date]), 'Date'[Date] <= DataEnd)
VAR LYDates = CALCULATETABLE(SAMEPERIODLASTYEAR('Date'[Date]), TYDates)
RETURN
    IF(
        NOT ISEMPTY(TYDates) && COUNTROWS(LYDates) = COUNTROWS(TYDates),
        CALCULATE([Orders], REMOVEFILTERS('Date'), LYDates)
    )
```

Format: `#,0`

**Why it is written this way.** Same guard as SLA % LY: blank unless last year's period has the same number of dates.

### Orders vs LY %

Growth of Orders vs the same period last year = (Orders - Orders LY) / Orders LY, with this year capped at Data End Date. Blank whenever Orders LY is blank.

```dax
Orders vs LY % =
VAR DataEnd = [Data End Date]
VAR OrdersLY = [Orders LY]
VAR OrdersTY = CALCULATE([Orders], KEEPFILTERS('Date'[Date] <= DataEnd))
RETURN
    IF(NOT ISBLANK(OrdersLY), DIVIDE(OrdersTY - OrdersLY, OrdersLY))
```

Format: `+0.0%;-0.0%;0.0%`

## 4 Backlog

### Backlog

Snapshot: open orders at the end of the LAST date in context D (capped at Data End Date): Order Date <= D and (Ship Date blank or Ship Date > D). On a month or year it shows the closing backlog, not an average. Works on a single day; keeps warehouse/customer/carrier filters. Blank for periods after the data end.

```dax
Backlog =
VAR DataEnd = [Data End Date]
VAR D = MIN(MAX('Date'[Date]), DataEnd)
RETURN
    IF(
        MIN('Date'[Date]) <= DataEnd,
        CALCULATE(
            COUNTROWS(Orders),
            REMOVEFILTERS('Date'),
            Orders[Order Date] <= D,
            ISBLANK(Orders[Ship Date]) || Orders[Ship Date] > D
        )
    )
```

Format: `#,0`

**Why it is written this way.** Backlog is a snapshot (a stock), not a flow, so it cannot be a simple sum over a period. The measure takes the last date `D` in context and counts orders placed on or before `D` that have not shipped by `D`. `REMOVEFILTERS('Date')` is needed because the date table filters Ship Date (active relationship), and a backlog order is by definition not shipped yet. Warehouse, customer and carrier filters still apply. On a month it shows the month-end value.

### Backlog 7-day Avg

Average of the daily Backlog snapshot over the 7 calendar days ending on the last date in context (capped at Data End Date); days with no open orders count as 0. Ignores month/year filters on the Date table so the first days of a month look back into the previous month. Blank for periods after the data end.

```dax
Backlog 7-day Avg =
VAR DataEnd = [Data End Date]
VAR LastDay = MIN(MAX('Date'[Date]), DataEnd)
RETURN
    IF(
        MIN('Date'[Date]) <= DataEnd,
        CALCULATE(
            AVERAGEX(VALUES('Date'[Date]), COALESCE([Backlog], 0)),
            DATESINPERIOD('Date'[Date], LastDay, -7, DAY)
        )
    )
```

Format: `#,0.0`

**Why it is written this way.** Smooths the day-to-day noise of the snapshot. `DATESINPERIOD` creates the 7 calendar days ending on the last date in context; it overrides the month filter, so on the 1st of a month the window reaches back into the previous month. `COALESCE(..., 0)` counts days with no open orders as 0 rather than skipping them. It uses calendar days, not working days.

### Backlog Avg (period)

Average of the daily Backlog snapshot over all calendar dates in context up to Data End Date; days with no open orders count as 0. Use for a month or year average (Backlog itself is the closing snapshot).

```dax
Backlog Avg (period) =
VAR DataEnd = [Data End Date]
RETURN
    AVERAGEX(
        FILTER(VALUES('Date'[Date]), 'Date'[Date] <= DataEnd),
        COALESCE([Backlog], 0)
    )
```

Format: `#,0.0`

## 5 Productivity

### Picks

Total pick lines from the labour file.

```dax
Picks = SUM(Labour[Picks])
```

Format: `#,0`

### Labour Hours

Total labour hours from the labour file.

```dax
Labour Hours = SUM(Labour[Labour Hours])
```

Format: `#,0.0`

### Picks per Labour Hour

Picks per labour hour = sum(Picks) / sum(Labour Hours) over the selected period and warehouse.

```dax
Picks per Labour Hour = DIVIDE([Picks], [Labour Hours])
```

Format: `#,0.0`

## 6 Helpers

### Data End Date

Last date with data (= last Order Date in Orders; 2026-11-30 in the demo data), read from 'Date'[Has Data]. Every time-intelligence and backlog measure caps its dates here, so empty future dates never distort totals.

```dax
Data End Date = CALCULATE(MAX('Date'[Date]), REMOVEFILTERS('Date'), 'Date'[Has Data] = TRUE())
```

Format: `yyyy-mm-dd`

**Why it is written this way.** The calendar runs to 2026-12-31 but data ends 2026-11-30. This single helper reads the last date with data, and every time-intelligence and backlog measure caps its dates there. That is the 'partial-period guard' in one place.

## Report-level

### SLA Below Target

SLA % only for months more than 2 pp below the 95% target; used to mark the dip in red on the Overview trend.

```dax
SLA Below Target =
VAR v = [SLA %]
RETURN IF(NOT ISBLANK(v) && v < [SLA Target] - 0.02, v)
```

Format: `0.0%`

### SLA vs LY display

Same value as SLA vs LY (pp), shown with an arrow and a true minus sign.

```dax
SLA vs LY display = [SLA vs LY (pp)]
```

Format: `"▲ +"0.0" pp";"▼ −"0.0" pp";0.0" pp"`

### SLA vs LY Colour

Green when SLA is at or above last year, amber when up to 2 pp below, red when more than 2 pp below.

```dax
SLA vs LY Colour =
VAR d = [SLA vs LY (pp)]
RETURN SWITCH(TRUE(), ISBLANK(d), BLANK(), d >= 0, "#1E8E3E", d >= -2, "#F2A900", "#D93025")
```

Format: text

### Title Late by Reason

Dynamic chart title showing the warehouse and ship month picked in the slicers.

```dax
Title Late by Reason =
VAR wh = SELECTEDVALUE(Warehouse[Warehouse Name], "all warehouses")
VAR ym = SELECTEDVALUE('Date'[Year Month])
VAR mth = IF(ISBLANK(ym), "all months", FORMAT(DATE(VALUE(LEFT(ym, 4)), VALUE(RIGHT(ym, 2)), 1), "mmm-yyyy"))
RETURN "Late orders by reason: " & wh & ", " & mth
```

Format: text

### Title Late by Carrier

Dynamic chart title showing the warehouse and ship month picked in the slicers.

```dax
Title Late by Carrier =
VAR wh = SELECTEDVALUE(Warehouse[Warehouse Name], "all warehouses")
VAR ym = SELECTEDVALUE('Date'[Year Month])
VAR mth = IF(ISBLANK(ym), "all months", FORMAT(DATE(VALUE(LEFT(ym, 4)), VALUE(RIGHT(ym, 2)), 1), "mmm-yyyy"))
RETURN "Late orders by carrier: " & wh & ", " & mth
```

Format: text

### PLH Month

Picks per Labour Hour for the calendar month, shown only on the month's last day so a date axis gets one point per month.

```dax
PLH Month =
VAR D = MAX('Date'[Date])
RETURN IF(D = EOMONTH(D, 0), CALCULATE([Picks per Labour Hour], DATESBETWEEN('Date'[Date], EOMONTH(D, -1) + 1, D)))
```

Format: `#,0.0`

### SLA Target line

SLA Target (95%) shown only where SLA % has a value, so the target line does not run into empty months.

```dax
SLA Target line = IF(NOT ISBLANK([SLA %]), [SLA Target])
```

Format: `0.0%`

### Orders (week)

Orders received (by Order Date) in the 7 days ending on the date in context. Blank for a partial first or last week.

```dax
Orders (week) =
VAR D = MAX('Date'[Date])
VAR LastData = CALCULATE(MAX(Orders[Order Date]), REMOVEFILTERS())
VAR W = DATESINPERIOD('Date'[Date], D, -7, DAY)
RETURN IF(COUNTROWS(W) = 7 && D <= LastData, CALCULATE([Orders], REMOVEFILTERS('Date'), W))
```

Format: `#,0`

**Why it is written this way.** Blank for a partial week (fewer than 7 days of data), so the chart does not show a misleading dip in the first or last week. This is a report-level measure, defined in the report file rather than the model.

### Shipped (week)

Orders shipped (by Ship Date) in the 7 days ending on the date in context. Blank for a partial first or last week.

```dax
Shipped (week) =
VAR D = MAX('Date'[Date])
VAR LastData = CALCULATE(MAX(Orders[Order Date]), REMOVEFILTERS())
VAR W = DATESINPERIOD('Date'[Date], D, -7, DAY)
RETURN IF(COUNTROWS(W) = 7 && D <= LastData, CALCULATE([Shipped Orders], REMOVEFILTERS('Date'), W))
```

Format: `#,0`

**Why it is written this way.** Same guard as Orders (week), counted by Ship Date. Report-level measure.

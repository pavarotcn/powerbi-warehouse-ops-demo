# Power Query

The model has one parameter, `DataFolder` (the full path of the `data` folder), and one query per table. The interesting one is `Orders`, which turns 72 messy CSV exports into one clean fact table. The M code is in `WarehouseOps.SemanticModel/definition/tables/Orders.tmdl`.

## Orders: steps in order

| # | Step | What it does | Why |
|---|---|---|---|
| 1 | `Folder.Contents` on `data\raw\orders`, keep `.csv` | Lists every export in the folder, top level only | New months are picked up on refresh just by dropping a file in the folder |
| 2 | `Csv.Document` with `Encoding = 65001` per file | Reads each file as UTF-8 | Six files start with a byte-order mark. Reading as UTF-8 strips it. Left in, it would corrupt the first header and the column would be called something other than `Order No` |
| 3 | `Table.SelectColumns(..., MissingField.Error)` | Keeps the 10 expected columns | If an export renames or drops a column, the refresh **fails loudly** instead of silently producing blanks |
| 4 | Keep file name as `Source File`, expand | Combines all files, keeps lineage | The file name carries the canonical warehouse code and is used for the checks below |
| 5 | Trim text columns | Removes stray spaces on order, customer and carrier codes and on short reason | About 8% of customer codes have trailing spaces, which would break the relationship to `Customer` |
| 6 | Normalise `Wh Code` | Trim, remove `-`, `_` and spaces, upper-case, take the last letter, rebuild as `WH-x` | Variants such as ` WH-B `, `whb` and `WH_B` all map to `WH-B` |
| 7 | **Check** `Wh Code` against the file name | Raises an error if a file name is not WH-A/B/C or if a cleaned row disagrees with its file | Normalising silently could hide a mis-filed row. The check turns bad data into a visible refresh error |
| 8 | Blank text to null (`Ship Date`, `Short Reason`) | Empty string becomes null | A blank Ship Date means "not shipped yet", so it has to be a real null |
| 9 | Parse the three dates **per warehouse file** | WH-A uses `dd/MM/yyyy` with `en-GB`; WH-B and WH-C use `yyyy-MM-dd` with `en-US` | The formats differ by file. An explicit format avoids locale auto-detection, where `01/03/2025` would silently become 3 January on a US machine |
| 10 | Units to whole numbers | Remove `,` and spaces, then `Int64.From` | Some values arrive as text such as `"1,200"` |
| 11 | `Table.Distinct` on `Order No` | Removes re-exported duplicate rows | Done **before** the flags, so a duplicate can never be counted twice in any measure |
| 12 | Add flags | `Is Shipped`, `OnTime Flag`, `Late Flag`, `OTIF Flag`, `Ship Month` | Business rules (data contract section 3) are applied once, row by row, so every measure is a simple sum |
| 13 | Reorder and set types | Fixes column order and text types | Predictable schema for the model |

The flag rules: shipped = Ship Date not blank; on time = shipped and Ship Date <= Promised Date; late = shipped and Ship Date > Promised Date; OTIF = on time and Units Shipped = Units Ordered.

## Date table

Built in M, no source file for the calendar itself:

1. A list of every date from 2024-12-01 to 2026-12-31.
2. Left join to the `Holidays` query to bring in `Holiday Name`.
3. Year, quarter, month number and name, `Year Month` (`yyyy-MM`), `Month Key` (`yyyyMM`), weekday number (Monday = 1), day name and `Week Ending` (the Sunday that ends the Monday-to-Sunday week).
4. `Is Holiday` = a holiday name is present. `Is Working Day` = not Sunday and not a holiday (Saturday is a working day).
5. The model adds a calculated column `Has Data` (date <= last Order Date) for the `Data End Date` measure.

The calendar deliberately runs past the end of the data, so time-intelligence measures need guards (see [dax-measures.md](dax-measures.md)).

## Other queries

`Labour`, `Warehouse`, `Customer`, `Carrier`, `Short Reason` and `Holidays` each read one clean CSV, promote headers and set types with an explicit `en-US` culture so decimals and dates never depend on the machine's locale.

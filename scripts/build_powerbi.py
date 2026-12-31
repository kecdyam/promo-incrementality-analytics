"""Write the Power BI project (PBIP) from one Python description of the model and report.

Column types come from the Parquet extracts, so run the pipeline first:
    python -m promolens run && python scripts/build_powerbi.py
"""

from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path

import pyarrow.parquet as pq
import pyarrow.types as pt

from promolens.config import PROJECT_ROOT, load_settings

NAME = "PromoLens"
OUT = PROJECT_ROOT / "powerbi"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"
NAMESPACE = uuid.UUID("6f0d3c0e-8451-4c1a-9f55-0c0a5e7f2017")

TABLES = {
    "dim_date": "One row per day of 2017. Marked as the date table.",
    "dim_household": "One row per household, with year-end segment and value decile.",
    "dim_product": "One row per product, plus an Unknown member (-1).",
    "dim_store": "One row per store.",
    "dim_campaign": "One row per campaign.",
    "fact_sales": "One row per household, basket and product.",
    "fact_campaign_contact": "One row per household contacted by a campaign.",
    "fact_coupon_redemption": "One row per coupon redeemed.",
    "campaign_effect": "Causal estimate for each campaign, from the Python model.",
    "campaign_effect_pooled": "Pooled causal estimates, including the placebo check.",
}
KEYS = {"dim_date": "date_day", "dim_household": "household_id", "dim_product": "product_id",
        "dim_store": "store_id", "dim_campaign": "campaign_id"}
SORT_BY = {("dim_date", "month_name"): "month_start", ("dim_date", "day_name"): "day_of_week"}
RELATIONSHIPS = [
    ("fact_sales", "date_day", "dim_date"), ("fact_sales", "household_id", "dim_household"),
    ("fact_sales", "product_id", "dim_product"), ("fact_sales", "store_id", "dim_store"),
    ("fact_campaign_contact", "campaign_id", "dim_campaign"),
    ("fact_campaign_contact", "household_id", "dim_household"),
    ("fact_coupon_redemption", "campaign_id", "dim_campaign"),
    ("fact_coupon_redemption", "household_id", "dim_household"),
    ("fact_coupon_redemption", "redemption_date", "dim_date"),
    ("campaign_effect", "campaign_id", "dim_campaign"),
]

USD, USD2, INT, PCT = '"$"#,0', '"$"#,0.00', "#,0", "0.0%"
POOLED = """CALCULATE (
    MAX ( campaign_effect_pooled[{column}] ),
    REMOVEFILTERS ( campaign_effect_pooled ),
    campaign_effect_pooled[history_weeks] = 12,
    campaign_effect_pooled[group] = "All",
    campaign_effect_pooled[window] = "{window}",
    campaign_effect_pooled[outcome] = "change"
)"""

# name: (display folder, format, description, DAX)
MEASURES: dict[str, tuple[str, str, str, str]] = {
    "Net Sales": ("Sales", USD, "Dollars received by the retailer.", "SUM ( fact_sales[net_sales] )"),
    "Shelf Value": ("Sales", USD, "Sales at regular shelf price.", "SUM ( fact_sales[shelf_value] )"),
    "Trips": ("Sales", INT, "Distinct baskets.", "DISTINCTCOUNT ( fact_sales[basket_id] )"),
    "Active Households": ("Sales", INT, "Households with a purchase in the selection.",
                          "DISTINCTCOUNT ( fact_sales[household_id] )"),
    "Sales per Trip": ("Sales", USD2, "", "DIVIDE ( [Net Sales], [Trips] )"),
    "Trips per Household": ("Sales", "0.0", "", "DIVIDE ( [Trips], [Active Households] )"),
    "Sales per Household": ("Sales", USD, "", "DIVIDE ( [Net Sales], [Active Households] )"),
    "Net Sales MTD": ("Time intelligence", USD, "Month to date.",
                      "TOTALMTD ( [Net Sales], dim_date[date_day] )"),
    "Net Sales QTD": ("Time intelligence", USD, "Quarter to date.",
                      "TOTALQTD ( [Net Sales], dim_date[date_day] )"),
    "Net Sales Previous Month": ("Time intelligence", USD, "",
        "CALCULATE ( [Net Sales], DATEADD ( dim_date[date_day], -1, MONTH ) )"),
    "Net Sales MoM %": ("Time intelligence", PCT, "Blank in January, which has no earlier month.",
        "VAR Previous = [Net Sales Previous Month]\n"
        "RETURN DIVIDE ( [Net Sales] - Previous, Previous )"),
    "Net Sales Rolling 28 Days": ("Time intelligence", USD, "Four complete weeks ending on the last day shown.",
        "CALCULATE (\n    [Net Sales],\n"
        "    DATESINPERIOD ( dim_date[date_day], MAX ( dim_date[date_day] ), -28, DAY )\n)"),
    "Net Sales First 25 Weeks": ("Time intelligence", USD, "Weeks 2 to 26.",
        "CALCULATE ( [Net Sales], KEEPFILTERS ( dim_date[week_no] >= 2 && dim_date[week_no] <= 26 ) )"),
    "Net Sales Second 25 Weeks": ("Time intelligence", USD, "Weeks 27 to 51.",
        "CALCULATE ( [Net Sales], KEEPFILTERS ( dim_date[week_no] >= 27 && dim_date[week_no] <= 51 ) )"),
    "Half-Year Change": ("Time intelligence", USD, "Second 25 weeks minus first 25.",
        "[Net Sales Second 25 Weeks] - [Net Sales First 25 Weeks]"),
    "Half-Year Change %": ("Time intelligence", PCT, "",
        "DIVIDE ( [Half-Year Change], [Net Sales First 25 Weeks] )"),
    "Loyalty Discount": ("Discounts", USD, "Loyalty-price discount, funded by the retailer.",
                         "SUM ( fact_sales[loyalty_discount] )"),
    "Coupon Match": ("Discounts", USD, "Retailer's match of a manufacturer coupon.",
                     "SUM ( fact_sales[coupon_match] )"),
    "Manufacturer Coupons": ("Discounts", USD, "Paid by manufacturers.",
                             "SUM ( fact_sales[manufacturer_coupon] )"),
    "Retailer Discount Rate": ("Discounts", PCT, "Retailer-funded discount as a share of shelf value.",
        "DIVIDE ( [Loyalty Discount] + [Coupon Match], [Shelf Value] )"),
    "Share of Net Sales": ("Customers", PCT, "Share of sales across all segments and deciles.",
        "DIVIDE (\n    [Net Sales],\n"
        "    CALCULATE ( [Net Sales], REMOVEFILTERS ( dim_household[segment], dim_household[value_decile] ) )\n)"),
    "Cumulative Share by Decile": ("Customers", PCT, "Sales share of this value decile and those above it.",
        "VAR CurrentDecile = MAX ( dim_household[value_decile] )\n"
        "VAR AllDeciles =\n    CALCULATE ( [Net Sales], REMOVEFILTERS ( dim_household[value_decile] ) )\n"
        "VAR UpToHere =\n    CALCULATE (\n        [Net Sales],\n"
        "        REMOVEFILTERS ( dim_household[value_decile] ),\n"
        "        dim_household[value_decile] <= CurrentDecile\n    )\n"
        "RETURN DIVIDE ( UpToHere, AllDeciles )"),
    "Cohort Retention": ("Customers", PCT, "Share of a first-seen cohort shopping N months later.",
        "VAR Cohort = SELECTEDVALUE ( dim_household[cohort_month] )\n"
        "VAR TargetMonth = EDATE ( Cohort, SELECTEDVALUE ( month_offset[months_since_first] ) )\n"
        "VAR CohortSize =\n    CALCULATE ( COUNTROWS ( dim_household ), REMOVEFILTERS ( dim_date ) )\n"
        "VAR Returned =\n    CALCULATE (\n        [Active Households],\n"
        "        REMOVEFILTERS ( dim_date ),\n        dim_date[month_start] = TargetMonth\n    )\n"
        "RETURN\n    IF (\n        NOT ISBLANK ( Cohort ) && TargetMonth <= DATE ( 2017, 12, 1 ),\n"
        "        DIVIDE ( Returned, CohortSize )\n    )"),
    "Inactive 28+ Days": ("Customers", INT, "Households seen earlier but not in the last 28 days shown.",
        "VAR LastDay = MAX ( dim_date[date_day] )\n"
        "VAR SeenBefore =\n    CALCULATE (\n        [Active Households],\n"
        "        REMOVEFILTERS ( dim_date ),\n        dim_date[date_day] <= LastDay\n    )\n"
        "VAR SeenRecently =\n    CALCULATE (\n        [Active Households],\n"
        "        DATESINPERIOD ( dim_date[date_day], LastDay, -28, DAY )\n    )\n"
        "RETURN SeenBefore - SeenRecently"),
    "Contacts": ("Campaigns", INT, "Household-campaign pairs.", "COUNTROWS ( fact_campaign_contact )"),
    "Contacted Households": ("Campaigns", INT, "",
                             "DISTINCTCOUNT ( fact_campaign_contact[household_id] )"),
    "Redeeming Contacts": ("Campaigns", INT, "Contacts with at least one redemption.",
        "COUNTROWS (\n    SUMMARIZE (\n        fact_coupon_redemption,\n"
        "        fact_coupon_redemption[campaign_id],\n"
        "        fact_coupon_redemption[household_id]\n    )\n)"),
    "Redemption Rate": ("Campaigns", PCT, "Redeeming contacts as a share of contacts.",
                        "DIVIDE ( [Redeeming Contacts], [Contacts] )"),
    "Raw Weekly Gap": ("Campaigns", USD2, "Contacted minus other households. Not a campaign effect.",
                       POOLED.format(column="raw_gap", window="actual")),
    "Campaign Effect": ("Campaigns", USD2, "Causal estimate, dollars per household per week.",
                        POOLED.format(column="effect", window="actual")),
    "Campaign Effect Low": ("Campaigns", USD2, "Lower end of the 95% interval.",
                            POOLED.format(column="ci_low", window="actual")),
    "Campaign Effect High": ("Campaigns", USD2, "Upper end of the 95% interval.",
                             POOLED.format(column="ci_high", window="actual")),
    "Placebo Effect": ("Campaigns", USD2, "Same method on dates with no campaign start. Should be near 0.",
                       POOLED.format(column="effect", window="placebo")),
    "Effect by Campaign": ("Campaigns", USD2, "Shown only when one campaign is in context.",
        "IF ( HASONEVALUE ( dim_campaign[campaign_id] ), MAX ( campaign_effect[effect] ) )"),
    "Effect by Campaign Low": ("Campaigns", USD2, "",
        "IF ( HASONEVALUE ( dim_campaign[campaign_id] ), MAX ( campaign_effect[ci_low] ) )"),
    "Effect by Campaign High": ("Campaigns", USD2, "",
        "IF ( HASONEVALUE ( dim_campaign[campaign_id] ), MAX ( campaign_effect[ci_high] ) )"),
}


def guid(*parts: str) -> str:
    return str(uuid.uuid5(NAMESPACE, "/".join(parts)))


def write(path: Path, content: str | dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = content if isinstance(content, str) else json.dumps(content, indent=2) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


# ---------------------------------------------------------------- semantic model

def tmdl_type(arrow_type) -> tuple[str, str | None]:
    if pt.is_boolean(arrow_type):
        return "boolean", None
    if pt.is_integer(arrow_type):
        return "int64", "0"
    if pt.is_floating(arrow_type) or pt.is_decimal(arrow_type):
        return "double", "#,0.00"
    if pt.is_date(arrow_type) or pt.is_timestamp(arrow_type):
        return "dateTime", "yyyy-mm-dd"
    return "string", None


M_TYPES = {"boolean": "type logical", "int64": "Int64.Type", "double": "type number",
           "dateTime": "type date", "string": "type text"}


def table_tmdl(table: str, note: str, folder: Path) -> str:
    schema = pq.read_schema(folder / f"{table}.parquet")
    lines = [f"/// {note}", f"table {table}", f"\tlineageTag: {guid(table)}"]
    if table == "dim_date":
        lines.append("\tdataCategory: Time")
    lines.append("")
    casts = []
    for field in schema:
        kind, fmt = tmdl_type(field.type)
        casts.append(f'{{"{field.name}", {M_TYPES[kind]}}}')
        lines += [f"\tcolumn {field.name}", f"\t\tdataType: {kind}"]
        if KEYS.get(table) == field.name:
            lines.append("\t\tisKey")
        if table.startswith("fact_"):
            lines.append("\t\tisHidden")
        if fmt:
            lines.append(f"\t\tformatString: {fmt}")
        lines += [f"\t\tlineageTag: {guid(table, field.name)}", "\t\tsummarizeBy: none",
                  f"\t\tsourceColumn: {field.name}"]
        if (table, field.name) in SORT_BY:
            lines.append(f"\t\tsortByColumn: {SORT_BY[table, field.name]}")
        lines.append("")
    lines += [
        f"\tpartition {table} = m", "\t\tmode: import", "\t\tsource =", "\t\t\t\tlet",
        f'\t\t\t\t    Source = Parquet.Document(File.Contents(DataFolder & "\\{table}.parquet")),',
        "\t\t\t\t    Typed = Table.TransformColumnTypes(Source, {",
        *(f"\t\t\t\t        {c}{',' if i < len(casts) - 1 else ''}" for i, c in enumerate(casts)),
        "\t\t\t\t    })", "\t\t\t\tin", "\t\t\t\t    Typed", ""]
    return "\n".join(lines)


def measures_tmdl() -> str:
    lines = ["/// All measures. Expected totals are listed in powerbi/README.md.",
             "table _Measures", f"\tlineageTag: {guid('_Measures')}", ""]
    for name, (folder, fmt, note, dax) in MEASURES.items():
        if note:
            lines.append(f"\t/// {note}")
        if "\n" in dax:
            lines.append(f"\tmeasure '{name}' =")
            lines += [f"\t\t\t{row}" for row in dax.split("\n")]
        else:
            lines.append(f"\tmeasure '{name}' = {dax}")
        lines += [f"\t\tformatString: {fmt}", f"\t\tdisplayFolder: {folder}",
                  f"\t\tlineageTag: {guid('measure', name)}", ""]
    lines += ["\tcolumn placeholder", "\t\tdataType: int64", "\t\tisHidden",
              f"\t\tlineageTag: {guid('_Measures', 'placeholder')}", "\t\tsummarizeBy: none",
              "\t\tsourceColumn: placeholder", "",
              "\tpartition _Measures = m", "\t\tmode: import",
              "\t\tsource = #table(type table [placeholder = Int64.Type], {{1}})", ""]
    return "\n".join(lines)


def offset_tmdl() -> str:
    return "\n".join([
        "/// Month number since first purchase. Not related to other tables; read by Cohort Retention.",
        "table month_offset", f"\tlineageTag: {guid('month_offset')}", "",
        "\tcolumn months_since_first", "\t\tdataType: int64", "\t\tformatString: 0",
        f"\t\tlineageTag: {guid('month_offset', 'months_since_first')}", "\t\tsummarizeBy: none",
        "\t\tsourceColumn: months_since_first", "",
        "\tpartition month_offset = m", "\t\tmode: import",
        "\t\tsource = Table.FromList({0..11}, Splitter.SplitByNothing(), "
        "type table [months_since_first = Int64.Type])", ""])


def build_model(folder: Path) -> None:
    root = OUT / f"{NAME}.SemanticModel"
    definition = root / "definition"
    write(root / ".platform", platform("SemanticModel"))
    write(root / "definition.pbism", {"version": "4.0", "settings": {}})
    write(definition / "database.tmdl", "database\n\tcompatibilityLevel: 1601\n")
    names = ["_Measures", *TABLES, "month_offset"]
    write(definition / "model.tmdl", "\n".join([
        "model Model", "\tculture: en-US", "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
        "\tdiscourageImplicitMeasures", "\tsourceQueryCulture: en-US", "\tdataAccessOptions",
        "\t\tlegacyRedirects", "\t\treturnErrorValuesAsNull", "",
        "annotation __PBI_TimeIntelligenceEnabled = 0", "",
        *(f"ref table {n}" for n in names), ""]))
    write(definition / "expressions.tmdl", "\n".join([
        "/// Folder holding the Parquet extracts. Change it once, under Transform data > Edit parameters.",
        'expression DataFolder = "C:\\promo-incrementality-analytics\\data\\bi" '
        'meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]',
        f"\tlineageTag: {guid('DataFolder')}", "", "\tannotation PBI_ResultType = Text", ""]))
    write(definition / "relationships.tmdl", "\n".join(
        f"relationship {guid(fact, column, dim)}\n\tfromColumn: {fact}.{column}\n"
        f"\ttoColumn: {dim}.{KEYS[dim]}\n" for fact, column, dim in RELATIONSHIPS))
    for table, note in TABLES.items():
        write(definition / "tables" / f"{table}.tmdl", table_tmdl(table, note, folder))
    write(definition / "tables" / "_Measures.tmdl", measures_tmdl())
    write(definition / "tables" / "month_offset.tmdl", offset_tmdl())


def platform(kind: str) -> dict:
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": kind, "displayName": NAME},
        "config": {"version": "2.0", "logicalId": guid("platform", kind)}}


# ---------------------------------------------------------------- report

def literal(value: str) -> dict:
    return {"expr": {"Literal": {"Value": value}}}


def field(reference: str) -> dict:
    """'Net Sales' is a measure; 'dim_date.week_no' is a column."""
    table, _, column = reference.partition(".")
    kind = "Column" if column else "Measure"
    return {kind: {"Expression": {"SourceRef": {"Entity": table if column else "_Measures"}},
                   "Property": column or reference}}


def projection(reference: str, label: str | None = None) -> dict:
    name = reference if "." in reference else f"_Measures.{reference}"
    out = {"field": field(reference), "queryRef": name, "nativeQueryRef": name.split(".", 1)[1]}
    return out | ({"displayName": label} if label else {})


def visual(kind: str, box: tuple[int, int, int, int], title: str | None = None,
           sort: tuple[str, str] | None = None, objects: dict | None = None,
           **roles: list[str | tuple[str, str]]) -> dict:
    x, y, width, height = box
    body: dict = {"visualType": kind}
    if roles:
        body["query"] = {"queryState": {role: {"projections": [
            projection(*item) if isinstance(item, tuple) else projection(item) for item in items]}
            for role, items in roles.items()}}
        if sort:
            body["query"]["sortDefinition"] = {
                "sort": [{"field": field(sort[0]), "direction": sort[1]}]}
    if objects:
        body["objects"] = objects
    if title:
        body["visualContainerObjects"] = {"title": [{"properties": {
            "show": literal("true"), "text": literal("'" + title.replace("'", "''") + "'")}}]}
    body["drillFilterOtherVisuals"] = True
    return {"position": {"x": x, "y": y, "z": 0, "width": width, "height": height}, "visual": body}


def text(box: tuple[int, int, int, int], value: str, size: int = 12, bold: bool = False) -> dict:
    style = {"fontSize": f"{size}pt"} | ({"fontWeight": "bold"} if bold else {})
    return visual("textbox", box, objects={"general": [{"properties": {
        "paragraphs": [{"textRuns": [{"value": value, "textStyle": style}]}]}}]})


def cards(measures: list[str], top: int = 72) -> list[dict]:
    width = (1240 - 12 * (len(measures) - 1)) // len(measures)
    return [visual("card", (20 + i * (width + 12), top, width, 92), Values=[m])
            for i, m in enumerate(measures)]


def slicer(box: tuple[int, int, int, int], reference: str, title: str) -> dict:
    return visual("slicer", box, title, objects={
        "data": [{"properties": {"mode": literal("'Dropdown'")}}],
        "header": [{"properties": {"show": literal("false")}}]}, Values=[reference])


PAGES: dict[str, tuple[str, list[dict]]] = {
    "overview": ("Executive overview", [
        text((20, 14, 700, 48), "Sales, customers and discounts, 2017", 20, True),
        slicer((760, 8, 240, 58), "dim_date.month_name", "Month"),
        slicer((1012, 8, 248, 58), "dim_product.department", "Department"),
        *cards(["Net Sales", "Active Households", "Trips", "Sales per Trip", "Retailer Discount Rate"]),
        visual("lineChart", (20, 176, 800, 260), "Net sales by week", ("dim_date.week_no", "Ascending"),
               Category=["dim_date.week_no"], Y=["Net Sales"]),
        visual("clusteredBarChart", (832, 176, 428, 260), "Net sales by customer segment",
               ("Net Sales", "Descending"), Category=["dim_household.segment"], Y=["Net Sales"]),
        visual("clusteredBarChart", (20, 448, 614, 256), "Loyalty discount by department",
               ("Loyalty Discount", "Descending"),
               Category=["dim_product.department"], Y=["Loyalty Discount"]),
        visual("tableEx", (646, 448, 614, 256), "Monthly performance", ("dim_date.month_name", "Ascending"),
               Values=[("dim_date.month_name", "Month"), "Net Sales", "Net Sales MoM %",
                       "Active Households", "Trips per Household", "Sales per Trip"]),
    ]),
    "campaigns": ("Campaign impact", [
        text((20, 14, 900, 48), "Did campaigns create extra sales?", 20, True),
        slicer((1012, 8, 248, 58), "dim_campaign.campaign_type", "Campaign type"),
        *cards(["Raw Weekly Gap", "Campaign Effect", "Campaign Effect Low", "Campaign Effect High",
                "Placebo Effect"]),
        text((20, 172, 1240, 44),
             "Dollars per household per week. The raw gap is not an effect: contacted households already "
             "spent more. The placebo effect uses dates before the campaign and should sit near zero.", 11),
        visual("clusteredBarChart", (20, 224, 500, 480), "Estimated effect by campaign",
               ("Effect by Campaign", "Descending"),
               Category=["dim_campaign.campaign_name"], Y=["Effect by Campaign"]),
        visual("tableEx", (532, 224, 728, 480), "Campaign detail", ("dim_campaign.start_date", "Ascending"),
               Values=[("dim_campaign.campaign_name", "Campaign"), ("dim_campaign.campaign_type", "Type"),
                       ("dim_campaign.start_date", "Start"), "Contacts", "Redemption Rate",
                       ("Effect by Campaign", "Effect"), ("Effect by Campaign Low", "Low"),
                       ("Effect by Campaign High", "High")]),
    ]),
    "customers": ("Customers and retention", [
        text((20, 14, 700, 48), "Who drives sales, and who comes back?", 20, True),
        slicer((760, 8, 240, 58), "dim_household.segment", "Segment"),
        slicer((1012, 8, 248, 58), "dim_household.income", "Income band"),
        *cards(["Active Households", "Sales per Household", "Trips per Household", "Inactive 28+ Days"]),
        visual("clusteredColumnChart", (20, 176, 500, 250), "Cumulative sales share by value decile",
               ("dim_household.value_decile", "Ascending"),
               Category=["dim_household.value_decile"], Y=["Cumulative Share by Decile"]),
        visual("tableEx", (532, 176, 728, 250), "Segments", ("Net Sales", "Descending"),
               Values=[("dim_household.segment", "Segment"), "Active Households", "Net Sales",
                       "Share of Net Sales", "Sales per Household", "Retailer Discount Rate"]),
        visual("pivotTable", (20, 438, 1240, 266), "Retention by first-seen month",
               Rows=[("dim_household.cohort_month", "First seen")],
               Columns=[("month_offset.months_since_first", "Months later")], Values=["Cohort Retention"]),
    ]),
    "products": ("Products and stores", [
        text((20, 14, 700, 48), "What is growing, what is slipping?", 20, True),
        slicer((1012, 8, 248, 58), "dim_product.brand", "Brand type"),
        *cards(["Net Sales First 25 Weeks", "Net Sales Second 25 Weeks", "Half-Year Change",
                "Half-Year Change %"]),
        visual("tableEx", (20, 176, 760, 528),
               "Categories (right-click a row to drill through)", ("Half-Year Change", "Ascending"),
               Values=[("dim_product.product_category", "Category"), "Net Sales First 25 Weeks",
                       "Net Sales Second 25 Weeks", "Half-Year Change", "Half-Year Change %"]),
        visual("clusteredBarChart", (792, 176, 468, 528), "Change by store",
               ("Half-Year Change", "Ascending"), Category=["dim_store.store_id"], Y=["Half-Year Change"]),
    ]),
    "category_detail": ("Category detail", [
        text((20, 14, 700, 48), "Category detail", 20, True),
        visual("card", (760, 8, 500, 58), Values=["Net Sales"]),
        *cards(["Trips", "Active Households", "Retailer Discount Rate", "Half-Year Change %"]),
        visual("lineChart", (20, 176, 1240, 250), "Net sales by week", ("dim_date.week_no", "Ascending"),
               Category=["dim_date.week_no"], Y=["Net Sales"]),
        visual("tableEx", (20, 438, 1240, 266), "Product types", ("Net Sales", "Descending"),
               Values=[("dim_product.product_type", "Product type"), ("dim_product.brand", "Brand"),
                       "Net Sales", "Half-Year Change", "Retailer Discount Rate"]),
    ]),
}

THEME = {
    "name": f"{NAME} theme",
    "dataColors": ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"],
    "background": "#ffffff", "foreground": "#191919", "tableAccent": "#257de0",
    "textClasses": {"label": {"fontFace": "Segoe UI", "fontSize": 10, "color": "#666666"},
                    "title": {"fontFace": "Segoe UI Semibold", "fontSize": 12, "color": "#191919"},
                    "callout": {"fontFace": "Segoe UI Semibold", "fontSize": 24, "color": "#191919"}},
}


def build_report() -> None:
    root = OUT / f"{NAME}.Report"
    definition = root / "definition"
    theme_file = f"{NAME}Theme.json"
    write(root / ".platform", platform("Report"))
    write(root / "definition.pbir",
          {"version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    write(root / "StaticResources" / "RegisteredResources" / theme_file, THEME)
    write(definition / "version.json",
          {"$schema": f"{SCHEMA}/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    write(definition / "report.json", {
        "$schema": f"{SCHEMA}/report/1.3.0/schema.json",
        "themeCollection": {"customTheme": {"name": theme_file, "reportVersionAtImport": "5.64",
                                            "type": "RegisteredResources"}},
        "layoutOptimization": "None",
        "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources", "items": [
            {"name": theme_file, "path": theme_file, "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "useEnhancedTooltips": True,
                     "defaultDrillFilterOtherVisuals": True}})
    write(definition / "pages" / "pages.json", {
        "$schema": f"{SCHEMA}/pagesMetadata/1.0.0/schema.json",
        "pageOrder": list(PAGES), "activePageName": next(iter(PAGES))})
    for page, (title, visuals) in PAGES.items():
        folder = definition / "pages" / page
        content = {"$schema": f"{SCHEMA}/page/1.4.0/schema.json", "name": page, "displayName": title,
                   "displayOption": "FitToPage", "height": 720, "width": 1280}
        if page == "category_detail":
            content |= {
                "type": "Drillthrough", "visibility": "HiddenInViewMode",
                "filterConfig": {"filters": [{
                    "name": "category_filter", "field": field("dim_product.product_category"),
                    "type": "Categorical", "howCreated": "Drillthrough"}]},
                "pageBinding": {"name": "category_binding", "type": "Drillthrough", "parameters": [{
                    "name": "category_parameter", "boundFilter": "category_filter",
                    "fieldExpr": field("dim_product.product_category")}]}}
        write(folder / "page.json", content)
        for number, item in enumerate(visuals):
            name = f"{page}_{number:02d}"
            item["position"] |= {"z": number * 100, "tabOrder": number * 100}
            write(folder / "visuals" / name / "visual.json",
                  {"$schema": f"{SCHEMA}/visualContainer/2.0.0/schema.json", "name": name, **item})


def main() -> None:
    for folder in (OUT / f"{NAME}.SemanticModel", OUT / f"{NAME}.Report"):
        shutil.rmtree(folder, ignore_errors=True)
    build_model(load_settings().bi_dir)
    build_report()
    write(OUT / f"{NAME}.pbip", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0", "artifacts": [{"report": {"path": f"{NAME}.Report"}}],
        "settings": {"enableAutoRecovery": True}})
    print(f"wrote {OUT / NAME}.pbip: {len(TABLES) + 2} tables, {len(MEASURES)} measures, {len(PAGES)} pages")


if __name__ == "__main__":
    main()

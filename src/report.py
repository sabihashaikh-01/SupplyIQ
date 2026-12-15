"""Excel report export."""
from io import BytesIO
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

def add_sheet(wb: Workbook, title: str, df: pd.DataFrame) -> None:
    ws = wb.create_sheet(title)
    ws.append(list(df.columns))
    for row in df.astype(object).where(df.notna(), None).values.tolist():
        ws.append(row)
    for row in ws.iter_rows():
        for c in row:
            if isinstance(c.value, str):
                c.data_type = "s"  # uploaded text must never run as a formula
            c.font = Font(name="Arial")
    for c in ws[1]:
        c.font = Font(name="Arial", bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F4E78")
        ws.column_dimensions[get_column_letter(c.column)].width = 24
    ws.freeze_panes = "A2"

def build_report(summary: pd.DataFrame, forecasts: pd.DataFrame, inventory: pd.DataFrame,
                 suppliers: pd.DataFrame, costs: pd.DataFrame | None = None) -> bytes:
    """Four data sheets plus a supplier x status summary driven by COUNTIFS."""
    wb = Workbook()
    wb.remove(wb.active)
    for title, df in [("Data Summary", summary), ("Forecasts", forecasts),
                      ("Inventory", inventory), ("Suppliers", suppliers)]:
        add_sheet(wb, title, df)
    if costs is not None:
        add_sheet(wb, "Costs", costs)
    states = ["Reorder now", "Watch", "OK", "No data"]
    names = sorted(inventory["supplier"].unique())
    add_sheet(wb, "Pivot Summary", pd.DataFrame({"supplier": names, **{s: None for s in states}}))
    ws = wb["Pivot Summary"]
    col = {c: get_column_letter(i + 1) for i, c in enumerate(inventory.columns)}
    sup, stat, end = col["supplier"], col["status"], len(inventory) + 1
    for r in range(2, len(names) + 2):
        for j in range(2, 6):
            ws.cell(r, j, f"=COUNTIFS(Inventory!${sup}$2:${sup}${end},$A{r},"
                          f"Inventory!${stat}$2:${stat}${end},{get_column_letter(j)}$1)")
    out = BytesIO()
    wb.save(out)
    return out.getvalue()

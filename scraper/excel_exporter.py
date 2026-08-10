from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

# ── Shared styles ──────────────────────────────────────────────────────────────
_HEADER_FILL = PatternFill("solid", start_color="1A56DB", end_color="1A56DB")
_HEADER_FONT = Font(bold=True, color="FFFFFF", name="Arial", size=11)
_CENTER      = Alignment(horizontal="center", vertical="center")
_LEFT        = Alignment(horizontal="left",   vertical="center", wrap_text=True)
_BORDER      = Border(
    left=Side(style="thin", color="D0D0D0"),
    right=Side(style="thin", color="D0D0D0"),
    top=Side(style="thin", color="D0D0D0"),
    bottom=Side(style="thin", color="D0D0D0"),
)
_ALT_FILL   = PatternFill("solid", start_color="EEF4FF", end_color="EEF4FF")
_GREEN_FILL = PatternFill("solid", start_color="E6FFED", end_color="E6FFED")


def _apply_header_row(ws, cols: list[str], widths: list[int], row: int = 2) -> None:
    for ci, (col, w) in enumerate(zip(cols, widths), 1):
        cell           = ws.cell(row=row, column=ci, value=col)
        cell.font      = _HEADER_FONT
        cell.fill      = _HEADER_FILL
        cell.alignment = _CENTER
        cell.border    = _BORDER
        ws.column_dimensions[get_column_letter(ci)].width = w
    ws.row_dimensions[row].height = 22


def _apply_data_row(ws, ri: int, row_data: list, has_email: bool) -> None:
    fill = _GREEN_FILL if has_email else (_ALT_FILL if ri % 2 == 0 else None)
    for ci, val in enumerate(row_data, 1):
        cell           = ws.cell(row=ri, column=ci, value=val)
        cell.font      = Font(name="Arial", size=10)
        cell.alignment = _LEFT if ci > 1 else _CENTER
        cell.border    = _BORDER
        if fill:
            cell.fill = fill
    ws.row_dimensions[ri].height = 18


def write_sheet(wb: Workbook, results: list[dict], sheet_title: str, query: str):
    ws = wb.create_sheet(title=sheet_title[:31])

    ws.merge_cells("A1:R1")
    ws["A1"]           = f"Leads — {query}"
    ws["A1"].font      = Font(bold=True, name="Arial", size=13, color="1A56DB")
    ws["A1"].alignment = _CENTER
    ws.row_dimensions[1].height = 30

    cols   = ["#", "Business Name", "Phone", "Email", "Source", "Website", "Address", "Maps URL",
              "Has Website", "Pitch Type", "Rating", "Review Count", "Website Issues",
              "Lead Score", "Company Profile", "Contact Method", "Update Summary", "AI Pitch"]
    widths = [5,   30,              18,      34,      14,       35,        40,         50,
              12,            22,           8,        12,             40,
              11,           50,              14,               45,               45]
    _apply_header_row(ws, cols, widths)

    for ri, r in enumerate(results, 3):
        row_data = [r["No"], r["Name"], r["Phone"], r["Email"],
                    r["Email Source"], r["Website"], r["Address"], r["Maps URL"],
                    r["Has Website"], r["Pitch Type"], r["Rating"], r["Review Count"],
                    r["Website Issues"], r["Lead Score"], r["Company Profile"],
                    r["Contact Method"], r["Update Summary"], r["AI Pitch"]]
        _apply_data_row(ws, ri, row_data, bool(r["Email"]))

    ws.freeze_panes = "A3"
    return ws


def _write_all_leads_sheet(wb: Workbook, all_leads: list[dict]) -> None:
    ws = wb.create_sheet(title="All Leads", index=0)

    ws.merge_cells("A1:S1")
    ws["A1"]           = f"All Leads — {len(all_leads)} total"
    ws["A1"].font      = Font(bold=True, name="Arial", size=13, color="1A56DB")
    ws["A1"].alignment = _CENTER
    ws.row_dimensions[1].height = 30

    cols   = ["#", "Search Query", "Business Name", "Phone", "Email", "Source", "Website", "Address", "Maps URL",
              "Has Website", "Pitch Type", "Rating", "Review Count", "Website Issues",
              "Lead Score", "Company Profile", "Contact Method", "Update Summary", "AI Pitch"]
    widths = [5,   28,             28,               18,      34,      14,       30,        38,         45,
              12,            22,           8,        12,             40,
              11,           50,              14,               45,               45]
    _apply_header_row(ws, cols, widths)

    for ri, r in enumerate(all_leads, 3):
        row_data = [ri - 2, r.get("Search", ""), r["Name"], r["Phone"], r["Email"],
                    r["Email Source"], r["Website"], r["Address"], r["Maps URL"],
                    r["Has Website"], r["Pitch Type"], r["Rating"], r["Review Count"],
                    r["Website Issues"], r["Lead Score"], r["Company Profile"],
                    r["Contact Method"], r["Update Summary"], r["AI Pitch"]]
        _apply_data_row(ws, ri, row_data, bool(r["Email"]))

    ws.freeze_panes = "A3"


def _write_summary_sheet(wb: Workbook, all_results_by_query: dict, all_leads: list[dict]) -> None:
    ws        = wb.create_sheet("Summary")
    ws["A1"]  = "Batch Summary"
    ws["A1"].font = Font(bold=True, size=14, name="Arial")

    headers = ["Search Query", "Leads", "Phones", "Emails", "Hunter.io", "Snov.io", "Website scan", "No email",
               "Website Build", "Marketing", "Avg Lead Score"]
    for ci, h in enumerate(headers, 1):
        cell       = ws.cell(row=3, column=ci, value=h)
        cell.font  = _HEADER_FONT
        cell.fill  = _HEADER_FILL
        ws.column_dimensions[get_column_letter(ci)].width = 20 if ci == 1 else 14

    def _avg_score(results: list[dict]) -> float:
        return round(sum(r["Lead Score"] for r in results) / len(results), 1) if results else 0

    for ri, (query, results) in enumerate(all_results_by_query.items(), 4):
        row = [
            query,
            len(results),
            sum(1 for r in results if r["Phone"]),
            sum(1 for r in results if r["Email"]),
            sum(1 for r in results if r["Email Source"] == "Hunter.io"),
            sum(1 for r in results if r["Email Source"] == "Snov.io"),
            sum(1 for r in results if r["Email Source"] == "Website scan"),
            sum(1 for r in results if not r["Email"]),
            sum(1 for r in results if r["Pitch Type"] == "Website Build"),
            sum(1 for r in results if r["Pitch Type"] == "Marketing / More Leads"),
            _avg_score(results),
        ]
        for ci, val in enumerate(row, 1):
            ws.cell(row=ri, column=ci, value=val).font = Font(name="Arial", size=10)

    tr     = len(all_results_by_query) + 4
    totals = [
        "TOTAL",
        len(all_leads),
        sum(1 for r in all_leads if r["Phone"]),
        sum(1 for r in all_leads if r["Email"]),
        sum(1 for r in all_leads if r["Email Source"] == "Hunter.io"),
        sum(1 for r in all_leads if r["Email Source"] == "Snov.io"),
        sum(1 for r in all_leads if r["Email Source"] == "Website scan"),
        sum(1 for r in all_leads if not r["Email"]),
        sum(1 for r in all_leads if r["Pitch Type"] == "Website Build"),
        sum(1 for r in all_leads if r["Pitch Type"] == "Marketing / More Leads"),
        _avg_score(all_leads),
    ]
    for ci, val in enumerate(totals, 1):
        ws.cell(row=tr, column=ci, value=val).font = Font(bold=True, name="Arial", size=10)


def export_excel(all_results_by_query: dict, filename: str) -> None:
    wb = Workbook()
    wb.remove(wb.active)

    all_leads: list[dict] = []
    for query, results in all_results_by_query.items():
        short = query.replace(" in ", " ").replace(" ", "_")[:31]
        write_sheet(wb, results, short, query)
        for r in results:
            r["Search"] = query
        all_leads.extend(results)

    all_leads.sort(key=lambda r: r["Lead Score"], reverse=True)
    _write_all_leads_sheet(wb, all_leads)
    _write_summary_sheet(wb, all_results_by_query, all_leads)

    wb.save(filename)

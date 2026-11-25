"""Xuất file test case .xlsx chuẩn 16 cột (AGENTS.md) kèm sheet Report tổng hợp.

File xuất ra có 2 sheet:
  1. Report      - thông tin dự án + bảng tổng hợp theo Service cho từng môi trường (CI, UAT),
                   thống kê theo Priority / Type, biểu đồ. Mọi số liệu là công thức Excel đọc từ
                   sheet "Test Cases", nên khi tester cập nhật Status thì Report tự cập nhật.
  2. Test Cases  - 16 cột chuẩn, có màu, dropdown, filter, freeze pane.

Usage:
  py reports/export_testcases.py <cases.json> [-o out.xlsx]
  py reports/export_testcases.py --from-xlsx <file_16_cot.xlsx> [-o out.xlsx]
         [--project "..."] [--module "..."] [--tester ...] [--jira ...] [--release ...]

Format JSON:
{
  "meta": {
    "project": "LCR25-1084 - QR code thanh toán",   # Project Name
    "module": "Regression Promotion",               # Module/Feature
    "tester": "khangld10",
    "start_date": "19/11/2026",                     # mặc định: hôm nay
    "jira": "NTSALES-6383",
    "release": "FSS release/20261125",              # cột "Tàu dự kiến"
    "envs": ["CI", "UAT"],                          # môi trường hiện trên Report
    "group_feature": {"Promotion core": "Regression Promotion"}   # Service -> Group Feature
  },
  "cases": [
    {
      "tc_id": "TC_PROMO_QUOTA_001", "title": "Verify ... khi ...", "module": "Promotion core",
      "priority": "High", "type": "Functional", "preconditions": "...", "test_data": "...",
      "steps": ["Navigate đến ...", "Click ..."],          # list hoặc chuỗi đã đánh số
      "expected": ["HTTP 200", "Toast ... hiển thị"],     # list hoặc chuỗi
      "tags": "#happy-path #api", "status_ci": "Norun", "status_uat": "Norun",
      "auto": "Y", "bug_id": "-", "tester": "khangld10", "notes": "chain_id: PHARMACY | Jira: NTSALES-6383"
    }
  ]
}
Service trên Report = cột Module của test case.
"""
import argparse
import json
import math
import re
import sys
from datetime import date
from pathlib import Path

try:
    from openpyxl import Workbook, load_workbook
    from openpyxl.chart import BarChart, PieChart, Reference
    from openpyxl.chart.label import DataLabelList
    from openpyxl.formatting.rule import CellIsRule, FormulaRule
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation
except ImportError:
    print("ERROR: thiếu thư viện openpyxl. Cài bằng: py -m pip install --user openpyxl")
    sys.exit(2)

HEADERS = [
    "TC_ID", "Title", "Module", "Priority", "Type", "Preconditions", "Test Data",
    "Steps", "Expected Result", "Tags", "Status CI", "Status UAT", "Auto (Y/N)",
    "Bug ID", "Tester", "Notes",
]
KEYS = ["tc_id", "title", "module", "priority", "type", "preconditions", "test_data",
        "steps", "expected", "tags", "status_ci", "status_uat", "auto", "bug_id", "tester", "notes"]
WIDTHS = [26, 46, 16, 10, 13, 34, 30, 56, 52, 26, 11, 11, 9, 13, 12, 38]
PRIORITIES = ["Critical", "High", "Medium", "Low"]
TYPES = ["Functional", "Non-functional", "Regression", "Smoke", "E2E"]
STATUSES = ["Passed", "Failed", "Blocked", "Norun"]
STATUS_COL = {"CI": "K", "UAT": "L"}

TC_SHEET = "Test Cases"
MAX_ROW = 2000  # vùng công thức/dropdown, đủ để tester thêm case sau khi xuất

# ---------- Màu ----------
NAVY = "1F4E78"
BLUE = "2F75B5"
ORANGE = "ED7D31"
SALMON = "F8CBAD"
TOTAL_FILL = "D9E1F2"
ZEBRA = "F2F6FC"
GREY_TXT = "595959"

FILL = lambda c: PatternFill("solid", fgColor=c)  # noqa: E731
THIN = Side(style="thin", color="A6A6A6")
MEDIUM = Side(style="medium", color="000000")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)
TOP_WRAP = Alignment(horizontal="left", vertical="top", wrap_text=True)

STATUS_STYLE = {  # (fill, font color)
    "Passed": ("C6EFCE", "006100"),
    "Failed": ("FFC7CE", "9C0006"),
    "Blocked": ("FFE0B2", "9C5700"),
    "Norun": ("EDEDED", "595959"),
}


# ======================================================================
# Đọc dữ liệu
# ======================================================================
def as_text(v):
    return "" if v is None else str(v).strip()


def join_steps(v):
    if isinstance(v, list):
        out = []
        for n, s in enumerate(v, 1):
            s = as_text(s)
            out.append(s if re.match(r"^\d+\.\s", s) else f"{n}. {s}")
        return "\n".join(out)
    return as_text(v).replace("\\n", "\n")


def join_expected(v):
    if isinstance(v, list):
        return "\n".join(s if as_text(s).startswith("-") else f"- {as_text(s)}" for s in v)
    return as_text(v).replace("\\n", "\n")


def normalize(case):
    row = {}
    for k in KEYS:
        v = case.get(k, "")
        if k == "steps":
            v = join_steps(v)
        elif k == "expected":
            v = join_expected(v)
        else:
            v = as_text(v)
        row[k] = v
    for k, default in (("status_ci", "Norun"), ("status_uat", "Norun"), ("bug_id", "-"), ("tester", "-")):
        if not row[k] or row[k].lower() == "none":
            row[k] = default
    return row


def load_json(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data.get("meta", {}), [normalize(c) for c in data.get("cases", [])]


def load_xlsx(path):
    wb = load_workbook(path)
    ws = wb[TC_SHEET] if TC_SHEET in wb.sheetnames else wb.worksheets[0]
    header = [as_text(c.value) for c in ws[1]][: len(HEADERS)]
    if header != HEADERS:
        raise SystemExit("ERROR: file nguồn không đúng 16 cột chuẩn.\n  Cần: " + " | ".join(HEADERS)
                         + "\n  Có:  " + " | ".join(header))
    cases = []
    for r in ws.iter_rows(min_row=2, max_col=len(HEADERS), values_only=True):
        if not any(as_text(v) for v in r):
            continue
        cases.append(normalize(dict(zip(KEYS, r))))
    return cases


# ======================================================================
# Sheet Test Cases
# ======================================================================
def estimate_height(row):
    lines = 1
    for k, w in (("title", 46), ("preconditions", 34), ("test_data", 30), ("steps", 56),
                 ("expected", 52), ("notes", 38)):
        n = sum(max(1, math.ceil(len(line) / (w * 1.1))) for line in (row[k].split("\n") or [""]))
        lines = max(lines, n)
    return min(409, 15 * lines + 6)


def build_tc_sheet(wb, cases):
    ws = wb.create_sheet(TC_SHEET)
    ws.append(HEADERS)
    for i, cell in enumerate(ws[1], 1):
        cell.font = Font(bold=True, color="FFFFFF", size=11)
        cell.fill = FILL(NAVY)
        cell.alignment = CENTER
        cell.border = BORDER
        ws.column_dimensions[get_column_letter(i)].width = WIDTHS[i - 1]
    ws.row_dimensions[1].height = 32

    for idx, c in enumerate(cases):
        ws.append([c[k] for k in KEYS])
        r = ws.max_row
        for col, cell in enumerate(ws[r], 1):
            cell.border = BORDER
            cell.alignment = CENTER if col in (3, 4, 5, 11, 12, 13, 14, 15) else TOP_WRAP
            if idx % 2:
                cell.fill = FILL(ZEBRA)
        ws.cell(r, 1).font = Font(bold=True, color=NAVY)
        ws.row_dimensions[r].height = estimate_height(c)

    last = MAX_ROW
    # Tô màu Status (đè lên zebra)
    for col in ("K", "L"):
        rng = f"{col}2:{col}{last}"
        for st, (bg, fg) in STATUS_STYLE.items():
            ws.conditional_formatting.add(rng, CellIsRule(
                operator="equal", formula=[f'"{st}"'], fill=FILL(bg), font=Font(bold=True, color=fg)))
    # Priority
    ws.conditional_formatting.add(f"D2:D{last}", CellIsRule(
        operator="equal", formula=['"Critical"'], font=Font(bold=True, color="C00000")))
    ws.conditional_formatting.add(f"D2:D{last}", CellIsRule(
        operator="equal", formula=['"High"'], font=Font(bold=True, color="C65911")))
    # Auto
    ws.conditional_formatting.add(f"M2:M{last}", CellIsRule(
        operator="equal", formula=['"Y"'], font=Font(bold=True, color="006100")))
    # Bug ID có giá trị -> đỏ
    ws.conditional_formatting.add(f"N2:N{last}", FormulaRule(
        formula=['AND(N2<>"",N2<>"-")'], font=Font(bold=True, color="C00000")))

    # Dropdown
    for rng, values in ((f"D2:D{last}", PRIORITIES), (f"E2:E{last}", TYPES),
                        (f"K2:L{last}", STATUSES), (f"M2:M{last}", ["Y", "N"])):
        dv = DataValidation(type="list", formula1='"' + ",".join(values) + '"', allow_blank=True,
                            showErrorMessage=True, errorTitle="Giá trị không hợp lệ",
                            error="Chọn giá trị trong danh sách: " + ", ".join(values))
        ws.add_data_validation(dv)
        dv.add(rng)

    ws.freeze_panes = "C2"
    ws.auto_filter.ref = f"A1:P{max(2, ws.max_row)}"
    ws.sheet_properties.tabColor = NAVY
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = "1:1"
    return ws


# ======================================================================
# Sheet Report
# ======================================================================
def rng(col):
    return f"'{TC_SHEET}'!${col}$2:${col}${MAX_ROW}"


def style_range(ws, ref, fill=None, font=None, align=None, border=BORDER, fmt=None):
    for row in ws[ref]:
        for cell in row:
            if fill:
                cell.fill = FILL(fill)
            if font:
                cell.font = font
            if align:
                cell.alignment = align
            if border:
                cell.border = border
            if fmt:
                cell.number_format = fmt


def outline(ws, top, left, bottom, right):
    for r in range(top, bottom + 1):
        for c in range(left, right + 1):
            cell = ws.cell(r, c)
            b = cell.border
            cell.border = Border(
                left=MEDIUM if c == left else b.left, right=MEDIUM if c == right else b.right,
                top=MEDIUM if r == top else b.top, bottom=MEDIUM if r == bottom else b.bottom)


def add_pct_rules(ws, ref):
    ws.conditional_formatting.add(ref, CellIsRule(
        operator="greaterThanOrEqual", formula=["0.95"], fill=FILL("C6EFCE"), font=Font(bold=True, color="006100")))
    ws.conditional_formatting.add(ref, CellIsRule(
        operator="between", formula=["0.8", "0.9499"], fill=FILL("FFEB9C"), font=Font(bold=True, color="9C5700")))
    ws.conditional_formatting.add(ref, CellIsRule(
        operator="lessThan", formula=["0.8"], fill=FILL("FFC7CE"), font=Font(bold=True, color="9C0006")))


ENV_COLS = ["Service", "Group Feature", "Passed", "Failed", "Ongo", "Norun", "Blocked", "Skip",
            "Total TC", "% Exec", "% Success", "Tiến độ", "Bug / Note", "Tàu dự kiến"]
ENV_WIDTHS = [22, 24, 9, 9, 9, 9, 9, 9, 11, 10, 11, 13, 28, 22]


def build_env_table(ws, top, env, services, meta, bugs_by_service):
    """Bảng tổng hợp 1 môi trường. Trả về (dòng cuối, dòng total)."""
    first_col, last_col = 2, 2 + len(ENV_COLS) - 1   # B..O
    st = STATUS_COL[env]
    lc = get_column_letter(last_col)

    # Tiêu đề môi trường (ô cam như mẫu)
    ws.cell(top, first_col, f"{env} - LC").font = Font(bold=True, color="FFFFFF", size=12)
    ws.merge_cells(start_row=top, start_column=first_col, end_row=top, end_column=first_col + 1)
    style_range(ws, f"B{top}:C{top}", fill=ORANGE, align=LEFT, border=None)
    ws.row_dimensions[top].height = 22

    band = top + 2
    ws.merge_cells(f"B{band}:{lc}{band}")
    ws.cell(band, 2, f"KẾT QUẢ TEST MÔI TRƯỜNG {env}")
    style_range(ws, f"B{band}:{lc}{band}", fill=SALMON, font=Font(bold=True, color="833C0B"), align=CENTER)

    head = band + 1
    for i, name in enumerate(ENV_COLS):
        ws.cell(head, first_col + i, name)
    style_range(ws, f"B{head}:{lc}{head}", fill=BLUE, font=Font(bold=True, color="FFFFFF"), align=CENTER)
    ws.row_dimensions[head].height = 30

    gf = meta.get("group_feature", {}) or {}
    r = head
    for svc in services:
        r += 1
        f = f"$B{r}"
        cnt = lambda s: f'=COUNTIFS({rng("C")},{f},{rng(st)},"{s}")'  # noqa: E731
        values = [
            svc, gf.get(svc, meta.get("module", "")),
            cnt("Passed"), cnt("Failed"), cnt("Ongoing"), cnt("Norun"), cnt("Blocked"), cnt("Skip"),
            f'=COUNTIF({rng("C")},{f})',
            f"=IF(J{r}=0,0,(J{r}-G{r}-F{r})/J{r})",
            f"=IF(D{r}+E{r}=0,0,D{r}/(D{r}+E{r}))",
            f'=IF(J{r}=0,"-",IF(G{r}+F{r}=0,"Done",IF(G{r}+F{r}=J{r},"Open","In progress")))',
            ", ".join(bugs_by_service.get(svc, [])),
            meta.get("release", ""),
        ]
        for i, v in enumerate(values):
            ws.cell(r, first_col + i, v)
        style_range(ws, f"B{r}:{lc}{r}", align=CENTER)
        ws.cell(r, 2).alignment = LEFT
        ws.cell(r, 3).alignment = LEFT
        ws.cell(r, 14).alignment = LEFT
        for c in "DEFGHIJ":
            ws[f"{c}{r}"].number_format = "0"
        ws[f"K{r}"].number_format = "0.0%"
        ws[f"L{r}"].number_format = "0.0%"
        ws[f"D{r}"].font = Font(bold=True, color="006100")
        ws[f"E{r}"].font = Font(bold=True, color="9C0006")

    total = r + 1
    first_data = head + 1
    ws.cell(total, 2, "Total")
    for c in "DEFGHIJ":
        ws[f"{c}{total}"] = f"=SUM({c}{first_data}:{c}{r})"
    ws[f"K{total}"] = f"=IF(J{total}=0,0,(J{total}-G{total}-F{total})/J{total})"
    ws[f"L{total}"] = f"=IF(D{total}+E{total}=0,0,D{total}/(D{total}+E{total}))"
    ws[f"M{total}"] = f'=IF(J{total}=0,"-",IF(G{total}+F{total}=0,"Done",IF(G{total}+F{total}=J{total},"Open","In progress")))'
    style_range(ws, f"B{total}:{lc}{total}", fill=TOTAL_FILL, font=Font(bold=True, size=11), align=CENTER)
    ws[f"K{total}"].number_format = "0.0%"
    ws[f"L{total}"].number_format = "0.0%"
    ws.row_dimensions[total].height = 22

    add_pct_rules(ws, f"K{first_data}:L{total}")
    prog = f"M{first_data}:M{total}"
    ws.conditional_formatting.add(prog, CellIsRule(operator="equal", formula=['"Done"'],
                                                   fill=FILL("C6EFCE"), font=Font(bold=True, color="006100")))
    ws.conditional_formatting.add(prog, CellIsRule(operator="equal", formula=['"In progress"'],
                                                   fill=FILL("FFEB9C"), font=Font(bold=True, color="9C5700")))
    ws.conditional_formatting.add(prog, CellIsRule(operator="equal", formula=['"Open"'],
                                                   fill=FILL("EDEDED"), font=Font(bold=True, color=GREY_TXT)))

    outline(ws, band, first_col, total, last_col)
    return total + 1, head, total


def build_breakdown(ws, top, envs):
    """Thống kê theo Priority và Type."""
    for col_start, title, field_col, values in ((2, "THEO PRIORITY", "D", PRIORITIES),
                                               (9, "THEO TYPE", "E", TYPES)):
        cols = ["Nhóm", "Tổng"] + [f"{e} Passed" for e in envs] + [f"{e} Failed" for e in envs]
        end_col = col_start + len(cols) - 1
        a, z = get_column_letter(col_start), get_column_letter(end_col)
        ws.merge_cells(f"{a}{top}:{z}{top}")
        ws.cell(top, col_start, title)
        style_range(ws, f"{a}{top}:{z}{top}", fill=SALMON, font=Font(bold=True, color="833C0B"), align=CENTER)
        for i, name in enumerate(cols):
            ws.cell(top + 1, col_start + i, name)
        style_range(ws, f"{a}{top + 1}:{z}{top + 1}", fill=BLUE, font=Font(bold=True, color="FFFFFF"), align=CENTER)
        r = top + 1
        for v in values:
            r += 1
            ws.cell(r, col_start, v)
            ws.cell(r, col_start + 1, f'=COUNTIF({rng(field_col)},"{v}")')
            i = col_start + 2
            for st in ("Passed", "Failed"):
                for e in envs:
                    ws.cell(r, i, f'=COUNTIFS({rng(field_col)},"{v}",{rng(STATUS_COL[e])},"{st}")')
                    i += 1
            style_range(ws, f"{a}{r}:{z}{r}", align=CENTER)
            ws.cell(r, col_start).alignment = LEFT
        outline(ws, top, col_start, r, end_col)
    return top + 2 + max(len(PRIORITIES), len(TYPES)) + 1


def build_report(wb, meta, cases):
    ws = wb.create_sheet("Report", 0)
    ws.sheet_view.showGridLines = False
    ws.sheet_properties.tabColor = ORANGE
    ws.column_dimensions["A"].width = 3
    for i, w in enumerate(ENV_WIDTHS):
        ws.column_dimensions[get_column_letter(2 + i)].width = w

    envs = [e for e in meta.get("envs", ["CI", "UAT"]) if e in STATUS_COL] or ["CI", "UAT"]

    # Tiêu đề
    ws.merge_cells("B1:O1")
    ws["B1"] = "TEST REPORT - " + (meta.get("project") or meta.get("module") or "")
    ws["B1"].font = Font(bold=True, size=16, color=NAVY)
    ws["B1"].alignment = LEFT
    ws.row_dimensions[1].height = 28

    # Khối thông tin dự án (như mẫu)
    info = [
        ("Project Name:", meta.get("project", "")),
        ("Module/Feature:", meta.get("module", "")),
        ("Tester:", meta.get("tester", "")),
        ("Start date:", meta.get("start_date") or date.today().strftime("%d/%m/%Y")),
        ("Jira:", meta.get("jira", "")),
        ("Ngày xuất:", date.today().strftime("%d/%m/%Y")),
    ]
    for i, (k, v) in enumerate(info):
        r = 3 + i
        ws.cell(r, 2, k).font = Font(bold=True)
        ws.cell(r, 2).fill = FILL(TOTAL_FILL)
        ws.merge_cells(start_row=r, start_column=3, end_row=r, end_column=5)
        ws.cell(r, 3, v).alignment = CENTER
        style_range(ws, f"B{r}:E{r}")
    outline(ws, 3, 2, 3 + len(info) - 1, 5)

    # KPI nhanh (bên phải khối info)
    kpis = [
        ("Tổng TC", f'=COUNTA({rng("A")})', "0"),
        ("Auto (Y)", f'=COUNTIF({rng("M")},"Y")', "0"),
        ("% Auto", f'=IF(H4=0,0,H5/H4)', "0.0%"),
        ("Bug đã log", f'=COUNTA({rng("N")})-COUNTIF({rng("N")},"-")', "0"),
    ]
    ws.merge_cells("G3:J3")
    ws["G3"] = "TỔNG QUAN"
    style_range(ws, "G3:J3", fill=NAVY, font=Font(bold=True, color="FFFFFF"), align=CENTER)
    for i, (k, f, fmt) in enumerate(kpis):
        r = 4 + i
        ws.cell(r, 7, k).font = Font(bold=True)
        ws.cell(r, 7).fill = FILL(TOTAL_FILL)
        ws.cell(r, 8, f).number_format = fmt
        ws.cell(r, 8).font = Font(bold=True, size=12, color=NAVY)
        style_range(ws, f"G{r}:H{r}", align=CENTER)
    # Chú thích màu
    legend = [("Passed", "C6EFCE", "006100"), ("Failed", "FFC7CE", "9C0006"),
              ("Blocked", "FFE0B2", "9C5700"), ("Norun", "EDEDED", "595959")]
    for i, (name, bg, fg) in enumerate(legend):
        c = ws.cell(4 + i, 10, name)
        c.fill, c.font, c.alignment, c.border = FILL(bg), Font(bold=True, color=fg), CENTER, BORDER
    ws["I4"] = "Chú thích:"
    ws["I4"].font = Font(italic=True, color=GREY_TXT)
    ws["I4"].alignment = Alignment(horizontal="right")
    outline(ws, 3, 7, 7, 10)

    services = list(dict.fromkeys(c["module"] for c in cases if c["module"])) or ["(chưa có module)"]
    bugs = {}
    for c in cases:
        if c["bug_id"] not in ("", "-"):
            bugs.setdefault(c["module"], [])
            if c["bug_id"] not in bugs[c["module"]]:
                bugs[c["module"]].append(c["bug_id"])

    row = 11
    totals = {}
    for env in envs:
        row, head, total = build_env_table(ws, row, env, services, meta, bugs)
        totals[env] = (head, total)
        row += 2

    row = build_breakdown(ws, row, envs) + 2

    # Biểu đồ trạng thái theo môi trường (đọc dòng Total)
    chart_col = ["B", "I"]
    for i, env in enumerate(envs[:2]):
        head, total = totals[env]
        # Dùng biểu đồ cột (không dùng pie): khi 1 trạng thái chiếm gần hết, pie dồn các lát
        # nhỏ vào 1 chỗ làm nhãn chồng lên nhau. Mỗi trạng thái 1 cột riêng nên nhãn không đè.
        from openpyxl.chart.series import DataPoint
        bar = BarChart()
        bar.type = "col"
        bar.title = f"Trạng thái {env}"
        bar.add_data(Reference(ws, min_col=4, max_col=9, min_row=total), from_rows=True, titles_from_data=False)
        bar.set_categories(Reference(ws, min_col=4, max_col=9, min_row=head))
        bar.legend = None
        bar.gapWidth = 60
        bar.y_axis.title = "Số TC"
        bar.y_axis.majorGridlines = None
        bar.y_axis.delete = False
        bar.x_axis.delete = False
        bar.dataLabels = DataLabelList()
        bar.dataLabels.showVal = True
        bar.dataLabels.showSerName = False
        bar.dataLabels.showCatName = False
        bar.dataLabels.showLegendKey = False
        bar.dataLabels.showPercent = False
        bar.dataLabels.position = "outEnd"
        bar.height, bar.width = 8, 13
        colors = ["70AD47", "FF0000", "FFC000", "A5A5A5", "ED7D31", "5B9BD5"]
        s = bar.series[0]
        for idx, color in enumerate(colors):
            pt = DataPoint(idx=idx)
            pt.graphicalProperties.solidFill = color
            pt.graphicalProperties.line.solidFill = color
            s.dPt.append(pt)
        ws.add_chart(bar, f"{chart_col[i]}{row}")

    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    return ws


# ======================================================================
def export(meta, cases, out):
    if not cases:
        raise SystemExit("ERROR: không có test case nào để xuất")
    wb = Workbook()
    wb.remove(wb.active)
    build_tc_sheet(wb, cases)
    build_report(wb, meta, cases)
    wb.active = 0
    wb.calculation.fullCalcOnLoad = True  # Excel tính lại công thức khi mở file
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("json", nargs="?", help="file JSON test case")
    ap.add_argument("--from-xlsx", help="file .xlsx 16 cột có sẵn cần làm đẹp lại + thêm Report")
    ap.add_argument("-o", "--out", help="file .xlsx đầu ra")
    for k in ("project", "module", "tester", "start-date", "jira", "release"):
        ap.add_argument(f"--{k}")
    ap.add_argument("--envs", help="vd: CI,UAT")
    a = ap.parse_args()

    if a.from_xlsx:
        meta, cases = {}, load_xlsx(a.from_xlsx)
        src = Path(a.from_xlsx)
    elif a.json:
        meta, cases = load_json(a.json)
        src = Path(a.json)
    else:
        ap.print_help()
        sys.exit(2)

    for k in ("project", "module", "tester", "start_date", "jira", "release"):
        v = getattr(a, k)
        if v:
            meta[k] = v
    if a.envs:
        meta["envs"] = [e.strip().upper() for e in a.envs.split(",")]
    if not meta.get("tester"):
        testers = {c["tester"] for c in cases if c["tester"] not in ("", "-")}
        meta["tester"] = ", ".join(sorted(testers))

    out = Path(a.out) if a.out else src.with_name(src.stem + "_report.xlsx")
    if out.resolve() == src.resolve():
        raise SystemExit("ERROR: file đầu ra trùng file nguồn, dùng -o để đặt tên khác")
    export(meta, cases, out)
    print(f"Saved: {out}  ({len(cases)} test case)")


if __name__ == "__main__":
    main()

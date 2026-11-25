"""Validate file test case .xlsx theo chuẩn 16 cột trong AGENTS.md (chain PHARMACY).

Usage: py reports/validate_testcases.py <file.xlsx> [--sheet <tên sheet>]
Mặc định đọc sheet "Test Cases" nếu có, nếu không thì đọc sheet đầu tiên.
Exit code: 0 = PASS, 1 = có vi phạm, 2 = lỗi vận hành (không đọc được file, sai header...).
"""
import re
import sys

try:
    from openpyxl import load_workbook
except ImportError:
    print("ERROR: thiếu thư viện openpyxl. Cài bằng: py -m pip install --user openpyxl")
    sys.exit(2)

HEADERS = [
    "TC_ID", "Title", "Module", "Priority", "Type", "Preconditions", "Test Data",
    "Steps", "Expected Result", "Tags", "Status CI", "Status UAT", "Auto (Y/N)",
    "Bug ID", "Tester", "Notes",
]
PRIORITIES = {"Critical", "High", "Medium", "Low"}
TYPES = {"Functional", "Non-functional", "Regression", "Smoke", "E2E"}
TAGS = {"#smoke", "#regression", "#critical", "#happy-path", "#negative", "#boundary",
        "#api", "#ui", "#e2e", "#performance", "#security"}
STATUSES = {"Passed", "Failed", "Blocked", "Norun"}
VERBS = {"Navigate", "Click", "Tap", "Enter", "Select", "Verify", "Assert", "Hover", "Upload",
         "Scroll", "Swipe", "Send", "Call", "Measure", "Compare", "Set", "Mock"}
DEFAULT_AUTO = {"Smoke": "Y", "Regression": "Y", "E2E": "Y", "Functional": "Y", "Non-functional": "N"}
VAGUE_DATA = ["dữ liệu hợp lệ", "dữ liệu không hợp lệ", "valid data", "invalid data"]
TC_ID_RE = re.compile(r"^TC(_[A-Z0-9]+){2,}_\d{3}$")
STEP_RE = re.compile(r"^\d+\.\s+(\S+)")


def text(v):
    return "" if v is None else str(v).strip()


def validate(path, sheet_name=None):
    try:
        wb = load_workbook(path)
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: không mở được file: {exc}")
        return 2
    if sheet_name:
        ws = wb[sheet_name]
    elif "Test Cases" in wb.sheetnames:  # file xuất từ export_testcases.py có sheet Report đứng đầu
        ws = wb["Test Cases"]
    else:
        ws = wb.worksheets[0]

    header = [text(c.value) for c in ws[1]][: len(HEADERS)]
    if header != HEADERS:
        print("ERROR: header sai. Cần đúng 16 cột theo thứ tự:\n  " + " | ".join(HEADERS))
        print("  Thực tế: " + " | ".join(header))
        return 2

    errors, seen_ids = [], set()
    happy, negative, rows = 0, 0, 0

    for r in range(2, ws.max_row + 1):
        cells = [ws.cell(row=r, column=c + 1) for c in range(len(HEADERS))]
        vals = {h: text(c.value) for h, c in zip(HEADERS, cells)}
        if not any(vals.values()):
            continue
        rows += 1
        tid = vals["TC_ID"] or f"(row {r})"

        def err(msg):
            errors.append(f"[row {r}] {tid}: {msg}")

        for h, v in vals.items():
            if v.lower() == "none":
                err(f"cột '{h}' chứa chữ 'None' (dùng '-')")
            if "\\n" in v:
                err(f"cột '{h}' chứa chuỗi literal '\\n' thay vì xuống dòng thật")

        if not TC_ID_RE.match(vals["TC_ID"]):
            err("TC_ID sai format TC_[MODULE]_[FEATURE]_[NNN] (tối thiểu 3 segment)")
        if vals["TC_ID"] in seen_ids:
            err("TC_ID bị trùng")
        seen_ids.add(vals["TC_ID"])

        if not vals["Title"].startswith("Verify ") or " khi " not in vals["Title"]:
            err("Title phải dạng 'Verify ... khi ...'")
        if vals["Priority"] not in PRIORITIES:
            err(f"Priority '{vals['Priority']}' không thuộc {sorted(PRIORITIES)}")
        if vals["Type"] not in TYPES:
            err(f"Type '{vals['Type']}' không thuộc {sorted(TYPES)}")
        for h in ("Module", "Preconditions", "Expected Result"):
            if not vals[h]:
                err(f"cột '{h}' rỗng")

        if not vals["Test Data"]:
            err("Test Data rỗng")
        elif any(p in vals["Test Data"].lower() for p in VAGUE_DATA):
            err("Test Data mơ hồ ('dữ liệu hợp lệ'/'valid data')")

        steps = [s.strip() for s in vals["Steps"].splitlines() if s.strip()]
        if not steps:
            err("Steps rỗng")
        for s in steps:
            m = STEP_RE.match(s)
            if not m:
                err(f"step không đánh số 'N. ...': '{s}'")
            elif m.group(1) not in VERBS:
                err(f"verb '{m.group(1)}' không thuộc whitelist: '{s}'")
        if len(steps) > 1 and not cells[7].alignment.wrap_text:
            err("Steps chưa bật wrap_text")
        if "\n" in vals["Expected Result"] and not cells[8].alignment.wrap_text:
            err("Expected Result chưa bật wrap_text")

        tags = vals["Tags"].split()
        if not tags:
            err("Tags rỗng")
        bad = [t for t in tags if t not in TAGS]
        if bad:
            err(f"tag ngoài enum: {bad}")
        if "#happy-path" in tags:
            happy += 1
        if "#negative" in tags:
            negative += 1
        if "#api" in tags and not re.search(r"HTTP \d{3}", vals["Expected Result"]):
            err("case #api thiếu 'HTTP <code>' trong Expected Result")

        for h in ("Status CI", "Status UAT"):
            if vals[h] not in STATUSES:
                err(f"{h} '{vals[h]}' không thuộc {sorted(STATUSES)}")
        if "Failed" in (vals["Status CI"], vals["Status UAT"]) and vals["Bug ID"] in ("", "-"):
            err("case Failed nhưng chưa có Bug ID")
        for h in ("Bug ID", "Tester"):
            if not vals[h]:
                err(f"cột '{h}' rỗng (dùng '-')")

        auto = vals["Auto (Y/N)"]
        if auto not in ("Y", "N"):
            err("Auto (Y/N) chỉ được là 'Y' hoặc 'N'")
        elif vals["Type"] in DEFAULT_AUTO and auto != DEFAULT_AUTO[vals["Type"]]:
            if f"Auto={auto} vì" not in vals["Notes"]:
                err(f"Auto lệch mặc định của Type, Notes cần 'Auto={auto} vì ...'")

        if "chain_id: PHARMACY" not in vals["Notes"]:
            err("Notes thiếu 'chain_id: PHARMACY'")

    if rows == 0:
        print("ERROR: file không có test case nào")
        return 2
    if happy < 1:
        errors.append("[coverage] cần tối thiểu 1 case #happy-path")
    if negative < 2:
        errors.append(f"[coverage] cần tối thiểu 2 case #negative (hiện có {negative})")

    if errors:
        print(f"FAIL: {len(errors)} vi phạm trong {rows} test case")
        for e in errors:
            print("  - " + e)
        return 1
    print(f"PASS: {rows} test case ({happy} happy-path, {negative} negative)")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(2)
    sheet = None
    if "--sheet" in args:
        i = args.index("--sheet")
        sheet = args[i + 1]
        del args[i:i + 2]
    sys.exit(validate(args[0], sheet))

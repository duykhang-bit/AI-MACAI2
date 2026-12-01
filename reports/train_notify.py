"""Gửi danh sách ticket thuộc tàu sắp tới (Fix Version có ngày >= hôm nay) qua FPT Chat.

Component theo dõi:
  - NTSALES · Promotion/Voucher  (Fix Version dạng "FSS release/YYYYMMDD")
  - FP · family_package          (Fix Version dạng "Release/YYYYMMDD")

Token RAI (Keycloak, sống 30 phút) được tự làm mới:
  1. Nếu có biến môi trường RAI_REFRESH_TOKEN -> đổi ra access token mới qua Keycloak,
     lưu refresh token mới (nếu Keycloak xoay vòng) và ghi access token vào .kiro/settings/mcp.json.
  2. Nếu không có -> dùng Authorization đang có trong mcp.json (phải còn hạn).

Chạy:
  py reports/train_notify.py            # gửi tin
  py reports/train_notify.py --dry-run  # chỉ in nội dung, không gửi
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MCP_JSON = ROOT / ".kiro" / "settings" / "mcp.json"
MCP_SERVER = "ai-context-engine-company"
TOKEN_URL = "https://keycloak.frt.vn/realms/ain-prod/protocol/openid-connect/token"
CLIENT_ID = "portal"
CHAIN_ID = "PHARMACY"
# Nơi nhận tin. "component" = chỉ gửi ticket thuộc component đó.
TARGETS = [
    {"key": "me", "name": "khangld10 (tất cả)", "user_emails": ["khangld10@fpt.com"]},
    {"key": "family", "name": "[FP Code] Internal (family)", "group_id": "6a6da6ffe259d4b2d4307ec0",
     "component": "family_package", "skip_if_empty": True},
    {"key": "promotion", "name": "Team Promotion (promotion)", "group_id": "686c88584961265fb2652522",
     "component": "Promotion/Voucher", "skip_if_empty": True, "exclude_qc": True},
]
JQL = (
    '((project = NTSALES AND component = "Promotion/Voucher") '
    "OR (project = FP AND component = family_package)) "
    "AND fixVersion in unreleasedVersions() ORDER BY key ASC"
)
# Cloudflare (rai.frt.vn, keycloak.frt.vn) chặn User-Agent mặc định "Python-urllib"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) train-notify/1.0"
JIRA_BROWSE = "https://reqs.frt.vn/browse/"
MAX_CHARS = 1900  # send_fpt_chat cắt ở 2000 ký tự
def log(msg: str) -> None:
    print(f"[{dt.datetime.now():%Y-%m-%d %H:%M:%S}] {msg}")


# ---------------------------------------------------------------- token
def jwt_exp(token: str) -> int:
    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        return int(json.loads(base64.urlsafe_b64decode(payload))["exp"])
    except Exception:
        return 0


def save_user_env(name: str, value: str) -> None:
    """Lưu biến môi trường cấp User (Windows) để lần chạy sau dùng."""
    os.environ[name] = value
    if sys.platform == "win32":
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, value)


def get_refresh_token() -> str | None:
    tok = os.environ.get("RAI_REFRESH_TOKEN")
    if not tok and sys.platform == "win32":
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
                tok = winreg.QueryValueEx(k, "RAI_REFRESH_TOKEN")[0]
        except OSError:
            tok = None
    return tok or None


def load_mcp_config() -> dict:
    return json.loads(MCP_JSON.read_text(encoding="utf-8"))


def write_access_token(access: str) -> None:
    cfg = load_mcp_config()
    cfg["mcpServers"][MCP_SERVER].setdefault("headers", {})["Authorization"] = f"Bearer {access}"
    MCP_JSON.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")


def get_access_token() -> str:
    refresh = get_refresh_token()
    if refresh:
        body = urllib.parse.urlencode(
            {"grant_type": "refresh_token", "client_id": CLIENT_ID, "refresh_token": refresh}
        ).encode()
        try:
            req = urllib.request.Request(TOKEN_URL, data=body, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.loads(r.read())
        except urllib.error.HTTPError as e:
            raise SystemExit(
                f"Làm mới token thất bại ({e.code}): {e.read().decode(errors='replace')}. "
                "Refresh token có thể đã hết hạn, lấy refresh token mới từ rai.frt.vn."
            )
        access = data["access_token"]
        if data.get("refresh_token") and data["refresh_token"] != refresh:
            save_user_env("RAI_REFRESH_TOKEN", data["refresh_token"])
        write_access_token(access)
        log("Đã làm mới access token qua refresh token")
        return access

    auth = load_mcp_config()["mcpServers"][MCP_SERVER].get("headers", {}).get("Authorization", "")
    access = auth.removeprefix("Bearer ").strip()
    if jwt_exp(access) <= time.time() + 60:
        raise SystemExit(
            "Không có RAI_REFRESH_TOKEN và token trong mcp.json đã hết hạn. "
            "Set RAI_REFRESH_TOKEN để script tự làm mới token."
        )
    return access


# ---------------------------------------------------------------- MCP client
class McpClient:
    """Client tối giản cho MCP streamable HTTP (JSON-RPC, có thể trả về SSE)."""

    def __init__(self, url: str, token: str, extra_headers: dict | None = None):
        self.url = url
        self.token = token
        self.extra_headers = extra_headers or {}
        self.session_id: str | None = None
        self._id = 0

    def _post(self, payload: dict) -> dict | None:
        headers = {
            **self.extra_headers,  # X-Jira-Token, X-Member-Id... từ mcp.json
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "Authorization": f"Bearer {self.token}",
            "User-Agent": USER_AGENT,
        }
        if self.session_id:
            headers["Mcp-Session-Id"] = self.session_id
        req = urllib.request.Request(self.url, data=json.dumps(payload).encode(), headers=headers)
        with urllib.request.urlopen(req, timeout=120) as r:
            sid = r.headers.get("Mcp-Session-Id")
            if sid:
                self.session_id = sid
            raw = r.read().decode("utf-8", errors="replace")
            ctype = r.headers.get("Content-Type", "")
        if "id" not in payload or not raw.strip():
            return None
        if "text/event-stream" in ctype:
            for line in raw.splitlines():
                if line.startswith("data:"):
                    msg = json.loads(line[5:].strip())
                    if msg.get("id") == payload["id"]:
                        return msg
            raise RuntimeError(f"Không thấy response trong SSE: {raw[:300]}")
        return json.loads(raw)

    def _request(self, method: str, params: dict) -> dict:
        self._id += 1
        msg = self._post({"jsonrpc": "2.0", "id": self._id, "method": method, "params": params})
        if msg is None or "error" in msg:
            raise RuntimeError(f"MCP {method} lỗi: {msg}")
        return msg["result"]

    def initialize(self) -> None:
        self._request(
            "initialize",
            {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "train-notify", "version": "1.0"},
            },
        )
        self._post({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def call(self, tool: str, args: dict) -> dict:
        result = self._request("tools/call", {"name": tool, "arguments": args})
        if result.get("isError"):
            raise RuntimeError(f"Tool {tool} lỗi: {result}")
        if result.get("structuredContent"):
            sc = result["structuredContent"]
            return sc.get("result", sc) if isinstance(sc, dict) else sc
        text = "".join(c.get("text", "") for c in result.get("content", []) if c.get("type") == "text")
        return json.loads(text)


# ---------------------------------------------------------------- logic
def fetch_issues(mcp: McpClient) -> list[dict]:
    issues, start = [], 0
    while True:
        page = mcp.call(
            "jira_search",
            {"chain_id": CHAIN_ID, "jql": JQL, "start_at": start, "max_results": 100},
        )
        batch = page.get("results", [])
        issues.extend(batch)
        start += len(batch)
        if not batch or start >= page.get("total", 0):
            return issues


def upcoming_trains(issues: list[dict], today: dt.date) -> dict[str, list[dict]]:
    trains: dict[str, list[dict]] = {}
    for it in issues:
        for ver in it.get("fix_versions") or []:
            m = re.search(r"(\d{8})", ver)
            if not m:
                continue
            try:
                day = dt.datetime.strptime(m.group(1), "%Y%m%d").date()
            except ValueError:
                continue
            if day >= today:
                trains.setdefault(ver, []).append({**it, "_day": day})
    return dict(sorted(trains.items(), key=lambda kv: (kv[1][0]["_day"], kv[0])))


WEEKDAYS = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "CN"]


def build_messages(trains: dict[str, list[dict]], today: dt.date) -> list[str]:
    header = f"🚢 Tàu sắp tới (check {today:%d/%m/%Y})\n"
    if not trains:
        return [header + "\nKhông có ticket nào thuộc tàu sắp tới."]
    lines: list[str] = []
    for ver, items in trains.items():
        day = items[0]["_day"]
        lines.append(f"\n📦 {ver} - {WEEKDAYS[day.weekday()]} {day:%d/%m} ({len(items)} ticket)")
        for it in sorted(items, key=lambda x: x["key"]):
            s = it.get("summary", "")
            s = s if len(s) <= 50 else s[:50] + "…"
            lines.append(f"• [{it.get('status', '')}] {s}\n  {JIRA_BROWSE}{it['key']}")
    msgs, cur = [], header
    for ln in lines:
        if len(cur) + len(ln) + 1 > MAX_CHARS:
            msgs.append(cur)
            cur = "(tiếp)\n"
        cur += ln + "\n"
    msgs.append(cur)
    return msgs


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="Chỉ in nội dung, không gửi")
    ap.add_argument("--only", choices=[t["key"] for t in TARGETS],
                    help="Chỉ gửi cho 1 nơi: me = tin riêng, family = group [FP Code] Internal, "
                         "promotion = group Team Promotion")
    args = ap.parse_args()

    today = dt.date.today()
    token = get_access_token()
    srv = load_mcp_config()["mcpServers"][MCP_SERVER]
    mcp = McpClient(srv["url"], token, srv.get("headers"))
    mcp.initialize()

    issues = fetch_issues(mcp)
    trains = upcoming_trains(issues, today)
    log(f"Lấy {len(issues)} ticket, {sum(len(v) for v in trains.values())} ticket thuộc {len(trains)} tàu sắp tới")

    errors = []
    for target in TARGETS:
        if args.only and target["key"] != args.only:
            continue
        if target.get("component"):
            sub = {v: [i for i in items
                       if target["component"] in (i.get("components") or [])
                       # exclude_qc: bỏ ticket test của QC (summary bắt đầu bằng "[QC]")
                       and not (target.get("exclude_qc") and i.get("summary", "").lstrip().upper().startswith("[QC]"))]
                   for v, items in trains.items()}
            sub = {v: items for v, items in sub.items() if items}
            if not sub and target.get("skip_if_empty"):
                log(f"{target['name']}: không có tàu sắp tới, bỏ qua")
                continue
        else:
            sub = trains
        msgs = build_messages(sub, today)
        dest = {k: target[k] for k in ("user_emails", "group_id") if k in target}
        for m in msgs:
            if args.dry_run:
                print(f"--- {target['name']} ---\n{m}")
                continue
            res = mcp.call("send_fpt_chat", {"text": m, **dest})
            if not res.get("success"):
                errors.append(f"{target['name']}: {res}")
                break
        else:
            if not args.dry_run:
                log(f"Đã gửi {len(msgs)} tin cho {target['name']}")
    if errors:
        raise SystemExit("Gửi FPT Chat thất bại: " + "; ".join(errors))


if __name__ == "__main__":
    try:
        main()
    except SystemExit as e:
        if e.code not in (0, None):
            log(f"LỖI: {e.code}")
        raise
    except Exception as e:  # ghi log để Task Scheduler có dấu vết
        log(f"LỖI: {e!r}")
        raise
#Start-ScheduledTask 'RAI Train Notify'
#py reports\train_notify.py --only family
#py reports\train_notify.py --only promotion --dry-run




# TC Dashboard

Dashboard chạy local, dùng để gen test case từ ticket Jira. Bấm gửi là Kiro CLI chạy ngầm, gen theo chuẩn trong `AGENTS.md` (16 cột), xuất file bằng `reports/export_testcases.py` và kiểm tra bằng `reports/validate_testcases.py`.

## Cài một lần

1. Node 18 trở lên, Python có `openpyxl`.
2. Kiro CLI: `irm https://cli.kiro.dev/install.ps1 | iex` (cài vào `%LOCALAPPDATA%\Kiro-Cli\`).
3. Đăng nhập: `& "$env:LOCALAPPDATA\Kiro-Cli\kiro-cli.exe" login`.

## Chạy

```powershell
node tc-dashboard/server.js
```

Mở http://localhost:5173. Hoặc bấm đúp `tc-dashboard/start.cmd`.

## Luồng

1. Nhập link hoặc mã ticket. Có thể thêm link Confluence, mô tả, ảnh và file bất kỳ (HTML wireframe, PDF, Excel...). Kéo thả, chọn file, hoặc Ctrl+V để dán screenshot.
2. Bấm **🚀 Gửi Kiro gen**. Server lưu request vào `tc-dashboard/requests/<id>/` (`request.json`, `prompt.md`, `images/`, `files/`), rồi chạy `kiro-cli chat --no-interactive` với prompt qua stdin. Log nằm ở `run.log`.
3. Kiro CLI đọc ticket, ghi `progress.json` sau mỗi bước, ghi `cases.json`, chạy export và validate tới khi exit 0, rồi ghi `result.json`.
4. Dashboard tự cập nhật mỗi 5 giây, kêu bíp khi xong, hiện bảng TC và nút **⬇️ Tải Excel** (`reports/TC_<KEY>_<tên>.xlsx`).

Nút **🗑️** chuyển lần gen sang `requests/_deleted/` (file Excel giữ nguyên). Sửa `cases.json` bằng tay xong thì bấm **🔁 Export + Validate**.

## Giới hạn hiện tại

- Kiro CLI chưa kết nối được MCP `ai-context-engine-company`: server trả `Policy 'Trusted Hosts' rejected request`. Kiro CLI đọc ticket qua Jira REST thay thế, nên không đọc được Confluence. Cần spec Confluence thì dán nội dung vào ô mô tả hoặc đính kèm file.
- Tool được tự duyệt khi chạy ngầm: `read,write,shell,@ai-context-engine-company` (đổi bằng biến `KIRO_CLI_TRUST`).

## Cấu hình (biến môi trường)

| Biến | Mặc định |
|---|---|
| `TC_DASHBOARD_PORT` | `5173` |
| `KIRO_CLI_BIN` | tự tìm `%LOCALAPPDATA%\Kiro-Cli\kiro-cli.exe`, `C:\Program Files\Kiro-Cli\`, rồi `PATH` |
| `KIRO_CLI_TRUST` | `read,write,shell,@ai-context-engine-company` |
| `TC_PYTHON` | `py` |

Server chỉ nghe trên `127.0.0.1` và chặn request POST/DELETE từ origin khác.

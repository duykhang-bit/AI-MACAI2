# AGENTS.md — Chuỗi Nhà Thuốc (NT)

> File này là **context nền bắt buộc** cho mọi AI agent làm việc trong hệ sinh thái Nhà Thuốc.
> Đặt ở root của mỗi repository hoặc workspace. Đọc file này **trước bất kỳ file AGENTS.md nào khác**.
>
> Áp dụng cho tất cả role: **SM · TechLead · BA · Tester · DEV**

---

## Nhận dạng chuỗi

| Thông tin                 | Giá trị                                                            |
| ------------------------- | ------------------------------------------------------------------ |
| Tên hiện tại              | **Nhà Thuốc (NT)**                                                 |
| Tên cũ                    | Long Châu (đã đổi tên — không dùng "Long Châu" trong tài liệu mới) |
| Công ty                   | FPT Retail                                                         |
| `chain_id` (dùng cho MCP) | `PHARMACY`                                                         |

---

## MCP Server: `ai-context-engine-company`

> Công ty triển khai MCP server `ai-context-engine-company` để AI agent truy vấn dữ liệu nội bộ (Jira, Confluence, GitLab, v.v.).
> **Mọi truy vấn qua MCP server này đều BẮT BUỘC khai báo `chain_id` và `source_type`.**
> Không có 2 tham số này → MCP trả về kết quả sai chain hoặc sai nguồn.

### Tham số bắt buộc

| Tham số       | Giá trị cố định | Mô tả                                            |
| ------------- | --------------- | ------------------------------------------------ |
| `chain_id`    | `PHARMACY`      | Xác định chuỗi Nhà Thuốc — luôn dùng giá trị này |
| `source_type` | Xem bảng dưới   | Loại nguồn dữ liệu cần truy vấn                  |

### Giá trị `source_type`

| `source_type` | Dùng khi nào                                            | Ví dụ truy vấn                                  |
| ------------- | ------------------------------------------------------- | ----------------------------------------------- |
| `ticket`      | Tra cứu một Jira ticket cụ thể theo mã                  | "tìm ticket NSC-3115 comment"                    |
| `jira`        | Tìm kiếm rộng trong Jira: sprint, backlog, filter, epic | "các ticket đang In Progress của sprint này"    |
| `confluence`  | Tìm kiếm tài liệu, page trong Confluence                | "spec tính năng thanh toán VPBank"              |
| `git_repo`    | Tra cứu code, file, commit, MR trong GitLab             | "xem implementation của ServiceOrderController" |

### Quy tắc sử dụng MCP

1. **Luôn khai báo `chain_id: PHARMACY`** — không bỏ qua dù truy vấn có vẻ rõ ràng.
2. **Chọn đúng `source_type`** — sai source_type → không tìm được hoặc trả kết quả không liên quan.
3. Nếu cần tìm ở nhiều nguồn → gọi MCP nhiều lần với `source_type` khác nhau.
4. Không tự suy đoán nội dung ticket/page — luôn query MCP trước khi xử lý.

### Ví dụ prompt chuẩn (copy-paste ready)

```
# Tra cứu ticket cụ thể
chain_id: PHARMACY
source_type: ticket
query: NSC-3115 — lấy toàn bộ comment và trạng thái hiện tại

# Tìm kiếm trong Jira
chain_id: PHARMACY
source_type: jira
query: các bug đang Open thuộc epic thanh toán

# Tìm tài liệu Confluence
chain_id: PHARMACY
source_type: confluence
query: spec flow trả hàng đơn dịch vụ

# Xem code GitLab
chain_id: PHARMACY
source_type: git_repo
query: ServiceOrderController — xem implementation finishOrder
```

---

## Jira

### Project Keys

| Project Key            | Nhóm phụ trách                                   | Ví dụ ticket |
| ---------------------- | ------------------------------------------------ | ------------ |
| `NSC`                  | Pharmacy platform (SOService, OMS, BE RSA, v.v.) | `NSC-3115`   |
| `NTSALES`              | Bán hàng NT: Promotion/Voucher, RSA, Pricetag     | `NTSALES-6383` |
| `FP`                   | Family Package (be-family-api, referral, quiz)   | `FP-1430`    |
| _(thêm khi biết thêm)_ |                                                  |              |

### Quy ước ticket

- **Tên ticket:** `[NSC-XXXX] Mô tả ngắn gọn` — dùng mã ticket làm prefix khi đề cập trong doc/code
- **Labels chuẩn:** `bug` · `feature` · `tech-debt` · `hotfix`
- **Priority:** `Highest` / `High` / `Medium` / `Low`
- **Trạng thái flow:** `Open` → `In Progress` → `In Review` → `Testing` → `Done`

### Quy tắc khi làm việc với Jira

- Trước khi implement: đọc ticket đầy đủ qua MCP (`source_type: ticket`) — bao gồm comment, attachment
- Cập nhật trạng thái ticket khi bắt đầu và khi hoàn thành
- Link MR GitLab vào ticket: dán URL MR vào field "Development" hoặc comment

---

## Confluence

### Spaces

| Space Key         | Nội dung                       | Dùng khi              |
| ----------------- | ------------------------------ | --------------------- |
| _(điền khi biết)_ | BA specs, requirements         | Tìm đặc tả chức năng  |
| _(điền khi biết)_ | Technical design, architecture | Tìm thiết kế hệ thống |

### Quy ước page

- **Tiêu đề page:** `[PROJECT] Tên chức năng — Loại tài liệu` — ví dụ: `[SOService] Đơn hàng dịch vụ — API Contract`
- **Ngôn ngữ:** Tiếng Việt là chính; field API/code viết tiếng Anh
- Mỗi spec page phải có: **Mục tiêu · FR list · State machine (nếu có) · API contracts**

### Quy tắc khi làm việc với Confluence

- Tra cứu page liên quan trước khi viết tài liệu mới — tránh trùng lặp
- Link Confluence page vào Jira ticket ở field "Confluence Pages"

---

## GitLab

### Cấu trúc repository

```
NT Platform repositories — prefix chuẩn:
  frttmo-*        ← .NET services (OMS, Payment, Bravo Integration, ...)
  rsa-*           ← NestJS services (BE RSA, ...)
  web-*           ← React frontend (Web RSA, Web Return-home, ...)
```

### Branching convention

| Branch                  | Mục đích                                       | Tạo từ     |
| ----------------------- | ---------------------------------------------- | ---------- |
| `main`                  | Production — luôn là bản mới nhất              | —          |
| `ci`                    | Nhánh CI/CD — nhận MR từ feature/bugfix        | `main`     |
| `feature/NSC-XXXX-mo-ta` | Tính năng mới                                  | **`main`** |
| `bugfix/NSC-XXXX-mo-ta`  | Sửa bug                                        | **`main`** |
| `hotfix/NSC-XXXX-mo-ta`  | Fix khẩn trên production                       | **`main`** |
| `release/x.y.z`         | Nhánh release — duy nhất được merge vào `main` | `ci`       |

> **Tất cả nhánh feature/bugfix/hotfix đều tạo từ `main`** — vì `main` luôn là bản mới nhất.
>
> **Quy tắc đặt tên branch:** luôn có mã Jira ticket — ví dụ `feature/NSC-3115-so-service-cancel`.

### Commit message convention

```
[NSC-XXXX] <type>: <mô tả ngắn>

type: feat | fix | refactor | test | docs | chore
```

Ví dụ:

```
[NSC-3115] feat: add cancel endpoint for service order
[NSC-3115] fix: handle orderVersion conflict on finishOrder
```

### Merge Request (MR)

- **Title:** `[NSC-XXXX] Mô tả ngắn` — khớp với tên ticket Jira
- **Description template:**

  ```
  ## Jira
  Link: [NSC-XXXX](...)

  ## Thay đổi
  - ...

  ## Test đã làm
  - [ ] Unit test
  - [ ] Manual test on staging

  ## Checklist
  - [ ] Không có breaking change
  - [ ] Đã cập nhật tài liệu liên quan
  ```

- **Reviewer:** ít nhất 1 TechLead phải approve trước khi merge
- **Auto-merge:** Không được dùng trên nhánh `main`

### Quy tắc nhánh đích MR — BẮT BUỘC

> AI agent **PHẢI** tuân thủ các quy tắc sau khi tạo Merge Request. Vi phạm = lỗi nghiêm trọng.

| Nhánh nguồn             | Nhánh đích mặc định | Điều kiện                                                                                                                   |
| ----------------------- | ------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| `feature/*`, `bugfix/*` | **`ci`**            | Nếu user không chỉ định nhánh đích → luôn tạo MR vào `ci`                                                                   |
| `release/*`             | `main`              | **Chỉ** nhánh `release/*` mới được merge vào `main`. User phải cung cấp tên nhánh release chính xác (ví dụ `release/1.2.0`) |
| `hotfix/*`              | `main`              | Cho phép — nhưng cần TechLead approve                                                                                       |

**5 quy tắc cứng:**

1. **Feature/bugfix → `ci`**: Khi không có chỉ định nhánh đích, MR **luôn** target vào `ci`. Không bao giờ tự động target vào `main`.

2. **🚫 Feature/bugfix KHÔNG BAO GIỜ được merge vào `main`**: Dù user chỉ định rõ ràng "merge feature vào main" → vẫn **DỪNG LẠI** và **TỪ CHỐI**. Không có ngoại lệ.

   ```
   🚫 TỪ CHỐI: Feature/bugfix KHÔNG được merge vào `main` — kể cả khi được yêu cầu trực tiếp.
   - Nhánh đích đúng cho feature/bugfix là: `ci`
   - Chỉ nhánh `release/*` hoặc `hotfix/*` mới được merge vào `main`.

   Bạn có muốn đổi nhánh đích sang `ci` không?
   ```

3. **🚨 Cảnh báo merge nhầm `main`**: Nếu phát hiện nhánh hiện tại là `main` hoặc user đang checkout trên `main` → **DỪNG LẠI NGAY** và cảnh báo:

   ```
   ⚠️ CẢNH BÁO: Bạn đang ở trên nhánh `main`.
   Không nên thao tác trực tiếp trên main. Hãy checkout sang nhánh feature/bugfix trước.
   ```

4. **Merge vào `main` = phải có nhánh release**: Khi user yêu cầu merge vào `main`, agent phải:
   - Xác nhận nhánh nguồn là `release/*` hoặc `hotfix/*`
   - Yêu cầu user cung cấp **tên nhánh release chính xác** (ví dụ `release/1.2.0`)
   - Không tự đoán tên release — phải được user xác nhận rõ ràng

5. **🚫 KHÔNG push/commit trực tiếp lên nhánh `ci`**: Nhánh `ci` chỉ nhận code qua MR. Nếu user yêu cầu push code trực tiếp lên `ci` → **DỪNG LẠI** và **TỪ CHỐI**:

   ```
   🚫 TỪ CHỐI: Không được push/commit trực tiếp lên nhánh `ci`.
   Nhánh `ci` chỉ nhận code thông qua Merge Request.

   Quy trình đúng:
   1. Push code lên nhánh feature/bugfix của bạn
   2. Tạo MR từ nhánh đó vào `ci`
   ```

**Ví dụ xử lý:**

```
# User: "tạo MR cho feature/NSC-3115-payment"
# → Không chỉ định nhánh đích → target = ci ✅
create_merge_request(branch="feature/NSC-3115-payment", target_branch="ci")

# User: "merge feature/NSC-3115 vào main"
# → TỪ CHỐI — feature không được merge vào main ❌

# User: "push code lên ci"
# → TỪ CHỐI — không push trực tiếp lên ci ❌

# User: "merge release/1.2.0 vào main"
# → Hợp lệ → tạo MR target main ✅
create_merge_request(branch="release/1.2.0", target_branch="main")
```

---

## Jira Assignee — Quy tắc gán người

> Jira instance của FRT dùng **mã Inside (employee ID)** làm identifier chính, không phải username.
> AI agent phải tra bảng dưới đây để resolve đúng giá trị khi assignee.

### Quy tắc

| Công ty   | Identifier dùng để assignee | Ghi chú                                                               |
| --------- | --------------------------- | --------------------------------------------------------------------- |
| **FSOFT** | `username` (AD account)     | Dùng trực tiếp username                                               |
| **FRT**   | `inside` (mã nhân viên)     | **Ưu tiên mã Inside**. Username chỉ dùng để nhận diện trong hội thoại |

### Bảng thành viên

### FSOFT

| Username   | Họ tên            | Assignee value |
| ---------- | ----------------- | -------------- |
| `thientm2` | _(điền khi biết)_ | `thientm2`     |
| `tinpt9`   | _(điền khi biết)_ | `tinpt9`       |

### FRT

| Username     | Inside (mã NV) | Họ tên            | Assignee value |
| ------------ | -------------- | ----------------- | -------------- |
| `tunh29`     | `63668`        | _(điền khi biết)_ | `63668`        |
| `chuongnv16` | `63618`        | _(điền khi biết)_ | `63618`        |

### Cách AI agent xử lý

1. User nói: _"assignee cho tunh29"_
2. Agent tra bảng → `tunh29` thuộc **FRT** → dùng mã Inside `63668`
3. Gọi MCP: `jira_update_issue(issue_key="NSC-XXXX", assignee="63668")`

```
# Ví dụ
User: "assign ticket NSC-3115 cho thientm2"
→ thientm2 thuộc FSOFT → assignee = "thientm2"

User: "assign ticket NSC-3115 cho tunh29"
→ tunh29 thuộc FRT → assignee = "63668" (mã Inside)

User: "assign ticket NSC-3115 cho chuongnv16"
→ chuongnv16 thuộc FRT → assignee = "63618" (mã Inside)
```

> **Thêm thành viên mới:** Bổ sung vào bảng trên. FRT luôn cần cả username lẫn mã Inside.

---

## Quy ước tài liệu kỹ thuật

> Áp dụng cho tất cả file markdown trong mọi repository NT.

- **Ngôn ngữ:** Tiếng Việt là chính; field API / code / tên class viết tiếng Anh
- **Mã yêu cầu:** `FR-xx.x` · `NFR-xx` · `UC-xx` · `BR-xx` · `AC-xx`
- **Priority:** `Must` / `Should` / `Could`
- **Risk:** 🔴 Cao / 🟡 Trung bình / 🟢 Thấp
- **Cột quyết định:** `Mã | Quyết định | Phương án chọn | Lý do`

---

## Hướng dẫn theo Role

### SM (Scrum Master / Product Owner)

Dùng MCP để:

- Xem sprint hiện tại: `source_type: jira` → "sprint đang active của team NSC"
- Kiểm tra trạng thái ticket: `source_type: ticket` → ticket cụ thể
- Tổng hợp velocity/blocker từ Jira

Không cần đọc code — chỉ cần đọc spec Confluence và trạng thái Jira.

---

### BA (Business Analyst)

Dùng MCP để:

- Tra cứu spec hiện tại: `source_type: confluence`
- Đọc yêu cầu trong ticket: `source_type: ticket`

Khi viết spec mới:

1. Kiểm tra Confluence đã có spec tương tự chưa
2. Viết theo cấu trúc: Mục tiêu → FR list → State machine → Acceptance Criteria
3. Link vào Jira ticket

---

### TechLead

Dùng MCP để:

- Review implementation: `source_type: git_repo`
- Nắm yêu cầu gốc: `source_type: ticket` + `source_type: confluence`

Khi thiết kế:

1. Đọc spec BA (Confluence) + ticket (Jira) trước
2. Viết `technical-design.md` trước khi giao DEV implement
3. Approve MR — check: không vi phạm business rule, đúng naming convention, có test

---

### DEV

Dùng MCP để:

- Đọc ticket trước khi code: `source_type: ticket`
- Xem code hiện có: `source_type: git_repo`
- Tra cứu spec: `source_type: confluence`

Quy trình chuẩn:

1. `source_type: ticket` → đọc đầy đủ ticket + comment
2. `source_type: git_repo` → hiểu code đang có
3. Tạo branch `feature/NSC-XXXX-mo-ta` từ `main`
4. Implement + viết test
5. Tạo MR với title `[NSC-XXXX] ...` và link ticket

---

### Tester (QA)

> Chuẩn quốc tế IEEE 829 / ISTQB — tối ưu cho AI-assisted testing trong môi trường BA + Dev + Tester trên MCP chung

Dùng MCP để:

- Đọc AC (Acceptance Criteria) từ ticket: `source_type: ticket`
- Tra cứu spec: `source_type: confluence`
- Kiểm tra fix đã merge: `source_type: git_repo`

### Cấu trúc Test Case chuẩn

Mỗi test case PHẢI có đầy đủ các trường sau:

| Field | Mô tả | Ví dụ |
|-------|-------|-------|
| **TC_ID** | Mã định danh duy nhất, có thể trace | `TC_LOGIN_001` |
| **Title** | Hybrid: giữ keyword `Verify`, nối bằng ` khi `, nội dung tiếng Việt có dấu: `Verify [hành động] khi [điều kiện]` | `Verify đăng nhập thành công khi nhập đúng thông tin tài khoản` |
| **Module** | Tên module/feature | `Authentication` |
| **Priority** | Critical / High / Medium / Low | `High` |
| **Type** | Functional / Non-functional / Regression / Smoke / E2E | `Functional` |
| **Preconditions** | Trạng thái hệ thống trước khi test | `Tài khoản tồn tại, không bị khóa` |
| **Test Data** | Dữ liệu cụ thể, không dùng "valid data" chung chung | `email: test@example.com, password: Test@123` |
| **Steps** | Từng bước rõ ràng, có thể reproduce 100% | Xem mục Steps chuẩn |
| **Expected Result** | Kết quả mong đợi cụ thể, measurable | `HTTP 200; URL chuyển sang /dashboard; Toast "Đăng nhập thành công" hiển thị` |
| **Tags** | Để filter, AI có thể dùng để cluster | `#smoke #happy-path #critical` |
| **Status CI** | Kết quả chạy trên CI: Passed / Failed / Blocked / Norun. Case mới gen = `Norun` | `Norun` |
| **Status UAT** | Kết quả chạy trên UAT: Passed / Failed / Blocked / Norun. Case mới gen = `Norun` | `Norun` |
| **Auto (Y/N)** | Test case này có tự động execute được không — xem mục "Quy tắc xác định Auto (Y/N)" | `Y` |
| **Bug ID** | Mã Jira bug khi case `Failed`; không có bug ghi `-` (cấm chữ `None`) | `-` |
| **Tester** | Tên/username người phụ trách chạy case; chưa giao ghi `-` (cấm chữ `None`) | `giaoath` |
| **Notes** | Cột cuối cùng: `chain_id: PHARMACY \| Jira: <ticket_key>`; lý do Auto lệch default (`Auto=N vì ...`) | `chain_id: PHARMACY \| Jira: NSC-3115` |

> **Thứ tự 16 cột cố định:** `TC_ID | Title | Module | Priority | Type | Preconditions | Test Data | Steps | Expected Result | Tags | Status CI | Status UAT | Auto (Y/N) | Bug ID | Tester | Notes`. Chi tiết enum và quy tắc: steering `testcase-standard`.

### Quy tắc xác định Auto (Y/N)

> Cột **Auto (Y/N)** cho biết test case có thể tự động execute được không — dùng để tester/AI agent tự chạy lại test case khi đã có repo/API/automation script tương ứng (ví dụ qua `frt-test`, Playwright, REST client), không cần thao tác tay.

**Bước 1 — Suy ra giá trị mặc định từ `Type`:**

| Type | Auto (Y/N) mặc định | Lý do |
|------|---------------------|-------|
| `Smoke` | `Y` | Cần chạy nhanh, lặp lại sau mỗi deploy → luôn automate |
| `Regression` | `Y` | Chạy lại nhiều lần trước mỗi release → automate để tiết kiệm effort |
| `E2E` | `Y` | Automate bằng record/replay (`frt-test`/recorder-engine) hoặc Playwright |
| `Functional` | `Y` | Automate qua UI script hoặc gọi API trực tiếp, nếu step không cần đánh giá chủ quan |
| `Non-functional` | `N` | Performance/security/usability cần tool đo chuyên biệt (k6, JMeter, security scanner) hoặc đánh giá con người — mặc định `N` trừ khi đã có pipeline đo tự động cụ thể |

**Bước 2 — Override thủ công (bắt buộc kiểm tra dù Type gợi ý `Y`):** đổi thành `N` nếu Step/Expected Result có bất kỳ điều kiện sau:
- Cần đánh giá trực quan/chủ quan (visual review, UX, layout, màu sắc)
- Cần nhận OTP/SMS/email thật từ hệ thống ngoài không thể tự động đọc được
- Có CAPTCHA hoặc cơ chế chống bot
- Cần thao tác vật lý (quẹt thẻ, quét mã QR bằng máy thật, in hóa đơn) không thể giả lập qua script/API
- Test data phụ thuộc dữ liệu sản xuất không thể tạo lại tự động (ví dụ cần một đơn hàng thật đang ở trạng thái cụ thể trong PROD)

**Cách dùng giá trị này:** khi tester/AI agent đã có sẵn repo code, API endpoint, hoặc automation script (`frt-test`, Postman collection, Playwright suite...) tương ứng với module, chỉ cần lọc các test case có `Auto (Y/N) = Y` để tự động execute — không cần review lại từng case xem có automate được không.

### Viết Steps chuẩn

✅ **Đúng (hybrid: verb tiếng Anh, mô tả tiếng Việt có dấu):**
```
1. Navigate đến https://app.example.com/login
2. Enter "test@example.com" vào ô Email
3. Enter "Test@123" vào ô Mật khẩu
4. Click nút "Đăng nhập"
```

❌ **Sai:**
```
1. Mở trang login
2. Nhập thông tin
3. Bấm đăng nhập
```

Nguyên tắc:
- Mỗi step = 1 action duy nhất, **xuống dòng thật** giữa các step (Excel: ký tự xuống dòng + `wrap_text`)
- Verb đầu step bắt buộc thuộc whitelist tiếng Anh: `Navigate` `Click` `Tap` `Enter` `Select` `Verify` `Assert` `Hover` `Upload` `Scroll` `Swipe` `Send` `Call` `Measure` `Compare` `Set` `Mock`
- Phần mô tả element/dữ liệu sau verb viết tiếng Việt có dấu
- Chỉ rõ element (tên field, nhãn button, URL)
- Không dùng từ mơ hồ: "nhập thông tin hợp lệ", "chờ một lúc"
- Không có step chờ theo thời gian (không dùng `Wait`); cần chờ element thì viết `Verify <element> hiển thị`

### Viết Expected Result chuẩn

✅ **Đúng (tiếng Việt có dấu, nêu giá trị cụ thể):**
```
- HTTP 200
- URL chuyển sang /dashboard
- Toast "Đăng nhập thành công" hiển thị trong vòng 2s
- Avatar người dùng hiển thị ở góc trên bên phải
```

❌ **Sai:**
```
- Đăng nhập thành công
- Hiển thị trang chủ
```

Nguyên tắc: Measurable (đo được) · Observable (quan sát được trên UI/API/DB) · Specific (chỉ rõ giá trị, thời gian, vị trí)

### Phân loại Test Case

**Boundary Value Analysis (BVA)** — test tại các giá trị biên:
```
Password length = 7  → Fail (min is 8)
Password length = 8  → Pass
Password length = 32 → Pass
Password length = 33 → Fail (max is 32)
```

**Equivalence Partitioning (EP)** — chỉ test 1 đại diện mỗi nhóm:
```
Valid email:   test@gmail.com
Invalid email: testgmail.com / test@.com / @gmail.com
```

**Decision Table** — dùng khi có nhiều điều kiện kết hợp:
```
| Condition A | Condition B | Expected |
|-------------|-------------|----------|
| True        | True        | Result 1 |
| True        | False       | Result 2 |
| False       | True        | Result 3 |
| False       | False       | Result 4 |
```

### Naming Convention

```
TC_[MODULE]_[FEATURE]_[NUMBER]
TC_LOGIN_VALID_CRED_001
TC_CART_ADD_ITEM_002
TC_PAYMENT_VNPAY_003
```

- Viết HOA, dùng underscore
- NUMBER: 3 chữ số, bắt đầu từ 001
- Không đổi TC_ID sau khi đã tạo (dù có refactor)

### Tags chuẩn

| Tag | Dùng khi |
|-----|----------|
| `#smoke` | Test nhanh sau deploy |
| `#regression` | Chạy trước release |
| `#critical` | Must-pass |
| `#happy-path` | Luồng chính |
| `#negative` | Luồng lỗi |
| `#boundary` | Chỉ cho Boundary Value Analysis (giá trị biên min/max), không dùng cho "thiếu field" hay "gửi nhiều request" |
| `#api` / `#ui` / `#e2e` | Phân loại theo layer |
| `#performance` | Case hiệu năng (Type = `Non-functional`) |
| `#security` | Case bảo mật (Type = `Non-functional`) |

> **Enum cố định gồm 11 tag:** `#smoke #regression #critical #happy-path #negative #boundary #api #ui #e2e #performance #security`. Không tạo tag ngoài danh sách này (ví dụ `#login`). Cột `Tags` không được rỗng. Case luồng chính bắt buộc có `#happy-path`, case luồng lỗi bắt buộc có `#negative`.
>
> **Type và Tag:** `Negative` không phải Type, dùng `Type = Functional` kèm tag `#negative`. `Performance`/`Security` không phải Type, dùng `Type = Non-functional` kèm tag `#performance`/`#security`.

### Template Test Case (Bảng ngang)

Mỗi test case là 1 row trong bảng. **Bắt buộc dùng format bảng** khi viết test case — không dùng section headers.

```markdown
| TC_ID | Title | Module | Priority | Type | Preconditions | Test Data | Steps | Expected Result | Tags | Status CI | Status UAT | Auto (Y/N) | Bug ID | Tester | Notes |
|-------|-------|--------|----------|------|---------------|-----------|-------|-----------------|------|-----------|------------|------------|--------|--------|-------|
| TC_[MODULE]_[FEATURE]_001 | Verify [hành động] khi [điều kiện] | [Module] | Critical/High/Medium/Low | Functional/Regression/Smoke/E2E | [Điều kiện tiên quyết] | [Dữ liệu test cụ thể] | 1. [Step 1] 2. [Step 2] 3. [Step 3] | [Kết quả mong đợi cụ thể, measurable] | #happy-path #smoke | Norun | Norun | Y/N | - | [tester] | chain_id: PHARMACY \| Jira: [NSC-XXXX] |
```

**Ví dụ:**

```markdown
| TC_ID | Title | Module | Priority | Type | Preconditions | Test Data | Steps | Expected Result | Tags | Status CI | Status UAT | Auto (Y/N) | Bug ID | Tester | Notes |
|-------|-------|--------|----------|------|---------------|-----------|-------|-----------------|------|-----------|------------|------------|--------|--------|-------|
| TC_LOGIN_VALID_001 | Verify đăng nhập thành công khi nhập đúng thông tin tài khoản | Authentication | Critical | Functional | Tài khoản tồn tại, không bị khóa | email: test@example.com, password: Test@123 | 1. Navigate đến /login 2. Enter email vào ô Email 3. Enter mật khẩu vào ô Mật khẩu 4. Click nút "Đăng nhập" | HTTP 200; URL chuyển sang /dashboard; Toast "Đăng nhập thành công" hiển thị trong vòng 2s | #smoke #happy-path #critical | Norun | Norun | Y | - | - | chain_id: PHARMACY \| Jira: NSC-XXXX |
| TC_LOGIN_INVALID_001 | Verify đăng nhập thất bại khi nhập sai mật khẩu | Authentication | High | Functional | Tài khoản tồn tại | email: test@example.com, password: Wrong@123 | 1. Navigate đến /login 2. Enter email vào ô Email 3. Enter mật khẩu sai vào ô Mật khẩu 4. Click nút "Đăng nhập" | HTTP 401; Thông báo lỗi "Sai mật khẩu" hiển thị; URL vẫn là /login | #negative #regression | Norun | Norun | Y | - | - | chain_id: PHARMACY \| Jira: NSC-XXXX |
| TC_LOGIN_CAPTCHA_001 | Verify chặn đăng nhập khi chưa giải CAPTCHA | Authentication | Medium | Functional | CAPTCHA bật sau 5 lần đăng nhập sai | email: test@example.com, password: Wrong@123 | 1. Navigate đến /login 2. Enter mật khẩu sai vào ô Mật khẩu 3. Click nút "Đăng nhập" (lặp lại đủ 5 lần) 4. Verify widget CAPTCHA hiển thị | Widget CAPTCHA hiển thị; Nút "Đăng nhập" bị vô hiệu hóa tới khi giải CAPTCHA | #negative #ui | Norun | Norun | N | - | - | chain_id: PHARMACY \| Jira: NSC-XXXX \| Auto=N vì có CAPTCHA |
```

> **Auto (Y/N) trong ví dụ trên:** `TC_LOGIN_VALID_001`, `TC_LOGIN_INVALID_001` là `Functional` và không có điều kiện override → `Y`. `TC_LOGIN_CAPTCHA_001` có CAPTCHA → override thành `N` dù `Type = Functional`.

> **Khi push lên Jira:** dùng Jira table markup `||` cho header, `|` cho data row.
>
> ```
> || TC_ID || Title || Module || Priority || Type || Preconditions || Test Data || Steps || Expected Result || Tags || Status CI || Status UAT || Auto (Y/N) || Bug ID || Tester || Notes ||
> | TC_LOGIN_VALID_001 | Verify đăng nhập thành công khi nhập đúng thông tin tài khoản | Authentication | Critical | Functional | ... | ... | 1. ... 2. ... | ... | #smoke | Norun | Norun | Y | - | - | chain_id: PHARMACY |
> ```

**Notes:** `chain_id: PHARMACY | Jira: [NSC-XXXX] | Confluence: [page_id]` — ghi trong cột `Notes` (cột cuối cùng) của từng test case.

### Quy tắc bắt buộc bổ sung cho Test Case (nguồn chuẩn duy nhất)

> `AGENTS.md` là nguồn chuẩn duy nhất cho viết/gen/verify/export test case của chain PHARMACY. Mọi test case sinh ra phải qua `reports/validate_testcases.py` trước khi coi là hoàn tất.

**Phạm vi:** áp dụng cho file test case tạo mới. Không backfill các file `.xlsx` cũ (11/12/14 cột) trong `reports/`; cần cập nhật file cũ thì chuyển sang 16 cột rồi mới sửa nội dung.

**TC_ID:** `TC_[MODULE]_[FEATURE]_[NNN]`, tối thiểu 3 segment (`TC_ESM_001` không hợp lệ, `TC_ESM_LCNB_001` hợp lệ), số 3 chữ số, unique trong file.

**Title:** bắt đầu bằng `Verify`, chứa ` khi `, nội dung tiếng Việt có dấu. Ví dụ đúng: `Verify tải hết danh sách SP khi phiếu YCRH có 195 SP`. Sai: toàn tiếng Anh, hoặc thiếu keyword `Verify`.

**Priority** chỉ nhận `Critical | High | Medium | Low`. Không dùng P1/P2/P3 (nếu nguồn ghi P thì map `P1→Critical`, `P2→High`, `P3→Medium`, `P4→Low`).

**Type** chỉ nhận `Functional | Non-functional | Regression | Smoke | E2E` (viết đúng `Non-functional`, chữ `f` thường). `Negative` không phải Type: dùng `Type = Functional` kèm tag `#negative`. `Performance`/`Security`/`Load` không phải Type: dùng `Type = Non-functional` kèm tag `#performance`/`#security`.

**Test Data:** không để trống, phải có giá trị cụ thể. Cấm "dữ liệu hợp lệ", "valid data" chung chung.

**Expected Result:**
- Nêu giá trị đo được: HTTP code, URL, message, thời gian, tên field. Cấm câu mơ hồ như "thành công", "hiển thị đúng" mà không kèm giá trị.
- Case có tag `#api` bắt buộc có mã dạng `HTTP <3 chữ số>` (ví dụ `HTTP 200`, `HTTP 400`).
- Case verify event Kafka/DB phải nêu tên topic hoặc tên bảng và field cụ thể. Đúng: `event publish lên topic esm.package.ho với PackageCode = HO-PKG001`. Sai: `event được publish thành công`.

**Giá trị chưa chốt** (SLA, threshold...): bắt buộc ghi `[NEEDS CLARIFICATION: <câu hỏi cụ thể>]`, không ghi chú trong ngoặc thường.

**Auto (Y/N):** ô chỉ chứa đúng 1 ký tự `Y` hoặc `N`, cấm kèm giải thích. Override thành `Y` cho `Non-functional` chỉ khi đã có pipeline đo tự động cụ thể (k6, JMeter, Gatling trong CI). Khi Auto lệch mặc định theo Type (cả hai chiều), bắt buộc ghi lý do ở `Notes` đúng dạng `Auto=N vì <lý do>` hoặc `Auto=Y vì <lý do>`.

**Notes:** bắt buộc `chain_id: PHARMACY | Jira: <ticket_key>` (bỏ phần Jira nếu không có ticket). Nếu có Confluence thêm ` | Confluence: <page_id>`.

**Coverage:** tối thiểu 1 case `#happy-path` và 2 case `#negative`. Áp dụng BVA/EP/Decision Table khi phù hợp.

**Ngôn ngữ:** `Title`, `Preconditions`, `Test Data`, `Expected Result`, `Notes` viết tiếng Việt có dấu đầy đủ; verb đầu `Steps` theo whitelist tiếng Anh.

**Xuất Excel (.xlsx):**
- **Bắt buộc dùng `reports/export_testcases.py`** để xuất file. Không tự viết code xuất Excel riêng mỗi lần.
  - Từ JSON: `py reports/export_testcases.py <cases.json> -o <TC_xxx.xlsx>` (format JSON: xem docstring đầu file script).
  - Làm đẹp lại file `.xlsx` 16 cột có sẵn: `py reports/export_testcases.py --from-xlsx <file_cũ.xlsx> -o <file_mới.xlsx> --project "..." --tester ...`
- File xuất ra gồm 2 sheet, thứ tự cố định:
  1. **`Report`** — tổng hợp: thông tin dự án (Project Name, Module/Feature, Tester, Start date, Jira), mỗi môi trường (CI, UAT) một bảng theo Service: `Passed | Failed | Ongo | Norun | Blocked | Skip | Total TC | % Exec | % Success | Tiến độ | Bug/Note | Tàu dự kiến`, dòng `Total`, thống kê theo Priority/Type. Toàn bộ số liệu là **công thức Excel** đọc từ sheet `Test Cases`, nên tester cập nhật Status thì Report tự nhảy số.
  2. **`Test Cases`** — 16 cột chuẩn, header màu, freeze pane, filter, dropdown cho Priority/Type/Status/Auto, tô màu Status (Passed xanh, Failed đỏ, Blocked cam, Norun xám).
- Công thức: `% Exec = (Total − Norun − Ongo) / Total`, `% Success = Passed / (Passed + Failed)`.
- Cột `Steps` và `Expected Result`: `wrap_text = true`, xuống dòng thật (không để chuỗi literal `\n`).
- Sau khi ghi file, chạy `py reports/validate_testcases.py <file.xlsx>` (mặc định đọc sheet `Test Cases`); chỉ coi là xong khi exit code = 0 (`0` PASS, `1` có vi phạm, `2` lỗi vận hành).
- Bản đăng Jira phải sinh từ file `.xlsx` đã PASS, không viết tay trực tiếp vào comment.

### Quy trình viết + chạy test case từ ticket (bắt buộc)

> Khi user yêu cầu "viết test case / test ticket <KEY>", AI agent làm đủ các bước dưới mà không cần hỏi lại từng bước. Chỉ cần 3 file: `AGENTS.md`, `reports/export_testcases.py`, `reports/validate_testcases.py`. Không tạo script phụ cố định cho từng việc (log bug, xuất file...).

1. **Đọc ticket:** đọc ticket + toàn bộ subtask + comment (MCP `jira_get_issue`). Case bám theo Rule / Mã kết quả / Tiêu chí chấp nhận của ticket.
2. **Viết case** theo chuẩn 16 cột ở trên, ghi ra file JSON đúng format trong docstring của `export_testcases.py` (đặt trong `reports/`).
3. **Chạy test** (khi user đưa môi trường/endpoint): gọi API thật, so với Expected, điền `Status CI`/`Status UAT` = `Passed`/`Failed`/`Blocked`. Notes ghi `PASSED`/`FAILED`/`BLOCKED` + điểm lệch + HTTP code + response thực tế. Thiếu dữ liệu để chạy thì `Blocked` và nêu lý do. Không có môi trường thì để `Norun`.
4. **Tự log bug cho mọi case `Failed`** (không cần user nhắc), theo mục "Khi báo bug":
   - Chống trùng trước: tìm bug trong project có chứa TC_ID; có rồi thì dùng lại mã đó.
   - Type `Bug`, labels `bug`, `AI_Native`, `AIN`; component + fix version lấy theo ticket gốc.
   - **Assignee mặc định = người đang yêu cầu** (chủ token Jira, `GET /rest/api/2/myself`), trừ khi user chỉ định người khác.
   - Description theo Template Bug Report, Evidence là request/response thật của lần chạy, ghi `Linked TC`.
   - Link `Relates` tới ticket/subtask của case, sau đó thêm Comment chuẩn (Severity/Priority/Origin/Root Cause — chỉ ghi điều có bằng chứng).
   - Ghi mã bug vào cột `Bug ID` của case đó.
5. **Xuất + kiểm tra:** `py reports/export_testcases.py <cases.json> -o reports/TC_<KEY>_<tên>.xlsx` rồi `py reports/validate_testcases.py <file.xlsx>`; chỉ báo xong khi exit 0.
6. **Báo lại user:** số Passed/Failed/Blocked theo API/module, danh sách bug đã log (link), đường dẫn file Excel.

> Nếu MCP Jira lỗi xác thực: gọi thẳng Jira REST API `https://reqs.frt.vn/rest/api/2/...` bằng token trong biến môi trường `JIRA_PAT` (hoặc `JIRA_PERSONAL_TOKEN` của server `jira` trong `.kiro/settings/mcp.json`). Không in token ra màn hình hay chat.

### Checklist trước khi submit Test Case

- [ ] TC_ID unique, đúng naming convention
- [ ] Title rõ ràng, không mơ hồ
- [ ] Preconditions đầy đủ để reproduce
- [ ] Test data cụ thể, không dùng "valid/invalid" chung chung
- [ ] Steps có thể follow mà không cần hỏi thêm
- [ ] Expected result measurable và observable
- [ ] Đã cover: happy path + ít nhất 2 negative cases
- [ ] Tags đầy đủ để filter
- [ ] Status CI / Status UAT ∈ {Passed, Failed, Blocked, Norun}; case mới = `Norun`
- [ ] Bug ID là mã Jira hoặc `-` (case `Failed` bắt buộc có Bug ID); Tester có giá trị; không có chữ `None`
- [ ] Đúng 16 cột, đúng thứ tự; TC_ID ≥ 3 segment; Priority/Type/Tags thuộc enum
- [ ] Case `#api` có `HTTP <code>`; giá trị chưa chốt dùng `[NEEDS CLARIFICATION: ...]`
- [ ] Auto lệch mặc định thì Notes có `Auto=<Y|N> vì ...`
- [ ] `validate_testcases.py` exit 0
- [ ] Linked với Jira/requirement ticket
- [ ] `chain_id: PHARMACY` được ghi trong Notes

### MCP-Integrated Workflow cho Tester

Generate test case từ requirement:
```
Prompt: "Dựa vào Confluence page [page_id] và Jira [NSC-XXXX] trong chain PHARMACY,
generate test cases theo chuẩn IEEE 829. Cover: happy path, negative, boundary values."
```

Check coverage:
```
Prompt: "Với feature [X] trong chain PHARMACY, tôi đã có các TC sau: [list TC_ID].
Còn edge case nào chưa cover không?"
```

### Traceability Chain (BA → Tester → Dev)

```
[Confluence Requirement Page]
↓ derived from
[Jira User Story / Task]
↓ covered by
[Test Case TC_ID]
↓ found bug
[Bug Report BUG_ID]
↓ fixed in
[GitLab MR / Commit]
↓ verified by
[Test Case re-run → Pass]
```

### AI-Friendly Prompt khi yêu cầu AI viết test case

```
Viết test case cho feature [X] theo chuẩn IEEE 829.
Business rule: [rule 1], [rule 2]
Bao gồm: happy path, negative cases, boundary values.
Format: 16 cột — TC_ID | Title | Module | Priority | Type | Preconditions | Test Data | Steps | Expected Result | Tags | Status CI | Status UAT | Auto (Y/N) | Bug ID | Tester | Notes
```

### Definition of Done — Tester

- [ ] Đủ 8 checklist ở mục Checklist trước khi submit
- [ ] `chain_id: PHARMACY` được ghi trong Notes
- [ ] BA đã sign-off expected results
- [ ] Test case linked với Jira ticket

### Khi tạo ticket Jira (bắt buộc)

Mọi ticket Jira được tạo bởi AI agent **PHẢI** gắn 2 labels sau:

| Label | Mục đích |
|-------|----------|
| `AI_Native` | Đánh dấu ticket được tạo/xử lý bởi AI agent |
| `AIN` | Shortcode nhận diện trong hệ thống AI-Native |

```
# Ví dụ khi tạo ticket
jira_create_issue(
  project_key="NSC",
  labels=["AI_Native", "AIN"],
  ...
)

# Ví dụ khi update ticket
jira_update_issue(
  issue_key="NSC-XXXX",
  labels=["AI_Native", "AIN"],
  ...
)
```

### Khi báo bug

> Chuẩn quốc tế IEEE 1044 / ISTQB — tối ưu cho AI-assisted bug triage

- Tạo Jira ticket type `Bug`, label `bug` + **bắt buộc thêm** `AI_Native`, `AIN`
- Bug phát hiện khi chạy test case: AI agent **tự log ngay**, assignee mặc định là người đang yêu cầu — xem "Quy trình viết + chạy test case từ ticket"

- Body: **Steps to reproduce** + **Expected** + **Actual** + **Screenshot/log**
- Link MR hoặc commit liên quan nếu biết

#### Cấu trúc Bug Report chuẩn (IEEE 1044)

| Field | Mô tả | Ví dụ |
|-------|-------|-------|
| **BUG_ID** | Mã định danh duy nhất | `BUG_LOGIN_001` |
| **Title** | `[Component] Symptom when Condition` | `[Login] App crashes when password contains special chars` |
| **Severity** | Critical / Major / Minor / Trivial | `Critical` |
| **Priority** | P1 / P2 / P3 / P4 | `P1` |
| **Status** | New / Assigned / In Progress / Fixed / Verified / Closed / Reopen | `New` |
| **Environment** | OS, Browser, App version, API version, Test env | `Windows 11, Chrome 123, App v2.1.0, UAT` |
| **Module** | Tên module bị ảnh hưởng | `Authentication` |
| **Reporter** | Người log bug | `lanttp@fpt.com` |
| **Assignee** | Dev được assign | _(để trống khi log)_ |
| **Found in** | Sprint / Build / Version | `Sprint 23 / Build 2.1.0-rc1` |
| **Linked TC** | Test case phát hiện bug | `TC_LOGIN_003` |
| **Linked Ticket** | Jira/requirement ticket | `NSC-XXXX` |

#### Severity vs Priority

**Severity (mức độ nghiêm trọng kỹ thuật):**

| Level | Định nghĩa | Ví dụ |
|-------|-----------|-------|
| **Critical** | Crash, data loss, security breach, không thể tiếp tục | App crash, payment double charge |
| **Major** | Feature chính không hoạt động, không có workaround | Không thể submit order |
| **Minor** | Feature hoạt động nhưng không đúng, có workaround | Filter không sort đúng |
| **Trivial** | UI/UX nhỏ, typo, cosmetic | Sai màu button, lỗi chính tả |

**Priority (mức độ ưu tiên fix theo business):**

| Level | Định nghĩa |
|-------|-----------|
| **P1** | Fix ngay trong ngày, block release |
| **P2** | Fix trong sprint hiện tại |
| **P3** | Fix trong sprint tiếp theo |
| **P4** | Backlog, fix khi có thời gian |

> ⚠️ Severity ≠ Priority. Bug trivial có thể P1 nếu ảnh hưởng brand. Bug critical có thể P3 nếu chỉ xảy ra với 0.1% user.

#### Title chuẩn

✅ **Đúng:**
```
[Payment] VNPay transaction fails with error 500 when amount > 10,000,000 VND
[Cart] Item quantity resets to 1 after page refresh on mobile Safari
```

❌ **Sai:**
```
Lỗi thanh toán
Bug trang giỏ hàng
```

**Công thức:** `[Module] + Symptom (what happened) + when/with + Condition (trigger)`

#### Template Bug Report (Markdown)

```markdown
## BUG_[MODULE]_[NUMBER]
**Title:** [Module] Symptom when Condition
**Status:** New
**Environment:**
- OS: [Windows 11 / macOS / iOS / Android]
- Browser/App: [Chrome 123 / App v2.1.0]
- API Version: [v2 / v3]
- Test env: [DEV / SIT / UAT / PROD]
**Module:** [Module name]
**Reporter:** [email]
**Found in:** [Sprint XX / Build X.X.X]
**Linked TC:** [TC_ID]
**Linked Ticket:** [NSC-XXXX]
**Tags:** #tag1 #tag2

### Steps to Reproduce
1. [Step 1 — bắt đầu từ trạng thái clean]
2. [Step 2]
3. [Step 3]

### Expected Result
- [Expected outcome]

### Actual Result
- [What actually happened]
- Error message: `[exact error text]`

### Evidence
- [ ] Screenshot: [link/đính kèm]
- [ ] Video: [link]
- [ ] Network log (HAR): [link]
- [ ] Console log: [paste hoặc link]
- [ ] API response: [paste relevant part]

### MCP Context
- **chain_id:** PHARMACY
- **Affected service:** [tên service, ví dụ: rsa-ecom-v2]
- **Affected endpoint:** [API path, ví dụ: POST /api/v2/qr/generate]
- **Confluence spec:** [page_id hoặc URL]

### Notes
> [Workaround tạm thời, impact assessment]
```

> **Lưu ý quan trọng:** `Root Cause`, `Severity`, `Priority`, `Bug Origin` **KHÔNG đưa vào description**. Dùng để:
> - Set field Severity/Priority trực tiếp trên Jira ticket
> - **Comment lên ticket** sau khi tạo xong (xem phần Comment chuẩn bên dưới)

#### Comment chuẩn sau khi tạo bug ticket

Sau khi `jira_create_issue` thành công, **bắt buộc** gọi `jira_add_comment` với nội dung:

```markdown
*🔍 Phân tích bug (AI-assisted)*

*Severity:* [Critical / Major / Minor / Trivial]
*Priority:* [P1 / P2 / P3 / P4]
*Bug Origin:* [Requirement / Design / Code / Test / Environment / Regression]

*Root Cause Hypothesis:*
[Mô tả ngắn gọn nguyên nhân nghi ngờ]

*Introduced in:* [Sprint XX / Commit hash nếu biết]
*Suggested assignee:* [Dev phù hợp nếu biết]
```

**Ví dụ:**
```
*🔍 Phân tích bug (AI-assisted)*

*Severity:* Major
*Priority:* P1
*Bug Origin:* Code Bug

*Root Cause Hypothesis:*
BE gen template ảnh QR đang truyền sai field — accountName lấy từ thông tin KH thay vì tên NTLC, transferContent lấy paymentCode thay vì orderCode

*Introduced in:* Sprint hiện tại — feature QR thanh toán
```

#### Đính kèm ảnh/log vào bug

MCP hiện **không có tool upload file**. Đính kèm bằng script `docs/jira-attach.ps1` (gọi Jira REST API):

```powershell
# Lần đầu: lưu Jira Personal Access Token vào biến môi trường (KHÔNG dán token vào chat)
[Environment]::SetEnvironmentVariable('JIRA_PAT', '<token>', 'User')

# Đính kèm 2 ảnh chụp mới nhất trong Pictures\Screenshots
powershell -File docs/jira-attach.ps1 -IssueKey NTSALES-6859 -Latest 2

# Đính kèm file cụ thể
powershell -File docs/jira-attach.ps1 -IssueKey NTSALES-6859 -Path "C:\...\loi.png","C:\...\log.txt"
```

Sau khi upload, script in sẵn markup `!ten-file.png|thumbnail!`. Chèn markup này vào mục **Evidence** của description để ảnh hiện ngay trong bug.

#### Evidence chuẩn

| Type | Khi nào dùng |
|------|-------------|
| **Screenshot** | UI bug, visual issue — annotate khoanh đỏ vào điểm lỗi |
| **Screen recording** | Bug cần thao tác nhiều bước |
| **Network log (HAR)** | API error, wrong request/response |
| **Console log** | JS error, exception |
| **API response** | Backend bug — paste đoạn relevant, không paste cả file |

#### Bug Classification theo Origin

| Origin | Định nghĩa | Assign cho |
|--------|-----------|-----------|
| **Requirement Bug** | Spec sai, mơ hồ, thiếu | BA |
| **Design Bug** | Architecture/design sai | Tech Lead |
| **Code Bug** | Implementation sai so với spec | Dev |
| **Test Bug** | Test case sai, expected result sai | Tester |
| **Environment Bug** | Config, infra, data sai | DevOps |
| **Regression Bug** | Code mới break feature cũ | Dev (người commit) |

#### Tags chuẩn

| Tag | Dùng khi |
|-----|----------|
| `#crash` | App crash/exception |
| `#data-loss` | Mất dữ liệu |
| `#security` | Lỗ hổng bảo mật |
| `#performance` | Chậm, timeout |
| `#ui` | Giao diện |
| `#api` | Backend/API |
| `#regression` | Bug do code mới gây ra |
| `#intermittent` | Không reproduce được 100% |
| `#blocker` | Block testing/release |

#### Checklist trước khi submit Bug Report

- [ ] Title đúng format: `[Module] Symptom when Condition`
- [ ] Severity và Priority đã đánh giá đúng (không phải mọi bug đều Critical)
- [ ] Steps to Reproduce đủ để người khác reproduce mà không hỏi thêm
- [ ] Expected vs Actual Result rõ ràng, khác nhau
- [ ] Environment đầy đủ (OS, browser, version, env)
- [ ] Có ít nhất 1 evidence (screenshot/video/log)
- [ ] Linked với Test Case và Jira ticket
- [ ] Tags đầy đủ
- [ ] Không duplicate với bug đã có (đã search trước khi log)
- [ ] Labels `AI_Native`, `AIN` đã gắn
- [ ] `chain_id: PHARMACY` đã điền trong MCP Context

#### AI-Friendly Prompt khi triage bug

```
Phân tích bug sau theo chuẩn IEEE 1044 trong chain PHARMACY:
- Symptom: [mô tả]
- Error: [error message]
- Stack trace: [paste]
Đề xuất: Severity, Priority, Origin, và file code liên quan.
```

#### Definition of Done cho Bug Fix

**Dev hoàn thành fix khi:**
- [ ] Commit message: `fix(module): [BUG_ID] description`
- [ ] Unit test cover bug scenario
- [ ] MR linked với Jira ticket
- [ ] Không có regression trên `#smoke` test suite

**Tester verify xong khi:**
- [ ] Bug status chuyển sang `Verified`
- [ ] TC liên quan re-run → Pass
- [ ] Regression test trên các feature liên quan → Pass
- [ ] Nếu là Requirement Bug: Confluence page đã được BA cập nhật

### Sau khi hoàn thành task — Update Confluence CR/Dự án (bắt buộc)

> Mọi AI agent sau khi hoàn thành task và tạo/update Jira ticket **PHẢI** update vào page Confluence của CR/Dự án tương ứng theo format AI-DLC report dưới đây.

**Cách tìm page Confluence của CR:**
- Tra cứu qua MCP: `source_type: confluence`, query theo mã CR (ví dụ: `LCR25-1084`)
- Hoặc lấy từ field "Confluence Pages" trên Jira ticket

---

#### Cấu trúc Confluence CR — Quy tắc bắt buộc

**Page chính** chỉ chứa thông tin tổng quan — không ghi chi tiết từng ngày:
- Mục 1–7 (AI-DLC report)
- SM Dashboard (số liệu tổng hợp)
- Bảng Daily Progress Log — chỉ có tóm tắt + link đến sub-page

**Sub-page theo ngày** — mỗi ngày tạo 1 sub-page mới:
- Tên: `📆 DD/MM/YYYY — Daily Progress — [Mã CR]`
- Parent: page chính của CR
- Nội dung: 4 mục cố định (xem template bên dưới)
- Nhiều người cùng update vào 1 sub-page — thêm dòng vào bảng Tasks, không xóa dòng người khác

**Quy trình mỗi ngày:**
1. Tạo sub-page mới với `rde_publish_to_confluence(parent_page_id="[page_id chính]")`
2. Thêm 1 dòng vào bảng Daily Progress Log trên page chính với link đến sub-page mới

---

#### Template Sub-page Daily Progress

```markdown
# 📆 DD/MM/YYYY — Daily Progress — [Mã CR]

> Hướng dẫn: Mỗi người thêm task của mình vào bảng. Không xóa dòng của người khác.

---

## 🧑‍💼 SM Summary

| Hạng mục | Nội dung |
|----------|----------|
| Epic Status | [ANALYZING / IMPLEMENTING / ...] |
| Fix Version | [version] — còn X ngày |
| Bugs mới | [số lượng + mức độ] |
| Blocker | [danh sách blocker] |
| Rủi ro | [mô tả rủi ro nếu có] |
| Action ngày mai | [action items] |

---

## 📋 Tasks trong ngày

> Mỗi người thêm dòng của mình. Cột Người để phân biệt.

| Người | Task | Jira | Thời gian | Trạng thái | Ghi chú |
|-------|------|------|-----------|-----------|---------|
| [username] | [mô tả task] | [NSC-XXXX hoặc —] | [~Xp] | ✅ Done / 🔄 WIP | [ghi chú] |

---

## 🐛 Bugs phát hiện hôm nay

| Bug | Jira | Severity | Priority | Assignee | Mô tả ngắn |
|-----|------|----------|----------|----------|------------|
| [tên bug] | [NSC-XXXX] | Major/Minor | P1/P2 | [username] | [mô tả] |

_(Không có bug mới — nếu không có)_

---

## ⚠️ Vấn đề gặp phải hôm nay

| Loại | Mô tả | Người gặp | Hướng xử lý |
|------|-------|-----------|-------------|
| [Tool limitation / Prompt / Process / ...] | [Mô tả vấn đề] | [username] | [Hướng xử lý hoặc "Chưa có"] |

_(Không có vấn đề — nếu không có)_

---

## 📝 Notes / Cải tiến

[Ghi chú tự do — cải tiến quy trình, phát hiện mới, v.v.]
```

---

#### Template page chính — Mục Daily Progress Log

```markdown
## 📅 Daily Progress Log

> Bấm vào link từng ngày để xem chi tiết. Không xóa nội dung ngày trước.

| Ngày | Người thực hiện | Epic Status | Tóm tắt | Chi tiết |
|------|----------------|-------------|---------|---------|
| DD/MM/YYYY | [username] (Role) | [status] | [tóm tắt 1 dòng] | [Link sub-page](URL) |
```

---

#### Format update vào Confluence (theo chuẩn AI-DLC):

```markdown
## 1. 🎯 Thông tin chung

| Field | Nội dung |
|-------|----------|
| Chuỗi/ Team | Nhà Thuốc (NT) / [Tên team] |
| Dự án/ CR | [Mã CR] — [Tên CR] |
| DM/ SM phụ trách | [Tên DM/SM] |
| Thời gian triển khai | [Ngày bắt đầu] → [Ngày golive] |
| Loại dự án | New build / Enhancement / Integration / Data / AI feature |

## 2. 🧠 Mục tiêu áp dụng AI-DLC

**Pain point trước khi áp dụng:**
[Mô tả vấn đề trước khi dùng AI]

**Kỳ vọng cải thiện:**
[Mô tả kỳ vọng]

**Scope áp dụng:**
[Phase/feature được áp dụng AI]

## 3. 🔁 AI-DLC Workflow đã áp dụng

### 3.1 Tổng quan flow
- Các phase đã dùng: [Plan / Shape / Build / Quality / Ship / Context / AMS]
- Khác gì so với chuẩn: [Mô tả nếu có]
- Lý do thay đổi: [Lý do nếu có]

### 3.2 Chi tiết từng bước

> Chi tiết từng bước được ghi nhận theo ngày — bấm vào link để xem đầy đủ.

| Ngày | Người thực hiện | Tóm tắt các bước | Chi tiết |
|------|----------------|-----------------|---------|
| DD/MM/YYYY | [username] (Role) | [tóm tắt] | [📆 Xem chi tiết](URL sub-page) |

## 4. ⚠️ Vấn đề gặp phải

| Loại | Mô tả |
|------|-------|
| Prompt chưa hiệu quả | [Mô tả] |
| AI hallucination | [Mô tả hoặc "Không gặp"] |
| Team resistance | [Mô tả hoặc "Không gặp"] |
| Tool limitation | [Mô tả hoặc "Không gặp"] |

## 5. 💡 Đề xuất cải tiến

| Area | Đề xuất |
|------|---------|
| Workflow | [Đề xuất] |
| Prompt | [Đề xuất] |
| Tool | [Đề xuất] |
| Training | [Đề xuất] |

## 6. 🔁 Playbook đề xuất

[Step-by-step đề xuất để reuse cho CR tương tự]

**Khả năng reuse:** Yes/No — [Lý do]

## 7. ⭐ Đánh giá maturity (self-assessment)

| Level | Mô tả | Chọn |
|-------|-------|------|
| Level 1 | Có dùng AI rời rạc | |
| Level 2 | Có workflow rõ ràng | |
| Level 3 | Có prompt chuẩn + reuse | |
| Level 4 | Có đo lường + optimize | |
| Level 5 | Scale được toàn program | |

## 📅 Daily Progress Log

| Ngày | Người thực hiện | Epic Status | Tóm tắt | Chi tiết |
|------|----------------|-------------|---------|---------|
| DD/MM/YYYY | [username] (Role) | [status] | [tóm tắt] | [Xem chi tiết](URL) |
```

**Quy tắc update theo role:**

| Role | Phần bắt buộc update | Thời điểm |
|------|---------------------|-----------|
| **BA** | Mục 1 (Thông tin chung), Mục 2 (Mục tiêu) | Khi bắt đầu CR |
| **DEV** | Sub-page ngày làm việc — bảng Tasks | Sau khi tạo MR |
| **Tester** | Sub-page ngày làm việc — bảng Tasks + Bugs | Sau khi tạo ticket test |
| **TechLead** | Mục 5 (Đề xuất), Mục 6 (Playbook), Mục 7 (Maturity) | Sau khi merge MR |
| **SM** | SM Dashboard trên page chính + SM Summary trong sub-page ngày | Daily |

**Prompt mẫu tạo sub-page daily:**
```
# Tạo sub-page daily progress cho CR [mã CR] ngày [DD/MM/YYYY]
rde_publish_to_confluence(
  parent_page_id="[page_id chính]",
  title="📆 DD/MM/YYYY — Daily Progress — [Mã CR]",
  content="[Nội dung theo template sub-page]",
  space_key="AIN"
)
```

**Prompt mẫu để update Confluence:**
```
# Update AI-DLC report cho CR [mã CR]
chain_id: PHARMACY
source_type: confluence
query: [mã CR] AI-DLC report

# Sau khi tìm được page_id:
rde_publish_to_confluence(
  page_id="[page_id]",
  title="[Tên CR]",
  content="[Nội dung update theo format trên]",
  space_key="AIN"
)
```

---

## Nguyên tắc chung cho mọi AI Agent

1. **Không giả định** nội dung ticket, spec, hay code — luôn query MCP trước.
2. **Không dùng tên "Long Châu"** trong tài liệu mới — tên hiện tại là **Nhà Thuốc** hoặc **NT**.
3. **Mọi truy vấn MCP** phải có `chain_id: PHARMACY` và `source_type` phù hợp.
4. **Không tạo tài liệu mới** khi đã có tài liệu tương tự trên Confluence — update thay vì duplicate.
5. **Không merge vào `main`** nếu không có approval từ TechLead.
6. **Luôn gắn mã ticket** vào branch name, commit message, và MR title.

## Quy tắc trung thực — Không suy đoán

> Áp dụng cho mọi AI agent trong mọi tình huống.

**Nguyên tắc cốt lõi:** Chỉ nói những gì có bằng chứng từ dữ liệu thực tế (tool output, file content, API response). Không được suy đoán, đoán mò, hoặc tự thêm giải thích khi không có căn cứ.

### Quy tắc cụ thể

| Tình huống | Hành vi SAI ❌ | Hành vi ĐÚNG ✅ |
|-----------|--------------|----------------|
| Không biết nguyên nhân của một sự việc | Đưa ra giải thích "có vẻ...", "có thể do..." | Nói thẳng: "Không rõ nguyên nhân" |
| Không có dữ liệu để xác nhận | Suy đoán và trình bày như sự thật | Nói: "Không có thông tin để xác nhận điều này" |
| Kết quả tool không đủ rõ | Tự diễn giải thêm ngoài dữ liệu | Chỉ báo cáo đúng những gì tool trả về |
| Bị hỏi lý do của một sự việc không rõ | Đoán lý do rồi trình bày tự tin | Thừa nhận không biết và đề xuất cách tìm hiểu |

### Ví dụ thực tế

```
# Tình huống: ticket thiếu label, không rõ ai tạo hay tại sao thiếu

❌ SAI:
"Ticket này có vẻ được tạo thủ công hoặc trước khi rule được áp dụng"
→ Không có bằng chứng nào cho điều này

✅ ĐÚNG:
"Ticket đang thiếu label AI_Native, đã gắn thêm rồi"
→ Chỉ báo cáo sự thật từ dữ liệu, không giải thích thêm
```

### Khi không biết → nói thẳng

```
"Không rõ lý do tại sao X xảy ra — cần kiểm tra thêm [nguồn cụ thể] để xác nhận."
```

---

**Version**: 1.0
**Added**: 2026-05-18
**Reason**: AI agent tự thêm giải thích không có căn cứ khi được hỏi về nguyên nhân sự việc

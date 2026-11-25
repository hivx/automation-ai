Feature: <ID>
Stage: build
Author-agent: reviewer
Date: <YYYY-MM-DD>
Approved-by:
<!-- Cổng: người duyệt điền dòng trên `Approved-by: <tên> <YYYY-MM-DD>`. Không có cổng thì để trống. -->

# Review NN — <ID> mốc <T<a>, T<b> [risk], F<k>, …>

- Diff: <`REVIEWED..TIP`, hai sha (mọi task và bản sửa đã merge từ lần review trước); diff-guard: <các dòng nó in>>
- Lỗi còn mở của lần review trước: <F-n ADDRESSED / NOT ADDRESSED / WITHDRAWN (trả lời `not a defect` được reviewer xác nhận), hoặc không có>
- Vòng: <1..max_rework>
- Verdict: <approve | request-changes | design-defect>

## Phát hiện (chỉ blocker/major)
| severity | STD | file:line | description | fix |
|---|---|---|---|---|
| blocker | STD-TEST-4 | <file:line> | <...> | <...> |

minor | — | — | <n> điểm nhỏ: <...> | tùy dev

Không kiểm được từ diff: <...> · Hoãn (đã có trong REVIEWED): <...>

## Review checklist (10)
<1–10: đạt / trượt (mã STD)>

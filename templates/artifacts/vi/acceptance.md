Feature: <ID>
Stage: verify
Author-agent: qa
Date: <YYYY-MM-DD>
Approved-by:
<!-- Cổng: người duyệt điền dòng trên `Approved-by: <tên> <YYYY-MM-DD>`. Không có cổng thì để trống. -->

# Acceptance <ID>

Verdict: <accepted | rework | design-defect>
Commit: <git rev-parse HEAD của team/<ID>>

## Tiêu chí
| criterion | command | output excerpt | verdict |
|---|---|---|---|
| AC-1 | `<lệnh>` | `<đầu ra thật>` | đạt / không |

## Chạy thử
<!-- Làm trước tiên, trên bản đang chạy, đúng như người yêu cầu sẽ làm (skills/verify/references/try-it.md). Chạy thử không đạt là rework. -->
- Bản chạy: <site / URL / lệnh>, commit <sha>, chứng minh đang chạy mã nào: <đường dẫn code, các tiến trình khởi động lúc …>, tính năng đang bật: <có / cách bật>
- Đã làm: <làm gì → thấy gì (đầu ra, bản ghi được tạo, đường dẫn ảnh chụp)>
- Anh/chị thử (≤ 3 bước): 1. <…> 2. <…> 3. <…>

## Kiểm chung
- `cmd.test`: <dòng tổng kết>
- `cmd.lint`: <đầu ra>
- `cmd.typecheck`: <đầu ra>
- Diff guard: <đầu ra | không thấy gì>
- Migration lên/xuống: <đầu ra | không áp dụng>

## Review
<!-- Chỉ làn trực tiếp: /team:direct không có review-NN.md. Làn khác thì xóa mục này. -->
- Khoảng: <sha>..<sha>; verdict: <approve | request-changes>
- <finding> → <commit sửa | not a defect: bằng chứng | deferred>

## Acceptance checklist (6)
<!-- Làn đội (qa). Làn trực tiếp: xóa mục này và mục DoD. -->
<1–6: đạt / trượt (mã STD)>

## DoD
- Phần build (test, code, tài liệu sửa trong task): <xong | thiếu: …>
- As-Built, CHANGELOG, tài liệu người dùng: <writer làm, sau G4>

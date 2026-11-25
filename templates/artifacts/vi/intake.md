Feature: <ID>
Stage: intake
Author-agent: team-leader
Date: <YYYY-MM-DD>
Approved-by:
<!-- Cổng: người duyệt điền dòng trên `Approved-by: <tên> <YYYY-MM-DD>`. Không có cổng thì để trống. -->

# Intake <ID> — <tiêu đề ngắn>

- Yêu cầu gốc: "<nguyên văn>"
- Nguồn: <hội thoại | issue #N>
- Loại việc: <feature | bug | hotfix | change | refactor | ...>
- Playbook: <tên playbook>
- Size: <S | M | L>
- Lane: <direct | team>
- Base: <nhánh, chỉ ghi khi khác base_branch (hotfix: nhánh đang chạy ở prod)>
- Mode: <ask | decide>
- Lý do chọn playbook/cỡ: <một câu>
- Skill tạm: <không cần | tên + bước cần>
- Ngân sách: max_agents_per_feature = <n>; feature_budget_usd = <n | không giới hạn>

## Đọc lại yêu cầu
<!-- Chỉ dùng ở làn trực tiếp (skill direct, bước 2); làn đội có phần này trong spec.md. ≤ 5 dòng bằng lời của người yêu cầu, đưa xem trong hội thoại. -->
- Anh/chị yêu cầu: "<trích nguyên văn yêu cầu>"
- Anh/chị sẽ thấy: <làm ở đâu (màn hình, phiếu, lệnh) → làm gì → thấy gì xảy ra>
- Bật sẵn: <có / tắt vì …>
- Không gồm: <phần ngoài phạm vi lớn nhất>
- Đề xuất thêm (chỉ làm khi anh/chị chọn): <… hoặc không có>

## Tiêu chí
<!-- Chỉ dùng ở làn trực tiếp. S ≤ 5, M ≤ 12; đổi hành vi đã có thì thêm một dòng "phải giữ nguyên". -->
| ID | Tiêu chí (đo được) | Từ | Cách kiểm |
|---|---|---|---|
| AC-1 | <...> | "<lời yêu cầu>" | <lệnh hoặc bước có kết quả> |

## Cách làm
<!-- Chỉ dùng ở làn trực tiếp, ≤ 10 dòng. -->
- Điểm chạm: <file — đổi gì>
- Đổi hợp đồng hoặc schema: <tên chính xác, hoặc không>
- Cách chọn / cách bỏ: <mỗi cách một dòng>
- Cause: <file:line — vì sao> (chỉ cho lỗi)

## Đổi cỡ hoặc đổi làn (nếu có)
- <YYYY-MM-DD>: <cũ> → <mới> — <lý do>

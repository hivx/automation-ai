Feature: <ID>
Stage: plan
Author-agent: tech-lead
Date: <YYYY-MM-DD>
Approved-by:
<!-- Cổng: người duyệt điền dòng trên `Approved-by: <tên> <YYYY-MM-DD>`. Không có cổng thì để trống. -->

# Plan <ID>

- Nhánh feature: `team/<ID>` từ `<base_branch>`
- Số task: <n>; song song tối đa: <limits.max_parallel_dev>

## Design (cỡ M, không có design.md; tối đa 40 dòng)
- Hợp đồng và thay đổi schema: <endpoint / field / migration, đúng tên>
- Touchpoints: <file — đổi gì>
- Test cho từng tiêu chí: <AC-n → file test>

## Shared constraints
- <tên trường, định dạng, giới hạn, phiên bản chép nguyên văn từ spec/design; mọi task dùng chung>

## Thứ tự
1. <nhóm task, lý do thứ tự>

## Mỗi file một chủ
| File | Task chủ | Task khác đụng vào | Thứ tự |
|---|---|---|---|

## Nhóm song song
- <T2, T3> (không chung file)

## Mốc kiểm
- Lượt 1 (<T1>): <cái gì chạy được từ đầu đến cuối>; `cmd.test` một lần, rồi một lượt review

## Trọng tâm review
- <tối đa 5 đầu vào hoặc tình huống lỗi mà spec ngụ ý → test ở T<N>>

## Rủi ro
| Rủi ro | Dấu hiệu | Cách xử lý |
|---|---|---|

## Walking skeleton (cỡ L)
<T1 chạy đầu-cuối gồm những gì>

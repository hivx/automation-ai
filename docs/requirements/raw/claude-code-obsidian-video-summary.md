# Tóm tắt video: Dùng Claude Code kết hợp Obsidian làm "bộ nhớ" cho agent

**Thời lượng:** khoảng 10 phút 19 giây (720p, có phụ đề song ngữ Anh–Việt in sẵn trên hình)
**Hình thức:** một người ngồi trước webcam, sau đó chia sẻ màn hình (ứng dụng Obsidian) kèm webcam nhỏ ở góc dưới bên trái
**Chủ đề:** cách xây hệ thống agent hoạt động tự chủ chỉ bằng Claude Code và một vault Obsidian, không cần các công cụ "vòng lặp / agent" phức tạp đang được quảng cáo

---

## 1. Tóm tắt trong 5 dòng

- Người nói cho rằng các video về "vòng lặp, agent…" xoay quanh Claude Code đều bị làm quá phức tạp và thổi phồng. Cách của anh rất đơn giản.
- Cốt lõi là **một vault Obsidian** làm nơi chứa toàn bộ "ký ức" của agent, thay cho thư mục bộ nhớ mặc định của Claude Code.
- Các ghi chú được **nối với nhau bằng liên kết wiki** (`[[...]]`), nên khi agent đọc một ghi chú "chỉ mục", nó được dẫn đi đọc tiếp toàn bộ ghi chú liên quan, giống như một vòng lặp tự động.
- Hai file giữ cho hệ thống chạy: `CLAUDE.md` (quy tắc làm việc) và `MEMORY.md` (trỏ tới vault). Thêm **ghi chú hằng ngày kèm mục lục** để agent tra cứu nhanh.
- Cùng một vault cho phép **nhiều agent/phiên làm việc chia sẻ bối cảnh** mà không giẫm chân nhau.

---

## 2. Diễn biến theo mốc thời gian

| Thời điểm | Nội dung |
|---|---|
| 00:00 – 00:30 | **Mở đầu.** Nếu bạn dùng Claude Code một thời gian, chắc đã thấy nhiều video về vòng lặp, agent… Người nói thấy tất cả đều quá phức tạp. Anh khẳng định không bán gì, chỉ chia sẻ cách làm. Anh cho xem bảng điều khiển doanh thu định kỳ hằng tháng và nói kiếm khoảng **100.000 USD/tháng**, "tất cả nhờ AI". (Trên màn hình là bảng "The Numbers": tổng doanh thu định kỳ khoảng 95.403 USD/tháng, tương đương 1,14 triệu USD/năm.) |
| 00:30 – 01:00 | **Công cụ chính là một vault Obsidian.** Nhiều người nghe về Obsidian nhưng dùng sai cách: chỉ lưu ghi chú. Chìa khóa là để một agent (hoặc nhiều agent) **thật sự làm việc** trên vault đó, và cần có hướng dẫn rõ ràng. |
| 01:00 – 02:00 | **Chuyển bộ nhớ của Claude sang Obsidian.** Thay vì để file bộ nhớ ở thư mục mặc định, anh chuyển hết sang vault. Các file ban đầu đặt tên tệ và lộn xộn, nên anh bảo Claude **đổi tên và gộp lại: từ khoảng 107 file xuống còn khoảng 17**. Lợi ích: agent thông minh và sắc bén hơn vì không phải quét hàng trăm file; mọi thứ gọn gàng, cả người lẫn agent đều dễ tìm; toàn bộ vault còn được **sao lưu lên GitHub**. |
| 02:00 – 03:30 | **Ví dụ: ghi chú "Buckaroo Crew".** Doanh nghiệp tên Carson James; sản phẩm chính là nền tảng thành viên Buckaroo Crew. Có một thư mục cùng tên và một **file chính cùng tên với thư mục**, đóng vai trò bản tổng quan, liên kết tới mọi ghi chú khác. Agent đọc file này sẽ "đi săn" theo từng liên kết, đọc hết các ghi chú trong thư mục và nắm toàn bộ doanh nghiệp (sản phẩm, tính năng, v.v.). |
| 03:30 – 05:10 | **Ví dụ: thư mục "Jobs" và ghi chú "Creating Campaigns".** Mỗi công việc (tạo chiến dịch, soạn email, quảng cáo Facebook…) có một file markdown chỉ mục riêng. File "Creating Campaigns" chỉ có **8 bước**, nhưng mỗi bước dẫn tới một ghi chú khác (kiến thức marketing, chân dung khách hàng, loại chiến dịch, cách dựng trang bán hàng…). Ghi chú này cũng liên kết ngược về Buckaroo Crew, nên agent vừa biết **cách làm** vừa có **bối cảnh sản phẩm**. Người nói ví đây là "vòng lặp mà mọi người hay nhắc đến". |
| 05:10 – 05:50 | **Cách ra lệnh.** Khi bật agent, anh chỉ nói kiểu: "Mình sẽ tạo một chiến dịch, làm ưu đãi này". Agent đọc ghi chú, làm theo quy trình và xong chiến dịch. Quảng cáo Facebook, soạn email cũng làm y hệt. |
| 05:50 – 06:55 | **Hai file quan trọng của Claude Code.** (1) `CLAUDE.md`: "đây là cách chúng ta làm việc"; (2) `MEMORY.md`: file bộ nhớ mặc định của Claude Code. Việc cần làm là sửa `MEMORY.md` để **ghi rằng mọi ký ức nằm trong vault** và chỉ tới vị trí vault. Trong `CLAUDE.md`, đặt quy tắc: thay vì tạo file bộ nhớ mới, hãy ghi vào vault; **chỉ tạo ghi chú mới khi thật sự cần, ưu tiên ghi thêm vào ghi chú có sẵn**, để tránh phình to. Người nói nhấn mạnh `CLAUDE.md` của anh "rất chống phình to" và đây chỉ là một trong nhiều quy tắc. |
| 06:55 – 08:30 | **Ghi chú hằng ngày (daily notes).** Điều khiến hệ thống thật sự hữu ích. Cuối mỗi phiên, cuối ngày, hoặc giữa phiên sau khi xong việc lớn, anh bảo agent **viết ghi chú hằng ngày** (ngày, giờ, liệt kê việc đã làm). Anh không tự viết. Khi cần nhớ lại đã làm gì, bắt đầu từ khi nào, agent tra lại. Mẹo: **đầu mỗi ghi chú có một mục lục (Index)** tóm tắt, bên dưới mới là phần chi tiết. Agent chỉ quét mục lục để tìm đúng bối cảnh thay vì đọc hết. |
| 08:30 – 09:05 | **Không cần công cụ phức tạp.** Với quy trình chuẩn như trên, "bạn không cần OpenClaw và đủ thứ khác". Chỉ cần thiết lập thông tin API, các MCP của bạn, là có một agent tự động hoàn chỉnh. |
| 09:05 – 10:05 | **Lợi ích phụ: nhiều agent.** Anh chỉ dùng một agent nhưng chạy trong nhiều phiên, mỗi phiên cho một dự án. Các agent đôi khi làm lẫn việc của nhau, nhưng vì cùng hướng dẫn và cùng vault, khi một agent cập nhật ghi chú hằng ngày thì agent kia thấy được. Đây là cách để nhiều agent "nói chuyện" với nhau, đảm bảo không phá việc của nhau và có thêm bối cảnh. |
| 10:05 – 10:19 | **Kết luận.** Để ký ức của mọi agent trong cùng một vault là cực kỳ hữu ích. Anh chưa thấy cần thêm thứ gì khác. Cách này nhanh, hiệu quả, chạy được. "Hãy thử xem." |

---

## 3. Mô hình hệ thống (rút gọn)

```
Vault Obsidian (sao lưu GitHub)
├── Thư mục dự án / sản phẩm
│   └── File chính cùng tên thư mục  ← "tổng quan", liên kết [[wiki]] tới mọi ghi chú con
├── Jobs / quy trình công việc
│   └── Creating Campaigns.md        ← chỉ mục 8 bước, mỗi bước liên kết tới ghi chú chi tiết
├── Daily Notes
│   └── 2026-06-11.md                ← có Index (mục lục) ở đầu + Detail bên dưới
│
Claude Code
├── CLAUDE.md  → quy tắc làm việc (chỉ ghi thêm, không tạo file thừa, tránh phình to…)
└── MEMORY.md  → chỉ tới vault: "mọi ký ức nằm ở đây"
```

**Cơ chế "vòng lặp":** agent đọc 1 ghi chú chỉ mục → đi theo các liên kết → đọc hết bối cảnh cần thiết → thực hiện công việc, không cần viết thêm vòng lặp hay khung agent nào.

---

## 4. Các điểm đáng áp dụng

1. **Gom ký ức về một nơi:** chuyển file bộ nhớ của Claude vào vault, đổi tên rõ ràng và gộp lại cho ít file (ví dụ 107 → 17).
2. **Mỗi thư mục có một file chính cùng tên** làm tổng quan, và mỗi quy trình có một file chỉ mục các bước, nối bằng liên kết wiki.
3. **`MEMORY.md` trỏ tới vault**, `CLAUDE.md` quy định cách ghi nhớ (ưu tiên ghi thêm vào ghi chú cũ, hạn chế tạo file mới).
4. **Ghi chú hằng ngày do agent tự viết**, kèm mục lục ở đầu để tra cứu nhanh.
5. **Dùng chung vault cho nhiều phiên/agent** để chúng chia sẻ bối cảnh.
6. **Sao lưu vault lên GitHub** để không mất ký ức.

---

## 5. Ghi chú về cách tóm tắt

- Mình **không nghe được âm thanh** (môi trường không tải được mô hình nhận dạng giọng nói). Nội dung trên được dựng từ **phụ đề tiếng Việt in sẵn trong video** (đọc bằng OCR mỗi 2 giây) và xem trực tiếp các khung hình. Phụ đề tiếng Việt là bản dịch tự động từ tiếng Anh nên có thể có đôi chỗ dịch chưa sát.
- Một số mốc thời gian chỉ gần đúng (±2 giây). Các con số (107 → 17 file, 8 bước, 100.000 USD/tháng) lấy từ phụ đề, riêng số doanh thu có đối chiếu với bảng "The Numbers" trên màn hình.
- Tên người nói không hiện rõ trong video. Trong các ghi chú trên màn hình, doanh nghiệp là "Carson James" và agent được nhắc là "Jarvis", nên mình chỉ gọi chung là "người nói".

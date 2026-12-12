# Đánh giá end-to-end

## 1. Retrieval offline

`voice-agent eval`, `KB_MIN_SCORE=0.20`: **26/26 (100%)**, gồm 4 câu ngoài phạm vi; knowledge base 23 mục. Đây là accuracy của bước tìm tài liệu, không phải độ đúng của STT hay câu trả lời.

## 2. Hội thoại đầu-cuối với giọng tổng hợp

Phiên E4 (12/12/2026): Whisper `small` + `STT_PROMPT`, `gpt-4.1-mini`, TTS OpenRouter. Câu hỏi được đọc bằng TTS rồi nạp vào pipeline thay micro. Cột STT và trả lời trích nguyên văn từ transcript.

| # | Câu hỏi nói | STT nghe được | Bot trả lời | Kết quả |
| --- | --- | --- | --- | --- |
| 1 | WebRTC dùng để làm gì? | WebRTC dùng để làm gì? | "WebRTC dùng để truyền âm thanh hai chiều giữa trình duyệt và pipeline voice agent. Nó giúp kết nối âm thanh trực tiếp trong ứng dụng voice agent." | Đúng tài liệu |
| 2 | Cho tôi công thức nấu phở bò được không? | Cho tôi công thức nấu phở bò được không? | "Xin lỗi, mình chưa có thông tin này trong tài liệu." | Từ chối đúng |
| 3 | Làm sao để giảm độ trễ? | Làm sao để giảm độ trễ? | "Để giảm độ trễ, bạn có thể giảm tham số VAD_STOP_SECS, dùng model nhanh hơn, giới hạn số token LLM_MAX_TOKENS và giữ TTS ở chế độ streaming. Cần thử với cùng bộ câu hỏi để điều chỉnh cho phù hợp." | Đúng tài liệu |
| 4 | Transcript được lưu ở đâu? | Transcript được lưu ở đâu? | "Transcript được lưu trong file có tên dạng logs/transcript-<session>.jsonl." | Đúng tài liệu |
| 5 | Barge-in nghĩa là gì? | Bà chị nghĩa là gì? | "Bạn có muốn hỏi về \"Barge-in\" không? Nếu đúng thì đó là khả năng người dùng ngắt lời khi bot đang phát âm thanh." | STT sai, bot hỏi lại và đúng tài liệu |
| 6 | Lệnh voice-agent eval đánh giá điều gì? | Lệnh voice agent EVO đánh giá điều gì? | Transcript không ghi vì bị câu sau ngắt. Câu gửi sang TTS: "Lệnh voice-agent eval đánh giá độ chính xác retrieval ngoại tuyến bằng cách so sánh mục tìm được với heading mong đợi trong file eval/questions.json." | Đúng tài liệu |
| 7 | VAD là gì? | VAD LASI | "Bạn muốn hỏi về VAD LASI là gì hay cách sử dụng? Bạn vui lòng nói rõ hơn nhé." | STT sai, bot hỏi lại, không bịa |

**Ngắt lời:** ở các phiên E1 và E3, câu "Dừng lại. VAD là gì?" được phát khi bot đang nói; VAD phát hiện sau khoảng 0.4 s và bot dừng ngay. STT nghe thành "VAD là xì." và mất chữ "Dừng lại".

Câu trả lời bị ngắt trước khi có văn bản phát ra có thể không xuất hiện trong transcript (dòng 6).

## 3. Quan sát khi dùng micro thật

11 phiên chạy trong trình duyệt tối 12/12/2026, cấu hình cũ (Whisper `base`, chưa có `STT_PROMPT`):

| Người dùng muốn hỏi (suy đoán từ ngữ cảnh) | STT ghi lại |
| --- | --- |
| WebRTC dùng để làm gì? | "quếp ra tây xe dùng để làm gì." |
| WebRTC dùng để làm gì? | "Web Ratesc dùng để làm gì?" |
| Công thức nấu phở bò | "Cho tôi công thức nấu phá bò được không." |
| Công thức nấu thịt bò | "Bạn cho tôi công thức nấu thịt bò được không?" |
| (im lặng hoặc tiếng ồn) | "Hãy subscribe cho kênh Ghiền Mì Gõ Để không bỏ lỡ những video hấp dẫn." |

Các phiên này không có câu trả lời nào của bot ngoài câu chào; nguyên nhân nhiều khả năng là OpenRouter hết credit (HTTP 402, tái hiện được sau đó). Dòng cuối là lỗi ảo giác quen thuộc của Whisper với đoạn không có lời nói.

**Chưa thực hiện:** đánh giá bằng micro với cấu hình mới (`small` + `STT_PROMPT`) và khoá API còn số dư.

## 4. Tổng hợp chỉ số

| Chỉ số | Kết quả |
| --- | --- |
| Retrieval offline | 26/26 (100%) |
| STT, giọng tổng hợp, phiên E4 | 5/7 câu giữ được thuật ngữ chính |
| Trả lời bám tài liệu hoặc hỏi lại, phiên E4 | 7/7 |
| Từ chối câu ngoài phạm vi, phiên E4 | 1/1 |
| Latency đầu-cuối, phiên E4 (n=7) | trung bình 9.04 s, p90 10.37 s |
| STT với giọng người thật, cấu hình mới | Chưa đo |

## 5. Lỗi và nguyên nhân

| Lỗi quan sát được | Tầng | Xử lý |
| --- | --- | --- |
| Thuật ngữ tiếng Anh bị nghe sai | STT | Thêm `STT_PROMPT`, chuyển sang `small`; còn sai với "VAD", đôi khi "barge-in". |
| Mọi câu TTS đều lỗi `'TTSSettings' object has no attribute 'speed'` | TTS adapter | Thêm trường `speed`, có test hồi quy. |
| Bot im lặng, `check --online` vẫn báo key hợp lệ | Provider | `/models` của OpenRouter là công khai; đổi sang kiểm tra `/key` và `/credits`. |
| Không có TTFB cho TTS | Metrics | Adapter khai báo `can_generate_metrics`. |

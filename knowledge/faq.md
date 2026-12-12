# Hướng dẫn sử dụng Voice Agent Day 26

Tài liệu này mô tả phạm vi trợ lý hỏi đáp về kiến trúc, cấu hình và vận hành voice agent của lab.
Nguồn là README.md, RULES.md và mã nguồn trong `src/voice_agent/` của repository.

## Voice agent trong lab này làm nhiệm vụ gì?
Voice agent nhận câu hỏi bằng giọng nói tiếng Việt, tìm thông tin trong knowledge base, rồi trả lời bằng giọng nói. Nó chỉ nên trả lời câu hỏi có căn cứ trong tài liệu đã nạp.

## Một lượt hội thoại đi qua những bước nào?
Âm thanh từ trình duyệt đi qua WebRTC, VAD phát hiện lúc người dùng nói xong, STT chuyển giọng nói thành chữ, LLM xử lý câu hỏi và có thể gọi công cụ tra cứu, sau đó TTS tạo âm thanh trả lời.

## WebRTC dùng để làm gì?
WebRTC truyền âm thanh hai chiều giữa trình duyệt và pipeline voice agent. Ứng dụng mẫu mở client tại `http://localhost:7860/client` sau khi chạy server.

## VAD là gì và khi nào kết thúc lượt nói?
VAD là bộ phát hiện hoạt động giọng nói. Trong cấu hình mẫu, Silero VAD xem lượt nói kết thúc sau một khoảng im lặng do `VAD_STOP_SECS` quy định; mặc định là 0.2 giây.

## STT làm gì trong pipeline?
STT (Speech-to-Text) nhận âm thanh của người dùng và chuyển thành văn bản để LLM xử lý. Cấu hình mẫu dùng provider OpenAI với model `gpt-4o-transcribe`.

## TTS làm gì trong pipeline?
TTS (Text-to-Speech) chuyển câu trả lời thành âm thanh. Cấu hình mẫu dùng provider OpenAI, model `gpt-realtime-2.1-mini` và giọng `marin`.

## LLM có nhiệm vụ gì?
LLM hiểu câu hỏi, quyết định gọi công cụ khi cần tra cứu và soạn câu trả lời dựa trên kết quả công cụ. Cấu hình mẫu dùng OpenAI `gpt-4.1-mini`.

## Công cụ search_knowledge dùng để làm gì?
`search_knowledge` tìm các mục liên quan trong file knowledge base và trả về kết quả cùng trạng thái tìm thấy. Prompt yêu cầu agent tra cứu trước khi trả lời câu hỏi kiến thức.

## Agent phản hồi thế nào khi tài liệu không có câu trả lời?
Khi công cụ trả về `found=false`, agent cần từ chối lịch sự bằng câu “Xin lỗi, mình chưa có thông tin này trong tài liệu.” và không tự suy đoán nội dung.

## Knowledge base cần viết theo định dạng nào?
Knowledge base là Markdown UTF-8. Mỗi mục bắt đầu bằng heading cấp hai `##` là một câu hỏi; phần văn bản bên dưới là câu trả lời được phép dùng cho đến heading câu hỏi tiếp theo.

## KNOWLEDGE_PATH chọn file tài liệu thế nào?
`KNOWLEDGE_PATH` chỉ đường dẫn đến file Markdown kiến thức. Giá trị mẫu là `knowledge/faq.md`; đường dẫn tương đối được tính từ thư mục gốc dự án.

## KB_TOP_K điều khiển điều gì?
`KB_TOP_K` giới hạn số mục tìm kiếm tối đa được đưa vào kết quả. Cấu hình mẫu đặt là 3.

## KB_MIN_SCORE ảnh hưởng thế nào đến tra cứu?
`KB_MIN_SCORE` là ngưỡng điểm tối thiểu để coi một kết quả là đủ liên quan. Tăng ngưỡng giúp giảm nhận nhầm câu ngoài phạm vi, nhưng có thể làm bỏ sót câu hỏi diễn đạt khác.

## Làm sao giảm độ trễ mà không cắt lời quá sớm?
Có thể thử giảm `VAD_STOP_SECS`, dùng model nhanh hơn, giới hạn `LLM_MAX_TOKENS` và giữ TTS streaming. Cần thử với cùng bộ câu hỏi vì ngưỡng VAD quá ngắn có thể kết thúc lượt khi người nói đang ngập ngừng.

## Barge-in nghĩa là gì?
Barge-in là khả năng người dùng ngắt lời khi bot đang phát âm thanh. Có thể bật hoặc tắt bằng `ALLOW_INTERRUPTIONS`; cấu hình mẫu đặt là `true`.

## Làm thế nào chạy agent trên máy local?
Sau khi cài dependencies, cấu hình API key trong file `.env` không được commit, rồi chạy `voice-agent run`. Mở `http://localhost:7860/client`, bấm Connect và cấp quyền microphone.

## Lệnh voice-agent ask có tác dụng gì?
`voice-agent ask "câu hỏi"` chạy tra cứu knowledge base ngoại tuyến để xem công cụ chọn mục nào. Lệnh này không cần microphone và không gọi API.

## Lệnh voice-agent eval đánh giá điều gì?
`voice-agent eval` đo độ chính xác retrieval ngoại tuyến bằng cách so mục tìm được với heading mong đợi trong `eval/questions.json`. Nó không đo chất lượng STT, LLM hay TTS.

## Lệnh voice-agent check --online kiểm tra điều gì?
Lệnh này kiểm tra cấu hình và kết nối xác thực provider trực tuyến. Cần đặt API key hợp lệ trong `.env`; key không nên được ghi vào log hoặc commit.

## Transcript được lưu ở đâu và có nội dung gì?
Mỗi phiên được ghi thành file `logs/transcript-<session>.jsonl`. Theo thiết kế bài lab, chỉ dùng trích đoạn văn bản cần thiết trong báo cáo, loại thông tin cá nhân và không đưa file ghi âm vào repository.

## Vì sao không nên commit file .env?
`.env` có thể chứa API key và thông tin bí mật. Chỉ commit `.env.example` không có key thật; nếu key bị lộ cần thu hồi tại nhà cung cấp.

## Có thể dùng provider nào cho các thành phần?
LLM hỗ trợ OpenAI hoặc Anthropic; STT hỗ trợ OpenAI, Deepgram, OpenRouter hoặc Whisper chạy local; TTS hỗ trợ OpenAI, Cartesia hoặc OpenRouter. Cấu hình provider và model nằm trong `.env`.

## Phạm vi trả lời của trợ lý trong lab
Trợ lý này chuyên giải đáp về kiến trúc, cấu hình, tra cứu và vận hành voice agent Day 26 theo tài liệu trong repository. Với chủ đề không có trong các mục kiến thức, agent cần báo chưa có thông tin thay vì suy đoán.

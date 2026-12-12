# Voice Agent Architecture Record

## 1. System overview

**Domain:** hướng dẫn kiến trúc, cấu hình, tra cứu và vận hành Voice Agent Day 26 theo tài liệu trong repository. **Người dùng:** học viên cần hiểu và chạy bộ khung voice agent. Agent không tư vấn chủ đề ngoài tài liệu.

Luồng chạy theo mã nguồn hiện tại: trình duyệt WebRTC → Silero VAD → STT → LLM và tool `search_knowledge` → TTS → âm thanh về trình duyệt. Knowledge base nằm ở `knowledge/faq.md`; transcript văn bản được ghi dưới `logs/`.

```mermaid
flowchart LR
    U([Người dùng]) -->|microphone| W[WebRTC client]
    W --> V[Silero VAD]
    V --> S[STT]
    S --> L[LLM]
    L <-->|search_knowledge| K[(knowledge/faq.md)]
    L --> T[TTS]
    T -->|âm thanh| W
    L -.-> G[(logs/transcript-*.jsonl)]
```

## 2. Thành phần và cấu hình đang dùng

`.env` dùng OpenRouter cho LLM và TTS, Whisper chạy local (CPU, `int8`) cho STT.

| Thành phần | Provider / model | Tham số chính | Lý do |
| --- | --- | --- | --- |
| STT | Whisper local `small` | `vi`, `STT_PROMPT` chứa thuật ngữ | Nhận đúng thuật ngữ tốt hơn `base` (mục 4). |
| LLM | OpenRouter `openai/gpt-4.1-mini` | temperature `0.3`, max tokens `300` | Gọi tool ổn định qua endpoint tương thích OpenAI. |
| TTS | OpenRouter `microsoft/mai-voice-2.1-flash`, `vi-VN-Harper` | PCM 24 kHz, `TTS_SPEED` | Có giọng tiếng Việt. Adapter: `openrouter_tts.py`. |
| VAD / turn-taking | Silero VAD + Smart Turn | stop secs `0.2`, confidence `0.7`, interruptions `true` | Giá trị mặc định Pipecat khuyến nghị. |
| Knowledge base | `knowledge/faq.md`, 23 mục | top K `3`, min score `0.2` | Tìm kiếm từ khoá có IDF. |
| Đo latency | `latency.py` (observer) | ghi vào transcript JSONL | `voice-agent latency` in trung bình và p90. |

## 3. Grounding và an toàn

- `src/voice_agent/prompts.py` yêu cầu gọi `search_knowledge` cho câu hỏi kiến thức, chỉ dùng dữ liệu tool trả về và từ chối khi `found=false`.
- Câu hỏi chào hỏi có thể trả lời tự nhiên; câu mơ hồ cần hỏi lại. Câu trả lời được yêu cầu ngắn, bằng tiếng Việt, không dùng markdown.
- `src/voice_agent/knowledge.py` chuẩn hóa chữ thường và bỏ dấu tiếng Việt trước khi so khớp unigram/bigram có trọng số IDF.
- `.env` có thể chứa API key nên không đưa vào Git. Transcript là văn bản, không phải file ghi âm; khi trích vào báo cáo cần bỏ thông tin cá nhân.

## 4. Thí nghiệm tuning

**Cách đo.** Chạy đúng pipeline của `bot.py`, chỉ thay micro và loa bằng transport nạp âm thanh theo thời gian thực. Câu hỏi là **giọng tổng hợp bằng TTS**, không phải giọng người, nên độ chính xác STT ở đây lạc quan hơn thực tế. Máy đo: Windows, CPU 16 luồng. Ngày đo: 12/12/2026.

### 4.1 STT và chờ hết lượt (6 câu mỗi cấu hình, không tính LLM/TTS)

"Kết thúc lượt" tính từ lúc người dùng ngừng nói đến khi pipeline kết luận đã nói xong. "STT đúng" là số câu giữ được thuật ngữ chính.

| Cấu hình | STT đúng | STT xử lý (trung vị) | Kết thúc lượt (trung vị / trung bình) |
| --- | ---: | ---: | ---: |
| A: `base`, không prompt, VAD 0.2 | 2/6 | 3.05 s | 4.12 / 3.97 s |
| B: `base`, có prompt, VAD 0.2 | 3/6 | 1.40 s | 2.60 / 2.83 s |
| C: `small`, có prompt, VAD 0.2 | 5/6 | 4.19 s | 4.40 / 4.46 s |
| D: `base`, có prompt, VAD 0.6 | 3/6 | 1.38 s | 1.99 / 2.85 s |

### 4.2 Đầu-cuối (STT → LLM → tool → TTS)

Đo bằng `voice-agent latency`, từ lúc người dùng ngừng nói đến lúc bot phát tiếng. Tất cả dùng `STT_PROMPT`.

| Cấu hình | n | Trung bình | p90 | LLM TTFB TB | TTS TTFB TB |
| --- | ---: | ---: | ---: | ---: | ---: |
| E1: `base`, VAD 0.2, max tokens 300 | 6 | 8.97 s | 14.21 s | 4.18 s | 1.81 s |
| E2: `base`, VAD 0.6, max tokens 300 | 6 | 7.37 s | 9.07 s | 2.55 s | 1.78 s |
| E3: `base`, VAD 0.2, max tokens 150 | 6 | 6.40 s | 8.13 s | 2.19 s | 1.45 s |
| E4: `small`, VAD 0.2, max tokens 300 | 7 | 9.04 s | 10.37 s | 2.67 s | 2.89 s |

LLM TTFB của một lượt có tool là tổng của hai lần gọi. Mỗi cấu hình chỉ chạy một phiên, và thời gian LLM/TTS dao động theo mạng nhiều hơn theo tham số (E1 và E2 cùng model nhưng LLM TTFB chênh 1.6 s), nên **không** kết luận được VAD 0.6 hay max tokens 150 nhanh hơn.

### 4.3 Kết luận

- Chọn `small` + `STT_PROMPT` (C/E4). STT nghe sai thì tra cứu và trả lời sai theo, nên ưu tiên độ chính xác dù mỗi lượt chờ STT lâu hơn `base` khoảng vài giây trên CPU. Nếu cần phản hồi nhanh cho demo thì đổi `STT_MODEL=base`.
- `STT_PROMPT` có ích: so A với B, câu "WebRTC" từ nghe sai thành đúng.
- Giữ `VAD_STOP_SECS=0.2`: khác biệt giữa B và D quá nhỏ so với dao động của 6 câu.
- Nút thắt còn lại là STT trên CPU và hai lần gọi LLM qua mạng.

### 4.4 Retrieval: ngưỡng `KB_MIN_SCORE` (offline, 26 câu)

| `KB_MIN_SCORE` | Retrieval đúng |
| ---: | ---: |
| 0.15 | 26/26 (100%) |
| **0.20** (đang dùng) | 26/26 (100%) |
| 0.25 | 24/26 (92%) |
| 0.30 | 23/26 (88%) |

## 5. Failure policy

| Tình huống | Hành vi | Trạng thái kiểm tra |
| --- | --- | --- |
| Câu hỏi ngoài tài liệu | Từ chối, không suy đoán | Đạt: retrieval 4/4; bot từ chối câu "nấu phở bò" trong các phiên E1–E4. |
| STT nghe sai / câu mơ hồ | Hỏi lại ngắn gọn | Đạt một phần: "VAD LASI" và "Bà chị" được hỏi lại; "Cha script" vẫn tra ra đúng mục transcript. |
| Người dùng ngắt lời | Dừng TTS, nhận lượt mới | Đạt với giọng tổng hợp: bot dừng ngay khi VAD phát hiện giọng. Chưa thử bằng mic. |
| Provider lỗi 402/401/429 | Ghi dòng `role="error"` vào transcript | Đã gặp 402 thật (hết credit): bot im lặng. `voice-agent check --online` nay báo số dư âm. |
| Người dùng im lặng lâu | Không tự tạo câu trả lời | Chưa kiểm tra. |

## 6. Reproducibility

- Windows, Python 3.13.7, `pipecat-ai` 1.18.0, Whisper `small`/`base` qua `faster-whisper`.
- Offline: `pytest -q`, `voice-agent eval`, `voice-agent check --online`.
- Chạy thật: `voice-agent run`, mở `http://localhost:7860/client`, sau đó `voice-agent latency "logs/transcript-*.jsonl"`.
- Số đo mục 4.1 và 4.2 dùng script nạp âm thanh tổng hợp, không nằm trong repo; lặp lại bằng mic sẽ cho số khác.

## 7. Bài nâng cao C: đo latency tự động

Trước đó chỉ đọc được TTFB rời rạc của từng service trong log terminal. `LatencyObserver` (`src/voice_agent/latency.py`) ghi một dòng `role="latency"` cho mỗi lượt, và `voice-agent latency` tổng hợp trung bình, p90. Test: `tests/test_latency.py`. Bảng 4.2 là kết quả của lệnh này.

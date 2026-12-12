# Hướng dẫn tuning

Mỗi lần chỉ đổi **một** tham số, hỏi lại cùng bộ câu, ghi kết quả vào `ARCHITECTURE.md` mục 4.
Đổi `.env` xong chỉ cần tắt và chạy lại `voice-agent run`.

## Độ trễ (latency)

```text
latency ≈ chờ hết lượt (VAD_STOP_SECS + smart-turn) + STT + LLM (token đầu + tool call) + TTS (âm thanh đầu) + mạng
```

Hình dưới là **ví dụ minh hoạ** một lượt trả lời mất khoảng 1,6 giây (số của bạn sẽ khác — hãy đo):

```mermaid
gantt
    title Một lượt trả lời · 0 = lúc người dùng ngừng nói (giây, minh hoạ)
    dateFormat x
    axisFormat %S.%L s
    section ⏱️ Chờ
    VAD chờ im lặng 0.2s          : 0, 200
    section 🧠 Hiểu
    STT 0.3s                      : 200, 500
    LLM chọn tool 0.35s           : 500, 850
    search_knowledge ~0s          : 850, 870
    LLM token đầu 0.4s            : 870, 1270
    section 🔊 Nói
    TTS âm thanh đầu 0.3s         : 1270, 1570
```

Đọc hình: **VAD và LLM chiếm phần lớn**. Vì vậy hai núm vặn hiệu quả nhất là `VAD_STOP_SECS`
và `LLM_MODEL`.

```mermaid
quadrantChart
    title VAD_STOP_SECS · nhanh hay tự nhiên?
    x-axis "Chậm phản hồi" --> "Phản hồi nhanh"
    y-axis "Hay cắt lời" --> "Ít cắt lời"
    quadrant-1 "Lý tưởng (hiếm)"
    quadrant-2 "An toàn nhưng chậm"
    quadrant-3 "Tệ nhất"
    quadrant-4 "Nhanh nhưng hay cắt lời"
    "1.0s": [0.25, 0.85]
    "0.6s": [0.55, 0.6]
    "0.2s (mặc định)": [0.85, 0.25]
```

| Tham số | Tác động | Gợi ý thử |
| --- | --- | --- |
| `VAD_STOP_SECS` | Im lặng bao lâu thì Pipecat bắt đầu kiểm tra "người dùng đã nói xong chưa" (mô hình smart-turn quyết định cuối cùng; nếu cho là chưa xong, bot chờ thêm). Nhỏ: nhanh, dễ cắt lời. Lớn: chậm, tự nhiên hơn khi ngập ngừng. Mặc định 0.2 là giá trị Pipecat khuyến nghị; giá trị khác gây cảnh báo `differs from the recommended default` trong log (không phải lỗi) | 0.2 / 0.6 / 1.0 |
| `LLM_MODEL` | Model nhỏ ra token đầu nhanh hơn | `gpt-4.1-mini` vs `gpt-4.1` |
| `LLM_MAX_TOKENS` | Câu trả lời dài → nói lâu, tốn tiền | 150 / 300 |
| `KB_TOP_K` | Nhiều kết quả → prompt dài hơn, chậm hơn một chút | 1 / 3 |
| `STT_PROVIDER=deepgram` | STT streaming, thường nhanh hơn | cần `DEEPGRAM_API_KEY` |

Đọc số đo: log terminal in dòng có `TTFB` cho từng service (bật bởi `enable_metrics=True`).

## Chất lượng câu trả lời

| Tham số | Tác động |
| --- | --- |
| `LLM_TEMPERATURE` | Thấp (0–0.3): bám tài liệu, ổn định. Cao: tự nhiên hơn nhưng dễ "sáng tác" |
| `KB_MIN_SCORE` | Cao: từ chối nhiều hơn (an toàn). Thấp: trả lời được nhiều hơn nhưng dễ lấy nhầm mục |
| `AGENT_PERSONA` | Giọng điệu. Không đưa kiến thức vào persona — kiến thức để trong `knowledge/` |
| Heading trong `faq.md` | Retrieval so khớp heading nặng hơn phần trả lời: viết heading chứa từ khoá người dùng hay nói |

Kiểm tra nhanh một câu: `voice-agent ask "câu hỏi"` → xem điểm của từng mục.

## Thuật ngữ tiếng Anh trong câu tiếng Việt

Whisper hay nghe sai các từ như "WebRTC", "barge-in". Đặt `STT_PROMPT` là một câu chứa các thuật ngữ đó
(số đo trong `ARCHITECTURE.md` mục 4). Model `small` chính xác hơn `base` nhưng chậm hơn trên CPU.

## Giọng đọc

| Tham số | Ghi chú |
| --- | --- |
| `TTS_VOICE` | OpenAI: `marin`, `cedar`, `alloy`, `coral`, `sage`… |
| `TTS_SPEED` | 0.25–1.5; tiếng Việt nghe dễ ở 0.9–1.1 |
| `TTS_INSTRUCTIONS` | Mô tả cách đọc: "giọng miền Nam, vui vẻ", "chậm, rõ ràng cho người lớn tuổi" |

## Ngắt lời (barge-in)

- `ALLOW_INTERRUPTIONS=true`: người dùng nói chen thì bot dừng ngay. Nên dùng tai nghe,
  nếu không bot có thể nghe tiếng loa của chính nó và tự ngắt.
- `false`: mic bị bỏ qua trong lúc bot nói. Ổn định hơn ở môi trường ồn, kém tự nhiên hơn.
- `VAD_CONFIDENCE` cao hơn (0.8) giúp bớt bị tiếng ồn kích hoạt.

## Dùng provider khác

| Muốn | Đặt trong `.env` |
| --- | --- |
| Anthropic làm LLM | `LLM_PROVIDER=anthropic`, `LLM_MODEL=` (để trống), `ANTHROPIC_API_KEY=...` |
| Endpoint tương thích OpenAI chung | `LLM_BASE_URL=...`, `LLM_MODEL=...`, `LLM_API_KEY=<key riêng>` hoặc key provider tương ứng |
| Dùng OpenRouter cho LLM và TTS, Whisper local cho STT | `OPENROUTER_API_KEY=...`, `LLM_BASE_URL=https://openrouter.ai/api/v1`, `LLM_MODEL=openai/gpt-4.1-mini`, `STT_PROVIDER=whisper-local`, `STT_MODEL=base`, `TTS_PROVIDER=openrouter`, `TTS_MODEL=microsoft/mai-voice-2.1-flash`, `TTS_VOICE=vi-VN-Harper:MAI-Voice-2.1-Flash` |
| Dùng OpenRouter cho cả STT, LLM và TTS | đặt `STT_PROVIDER=openrouter`, `STT_MODEL=openai/whisper-large-v3-turbo` cùng cấu hình LLM/TTS ở trên; transcription endpoint cần đủ số dư theo điều kiện hiện tại của OpenRouter |
| Whisper local STT | cần cài extra `pipecat-ai[whisper]`; model được tải về máy lần chạy đầu tiên |
| Deepgram STT | `STT_PROVIDER=deepgram`, `STT_MODEL=nova-3`, `DEEPGRAM_API_KEY=...` |
| Cartesia TTS | `TTS_PROVIDER=cartesia`, `TTS_VOICE=<voice id UUID>`, `CARTESIA_API_KEY=...` |

Lưu ý: endpoint tương thích OpenAI phải hỗ trợ **function calling**, nếu không agent sẽ
không gọi được `search_knowledge`. Kiểm tra từng provider có hỗ trợ tiếng Việt trước khi chọn.

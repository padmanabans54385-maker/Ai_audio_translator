# Model Licenses & Usage Compliance Matrix

Before deploying **DubStudio AI** publicly or commercially, verify the licenses of **both source code and pre-trained model weights/datasets**. An open-source code repository does not automatically grant commercial rights to downloaded weights or datasets.

| Component | Model / Repository | Code License | Weights / Access License | Key Conditions & Restrictions |
| :--- | :--- | :--- | :--- | :--- |
| **Speech Recognition** | [SYSTRAN/faster-whisper](https://github.com/SYSTRAN/faster-whisper) | MIT | Depends on chosen Whisper model (OpenAI Whisper weights: MIT) | Commercial use allowed with attribution/license notice; verify specific CTranslate2 converted model card on Hugging Face. |
| **Speaker Diarization** | [pyannote/speaker-diarization-community-1](https://huggingface.co/pyannote/speaker-diarization-community-1) | MIT (`pyannote.audio`) | `CC-BY-4.0` (gated repo) | Requires Hugging Face account, access token (`HF_TOKEN`), and accepting repository conditions on Hugging Face. Attribution required under CC-BY-4.0. |
| **International Translation** | [google/madlad400-3b-mt](https://huggingface.co/google/madlad400-3b-mt) | Apache 2.0 | Apache 2.0 | 400+ languages in model card; **each source-target pair must be validated** before enabling in production. |
| **Voice Cloning & TTS** | [resemble-ai/chatterbox](https://github.com/resemble-ai/chatterbox) | MIT | MIT (verify downloaded weights & dependencies) | Multilingual variant supports ~21–25 languages (not all MADLAD-400 languages). Requires explicit speaker consent/authorization; block unsupported target languages rather than falling back silently. |
| **Background Separation** | [facebookresearch/demucs](https://github.com/facebookresearch/demucs) | MIT | Verify per-model weights (some pre-trained weights / MUSDB18-derived artifacts carry non-commercial or research restrictions) | Do not assume commercial rights for pre-trained Demucs weights without auditing the specific weight checkpoint license. Demucs can be disabled via `ENABLE_DEMUCS=false`. |

## Explicitly Excluded Models
- **IndicTrans2** and Indian-specific translation models (excluded per project specification).
- **AI4Bharat IndicF5** (excluded per project specification).
- Paid third-party translation/TTS APIs (excluded for core functionality).

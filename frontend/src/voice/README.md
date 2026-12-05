# src/voice/ — voice input and read-aloud

Filled by the voice module:

- `recorder.js` — MediaRecorder → `api.speech(blob)` (`POST /api/speech`, Whisper on the backend).
  While the backend answers `501 speech_not_ready` (or on any error) fall back to the text box.
- `speak.js` — read steps aloud with the browser's `speechSynthesis`, choosing a voice for zh / en / ms
  (`zh-CN`, `en-US`/`en-GB`, `ms-MY`); silently skip when no voice is installed.

"""Speech-to-text. MOCK: returns a fixed transcript; audio bytes stay in memory and are discarded."""


def transcribe(campus, audio_bytes, mimetype=None):
    # campus.branding["languages"] will constrain language detection in the real step.
    return {"text": "我想去厕所", "language": "zh"}

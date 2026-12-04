"""Google Cloud Speech-to-Text (ur-PK) and Text-to-Speech helpers + MP3 cache."""

import uuid
from collections import OrderedDict
from google.cloud import speech, texttospeech

_AUDIO_CACHE: OrderedDict[str, bytes] = OrderedDict()
_MAX_CACHE_ITEMS = 200


def store_audio(audio_bytes: bytes) -> str:
    audio_id = uuid.uuid4().hex
    _AUDIO_CACHE[audio_id] = audio_bytes
    while len(_AUDIO_CACHE) > _MAX_CACHE_ITEMS:
        _AUDIO_CACHE.popitem(last=False)
    return audio_id


def get_audio(audio_id: str) -> bytes | None:
    return _AUDIO_CACHE.get(audio_id)


def synthesize_urdu(text: str) -> bytes:
    """Synthesize Urdu text to MP3 bytes using Google Cloud Text-to-Speech."""
    client = texttospeech.TextToSpeechClient()
    synthesis_input = texttospeech.SynthesisInput(text=text)
    # Try ur-PK first, fall back to ur-IN if unavailable in the region
    for lang_code in ("ur-PK", "ur-IN"):
        try:
            voice = texttospeech.VoiceSelectionParams(
                language_code=lang_code,
                ssml_gender=texttospeech.SsmlVoiceGender.FEMALE,
            )
            audio_config = texttospeech.AudioConfig(
                audio_encoding=texttospeech.AudioEncoding.MP3,
                speaking_rate=1.0,
            )
            response = client.synthesize_speech(
                input=synthesis_input, voice=voice, audio_config=audio_config
            )
            return response.audio_content
        except Exception:
            if lang_code == "ur-IN":
                raise
    return b""


def transcribe_urdu_wav(wav_bytes: bytes) -> str:
    """Transcribe Twilio 8kHz WAV audio to Urdu text using Google Cloud Speech-to-Text."""
    if not wav_bytes:
        return ""
    client = speech.SpeechClient()
    audio = speech.RecognitionAudio(content=wav_bytes)
    config = speech.RecognitionConfig(
        encoding=speech.RecognitionConfig.AudioEncoding.LINEAR16,
        sample_rate_hertz=8000,
        language_code="ur-PK",
        alternative_language_codes=["en-PK"],
        enable_automatic_punctuation=True,
    )
    response = client.recognize(config=config, audio=audio)
    parts = [
        result.alternatives[0].transcript.strip()
        for result in response.results
        if result.alternatives
    ]
    return " ".join(parts).strip()


def transcribe_urdu_browser(audio_bytes: bytes, content_type: str = "") -> str:
    """Transcribe browser MediaRecorder audio (webm/opus or mp4/aac) to Urdu text."""
    if not audio_bytes:
        return ""
    client = speech.SpeechClient()
    audio = speech.RecognitionAudio(content=audio_bytes)
    ct = (content_type or "").lower()
    if "webm" in ct or "opus" in ct:
        encoding = speech.RecognitionConfig.AudioEncoding.WEBM_OPUS
        sample_rate = 48000
    elif "ogg" in ct:
        encoding = speech.RecognitionConfig.AudioEncoding.OGG_OPUS
        sample_rate = 48000
    else:
        encoding = speech.RecognitionConfig.AudioEncoding.ENCODING_UNSPECIFIED
        sample_rate = None

    kwargs: dict = {
        "encoding": encoding,
        "language_code": "ur-PK",
        "alternative_language_codes": ["en-PK"],
        "enable_automatic_punctuation": True,
    }
    if sample_rate:
        kwargs["sample_rate_hertz"] = sample_rate

    config = speech.RecognitionConfig(**kwargs)
    response = client.recognize(config=config, audio=audio)
    parts = [
        result.alternatives[0].transcript.strip()
        for result in response.results
        if result.alternatives
    ]
    return " ".join(parts).strip()

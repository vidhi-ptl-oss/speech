"""Audio upload validation, ownership, streaming, and invalid file tests."""
from __future__ import annotations

from app.utils.audio_io import make_sine_wav_bytes


def test_upload_valid_wav_and_cross_user_isolation(client, user_headers, other_user_headers):
    wav = make_sine_wav_bytes(freq=220.0, duration=1.5)
    up = client.post(
        "/api/audio/upload",
        files={"file": ("sample.wav", wav, "audio/wav")},
        headers=user_headers,
    )
    assert up.status_code == 201, up.text
    audio = up.json()
    assert audio["format"] == "wav"
    assert audio["duration"] > 1.0
    assert audio["quality_score"] is not None

    # Owner can fetch & stream
    meta = client.get(f"/api/audio/{audio['id']}", headers=user_headers)
    assert meta.status_code == 200
    stream = client.get(f"/api/audio/{audio['id']}/stream", headers=user_headers)
    assert stream.status_code == 200
    assert len(stream.content) == len(wav)

    # Another user is denied
    assert client.get(f"/api/audio/{audio['id']}", headers=other_user_headers).status_code == 403
    assert client.get(f"/api/audio/{audio['id']}/stream", headers=other_user_headers).status_code == 403


def test_reject_invalid_empty_and_spoofed_audio(client, user_headers):
    # Empty file
    empty = client.post(
        "/api/audio/upload",
        files={"file": ("empty.wav", b"", "audio/wav")},
        headers=user_headers,
    )
    assert empty.status_code == 400

    # Unsupported extension
    txt = client.post(
        "/api/audio/upload",
        files={"file": ("malware.exe", b"MZ1234567890123456", "application/octet-stream")},
        headers=user_headers,
    )
    assert txt.status_code == 400

    # Spoofed WAV magic bytes
    spoof = client.post(
        "/api/audio/upload",
        files={"file": ("fake.wav", b"NOT_A_REAL_WAV_FILE_HEADER_123456", "audio/wav")},
        headers=user_headers,
    )
    assert spoof.status_code == 400

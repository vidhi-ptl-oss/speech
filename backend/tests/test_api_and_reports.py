"""End-to-end API integration tests for transcription, emotions, dashboard, history, CSV & PDF reports."""
from __future__ import annotations

from app.utils.audio_io import make_sine_wav_bytes


def test_full_analysis_history_analytics_and_reports(client, user_headers):
    # 1. Upload silent/tone audio (Whisper handles cleanly without long CPU wait)
    wav = make_sine_wav_bytes(freq=440.0, duration=1.2, amplitude=0.0)
    up = client.post(
        "/api/audio/upload",
        files={"file": ("session_test.wav", wav, "audio/wav")},
        headers=user_headers,
    )
    assert up.status_code == 201
    audio_id = up.json()["id"]

    # 2. Transcribe
    tx_res = client.post("/api/transcription/analyze", json={"audio_id": audio_id}, headers=user_headers)
    assert tx_res.status_code == 201, tx_res.text
    tx_id = tx_res.json()["id"]

    # 3. Edit transcript so real emotion transformer runs on meaningful speech text
    upd = client.put(
        f"/api/transcription/{tx_id}",
        json={"transcript": "I am scared and worried about what might happen tomorrow!"},
        headers=user_headers,
    )
    assert upd.status_code == 200
    assert upd.json()["is_edited"] is True

    # 4. Run audio emotion (explicit model_not_configured + real acoustic features)
    aud_emo = client.post(
        "/api/emotion/audio",
        json={"audio_id": audio_id, "transcription_id": tx_id},
        headers=user_headers,
    )
    assert aud_emo.status_code == 200
    assert aud_emo.json()["status"] == "model_not_configured"
    assert "mfcc" in aud_emo.json()["acoustic_features"]

    # 5. Run hybrid emotion (combines missing audio + real text transformer -> honest partial fallback)
    hyb = client.post(
        "/api/emotion/hybrid",
        json={"audio_id": audio_id, "transcription_id": tx_id},
        headers=user_headers,
    )
    assert hyb.status_code == 200, hyb.text
    hyb_data = hyb.json()
    assert hyb_data["status"] == "partial"
    assert hyb_data["hybrid_emotion"] == "Fear"
    assert hyb_data["fusion_method"] == "text_only_fallback"

    # 6. Dashboard analytics reflects the stored record
    dash = client.get("/api/analytics/dashboard?days=30", headers=user_headers)
    assert dash.status_code == 200
    assert dash.json()["total_analyzed_sessions"] >= 1
    assert dash.json()["most_detected_emotion"] is not None

    # 7. History search & detail
    hist = client.get("/api/history?search=scared", headers=user_headers)
    assert hist.status_code == 200
    assert hist.json()["total"] >= 1

    detail = client.get(f"/api/history/{tx_id}", headers=user_headers)
    assert detail.status_code == 200
    assert detail.json()["hybrid_emotion"] == "Fear"

    # 8. CSV & PDF reports export real data
    csv_res = client.get("/api/reports/csv", headers=user_headers)
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert "Fear" in csv_res.text

    pdf_res = client.get("/api/reports/pdf", headers=user_headers)
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content.startswith(b"%PDF")

    # 9. Delete record cascades cleanly
    del_res = client.delete(f"/api/history/{tx_id}", headers=user_headers)
    assert del_res.status_code == 200
    assert client.get(f"/api/history/{tx_id}", headers=user_headers).status_code == 404

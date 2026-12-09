"""End-to-end API integration tests using FastAPI TestClient."""

from io import BytesIO
from unittest.mock import MagicMock, patch
import uuid
import wave

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app, init_db_and_seed
from app.models.domain import Recording, Speaker, TranscriptSegment, User
from app.schemas.analysis import GeminiStructuredAnalysis
from app.services.email_service import send_gmail_otp
from app.services.pipeline import persist_analysis_and_draft_report


def _make_wav_bytes(duration_s: float = 1.0) -> bytes:
    buf = BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(b"\x00\x00" * int(16000 * duration_s))
    return buf.getvalue()


def test_full_workflow_auth_gmail_otp_transcript_search_report_pdf():
    init_db_and_seed()
    test_gmail = f"vb.test.{uuid.uuid4().hex[:8]}@gmail.com"
    created_ids = []

    with TestClient(app) as client:
        # 1. Register a real user with a Gmail ID
        reg_res = client.post(
            "/api/auth/register",
            json={
                "email": test_gmail,
                "full_name": "Jordan Test",
                "password": "InitialPass!2026",
                "department": "Operations",
            },
        )
        assert reg_res.status_code == 201
        token = reg_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 2. Forgot password rejects non-Gmail addresses
        bad_gmail_res = client.post(
            "/api/auth/forgot-password/request-otp",
            json={"email": "user@company.com"},
        )
        assert bad_gmail_res.status_code == 422

        # 3. Request Gmail OTP (dev preview when SMTP credentials are absent)
        otp_req = client.post(
            "/api/auth/forgot-password/request-otp",
            json={"email": test_gmail},
        )
        assert otp_req.status_code == 200
        otp_data = otp_req.json()
        assert otp_data["delivery_mode"] == "development_preview"
        otp_code = otp_data["dev_otp"]
        assert len(otp_code) == 6

        # Wrong OTP fails
        wrong_otp = "000000" if otp_code != "000000" else "999999"
        bad_verify = client.post(
            "/api/auth/forgot-password/verify-otp",
            json={"email": test_gmail, "otp": wrong_otp},
        )
        assert bad_verify.status_code == 400

        # Valid OTP passes
        good_verify = client.post(
            "/api/auth/forgot-password/verify-otp",
            json={"email": test_gmail, "otp": otp_code},
        )
        assert good_verify.status_code == 200
        assert good_verify.json()["valid"] is True

        # Reset password with OTP
        reset_res = client.post(
            "/api/auth/forgot-password/reset",
            json={
                "email": test_gmail,
                "otp": otp_code,
                "new_password": "UpdatedPass!2026",
            },
        )
        assert reset_res.status_code == 200

        # Reusing consumed OTP fails
        reuse_res = client.post(
            "/api/auth/forgot-password/verify-otp",
            json={"email": test_gmail, "otp": otp_code},
        )
        assert reuse_res.status_code == 400

        # Login with new password succeeds
        login_res = client.post(
            "/api/auth/login",
            json={"email": test_gmail, "password": "UpdatedPass!2026"},
        )
        assert login_res.status_code == 200
        token = login_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 4. Upload validation rejects invalid file and accepts valid WAV without asking user for a mode
        bad_up = client.post(
            "/api/recordings/upload",
            headers=headers,
            data={"title": "Bad File"},
            files={"file": ("malware.txt", b"hello world", "text/plain")},
        )
        assert bad_up.status_code == 400

        police_up = client.post(
            "/api/recordings/upload",
            headers=headers,
            data={"title": "Test Recording Alpha"},
            files={"file": ("alpha_clip.wav", _make_wav_bytes(2.0), "audio/wav")},
        )
        assert police_up.status_code == 201
        assert police_up.json()["workspace_mode"] == "unified"
        police_id = police_up.json()["id"]
        created_ids.append(police_id)

        meeting_up = client.post(
            "/api/recordings/upload",
            headers=headers,
            data={"title": "Test Recording Beta"},
            files={"file": ("beta_clip.wav", _make_wav_bytes(2.0), "audio/wav")},
        )
        assert meeting_up.status_code == 201
        assert meeting_up.json()["workspace_mode"] == "unified"
        meeting_id = meeting_up.json()["id"]
        created_ids.append(meeting_id)

        # 5. Populate structured segments & analysis for both uploaded recordings to test workspace flow
        db = SessionLocal()
        try:
            p_rec = db.query(Recording).filter(Recording.id == police_id).one()
            p_spk = Speaker(recording_id=p_rec.id, default_label="Speaker 1")
            db.add(p_spk)
            db.flush()
            p_seg1 = TranscriptSegment(
                recording_id=p_rec.id,
                speaker_id=p_spk.id,
                segment_index=0,
                start_seconds=0.0,
                end_seconds=1.0,
                text="Saw a blue utility van near gate north at 10:15 PM.",
                original_text="Saw a blue utility van near gate north at 10:15 PM.",
                chunk_index=0,
            )
            p_seg2 = TranscriptSegment(
                recording_id=p_rec.id,
                speaker_id=p_spk.id,
                segment_index=1,
                start_seconds=1.0,
                end_seconds=2.0,
                text="Did not see any blue van near loading bay three.",
                original_text="Did not see any blue van near loading bay three.",
                chunk_index=0,
            )
            db.add_all([p_seg1, p_seg2])
            db.flush()

            p_struct = GeminiStructuredAnalysis.model_validate(
                {
                    "executive_summary": "Witness statement regarding perimeter observation.",
                    "source_claims": [
                        {
                            "claim": "Reported blue utility van at 10:15 PM.",
                            "speaker_label": "Speaker 1",
                            "segment_index": 0,
                            "start_seconds": 0.0,
                        }
                    ],
                    "ai_interpretations": [
                        {
                            "interpretation": "Different lot locations may explain sighting difference.",
                            "basis_segment_indices": [0, 1],
                            "uncertainty_note": "Verify camera angles.",
                        }
                    ],
                    "inconsistencies": [
                        {
                            "title": "Vehicle Sighting Difference",
                            "why_may_differ": "Van mentioned at gate vs not seen at bay.",
                            "alternative_explanations": ["Vehicle departed", "Different zones"],
                            "passage_a": {
                                "segment_index": 0,
                                "speaker_label": "Speaker 1",
                                "quote_text": "Saw a blue utility van near gate north at 10:15 PM.",
                                "start_seconds": 0.0,
                                "end_seconds": 1.0,
                            },
                            "passage_b": {
                                "segment_index": 1,
                                "speaker_label": "Speaker 1",
                                "quote_text": "Did not see any blue van near loading bay three.",
                                "start_seconds": 1.0,
                                "end_seconds": 2.0,
                            },
                        }
                    ],
                }
            )
            persist_analysis_and_draft_report(db, p_rec, p_struct, [p_seg1, p_seg2], "gemini-3.5-flash-lite")

            m_rec = db.query(Recording).filter(Recording.id == meeting_id).one()
            m_spk = Speaker(recording_id=m_rec.id, default_label="Speaker 1")
            db.add(m_spk)
            db.flush()
            m_seg = TranscriptSegment(
                recording_id=m_rec.id,
                speaker_id=m_spk.id,
                segment_index=0,
                start_seconds=0.0,
                end_seconds=2.0,
                text="We need to standardize the audit export format.",
                original_text="We need to standardize the audit export format.",
                chunk_index=0,
            )
            db.add(m_seg)
            db.flush()
            m_struct = GeminiStructuredAnalysis.model_validate(
                {
                    "executive_summary": "Operations review summary.",
                    "action_items": [
                        {
                            "description": "Standardize audit export format",
                            "responsible_party": "Not explicitly stated",
                            "deadline": "Not explicitly stated",
                            "segment_index": 0,
                            "start_seconds": 0.0,
                        }
                    ],
                }
            )
            persist_analysis_and_draft_report(db, m_rec, m_struct, [m_seg], "gemini-3.5-flash-lite")
            p_rec.status = "completed"
            m_rec.status = "completed"
            db.commit()
        finally:
            db.close()

        # 6. Stream audio with Range header
        audio_res = client.get(
            f"/api/recordings/{police_id}/audio",
            headers={**headers, "Range": "bytes=0-1023"},
        )
        assert audio_res.status_code == 206
        assert len(audio_res.content) == 1024

        # 7. Edit speaker label & transcript segment
        detail = client.get(f"/api/recordings/{police_id}", headers=headers).json()
        spk_id = detail["speakers"][0]["id"]
        seg_id = detail["segments"][0]["id"]

        spk_upd = client.patch(
            f"/api/recordings/{police_id}/speakers/{spk_id}",
            headers=headers,
            json={"custom_label": "Lead Interviewer (Verified)"},
        )
        assert spk_upd.status_code == 200
        assert spk_upd.json()["display_label"] == "Lead Interviewer (Verified)"

        seg_upd = client.patch(
            f"/api/recordings/{police_id}/segments/{seg_id}",
            headers=headers,
            json={"text": detail["segments"][0]["text"] + " Verified."},
        )
        assert seg_upd.status_code == 200
        assert seg_upd.json()["is_edited"] is True

        # 8. Verify analysis + action items + search + report versioning + PDF
        p_analysis = client.get(f"/api/recordings/{police_id}/analysis", headers=headers).json()
        inconsistencies = [f for f in p_analysis["findings"] if f["finding_type"] == "inconsistency"]
        assert len(inconsistencies) == 1

        m_analysis = client.get(f"/api/recordings/{meeting_id}/analysis", headers=headers).json()
        assert m_analysis["action_items"][0]["deadline"] == "Not explicitly stated"

        search_res = client.post(
            "/api/search",
            headers=headers,
            json={"query": "blue utility van", "recording_id": police_id, "use_ai": False},
        )
        assert search_res.status_code == 200
        assert len(search_res.json()["hits"]) >= 1

        reports = client.get(f"/api/recordings/{police_id}/reports", headers=headers).json()
        rep_id = reports[0]["id"]
        upd_rep = client.patch(
            f"/api/reports/{rep_id}",
            headers=headers,
            json={
                "reviewer_notes": "Checked timestamps against audio.",
                "human_review_status": "in_review",
                "create_new_version": True,
            },
        )
        assert upd_rep.status_code == 200
        new_rep_id = upd_rep.json()["id"]
        assert upd_rep.json()["version"] == reports[0]["version"] + 1

        pdf_res = client.get(f"/api/reports/{new_rep_id}/pdf", headers=headers)
        assert pdf_res.status_code == 200
        assert pdf_res.headers["content-type"] == "application/pdf"
        assert pdf_res.content.startswith(b"%PDF-")

        # Verify single-URL SPA serving & API 404 isolation
        spa_res = client.get("/")
        assert spa_res.status_code == 200
        assert "VOICEBRIDGE" in spa_res.text

        missing_api = client.get("/api/nonexistent-endpoint")
        assert missing_api.status_code == 404

        # Clean up uploaded recordings & temporary test user
        for rid in created_ids:
            del_res = client.delete(f"/api/recordings/{rid}?permanent=true", headers=headers)
            assert del_res.status_code == 200

    db_cleanup = SessionLocal()
    try:
        u = db_cleanup.query(User).filter(User.email == test_gmail).first()
        if u:
            db_cleanup.delete(u)
            db_cleanup.commit()
    finally:
        db_cleanup.close()


def test_send_gmail_otp_smtp_delivery_when_configured():
    mock_smtp = MagicMock()
    mock_server = mock_smtp.return_value.__enter__.return_value

    with patch("app.services.email_service.get_settings") as mock_get_settings, patch(
        "app.services.email_service.smtplib.SMTP", mock_smtp
    ):
        mock_get_settings.return_value = MagicMock(
            is_smtp_configured=True,
            SMTP_HOST="smtp.gmail.com",
            SMTP_PORT=587,
            SMTP_USER="sender@gmail.com",
            SMTP_PASSWORD="app-password-1234",
            SMTP_FROM_EMAIL="",
            OTP_EXPIRE_MINUTES=10,
        )
        mode = send_gmail_otp("recipient@gmail.com", "123456", "Alex")

    assert mode == "smtp_gmail"
    mock_server.starttls.assert_called_once()
    mock_server.login.assert_called_once_with("sender@gmail.com", "app-password-1234")
    mock_server.send_message.assert_called_once()

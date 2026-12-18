"""NVIDIA Nemotron 3 Ultra integration, error handling, and file upload tests."""

import io
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import openai
import pytest
from docx import Document as DocxDocument
from PIL import Image
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app.core.config import Settings
from app.services.llm_service import (
    LLMAuthError,
    LLMNotConfiguredError,
    LLMRateLimitError,
    LLMTimeoutError,
    NemotronLLMService,
)
from tests.conftest import auth_headers, register_user


def _parse_sse(raw_text: str):
    events = []
    for block in raw_text.strip().split("\n\n"):
        if not block.strip():
            continue
        event_name = "message"
        data_line = "{}"
        for line in block.splitlines():
            if line.startswith("event:"):
                event_name = line[6:].strip()
            elif line.startswith("data:"):
                data_line = line[5:].strip()
        events.append((event_name, json.loads(data_line)))
    return events


def test_nemotron_streaming_success_and_error_modes(test_env):
    client = test_env["client"]
    fake_llm = test_env["fake_llm"]
    reg = register_user(client, email="ai@example.com")
    headers = auth_headers(reg["access_token"])

    # Successful streaming + reasoning
    fake_llm.reasoning_chunks = ["Step 1: analyze. "]
    fake_llm.reply_chunks = ["Nemotron ", "response."]
    ok_res = client.post(
        "/api/chat/stream",
        json={"content": "Explain streaming.", "enable_thinking": True},
        headers=headers,
    )
    assert ok_res.status_code == 200
    events = _parse_sse(ok_res.text)
    names = [name for name, _ in events]
    assert "status" in names
    assert "context" in names
    assert "reasoning" in names
    assert "delta" in names
    assert "done" in names
    done_payload = dict(events)["done"]
    assert done_payload["assistant_message"]["content"] == "Nemotron response."
    assert done_payload["assistant_message"]["status"] == "completed"
    assert done_payload["assistant_message"]["total_tokens"] == 65

    conv_id = done_payload["conversation_id"]

    # Test API failure modes without fabricating AI responses
    for mode, expected_code in [
        ("missing_key", "missing_api_key"),
        ("invalid_key", "invalid_api_key"),
        ("timeout", "timeout"),
        ("rate_limit", "rate_limit"),
        ("partial_error", "timeout"),
    ]:
        fake_llm.mode = mode
        err_res = client.post(
            "/api/chat/stream",
            json={"conversation_id": conv_id, "content": f"Prompt for {mode}"},
            headers=headers,
        )
        assert err_res.status_code == 200
        err_events = dict(_parse_sse(err_res.text))
        assert "error" in err_events
        assert err_events["error"]["code"] == expected_code
        assert err_events["error"]["assistant_message"]["status"] == "error"

    fake_llm.mode = "ok"


@pytest.mark.asyncio
async def test_nemotron_service_real_client_config_and_error_mapping():
    """Verify NemotronLLMService uses exact NVIDIA NIM endpoint/model and maps OpenAI errors."""
    cfg = Settings(
        NVIDIA_API_KEY="nvapi-unit-test",
        NVIDIA_BASE_URL="https://integrate.api.nvidia.com/v1",
        NVIDIA_MODEL="nvidia/nemotron-3-ultra-550b-a55b",
    )
    svc = NemotronLLMService(settings=cfg)

    mock_response = SimpleNamespace(
        model="nvidia/nemotron-3-ultra-550b-a55b",
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content="Verified Nemotron output", reasoning_content=None),
                finish_reason="stop",
            )
        ],
        usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5, total_tokens=15),
    )

    with patch("app.services.llm_service.AsyncOpenAI") as mock_openai_cls:
        mock_client = MagicMock()
        mock_client.chat.completions.create = AsyncMock(return_value=mock_response)
        mock_openai_cls.return_value = mock_client

        result = await svc.chat_completion([{"role": "user", "content": "hi"}])
        assert result.content == "Verified Nemotron output"
        assert result.total_tokens == 15
        mock_openai_cls.assert_called_once()
        call_kwargs = mock_openai_cls.call_args.kwargs
        assert call_kwargs["base_url"] == "https://integrate.api.nvidia.com/v1"
        assert call_kwargs["api_key"] == "nvapi-unit-test"

        # Invalid API key mapping
        req = httpx.Request("POST", "https://integrate.api.nvidia.com/v1/chat/completions")
        resp_401 = httpx.Response(401, request=req)
        mock_client.chat.completions.create = AsyncMock(
            side_effect=openai.AuthenticationError("bad key", response=resp_401, body=None)
        )
        with pytest.raises(LLMAuthError):
            await svc.chat_completion([{"role": "user", "content": "hi"}])

        # Rate limit mapping
        resp_429 = httpx.Response(429, request=req)
        mock_client.chat.completions.create = AsyncMock(
            side_effect=openai.RateLimitError("rate limited", response=resp_429, body=None)
        )
        with pytest.raises(LLMRateLimitError):
            await svc.chat_completion([{"role": "user", "content": "hi"}])

        # Timeout mapping
        mock_client.chat.completions.create = AsyncMock(
            side_effect=openai.APITimeoutError(request=req)
        )
        with pytest.raises(LLMTimeoutError):
            await svc.chat_completion([{"role": "user", "content": "hi"}])

    # Missing key check
    svc_empty = NemotronLLMService(settings=Settings(NVIDIA_API_KEY=""))
    with pytest.raises(LLMNotConfiguredError):
        await svc_empty.chat_completion([{"role": "user", "content": "hi"}])

    # OpenRouter reasoning field mapping check
    or_cfg = Settings(
        NVIDIA_API_KEY="sk-or-v1-unit-test",
        NVIDIA_BASE_URL="https://openrouter.ai/api/v1",
        NVIDIA_MODEL="nvidia/nemotron-3-ultra-550b-a55b:free",
    )
    or_svc = NemotronLLMService(settings=or_cfg)
    or_response = SimpleNamespace(
        model="nvidia/nemotron-3-ultra-550b-a55b:free",
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content="OpenRouter answer", reasoning="Trace step"),
                finish_reason="stop",
            )
        ],
        usage=SimpleNamespace(prompt_tokens=8, completion_tokens=4, total_tokens=12),
    )
    with patch("app.services.llm_service.AsyncOpenAI") as mock_or_cls:
        mock_or_client = MagicMock()
        mock_or_client.chat.completions.create = AsyncMock(return_value=or_response)
        mock_or_cls.return_value = mock_or_client

        or_res = await or_svc.chat_completion(
            [{"role": "user", "content": "hi"}], enable_thinking=True
        )
        assert or_res.content == "OpenRouter answer"
        assert or_res.reasoning_content == "Trace step"
        sent_extra = mock_or_client.chat.completions.create.call_args.kwargs["extra_body"]
        assert sent_extra == {"reasoning": {"enabled": True}}


def test_file_upload_extraction_context_injection_and_security(test_env):
    client = test_env["client"]
    fake_llm = test_env["fake_llm"]
    alice = register_user(client, email="files_alice@example.com")
    bob = register_user(client, email="files_bob@example.com")
    alice_h = auth_headers(alice["access_token"])
    bob_h = auth_headers(bob["access_token"])

    # 1. TXT upload + chunking
    txt_res = client.post(
        "/api/files/upload",
        files={"file": ("notes.txt", b"Nagomi deployment checklist item_42.", "text/plain")},
        headers=alice_h,
    )
    assert txt_res.status_code == 201
    txt_file = txt_res.json()
    assert txt_file["chunk_count"] >= 1
    assert "item_42" in txt_file["extracted_preview"]

    # 2. DOCX upload
    docx_buf = io.BytesIO()
    doc = DocxDocument()
    doc.add_paragraph("DOCX architecture specification for Nemotron.")
    doc.save(docx_buf)
    docx_res = client.post(
        "/api/files/upload",
        files={
            "file": (
                "spec.docx",
                docx_buf.getvalue(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        headers=alice_h,
    )
    assert docx_res.status_code == 201
    assert "DOCX architecture specification" in docx_res.json()["extracted_preview"]

    # 3. Real PDF upload + text extraction
    writer = PdfWriter()
    page = writer.add_blank_page(width=300, height=300)
    font_dict = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    font_ref = writer._add_object(font_dict)
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})}
    )
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 20 200 Td (Nagomi PDF extraction verified) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(stream)
    pdf_buf = io.BytesIO()
    writer.write(pdf_buf)
    pdf_res = client.post(
        "/api/files/upload",
        files={"file": ("report.pdf", pdf_buf.getvalue(), "application/pdf")},
        headers=alice_h,
    )
    assert pdf_res.status_code == 201
    assert "Nagomi PDF extraction verified" in (pdf_res.json()["extracted_preview"] or "")

    # 4. PNG image upload
    img_buf = io.BytesIO()
    Image.new("RGB", (24, 24), color=(114, 47, 55)).save(img_buf, format="PNG")
    png_res = client.post(
        "/api/files/upload",
        files={"file": ("diagram.png", img_buf.getvalue(), "image/png")},
        headers=alice_h,
    )
    assert png_res.status_code == 201
    assert png_res.json()["extraction_status"] == "image_only"

    # 4. Invalid extension / fake PDF rejected
    bad_ext = client.post(
        "/api/files/upload",
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
        headers=alice_h,
    )
    assert bad_ext.status_code == 400

    bad_pdf = client.post(
        "/api/files/upload",
        files={"file": ("fake.pdf", b"not-a-pdf", "application/pdf")},
        headers=alice_h,
    )
    assert bad_pdf.status_code == 400

    # 5. User isolation on files
    assert client.get(f"/api/files/{txt_file['id']}", headers=bob_h).status_code == 404
    assert client.delete(f"/api/files/{txt_file['id']}", headers=bob_h).status_code == 404

    # 6. Attached document content is injected inside <untrusted_document> boundary in LLM context
    fake_llm.captured_calls.clear()
    chat_res = client.post(
        "/api/chat/stream",
        json={
            "content": "What is item_42 in my notes?",
            "attachment_ids": [txt_file["id"]],
        },
        headers=alice_h,
    )
    assert chat_res.status_code == 200
    assert len(fake_llm.captured_calls) == 1
    last_user_prompt = fake_llm.captured_calls[0][-1]["content"]
    assert "<untrusted_document" in last_user_prompt
    assert "item_42" in last_user_prompt

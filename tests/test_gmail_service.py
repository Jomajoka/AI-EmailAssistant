import pytest

from app.services.gmail_service import get_body, get_email
from tests.fake_gmail import FakeGmailService, message, multipart, text_part

# ---------- get_body ----------


def test_top_level_plain_text():
    assert get_body(text_part("text/plain", "Hello there")) == "Hello there"


def test_plain_inside_alternative():
    payload = multipart(
        "multipart/alternative",
        text_part("text/plain", "plain version"),
        text_part("text/html", "<p>html version</p>"),
    )
    assert get_body(payload) == "plain version"


def test_nested_mixed_alternative_with_attachment():
    # Typical email with an attachment: mixed -> (alternative -> plain/html), pdf
    payload = multipart(
        "multipart/mixed",
        multipart(
            "multipart/alternative",
            text_part("text/plain", "See the attached invoice."),
            text_part("text/html", "<p>See the attached invoice.</p>"),
        ),
        {"mimeType": "application/pdf", "filename": "invoice.pdf", "headers": [],
         "body": {"attachmentId": "abc", "size": 1234}},
    )
    assert get_body(payload) == "See the attached invoice."


def test_html_only_is_converted_to_text():
    html = (
        "<html><head><style>p {color: red}</style><script>alert(1)</script></head>"
        "<body><p>Meeting moved to <b>Friday</b>.</p><p>Thanks,<br>Ana</p></body></html>"
    )
    body = get_body(multipart("multipart/alternative", text_part("text/html", html)))
    assert body == "Meeting moved to Friday.\nThanks,\nAna"


def test_html_entities_are_unescaped():
    assert get_body(text_part("text/html", "<p>Fish &amp; chips &lt;3</p>")) == "Fish & chips <3"


def test_latin1_charset():
    assert get_body(text_part("text/plain", "Café à Genève", charset="iso-8859-1")) == "Café à Genève"


def test_undecodable_bytes_do_not_raise():
    part = text_part("text/plain", "x")
    part["body"]["data"] = "_-8="  # 0xff 0xef: invalid UTF-8
    part["headers"] = []
    assert isinstance(get_body(part), str)


def test_unknown_charset_falls_back_to_utf8():
    assert get_body(text_part("text/plain", "hello", charset="utf-8")) == "hello"
    part = text_part("text/plain", "hello")
    part["headers"] = [{"name": "Content-Type", "value": "text/plain; charset=x-made-up"}]
    assert get_body(part) == "hello"


def test_text_attachment_is_not_used_as_body():
    payload = multipart(
        "multipart/mixed",
        text_part("text/html", "<p>Real body</p>"),
        text_part("text/plain", "attachment contents", filename="notes.txt"),
    )
    assert get_body(payload) == "Real body"


def test_no_text_parts_returns_empty_string():
    payload = multipart(
        "multipart/mixed",
        {"mimeType": "image/png", "filename": "a.png", "headers": [], "body": {"attachmentId": "x"}},
    )
    assert get_body(payload) == ""


# ---------- received_at ----------


def _fetch_one(msg):
    return get_email(FakeGmailService([msg]), msg["id"])


def test_received_at_uses_internal_date():
    # 1765789200000 ms = 2025-12-15 09:00:00 UTC
    msg = message("1", text_part("text/plain", "hi"),
                  headers=[{"name": "Date", "value": "Mon, 1 Jan 2001 00:00:00 +0000"}])
    assert _fetch_one(msg)["received_at"] == "2025-12-15 09:00:00"


def test_missing_date_header_does_not_crash():
    msg = message("1", text_part("text/plain", "hi"), headers=[])
    assert _fetch_one(msg)["received_at"] == "2025-12-15 09:00:00"


def test_date_header_is_fallback_without_internal_date():
    msg = message("1", text_part("text/plain", "hi"), internal_date=None,
                  headers=[{"name": "Date", "value": "Mon, 15 Dec 2025 10:00:00 +0100"}])
    assert _fetch_one(msg)["received_at"] == "2025-12-15 09:00:00"


@pytest.mark.parametrize("headers", [[], [{"name": "Date", "value": "not a date"}]])
def test_no_usable_date_at_all_still_returns_a_timestamp(headers):
    msg = message("1", text_part("text/plain", "hi"), internal_date=None, headers=headers)
    assert len(_fetch_one(msg)["received_at"]) == 19


def test_html_entities_are_decoded_only_once():
    # "&amp;lt;" in the HTML is the literal text "&lt;", not "<".
    assert get_body(text_part("text/html", "<p>Use &amp;lt;br&amp;gt;</p>")) == "Use &lt;br&gt;"


# ---------- attachments and labels ----------


def test_plain_multipart_without_attachment_is_not_flagged():
    payload = multipart("multipart/alternative", text_part("text/plain", "hi"), text_part("text/html", "<p>hi</p>"))
    email = get_email(FakeGmailService([message("1", payload)]), "1")
    assert email["has_attachment"] is False


def test_nested_attachment_is_flagged():
    payload = multipart(
        "multipart/mixed",
        multipart("multipart/alternative", text_part("text/plain", "hi")),
        {"mimeType": "application/pdf", "filename": "a.pdf", "headers": [], "body": {"attachmentId": "x"}},
    )
    assert get_email(FakeGmailService([message("1", payload)]), "1")["has_attachment"] is True


def test_labels_are_stored_as_json():
    import json

    email = get_email(FakeGmailService([message("1", text_part("text/plain", "hi"))]), "1")
    assert json.loads(email["labels"]) == ["INBOX"]

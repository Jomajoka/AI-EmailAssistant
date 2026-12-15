import base64
import json
import re
from datetime import datetime, timezone
from email.message import Message
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser


class _HTMLToText(HTMLParser):
    _SKIP = {"script", "style", "head", "title"}
    _BLOCK = {"br", "p", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "table", "blockquote"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.chunks = []
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in self._SKIP:
            self._skip_depth += 1
        elif tag in self._BLOCK:
            self.chunks.append("\n")

    def handle_endtag(self, tag):
        if tag in self._SKIP:
            self._skip_depth = max(0, self._skip_depth - 1)
        elif tag in self._BLOCK:
            self.chunks.append("\n")

    def handle_data(self, data):
        if not self._skip_depth:
            self.chunks.append(data)


def html_to_text(html):
    parser = _HTMLToText()
    parser.feed(html)
    parser.close()
    text = "".join(parser.chunks)  # convert_charrefs already decoded entities
    lines = (re.sub(r"[ \t\r\f\v]+", " ", line).strip() for line in text.split("\n"))
    return "\n".join(line for line in lines if line)


def _part_charset(part):
    msg = Message()
    for header in part.get("headers", []):
        if header.get("name", "").lower() == "content-type":
            msg["Content-Type"] = header.get("value", "")
    return msg.get_content_charset() or "utf-8"


def _decode_part(part):
    data = part.get("body", {}).get("data")
    if not data:
        return None
    raw = base64.urlsafe_b64decode(data)
    try:
        return raw.decode(_part_charset(part), errors="replace")
    except LookupError:  # unknown charset name
        return raw.decode("utf-8", errors="replace")


def _find_text_parts(part, found):
    """Collect the first text/plain and text/html parts, depth first, skipping attachments."""
    if part.get("filename"):
        return
    mime_type = part.get("mimeType", "")
    if mime_type in ("text/plain", "text/html") and mime_type not in found:
        text = _decode_part(part)
        if text and text.strip():
            found[mime_type] = text
    for child in part.get("parts", []):
        _find_text_parts(child, found)


def get_body(payload):
    """Return the email's text: text/plain if present, otherwise HTML converted to text."""
    found = {}
    _find_text_parts(payload, found)
    if "text/plain" in found:
        return found["text/plain"].strip()
    if "text/html" in found:
        return html_to_text(found["text/html"])
    return ""


def has_attachment(part):
    """True if any part is a real attachment (has a filename or attachmentId)."""
    if part.get("filename") or part.get("body", {}).get("attachmentId"):
        return True
    return any(has_attachment(child) for child in part.get("parts", []))


def get_received_at(message, date_header):
    """UTC "YYYY-MM-DD HH:MM:SS" for when Gmail received the message.

    internalDate (epoch ms) is always set by Gmail and is what the sync query's
    after: filter uses. The sender-controlled Date header is only a fallback.
    """
    dt = None
    if message.get("internalDate"):
        dt = datetime.fromtimestamp(int(message["internalDate"]) / 1000, tz=timezone.utc)
    elif date_header:
        try:
            dt = parsedate_to_datetime(date_header)
        except (TypeError, ValueError):
            dt = None
        if dt is not None and dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
    if dt is None:
        dt = datetime.now(timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


DEFAULT_QUERY = "in:inbox -category:promotions -category:social"


def list_message_ids(service, query=None, limit=2000):
    """Ids of matching messages, newest first (Gmail's order), following nextPageToken."""
    combined_query = f"{DEFAULT_QUERY} {query}" if query else DEFAULT_QUERY
    ids = []
    page_token = None

    while len(ids) < limit:
        list_kwargs = {
            "userId": "me",
            "q": combined_query,
            "maxResults": min(500, limit - len(ids)),  # 500 is Gmail's maximum
        }
        if page_token:
            list_kwargs["pageToken"] = page_token
        results = service.users().messages().list(**list_kwargs).execute()
        ids.extend(m["id"] for m in results.get("messages", []))
        page_token = results.get("nextPageToken")
        if not page_token:
            break

    return ids[:limit]


def get_email(service, message_id):
    message = service.users().messages().get(
        userId='me',
        id=message_id,
        format='full'
    ).execute()

    headers = message['payload']['headers']

    subject = sender = date = None

    for header in headers:
        if header['name'] == 'Subject':
            subject = header['value']
        if header['name'] == 'From':
            sender = header['value']
        if header['name'] == 'Date':
            date = header['value']

    return {
        "gmail_message_id": message_id,
        "thread_id": message.get('threadId'),
        "sender": sender,
        "subject": subject,
        "body": get_body(message['payload']),
        "snippet": message.get('snippet'),
        "received_at": get_received_at(message, date),
        "has_attachment": has_attachment(message['payload']),
        "labels": json.dumps(message.get('labelIds') or [])
    }

import base64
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


def fetch_recent_emails(service, max_results=5, query=None):
    
    default_query = "in:inbox -category:promotions -category:social"
    
    combined_query = f"{default_query} {query}" if query else default_query  

    list_kwargs = {
        "userId": "me",
        "maxResults": max_results,
        "q": combined_query  
    }
    results = service.users().messages().list(**list_kwargs).execute()  
    messages = results.get('messages', [])

    email_list = []

    for msg in messages:
        message = service.users().messages().get(
            userId='me',
            id=msg['id'],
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

        iso_date = get_received_at(message, date)
        body = get_body(message['payload'])

        email_data = {
        "gmail_message_id": msg['id'],
        "thread_id": message.get('threadId'),
        "sender": sender,
        "subject": subject,
        "body": body,
        "snippet": message.get('snippet'),
        "received_at": iso_date,
        "has_attachment": True if 'parts' in message['payload'] else False,
        "labels": str(message.get('labelIds'))
        }

        email_list.append(email_data)

    return email_list
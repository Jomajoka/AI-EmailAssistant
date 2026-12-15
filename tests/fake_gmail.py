"""A minimal stand-in for the googleapiclient Gmail service."""

import base64
import re


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii")


def text_part(mime_type, text, charset="utf-8", filename=""):
    return {
        "mimeType": mime_type,
        "filename": filename,
        "headers": [{"name": "Content-Type", "value": f"{mime_type}; charset={charset}"}],
        "body": {"data": b64(text.encode(charset))},
    }


def multipart(mime_type, *parts):
    return {"mimeType": mime_type, "filename": "", "headers": [], "body": {}, "parts": list(parts)}


def message(msg_id, payload, headers=None, internal_date="1765789200000"):
    payload = dict(payload)
    payload["headers"] = payload.get("headers", []) + (headers or [])
    msg = {"id": msg_id, "threadId": f"t-{msg_id}", "snippet": "", "labelIds": ["INBOX"], "payload": payload}
    if internal_date is not None:
        msg["internalDate"] = internal_date
    return msg


class _Request:
    def __init__(self, result):
        self._result = result

    def execute(self):
        return self._result


class FakeGmailService:
    def __init__(self, messages, page_size=100):
        self._messages = {m["id"]: m for m in messages}
        self._page_size = page_size
        self.list_calls = []
        self.get_calls = []

    def users(self):
        return self

    def messages(self):
        return self

    def list(self, userId, q=None, maxResults=100, pageToken=None):
        self.list_calls.append({"q": q, "maxResults": maxResults, "pageToken": pageToken})
        # Like Gmail: newest first, and after:<epoch seconds> filters on internalDate.
        msgs = sorted(self._messages.values(), key=lambda m: int(m.get("internalDate", 0)), reverse=True)
        after = re.search(r"after:(\d+)", q or "")
        if after:
            msgs = [m for m in msgs if int(m["internalDate"]) // 1000 > int(after.group(1))]
        ids = [m["id"] for m in msgs]

        start = int(pageToken or 0)
        size = min(maxResults, self._page_size)
        page = ids[start:start + size]
        result = {"messages": [{"id": i} for i in page]} if page else {}
        if start + size < len(ids):
            result["nextPageToken"] = str(start + size)
        return _Request(result)

    def get(self, userId, id, format="full"):
        self.get_calls.append(id)
        return _Request(self._messages[id])

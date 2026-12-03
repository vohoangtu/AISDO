"""Lõi CMS: bài viết, trang, media, quyền, hook, theme và REST."""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse

CATALOG = {
    "vi": {"cms.save": "Lưu", "cms.publish": "Xuất bản", "cms.media.upload": "Tải tệp"},
    "en": {"cms.save": "Save", "cms.publish": "Publish", "cms.media.upload": "Upload"},
}
LOCALES = ("vi", "en")
CAPABILITIES = {
    "admin": {"edit_posts", "publish_posts", "upload_media", "install_plugins"},
    "editor": {"edit_posts", "publish_posts", "upload_media"},
    "author": {"edit_posts"},
}
HOOK = "cms_content_save"
HOOK_FIELDS = ("post_id", "locale", "status")


class CmsError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


def translate(key: str, locale: str) -> str:
    if locale not in CATALOG:
        raise CmsError(400, "Locale không được bật.")
    value = CATALOG[locale].get(key, "")
    if not value:
        raise CmsError(422, f"Thiếu bản dịch {locale}:{key}.")
    return value


class Cms:
    def __init__(self) -> None:
        self.users: Dict[str, Dict[str, str]] = {}
        self.posts: Dict[str, Dict[str, Any]] = {}
        self.media: Dict[str, Dict[str, Any]] = {}
        self.hooks: Dict[str, List[Callable[[Dict[str, str]], None]]] = {HOOK: []}
        self._n = 0

    def add_user(self, name: str, role: str) -> Dict[str, str]:
        if role not in CAPABILITIES:
            raise CmsError(400, "Vai trò không hợp lệ.")
        self.users[name] = {"name": name, "role": role}
        return self.users[name]

    def on(self, hook: str, callback: Callable[[Dict[str, str]], None]) -> None:
        if hook != HOOK:
            raise CmsError(400, "Chỉ nhận hook cms_content_save.")
        self.hooks[hook].append(callback)

    def install_plugin(self, user: str, callback: Callable[[Dict[str, str]], None]) -> None:
        self._need(user, "install_plugins")
        self.on(HOOK, callback)

    def create_post(self, user: str, kind: str, locale: str, title: str, body: str) -> Dict[str, Any]:
        self._need(user, "edit_posts")
        self._locale(locale)
        if kind not in {"post", "page"}:
            raise CmsError(400, "Loại nội dung phải là post hoặc page.")
        if not title.strip():
            raise CmsError(400, "Thiếu tiêu đề.")
        self._n += 1
        post_id = f"p{self._n}"
        self.posts[post_id] = {
            "id": post_id,
            "type": kind,
            "media_ids": [],
            "translations": {locale: {"title": title.strip(), "body": body, "status": "draft"}},
        }
        self._fire(post_id, locale, "draft")
        return self.posts[post_id]

    def translate_post(self, user: str, post_id: str, locale: str, title: str, body: str) -> Dict[str, Any]:
        self._need(user, "edit_posts")
        post = self._post(post_id)
        self._locale(locale)
        post["translations"][locale] = {"title": title.strip(), "body": body, "status": "draft"}
        self._fire(post_id, locale, "draft")
        return post

    def publish(self, user: str, post_id: str, locale: str) -> Dict[str, Any]:
        self._need(user, "publish_posts")
        post = self._post(post_id)
        self._locale(locale)
        version = post["translations"].get(locale)
        if not version:
            raise CmsError(404, "Chưa có bản ngôn ngữ này.")
        version["status"] = "publish"
        self._fire(post_id, locale, "publish")
        return post

    def upload_media(self, user: str, name: str, content: str) -> Dict[str, Any]:
        self._need(user, "upload_media")
        if not name.strip() or not content:
            raise CmsError(400, "Tệp cần tên và nội dung.")
        self._n += 1
        media_id = f"m{self._n}"
        self.media[media_id] = {"id": media_id, "name": name.strip(), "content": content}
        return self.media[media_id]

    def attach_media(self, user: str, post_id: str, media_id: str) -> Dict[str, Any]:
        self._need(user, "edit_posts")
        post = self._post(post_id)
        if media_id not in self.media:
            raise CmsError(404, "Không thấy tệp.")
        if media_id not in post["media_ids"]:
            post["media_ids"].append(media_id)
        return post

    def detach_media(self, user: str, post_id: str, media_id: str) -> Dict[str, Any]:
        self._need(user, "edit_posts")
        post = self._post(post_id)
        post["media_ids"] = [item for item in post["media_ids"] if item != media_id]
        return post

    def list_posts(self, locale: str, kind: str = "") -> List[Dict[str, Any]]:
        self._locale(locale)
        rows = []
        for post in self.posts.values():
            if kind and post["type"] != kind:
                continue
            version = post["translations"].get(locale)
            if not version or version["status"] != "publish":
                continue
            rows.append({
                "id": post["id"],
                "type": post["type"],
                "locale": locale,
                "title": version["title"],
                "body": version["body"],
                "media_ids": list(post["media_ids"]),
            })
        return rows

    def render_home(self, locale: str) -> str:
        label = translate("cms.publish", locale)
        items = "".join(f"<li>{row['title']}</li>" for row in self.list_posts(locale))
        return (
            "<!doctype html><html lang=\"" + locale + "\"><head><meta charset=\"utf-8\">"
            "<title>CMS</title></head><body><h1>CMS</h1><p>" + label + "</p><ul>"
            + items + "</ul></body></html>"
        )

    def handle(self, method: str, path: str, query: Dict[str, List[str]], body: Dict[str, Any], user: str) -> Tuple[int, Any]:
        try:
            return 200, self._route(method.upper(), path, query, body or {}, user)
        except CmsError as exc:
            return exc.status, {"error": exc.message}

    def _route(self, method: str, path: str, query: Dict[str, List[str]], body: Dict[str, Any], user: str) -> Any:
        if method == "GET" and path == "/":
            return {"html": self.render_home(_one(query, "locale") or "vi")}
        if method == "GET" and path == "/cms/v1/posts":
            return {"items": self.list_posts(_one(query, "locale") or "", _one(query, "type") or "")}
        if method == "POST" and path == "/cms/v1/posts":
            return self.create_post(user, str(body.get("type") or "post"), str(body.get("locale") or ""), str(body.get("title") or ""), str(body.get("body") or ""))
        if method == "POST" and path.startswith("/cms/v1/posts/") and path.endswith("/translations"):
            post_id = path.split("/")[4]
            return self.translate_post(user, post_id, str(body.get("locale") or ""), str(body.get("title") or ""), str(body.get("body") or ""))
        if method == "POST" and path.startswith("/cms/v1/posts/") and path.endswith("/publish"):
            post_id = path.split("/")[4]
            return self.publish(user, post_id, str(body.get("locale") or ""))
        if method == "POST" and path == "/cms/v1/media":
            return self.upload_media(user, str(body.get("name") or ""), str(body.get("content") or ""))
        if method == "POST" and path.startswith("/cms/v1/posts/") and path.endswith("/media"):
            post_id = path.split("/")[4]
            return self.attach_media(user, post_id, str(body.get("media_id") or ""))
        if method == "DELETE" and "/media/" in path and path.startswith("/cms/v1/posts/"):
            parts = path.split("/")
            return self.detach_media(user, parts[4], parts[6])
        if method == "GET" and path == "/cms/v1/theme":
            locale = _one(query, "locale") or "vi"
            return {"locale": locale, "publish_label": translate("cms.publish", locale), "html": self.render_home(locale)}
        if method == "POST" and path == "/cms/v1/plugins":
            self._need(user, "install_plugins")
            return {"installed": False, "reason": "Kho plugin có chữ ký chưa có trong bản này."}
        raise CmsError(404, "Không có đường dẫn này.")

    def _fire(self, post_id: str, locale: str, status: str) -> None:
        payload = {"post_id": post_id, "locale": locale, "status": status}
        missing = [field for field in HOOK_FIELDS if not payload.get(field)]
        if missing:
            raise CmsError(400, "Hook thiếu " + ", ".join(missing) + ".")
        for callback in self.hooks[HOOK]:
            callback(dict(payload))

    def _need(self, user: str, capability: str) -> None:
        record = self.users.get(user)
        if record is None:
            raise CmsError(401, "Chưa đăng nhập.")
        if capability not in CAPABILITIES[record["role"]]:
            raise CmsError(403, "Không đủ quyền.")

    def _post(self, post_id: str) -> Dict[str, Any]:
        post = self.posts.get(post_id)
        if post is None:
            raise CmsError(404, "Không thấy bài.")
        return post

    def _locale(self, locale: str) -> None:
        if locale not in LOCALES:
            raise CmsError(400, "Locale không được bật.")


def _one(query: Dict[str, List[str]], key: str) -> str:
    values = query.get(key) or []
    return values[0] if values else ""


_APP = Cms()
_APP.add_user("admin", "admin")
_APP.add_user("editor", "editor")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        self._respond()

    def do_POST(self) -> None:  # noqa: N802
        self._respond()

    def do_DELETE(self) -> None:  # noqa: N802
        self._respond()

    def log_message(self, fmt: str, *args: Any) -> None:
        return

    def _respond(self) -> None:
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        try:
            body = json.loads(raw.decode("utf-8")) if raw else {}
        except json.JSONDecodeError:
            body = {}
        if not isinstance(body, dict):
            body = {}
        user = self.headers.get("X-User") or "admin"
        status, payload = _APP.handle(self.command, parsed.path, parse_qs(parsed.query), body, user)
        if isinstance(payload, dict) and "html" in payload and self.command == "GET" and parsed.path == "/":
            data = payload["html"].encode("utf-8")
            content_type = "text/html; charset=utf-8"
        else:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            content_type = "application/json; charset=utf-8"
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def serve(host: str = "127.0.0.1", port: int = 8765) -> None:
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"CMS nghe tại http://{host}:{port}/")
    server.serve_forever()

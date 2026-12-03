import unittest

from cms.app import HOOK, Cms, CmsError, translate


class CmsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.cms = Cms()
        self.cms.add_user("admin", "admin")
        self.cms.add_user("editor", "editor")
        self.cms.add_user("author", "author")
        self.seen = []
        self.cms.on(HOOK, self.seen.append)

    def test_bilingual_post_is_listed_by_locale(self) -> None:
        post = self.cms.create_post("editor", "post", "vi", "Xin chào", "Nội dung")
        self.cms.translate_post("editor", post["id"], "en", "Hello", "Body")
        self.cms.publish("editor", post["id"], "vi")
        self.cms.publish("editor", post["id"], "en")
        vi = self.cms.list_posts("vi")
        en = self.cms.list_posts("en")
        self.assertEqual(vi[0]["title"], "Xin chào")
        self.assertEqual(en[0]["title"], "Hello")
        self.assertEqual(vi[0]["id"], en[0]["id"])
        self.assertEqual(self.seen[-1]["status"], "publish")
        self.assertEqual(set(self.seen[-1]), {"post_id", "locale", "status"})

    def test_page_and_media_round_trip(self) -> None:
        page = self.cms.create_post("author", "page", "vi", "Giới thiệu", "Trang")
        media = self.cms.upload_media("editor", "anh.txt", "noi dung tep")
        self.cms.attach_media("author", page["id"], media["id"])
        self.cms.publish("editor", page["id"], "vi")
        listed = self.cms.handle("GET", "/cms/v1/posts", {"locale": ["vi"], "type": ["page"]}, {}, "editor")
        self.assertEqual(listed[0], 200)
        self.assertEqual(listed[1]["items"][0]["media_ids"], [media["id"]])
        self.cms.detach_media("author", page["id"], media["id"])
        self.assertEqual(self.cms.posts[page["id"]]["media_ids"], [])

    def test_editor_cannot_install_a_plugin_and_author_cannot_publish(self) -> None:
        denied = self.cms.handle("POST", "/cms/v1/plugins", {}, {}, "editor")
        self.assertEqual(denied[0], 403)
        post = self.cms.create_post("author", "post", "vi", "Nháp", "...")
        with self.assertRaises(CmsError) as caught:
            self.cms.publish("author", post["id"], "vi")
        self.assertEqual(caught.exception.status, 403)
        self.assertEqual(self.cms.posts[post["id"]]["translations"]["vi"]["status"], "draft")

    def test_hook_rejects_a_payload_missing_a_field(self) -> None:
        with self.assertRaises(CmsError):
            self.cms._fire("p1", "", "draft")

    def test_theme_uses_the_locale_catalog(self) -> None:
        self.assertEqual(translate("cms.publish", "vi"), "Xuất bản")
        self.assertEqual(translate("cms.publish", "en"), "Publish")
        home = self.cms.render_home("vi")
        self.assertIn("Xuất bản", home)
        self.assertIn('lang="vi"', home)
        rest = self.cms.handle("GET", "/cms/v1/theme", {"locale": ["en"]}, {}, "admin")
        self.assertEqual(rest[1]["publish_label"], "Publish")

    def test_rest_requires_a_known_locale(self) -> None:
        status, body = self.cms.handle("GET", "/cms/v1/posts", {"locale": ["fr"]}, {}, "admin")
        self.assertEqual(status, 400)
        self.assertIn("Locale", body["error"])

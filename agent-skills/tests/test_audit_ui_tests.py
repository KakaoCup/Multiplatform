"""Tests for the audit script and the plugin manifests. Run: python3 -m unittest discover agent-skills/tests"""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "skills/review-kakao-compose-ui-tests/scripts/audit_ui_tests.py"
spec = importlib.util.spec_from_file_location("audit_ui_tests", SCRIPT)
audit_ui_tests = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit_ui_tests)

SCREEN = """class S(p: P) : ComposeScreen<S>(p, { hasTestTag(FooTestTags.Screen) }) {
%s
}"""


class AuditTest(unittest.TestCase):
    def rules(self, **files):
        """Audit files given as main=... and test=...; return (source set, line, rule) tuples."""
        with tempfile.TemporaryDirectory() as tmp:
            for kind, text in files.items():
                path = Path(tmp, "src", {"main": "commonMain", "test": "commonTest"}[kind], "F.kt")
                path.parent.mkdir(parents=True)
                path.write_text(text)
            return [("test" if "commonTest" in f else "main", line, rule)
                    for f, line, rule, _ in audit_ui_tests.audit([Path(tmp)])]

    def test_clean_code_has_no_findings(self):
        main = 'object FooTestTags { const val Screen = "foo.screen" }\nfun F() = Modifier.testTag(FooTestTags.Screen)'
        self.assertEqual([], self.rules(main=main, test=SCREEN % "val a: KNode = child { hasTestTag(FooTestTags.Screen) }"))

    def test_content_locator(self):
        self.assertEqual([("test", 2, "content-locator")], self.rules(test=SCREEN % 'val a: KNode = child { hasText("Buy") }'))

    def test_content_inside_an_assertion_is_allowed(self):
        self.assertEqual([], self.rules(test='fun t() { node.assert(hasText("Buy")); node.assertTextEquals("Buy") }'))

    def test_content_locator_next_to_an_assertion_is_reported(self):
        self.assertEqual([("test", 1, "content-locator")],
                         self.rules(test='fun t() { onNodeWithText("Buy").assertIsDisplayed() }'))

    def test_literal_tags_in_ui_and_tests(self):
        self.assertEqual([("main", 1, "literal-tag"), ("main", 2, "literal-tag"), ("test", 1, "literal-tag")],
                         self.rules(main='Modifier.testTag("a")\nModifier.semantics { testTag = "a" }',
                                    test='child { hasTestTag("a") }'))

    def test_assertion_in_screen_but_not_in_test_class(self):
        self.assertEqual([("test", 2, "assert-in-screen")],
                         self.rules(test=SCREEN % "fun check() { a.assertIsDisplayed() }"
                                    + "\nclass T { fun t() { a.assertIsDisplayed() } }"))

    def test_sleep(self):
        self.assertEqual([("test", 1, "sleep")], self.rules(test="fun t() { Thread.sleep(500) }"))

    def test_tag_used_by_tests_but_not_applied(self):
        self.assertEqual([("main", 2, "unapplied-tag")],
                         self.rules(main='object FooTestTags {\n const val Gone = "foo.gone"\n}',
                                    test="child { hasTestTag(FooTestTags.Gone) }"))

    def test_comments_strings_and_ignored_lines_are_skipped(self):
        self.assertEqual([], self.rules(test='// hasText("x")\n/* Thread.sleep(1) */\nval s = "hasText(1)"\n'
                                             'child { hasText("x") } // ui-test-audit: ignore third-party UI'))

    def test_url_in_string_is_not_a_comment(self):
        self.assertEqual([("test", 1, "sleep")], self.rules(test='val u = "https://x"; Thread.sleep(1)'))

    def test_finder_inside_an_assertion_is_still_a_locator(self):
        self.assertEqual([("test", 1, "content-locator")],
                         self.rules(test='fun t() { assertTrue(onNodeWithText("Buy").isDisplayed()) }'))

    def test_assertion_in_screen_with_other_class_shapes(self):
        for header in ("class S(p: P) : ComposeScreen<S>(p, { x() }), Marker, Base<Int>(1) {",
                       "class S(p: P, f: () -> Unit = {}) : ComposeScreen<S>(p) {",
                       "private class S(p: P) :\n ComposeScreen<S>(\n p\n) {"):
            with self.subTest(header):
                self.assertEqual(["assert-in-screen"],
                                 [rule for *_, rule in self.rules(test=header + " fun c() { a.assertIsDisplayed() } }")])

    def test_screen_without_body_does_not_claim_the_next_class(self):
        self.assertEqual([], self.rules(test="class S(p: P) : ComposeScreen<S>(p)\nclass T { fun t() { a.assertExists() } }"))

    def test_tag_applied_through_star_import_with_or_nested_object(self):
        tags = 'object FooTestTags { const val A = "a"; object Form { const val B = "b" } }\n'
        use = "child { hasTestTag(FooTestTags.%s) }"
        self.assertEqual([], self.rules(main="import x.FooTestTags.*\n" + tags + "Modifier.testTag(A)", test=use % "A"))
        self.assertEqual([], self.rules(main=tags + "with(FooTestTags) { Modifier.testTag(A) }", test=use % "A"))
        self.assertEqual([], self.rules(main=tags + "Modifier.testTag(FooTestTags.Form.B)", test=use % "Form.B"))

    def test_unapplied_nested_tag(self):
        self.assertEqual([("main", 1, "unapplied-tag")],
                         self.rules(main='object FooTestTags { object Form { const val B = "b" } }',
                                    test="child { hasTestTag(FooTestTags.Form.B) }"))

    def test_nested_comments_and_quote_characters(self):
        self.assertEqual([], self.rules(test="/* a /* b */ Thread.sleep(1) */"))
        self.assertEqual([("test", 1, "content-locator")], self.rules(test="""val q = '"'; child { hasText("Buy") }"""))

    def test_aliased_matcher_with_literal_tag(self):
        self.assertEqual([("test", 1, "literal-tag")], self.rules(test='hasAnyAncestor(withTestTag("a"))'))

    def test_source_set_detection(self):
        for path, expected in {"/src/shop/src/commonTest/kotlin/T.kt": True, "/a/src/androidTestDebug/T.kt": True,
                               "/a/src/testFixtures/T.kt": True, "/src/latest-shop/src/main/T.kt": False,
                               "/a/src/latest/T.kt": False}.items():
            with self.subTest(path):
                self.assertEqual(expected, audit_ui_tests.is_test(Path(path), ""))

    def test_unterminated_string_ends_at_the_line_break(self):
        self.assertEqual([("test", 2, "sleep")], self.rules(test='val a = "oops\nThread.sleep(1)'))

    def test_symlinks_are_not_followed(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "Broken.kt").symlink_to(Path(tmp, "missing.kt"))
            self.assertEqual([], audit_ui_tests.audit([Path(tmp)]))


class ManifestTest(unittest.TestCase):
    def test_manifests_agree(self):
        root = Path(__file__).parents[1]
        portable, claude = (json.loads((root / p).read_text()) for p in ("plugin.json", ".claude-plugin/plugin.json"))
        for key in ("name", "version", "description"):
            self.assertEqual(portable[key], claude[key], key)


if __name__ == "__main__":
    unittest.main()

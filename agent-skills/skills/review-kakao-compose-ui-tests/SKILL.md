---
name: review-kakao-compose-ui-tests
description: Reviews, audits and refactors existing Kakao Compose UI tests (ComposeScreen, KNode) for content-based locators, hard-coded test tags, oversized or duplicated screens, assertions in screens, sleeps and flakiness. Use when asked to review, clean up, stabilise or migrate Compose UI tests to test tags and reusable screens.
license: Apache-2.0
compatibility: The audit script needs Python 3.9+. Without Python, use the checklist alone.
---

# Review Kakao Compose UI tests

## 1. Run the audit

The script is in this skill's directory. Run it from the project root:

```bash
python3 <this-skill-directory>/scripts/audit_ui_tests.py <module or path>...
```

It only reads files, prints `path:line: RULE message`, and exits 1 if it finds anything.

| Rule | Problem | Fix |
|---|---|---|
| `content-locator` | A node is found by text or content description | Tag the node in the UI, locate by tag, move the text to an assertion |
| `literal-tag` | A tag is a string literal | Move it to a `…TestTags` object used by the UI and the screen |
| `unapplied-tag` | A test uses a tag constant that production code does not seem to use | Apply it to the composable, or delete it |
| `assert-in-screen` | A screen class makes assertions | Move the assertion to the test |
| `sleep` | The test waits for time | Wait on the node: `waitUntil { assertIsDisplayed() }` (`waitUntilExactlyOneExists` in `commonTest`) |

The script matches text, it does not compile Kotlin. Confirm each finding in the code, and do not treat a clean run as
proof: for example, it does not recognise screens that extend a project base class instead of `ComposeScreen`. For a deliberate exception,
such as third-party UI that cannot be tagged, add `// ui-test-audit: ignore <reason>` on that line.

## 2. Check what the script cannot see

- **Isolation:** does each screen cover one piece of functionality, anchored to its own root tag? Split screens that mix
  features. Extract nodes that are declared in more than one screen into a screen that both hosts hold.
- **DSL style:** screens and nodes are opened as Kakao blocks: `onComposeScreen<T>(rule) { node { … } }`, or
  `Screen(this) perform { … }` in `commonTest`. Replace `Screen(…).apply { … }`.
- **Ambiguity:** can a tag match more than one node at once (repeated component, two lists, navigation transition)?
  Kakao then silently uses the first match. Look for `hasPosition`, and scope to a tagged container instead.
- **False passes:** `assertDoesNotExist()` on a list item that may just be off screen; tests with actions but no
  assertion; `assertIsNotDisplayed()` where the node should be gone; a wrong tag in a negative assertion.
- **Dialogs** declared as a `child` of a root-tagged screen that opens them: never found, so a negative assertion always passes.
- **Global state:** `KakaoCompose.Override`, `KakaoCompose.Global` or interceptors that are not reset after the test.
- **Hidden sleeps:** `delay(…)` in a test body instead of waiting for a condition.
- **Over-testing:** a shared component re-tested in full through every host.

## 3. Report or refactor

If asked for a review, change nothing. Report by severity: tests that can pass while the feature is broken, then
flakiness, then maintainability. Give `file:line`, the consequence and the fix.

If asked to refactor:

1. Run the tests first and record the result. Without a passing baseline, say so before you change anything.
2. Work on one feature at a time: tags in the UI, then screens, then tests. Do not change what a test verifies.
3. Before moving a text locator to a tag, keep its text as an assertion if the test relied on it.
4. Run the tests again, then the audit. Break one behaviour per refactored screen to confirm its test still fails, then restore it
   and check the diff.

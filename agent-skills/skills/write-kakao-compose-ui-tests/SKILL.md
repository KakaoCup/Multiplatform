---
name: write-kakao-compose-ui-tests
description: Writes UI tests for Jetpack Compose and Compose Multiplatform with Kakao Compose (io.github.kakaocup, ComposeScreen, KNode). Use when asked to create or extend a Compose UI test, instrumented test, page object or Screen class in a project that uses Kakao Compose or wants to adopt it. Not for View-based Kakao (KView, KButton) or screenshot tests.
license: Apache-2.0
---

# Write Kakao Compose UI tests

Three rules decide the shape of every test:

1. **Find by test tag, assert on content.** A locator uses `hasTestTag`. Text, content descriptions and state
   belong in assertions. A text locator breaks on copy or locale changes, and can match the wrong node.
2. **A Screen is one isolated, reusable piece of functionality**, not necessarily a full display. It belongs to one
   feature, knows only its own nodes, and works alone or inside other screens.
3. **A missing tag is fixed in the UI code.** Never work around it with text, position or tree structure. The one
   exception is UI you cannot edit, such as a date picker's day cells: see "UI you cannot tag" in
   [references/screens.md](references/screens.md).

## Workflow

### 1. Read before writing

- Read the composables under test. List what the user does and what the user must see.
- Find existing screens (`grep -rn "ComposeScreen<" --include=*.kt .`), tag objects and test base classes.
  Reuse them, and follow the project's naming and source-set layout where it differs from this skill.
- Pick the test style:

| Project | Source set | Entry point |
|---|---|---|
| Compose Multiplatform | `commonTest` | `runComposeUiTest { setContent { … } }` + `MyScreen(this) perform { … }` |
| Android only | `androidTest` | `createComposeRule()` or `createAndroidComposeRule<A>()` + `onComposeScreen<MyScreen>(rule) { … }` |

If Kakao Compose is not set up yet, read [references/setup-and-debugging.md](references/setup-and-debugging.md).

### 2. Split the UI into screens

Make one screen per piece of functionality: a form, a list item, a dialog, a promo-code block. A full display is a
screen that holds other screens. Split out a part when it is used in more than one place, is a dialog, sheet or
list item, or has its own behaviour worth testing alone.

### 3. Add missing tags in the UI layer

Every screen root, and every node the test touches, needs a tag. If one is missing, edit the composable (use the
`add-compose-test-tags` skill if available). In short:

- Declare constants next to the composable, in production code: `object PromoCodeTestTags { const val Screen = "promo_code.screen" }`.
- Use the same constants in the UI and in the screen class. No string literals on either side.
- The component sets its own root tag. A host that needs to tell two copies apart wraps each one in a tagged container.

### 4. Write the screens

```kotlin
import androidx.compose.ui.test.SemanticsNodeInteractionsProvider
import androidx.compose.ui.test.hasTestTag as withTestTag // plain matcher; inside a builder, hasTestTag is the DSL call

class AddressFormScreen(provider: SemanticsNodeInteractionsProvider, within: String? = null) :
    ComposeScreen<AddressFormScreen>(provider, {
        hasTestTag(AddressFormTestTags.Screen)
        within?.let { hasAnyAncestor(withTestTag(it)) }
    }) {
    val cityField: KNode = child { hasTestTag(AddressFormTestTags.CityField) }
}

class CheckoutScreen(provider: SemanticsNodeInteractionsProvider) :
    ComposeScreen<CheckoutScreen>(provider, { hasTestTag(CheckoutTestTags.Screen) }) {
    val shippingAddress = AddressFormScreen(provider, within = CheckoutTestTags.ShippingSection)
    val billingAddress = AddressFormScreen(provider, within = CheckoutTestTags.BillingSection)
    val placeOrderButton: KNode = child { hasTestTag(CheckoutTestTags.PlaceOrderButton) }
}
```

- Anchor every screen to a root tag. Declare nodes with `child { }` so they are scoped to it.
- A screen may hold other screens but never re-declares their nodes, and never knows its host. Add the `within`
  parameter only when the piece can appear more than once at a time.
- Screens hold locators and multi-step actions (`fun login(…)`). Assertions stay in the test.

Read [references/screens.md](references/screens.md) for scrolling, lists, dialogs, merged semantics, UI you cannot tag and
Android-only nodes.
Read [references/example.md](references/example.md) for a complete feature: UI, screens, tests, and a flow across screens.

### 5. Write the tests

Use the Kakao DSL: open the screen, then each nested screen or node, as a block. Do not use Kotlin's `apply`, `with` or
`run` for this.

```kotlin
@Test
fun shippingAndBillingAddressesAreIndependent() {
    composeTestRule.setContent { Checkout() }

    onComposeScreen<CheckoutScreen>(composeTestRule) {
        shippingAddress {
            cityField {
                performTextInput("Sydney")
                assertTextContains("Sydney")
            }
        }
        billingAddress {
            cityField { assertTextContains("") }
        }
    }
}
```

In `commonTest`, `onComposeScreen` throws on iOS. Open the screen with `perform` instead; the block is the same:
`CheckoutScreen(this) perform { … }`.

- One behaviour per test, and name it after that behaviour. Every action is followed by an assertion on its result.
- Render the smallest composable that shows the behaviour, with fake state. Test a reusable screen alone once; in
  host tests check only the integration.
- Take expected text from test data or string resources, not from a second copy of production copy.
- Where the UI loads data or can race with the test, wait with Kakao's `waitUntil` on the node before you use it:

  ```kotlin
  statusText {
      waitUntil(timeoutMillis = 5_000) { assertIsDisplayed() } // the default timeout is 1 second
      assertTextEquals("placed")
  }
  ```

  Wait for the state the next step needs, not for time: `Thread.sleep` is not allowed. `waitUntil` is Android-only; for
  `commonTest`, and for when not to use it, read "Loading and race conditions" in
  [references/screens.md](references/screens.md).

### 6. Run and prove it

1. Compile and run the tests (commands in [references/setup-and-debugging.md](references/setup-and-debugging.md)).
   Gradle's connected tasks use every attached device: set `ANDROID_SERIAL` to an emulator, and ask before using a
   physical phone.
2. Prove each new test can fail: break the behaviour or the expected value, see it fail, then restore it.
3. If no device is available, compile the test sources and say plainly that the tests were not run.

Report the screens and tests added, the tags added to production code, and the run result.

## Traps

- `MyScreen(this) { … }` does not compile: Kotlin reads the lambda as a constructor argument. Use
  `onComposeScreen<MyScreen>(rule) { … }` or `MyScreen(this) perform { … }`. The same goes for a function that returns a
  screen, so let it take a block instead.
- When several nodes match, Kakao silently uses the first one; it does not fail. Scope with `within`.
- `performClick()` on a node scrolled out of view silently does nothing. Call `performScrollTo()` first; in a lazy list,
  scroll the list with `performScrollToNode`.
- `hasPosition(n)` on a parent does not scope its children.
- A dialog, popup or sheet is a separate semantics root, not a child of the screen that opened it. Give it its own screen.
- A tag inside a `Button` or a `clickable` is invisible in the merged tree. Set `useUnmergedTree = true` on that node only.
- `onComposeScreen<T>` needs a constructor whose only required parameter is the provider. If there are optional ones, such
  as `within`, declare `@JvmOverloads constructor(…)`; otherwise it fails at runtime.
- `KLazyListNode`, `KListNode` and `KakaoComposeTestRule` are Android-only. `onComposeScreen<T>` compiles in `commonTest`
  but throws on iOS. Its import is `io.github.kakaocup.compose.node.element.ComposeScreen.Companion.onComposeScreen`.

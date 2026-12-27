# Screen patterns

Contents: composition · repeated screens · scrolling · loading and race conditions · lists · dialogs · merged semantics · UI you cannot tag · design-system components · where screens live · Android-only nodes

## Composition

A host creates its nested screens and passes only the provider. The nested screen finds itself by its own root tag,
so the same class works alone in the feature's test and inside any host.

Do not nest tags to mirror the layout. One level, screen root to node, survives layout refactoring.

## Repeated screens

When one piece appears twice at once, its root tag matches twice and Kakao silently takes the first match. The host
wraps each copy in a tagged container and passes that tag as `within` (see `AddressFormScreen` in `example.md`).
`within` becomes part of the root matcher, so every child inherits it. It is the only place a caller influences a locator.

## Scrolling

In a `Column` with `verticalScroll`, every node exists even when it is out of view. `performClick()` on such a node does
nothing and reports no error, so scroll first:

```kotlin
submitButton {
    performScrollTo()
    performClick()
}
```

In a lazy container an off-screen node does not exist at all. Scroll the container instead, as below.

## Loading and race conditions

Compose tests already wait for recomposition and animations. They do not wait for work Compose cannot see: network,
database, or a coroutine on another dispatcher. When a node appears or changes after such work, wait on it.

**Android** (`androidTest`), with `io.github.kakaocup.compose.node.core.waitUntil`:

```kotlin
onComposeScreen<OrdersScreen>(composeTestRule) {
    refreshButton { performClick() }
    orderList {
        waitUntil(timeoutMillis = 5_000) { assertIsDisplayed() }
    }
    loadingIndicator { assertDoesNotExist() }
}
```

- It works on any node or whole screen, retries while the block throws `AssertionError`, and fails on timeout.
- Put only assertions in the block. An action there could run more than once.
- It needs a screen created with a `ComposeTestRule`, as `onComposeScreen<T>(rule)` does. When the rule comes from
  `KakaoComposeTestRule`, waiting on a node works, but to wait on the screen itself pass the rule:
  `waitUntil(composeTestRule) { … }`.

**`commonTest`:** the function above is not available. Use the one from `ComposeUiTest`, inside `runComposeUiTest`:

```kotlin
waitUntilExactlyOneExists(withTestTag(OrdersTestTags.OrderList), timeoutMillis = 5_000)
```

Do not add a wait to every step. If the same wait is needed everywhere, make the work visible to the test instead: inject a
test dispatcher or a fake data source, or register an `IdlingResource`. To test the loading state itself, let the fake
hold its response until the test has checked the indicator; do not race against a real delay.

## Lists

Works on every platform, for `LazyColumn`, `LazyRow` and lazy grids. Treat an item as a screen whose root tag holds a
stable id:

```kotlin
object CartItemTestTags {
    fun screen(id: String) = "cart_item.screen.$id"
    const val Title = "cart_item.title"
}

class CartItemScreen(provider: SemanticsNodeInteractionsProvider, id: String) :
    ComposeScreen<CartItemScreen>(provider, { hasTestTag(CartItemTestTags.screen(id)) }) {
    val title: KNode = child { hasTestTag(CartItemTestTags.Title) }
}

// In the host screen. performScrollToNode needs @OptIn(ExperimentalTestApi::class).
fun item(id: String, block: CartItemScreen.() -> Unit) {
    itemList.performScrollToNode(withTestTag(CartItemTestTags.screen(id)))
    CartItemScreen(provider, id).perform(block)
}
```

- Use the domain id, not the index: indexes shift when data changes. Use the index only when order is what you test.
- Items outside the viewport are not composed. `assertDoesNotExist()` on an off-screen item passes even if the item is
  in the data. To prove absence, use a list short enough to fit, or check that `performScrollToNode` throws
  `AssertionError`.
- Two lists that can show the same id at once (the columns of a time picker, say) need a `within` on the item screen,
  set to the tag of the list.
- Give every list its own tag. During navigation transitions both destinations can be in the tree at once.

## Dialogs, popups, bottom sheets

They live in a separate semantics root. A `child { }` of a screen anchored to a root tag never finds them. Declare a separate
`ComposeScreen` anchored to the tag on the dialog's own `modifier`, and expose it as a property of the host.
Use `assertDoesNotExist()` to check that a dialog has closed. `assertIsNotDisplayed()` also passes for a node that
exists but is off screen.

## Merged semantics

`Button`, `clickable`, `toggleable` and `Modifier.semantics(mergeDescendants = true)` merge their descendants into one node.

| You want | Tree | Why |
|---|---|---|
| Click a button, or assert its text or enabled state | merged (default) | The button node carries its label's text |
| Reach a tagged icon or label inside it | `useUnmergedTree = true` on that `child { }` | The inner tag exists only in the unmerged tree |

In the unmerged tree the button has no text of its own, so `button.assertTextEquals("Buy")` fails there. Set the flag
per node instead of globally. If the project already overrides it globally, keep that setting and assert text on the
inner text node.

## UI you cannot tag

Third-party and Material components can have inner nodes with no `modifier` to tag, such as the days of a `DatePicker`.
First check that this is really so: a slot or parameter may accept a tagged composable. If not, tag the nearest container
you own, make it the screen root, and match by semantics only inside it:

```kotlin
class DatePickerScreen(provider: SemanticsNodeInteractionsProvider) :
    ComposeScreen<DatePickerScreen>(provider, { hasTestTag(DatePickerTestTags.Screen) }) {
    fun day(label: String): KNode = child { hasTextExactly(label) } // ui-test-audit: ignore vendor cells take no tag
}
```

Keep such locators in that one screen, print the tree to see the exact text, and fix the test locale. If the picker's own
behaviour is not under test, pass the date in as state and skip the picker.

## Design-system components

A component used across features (input field, top bar) gets one screen, owned by the design system, that exposes its
parts: `label`, `input`, `error`. The component sets its own inner tags. Feature screens use it with `within`.

## Where screens live

- Used by one module: in that module's test source set, in the feature's package.
- Used by several modules: in a test-support module of the owning feature (for example `:feature:address:ui-testing`).
  The tag objects must then be `public`. Do not copy a screen between modules.

## Android-only nodes

For `androidTest`, when position or item count matters. Not available in `commonTest`.

- `KListNode` (package `node.element.list`): supports `useUnmergedTree` and non-lazy lists. Prefer it.
  `lengthSemanticsPropertyKey` is required; `itemIndexSemanticsPropertyKey` is needed only for access by index.
  Item classes extend `KListItemNode`, have a no-argument constructor, and declare children with `by lazy { child { … } }`.
- `KLazyListNode` (package `node.element.lazylist`): always looks the list up in the merged tree, and its item children
  often need `useUnmergedTree = true`. `positionMatcher` is any matcher built from the index, so an item tag is enough.
  `lengthSemanticsPropertyKey` is optional.

Do not use `KLazyListNode` for grids: a `ClassCastException` has been reported with `LazyVerticalGrid`. Use the item
pattern above.

Both look the list up by its own matcher alone, not scoped to the parent screen, so its tag must be unique in the whole
tree. A semantics key works only if the UI sets it: `assertLengthEquals` compares with the value the UI publishes, it does
not count nodes.

- `child<MyNode> { }` with a custom `BaseNode` subclass works on Android only and needs a public
  `(SemanticsNodeInteractionsProvider, NodeMatcher, BaseNode<*>)` constructor. It cannot create a `ComposeScreen`.

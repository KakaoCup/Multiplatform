---
name: add-compose-test-tags
description: Adds or cleans up Modifier.testTag in Jetpack Compose and Compose Multiplatform UI code so tests can find nodes without relying on text. Use when a UI test needs a tag that is missing, when preparing a composable or feature for UI testing, or when test tags are string literals, duplicated or badly named.
license: Apache-2.0
---

# Add Compose test tags

Tags are a contract between the UI and its tests. They live in production code, beside the composable they describe.
This skill changes only tags, not behaviour or visible text. Layout changes only in the two cases below (a wrapping
container, a dropped `modifier`); report them when you make them.

## Workflow

1. **Find the project's convention first:** `grep -rnE "testTag|TestTags" --include=*.kt .`
   If there is a consistent one, follow it, even where it differs from the defaults below.
2. **List the nodes that need a tag:**
   - the root of each reusable piece of functionality: screen, form, list item, dialog, sheet
   - everything a user acts on: buttons, fields, toggles, clickable rows, scrollable containers
   - everything a test must check: status, error and value texts, loading and empty states

   Do not tag decoration: spacers, dividers, plain layout containers, static icons.
3. **Declare constants** next to the composable:

   ```kotlin
   object PromoCodeTestTags {
       const val Screen = "promo_code.screen"
       const val CodeField = "promo_code.code_field"
       const val ApplyButton = "promo_code.apply_button"
       const val ErrorText = "promo_code.error_text"
   }
   ```

   - Value: `<feature>.<element>_<kind>` in snake_case. The feature prefix keeps tags unique when features share a display.
   - Name the role, not the look or the copy: `apply_button`, not `green_button` or `apply_now`.
   - One object per screen or component, not one global file. Make it `internal`, or `public` if other modules'
     tests need it.
   - List items: `fun screen(id: String) = "cart_item.screen.$id"`, with a stable domain id. Never put personal data
     (email, phone number, card number) in a tag.
4. **Apply them** with `Modifier.testTag(PromoCodeTestTags.ApplyButton)`.
5. **Compile the module.** If tests exist, run them. If you renamed a tag, search for its old value everywhere,
   including UiAutomator, Maestro and Appium scripts.

## Rules that prevent silent failures

**Only the outermost `testTag` on a node survives.** This loses the component's own tag without any error:

```kotlin
@Composable
fun AddressForm(modifier: Modifier = Modifier) {
    Column(modifier.testTag(AddressFormTestTags.Screen)) { … }
}

AddressForm(Modifier.testTag("shipping")) // AddressFormTestTags.Screen is gone
```

So a component tags its own root, and a caller never passes a `testTag` to it. To tell two copies apart, tag a
container that already surrounds each one, or add a wrapper:

```kotlin
Box(Modifier.testTag(CheckoutTestTags.ShippingSection)) { AddressForm() }
```

A new wrapper is a layout node: move parent-scoped modifiers such as `weight` and `align` from the component to it.

If the project's shared components already take their tag from the caller (`modifier` or a `testTag` parameter), keep
that for simple leaf components such as a button.

**Pass `modifier` through.** A composable that ignores its `modifier` parameter also drops tags. Fix that first.

**Tag the node that carries the behaviour.** Put the tag on the `Button`, not on the `Text` inside it. Inner tags
disappear from the merged semantics tree.

**Tag the dialog itself.** Pass the tag to the `modifier` of `AlertDialog`, or to the root of the content of `Dialog`,
`Popup` or a sheet. A tag on the screen behind it does not cover it.

**Tag each state separately.** Loading, error and content states get their own tags, so a test can wait for one.

**Leave accessibility alone.** Do not add or change `contentDescription` or `mergeDescendants` for a test's sake;
screen readers use them.

UiAutomator, Macrobenchmark or Appium on Android can see tags only if `Modifier.semantics { testTagsAsResourceId = true }`
is set near the root of the hierarchy, and again inside each dialog, popup or modal sheet, which have their own root.
Add it only if the project uses such a tool.

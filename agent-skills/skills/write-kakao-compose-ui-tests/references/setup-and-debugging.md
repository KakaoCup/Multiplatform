# Setup, running, debugging

## Dependencies

Use the version the project already has. For a new setup take the latest `io.github.kakaocup:compose-multiplatform`
release from Maven Central; do not guess a version number.

```kotlin
// Compose Multiplatform
commonTest.dependencies {
    implementation(kotlin("test"))
    implementation(compose.uiTest) // needs @OptIn(ExperimentalComposeLibrary::class)
    implementation("io.github.kakaocup:compose-multiplatform:<version>")
}

// Android only
androidTestImplementation("io.github.kakaocup:compose-multiplatform:<version>")
debugImplementation("androidx.compose.ui:ui-test-manifest:<compose version>") // for createComposeRule()
```

- `io.github.kakaocup:compose` (1.x) is the old Android-only artifact. Packages are the same. Never keep both.
- To run `commonTest` on Android, the module needs `withDeviceTestBuilder { sourceSetTreeName = "test" }`, a runner, and
  `ui-test-manifest` in `androidDeviceTest`.
- Prefer the `v2` entry points (`androidx.compose.ui.test.v2.runComposeUiTest`,
  `androidx.compose.ui.test.junit4.v2.createComposeRule`) if the Compose version has them. They queue coroutines
  instead of running them immediately, so an old test may need an explicit wait after migration.

## Running

| Target | Command |
|---|---|
| Android `androidTest` | `./gradlew :module:connectedDebugAndroidTest` |
| `commonTest` on Android | `./gradlew :module:connectedAndroidDeviceTest` |
| `commonTest` on iOS (macOS, Apple silicon) | `./gradlew :module:iosSimulatorArm64Test` |
| Compile only, no device | `assembleDebugAndroidTest` or `assembleAndroidDeviceTest` |

One Android class: add `-Pandroid.testInstrumentationRunnerArguments.class=com.example.CheckoutTest`.
Connected tasks run on **every** attached device. Set `ANDROID_SERIAL` to choose one, and prefer an emulator to a
person's phone.

## Debugging "no existing nodes for that selector"

Print the tree first; do not guess:

```kotlin
// Plain Compose API, called on the rule or on ComposeUiTest
onRoot(useUnmergedTree = true).printToLog("UI")
// With a dialog open there are two roots and onRoot() fails. Without maxDepth this overload prints only the roots.
onAllNodes(isRoot(), useUnmergedTree = true).printToLog("UI", maxDepth = Int.MAX_VALUE)
```

| In the tree you see | Cause | Fix |
|---|---|---|
| Tag missing, element visible | The composable has no tag, or drops the `modifier` it is given | Tag it in the UI layer |
| A different tag on that node | Two `testTag`s on one node; only the outermost survives | Tag a wrapping container instead |
| Tag only in the unmerged tree | It is inside a `Button` or a `clickable` | `useUnmergedTree = true` on that node |
| Tag under another root | Dialog, popup or sheet | A separate screen for it |
| Tag present, root tag not an ancestor | The node is outside the screen's root | Move the root tag up, or split the screen |
| Tag present, but a click has no effect | The node is scrolled out of view | `performScrollTo()` first |
| The node appears a moment later | The UI is still loading | `waitUntil { assertIsDisplayed() }` on the node |
| Nothing for a list item | Not composed yet | `performScrollToNode` on the list |

Other symptoms:

- **Acts on the wrong copy:** several nodes match and the first is used. Scope with `within`.
- **"Compose being busy" / pending recompositions:** endless recomposition or animation in the UI. Fix the UI, or set
  `mainClock.autoAdvance = false`. Do not raise timeouts.
- **Passes alone, fails in the suite:** leaked global state. `KakaoCompose.Override.useUnmergedTree` and interceptors are
  global. `KakaoCompose.reset()` clears only interceptors. `KakaoComposeTestRule` does not restore its overrides after a
  failed test, so also reset them yourself in `@After`.

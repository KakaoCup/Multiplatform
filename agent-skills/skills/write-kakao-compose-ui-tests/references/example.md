# Complete example: checkout

A checkout with a reused address form, a cart list and a confirmation dialog.

## UI (production source set)

Each composable owns its tags, declared beside it.

```kotlin
package shop

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.AlertDialog
import androidx.compose.material.Button
import androidx.compose.material.Text
import androidx.compose.material.TextField
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp

object AddressFormTestTags {
    const val Screen = "address_form.screen"
    const val CityField = "address_form.city_field"
}

@Composable
fun AddressForm(city: String, onCityChange: (String) -> Unit) {
    Column(Modifier.testTag(AddressFormTestTags.Screen)) {
        TextField(city, onCityChange, Modifier.testTag(AddressFormTestTags.CityField))
    }
}

object CartItemTestTags {
    fun screen(id: String) = "cart_item.screen.$id"
    const val Title = "cart_item.title"
    const val RemoveButton = "cart_item.remove_button"
}

@Composable
fun CartItem(id: String, title: String, onRemove: () -> Unit) {
    Row(Modifier.testTag(CartItemTestTags.screen(id)).height(120.dp)) {
        Text(title, Modifier.testTag(CartItemTestTags.Title))
        Button(onRemove, Modifier.testTag(CartItemTestTags.RemoveButton)) { Text("Remove") }
    }
}

object ConfirmOrderTestTags {
    const val Screen = "confirm_order.screen"
    const val ConfirmButton = "confirm_order.confirm_button"
}

@Composable
fun ConfirmOrderDialog(onConfirm: () -> Unit, onDismiss: () -> Unit) {
    AlertDialog(
        onDismissRequest = onDismiss,
        modifier = Modifier.testTag(ConfirmOrderTestTags.Screen),
        text = { Text("Place the order?") },
        confirmButton = {
            Button(onConfirm, Modifier.testTag(ConfirmOrderTestTags.ConfirmButton)) { Text("Yes") }
        },
    )
}

object CheckoutTestTags {
    const val Screen = "checkout.screen"
    const val ShippingSection = "checkout.shipping_section"
    const val BillingSection = "checkout.billing_section"
    const val ItemList = "checkout.item_list"
    const val PlaceOrderButton = "checkout.place_order_button"
    const val StatusText = "checkout.status_text"
}

@Composable
fun Checkout(itemIds: List<String>) {
    var shippingCity by remember { mutableStateOf("") }
    var billingCity by remember { mutableStateOf("") }
    var items by remember { mutableStateOf(itemIds) }
    var isConfirming by remember { mutableStateOf(false) }
    var status by remember { mutableStateOf("draft") }

    Column(Modifier.testTag(CheckoutTestTags.Screen)) {
        // The same form twice: each copy sits in a tagged container owned by the host.
        Column(Modifier.testTag(CheckoutTestTags.ShippingSection)) { AddressForm(shippingCity, { shippingCity = it }) }
        Column(Modifier.testTag(CheckoutTestTags.BillingSection)) { AddressForm(billingCity, { billingCity = it }) }
        LazyColumn(Modifier.height(200.dp).testTag(CheckoutTestTags.ItemList)) {
            items(items, key = { it }) { id -> CartItem(id, "Item $id", onRemove = { items = items - id }) }
        }
        Button({ isConfirming = true }, Modifier.testTag(CheckoutTestTags.PlaceOrderButton)) { Text("Place order") }
        Text(status, Modifier.testTag(CheckoutTestTags.StatusText))
    }
    if (isConfirming) {
        ConfirmOrderDialog(
            onConfirm = { isConfirming = false; status = "placed" },
            onDismiss = { isConfirming = false },
        )
    }
}
```

## Screens and tests (test source set)

In a real project each screen goes in its own file, in its feature's package.

```kotlin
@file:OptIn(ExperimentalTestApi::class)

package shop

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.SemanticsNodeInteractionsProvider
import androidx.compose.ui.test.hasTestTag as withTestTag
import androidx.compose.ui.test.v2.runComposeUiTest
import io.github.kakaocup.compose.node.element.ComposeScreen
import io.github.kakaocup.compose.node.element.KNode
import kotlin.test.Test

class AddressFormScreen(provider: SemanticsNodeInteractionsProvider, within: String? = null) :
    ComposeScreen<AddressFormScreen>(provider, {
        hasTestTag(AddressFormTestTags.Screen)
        within?.let { hasAnyAncestor(withTestTag(it)) }
    }) {
    val cityField: KNode = child { hasTestTag(AddressFormTestTags.CityField) }
}

class CartItemScreen(provider: SemanticsNodeInteractionsProvider, id: String) :
    ComposeScreen<CartItemScreen>(provider, { hasTestTag(CartItemTestTags.screen(id)) }) {
    val title: KNode = child { hasTestTag(CartItemTestTags.Title) }
    val removeButton: KNode = child { hasTestTag(CartItemTestTags.RemoveButton) }
}

class ConfirmOrderScreen(provider: SemanticsNodeInteractionsProvider) :
    ComposeScreen<ConfirmOrderScreen>(provider, { hasTestTag(ConfirmOrderTestTags.Screen) }) {
    val confirmButton: KNode = child { hasTestTag(ConfirmOrderTestTags.ConfirmButton) }
}

class CheckoutScreen(private val provider: SemanticsNodeInteractionsProvider) :
    ComposeScreen<CheckoutScreen>(provider, { hasTestTag(CheckoutTestTags.Screen) }) {
    val shippingAddress = AddressFormScreen(provider, within = CheckoutTestTags.ShippingSection)
    val billingAddress = AddressFormScreen(provider, within = CheckoutTestTags.BillingSection)
    val confirmOrder = ConfirmOrderScreen(provider)

    val itemList: KNode = child { hasTestTag(CheckoutTestTags.ItemList) }
    val placeOrderButton: KNode = child { hasTestTag(CheckoutTestTags.PlaceOrderButton) }
    val statusText: KNode = child { hasTestTag(CheckoutTestTags.StatusText) }

    fun item(id: String, block: CartItemScreen.() -> Unit) {
        itemList.performScrollToNode(withTestTag(CartItemTestTags.screen(id)))
        CartItemScreen(provider, id).perform(block)
    }
}

/** The reusable piece, tested alone. */
class AddressFormTest {
    @Test
    fun typedCityIsShown() = runComposeUiTest {
        setContent {
            var city by remember { mutableStateOf("") }
            AddressForm(city, { city = it })
        }
        AddressFormScreen(this) perform {
            cityField {
                performTextInput("Sydney")
                assertTextContains("Sydney")
            }
        }
    }
}

/** The host, tested for integration only. */
class CheckoutTest {
    @Test
    fun shippingAndBillingAddressesAreIndependent() = runComposeUiTest {
        setContent { Checkout(itemIds = listOf("1")) }
        CheckoutScreen(this) perform {
            shippingAddress {
                cityField { performTextInput("Sydney") }
            }
            billingAddress {
                cityField { performTextInput("Perth") }
            }

            shippingAddress {
                cityField { assertTextContains("Sydney") }
            }
            billingAddress {
                cityField { assertTextContains("Perth") }
            }
        }
    }

    @Test
    fun removedItemDisappearsFromTheCart() = runComposeUiTest {
        // One item, so "does not exist" cannot just mean "scrolled out of view".
        setContent { Checkout(itemIds = listOf("7")) }
        CheckoutScreen(this) perform {
            item("7") {
                title { assertTextEquals("Item 7") }
                removeButton { performClick() }
            }
        }
        CartItemScreen(this, "7") perform { assertDoesNotExist() }
    }

    @Test
    fun itemBelowTheFoldIsReachable() = runComposeUiTest {
        setContent { Checkout(itemIds = List(50) { "$it" }) }
        CheckoutScreen(this) perform {
            item("40") {
                title { assertIsDisplayed() }
            }
        }
    }

    @Test
    fun confirmingTheDialogPlacesTheOrder() = runComposeUiTest {
        setContent { Checkout(itemIds = listOf("1")) }
        CheckoutScreen(this) perform {
            placeOrderButton { performClick() }
            confirmOrder {
                confirmButton { performClick() }
                assertDoesNotExist()
            }
            statusText { assertTextEquals("placed") }
        }
    }
}
```

## The same test in Android `androidTest`

Tags and screens do not change. Only the entry point does:

```kotlin
class CheckoutAndroidTest {
    @get:Rule
    val composeTestRule = createComposeRule() // androidx.compose.ui.test.junit4.v2

    @Test
    fun confirmingTheDialogPlacesTheOrder() {
        composeTestRule.setContent { Checkout(itemIds = listOf("1")) }
        onComposeScreen<CheckoutScreen>(composeTestRule) {
            placeOrderButton { performClick() }
            confirmOrder {
                confirmButton { performClick() }
                assertDoesNotExist()
            }
            statusText { assertTextEquals("placed") }
        }
    }
}
```

`onComposeScreen` creates the class by reflection from a constructor that takes only the provider. For a screen with an
optional `within`, add `@JvmOverloads`:

```kotlin
class AddressFormScreen @JvmOverloads constructor(
    provider: SemanticsNodeInteractionsProvider,
    within: String? = null,
) : ComposeScreen<AddressFormScreen>(…)
```

A screen with a required argument, such as `CartItemScreen`, is reached through its host's `item("7") { … }`.

## A flow through the real app

Use `createAndroidComposeRule` when the test needs the real Activity and navigation. Keep these few: one per critical
journey, with feature details left to the tests above. After each navigation, wait for the root tag of the next screen.

```kotlin
class CheckoutFlowTest {
    @get:Rule
    val composeTestRule = createAndroidComposeRule<MainActivity>() // starts the Activity; do not call setContent

    @Test
    fun orderCanBePlacedFromTheCatalog() {
        onComposeScreen<CatalogScreen>(composeTestRule) {
            checkoutButton { performClick() }
        }
        onComposeScreen<CheckoutScreen>(composeTestRule) {
            waitUntil(timeoutMillis = 5_000) { assertIsDisplayed() } // io.github.kakaocup.compose.node.core.waitUntil
            placeOrderButton { performClick() }
            confirmOrder {
                confirmButton { performClick() }
            }
            statusText { assertTextEquals("placed") }
        }
    }
}
```

`CatalogScreen` stands for the screen class of the feature where the journey starts. Do not use a live backend: replace
the data source with a fake through the app's dependency injection.

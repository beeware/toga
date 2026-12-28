{{ component_header("Purchases") }}

## Usage

A purchase is something the user buys inside your app, such as a feature that stays unlocked once it's paid for. The user pays through the platform's app store. Purchases are managed with the [`toga.App.purchases`][] attribute.

For example, this app sells a history feature:

```python
import toga
from toga.constants import PurchaseStatus


class Journal(toga.App):
    def startup(self):
        ...
        self.update_history()

    async def show_offer(self, widget, **kwargs):
        product = await self.purchases.product("history")
        self.buy_button.text = f"Unlock {product.title} for {product.price}"

    async def buy_history(self, widget, **kwargs):
        purchase = await self.purchases.buy("history")
        if purchase.status == PurchaseStatus.PENDING:
            self.status.text = "History unlocks once your payment is approved."

    def on_purchase(self, service, purchase, **kwargs):
        self.update_history()

    def update_history(self):
        self.history_button.enabled = self.purchases.owns("history")
```

Each product has an ID, which you choose when you set up the product in the store. If you use the same ID in every store, your app's code can be the same on every platform.

[`Purchases.owns()`][toga.services.purchases.Purchases.owns] says whether the user owns a product. It answers from a copy that Toga saves on the device, so your app can use it in `startup()`, even if the device is offline. Toga checks with the store when your app first uses `app.purchases`, and each time the app returns to the foreground.

### Handling changes

[`App.on_purchase()`][toga.App.on_purchase] is called when the status of a purchase changes. This includes the result of [`Purchases.buy()`][toga.services.purchases.Purchases.buy], and changes that happen elsewhere, such as a refund, or a parent approving a purchase. On a new device, it's also called for each product the user already owns, once the store has answered. To use a different handler, set [`Purchases.on_purchase`][toga.services.purchases.Purchases.on_purchase].

The purchase's [`PurchaseStatus`][toga.constants.PurchaseStatus] says what happened:

- [`PurchaseStatus.PURCHASED`][toga.constants.PurchaseStatus.PURCHASED]: the user has bought the product.
- [`PurchaseStatus.PENDING`][toga.constants.PurchaseStatus.PENDING]: the purchase is waiting for something, such as a parent's approval. The user doesn't own the product yet.
- [`PurchaseStatus.CANCELED`][toga.constants.PurchaseStatus.CANCELED]: the user decided not to buy the product.
- [`PurchaseStatus.FAILED`][toga.constants.PurchaseStatus.FAILED]: the store couldn't complete the purchase.
- [`PurchaseStatus.REVOKED`][toga.constants.PurchaseStatus.REVOKED]: the user no longer owns the product; for example, because of a refund.

Stores need the app to confirm each purchase. Toga does this once your handler has finished. If the handler raises an exception, the purchase isn't confirmed, and the handler is called again the next time the app starts. A store can refund a purchase that is never confirmed.

### Restoring purchases

Apple expects apps to have a button that restores the user's purchases. Call [`Purchases.restore()`][toga.services.purchases.Purchases.restore] when the user presses it.

## Notes

- Toga supports products that the user buys once, and then keeps. It doesn't support subscriptions, or products that can be bought more than once, such as credits.
- Only one product can be bought at a time. If your app calls [`Purchases.buy()`][toga.services.purchases.Purchases.buy] while the user is buying a different product, the second purchase fails.
- On iOS, purchases use the App Store, through StoreKit 2. The minimum supported version is iOS 15.
- On iOS, purchases need a Swift class that Briefcase's default iOS template doesn't include. Generate the app from the `alarms` branch of [`kattni/briefcase-iOS-Xcode-template`](https://github.com/kattni/briefcase-iOS-Xcode-template) instead, by adding `template = "https://github.com/kattni/briefcase-iOS-Xcode-template"` and `template_branch = "alarms"` to the app's iOS configuration.
- On iOS, products are set up in App Store Connect, as non-consumable in-app purchases. An app can only sell the products that belong to its own bundle ID.
- On iOS, purchases belong to the Apple Account that the user is signed in to the App Store with. [`Purchases.restore()`][toga.services.purchases.Purchases.restore] raises an exception if the user cancels signing in.
- On Android, purchases use the Play Store, through the Play Billing library. To use purchases, add `com.android.billingclient:billing:9.2.1` or later to your app's Gradle dependencies. In Briefcase, that's the `build_gradle_dependencies` setting in the app's Android configuration.
- On Android, products are set up in Play Console, as one-time products. An app can only sell the products that belong to its own package name.
- On Android, purchases belong to the Google account that the user is signed in to the Play Store with. If there's no account, or the device doesn't have the Play Store, the store can't be reached.

## Reference

::: toga.services.purchases.Purchases

::: toga.Product

::: toga.Purchase

::: toga.services.purchases.OnPurchaseHandler

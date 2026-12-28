import json
from unittest.mock import Mock

from com.android.billingclient.api import (
    BillingResult,
    ProductDetails,
    Purchase,
    QueryProductDetailsResult,
)
from java.lang import String
from java.util import ArrayList, List

import toga_android.services.purchases
from toga.constants import PurchaseStatus
from toga_android.services.purchases import ResponseCode

from ..app import AppProbe

# The purchase states in the Play Store's own data, which aren't the same as the
# library's PurchaseState constants.
PURCHASED = 0
PENDING = 4


def strings(native):
    """Find the strings in one of the library's parameter objects, which don't have
    public getters."""
    if isinstance(native, List):
        return {string for item in native.toArray() for string in strings(item)}
    found = set()
    for field in native.getClass().getDeclaredFields():
        field.setAccessible(True)
        value = field.get(native)
        if isinstance(value, str):
            found.add(value)
        elif isinstance(value, (List, ProductDetails)):
            found |= strings(value)
    return found


def result(code):
    return (
        BillingResult.newBuilder()
        .setResponseCode(code)
        .setDebugMessage("Simulated answer")
        .build()
    )


class FakeStore:
    """The Play Store, behind the same methods as a BillingClient."""

    def __init__(self):
        self.products = {}
        self.purchases = {}
        self.buying = None
        # The answer to each request that should fail, by method name.
        self.errors = {}

    # BillingClient.Builder

    def newBuilder(self, context):
        return self

    def setListener(self, listener):
        self.listener = listener
        return self

    def enablePendingPurchases(self, params):
        return self

    def build(self):
        return self

    # BillingClient

    def _outcome(self, method):
        return result(self.errors.get(method, ResponseCode.OK))

    def startConnection(self, listener):
        listener.onBillingSetupFinished(self._outcome("startConnection"))

    def queryProductDetailsAsync(self, params, listener):
        details = ArrayList()
        for id in self.products.keys() & strings(params):
            details.add(self.products[id])
        listener.onProductDetailsResponse(
            self._outcome("queryProductDetailsAsync"),
            QueryProductDetailsResult.create(details, ArrayList()),
        )

    def queryPurchasesAsync(self, params, listener):
        listener.onQueryPurchasesResponse(
            self._outcome("queryPurchasesAsync"), self.native_purchases()
        )

    def acknowledgePurchase(self, params, listener):
        outcome = self._outcome("acknowledgePurchase")
        if outcome.getResponseCode() == ResponseCode.OK:
            [token] = self.purchases.keys() & strings(params)
            self.purchases[token]["acknowledged"] = True
        listener.onAcknowledgePurchaseResponse(outcome)

    def launchBillingFlow(self, activity, params):
        outcome = self._outcome("launchBillingFlow")
        if outcome.getResponseCode() == ResponseCode.OK:
            [self.buying] = self.products.keys() & strings(params)
        else:
            # The library reports a failure twice.
            self.listener.onPurchasesUpdated(outcome, None)
        return outcome

    # The store's own data

    def native_purchases(self):
        purchases = ArrayList()
        for purchase in self.purchases.values():
            purchases.add(Purchase(json.dumps(purchase), "signature"))
        return purchases


class PurchasesProbe(AppProbe):
    def __init__(self, monkeypatch, app_probe):
        super().__init__(app_probe.app)
        self.store = FakeStore()
        monkeypatch.setattr(
            toga_android.services.purchases,
            "BillingClient",
            Mock(newBuilder=self.store.newBuilder),
        )

    def sell(self, product):
        """Add a product to the store."""
        details = {
            "productId": product.id,
            "type": "inapp",
            "title": f"{product.title} (Toga Testbed)",
            "name": product.title,
            "description": product.description,
            "oneTimePurchaseOfferDetails": {
                "formattedPrice": product.price,
                "priceAmountMicros": 4990000,
                "priceCurrencyCode": "USD",
                "offerIdToken": "offer-token",
            },
        }
        constructor = ProductDetails.getClass().getDeclaredConstructor(
            String.getClass()
        )
        constructor.setAccessible(True)
        self.store.products[product.id] = constructor.newInstance(json.dumps(details))

    def own(self, product_id, date, *, pending=False):
        """Record a purchase in the store, without confirming it."""
        self.store.purchases[f"token-{product_id}"] = {
            "productId": product_id,
            "purchaseToken": f"token-{product_id}",
            "purchaseTime": round(date.timestamp() * 1000),
            "purchaseState": PENDING if pending else PURCHASED,
            "acknowledged": False,
        }

    def refund(self, product_id):
        del self.store.purchases[f"token-{product_id}"]

    def is_confirmed(self, product_id):
        return self.store.purchases[f"token-{product_id}"]["acknowledged"]

    def fail(self, stage):
        """Make the store fail at "connect", "query" or "confirm"."""
        methods = {
            "connect": ["startConnection"],
            "query": ["queryProductDetailsAsync", "queryPurchasesAsync"],
            "confirm": ["acknowledgePurchase"],
        }[stage]
        self.store.errors = dict.fromkeys(methods, ResponseCode.SERVICE_UNAVAILABLE)

    def already_owned(self):
        """Make the store say the user owns whatever they try to buy."""
        self.store.errors = {"launchBillingFlow": ResponseCode.ITEM_ALREADY_OWNED}

    def return_to_foreground(self):
        self.app.purchases._impl.refresh()

    async def finish_buying(self, product_id, status, date):
        """Answer the store's purchase screen."""
        await self.redraw(
            "Purchase screen is open",
            wait_for=lambda: self.store.buying == product_id,
        )
        self.store.buying = None
        code = {
            PurchaseStatus.CANCELED: ResponseCode.USER_CANCELED,
            PurchaseStatus.FAILED: ResponseCode.ERROR,
        }.get(status, ResponseCode.OK)
        if code == ResponseCode.OK:
            self.own(product_id, date, pending=status == PurchaseStatus.PENDING)
            purchases = self.store.native_purchases()
        else:
            purchases = None
        self.store.listener.onPurchasesUpdated(result(code), purchases)

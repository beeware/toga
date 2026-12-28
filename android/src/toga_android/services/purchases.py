from datetime import UTC, datetime
from functools import partial

from java import dynamic_proxy
from java.util import Arrays

from toga import Product, Purchase
from toga.constants import PurchaseStatus

try:
    from com.android.billingclient.api import (
        AcknowledgePurchaseParams,
        AcknowledgePurchaseResponseListener,
        BillingClient,
        BillingClientStateListener,
        BillingFlowParams,
        PendingPurchasesParams,
        ProductDetailsResponseListener,
        Purchase as NativePurchase,
        PurchasesResponseListener,
        PurchasesUpdatedListener,
        QueryProductDetailsParams,
        QueryPurchasesParams,
    )
except ImportError as exc:  # pragma: no cover
    # Toga only loads this module if the app uses purchases, so apps that don't use them
    # don't need the library. We can't validate that in CI, so it's marked no-cover.
    raise RuntimeError(
        "Unable to import the Play Billing library. Ensure that the Android system "
        "package (com.android.billingclient:billing:9.2.1) is listed in your app's "
        "dependencies."
    ) from exc

INAPP = BillingClient.ProductType.INAPP
ResponseCode = BillingClient.BillingResponseCode


def store_error(outcome):
    return ConnectionError(
        f"The Play Store returned error {outcome.getResponseCode()}: "
        f"{outcome.getDebugMessage()}"
    )


def is_purchased(native):
    return native.getPurchaseState() == NativePurchase.PurchaseState.PURCHASED


def toga_purchase(native):
    """Convert a Play Store purchase into a Toga Purchase."""
    # Toga buys one product at a time.
    product_id = native.getProductsList().get(0).getProductId()
    if not is_purchased(native):
        return Purchase(None, product_id, PurchaseStatus.PENDING, None)
    return Purchase(
        id=native.getPurchaseToken(),
        product_id=product_id,
        status=PurchaseStatus.PURCHASED,
        date=datetime.fromtimestamp(native.getPurchaseTime() / 1000, UTC),
    )


class Listener(
    dynamic_proxy(
        AcknowledgePurchaseResponseListener,
        BillingClientStateListener,
        ProductDetailsResponseListener,
        PurchasesResponseListener,
        PurchasesUpdatedListener,
    )
):
    """Passes the Play Store's answer to a callback."""

    def __init__(self, impl, callback):
        super().__init__()
        self.loop = impl.interface.app.loop
        self.callback = callback

    def _answer(self, *args):
        # The library can call its listeners on any thread.
        self.loop.call_soon_threadsafe(self.callback, *args)

    onAcknowledgePurchaseResponse = _answer
    onBillingSetupFinished = _answer
    onProductDetailsResponse = _answer
    onPurchasesUpdated = _answer
    onQueryPurchasesResponse = _answer

    def onBillingServiceDisconnected(self):  # pragma: no cover
        # The next request connects again.
        pass


class Purchases:
    def __init__(self, interface):
        self.interface = interface
        # The product that the Play Store's purchase screen is open for.
        self._buying = None
        # Requests waiting for a connection to the Play Store, each as a pair of
        # functions: one to make the request, and one to call with an exception.
        self._waiting = []

        self.native = (
            BillingClient.newBuilder(interface.app._impl.native.getApplicationContext())
            .setListener(Listener(self, self._purchases_updated))
            .enablePendingPurchases(
                PendingPurchasesParams.newBuilder().enableOneTimeProducts().build()
            )
            .build()
        )

    ######################################################################
    # Play Store requests
    ######################################################################

    def _connect(self, request, failed):
        """Connect to the Play Store, then make a request."""
        self._waiting.append((request, failed))
        if len(self._waiting) == 1:
            # If the client is already connected, this answers straight away.
            self.native.startConnection(Listener(self, self._connected))

    def _connected(self, outcome):
        waiting, self._waiting = self._waiting, []
        for request, failed in waiting:
            if outcome.getResponseCode() == ResponseCode.OK:
                request()
            else:
                failed(store_error(outcome))

    def _query_purchases(self, found, failed):
        """Ask for every purchase that the user owns, or that's pending."""

        def answered(outcome, purchases):
            if outcome.getResponseCode() == ResponseCode.OK:
                found(purchases.toArray())
            else:
                failed(store_error(outcome))

        params = QueryPurchasesParams.newBuilder().setProductType(INAPP).build()
        self._connect(
            lambda: self.native.queryPurchasesAsync(params, Listener(self, answered)),
            failed,
        )

    def _query_product(self, product_id, found, failed):
        """Ask for the details of a product."""

        def answered(outcome, details):
            if outcome.getResponseCode() != ResponseCode.OK:
                failed(store_error(outcome))
            elif details.getProductDetailsList().isEmpty():
                failed(LookupError(f"The Play Store has no product {product_id!r}"))
            else:
                found(details.getProductDetailsList().get(0))

        product = (
            QueryProductDetailsParams.Product.newBuilder()
            .setProductId(product_id)
            .setProductType(INAPP)
            .build()
        )
        params = (
            QueryProductDetailsParams.newBuilder()
            .setProductList(Arrays.asList(product))
            .build()
        )
        self._connect(
            lambda: self.native.queryProductDetailsAsync(
                params, Listener(self, answered)
            ),
            failed,
        )

    ######################################################################
    # Owned purchases
    ######################################################################

    def _refreshed(self, purchases):
        owned = [purchase for purchase in purchases if is_purchased(purchase)]
        self.interface._refreshed(
            [toga_purchase(purchase) for purchase in owned],
            unconfirmed={
                purchase.getPurchaseToken()
                for purchase in owned
                if not purchase.isAcknowledged()
            },
        )

    def refresh(self):
        # If this fails, Toga's saved copy stands until the next time it's called.
        self._query_purchases(self._refreshed, lambda exc: None)

    def restore(self, result):
        def refreshed(purchases):
            self._refreshed(purchases)
            result.set_result(None)

        self._query_purchases(refreshed, result.set_exception)

    def confirm(self, purchase):
        def failed(exc):
            print(f"Couldn't confirm the purchase of {purchase.product_id!r}: {exc}")

        def answered(outcome):
            if outcome.getResponseCode() != ResponseCode.OK:
                failed(store_error(outcome))

        params = (
            AcknowledgePurchaseParams.newBuilder().setPurchaseToken(purchase.id).build()
        )
        self._connect(
            lambda: self.native.acknowledgePurchase(params, Listener(self, answered)),
            failed,
        )

    ######################################################################
    # Buying products
    ######################################################################

    def product(self, product_id, result):
        def found(details):
            result.set_result(
                Product(
                    id=product_id,
                    # The title includes the name of the app.
                    title=details.getName(),
                    description=details.getDescription(),
                    price=details.getOneTimePurchaseOfferDetails().getFormattedPrice(),
                )
            )

        self._query_product(product_id, found, result.set_exception)

    def buy(self, product_id):
        if self._buying is not None:
            # The Play Store can only show one purchase screen at a time.
            self._not_bought(product_id, PurchaseStatus.FAILED)
            return

        def found(details):
            product = (
                BillingFlowParams.ProductDetailsParams.newBuilder()
                .setProductDetails(details)
                .build()
            )
            outcome = self.native.launchBillingFlow(
                self.interface.app._impl.native,
                BillingFlowParams.newBuilder()
                .setProductDetailsParamsList(Arrays.asList(product))
                .build(),
            )
            if outcome.getResponseCode() != ResponseCode.OK:
                self._purchases_updated(outcome, None)

        def failed(exc):
            self._buying = None
            self._buy_failed(product_id, exc)

        self._buying = product_id
        self._query_product(product_id, found, failed)

    def _not_bought(self, product_id, status):
        self.interface._updated(Purchase(None, product_id, status, None))

    def _buy_failed(self, product_id, exc):
        print(f"Couldn't buy {product_id!r}: {exc}")
        self._not_bought(product_id, PurchaseStatus.FAILED)

    def _purchases_updated(self, outcome, purchases):
        """The purchase screen has closed, or a purchase was made outside the app."""
        code = outcome.getResponseCode()
        if code == ResponseCode.OK:
            for purchase in map(toga_purchase, purchases.toArray()):
                if purchase.product_id == self._buying:
                    self._buying = None
                self.interface._updated(purchase)
            return

        product_id, self._buying = self._buying, None
        if product_id is None:
            # If the purchase screen can't be opened, the library reports the failure
            # to its listener as well as to the caller.
            return

        if code == ResponseCode.USER_CANCELED:
            self._not_bought(product_id, PurchaseStatus.CANCELED)
        elif code == ResponseCode.ITEM_ALREADY_OWNED:
            self._query_purchases(
                partial(self._already_owned, product_id),
                partial(self._buy_failed, product_id),
            )
        else:
            self._buy_failed(product_id, store_error(outcome))

    def _already_owned(self, product_id, purchases):
        for purchase in map(toga_purchase, purchases):
            if purchase.product_id == product_id:
                self.interface._updated(purchase)
                return
        self._buy_failed(product_id, LookupError("the purchase can't be found"))

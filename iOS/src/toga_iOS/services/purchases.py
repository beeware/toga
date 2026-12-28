from datetime import UTC, datetime

from rubicon.objc import Block, objc_id, py_from_ns

from toga import Product, Purchase
from toga.constants import PurchaseStatus

# for classes that need to be monkeypatched for testing
from toga_iOS import libs as iOS


def store_error(error):
    return ConnectionError(f"The App Store returned an error: {error}")


def toga_purchase(details):
    """Convert a purchase described by TogaStoreKit into a Toga Purchase."""
    date = details.get("date")
    return Purchase(
        id=details.get("id"),
        product_id=details["product_id"],
        status=PurchaseStatus[details["status"]],
        date=None if date is None else datetime.fromtimestamp(date, UTC),
    )


class Purchases:
    def __init__(self, interface):
        self.interface = interface

        self.native = iOS.TogaStoreKit
        if self.native is None:  # pragma: no cover
            raise RuntimeError(
                "This app's Xcode project doesn't include Toga's StoreKit class. "
                "Create the project again with a version of Briefcase that adds "
                "native files from packages."
            )
        self.native.setUpdateHandler(self._block(self._updated))

    def _block(self, callback):
        """Create a completion handler that passes its argument to a callback."""
        loop = self.interface.app.loop

        # StoreKit calls this on another thread.
        def answered(value):
            loop.call_soon_threadsafe(callback, py_from_ns(value))

        return Block(answered, None, objc_id)

    def _updated(self, details):
        self.interface._updated(toga_purchase(details))

    def _refreshed(self, purchases):
        # If StoreKit has no record of any purchase, Toga's saved copy stands.
        if purchases is not None:
            self.interface._refreshed(
                [toga_purchase(details) for details in purchases],
                unconfirmed={
                    details["id"] for details in purchases if not details["confirmed"]
                },
            )

    def refresh(self):
        self.native.purchases(self._block(self._refreshed))

    def restore(self, result):
        def synced(error):
            if error is None:
                self.native.purchases(self._block(refreshed))
            else:
                result.set_exception(store_error(error))

        def refreshed(purchases):
            self._refreshed(purchases)
            result.set_result(None)

        self.native.sync(self._block(synced))

    def confirm(self, purchase):
        self.native.confirm(purchase.id)

    def product(self, product_id, result):
        def found(details):
            if details is None:
                result.set_exception(
                    LookupError(f"The App Store has no product {product_id!r}")
                )
            elif "error" in details:
                result.set_exception(store_error(details["error"]))
            else:
                result.set_result(Product(id=product_id, **details))

        self.native.product(product_id, completion=self._block(found))

    def buy(self, product_id):
        def bought(details):
            if "error" in details:
                print(f"Couldn't buy {product_id!r}: {details['error']}")
            self._updated(details)

        self.native.buy(product_id, completion=self._block(bought))

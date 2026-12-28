import pytest
from rubicon.objc import ns_from_py

from toga.constants import PurchaseStatus
from toga_iOS import libs as iOS

from ..app import AppProbe


def answer(completion, value):
    native = ns_from_py(value)
    completion.func(None if native is None else native.ptr)


class FakeStore:
    """The App Store, behind the same methods as TogaStoreKit."""

    def __init__(self):
        self.products = {}
        # The purchases the user owns, or None if StoreKit has no record of any.
        self.owned = None
        # The product that the purchase screen is open for.
        self.buying = None
        self.error = None

    def setUpdateHandler(self, handler):
        self.update_handler = handler

    def purchases(self, completion):
        answer(completion, None if self.owned is None else list(self.owned.values()))

    def sync(self, completion):
        answer(completion, self.error)

    def product(self, id, completion):
        details = {"error": self.error} if self.error else self.products.get(id)
        answer(completion, details)

    def buy(self, id, completion):
        self.buying = id
        self.completion = completion
        if self.error:
            self.finish_buying({"status": "FAILED", "error": self.error})

    def finish_buying(self, details):
        id, self.buying = self.buying, None
        answer(self.completion, {"product_id": id, **details})

    def confirm(self, id):
        for purchase in self.owned.values():
            if purchase["id"] == id:
                purchase["confirmed"] = True


class PurchasesProbe(AppProbe):
    def __init__(self, monkeypatch, app_probe):
        super().__init__(app_probe.app)
        self.store = FakeStore()
        monkeypatch.setattr(iOS, "TogaStoreKit", self.store)

    def sell(self, product):
        """Add a product to the store."""
        self.store.products[product.id] = {
            "title": product.title,
            "description": product.description,
            "price": product.price,
        }

    def own(self, product_id, date, *, pending=False):
        """Record a purchase in the store, without confirming it."""
        # StoreKit doesn't list pending purchases.
        if not pending:
            self.store.owned = (self.store.owned or {}) | {
                product_id: {
                    "id": f"id-{product_id}",
                    "product_id": product_id,
                    "status": "PURCHASED",
                    "date": date.timestamp(),
                    "confirmed": False,
                }
            }

    def refund(self, product_id):
        del self.store.owned[product_id]

    def is_confirmed(self, product_id):
        return self.store.owned[product_id]["confirmed"]

    def fail(self, stage):
        """Make the store fail at "connect", "query" or "confirm"."""
        if stage == "confirm":
            pytest.skip("StoreKit doesn't report whether a purchase was confirmed")
        self.store.error = "Simulated answer"
        if stage == "query":
            self.store.owned = None

    def already_owned(self):
        pytest.skip("StoreKit finds the original purchase itself")

    def return_to_foreground(self):
        scene = self.app.current_window._impl.native.windowScene
        scene.delegate.sceneDidBecomeActive(scene)

    async def finish_buying(self, product_id, status, date):
        """Answer the store's purchase screen."""
        await self.redraw(
            "Purchase screen is open",
            wait_for=lambda: self.store.buying == product_id,
        )
        # Purchases made outside the app are reported separately.
        for purchase in (self.store.owned or {}).values():
            answer(self.store.update_handler, purchase)

        details = {"status": status.name}
        if status == PurchaseStatus.PURCHASED:
            self.own(product_id, date)
            details = self.store.owned[product_id]
        elif status == PurchaseStatus.FAILED:
            details["error"] = "Simulated answer"
        self.store.finish_buying(details)

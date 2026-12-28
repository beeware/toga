from __future__ import annotations

import json
import sys
from dataclasses import dataclass, replace
from datetime import datetime
from typing import TYPE_CHECKING, Any, Protocol

from toga.constants import PurchaseStatus
from toga.handlers import AsyncResult, wrapped_handler
from toga.platform import get_factory

if TYPE_CHECKING:
    from toga.app import App


class ProductResult(AsyncResult):
    RESULT_TYPE = "product"


class PurchaseResult(AsyncResult):
    RESULT_TYPE = "purchase"


class RestoreResult(AsyncResult):
    RESULT_TYPE = "restore"


@dataclass(frozen=True)
class Product:
    """Something the app sells, as described by the store."""

    id: str
    """The product's ID, as set up in the store."""

    title: str
    """The product's name."""

    description: str
    """The product's description."""

    price: str
    """The product's price, formatted for the user's country; for example, `"$4.99"`."""


@dataclass(frozen=True)
class Purchase:
    """What happened when the user bought, or tried to buy, a product."""

    id: str | None
    """The store's ID for the purchase, or None if nothing has been bought."""

    product_id: str
    """The ID of the product."""

    status: PurchaseStatus
    """The status of the purchase."""

    date: datetime | None
    """The moment of the purchase, as a timezone-aware datetime in UTC, or None if
    nothing has been bought."""


class OnPurchaseHandler(Protocol):
    def __call__(self, service: Purchases, purchase: Purchase, **kwargs: Any) -> object:
        """A handler to invoke when the status of a purchase changes.

        :param service: The purchases service that the purchase belongs to.
        :param purchase: The purchase, with its new status.
        :param kwargs: Ensures compatibility with arguments added in future versions.
        """


class Purchases:
    def __init__(self, app: App):
        # Look up the backend first, so a platform without purchases raises
        # NotImplementedError before anything on disk is touched.
        impl_class = get_factory().Purchases

        self._app = app
        self._on_purchase: OnPurchaseHandler | None = None
        # The saved copy of the purchases the user owns, by purchase ID.
        self._path = app.paths.data / "toga" / "purchases.json"
        self._owned = self._load()
        # Calls to buy() waiting for the store to answer, by product ID.
        self._buying: dict[str, PurchaseResult] = {}
        # The IDs of the completed purchases that the handler has been called for since
        # the app started.
        self._reported: set[str] = set()

        self._impl = impl_class(self)
        self._impl.refresh()

    @property
    def app(self) -> App:
        """The app with which the purchases are associated."""
        return self._app

    @property
    def on_purchase(self) -> OnPurchaseHandler:
        """The handler to invoke when the status of a purchase changes.

        This is [`App.on_purchase`][toga.App.on_purchase], unless it's set to a
        different handler. Set it to `None` to use `App.on_purchase` again.
        """
        if self._on_purchase is None:
            return self.app.on_purchase
        return self._on_purchase

    @on_purchase.setter
    def on_purchase(self, handler: OnPurchaseHandler | None) -> None:
        self._on_purchase = handler

    def owns(self, product_id: str) -> bool:
        """Does the user own a product?

        This answers straight away, from a copy that Toga saves on the device, so it
        works offline. Toga updates the copy each time it hears from the store.

        :param product_id: The ID of the product.
        """
        return any(
            purchase.product_id == product_id for purchase in self._owned.values()
        )

    def product(self, product_id: str) -> ProductResult:
        """Get the details of a product from the store.

        **This is an asynchronous method**. If you invoke this method in synchronous
        context, it will start the process of asking the store, but will return
        *immediately*. The return value can be awaited in an asynchronous context, but
        cannot be used directly.

        :param product_id: The ID of the product.
        :returns: An asynchronous result; when awaited, returns the
            [`toga.Product`][].
        :raises LookupError: If the store doesn't have a product with that ID.
        :raises ConnectionError: If the store can't be reached.
        """
        result = ProductResult()
        self._impl.product(product_id, result)
        return result

    def buy(self, product_id: str) -> PurchaseResult:
        """Ask the user to buy a product, using the store's own purchase screen.

        [`on_purchase`][toga.services.purchases.Purchases.on_purchase] is also called
        with the result. If the user is already being asked to buy the product, this
        waits for that answer, instead of asking again. If they're being asked to buy a
        different product, the purchase fails.

        **This is an asynchronous method**. If you invoke this method in synchronous
        context, it will start the process of buying the product, but will return
        *immediately*. The return value can be awaited in an asynchronous context, but
        cannot be used directly.

        :param product_id: The ID of the product.
        :returns: An asynchronous result; when awaited, returns a
            [`toga.Purchase`][]. This doesn't raise an exception if the user cancels, or
            the purchase fails; check the purchase's status.
        """
        if product_id in self._buying:
            return self._buying[product_id]

        busy = bool(self._buying)
        result = PurchaseResult()
        self._buying[product_id] = result
        if busy:
            # A store can only show one purchase screen at a time.
            self._updated(Purchase(None, product_id, PurchaseStatus.FAILED, None))
        else:
            self._impl.buy(product_id)
        return result

    def restore(self) -> RestoreResult:
        """Ask the store again for everything the user has bought.

        Toga already checks with the store by itself, so most users never need this.
        Apple expects apps to have a button for it, and it may ask the user to sign in,
        so only call it when the user presses that button.

        **This is an asynchronous method**. If you invoke this method in synchronous
        context, it will start the process of asking the store, but will return
        *immediately*. The return value can be awaited in an asynchronous context, but
        cannot be used directly.

        :returns: An asynchronous result; when awaited, returns None once
            [`owns()`][toga.services.purchases.Purchases.owns] is up to date.
        :raises ConnectionError: If the store can't be reached.
        """
        result = RestoreResult()
        self._impl.restore(result)
        return result

    ######################################################################
    # Saved copy
    ######################################################################

    def _load(self) -> dict[str, Purchase]:
        try:
            saved = json.loads(self._path.read_text(encoding="utf-8"))
            return {
                purchase["id"]: Purchase(
                    id=purchase["id"],
                    product_id=purchase["product_id"],
                    status=PurchaseStatus.PURCHASED,
                    date=datetime.fromisoformat(purchase["date"]),
                )
                for purchase in saved
            }
        except FileNotFoundError:
            return {}
        except Exception as exc:
            # The store has the original, so the next check replaces this copy.
            print(
                f"WARNING: Toga couldn't read its saved purchases ({exc}).",
                file=sys.stderr,
            )
            return {}

    def _save(self) -> None:
        saved = [
            {
                "id": purchase.id,
                "product_id": purchase.product_id,
                "date": purchase.date.isoformat(),
            }
            for purchase in self._owned.values()
        ]
        # Write to a temporary file, then rename it, so a crash can't leave a
        # partly written file.
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self._path.with_name("purchases.json.tmp")
        temporary.write_text(json.dumps(saved), encoding="utf-8")
        temporary.replace(self._path)

    ######################################################################
    # Backend callbacks
    ######################################################################

    def _refreshed(self, purchases: list[Purchase], unconfirmed: set[str]) -> None:
        """The store has listed what the user owns.

        If the store can't be reached, the backend doesn't call this, so the saved copy
        stands.

        :param purchases: Every purchase the user owns.
        :param unconfirmed: The IDs of the purchases that haven't been confirmed.
        """
        before = self._owned
        self._owned = {purchase.id: purchase for purchase in purchases}
        self._save()

        changes = [
            replace(purchase, status=PurchaseStatus.REVOKED)
            for id, purchase in before.items()
            if id not in self._owned
        ] + [
            purchase
            for id, purchase in self._owned.items()
            if id not in before or id in unconfirmed
        ]
        for purchase in changes:
            self._report(purchase)

    def _updated(self, purchase: Purchase) -> None:
        """The store has reported a change to one purchase, whether or not it came from
        `buy()`."""
        if purchase.status == PurchaseStatus.PURCHASED:
            self._owned[purchase.id] = purchase
            self._save()
        elif purchase.status == PurchaseStatus.REVOKED:
            if self._owned.pop(purchase.id, None) is None:
                return
            self._save()
        self._report(purchase)

    def _report(self, purchase: Purchase) -> None:
        """Give a purchase to the call to `buy()` that's waiting for it, if there is
        one, and to the handler."""
        if purchase.status == PurchaseStatus.REVOKED:
            # The store can reverse a refund, which brings back the same purchase.
            self._reported.discard(purchase.id)
        else:
            result = self._buying.pop(purchase.product_id, None)
            if result is not None:
                result.set_result(purchase)

        if purchase.status == PurchaseStatus.PURCHASED:
            # The store can report the same purchase in more than one way.
            if purchase.id in self._reported:
                return
            self._reported.add(purchase.id)

        def confirm(service, result, purchase):
            if purchase.status == PurchaseStatus.PURCHASED:
                self._impl.confirm(purchase)

        # The cleanup method only runs if the handler finishes without an error. If a
        # purchase isn't confirmed, the store reports it again the next time the app
        # starts.
        wrapped_handler(self, self.on_purchase, cleanup=confirm)(purchase=purchase)

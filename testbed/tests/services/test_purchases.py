from dataclasses import replace
from datetime import UTC, datetime
from importlib import import_module

import pytest

import toga
from toga.constants import PurchaseStatus

if toga.platform.current_platform not in {"android", "iOS"}:
    pytest.skip(
        "Purchases aren't implemented on this platform", allow_module_level=True
    )

HISTORY = toga.Product("history", "History", "See past entries.", "$4.99")
DATE = datetime(2030, 1, 1, 12, 0, tzinfo=UTC)


def reset_purchases(app):
    """Discard the purchases service and its saved copy."""
    try:
        del app._purchases
    except AttributeError:
        pass
    (app.paths.data / "toga/purchases.json").unlink(missing_ok=True)


@pytest.fixture
async def purchases_probe(monkeypatch, app, app_probe):
    reset_purchases(app)
    module = import_module("tests_backend.services.purchases")
    probe = module.PurchasesProbe(monkeypatch, app_probe)
    probe.sell(HISTORY)
    yield probe
    reset_purchases(app)


@pytest.fixture
def reported(app, purchases_probe):
    """The purchases given to the handler."""
    reported = []
    app.purchases.on_purchase = lambda service, purchase, **kwargs: reported.append(
        purchase
    )
    return reported


@pytest.mark.parametrize(
    "status",
    [
        PurchaseStatus.PURCHASED,
        PurchaseStatus.PENDING,
        PurchaseStatus.CANCELED,
        PurchaseStatus.FAILED,
    ],
)
async def test_buy(app, purchases_probe, reported, status):
    """The user can answer the store's purchase screen."""
    result = app.purchases.buy("history")
    await purchases_probe.finish_buying("history", status, DATE)
    purchase = await result

    assert purchase.product_id == "history"
    assert purchase.status == status
    assert reported == [purchase]
    if status == PurchaseStatus.PURCHASED:
        assert purchase.id is not None
        assert purchase.date == DATE
        assert app.purchases.owns("history")
        await purchases_probe.redraw(
            "Purchase has been confirmed",
            wait_for=lambda: purchases_probe.is_confirmed("history"),
        )
        assert purchases_probe.is_confirmed("history")
    else:
        assert purchase.id is None
        assert purchase.date is None
        assert not app.purchases.owns("history")


async def test_buy_two_products(app, purchases_probe):
    """Only one product can be bought at a time in the app."""
    first = app.purchases.buy("history")
    second = await app.purchases.buy("themes")
    assert second.product_id == "themes"
    assert second.status == PurchaseStatus.FAILED

    # The other product can still be bought outside the app.
    purchases_probe.own("themes", DATE)
    await purchases_probe.finish_buying("history", PurchaseStatus.PURCHASED, DATE)
    assert (await first).status == PurchaseStatus.PURCHASED
    assert app.purchases.owns("history")
    assert app.purchases.owns("themes")


@pytest.mark.parametrize("found", [True, False])
async def test_already_owned(app, purchases_probe, reported, found):
    """Buying a product the user already owns finds the original purchase."""
    purchases_probe.already_owned()
    purchases_probe.own("history" if found else "themes", DATE)

    purchase = await app.purchases.buy("history")

    assert purchase.status == (
        PurchaseStatus.PURCHASED if found else PurchaseStatus.FAILED
    )
    assert reported == [purchase]
    assert app.purchases.owns("history") == found


async def test_refresh(app, purchases_probe, reported):
    """Changes made outside the app are found when it returns to the foreground."""
    purchases_probe.own("history", DATE, pending=True)
    purchases_probe.return_to_foreground()
    await purchases_probe.redraw("Purchase is pending", delay=0.2)
    assert not app.purchases.owns("history")
    assert reported == []

    purchases_probe.own("history", DATE)
    purchases_probe.return_to_foreground()
    await purchases_probe.redraw(
        "Purchase has been approved",
        wait_for=lambda: purchases_probe.is_confirmed("history"),
    )
    assert app.purchases.owns("history")
    assert purchases_probe.is_confirmed("history")

    purchases_probe.refund("history")
    purchases_probe.return_to_foreground()
    await purchases_probe.redraw(
        "Purchase has been refunded",
        wait_for=lambda: not app.purchases.owns("history"),
    )
    assert not app.purchases.owns("history")

    [purchased, revoked] = reported
    assert purchased.status == PurchaseStatus.PURCHASED
    assert revoked == replace(purchased, status=PurchaseStatus.REVOKED)


async def test_product(app, purchases_probe):
    """Product details come from the store."""
    assert await app.purchases.product("history") == HISTORY

    with pytest.raises(LookupError, match=r"themes"):
        await app.purchases.product("themes")


async def test_restore(app, purchases_probe):
    """Purchases can be restored, and are confirmed even if they're already saved."""
    purchases_probe.own("history", DATE)
    await app.purchases.restore()
    assert app.purchases.owns("history")

    # The app starts again, before the store was told about the first confirmation.
    del app._purchases
    purchases_probe.own("history", DATE)
    await app.purchases.restore()
    await purchases_probe.redraw(
        "Purchase has been confirmed",
        wait_for=lambda: purchases_probe.is_confirmed("history"),
    )
    assert purchases_probe.is_confirmed("history")


@pytest.mark.parametrize("stage", ["connect", "query"])
async def test_store_unavailable(app, purchases_probe, stage):
    """If the store can't be reached, requests fail, and the saved copy stands."""
    purchases_probe.own("history", DATE)
    await app.purchases.restore()
    purchases_probe.fail(stage)

    with pytest.raises(ConnectionError):
        await app.purchases.product("history")
    with pytest.raises(ConnectionError):
        await app.purchases.restore()
    assert (await app.purchases.buy("history")).status == PurchaseStatus.FAILED

    purchases_probe.return_to_foreground()
    await purchases_probe.redraw("Store has been checked", delay=0.2)
    assert app.purchases.owns("history")


async def test_confirm_failure(app, purchases_probe, capsys):
    """If a purchase can't be confirmed, the user still owns the product."""
    purchases_probe.fail("confirm")
    purchases_probe.own("history", DATE)

    await app.purchases.restore()
    await purchases_probe.redraw("Purchase couldn't be confirmed", delay=0.2)

    assert app.purchases.owns("history")
    assert not purchases_probe.is_confirmed("history")
    assert "Couldn't confirm the purchase of 'history'" in capsys.readouterr().out

import asyncio
from dataclasses import replace
from datetime import UTC, datetime

import pytest

import toga
from toga.constants import PurchaseStatus
from toga_dummy.utils import (
    EventLog,
    assert_action_not_performed,
    assert_action_performed,
    assert_action_performed_with,
)

HISTORY = toga.Purchase(
    id="purchase-1",
    product_id="history",
    status=PurchaseStatus.PURCHASED,
    date=datetime(2030, 1, 1, 12, 0, tzinfo=UTC),
)
REFUNDED = replace(HISTORY, status=PurchaseStatus.REVOKED)


@pytest.fixture
def reported(app):
    """The purchases given to App.on_purchase."""
    reported = []

    def on_purchase(service, purchase, **kwargs):
        assert service is app.purchases
        reported.append(purchase)

    app.on_purchase = on_purchase
    return reported


def relaunch(app):
    """Simulate the app being closed and started again."""
    del app._purchases
    EventLog.reset()


@pytest.mark.parametrize(
    "purchase, owned",
    [
        (HISTORY, True),
        (toga.Purchase(None, "history", PurchaseStatus.PENDING, None), False),
        (toga.Purchase(None, "history", PurchaseStatus.CANCELED, None), False),
        (toga.Purchase(None, "history", PurchaseStatus.FAILED, None), False),
    ],
)
async def test_buy(app, reported, purchase, owned):
    """The result of buying a product goes to the caller and the handler. Only a
    completed purchase is owned, and confirmed with the store."""
    first = app.purchases.buy("history")
    assert_action_performed_with(app.purchases, "buy", product_id="history")

    # Buying the product again waits for the same answer.
    EventLog.reset()
    second = app.purchases.buy("history")
    assert_action_not_performed(app.purchases, "buy")

    app.purchases._impl.simulate_updated(purchase)

    assert await first == await second == purchase
    assert reported == [purchase]
    assert app.purchases.owns("history") == owned
    assert not app.purchases.owns("other")
    if owned:
        assert_action_performed_with(app.purchases, "confirm", purchase=purchase)
    else:
        assert_action_not_performed(app.purchases, "confirm")

    # The product can be bought again once the store has answered.
    app.purchases.buy("history")
    assert_action_performed(app.purchases, "buy")


async def test_saved_copy(app, reported):
    """What the user owns is saved, and the handler is only called when the store's
    answer is different."""
    # On a new device, the store reports a purchase that isn't saved yet.
    assert not app.purchases.owns("history")
    assert_action_performed(app.purchases, "refresh")
    app.purchases._impl.simulate_refreshed(HISTORY)
    assert app.purchases.owns("history")
    assert reported == [HISTORY]

    # The next time the app starts, the product is owned before the store answers.
    relaunch(app)
    reported.clear()
    assert app.purchases.owns("history")
    assert_action_performed(app.purchases, "refresh")
    app.purchases._impl.simulate_refreshed(HISTORY)
    assert reported == []

    # The purchase is refunded while the app is closed. A buy() that's in progress
    # still waits for its own answer.
    relaunch(app)
    result = app.purchases.buy("history")
    app.purchases._impl.simulate_refreshed()
    assert not app.purchases.owns("history")
    assert reported == [REFUNDED]
    assert not result.future.done()

    relaunch(app)
    assert not app.purchases.owns("history")


async def test_buy_two_products(app, reported):
    """Only one product can be bought at a time."""
    first = app.purchases.buy("history")
    EventLog.reset()
    failed = toga.Purchase(None, "themes", PurchaseStatus.FAILED, None)

    assert await app.purchases.buy("themes") == failed

    assert_action_not_performed(app.purchases, "buy")
    assert reported == [failed]
    app.purchases._impl.simulate_updated(HISTORY)
    assert await first == HISTORY


async def test_refund(app, reported):
    """A refund can be reported, and reversed, while the app is running."""
    app.purchases._impl.simulate_updated(HISTORY)
    app.purchases._impl.simulate_updated(REFUNDED)
    assert not app.purchases.owns("history")

    # The store can report the same refund twice.
    app.purchases._impl.simulate_updated(REFUNDED)
    app.purchases._impl.simulate_updated(HISTORY)

    assert app.purchases.owns("history")
    assert reported == [HISTORY, REFUNDED, HISTORY]


@pytest.mark.parametrize("is_async", [True, False])
async def test_failed_handler(app, capsys, is_async):
    """If the handler fails, the purchase isn't confirmed, and is reported again the
    next time the app starts."""
    calls = []

    def handler(service, purchase, **kwargs):
        calls.append(purchase)
        if len(calls) == 1:
            raise RuntimeError("Couldn't save")

    async def async_handler(service, purchase, **kwargs):
        handler(service, purchase)

    app.on_purchase = async_handler if is_async else handler

    app.purchases._impl.simulate_updated(HISTORY)
    await asyncio.sleep(0)
    assert calls == [HISTORY]
    assert "Couldn't save" in capsys.readouterr().err

    # The store lists the purchase again when the app returns to the foreground.
    app.purchases._impl.simulate_refreshed(HISTORY, unconfirmed={HISTORY.id})
    await asyncio.sleep(0)
    assert calls == [HISTORY]
    assert_action_not_performed(app.purchases, "confirm")

    relaunch(app)
    app.purchases._impl.simulate_refreshed(HISTORY, unconfirmed={HISTORY.id})
    await asyncio.sleep(0)
    assert calls == [HISTORY, HISTORY]
    assert_action_performed_with(app.purchases, "confirm", purchase=HISTORY)


async def test_unreadable_copy(app, capsys):
    """If the saved copy can't be read, it's replaced by the store's next answer."""
    path = app.paths.data / "toga/purchases.json"
    path.parent.mkdir(parents=True)
    path.write_text("not JSON", encoding="utf-8")

    assert not app.purchases.owns("history")
    assert "couldn't read its saved purchases" in capsys.readouterr().err

    app.purchases._impl.simulate_refreshed(HISTORY)
    relaunch(app)
    assert app.purchases.owns("history")


async def test_product(app):
    """A product's details come from the store."""
    history = toga.Product("history", "History", "See past entries.", "$4.99")
    app.purchases._impl.products["history"] = history

    assert await app.purchases.product("history") == history


async def test_restore(app):
    """The store can be asked again for what the user owns."""
    await app.purchases.restore()

    assert_action_performed(app.purchases, "restore")


async def test_handlers(monkeypatch, tmp_path):
    """App.on_purchase can be set in the App constructor, and replaced on the
    service."""
    monkeypatch.setenv("TOGA_DUMMY_HOME", str(tmp_path))
    calls = []
    app = toga.App(
        "Test App",
        "org.beeware.toga.test-app",
        startup=lambda app: toga.Box(),
        on_purchase=lambda service, purchase, **kwargs: calls.append("app"),
    )
    assert app.purchases.app is app
    canceled = toga.Purchase(None, "history", PurchaseStatus.CANCELED, None)

    app.purchases._impl.simulate_updated(canceled)
    app.purchases.on_purchase = lambda service, purchase, **kwargs: calls.append(
        "service"
    )
    app.purchases._impl.simulate_updated(canceled)
    app.purchases.on_purchase = None
    app.purchases._impl.simulate_updated(canceled)

    assert calls == ["app", "service", "app"]

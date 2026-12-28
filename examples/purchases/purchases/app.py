from datetime import datetime

import toga
from toga.constants import COLUMN

# This has to match the product's ID in the store.
PRODUCT_ID = "history"


class PurchasesApp(toga.App):
    def startup(self):
        self.owned = toga.Label("", margin=5)
        self.log = toga.MultilineTextInput(readonly=True, flex=1, margin=5)

        self.main_window = toga.MainWindow()
        self.main_window.content = toga.Box(
            children=[
                self.owned,
                toga.Button("Get product", on_press=self.get_product, margin=5),
                toga.Button("Buy", on_press=self.buy, margin=5),
                toga.Button("Restore purchases", on_press=self.restore, margin=5),
                self.log,
            ],
            direction=COLUMN,
        )

        self.show_owned()
        self.main_window.show()

    def show_owned(self):
        self.owned.text = f"Owned: {'yes' if self.purchases.owns(PRODUCT_ID) else 'no'}"

    def write(self, message):
        self.log.value += f"{datetime.now():%H:%M:%S} {message}\n"
        self.log.scroll_to_bottom()

    async def get_product(self, widget, **kwargs):
        try:
            product = await self.purchases.product(PRODUCT_ID)
        except (ConnectionError, LookupError) as exc:
            self.write(f"product: {exc!r}")
        else:
            self.write(f"product: {product.title}, {product.price}")

    async def buy(self, widget, **kwargs):
        purchase = await self.purchases.buy(PRODUCT_ID)
        self.write(f"buy: {purchase.status.name}")

    async def restore(self, widget, **kwargs):
        try:
            await self.purchases.restore()
        except ConnectionError as exc:
            self.write(f"restore: {exc!r}")
        else:
            self.write("restore: finished")

    def on_purchase(self, service, purchase, **kwargs):
        self.write(f"on_purchase: {purchase.product_id} {purchase.status.name}")
        self.show_owned()


def main():
    return PurchasesApp("Purchases Demo", "org.beeware.toga.examples.purchases")


if __name__ == "__main__":
    main().main_loop()

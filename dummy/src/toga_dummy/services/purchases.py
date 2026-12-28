from ..utils import LoggedObject


class Purchases(LoggedObject):
    def __init__(self, interface):
        super().__init__()
        self.interface = interface

        # The products in the simulated store, by ID.
        self.products = {}

    def refresh(self):
        self._action("refresh")

    def product(self, product_id, result):
        self._action("get product", product_id=product_id)
        result.set_result(self.products[product_id])

    def buy(self, product_id):
        self._action("buy", product_id=product_id)

    def restore(self, result):
        self._action("restore")
        result.set_result(None)

    def confirm(self, purchase):
        self._action("confirm", purchase=purchase)

    ######################################################################
    # Simulated store events
    ######################################################################

    def simulate_refreshed(self, *purchases, unconfirmed=()):
        """The store lists what the user owns."""
        self.interface._refreshed(list(purchases), set(unconfirmed))

    def simulate_updated(self, purchase):
        """The store reports a change to one purchase."""
        self.interface._updated(purchase)

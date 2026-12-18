from ..utils import LoggedObject


class Push(LoggedObject):
    def __init__(self, interface):
        super().__init__()
        self.interface = interface

    def register(self):
        self._action("register")

    ######################################################################
    # Simulated platform events
    ######################################################################

    def simulate_registered(self, token):
        """The platform registers the app, and gives it a token."""
        self.interface._registered(token)

    def simulate_registration_failed(self, message):
        """The platform can't register the app."""
        self.interface._registration_failed(RuntimeError(message))

    def simulate_received(self, message, delivery):
        """A push message reaches the app."""
        self.interface._received(message, delivery)

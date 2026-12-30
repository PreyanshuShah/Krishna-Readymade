"""Payment gateway abstraction prepared for future live integrations.

Only Cash on Delivery (COD) is currently active. eSewa and Khalti gateways
raise NotImplementedError until official credentials and server-side
verification flows are implemented and tested.
"""


class PaymentGateway:
    code = ""
    label = ""
    is_enabled = False

    def initiate_payment(self, order):
        raise NotImplementedError(f"{self.label} integration is not enabled yet.")

    def verify_payment(self, order, payload):
        raise NotImplementedError(f"{self.label} verification is not enabled yet.")


class CashOnDeliveryGateway(PaymentGateway):
    code = "cod"
    label = "Cash on Delivery"
    is_enabled = True

    def initiate_payment(self, order):
        return {"status": "pending", "method": self.code, "redirect_url": None}

    def verify_payment(self, order, payload):
        return {"status": order.payment_status, "verified": False}


class EsewaGateway(PaymentGateway):
    code = "esewa"
    label = "eSewa"
    is_enabled = False


class KhaltiGateway(PaymentGateway):
    code = "khalti"
    label = "Khalti"
    is_enabled = False


GATEWAYS = {
    "cod": CashOnDeliveryGateway(),
    "esewa": EsewaGateway(),
    "khalti": KhaltiGateway(),
}


def get_payment_gateway(method_code):
    return GATEWAYS.get(method_code)

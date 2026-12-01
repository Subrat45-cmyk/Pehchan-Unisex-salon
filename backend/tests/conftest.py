"""
Pytest configuration for Pehchan Unisex Salon test suite.
Prevents automated test runs from loading live .env gateway/API secrets
and dispatching real WhatsApp messages to real customer/owner phone numbers.
"""

import os

os.environ["PYTEST_RUNNING"] = "1"
for _var in (
    "WHATSAPP_GATEWAY_URL",
    "ULTRAMSG_INSTANCE_ID",
    "ULTRAMSG_TOKEN",
    "WHATSAPP_ACCESS_TOKEN",
    "WHATSAPP_PHONE_NUMBER_ID",
):
    os.environ[_var] = ""

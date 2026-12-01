import logging

from twilio.rest import Client

from .config import settings

logger = logging.getLogger("notifications")
_client: Client | None = None


def _get_client() -> Client | None:
    global _client
    if not (settings.twilio_account_sid and settings.twilio_auth_token):
        return None
    if _client is None:
        _client = Client(settings.twilio_account_sid, settings.twilio_auth_token)
    return _client


def send_alert(to_phone: str, body: str, channel: str = "sms") -> bool:
    """Send an SMS or WhatsApp message via Twilio.

    With no Twilio credentials configured, runs in dry-run mode (logs only),
    so the whole system can be demoed without a Twilio account.
    """
    client = _get_client()
    if client is None:
        logger.info("[DRY-RUN %s] to=%s | %s", channel, to_phone, body)
        return True

    try:
        if channel == "whatsapp":
            sender, receiver = settings.twilio_whatsapp_from, f"whatsapp:{to_phone}"
        else:
            sender, receiver = settings.twilio_sms_from, to_phone
        msg = client.messages.create(body=body, from_=sender, to=receiver)
        logger.info("Sent %s to %s (sid=%s)", channel, to_phone, msg.sid)
        return True
    except Exception:
        logger.exception("Twilio send failed for %s", to_phone)
        return False

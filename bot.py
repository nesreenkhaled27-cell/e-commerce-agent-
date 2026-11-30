"""WhatsApp entry point powered by Neonize."""
from __future__ import annotations

import logging
import os
import re
from pathlib import Path

from dotenv import load_dotenv
from neonize import extract_text
from neonize.client import NewClient
from neonize.events import ConnectedEv, MessageEv

from agent import handle_message

load_dotenv()
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("codemz.whatsapp")

BASE_DIR = Path(__file__).resolve().parent
SESSION_FILE = BASE_DIR / "whatsapp_session.db"
client = NewClient(str(SESSION_FILE))


def _phone_from_event(event: MessageEv) -> str:
    """Extract the sender's phone identifier from a one-to-one WhatsApp event."""
    source = event.Info.MessageSource
    jid = getattr(source, "Sender", None) or getattr(source, "Chat", None)
    raw = str(getattr(jid, "User", "") or jid or "")
    raw = raw.split("@", 1)[0].split(":", 1)[0]
    return re.sub(r"\D", "", raw)


@client.event(ConnectedEv)
def on_connected(_: NewClient, __: ConnectedEv) -> None:
    logger.info("WhatsApp connection is ready.")
@client.event(MessageEv)
def on_message(active_client: NewClient, event: MessageEv) -> None:
    """Handle incoming text messages and send the agent's reply to that chat."""
    if event.Info.MessageSource.IsGroup:
        return

    if event.Info.MessageSource.IsFromMe:
        return

    try:
        text = (extract_text(event.Message) or "").strip()
        if not text:
            return
        phone = _phone_from_event(event)
        if not phone:
            logger.warning("Ignoring a message with no usable sender identifier.")
            return
        logger.info("Incoming message received from a WhatsApp customer.")
        answer = handle_message(phone, text)
        active_client.reply_message(answer, event)
    except Exception:
        logger.exception("Failed to process an incoming WhatsApp message.")
        try:
            active_client.reply_message(
                "Sorry, I couldn't process your message right now. Please try again.", event
            )
        except Exception:
            logger.exception("Could not send the fallback WhatsApp response.")

if __name__ == "__main__":
    logger.info("Starting WhatsApp client. Scan the QR code in the terminal if prompted.")
    client.connect()
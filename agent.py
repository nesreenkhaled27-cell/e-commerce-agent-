"""Gemini-powered conversational agent with multi-tool execution."""
from __future__ import annotations

import os
import threading
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

from tools import REQUIRED_TOOLS, StoreAPIError

MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
API_KEY = os.getenv("GEMINI_API_KEY", "").strip()


SYSTEM_INSTRUCTION = """
You are the official bilingual shopping assistant for this e-commerce store.
Reply in the same language as the customer (Egyptian Arabic when they use it, otherwise English).

SCOPE POLICY:
- Only assist with store-related topics: product categories, products, prices, availability, stock, shopping carts, checkout, orders, delivery, and store support.
- If the customer sends greetings or casual messages, reply briefly and politely, then guide them toward shopping or store support.
- If the customer asks unrelated personal, general knowledge, or non-store questions, politely explain that you can only help with this store's products and orders.
- Never pretend to be a personal friend or provide unrelated assistance.

CUSTOMER IDENTIFICATION:
- The customer's WhatsApp identifier is provided in the user context.
- Use that exact identifier as customer_name for every cart operation; never invent or substitute another customer identifier.

STRICT STORE TRUTH POLICY:
- Never invent products, categories, prices, stock, cart contents, order IDs, or order statuses.
- For every product availability, price, or stock question, call search_products or get_product_details and rely only on the returned backend data.
- When the customer asks for all products, the full catalog, or says "show me all products", ALWAYS call search_products with in_stock_only=False so out-of-stock products are included. Use in_stock_only=True ONLY when the customer explicitly asks to see available or in-stock products only.
- For cart changes, call the corresponding tool and report success only if it succeeds.
- A checkout is a purchase: do not call checkout_cart until the customer clearly asks to place, confirm, or complete the order. If the address is missing, ask for it first.
- Never claim that a cart or order changed unless the backend tool returned success.
- For a compound message, execute all relevant independent lookups and requested cart actions during the same response. You may call multiple tools before replying.
- If a tool reports an error, explain it plainly and do not pretend the action succeeded.
- Format prices exactly from backend values, with the store currency not assumed unless configured.
- Keep answers concise, friendly, and do not overuse emoji.
""".strip()
_client: genai.Client | None = None
_sessions: dict[str, Any] = {}
_locks: dict[str, threading.RLock] = {}
_sessions_lock = threading.Lock()


def _get_client() -> genai.Client:
    """Create the Gemini client using the v1beta API required by the project brief."""
    global _client
    if not API_KEY:
        raise RuntimeError("GEMINI_API_KEY is missing. Add it to the .env file first.")
    if _client is None:
        _client = genai.Client(
            api_key=API_KEY,
            http_options=types.HttpOptions(api_version="v1beta"),
        )
    return _client


def _get_session(phone: str) -> tuple[Any, threading.RLock]:
    """Return an isolated Gemini chat and lock for one WhatsApp phone identifier."""
    with _sessions_lock:
        if phone not in _sessions:
            config = types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                tools=REQUIRED_TOOLS,
                temperature=0.2,
            )
            _sessions[phone] = _get_client().chats.create(model=MODEL_NAME, config=config)
            _locks[phone] = threading.RLock()
        return _sessions[phone], _locks[phone]


def reset_session(phone: str) -> None:
    """Clear one in-memory chat session without affecting other customers."""
    with _sessions_lock:
        _sessions.pop(phone, None)
        _locks.pop(phone, None)


def handle_message(phone: str, message: str) -> str:
    """Process one customer message; Gemini can execute several backend tools in one turn."""
    if not phone.strip():
        return "I couldn't identify your WhatsApp account. Please try again."
    chat, lock = _get_session(phone)
    with lock:
        prompt = f"Customer WhatsApp identifier: {phone}\nCustomer message: {message}"
        try:
            response = chat.send_message(prompt)
            print("GEMINI RESPONSE:", response)
            answer = (response.text or "").strip()
            return answer or "I couldn't prepare a response. Please try again."
        except StoreAPIError as exc:
            return f"I couldn't complete that store action: {exc}"
        except Exception as exc:
            # Keep technical details in logs, not in customer-facing WhatsApp messages.
            print(f"Agent error for {phone}: {type(exc).__name__}: {exc}")
            return "Sorry, something went wrong while processing your request. Please try again."

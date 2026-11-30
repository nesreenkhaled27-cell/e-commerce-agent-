"""Terminal simulator for testing the agent without connecting WhatsApp."""
from __future__ import annotations

from dotenv import load_dotenv

from agent import handle_message, reset_session


def main() -> None:
    load_dotenv()
    phone = input("Customer phone/WhatsApp ID (digits only): ").strip()
    if not phone:
        print("A customer identifier is required.")
        return
    print("Chat simulator started. Type /exit to quit or /reset to clear this chat.\n")
    while True:
        try:
            message = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break
        if message.lower() in {"/exit", "exit", "quit"}:
            print("Goodbye.")
            break
        if message.lower() == "/reset":
            reset_session(phone)
            print("Assistant: Chat history cleared.\n")
            continue
        if message:
            print(f"Assistant: {handle_message(phone, message)}\n")


if __name__ == "__main__":
    main()

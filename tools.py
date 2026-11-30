"""Typed tools that connect Gemini to the real FastAPI store backend."""
import os
from typing import Any

import requests

API_BASE_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT", "15"))


class StoreAPIError(RuntimeError):
    """Raised when the store backend cannot complete a requested operation."""


def _request(method: str, path: str, **kwargs: Any) -> Any:
    """Send a request to FastAPI and return parsed JSON with useful errors."""
    try:
        response = requests.request(
            method, f"{API_BASE_URL}{path}", timeout=REQUEST_TIMEOUT, **kwargs
        )
        response.raise_for_status()
        if response.status_code == 204 or not response.content:
            return {"success": True}
        return response.json()
    except requests.RequestException as exc:
        detail = ""
        if getattr(exc, "response", None) is not None:
            try:
                detail = exc.response.json().get("detail", "")
            except (ValueError, AttributeError):
                detail = exc.response.text[:300]
        raise StoreAPIError(detail or str(exc)) from exc


def list_categories() -> list[dict[str, Any]]:
    """Return all available store categories."""
    return _request("GET", "/categories")



def search_products(
    keyword: str = "",
    category_id: int = 0,
    in_stock_only: bool = False
) -> list[dict[str, Any]]:
    """Search products by name or category and optionally show in-stock items."""
    params: dict[str, Any] = {"in_stock_only": in_stock_only, "limit": 100}

    if keyword.strip():
        params["search"] = keyword.strip()

    if category_id > 0:
        params["category_id"] = category_id

    return _request("GET", "/products", params=params)



def get_product_details(product_id: int) -> dict[str, Any]:
    """Get the authoritative price, description and stock for one product."""
    return _request("GET", f"/products/{product_id}")


def get_customer_cart(customer_name: str) -> dict[str, Any]:
    """Retrieve the cart and total for a customer WhatsApp identifier."""
    return _request("GET", f"/cart/{customer_name}")


def add_item_to_cart(customer_name: str, product_id: int, quantity: int = 1) -> dict[str, Any]:
    """Add a product quantity to a customer's cart after backend stock validation."""
    return _request("POST", "/cart/items", json={
        "customer_name": customer_name, "product_id": product_id, "quantity": quantity
    })


def remove_cart_item(item_id: int) -> dict[str, Any]:
    """Remove one cart line by its cart item identifier."""
    return _request("DELETE", f"/cart/items/{item_id}")


def clear_customer_cart(customer_name: str) -> dict[str, Any]:
    """Empty the complete cart belonging to a customer WhatsApp identifier."""
    return _request("DELETE", f"/cart/{customer_name}")


def checkout_cart(customer_name: str, shipping_address: str) -> dict[str, Any]:
    """Place an order, persist its shipping address and deduct real stock."""
    return _request("POST", "/orders/checkout", json={
        "customer_name": customer_name,
        "customer_phone": customer_name,
        "shipping_address": shipping_address,
    })


def track_order(order_id: int) -> dict[str, Any]:
    """Retrieve the current status and details of an order."""
    return _request("GET", f"/orders/{order_id}")


def cancel_order(order_id: int) -> dict[str, Any]:
    """Cancel an order and restore its reserved product quantities to stock."""
    return _request("PUT", f"/orders/{order_id}/cancel")

   
 
REQUIRED_TOOLS = [
    list_categories,
    search_products,
    get_product_details,
    get_customer_cart,
    add_item_to_cart,
    remove_cart_item,
    clear_customer_cart,
    checkout_cart,
    track_order,
    cancel_order,
]
import json
from typing import Any
from mcp.server.fastmcp import FastMCP, Context
from mcp.server.transport_security import TransportSecuritySettings
from . import core

mcp = FastMCP("twiggy", stateless_http=True, json_response=True,
              transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False))

def user(ctx: Context):
    h = ctx.request_context.request.headers.get("authorization", "")
    r = core.rows("SELECT * FROM users WHERE token=?", h.removeprefix("Bearer ").strip())
    if not r: raise core.Rule("Invalid bearer token")
    return r[0]["id"], json.loads(r[0]["profile"])

@mcp.tool()
def search_restaurants(ctx: Context, query: str = "", cuisine: str = "", max_price: float | None = None,
                       min_rating: float = 0, max_eta: int | None = None) -> dict[str, Any]:
    """Search safe dishes from open restaurants. query matches dish/restaurant name."""
    return {"results": core.search(user(ctx)[1], query, cuisine, max_price, min_rating, max_eta)}

@mcp.tool()
def get_menu(ctx: Context, restaurant_id: str) -> dict[str, Any]:
    """Menu filtered by the user's diet and allergens."""
    return {"dishes": core.dishes(user(ctx)[1], restaurant_id)}

@mcp.tool()
def add_to_cart(ctx: Context, dish_id: str, quantity: int = 1) -> dict[str, Any]:
    """Set quantity of a dish (0 removes it)."""
    return core.add(*user(ctx), dish_id, quantity)

@mcp.tool()
def view_cart(ctx: Context) -> dict[str, Any]:
    """Show cart."""
    return core.cart(*user(ctx))

@mcp.tool()
def preview_order(ctx: Context) -> dict[str, Any]:
    """Preview the order and get a confirmation_id. Show it and wait for the user's yes."""
    return core.preview(*user(ctx))

@mcp.tool()
def place_order(ctx: Context, confirmation_id: str, confirm_high_value: bool = False) -> dict[str, Any]:
    """Place order. Only after the user says yes."""
    return core.place(*user(ctx), confirmation_id, confirm_high_value)

@mcp.tool()
def track_order(ctx: Context, order_id: str) -> dict[str, Any]:
    """Order status."""
    return core.track(user(ctx)[0], order_id)

@mcp.tool()
def cancel_order(ctx: Context, order_id: str) -> dict[str, Any]:
    """Cancel an order before preparation."""
    return core.cancel(user(ctx)[0], order_id)

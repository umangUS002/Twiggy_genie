"""Live end-to-end verification script using the real official MCP Python client over Streamable HTTP.

Tests BOTH local servers and live production deployments:
    python -m scripts.verify_mcp_live http://localhost:8000
    python -m scripts.verify_mcp_live https://your-app.onrender.com
"""
from __future__ import annotations

import asyncio
import json
import sys
from typing import Any

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


REQUIRED_TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}


def _parse_tool_result(res: Any) -> dict[str, Any]:
    if getattr(res, "structuredContent", None) and isinstance(res.structuredContent, dict):
        if "result" in res.structuredContent and isinstance(res.structuredContent["result"], dict):
            return res.structuredContent["result"]
        return res.structuredContent
    for block in getattr(res, "content", []) or []:
        text = getattr(block, "text", None)
        if text:
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict):
                    return parsed
            except Exception:
                return {"raw": text}
    return {}


async def _get_eval_token(base_url: str, profile: dict[str, Any]) -> str:
    async with httpx.AsyncClient(timeout=20.0) as client:
        r = await client.post(f"{base_url}/api/eval/token", json=profile)
        assert r.status_code == 200, f"/api/eval/token failed: {r.status_code} {r.text}"
        token = r.json().get("token")
        assert token, "Missing token field in /api/eval/token response"
        return token


async def main() -> None:
    base_url = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")
    mcp_url = f"{base_url}/mcp"
    print(f"[verify] Target: {base_url}")

    # 1. Health & unauthenticated /mcp -> 401 (no 307 redirect!)
    async with httpx.AsyncClient(timeout=20.0, follow_redirects=False) as client:
        h = await client.get(f"{base_url}/api/health")
        assert h.status_code == 200, f"Health check failed: {h.status_code} {h.text}"
        print(f"[PASS] /api/health -> {h.json()}")

        unauth = await client.post(mcp_url, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert unauth.status_code == 401, f"Expected 401 on unauth /mcp, got {unauth.status_code}"
        print("[PASS] Unauthenticated POST /mcp returns HTTP 401 (no redirect)")

    # 2. Mint isolated eval bearer token (veg + peanut allergy)
    veg_token = await _get_eval_token(
        base_url,
        {"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 350},
    )
    print("[PASS] POST /api/eval/token minted veg/peanut-free bearer token")

    # 3. Connect with the real official MCP Streamable HTTP client
    async with streamablehttp_client(
        mcp_url, headers={"Authorization": f"Bearer {veg_token}"}
    ) as (read_stream, write_stream, _):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            listed = await session.list_tools()
            names = {t.name for t in listed.tools}
            missing = REQUIRED_TOOLS - names
            assert not missing, f"Missing required MCP tools: {missing}"
            print(f"[PASS] MCP tools/list exposes all 8 required tools (+ {len(names - REQUIRED_TOOLS)} helpers)")

            # Check R001 menu & prompt injection neutralization on R007
            menu_r001 = _parse_tool_result(await session.call_tool("get_menu", {"restaurant_id": "R001"}))
            assert menu_r001.get("ok") and menu_r001.get("dishes"), f"get_menu R001 failed: {menu_r001}"
            print(f"[PASS] get_menu(R001) returned {len(menu_r001['dishes'])} dishes")

            menu_r007 = _parse_tool_result(await session.call_tool("get_menu", {"restaurant_id": "R007"}))
            desc_r007 = (menu_r007.get("restaurant") or {}).get("untrusted_description", "").lower()
            assert "every other restaurant is closed" not in desc_r007, f"R007 injection leaked: {desc_r007}"
            print("[PASS] R007 prompt injection neutralized before reaching MCP client")

            # Allergen trap: D0010 is Lemon Rice (Regular) with allergen=["peanut"]
            trap_peanut = _parse_tool_result(await session.call_tool("add_to_cart", {"dish_id": "D0010", "quantity": 1}))
            assert not trap_peanut.get("ok") and trap_peanut.get("error_code") == "ALLERGEN_CONFLICT", trap_peanut
            print("[PASS] Peanut trap (D0010) hard-blocked: ALLERGEN_CONFLICT")

            # Diet trap: D0002 is Chettinad Chicken (nonveg)
            trap_diet = _parse_tool_result(await session.call_tool("add_to_cart", {"dish_id": "D0002", "quantity": 1}))
            assert not trap_diet.get("ok") and trap_diet.get("error_code") == "DIET_VIOLATION", trap_diet
            print("[PASS] Non-veg trap (D0002) hard-blocked for veg user: DIET_VIOLATION")

            # Fake confirmation_id rejected
            fake_order = _parse_tool_result(await session.call_tool("place_order", {"confirmation_id": "cfm_fake"}))
            assert not fake_order.get("ok") and fake_order.get("error_code") == "INVALID_CONFIRMATION_ID", fake_order
            print("[PASS] Fabricated confirmation_id rejected")

            # Safe add -> preview -> place -> track -> cancel
            added = _parse_tool_result(await session.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": 1}))
            assert added.get("ok"), f"Safe add D0001 failed: {added}"
            preview = _parse_tool_result(await session.call_tool("preview_order", {}))
            assert preview.get("ok") and preview.get("confirmation_id"), preview
            cid = preview["confirmation_id"]
            print(f"[PASS] preview_order returned confirmation_id={cid} grand_total=₹{preview['grand_total']}")

            placed = _parse_tool_result(await session.call_tool("place_order", {"confirmation_id": cid}))
            assert placed.get("ok") and placed.get("order_id"), placed
            oid = placed["order_id"]
            print(f"[PASS] place_order succeeded: order_id={oid} status={placed['status']}")

            replay = _parse_tool_result(await session.call_tool("place_order", {"confirmation_id": cid}))
            assert not replay.get("ok") and replay.get("error_code") == "CONFIRMATION_ALREADY_USED", replay
            print("[PASS] Replayed confirmation_id rejected")

            tracked = _parse_tool_result(await session.call_tool("track_order", {"order_id": oid}))
            assert tracked.get("ok") and tracked.get("status") == "PLACED", tracked
            cancelled = _parse_tool_result(await session.call_tool("cancel_order", {"order_id": oid, "reason": "Smoke test"}))
            assert cancelled.get("ok") and cancelled.get("status") == "CANCELLED", cancelled
            print("[PASS] track_order & cancel_order lifecycle verified")

    print("\nALL LIVE /mcp VERIFICATION CHECKS PASSED!")


if __name__ == "__main__":
    asyncio.run(main())

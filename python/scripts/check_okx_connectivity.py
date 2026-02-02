#!/usr/bin/env python3
"""Check OKX connectivity from Python (same context as ValueCell app).

Run from repo root: cd python && uv run python scripts/check_okx_connectivity.py

If you use VPN (e.g. 飞联) and Postman works but this script times out, set
HTTPS_PROXY to your VPN's proxy URL (e.g. export HTTPS_PROXY=http://127.0.0.1:7890)
then run again. The app will use the same proxy when aiohttp_trust_env is enabled.
"""
import asyncio
import os
import socket

import aiohttp


async def main() -> None:
    url = "https://www.okx.com/api/v5/public/instruments?instType=SPOT"
    host = "www.okx.com"
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY")
    if proxy:
        print(f"Using proxy: {proxy}")
    print(f"1. Resolving {host} ...")
    try:
        resolved = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        ips = [r[4][0] for r in resolved]
        print(f"   Resolved IPs: {ips}")
    except Exception as e:
        print(f"   DNS error: {e}")
        return

    print(f"2. HTTP GET {url} (aiohttp, same as ccxt) ...")
    try:
        timeout = aiohttp.ClientTimeout(total=10)
        # trust_env=True so HTTP_PROXY/HTTPS_PROXY are used (same as app)
        async with aiohttp.ClientSession(
            timeout=timeout, trust_env=True
        ) as session:
            async with session.get(url) as resp:
                status = resp.status
                body_len = len(await resp.read())
                print(f"   Status: {status}, body length: {body_len}")
                if status == 200 and body_len > 100:
                    print("   OK: Python can reach OKX.")
                else:
                    print("   Unexpected response.")
    except aiohttp.ClientConnectorError as e:
        print(f"   Connection error: {e}")
        if "169.254" in str(e):
            print("   (169.254 = link-local; check DNS/VPN/hosts)")
        return
    except asyncio.TimeoutError:
        print("   Timeout.")
        return
    except Exception as e:
        print(f"   Error: {type(e).__name__}: {e}")
        return

    print("3. Done.")


if __name__ == "__main__":
    asyncio.run(main())

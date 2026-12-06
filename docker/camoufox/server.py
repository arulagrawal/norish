"""Render public web pages for Norish over its Page Renderer HTTP interface."""

import asyncio
from urllib.parse import urlsplit

from aiohttp import web
from camoufox.async_api import AsyncCamoufox
from playwright.async_api import Error as BrowserError
from socks_proxy import LOOPBACK, PORT, start_proxy


async def browser_lifecycle(app):
    close_proxy = await start_proxy()
    try:
        # Firefox sends DNS resolution and connections through the proxy.
        async with AsyncCamoufox(
            headless=True,
            proxy={"server": f"socks5://{LOOPBACK}:{PORT}"},
            firefox_user_prefs={
                "network.proxy.allow_hijacking_localhost": True,
                "network.proxy.socks_remote_dns": True,
                "media.peerconnection.enabled": False,
            },
        ) as browser:
            app[BROWSER] = browser
            yield
    finally:
        await close_proxy()


BROWSER = web.AppKey("browser")
RENDER_SLOTS = asyncio.Semaphore(2)


async def render(request):
    try:
        body = await request.json()
        url = body["url"]
        timeout_ms = body["maxTimeout"]
        parsed = urlsplit(url)
        if (
            body["cmd"] != "request.get"
            or parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username is not None
            or type(timeout_ms) is not int
            or timeout_ms <= 0
        ):
            raise ValueError("Invalid request")
    except (KeyError, TypeError, ValueError):
        return web.json_response({"status": "error"}, status=400)

    try:
        async with asyncio.timeout(timeout_ms / 1000):
            async with RENDER_SLOTS:
                context = await request.app[BROWSER].new_context(
                    accept_downloads=False, service_workers="block"
                )
                try:
                    page = await context.new_page()
                    status = None

                    def record_status(response):
                        nonlocal status
                        req = response.request
                        if req.is_navigation_request() and req.frame == page.main_frame:
                            status = response.status

                    page.on("response", record_status)
                    await page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
                    # Allow client-rendered results and reloads to arrive before returning the HTML.
                    await asyncio.sleep(min(7, timeout_ms / 4000))
                    html = await page.content()
                finally:
                    await context.close()
    except (TimeoutError, BrowserError):
        return web.json_response({"status": "error"}, status=502)

    return web.json_response(
        {"status": "ok", "solution": {"response": html, "status": status}}
    )


async def health(_request):
    return web.json_response({"status": "ok"})


def main():
    app = web.Application(client_max_size=16 * 1024)
    app.cleanup_ctx.append(browser_lifecycle)
    app.router.add_get("/health", health)
    app.router.add_post("/v1", render)
    web.run_app(app, host="0.0.0.0", port=8191)


if __name__ == "__main__":
    main()

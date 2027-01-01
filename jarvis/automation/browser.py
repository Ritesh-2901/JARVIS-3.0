"""Playwright browser automation running on a dedicated persistent asyncio thread."""

from __future__ import annotations

import asyncio
import re
import threading
import urllib.parse
from pathlib import Path
from typing import Any, Coroutine, Optional

import httpx

from jarvis.config import DOWNLOADS_DIR, settings
from jarvis.security import emergency_stop


def _normalize_url(url: str) -> str:
    raw = url.strip()
    if not raw:
        return "https://www.google.com"
    if not re.match(r"^https?://", raw, re.I):
        if "." in raw and " " not in raw:
            return "https://" + raw
        return "https://www.google.com/search?q=" + urllib.parse.quote_plus(raw)
    return raw


class BrowserController:
    """Thread-safe controller wrapping a persistent Playwright browser instance."""

    def __init__(self) -> None:
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._thread: Optional[threading.Thread] = None
        self._init_lock = threading.Lock()
        self._pw = None
        self._browser = None
        self._context = None
        self._active_page = None

    def _ensure_loop(self) -> asyncio.AbstractEventLoop:
        with self._init_lock:
            if self._loop and self._loop.is_running():
                return self._loop
            ready = threading.Event()

            def _runner() -> None:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                self._loop = loop
                ready.set()
                loop.run_forever()

            self._thread = threading.Thread(target=_runner, name="jarvis-playwright", daemon=True)
            self._thread.start()
            ready.wait(timeout=5.0)
            assert self._loop is not None
            return self._loop

    def _run(self, coro: Coroutine[Any, Any, dict[str, Any]], timeout: float = 45.0) -> dict[str, Any]:
        emergency_stop.check_or_raise()
        loop = self._ensure_loop()
        future = asyncio.run_coroutine_threadsafe(coro, loop)
        try:
            return future.result(timeout=timeout)
        except TimeoutError:
            future.cancel()
            return {"success": False, "error": f"Browser operation timed out after {timeout}s."}
        except Exception as exc:
            return {"success": False, "error": str(exc)}

    async def _ensure_browser(self) -> None:
        from playwright.async_api import async_playwright

        if self._browser is not None and self._browser.is_connected() and self._context is not None:
            return

        if self._pw is None:
            self._pw = await async_playwright().start()

        launch_kwargs: dict[str, Any] = {
            "headless": bool(settings.browser_headless),
            "args": ["--start-maximized"],
        }

        # Prefer installed Chrome channel, then Edge, then bundled Chromium
        last_err: Optional[Exception] = None
        channels = [settings.browser_channel] if settings.browser_channel else []
        for ch in channels + ["chrome", "msedge", None]:
            try:
                kw = dict(launch_kwargs)
                if ch:
                    kw["channel"] = ch
                self._browser = await self._pw.chromium.launch(**kw)
                break
            except Exception as exc:
                last_err = exc
                continue

        if self._browser is None:
            raise RuntimeError(
                f"Could not launch Chromium/Chrome via Playwright: {last_err}. "
                "Run: playwright install chromium"
            )

        self._context = await self._browser.new_context(
            no_viewport=True,
            accept_downloads=True,
        )
        self._active_page = await self._context.new_page()

    async def _get_page(self):
        await self._ensure_browser()
        pages = [p for p in self._context.pages if not p.is_closed()]
        if not pages:
            self._active_page = await self._context.new_page()
            return self._active_page
        if self._active_page is None or self._active_page.is_closed():
            self._active_page = pages[-1]
        return self._active_page

    # --- Public synchronous API (safe to call from AI tools & FastAPI) ---
    def navigate(self, url: str) -> dict[str, Any]:
        target = _normalize_url(url)

        async def _op():
            page = await self._get_page()
            await page.goto(target, wait_until="domcontentloaded", timeout=30000)
            await page.bring_to_front()
            return {
                "success": True,
                "url": page.url,
                "title": await page.title(),
                "message": f"Navigated to {await page.title() or target}",
            }

        return self._run(_op())

    def new_tab(self, url: Optional[str] = None) -> dict[str, Any]:
        async def _op():
            await self._ensure_browser()
            page = await self._context.new_page()
            self._active_page = page
            if url:
                target = _normalize_url(url)
                await page.goto(target, wait_until="domcontentloaded", timeout=30000)
            await page.bring_to_front()
            return {
                "success": True,
                "tab_index": self._context.pages.index(page),
                "url": page.url,
                "title": await page.title(),
                "message": f"Opened new tab{': ' + page.url if url else ''}.",
            }

        return self._run(_op())

    def close_tab(self, tab_index: Optional[int] = None) -> dict[str, Any]:
        async def _op():
            await self._ensure_browser()
            pages = [p for p in self._context.pages if not p.is_closed()]
            if not pages:
                return {"success": False, "error": "No open tabs to close."}
            if tab_index is not None:
                if tab_index < 0 or tab_index >= len(pages):
                    return {"success": False, "error": f"Invalid tab index {tab_index}. Open tabs: {len(pages)}."}
                target = pages[tab_index]
            else:
                target = await self._get_page()
            title = await target.title()
            await target.close()
            remaining = [p for p in self._context.pages if not p.is_closed()]
            self._active_page = remaining[-1] if remaining else None
            return {"success": True, "remaining_tabs": len(remaining), "message": f"Closed tab '{title or 'Untitled'}'."}

        return self._run(_op())

    def list_tabs(self) -> dict[str, Any]:
        async def _op():
            await self._ensure_browser()
            tabs = []
            for idx, page in enumerate(self._context.pages):
                if page.is_closed():
                    continue
                tabs.append(
                    {
                        "index": idx,
                        "title": await page.title(),
                        "url": page.url,
                        "active": page == self._active_page,
                    }
                )
            return {"success": True, "count": len(tabs), "tabs": tabs}

        return self._run(_op())

    def switch_tab(self, tab_index: int) -> dict[str, Any]:
        async def _op():
            await self._ensure_browser()
            pages = [p for p in self._context.pages if not p.is_closed()]
            if tab_index < 0 or tab_index >= len(pages):
                return {"success": False, "error": f"Tab index {tab_index} out of range (0..{len(pages)-1})."}
            self._active_page = pages[tab_index]
            await self._active_page.bring_to_front()
            return {
                "success": True,
                "index": tab_index,
                "title": await self._active_page.title(),
                "url": self._active_page.url,
                "message": f"Switched to tab {tab_index}: {await self._active_page.title()}",
            }

        return self._run(_op())

    def google_search(self, query: str) -> dict[str, Any]:
        url = "https://www.google.com/search?q=" + urllib.parse.quote_plus(query.strip())

        async def _op():
            page = await self._get_page()
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            await page.bring_to_front()
            results = await page.evaluate(
                """() => {
                    const items = [];
                    document.querySelectorAll('div.g, div[data-hveid]').forEach(el => {
                        const h3 = el.querySelector('h3');
                        const a = el.querySelector('a[href^="http"]');
                        if (h3 && a && items.length < 8) {
                            items.push({ title: h3.innerText.trim(), url: a.href });
                        }
                    });
                    return items;
                }"""
            )
            return {
                "success": True,
                "query": query,
                "url": page.url,
                "results": results,
                "message": f"Searched Google for '{query}'.",
            }

        return self._run(_op())

    def youtube_search(self, query: str, play_first: bool = False) -> dict[str, Any]:
        url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(query.strip())

        async def _op():
            page = await self._get_page()
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            await page.bring_to_front()
            try:
                await page.wait_for_selector("a#video-title", timeout=10000)
            except Exception:
                pass
            videos = await page.evaluate(
                """() => {
                    const out = [];
                    document.querySelectorAll('a#video-title').forEach(a => {
                        if (a.href && a.title && out.length < 8) {
                            out.push({ title: a.title.trim(), url: a.href });
                        }
                    });
                    return out;
                }"""
            )
            played = None
            if play_first and videos:
                first_url = videos[0]["url"]
                await page.goto(first_url, wait_until="domcontentloaded", timeout=30000)
                played = videos[0]
            return {
                "success": True,
                "query": query,
                "url": page.url,
                "videos": videos,
                "played": played,
                "message": (
                    f"Playing '{played['title']}' on YouTube."
                    if played
                    else f"Searched YouTube for '{query}' ({len(videos)} videos found)."
                ),
            }

        return self._run(_op())

    def read_page(self, url: Optional[str] = None, max_chars: int = 12000) -> dict[str, Any]:
        async def _op():
            page = await self._get_page()
            if url:
                await page.goto(_normalize_url(url), wait_until="domcontentloaded", timeout=30000)
            data = await page.evaluate(
                """() => {
                    const title = document.title || '';
                    const url = location.href;
                    const body = document.body ? document.body.innerText : '';
                    const links = Array.from(document.querySelectorAll('a[href^="http"]'))
                        .slice(0, 20)
                        .map(a => ({ text: (a.innerText || '').trim().slice(0, 80), href: a.href }))
                        .filter(x => x.text);
                    return { title, url, text: body, links };
                }"""
            )
            text = re.sub(r"\n{3,}", "\n\n", (data.get("text") or "").strip())
            return {
                "success": True,
                "title": data.get("title", ""),
                "url": data.get("url", ""),
                "text": text[:max_chars],
                "truncated": len(text) > max_chars,
                "links": data.get("links", []),
            }

        return self._run(_op())

    def click(self, selector_or_text: str) -> dict[str, Any]:
        async def _op():
            page = await self._get_page()
            target = selector_or_text.strip()
            # Try CSS selector first, then visible text match
            try:
                loc = page.locator(target).first
                if await loc.count() > 0:
                    await loc.click(timeout=8000)
                    return {"success": True, "message": f"Clicked selector '{target}'."}
            except Exception:
                pass
            loc = page.get_by_text(target, exact=False).first
            await loc.click(timeout=10000)
            return {"success": True, "message": f"Clicked element containing '{target}'."}

        return self._run(_op())

    def fill_form(self, fields: dict[str, str], submit_selector: Optional[str] = None) -> dict[str, Any]:
        """Fill one or more form fields {selector_or_label: value}."""

        async def _op():
            page = await self._get_page()
            filled: list[str] = []
            for key, value in fields.items():
                try:
                    loc = page.locator(key).first
                    if await loc.count() > 0:
                        await loc.fill(str(value), timeout=8000)
                        filled.append(key)
                        continue
                except Exception:
                    pass
                # Fallback by label / placeholder
                try:
                    await page.get_by_label(key, exact=False).first.fill(str(value), timeout=5000)
                    filled.append(key)
                except Exception:
                    await page.get_by_placeholder(key, exact=False).first.fill(str(value), timeout=5000)
                    filled.append(key)

            if submit_selector:
                await page.locator(submit_selector).first.click(timeout=8000)
            return {"success": True, "filled": filled, "submitted": bool(submit_selector), "message": f"Filled {len(filled)} field(s)."}

        return self._run(_op())

    def scroll(self, direction: str = "down", amount: int = 700) -> dict[str, Any]:
        dy = -abs(int(amount)) if direction.lower() == "up" else abs(int(amount))

        async def _op():
            page = await self._get_page()
            await page.mouse.wheel(0, dy)
            return {"success": True, "message": f"Scrolled page {direction}."}

        return self._run(_op())

    def go_back(self) -> dict[str, Any]:
        async def _op():
            page = await self._get_page()
            await page.go_back(wait_until="domcontentloaded", timeout=15000)
            return {"success": True, "url": page.url, "title": await page.title(), "message": "Went back."}

        return self._run(_op())

    def go_forward(self) -> dict[str, Any]:
        async def _op():
            page = await self._get_page()
            await page.go_forward(wait_until="domcontentloaded", timeout=15000)
            return {"success": True, "url": page.url, "title": await page.title(), "message": "Went forward."}

        return self._run(_op())

    def reload(self) -> dict[str, Any]:
        async def _op():
            page = await self._get_page()
            await page.reload(wait_until="domcontentloaded", timeout=20000)
            return {"success": True, "url": page.url, "title": await page.title(), "message": "Reloaded page."}

        return self._run(_op())

    def download_file(self, url: str, filename: Optional[str] = None) -> dict[str, Any]:
        """Download a direct URL into data/downloads/."""
        emergency_stop.check_or_raise()
        target_url = _normalize_url(url)
        try:
            DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)
            parsed = urllib.parse.urlparse(target_url)
            name = filename or Path(parsed.path).name or "download.bin"
            out_path = DOWNLOADS_DIR / Path(name).name
            with httpx.stream("GET", target_url, follow_redirects=True, timeout=60.0) as resp:
                resp.raise_for_status()
                with open(out_path, "wb") as f:
                    for chunk in resp.iter_bytes(chunk_size=65536):
                        emergency_stop.check_or_raise()
                        f.write(chunk)
            size = out_path.stat().st_size
            return {"success": True, "path": str(out_path), "size_bytes": size, "message": f"Downloaded {out_path.name} ({size} bytes)."}
        except Exception as exc:
            return {"success": False, "error": f"Download failed: {exc}"}

    def close(self) -> dict[str, Any]:
        if not self._loop or not self._loop.is_running():
            return {"success": True, "message": "Browser is not running."}

        async def _op():
            try:
                if self._context:
                    await self._context.close()
                if self._browser:
                    await self._browser.close()
                if self._pw:
                    await self._pw.stop()
            finally:
                self._context = None
                self._browser = None
                self._pw = None
                self._active_page = None
            return {"success": True, "message": "Browser closed."}

        return self._run(_op(), timeout=15.0)


browser = BrowserController()

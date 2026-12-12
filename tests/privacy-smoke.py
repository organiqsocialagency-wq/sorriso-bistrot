"""Network and form smoke tests on a locally served generated site.
Run: python3 -m http.server 8311 --bind 127.0.0.1
Then: python3 tests/privacy-smoke.py  (requires Playwright + Chromium)
Set CHROMIUM_EXECUTABLE for a preinstalled Chromium.
"""
import os
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import expect, sync_playwright

base = os.environ.get("TEST_SITE_URL", "http://127.0.0.1:8311")
local = urlparse(base).netloc
providers = {"www.google.com", "www.instagram.com", "www.tiktok.com"}


def setup(browser, *, mobile=False, javascript=True):
    context = browser.new_context(
        viewport={"width": 390, "height": 844} if mobile else {"width": 1366, "height": 900},
        java_script_enabled=javascript,
        reduced_motion="reduce",
        service_workers="block",
    )
    outbound = []
    def monitor(route):
        host = urlparse(route.request.url).netloc
        if host == local:
            route.continue_()
        else:
            outbound.append((host, route.request.url))
            # Verify what the browser attempts to request without sending test traffic to external services.
            route.fulfill(status=200, content_type="text/html", body="<!doctype html><title>Fixture</title>")
    context.route("**/*", monitor)
    return context, context.new_page(), outbound


def visit_embeds(page):
    page.locator("#sedi").scroll_into_view_if_needed()
    page.locator("#social").scroll_into_view_if_needed()
    page.get_by_role("tab", name="Instagram").click()
    page.get_by_role("tab", name="TikTok").click()
    page.wait_for_timeout(350)


with sync_playwright() as pw:
    args = ["--no-sandbox", "--disable-dev-shm-usage"]
    browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"), args=args)
    for mobile in (False, True):
        for choice in ("Rifiuta", "Chiudi senza accettare"):
            context, page, outbound = setup(browser, mobile=mobile)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            assert page.goto(base).ok
            banner = page.locator("#media-banner")
            expect(banner).to_be_visible()
            visit_embeds(page)
            assert not outbound, outbound
            assert not context.cookies()
            assert page.evaluate("Object.keys(localStorage)") == []
            assert page.locator("iframe[data-embed-src][src]").count() == 0
            banner.get_by_role("button", name=choice, exact=True).click()
            expect(banner).not_to_be_visible()
            page.reload()
            visit_embeds(page)
            expect(banner).not_to_be_visible()
            assert not outbound and not context.cookies(), outbound
            saved = page.evaluate("JSON.parse(localStorage.getItem('sorriso-external-media-v1'))")
            assert saved == {"enabled": []}, saved
            assert not errors, errors
            context.close()
    print("PASS desktop/mobile: no third-party requests, cookies or storage before choice; decline and close stay rejected after reload")

    context, page, outbound = setup(browser)
    page.goto(base)
    banner = page.locator("#media-banner")
    banner.get_by_role("button", name="Personalizza").click()
    dialog = page.locator("#media-settings")
    expect(dialog).to_be_visible()
    assert dialog.locator("input:checked").count() == 0
    dialog.get_by_label("Instagram", exact=False).check()
    dialog.get_by_role("button", name="Salva preferenze").click()
    page.get_by_role("tab", name="Instagram").click()
    expect(page.locator("iframe[data-embed-provider='instagram'][src]")).to_have_count(3)
    page.locator("#social-instagram").scroll_into_view_if_needed()
    page.wait_for_timeout(350)
    assert {host for host, url in outbound} == {"www.instagram.com"}, outbound
    assert page.locator("iframe[data-embed-provider='maps'][src],iframe[data-embed-provider='tiktok'][src]").count() == 0
    outbound.clear()

    second = context.new_page()
    assert second.goto(base + "/menu.html").ok
    second.get_by_role("button", name="Preferenze contenuti esterni", exact=True).click()
    expect(second.locator("#media-settings").get_by_label("Instagram", exact=False)).to_be_checked()
    second.locator("#media-settings").get_by_role("button", name="Rifiuta tutto", exact=True).click()
    expect(page.locator("iframe[data-embed-src][src]")).to_have_count(0)
    visit_embeds(page)
    page.reload()
    visit_embeds(page)
    assert not outbound, outbound
    context.close()
    print("PASS granular selection and cross-tab revocation from menu, no subsequent external requests")

    context, page, outbound = setup(browser)
    page.goto(base)
    page.locator("#media-banner").get_by_role("button", name="Accetta", exact=True).click()
    visit_embeds(page)
    assert providers <= {host for host, url in outbound}, outbound
    page.get_by_role("link", name="Privacy e contenuti esterni", exact=True).click()
    expect(page.get_by_role("heading", level=1)).to_have_text("Privacy e contenuti esterni")
    context.close()
    print("PASS accept all enables map and both social video providers, footer notice reachable")

    context, page, outbound = setup(browser)
    page.goto(base)
    page.locator("#media-banner").get_by_role("button", name="Rifiuta", exact=True).click()
    booking = page.locator("#booking-form")
    for mode in ("Tavolo", "Asporto"):
        booking.get_by_role("button", name=mode, exact=True).click()
        booking.locator('input[name="nome"]').fill("Test non inviare")
        booking.locator('input[name="telefono"]').fill("+39000000000")
        booking.locator('input[name="data"]').fill("2029-01-03")
        booking.locator('select[name="ora"]').select_option("19:00")
        booking.locator('textarea[name="note"]').fill("Richiesta di prova")
        booking.get_by_role("button", name="Prepara", exact=False).click()
        url = urlparse(booking.locator("#send-request").get_attribute("href"))
        assert url.netloc == "wa.me"
        assert "Test non inviare" in parse_qs(url.query)["text"][0]
    page.locator("button.promo-trigger:visible").first.click()
    page.locator("#promo-next").click()
    promo = page.locator("#promo-form")
    expect(promo.locator('input[name="consenso"]')).not_to_be_checked()
    assert promo.get_attribute("method") == "post"
    assert not outbound, outbound
    context.close()

    context, page, outbound = setup(browser, javascript=False)
    page.goto(base)
    expect(page.locator("#booking-fallback")).to_be_visible()
    expect(page.locator('#booking-form [name="nome"]')).to_be_disabled()
    assert page.locator("iframe[src]").count() == 0
    assert not outbound, outbound
    context.close()
    print("PASS phone fallback/no fields without JavaScript; table and takeaway draft locally; promo consent not preselected")
    browser.close()

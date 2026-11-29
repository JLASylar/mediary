"""Browser behavior of the shell's account links (the account menu replaced the sidebar's)."""

import os
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import tag
from django.urls import reverse
from playwright.sync_api import expect, sync_playwright

from app.tests.live_server import SerialStaticLiveServerTestCase


@tag("slow", "playwright")
class SidebarLinksBrowserTests(SerialStaticLiveServerTestCase):
    def test_links_and_logout(self):
        user = get_user_model().objects.create_user(username="sidebar-links")
        self.client.force_login(user)
        with (
            patch.dict("os.environ", {"DJANGO_ALLOW_ASYNC_UNSAFE": "true"}),
            sync_playwright() as playwright,
            playwright.chromium.launch(executable_path=os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE")) as browser,
        ):
            context = browser.new_context(service_workers="block", viewport={"width": 1280, "height": 800})
            context.add_cookies([{
                "name": "sessionid", "value": self.client.cookies["sessionid"].value,
                "url": self.live_server_url,
            }])
            page = context.new_page()
            page.goto(self.live_server_url + reverse("lists"))
            nav = page.locator("[data-topnav-root]")
            expect(nav).to_have_attribute("data-react-mounted", "true", timeout=15000)
            account = nav.get_by_role("button", name="Account", exact=True)
            account.click()
            expect(account).to_have_attribute("aria-expanded", "true")
            settings = nav.get_by_role("menuitem", name="Settings", exact=True)
            expect(settings).to_have_attribute("href", reverse("account"))
            # Escape closes the menu and the account button reports it.
            page.keyboard.press("Escape")
            expect(account).to_have_attribute("aria-expanded", "false")
            account.click()
            with page.expect_request(lambda request: request.method == "POST" and
                                     request.url.endswith(reverse("account_logout")), timeout=5000):
                nav.get_by_role("button", name="Logout", exact=True).click()
            page.wait_for_url(lambda url: reverse("account_logout") not in str(url))
            self.assertNotEqual(context.request.get(self.live_server_url + reverse("account"), max_redirects=0).status, 200)
            context.close()

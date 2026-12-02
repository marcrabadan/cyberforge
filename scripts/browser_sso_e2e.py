"""Real Keycloak authorization code/PKCE, refresh rotation and revocation in disposable CI."""
from playwright.sync_api import sync_playwright,expect
import os,httpx

def main():
    with sync_playwright() as p:
        browser=p.chromium.launch()
        # The CI-generated certificate is trusted by the API via SSL_CERT_FILE.
        # Chromium bypasses only test certificate errors in this disposable context.
        page=browser.new_page(ignore_https_errors=True)
        page.goto("http://127.0.0.1:8000/")
        expect(page.locator("#ssoLogin")).to_be_visible(timeout=15000)
        expect(page.get_by_role("button",name="Continue with Google")).to_be_visible()
        expect(page.get_by_role("button",name="Continue with GitHub")).to_be_visible()
        # Verify the broker hint without contacting an unconfigured upstream IdP.
        from urllib.parse import urlparse,parse_qs
        observed=[]
        def intercept(route):
            observed.append(parse_qs(urlparse(route.request.url).query));route.abort()
        page.route("**/protocol/openid-connect/auth?*",intercept)
        with page.expect_request(lambda r:"/protocol/openid-connect/auth?" in r.url):
            page.get_by_role("button",name="Continue with Google").click()
        assert observed and observed[-1]["kc_idp_hint"]==["google"] and observed[-1]["code_challenge_method"]==["S256"]
        page.unroute("**/protocol/openid-connect/auth?*",intercept)
        page.goto("http://127.0.0.1:8000/")
        expect(page.locator("#ssoLogin")).to_be_visible()
        page.locator("#ssoLogin").click()
        expect(page.locator("#username")).to_be_visible(timeout=30000)
        page.locator("#username").fill("training-user")
        page.locator("#password").fill("disposable-browser-only")
        page.locator("#kc-login").click()
        expect(page.locator("#status")).to_have_text("Done",timeout=30000)
        assert page.evaluate("browserSession && !!browserRefresh && !!token")
        assert page.evaluate("sessionStorage.getItem(pkceKey) === null")
        page.locator("#projectName").fill("SSO browser")
        page.locator("#create").click()
        expect(page.locator("#status")).to_have_text("Done")
        old=page.evaluate("browserRefresh")
        page.evaluate("browserExpiry=Date.now()")
        with page.expect_response(lambda r:r.url.endswith("/protocol/openid-connect/token") and r.request.method=="POST") as response:
            rows=page.evaluate('api("/projects")')
        assert response.value.ok and any(r["name"]=="SSO browser" for r in rows)
        current=page.evaluate("browserRefresh")
        assert current and current!=old
        with page.expect_response(lambda r:r.url.endswith("/protocol/openid-connect/revoke") and r.request.method=="POST") as revoked:
            page.locator("#sessionLogout").click()
        assert revoked.value.ok
        expect(page.locator("#ssoLogin")).to_be_visible(timeout=15000)
        assert page.evaluate("!browserSession && !token && !browserRefresh")
        with httpx.Client(verify=os.environ["SSL_CERT_FILE"],timeout=10) as client:
            response=client.post(os.environ["CYBERFORGE_BROWSER_TOKEN_URL"],data={"client_id":"cyberforge-browser","grant_type":"refresh_token","refresh_token":current})
            assert response.status_code==400
        browser.close()
        print("PASS: real browser PKCE login, rotated refresh and token revocation")
if __name__=="__main__": main()

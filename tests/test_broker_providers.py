import os,json,unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from cyberforge import settings
from cyberforge.api import app
ENV={"CYBERFORGE_ENV":"development","CYBERFORGE_OIDC_ISSUER":"https://id.example/realms/cf","CYBERFORGE_OIDC_AUDIENCE":"cf","CYBERFORGE_OIDC_JWKS_URL":"https://id.example/keys","CYBERFORGE_BROWSER_CLIENT_ID":"cf","CYBERFORGE_BROWSER_AUTH_URL":"https://id.example/realms/cf/protocol/openid-connect/auth","CYBERFORGE_BROWSER_TOKEN_URL":"https://id.example/realms/cf/protocol/openid-connect/token","CYBERFORGE_BROWSER_REDIRECT":"http://127.0.0.1:8000/","CYBERFORGE_BROWSER_REVOKE_URL":"","CYBERFORGE_BROKER_PROVIDERS_JSON":json.dumps([{"alias":"google","label":"Google"},{"alias":"github","label":"GitHub"},{"alias":"entra","label":"Microsoft Entra ID"}])}
class BrokerTest(unittest.TestCase):
    def test_choices_and_trust_boundary(self):
        with patch.dict(os.environ,ENV):
            c=TestClient(app);result=c.get("/auth/config").json()
            self.assertEqual([x["alias"] for x in result["providers"]],["google","github","entra"])
            self.assertEqual(result["origin"],"https://id.example")
            self.assertIn("connect-src 'self' https://id.example",c.get("/").headers["content-security-policy"])
            for bad in [{"alias":"x&redirect_uri=evil","label":"Bad"},{"alias":"x","label":"X","secret":"bad"}]:
                with patch.dict(os.environ,{"CYBERFORGE_BROKER_PROVIDERS_JSON":json.dumps([bad])}):
                    with self.assertRaises(ValueError):settings.browser_oidc()
            with patch.dict(os.environ,{"CYBERFORGE_BROWSER_AUTH_URL":"https://evil.example/protocol/openid-connect/auth"}):
                with self.assertRaises(ValueError):settings.browser_oidc()

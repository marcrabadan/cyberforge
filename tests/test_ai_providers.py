import os,json,tempfile,unittest
from unittest.mock import patch,MagicMock
from fastapi.testclient import TestClient
from cyberforge import ai_providers as ai,settings,access
from cyberforge.api import app

DRAFT={"title":"Fictional exercise","topic":"Defensive response","initial":"Synthetic alert requires review.","events":["The team receives an evidence update.","The service owner requests verification."],"goal":"Preserve evidence and recover safely.","protect":"Validate recovery prerequisites.","pressure":"Simulated exposure increases."}
ROWS=[
 {"id":"openai","type":"openai","label":"OpenAI","model":"test-model","tenants":["one"],"api_key":"test-openai-key"},
 {"id":"claude","type":"anthropic","label":"Claude","model":"test-model","tenants":["one"],"api_key":"test-anthropic-key"},
 {"id":"local","type":"ollama","label":"Local Ollama","model":"test-model","tenants":["two"],"url":"http://127.0.0.1:11434/api/chat"},
 {"id":"private","type":"openai-compatible","label":"Private inference","model":"test-model","tenants":["one"],"url":"https://inference.example/v1/chat/completions","api_key":"gateway-key"}]
ENV={"CYBERFORGE_AI_PROVIDERS_JSON":json.dumps(ROWS),"CYBERFORGE_ENV":"development","CYBERFORGE_AUTHORING_URL":"","CYBERFORGE_AUTHORING_MODEL":"","CYBERFORGE_AUTHORING_TOKEN":""}

class ProvidersTest(unittest.TestCase):
    def test_adapter_request_shapes_and_secrets(self):
        with patch.dict(os.environ,ENV):
            for ident,tenant,response in [("openai","one",{"choices":[{"message":{"content":"answer"}}]}),("claude","one",{"content":[{"type":"text","text":"answer"}]}),("local","two",{"message":{"content":"answer"}}),("private","one",{"choices":[{"message":{"content":"answer"}}]})]:
                p=ai.select(tenant,ident)
                with patch("cyberforge.ai_providers.build_opener") as opener:
                    opener.return_value.open.return_value.__enter__.return_value.read.return_value=json.dumps(response).encode()
                    answer=ai.ask(p,"Fictional question",json_mode=True)
                    req=opener.return_value.open.call_args.args[0]
                    self.assertEqual(req.full_url,p["url"])
                    data=json.loads(req.data);self.assertEqual(data["model"],p["model"])
                    self.assertFalse(data["stream"]);self.assertNotIn("tools",data)
                    self.assertEqual(answer["answer"],"answer")
                    if ident=="claude":
                        self.assertEqual(req.get_header("X-api-key"),p["api_key"]);self.assertIn("system",data)
                    elif ident=="local":
                        self.assertIsNone(req.get_header("Authorization"));self.assertEqual(data["format"],"json")
                    else:
                        self.assertEqual(req.get_header("Authorization"),"Bearer "+p["api_key"])
                        self.assertEqual(data["response_format"],{"type":"json_object"})
                    if ident=="openai": self.assertFalse(data["store"])
            catalog=ai.visible("one")
            self.assertEqual({x["id"] for x in catalog},{"openai","claude","private"})
            self.assertTrue(all("api_key" not in p and "url" not in p for p in catalog))
            with self.assertRaises(ValueError): ai.select("one","local")
    def test_invalid_configuration(self):
        for changed in [ROWS[0]|{"url":"https://evil.example/v1/chat/completions"},ROWS[0]|{"tenants":["*"]},ROWS[0]|{"api_key":""},ROWS[2]|{"url":"http://remote.example/api/chat"}]:
            with patch.dict(os.environ,ENV|{"CYBERFORGE_AI_PROVIDERS_JSON":json.dumps([changed])}):
                with self.assertRaises(ValueError): ai.configuration()
        with patch.dict(os.environ,ENV|{"CYBERFORGE_ENV":"production"}):
            with self.assertRaises(ValueError): ai.configuration()
    def test_project_consent_and_no_context(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,ENV|{"CYBERFORGE_DB":d+"/db","CYBERFORGE_DATABASE_URL":"","CYBERFORGE_SCIM_TOKENS_JSON":""}):
            with patch("cyberforge.access.authenticate",return_value=access.Principal("tester","one","editor")):
                c=TestClient(app);pid=c.post("/api/projects",json={"name":"SENSITIVE_PROJECT_NAME"}).json()["id"];base="/api/projects/"+pid
                self.assertEqual(c.get(base+"/ai-providers").status_code,200)
                with patch("cyberforge.ai_providers.ask",return_value={"answer":json.dumps(DRAFT),"provider":"openai","model":"test-model"}) as ask:
                    self.assertEqual(c.post(base+"/mentor",json={"question":"test","provider":"openai"}).status_code,422)
                    self.assertEqual(c.post(base+"/mentor",json={"question":"test","provider":"local","consent":True}).status_code,422)
                    self.assertEqual(c.post(base+"/mentor",json={"question":"test","provider":"legacy","consent":True}).status_code,422)
                    ask.assert_not_called()
                    r=c.post(base+"/mentor",json={"question":"typed question","provider":"openai","consent":True})
                    self.assertEqual(r.status_code,200,r.text);self.assertEqual(ask.call_args.args[1],"typed question")
                    r=c.post(base+"/scenarios/generate",json={"topic":"Fictional event","sector":"enterprise","provider":"openai","consent":True})
                    self.assertEqual(r.status_code,200,r.text)
                    self.assertTrue(r.json()["review_required"]);self.assertNotIn("SENSITIVE_PROJECT_NAME",ask.call_args.args[1])
    def test_upstream_errors_are_redacted(self):
        with patch.dict(os.environ,ENV),patch("cyberforge.ai_providers.build_opener") as opener:
            opener.return_value.open.side_effect=OSError("test-openai-key")
            with self.assertRaisesRegex(RuntimeError,"AI provider unavailable"):
                ai.ask(ai.select("one","openai"),"fictional")

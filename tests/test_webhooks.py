import os,tempfile,unittest,json
from datetime import datetime,timezone,timedelta
from unittest.mock import patch
from cyberforge import store,webhooks
class WebhookTest(unittest.TestCase):
    def test_outbox_and_retries(self):
        env={"CYBERFORGE_ENV":"development","CYBERFORGE_DATABASE_URL":"","CYBERFORGE_WEBHOOKS_JSON":json.dumps({"one":{"url":"https://receiver.example/events","secret":"s"*32}})}
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,env|{"CYBERFORGE_DB":d+"/db"}):
            store.create("project","Name","one")
            now=datetime.now(timezone.utc)
            store.change("project",lambda p:webhooks.enqueue(p,"incident.completed","run",now))
            self.assertNotIn("webhook_outbox",store.get("project"))
            def enable(p):
                p["webhook_enabled"]=True;webhooks.enqueue(p,"incident.completed","run",now)
            store.change("project",enable)
            with patch("cyberforge.webhooks.send",return_value=False) as send:
                self.assertTrue(webhooks.deliver_project("project",now))
                self.assertFalse(webhooks.deliver_project("project",now))
                self.assertEqual(send.call_count,1)
                payload=send.call_args.args[0]
                self.assertEqual(set(payload),{"schema","id","type","project","reference","created"})
            with patch("cyberforge.webhooks.send",return_value=True) as send:
                self.assertTrue(webhooks.deliver_project("project",now+timedelta(minutes=16)))
                self.assertEqual(send.call_args.args[0]["id"],payload["id"])
            self.assertEqual(store.get("project")["webhook_outbox"][0]["status"],"sent")
            self.assertEqual(len(store.audit_events("project")),2)
    def test_invalid_config(self):
        with patch.dict(os.environ,{"CYBERFORGE_WEBHOOKS_JSON":json.dumps({"one":{"url":"http://receiver.example","secret":"s"*32}})}):
            with self.assertRaises(ValueError):webhooks.configuration()

    def test_project_delivery_does_not_require_versioned_storage(self):
        from cyberforge import scheduler
        with patch.dict(os.environ, CYBERFORGE_DATABASE_URL="postgresql://db/cf",
                        CYBERFORGE_WEBHOOKS_JSON=json.dumps({"one":{"url":"https://receiver.example/events","secret":"s"*32}})), \
                patch.object(store,"connection") as connect, patch.object(store,"list_projects",return_value=[{"id":"shop"}]), \
                patch.object(store,"change"), patch.object(webhooks,"deliver_project") as deliver, \
                patch("cyberforge.twin.store.Twin") as twin:
            connect.return_value.__enter__.return_value.execute.return_value.fetchone.return_value = (False,)
            self.assertEqual(scheduler.cycle(),0)
            deliver.assert_called_once()
            twin.assert_not_called()

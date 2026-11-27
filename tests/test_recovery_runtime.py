import os,unittest
from types import SimpleNamespace
from unittest.mock import patch,Mock
from cyberforge import recovery_runtime as runtime
from cyberforge.controller import reconcile_recovery

class RecoveryRuntimeTest(unittest.TestCase):
    def test_scale_and_ownership(self):
        with patch.dict(os.environ,{"CYBERFORGE_LAB_IMAGE":"cyberforge:dev","CYBERFORGE_LAB_NAMESPACE":"labs"}):
            run={"id":"a"*32,"mode":"kubernetes","failed":["db"],"spec":{"assets":[{"asset_id":"db"}]}}
            d=runtime.manifest(run,0,run["spec"]["assets"][0])
            self.assertEqual(d["spec"]["replicas"],0)
            self.assertFalse(d["spec"]["template"]["spec"]["automountServiceAccountToken"])
            api=Mock()
            deployment=SimpleNamespace(metadata=SimpleNamespace(labels=d["metadata"]["labels"]),spec=SimpleNamespace(replicas=1),status=SimpleNamespace(ready_replicas=1,replicas=1))
            api.read_namespaced_deployment.return_value=deployment
            runtime.reconcile(run,api)
            api.patch_namespaced_deployment_scale.assert_called_once()
            self.assertEqual(run["state"],"provisioning")
            deployment.spec.replicas=0;deployment.status.replicas=0;deployment.status.ready_replicas=0
            runtime.reconcile(run,api)
            self.assertEqual(run["state"],"ready")
            deployment.metadata.labels={}
            with self.assertRaises(ValueError): runtime.cleanup(run,api)
            api.delete_namespaced_deployment.assert_not_called()
    def test_controller_terminal_cleanup(self):
        run={"mode":"kubernetes","state":"stopping"}
        with patch("cyberforge.recovery_runtime.cleanup") as clean:
            reconcile_recovery(run)
            clean.assert_called_once()
        self.assertEqual(run["state"],"stopped")

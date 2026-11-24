"""Opt-in local UI controller for the dedicated kind runtime.

Long-running operations are serialized in the server process. The CLI and UI
must not manage the same runtime concurrently. No arbitrary commands or manifests.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading

class Live:
    def __init__(self, catalog):
        self.catalog=catalog
        self.lock=threading.Lock()
        self.phase="idle"
        self.error=""
        self.scenario=None
        self.cluster=None

    def enabled(self):
        return os.environ.get("CYBERFORGE_ENABLE_K8S")=="1"

    def orbstack(self):
        return os.environ.get("CYBERFORGE_RUNTIME")=="orbstack"

    def state(self):
        if self.orbstack():
            from .orbstack import read_state
            return read_state()
        path=Path.home()/".cyberforge"/"runtime.json"
        if not path.exists():
            return None
        return json.loads(path.read_text())

    def status(self):
        with self.lock:
            return self._status()

    def _status(self):
        state=self.state()
        phase=self.phase
        if phase not in ("provisioning","stopping","failed"):
            phase="provisioned" if state else "idle"
        return {"enabled":self.enabled(),"dependencies":{x:bool(shutil.which(x)) for x in (("kubectl","helm") if self.orbstack() else ("docker","kind","kubectl","helm"))},"phase":phase,"runtime":"orbstack" if self.orbstack() else "kind","namespace":(state or {}).get("namespace"),"scenario":(state or {}).get("scenario",self.scenario),"cluster":(state or {}).get("cluster"),"error":self.error,"managed":bool(state)}

    def submit(self, action, scenario=None):
        if not self.enabled():
            raise ValueError("Kubernetes UI disabled; set CYBERFORGE_ENABLE_K8S=1")
        with self.lock:
            current=self._status()
            if self.phase in ("provisioning","stopping"):
                raise ValueError("A runtime operation is already in progress")
            if action=="start":
                if not isinstance(scenario,str) or scenario not in self.catalog:
                    raise ValueError("Unknown scenario")
                if current["managed"]:
                    raise ValueError("Stop the existing lab before launching another")
                if not all(current["dependencies"].values()):
                    raise ValueError("Install the selected runtime dependencies first")
                self.scenario=scenario
                self.phase="provisioning"
            elif action=="stop":
                if not current["managed"]:
                    raise ValueError("No managed lab to stop")
                self.phase="stopping"
            else:
                raise ValueError("Unknown runtime action")
            self.error=""
            threading.Thread(target=self._run,args=(action,scenario),daemon=True).start()
            return self._status()

    def _run(self, action, scenario):
        args=[sys.executable,"-m","cyberforge.runtime",action,"--confirm-dedicated-cluster"]
        if action=="start":
            args.extend(["--scenario",scenario])
        try:
            subprocess.run(args,check=True)
        except (OSError,subprocess.SubprocessError):
            with self.lock:
                self.phase="failed"
                self.error="Runtime command failed. Inspect server logs; stop any retained managed lab before retrying."
        else:
            with self.lock:
                self.phase="idle"
                self.error=""
                if action=="stop":
                    self.scenario=None

    def workloads(self):
        with self.lock:
            if not self.enabled() or self.phase in ("provisioning","stopping"):
                return []
            state=self.state()
            if not state:
                return []
            if self.orbstack():
                from .orbstack import workloads
                try:
                    return workloads()
                except (OSError,subprocess.SubprocessError) as exc:
                    raise ValueError("OrbStack workload status unavailable") from exc
            import re
            name=state["cluster"]
            if not re.fullmatch(r"cf-lab-[0-9a-f]{12}",name):
                raise ValueError("Invalid managed cluster identity")
            config=Path.home()/".cyberforge"/"lab.kubeconfig"
            try:
                result=subprocess.run(["kubectl","--kubeconfig",str(config),"--context","kind-"+name,"-n","cyberforge-demo","get","deploy","-o","json","--request-timeout=5s"],check=True,capture_output=True,text=True,timeout=10)
            except (OSError,subprocess.SubprocessError) as exc:
                raise ValueError("Managed cluster workload status unavailable") from exc
            return [{"asset":d["metadata"].get("annotations",{}).get("cyberforge.io/asset","unknown"),"name":d["metadata"]["name"],"desired":d["spec"].get("replicas",0),"ready":d.get("status",{}).get("readyReplicas",0)} for d in json.loads(result.stdout)["items"]]

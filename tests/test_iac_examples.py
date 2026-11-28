"""The shipped IaC examples must import exactly as examples/iac/README.md describes."""
import unittest
from pathlib import Path
from cyberforge import iac

ROOT=Path(__file__).resolve().parent.parent/"examples"/"iac"

def imported(fmt,name):
    r=iac.parse(fmt,(ROOT/name).read_text())
    host={a["asset_id"]:a["hostname"] for a in r["assets"]}
    return r,{(host[x["source_id"]],host[x["target_id"]]) for x in r["relationships"]}

class IacExamplesTest(unittest.TestCase):
    def test_kubernetes(self):
        r,links=imported("kubernetes","kubernetes.yaml")
        self.assertEqual(sorted(a["hostname"] for a in r["assets"]),["cronjob/db-backup","deployment/orders-api","deployment/web","ingress/storefront","service/orders-api","service/postgres","service/web","statefulset/postgres"])
        self.assertEqual({a["zone"] for a in r["assets"]},{"shop"})
        self.assertEqual(links,{("ingress/storefront","service/web"),("ingress/storefront","service/orders-api"),("service/web","deployment/web"),("service/orders-api","deployment/orders-api"),("service/postgres","statefulset/postgres")})
        self.assertEqual(iac.parse("helm",(ROOT/"kubernetes.yaml").read_text())["assets"],r["assets"])

    def test_kubectl_list_output(self):
        # kubectl get ... -o yaml returns one List document; its items import like separate manifests.
        listed="apiVersion: v1\nkind: List\nitems:\n"+"".join("- "+doc.replace("\n","\n  ").rstrip()+"\n" for doc in (ROOT/"kubernetes.yaml").read_text().split("\n---\n"))
        self.assertEqual(iac.parse("kubernetes",listed)["assets"],iac.parse("kubernetes",(ROOT/"kubernetes.yaml").read_text())["assets"])

    def test_compose(self):
        r,links=imported("compose","compose.yaml")
        self.assertEqual(len(r["assets"]),6)
        self.assertEqual(links,{("proxy","web"),("web","orders-api"),("orders-api","postgres"),("orders-api","redis"),("worker","postgres"),("worker","redis")})

    def test_terraform_plan(self):
        r,links=imported("terraform","terraform/plan.json")
        self.assertEqual(len(r["assets"]),8)
        n="module.network.terraform_data."
        self.assertEqual(links,{("terraform_data.load_balancer","terraform_data.web"),("terraform_data.web","terraform_data.orders_api"),("terraform_data.orders_api","terraform_data.database"),("terraform_data.orders_api","terraform_data.cache"),(n+"nat_gateway",n+"private_subnet"),(n+"private_subnet",n+"vpc")})

    def test_ansible_inventory(self):
        r,links=imported("ansible","ansible-inventory.yaml")
        self.assertEqual({a["hostname"]:a["zone"] for a in r["assets"]},{"lb-01.shop.example.test":"loadbalancers","web-01.shop.example.test":"webservers","web-02.shop.example.test":"webservers","db-01.shop.example.test":"databases"})
        self.assertEqual(links,set())
        self.assertNotIn("10.0.3.10",str(r))

if __name__=="__main__": unittest.main()

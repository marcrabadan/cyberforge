# Infrastructure-as-code import examples

These files build the infrastructure model from code you already have. Every example describes the same fictional order platform and imports without errors. `tests/test_iac_examples.py` checks that each one produces exactly the assets and dependencies listed below.

To import one:

1. Open **Infrastructure** and expand **Import from infrastructure as code**.
2. Choose the format and the file, then select **Preview resources**. Check the asset count, dependencies and warnings.
3. Select **Merge into model**.

The import reads resource names and declared relationships only. It never executes configuration, deploys anything, or stores values such as images, environment variables, plan attributes or host variables. Remove secrets before uploading anyway.

Merging adds assets and dependencies to the current model. Assets already in the model are kept as they are, and asset IDs are stable hashes, so importing the same file again does not create duplicates. Every imported asset gets criticality 3: set real criticality, and add any dependencies the import cannot see, in **Edit the model visually**. Do not use the dependency CSV import for this, because it replaces all relationships, including imported ones.

## What each format imports

| File | Format to choose | Assets | Dependencies created |
| --- | --- | --- | --- |
| [kubernetes.yaml](kubernetes.yaml) | Kubernetes manifests | 8, named like `kubectl` (`deployment/web`), zone = namespace | 5 |
| [compose.yaml](compose.yaml) | Docker Compose | 6, zone `Compose` | 6 |
| [terraform/plan.json](terraform/plan.json) | Terraform plan JSON | 8 resource addresses, zone `Terraform` | 6 |
| [ansible-inventory.yaml](ansible-inventory.yaml) | Ansible YAML inventory | 4 hosts, zone = group | none |

### Kubernetes and Helm

Imported kinds are Deployment, StatefulSet, DaemonSet, Pod, Service, Ingress, Job and CronJob. Dependencies are inferred in two cases:

- An **Ingress** depends on each Service named in its backends: `ingress/storefront → service/web` and `→ service/orders-api`.
- A **Service** depends on the workload whose pod labels match its selector, in the same namespace: `service/web → deployment/web`. If the selector matches more than one workload, the import warns and creates no link. Model that case as a redundancy group in the visual editor.

Calls between workloads, such as `orders-api → postgres`, are not visible in manifests. Add them after merging.

From a cluster or repository:

```bash
kubectl get deployments,statefulsets,daemonsets,services,ingresses,cronjobs -n shop -o yaml > shop.yaml
```

Helm charts must be rendered first. Choose **Rendered Helm manifests** for the output. For example, this repository's own chart:

```bash
helm template cyberforge helm/cyberforge > cyberforge-rendered.yaml
```

### Docker Compose

Each service becomes an asset, and each `depends_on` entry becomes a dependency. Both the list form and the long form with `condition:` work. Only the first YAML document is read, so merge override files first:

```bash
docker compose -f compose.yaml -f compose.override.yaml config > merged.yaml
```

### Terraform

Import the JSON form of a saved plan, not `.tf` files or state:

```bash
terraform plan -out=plan.tfplan
terraform show -json plan.tfplan > plan.json
```

`plan.json` here is real `terraform show -json` output, produced by Terraform 1.9.8 from [terraform/main.tf](terraform/main.tf). The example uses the built-in `terraform_data` resource so it can be planned without cloud credentials. With real providers, the assets take your resource addresses instead, such as `aws_lb.public` or `module.network.aws_subnet.private`.

How Terraform data is imported:

- Managed resources become assets. Resources that the plan only deletes are skipped.
- Dependencies come only from explicit `depends_on` lists, including those inside modules.
- References inside expressions (for example `subnet_id = aws_subnet.private.id`) are not imported.
- `depends_on` on resources that use `count` or `for_each` is not linked, because instance addresses such as `aws_instance.web[0]` differ from the configuration address.

### Ansible

Every host becomes a server asset. Its zone is the innermost group that lists it: when a host is listed in several groups, the last group read wins. Inventories carry no dependencies, and host and group variables are ignored. To use a dynamic or INI inventory, export it as YAML first:

```bash
ansible-inventory -i inventory.ini --list --yaml > inventory.yaml
```

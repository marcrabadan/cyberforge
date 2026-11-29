# Infrastructure inventory

The **Infrastructure** section holds the model every simulation, finding and exercise works from. Each asset has a type, a zone, a criticality from 1 to 5, and the fields and security attributes its type uses.

## Asset types

| Layer | Types |
| --- | --- |
| Endpoint | PC, OT or IoT device |
| Application | Application, service or API |
| Platform | Database, message queue, cache, identity provider, DNS |
| Compute | Server, hypervisor, virtual machine, Kubernetes cluster and node, storage |
| Network | Firewall, router, switch, load balancer, network segment |
| Other | Anything else, such as a production line or an appliance |

Attributes are recorded per type, for example:

- **Applications and data services:** how they are deployed, container image and digest, base OS, language and framework, internet exposure, listening ports, authentication and data classification.
- **Servers, VMs, nodes and PCs:** OS build, last patched date, installed patches, automatic updates, endpoint protection, and disk encryption on PCs.
- **Routers, firewalls and switches:** management access and protocols, SNMP version, administrator sign-in (AAA), configuration backup, routing protocols, BGP AS number and BGP peers.

## Relationships

| Relationship | Meaning | Failure spreads? |
| --- | --- | --- |
| Runs on | Where a workload runs: a server, hypervisor, virtual machine, Kubernetes cluster or node | Yes |
| Attached to | The network segment an asset needs | Yes |
| Depends on | Any other prerequisite | Yes |
| Connects to | Traffic for context, such as replication or management | No |

Group alternatives into a **redundancy group** when any one of them is enough, for example two web servers behind a load balancer or two uplinks. The dependent fails only when every member of the group fails. The architecture review reports **shared prerequisites**: a switch, network or SAN that every member of a group needs, so the redundancy does not cover it.

## Getting data in

- **Asset editor:** add or change one asset, its attributes, placement, networks, dependencies and redundancy groups.
- **CSV:** `asset_id,type,hostname,zone,criticality` plus optional fields and `attr.<name>` columns. Importing updates existing assets column by column, so a partial file never erases data.
- **Infrastructure as code (offline):** Kubernetes manifests and rendered Helm output, Docker Compose, Terraform plan JSON and Ansible inventories. See the [IaC examples](https://github.com/marcrabadan/cyberforge/tree/main/examples/iac).
- **Software per asset:** CycloneDX or SPDX SBOMs from syft, trivy or `docker sbom`, or an installed-software CSV. See [Vulnerability detection](Vulnerability-Detection.md).
- **Example environments:** ten complete models to start from. See [Example environments](Example-Environments.md).

Export assets and relationships as CSV to edit offline and import again.

[Home](Home.md)

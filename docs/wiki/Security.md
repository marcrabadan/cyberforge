# Security and limitations

Use high-entropy tokens and keep secrets outside source control. Optional principal configuration supports admin, editor and viewer roles with tenant-scoped projects. Audit journals are bounded and mutable, not immutable compliance evidence.

Use only authorized synthetic data. No production scanning, automatic production changes or real malware execution. Kubernetes controller deployments require a dedicated lab namespace, enforced network policies, restricted Pod Security admission, quotas and cleanup. Do not treat this as an arbitrary-code sandbox.

Verify source applicability, tenant isolation, backup/restore and real cluster behavior before any pilot. See the [roadmap](../roadmap.md) for acceptance gates.

[Home](Home.md)

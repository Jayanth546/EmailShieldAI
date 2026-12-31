# Security Exceptions and Risk Register

## 1. Pillow — CVE-2026-137940

**Status:** Open — awaiting upstream security fix
**Affected dependency:** Pillow 13.0.0
**Severity:** Moderate (reported by Red Hat)
**Detection:** pip-audit in GitHub Actions Security CI

### Description

CVE-2026-137940 describes a potential denial-of-service condition involving specific ImageMath operations on specially crafted images.

The current dependency audit identifies Pillow 13.0.0 as vulnerable. No confirmed patched version is currently available through the configured package index.

### Project impact

Pillow is a transitive dependency of:

- ReportLab 5.0.0
- Matplotlib 3.11.1

Both dependencies are retained to preserve PDF-generation and model-evaluation functionality.

The project currently has no direct Pillow imports in its application, ML, or test source directories. This reduces direct exposure but does not eliminate the dependency risk.

### Mitigation

1. Retain Pillow 13.0.0 until a verified patched release becomes available.
2. Do not downgrade to an affected version.
3. Avoid ImageMath division or modulo operations on untrusted images.
4. Keep pip-audit enabled in Security CI.
5. Monitor the upstream advisory for a verified fix.

### Risk acceptance

This is a temporary, documented dependency exception. The vulnerability is not resolved.

The dependency is retained to preserve existing functionality while monitoring for an upstream security fix.

### Review condition

Review this exception when:
- A patched Pillow release becomes available.
- The dependency tree changes.
- New image-processing functionality is introduced.
- The security audit reports updated vulnerability information.

**Resolution criteria:** Upgrade to a verified fixed Pillow release, run the full test suite, and confirm pip-audit no longer reports this vulnerability.

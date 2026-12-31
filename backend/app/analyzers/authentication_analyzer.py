
import re


class AuthenticationAnalyzer:
    """Evaluate SPF, DKIM and DMARC authentication results."""

    VALID_STATUSES = (
        "pass",
        "fail",
        "softfail",
        "neutral",
        "none",
        "temperror",
        "permerror",
    )

    def _extract_status(self, text, mechanism):
        if not text:
            return None

        pattern = (
            rf"\b{re.escape(mechanism)}\s*=\s*"
            rf"({'|'.join(self.VALID_STATUSES)})\b"
        )

        match = re.search(pattern, text, re.IGNORECASE)
        return match.group(1).lower() if match else None

    def _extract_received_spf_status(self, received_spf):
        if not received_spf:
            return None

        pattern = (
            rf"^\s*({'|'.join(self.VALID_STATUSES)})\b"
        )

        match = re.search(
            pattern, received_spf, re.IGNORECASE
        )

        return match.group(1).lower() if match else None

    def analyze(self, email):
        issues = []
        score = 0

        authentication_results = (
            email.get("authentication_results") or ""
        )
        received_spf = email.get("received_spf") or ""
        dkim_signature = email.get("dkim_signature")

        # SPF
        spf_auth_status = self._extract_status(
            authentication_results, "spf"
        )
        spf_received_status = (
            self._extract_received_spf_status(received_spf)
        )

        if spf_auth_status is not None:
            spf_status = spf_auth_status
            spf_source = "Authentication-Results"
        elif spf_received_status is not None:
            spf_status = spf_received_status
            spf_source = "Received-SPF"
        else:
            spf_status = "unknown"
            spf_source = None

        if spf_status == "fail":
            issues.append("SPF validation failed.")
            score += 60
        elif spf_status == "softfail":
            issues.append("SPF validation returned softfail.")
            score += 15
        elif spf_status == "unknown":
            issues.append("SPF header missing")
            score += 15
        elif spf_status in ("temperror", "permerror"):
            issues.append(
                f"SPF verification was inconclusive: {spf_status}."
            )

        # DKIM
        dkim_status = self._extract_status(
            authentication_results, "dkim"
        )
        dkim_status = dkim_status or "unknown"

        if dkim_status == "fail":
            issues.append("DKIM validation failed.")
            score += 30
        elif dkim_status == "unknown" and not dkim_signature:
            issues.append("DKIM signature missing")
            score += 15
        elif dkim_status in ("temperror", "permerror"):
            issues.append(
                f"DKIM verification was inconclusive: {dkim_status}."
            )

        # DMARC
        dmarc_status = self._extract_status(
            authentication_results, "dmarc"
        )
        dmarc_status = dmarc_status or "unknown"

        if dmarc_status == "fail":
            issues.append("DMARC validation failed.")
            score += 40
        elif dmarc_status in ("temperror", "permerror"):
            issues.append(
                f"DMARC verification was inconclusive: {dmarc_status}."
            )

        return {
            "score": min(score, 100),
            "issues": issues,
            "checks": {
                "spf": {
                    "status": spf_status,
                    "source": spf_source,
                },
                "dkim": {
                    "status": dkim_status,
                    "signature_present": bool(dkim_signature),
                },
                "dmarc": {
                    "status": dmarc_status,
                },
            },
        }

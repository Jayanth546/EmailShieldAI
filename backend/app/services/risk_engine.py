
class RiskEngine:
    SAFE_THRESHOLD = 30
    PHISHING_THRESHOLD = 70
    MAX_SPAM_SCORE = 40

    def _safe_score(self, result):
        """Return a valid non-negative analyzer score."""
        try:
            score = float(result.get("score", 0))
            return max(0, round(score))
        except (TypeError, ValueError, AttributeError):
            return 0

    def _build_reasons(
        self,
        header_result,
        url_result,
        body_result,
        attachment_result,
        authentication_result,
        spam_result,
    ):
        reasons = []

        analyzers = [
            ("header", header_result,
             "Suspicious email header indicators detected."),
            ("url", url_result,
             "Suspicious URL indicators detected."),
            ("body", body_result,
             "Suspicious language or content detected in the email body."),
            ("attachment", attachment_result,
             "Suspicious attachment indicators detected."),
            ("authentication", authentication_result,
             "Email authentication checks produced security warnings."),
        ]

        for category, result, message in analyzers:
            score = self._safe_score(result)

            if score > 0:
                reasons.append({
                    "category": category,
                    "message": message,
                    "score": score,
                })

        if spam_result:
            try:
                probability = float(
                    spam_result.get("spam_probability", 0.0)
                )
                probability = max(0.0, min(1.0, probability))
            except (TypeError, ValueError, AttributeError):
                probability = 0.0

            ml_score = round(
                probability * self.MAX_SPAM_SCORE
            )

            if probability > 0:
                reasons.append({
                    "category": "machine_learning",
                    "message": (
                        f"Machine-learning model estimated "
                        f"spam probability of {probability:.1%}. "
                        f"This contributes {ml_score} "
                        f"points to the overall risk score."
                    ),
                    "score": ml_score,
                })

        if not reasons:
            reasons.append({
                "category": "general",
                "message": (
                    "No significant security risk indicators detected."
                ),
                "score": 0,
            })

        return reasons

    def analyze(
        self,
        header_result,
        url_result,
        body_result,
        attachment_result,
        authentication_result,
        spam_result=None,
    ):
        results = [
            header_result,
            url_result,
            body_result,
            attachment_result,
            authentication_result,
        ]

        rule_based_score = sum(
            self._safe_score(result)
            for result in results
        )

        spam_score = 0

        if spam_result:
            try:
                probability = float(
                    spam_result.get("spam_probability", 0.0)
                )
                probability = max(0.0, min(1.0, probability))
            except (TypeError, ValueError, AttributeError):
                probability = 0.0

            spam_score = round(
                probability * self.MAX_SPAM_SCORE
            )

        total_score = min(
            rule_based_score + spam_score,
            100,
        )

        if total_score >= self.PHISHING_THRESHOLD:
            verdict = "PHISHING"
        elif total_score >= self.SAFE_THRESHOLD:
            verdict = "SUSPICIOUS"
        else:
            verdict = "SAFE"

        reasons = self._build_reasons(
            header_result,
            url_result,
            body_result,
            attachment_result,
            authentication_result,
            spam_result,
        )

        return {
            "total_score": total_score,
            "verdict": verdict,
            "rule_based_score": rule_based_score,
            "spam_score": spam_score,
            "reasons": reasons,
            "details": {
                "header": header_result,
                "url": url_result,
                "body": body_result,
                "attachment": attachment_result,
                "authentication": authentication_result,
                "spam": spam_result,
            },
        }

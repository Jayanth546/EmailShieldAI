
from email.utils import parseaddr


class HeaderAnalyzer:

    def analyze(self, email_data):
        issues = []

        sender = email_data.get("from") or ""
        message_id = email_data.get("message_id")
        reply_to = email_data.get("reply_to")

        if not sender:
            issues.append("Missing From header")

        if not message_id:
            issues.append("Missing Message-ID")

        if reply_to:
            reply_address = parseaddr(reply_to)[1].lower()
            sender_address = parseaddr(sender)[1].lower()

            if not sender_address or (
                reply_address
                and reply_address != sender_address
            ):
                issues.append("Reply-To differs from From")

        return {
            "score": len(issues) * 10,
            "issues": issues,
        }

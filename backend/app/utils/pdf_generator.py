
from datetime import datetime, timezone
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import (
    getSampleStyleSheet,
    ParagraphStyle,
)
from reportlab.lib.units import mm
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


class PDFGenerator:
    """Generate detailed EmailShieldAI security reports."""

    def generate(self, result, filename):

        doc = SimpleDocTemplate(
            filename,
            pagesize=A4,
            rightMargin=18 * mm,
            leftMargin=18 * mm,
            topMargin=15 * mm,
            bottomMargin=15 * mm,
        )

        styles = getSampleStyleSheet()

        styles.add(
            ParagraphStyle(
                name="ReportSubtitle",
                parent=styles["Normal"],
                fontSize=9,
                alignment=1,
                textColor=colors.grey,
                spaceAfter=12,
            )
        )

        styles.add(
            ParagraphStyle(
                name="SectionTitle",
                parent=styles["Heading2"],
                textColor=colors.HexColor("#17365D"),
                spaceBefore=11,
                spaceAfter=6,
            )
        )

        styles.add(
            ParagraphStyle(
                name="SmallText",
                parent=styles["BodyText"],
                fontSize=8,
                leading=11,
                spaceAfter=4,
            )
        )

        story = []

        # --------------------------------------------------
        # Helper functions
        # --------------------------------------------------

        def safe_text(value):
            return escape(str(value)).replace("\n", "<br/>")

        def paragraph(value, style="BodyText"):
            return Paragraph(
                safe_text(value),
                styles[style],
            )

        def bold_paragraph(value):
            return Paragraph(
                f"<b>{escape(str(value))}</b>",
                styles["BodyText"],
            )

        def add_section(title):
            story.append(
                Paragraph(
                    safe_text(title),
                    styles["SectionTitle"],
                )
            )

        def add_findings(analyzer):
            analyzer = analyzer or {}

            score = analyzer.get("score", 0)
            issues = analyzer.get("issues") or []

            story.append(
                paragraph(f"Section score: {score}")
            )

            if issues:
                for issue in issues:
                    story.append(
                        paragraph(f"- {issue}", "SmallText")
                    )
            else:
                story.append(
                    paragraph("No issues detected.")
                )

        def probability(value):
            try:
                return f"{float(value) * 100:.1f}%"
            except (TypeError, ValueError):
                return "Unavailable"

        # --------------------------------------------------
        # Analysis data
        # --------------------------------------------------

        risk = result.get("risk") or {}
        spam = result.get("spam") or {}

        risk_level = (
            result.get("risk_level")
            or risk.get("verdict")
            or "Unknown"
        )

        total_score = result.get(
            "total_score",
            risk.get("total_score", 0),
        )

        rule_based_score = risk.get(
            "rule_based_score",
            "Unavailable",
        )

        spam_score = risk.get(
            "spam_score",
            "Unavailable",
        )

        risk_normalized = str(risk_level).lower()

        # --------------------------------------------------
        # Report header
        # --------------------------------------------------

        story.append(
            Paragraph(
                "EmailShieldAI Security Report",
                styles["Title"],
            )
        )

        story.append(
            Paragraph(
                "Email threat analysis and risk assessment",
                styles["ReportSubtitle"],
            )
        )

        generated_at = datetime.now(
            timezone.utc
        ).strftime("%Y-%m-%d %H:%M:%S UTC")

        story.append(
            paragraph(f"Report generated: {generated_at}")
        )

        story.append(Spacer(1, 10))

        # --------------------------------------------------
        # 1. Overall security assessment
        # --------------------------------------------------

        add_section("1. Overall Security Assessment")

        risk_table = [
            [
                bold_paragraph("Risk Level"),
                paragraph(risk_level),
            ],
            [
                bold_paragraph("Total Risk Score"),
                paragraph(f"{total_score}/100"),
            ],
            [
                bold_paragraph("Rule-Based Score"),
                paragraph(rule_based_score),
            ],
            [
                bold_paragraph("ML Spam Contribution"),
                paragraph(spam_score),
            ],
        ]

        summary_table = Table(
            risk_table,
            colWidths=[65 * mm, 95 * mm],
            repeatRows=0,
        )

        if risk_normalized in ("phishing", "dangerous"):
            risk_color = colors.HexColor("#FCE4E4")
        elif risk_normalized == "suspicious":
            risk_color = colors.HexColor("#FFF2CC")
        elif risk_normalized == "safe":
            risk_color = colors.HexColor("#E2F0D9")
        else:
            risk_color = colors.HexColor("#EEEEEE")

        summary_table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), risk_color),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ])
        )

        story.append(summary_table)
        story.append(Spacer(1, 8))

        # --------------------------------------------------
        # 2. Header analysis
        # --------------------------------------------------

        add_section("2. Header Analysis")
        add_findings(result.get("header"))

        # --------------------------------------------------
        # 3. URL analysis
        # --------------------------------------------------

        add_section("3. URL Analysis")
        add_findings(result.get("url"))

        # --------------------------------------------------
        # 4. Body analysis
        # --------------------------------------------------

        add_section("4. Email Body Analysis")

        body = result.get("body") or {}

        add_findings(body)

        semantic_findings = body.get(
            "semantic_findings", []
        )

        if semantic_findings:
            story.append(
                bold_paragraph("Semantic Findings")
            )

            for finding in semantic_findings:
                category = finding.get(
                    "category",
                    "Unknown",
                )

                matches = finding.get("matches") or []

                story.append(
                    paragraph(
                        f"- {category}: {', '.join(map(str, matches))}",
                        "SmallText",
                    )
                )

        # --------------------------------------------------
        # 5. Attachment analysis
        # --------------------------------------------------

        add_section("5. Attachment Analysis")
        add_findings(result.get("attachment"))

        # --------------------------------------------------
        # 6. Authentication analysis
        # --------------------------------------------------

        add_section("6. Email Authentication Analysis")

        authentication = result.get("authentication") or {}

        add_findings(authentication)

        checks = authentication.get("checks") or {}

        if checks:
            auth_rows = [
                [
                    bold_paragraph("Authentication Check"),
                    bold_paragraph("Status"),
                    bold_paragraph("Details"),
                ]
            ]

            for mechanism in ("spf", "dkim", "dmarc"):

                check = checks.get(mechanism) or {}

                status = check.get("status", "unknown")

                source = check.get("source")

                details = []

                if source:
                    details.append(f"Source: {source}")

                if mechanism == "dkim":
                    signature = check.get(
                        "signature_present"
                    )

                    details.append(
                        "Signature present: "
                        + ("Yes" if signature else "No")
                    )

                auth_rows.append([
                    paragraph(mechanism.upper()),
                    paragraph(status),
                    paragraph("; ".join(details) or "-"),
                ])

            auth_table = Table(
                auth_rows,
                colWidths=[42 * mm, 35 * mm, 83 * mm],
                repeatRows=1,
            )

            auth_table.setStyle(
                TableStyle([
                    (
                        "BACKGROUND",
                        (0, 0),
                        (-1, 0),
                        colors.HexColor("#D9EAF7"),
                    ),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ])
            )

            story.append(auth_table)

        # --------------------------------------------------
        # 7. Machine learning analysis
        # Keep heading and table together on the same page.
        # --------------------------------------------------

        spam_label = spam.get("label", "Unavailable")
        spam_probability = spam.get("spam_probability")
        ham_probability = spam.get("ham_probability")

        spam_rows = [
            [
                bold_paragraph("Prediction"),
                paragraph(spam_label),
            ],
            [
                bold_paragraph("Spam Probability"),
                paragraph(probability(spam_probability)),
            ],
            [
                bold_paragraph("Ham Probability"),
                paragraph(probability(ham_probability)),
            ],
        ]

        spam_table = Table(
            spam_rows,
            colWidths=[65 * mm, 95 * mm],
        )

        spam_table.setStyle(
            TableStyle([
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ])
        )

        ml_section = [
            Paragraph(
                "7. Machine Learning Spam Analysis",
                styles["SectionTitle"],
            ),
            spam_table,
            Spacer(1, 6),
            paragraph(
                "Machine-learning probabilities are model "
                "predictions, not proof that an email is malicious.",
                "SmallText",
            ),
        ]

        story.append(KeepTogether(ml_section))

        # --------------------------------------------------
        # 8. Risk assessment evidence
        # --------------------------------------------------

        add_section("8. Risk Assessment Evidence")

        reasons = risk.get("reasons") or []

        if reasons:
            for reason in reasons:

                category = reason.get(
                    "category",
                    "general",
                )

                message = reason.get("message", "")
                score = reason.get("score", 0)

                story.append(
                    paragraph(
                        f"- [{category}] {message} "
                        f"(Contribution: {score})",
                        "SmallText",
                    )
                )
        else:
            story.append(
                paragraph(
                    "No detailed risk explanations available."
                )
            )

        # --------------------------------------------------
        # 9. Recommendation
        # --------------------------------------------------

        add_section("9. Security Recommendation")

        if risk_normalized == "safe":
            recommendation = (
                "The analyzed indicators did not identify "
                "significant security risks. Continue to verify "
                "unexpected requests before sharing sensitive "
                "information."
            )

        elif risk_normalized == "suspicious":
            recommendation = (
                "Exercise caution. Verify the sender through "
                "an independent trusted channel. Avoid clicking "
                "links or opening attachments until the message "
                "is verified."
            )

        elif risk_normalized in ("phishing", "dangerous"):
            recommendation = (
                "This email has a high risk score. Do not interact "
                "with suspicious links or attachments. Report the "
                "message according to your organization's security "
                "procedures."
            )

        else:
            recommendation = (
                "The security verdict is unavailable. Treat this "
                "message cautiously until its analysis is reviewed."
            )

        story.append(paragraph(recommendation))

        story.append(Spacer(1, 12))

        story.append(
            paragraph(
                "This report is an automated security assessment. "
                "Its findings should be reviewed alongside other "
                "security controls and context.",
                "SmallText",
            )
        )

        # --------------------------------------------------
        # Generate PDF
        # --------------------------------------------------

        doc.build(story)

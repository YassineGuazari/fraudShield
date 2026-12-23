"""Génération des rapports analytiques (journalier, hebdomadaire, mensuel) et exports CSV / Excel / PDF."""
import csv
from datetime import datetime
import io
from typing import Any

from fpdf import FPDF, XPos, YPos
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill


def _bucket_key(dt: datetime, period: str) -> str:
    if period == "weekly":
        iso = dt.isocalendar()
        return f"{iso.year}-S{iso.week:02d}"
    if period == "monthly":
        return dt.strftime("%Y-%m")
    return dt.strftime("%Y-%m-%d")


def build_period_summary(items: list[dict[str, Any]], period: str = "daily") -> list[dict[str, Any]]:
    buckets: dict[str, dict[str, Any]] = {}
    for item in items:
        raw_date = item.get("date")
        if not raw_date:
            continue
        dt = datetime.fromisoformat(raw_date) if isinstance(raw_date, str) else raw_date
        key = _bucket_key(dt, period)
        row = buckets.setdefault(
            key,
            {
                "period_label": key,
                "total_transactions": 0,
                "normal_count": 0,
                "fraud_count": 0,
                "fraud_rate": 0.0,
                "total_amount": 0.0,
                "fraud_amount": 0.0,
            },
        )
        amt = float(item.get("amount", 0.0))
        is_fraud = item.get("prediction") == "FRAUDE"
        row["total_transactions"] += 1
        row["total_amount"] += amt
        if is_fraud:
            row["fraud_count"] += 1
            row["fraud_amount"] += amt
        else:
            row["normal_count"] += 1

    ordered = []
    for key in sorted(buckets.keys()):
        entry = buckets[key]
        total = entry["total_transactions"]
        entry["total_amount"] = round(entry["total_amount"], 2)
        entry["fraud_amount"] = round(entry["fraud_amount"], 2)
        entry["fraud_rate"] = round(entry["fraud_count"] / total * 100, 2) if total else 0.0
        ordered.append(entry)
    return ordered


def export_transactions_csv(items: list[dict[str, Any]]) -> bytes:
    stream = io.StringIO()
    stream.write("\ufeff")
    fields = [
        "id",
        "date",
        "time",
        "amount",
        "merchant",
        "channel",
        "country",
        "prediction",
        "probability",
        "risk_level",
        "status",
        "model_mode",
        "reasons",
    ]
    writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for tx in items:
        row = {**tx}
        if isinstance(row.get("reasons"), list):
            row["reasons"] = " | ".join(row["reasons"])
        writer.writerow(row)
    return stream.getvalue().encode("utf-8")


def export_transactions_excel(
    items: list[dict[str, Any]],
    summary_rows: list[dict[str, Any]] | None = None,
) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Transactions"

    header_fill = PatternFill(start_color="153B68", end_color="153B68", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    headers = [
        "ID",
        "Date",
        "Time (s)",
        "Montant ($)",
        "Marchand",
        "Canal",
        "Zone",
        "Prédiction",
        "Probabilité (%)",
        "Risque",
        "Statut Alerte",
        "Mode",
        "Facteurs",
    ]
    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font

    for tx in items:
        reasons = tx.get("reasons", [])
        ws.append(
            [
                tx.get("id"),
                tx.get("date"),
                tx.get("time"),
                tx.get("amount"),
                tx.get("merchant"),
                tx.get("channel"),
                tx.get("country"),
                tx.get("prediction"),
                round(float(tx.get("probability", 0)) * 100, 2),
                tx.get("risk_level"),
                tx.get("status"),
                tx.get("model_mode"),
                " | ".join(reasons) if isinstance(reasons, list) else str(reasons),
            ]
        )

    for col in ws.columns:
        max_len = max((len(str(c.value or "")) for c in col), default=10)
        ws.column_dimensions[col[0].column_letter].width = min(42, max(12, max_len + 3))

    if summary_rows is not None:
        ws_sum = wb.create_sheet("Synthèse Périodes")
        sum_headers = [
            "Période",
            "Total Transactions",
            "Normales",
            "Fraudes",
            "Taux Fraude (%)",
            "Volume Total ($)",
            "Montant Fraudes ($)",
        ]
        ws_sum.append(sum_headers)
        for col_idx in range(1, len(sum_headers) + 1):
            cell = ws_sum.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
        for row in summary_rows:
            ws_sum.append(
                [
                    row["period_label"],
                    row["total_transactions"],
                    row["normal_count"],
                    row["fraud_count"],
                    row["fraud_rate"],
                    row["total_amount"],
                    row["fraud_amount"],
                ]
            )
        for col in ws_sum.columns:
            max_len = max((len(str(c.value or "")) for c in col), default=10)
            ws_sum.column_dimensions[col[0].column_letter].width = min(30, max(14, max_len + 3))

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _ascii_safe(text: Any) -> str:
    """Normalise les caractères hors latin-1 pour les polices intégrées FPDF."""
    return str(text or "").encode("latin-1", "replace").decode("latin-1")


def export_report_pdf(
    stats: dict[str, Any],
    summary_rows: list[dict[str, Any]],
    alerts: list[dict[str, Any]],
    period_label: str,
) -> bytes:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(21, 59, 104)
    pdf.cell(0, 10, _ascii_safe("FraudShield - Rapport Analytique de Sécurité"), ln=0, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(90, 100, 115)
    pdf.cell(
        0,
        6,
        _ascii_safe(f"Période : {period_label} | Mode moteur : {stats.get('model_mode', 'demo_rule')}"),
        ln=0, new_x=XPos.LMARGIN, new_y=YPos.NEXT,
    )
    pdf.ln(4)

    # KPIs
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(20, 30, 45)
    pdf.cell(0, 8, _ascii_safe("1. Indicateurs Clés"), ln=0, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_font("Helvetica", "", 10)
    kpis = [
        ("Transactions analysées", stats.get("total", 0)),
        ("Transactions normales", stats.get("normal", 0)),
        ("Fraudes détectées", stats.get("frauds", 0)),
        ("Taux de fraude", f"{stats.get('fraud_rate', 0)}%"),
        ("Volume total", f"{stats.get('total_volume', 0):,.2f} $"),
        ("Montant frauduleux détecté", f"{stats.get('amount_flagged', 0):,.2f} $"),
    ]
    for label, val in kpis:
        pdf.cell(75, 7, _ascii_safe(label), border=1)
        pdf.cell(60, 7, _ascii_safe(val), border=1, ln=0, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(5)

    # Period breakdown
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, _ascii_safe("2. Analyse par Période"), ln=0, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "B", 9)
    cols = [("Période", 32), ("Total", 22), ("Normales", 24), ("Fraudes", 24), ("Taux %", 24), ("Montant Fraudes", 40)]
    for title, width in cols:
        pdf.cell(width, 7, _ascii_safe(title), border=1)
    pdf.ln()

    pdf.set_font("Helvetica", "", 9)
    if summary_rows:
        for row in summary_rows[-20:]:
            pdf.cell(32, 6, _ascii_safe(row["period_label"]), border=1)
            pdf.cell(22, 6, str(row["total_transactions"]), border=1)
            pdf.cell(24, 6, str(row["normal_count"]), border=1)
            pdf.cell(24, 6, str(row["fraud_count"]), border=1)
            pdf.cell(24, 6, f"{row['fraud_rate']}%", border=1)
            pdf.cell(40, 6, f"{row['fraud_amount']:,.2f} $", border=1, ln=0, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    else:
        pdf.cell(166, 7, _ascii_safe("Aucune transaction enregistrée sur cette période."), border=1, ln=0, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(5)

    # Recent alerts
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, _ascii_safe("3. Alertes Récentes"), ln=0, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 9)
    if alerts:
        for a in alerts[:12]:
            line = (
                f"#{a.get('id')} | Tx #{a.get('transaction_id')} | "
                f"{a.get('risk_level')} ({round(float(a.get('fraud_probability', 0)) * 100, 1)}%) | "
                f"Statut: {a.get('status')} | {a.get('description', '')[:55]}"
            )
            pdf.cell(0, 6, _ascii_safe(line), ln=0, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    else:
        pdf.cell(0, 6, _ascii_safe("Aucune alerte détectée."), ln=0, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    return bytes(pdf.output())


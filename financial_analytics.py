"""Deterministic, organization-scoped financial analytics for ManagerWS.

This module deliberately contains no database or network access. It receives only
records already scoped to one organization by the application route.
"""
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

ZERO = Decimal("0.00")
CENT = Decimal("0.01")
MONTH_LABELS = ("Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic")


def _decimal(value):
    try:
        result = Decimal(str(value if value is not None else 0))
        if not result.is_finite():
            return ZERO
        return result
    except (InvalidOperation, TypeError, ValueError):
        return ZERO


def _date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return None


def _remaining_installment(installment):
    amount_due = _decimal(getattr(installment, "amount_due", 0))
    amount_paid = _decimal(getattr(installment, "amount_paid", 0))
    fee_due = _decimal(getattr(installment, "late_fee_due", 0))
    fee_paid = _decimal(getattr(installment, "late_fee_paid", 0))
    return max(ZERO, amount_due - amount_paid) + max(ZERO, fee_due - fee_paid)


def _percent(numerator, denominator):
    if denominator <= ZERO:
        return Decimal("0.0")
    return (numerator * Decimal("100") / denominator).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def _month_start(year, month):
    return date(year, month, 1)


def _shift_month(year, month, offset):
    absolute = year * 12 + (month - 1) + offset
    return absolute // 12, absolute % 12 + 1


def build_financial_analysis(credits, payments, now=None):
    """Build a consistent set of portfolio metrics from one tenant's records."""
    now = now or datetime.utcnow()
    today = _date(now) or date.today()
    credits = list(credits or [])
    payments = list(payments or [])

    total_receivable = sum((_decimal(getattr(c, "total", 0)) for c in credits), ZERO)
    collected_total = sum((_decimal(getattr(c, "paid", 0)) for c in credits), ZERO)
    outstanding_total = sum((
        max(ZERO, _decimal(getattr(c, "total", 0)) - _decimal(getattr(c, "paid", 0)))
        for c in credits
    ), ZERO)

    monthly_labels = []
    monthly_values = []
    month_totals = []
    for offset in range(-5, 1):
        year, month = _shift_month(today.year, today.month, offset)
        monthly_labels.append(f"{MONTH_LABELS[month - 1]} {str(year)[-2:]}")
        amount = ZERO
        for payment in payments:
            paid_at = _date(getattr(payment, "date", None))
            if (
                getattr(payment, "status", "posted") == "posted"
                and paid_at is not None
                and paid_at.year == year
                and paid_at.month == month
            ):
                amount += _decimal(getattr(payment, "amount", 0))
        amount = amount.quantize(CENT, rounding=ROUND_HALF_UP)
        month_totals.append(amount)
        monthly_values.append(float(amount))

    credit_by_id = {getattr(c, "id", None): c for c in credits}
    aging = {
        "1–7 días": ZERO,
        "8–30 días": ZERO,
        "31–60 días": ZERO,
        "61+ días": ZERO,
    }
    overdue_total = ZERO
    forecast = {
        "Próximos 30 días": ZERO,
        "Días 31–60": ZERO,
        "Días 61–90": ZERO,
    }
    exposures = {}

    for credit in credits:
        client = getattr(credit, "client", None)
        client_name = getattr(client, "name", None) or f"Crédito #{getattr(credit, 'id', '—')}"
        client_id = getattr(credit, "client_id", None) or getattr(credit, "id", client_name)
        balance = max(
            ZERO,
            _decimal(getattr(credit, "total", 0)) - _decimal(getattr(credit, "paid", 0)),
        )
        exposures[client_id] = exposures.get(client_id, {"name": client_name, "balance": ZERO})
        exposures[client_id]["balance"] += balance

        grace_days = max(0, int(getattr(credit, "grace_days", 0) or 0))
        for installment in (getattr(credit, "installments", None) or []):
            installment_balance = _remaining_installment(installment)
            if installment_balance <= ZERO:
                continue
            due = _date(getattr(installment, "due_date", None))
            if due is None:
                continue
            effective_due = due + timedelta(days=grace_days)
            if effective_due < today:
                days_late = max(1, (today - effective_due).days)
                overdue_total += installment_balance
                if days_late <= 7:
                    aging["1–7 días"] += installment_balance
                elif days_late <= 30:
                    aging["8–30 días"] += installment_balance
                elif days_late <= 60:
                    aging["31–60 días"] += installment_balance
                else:
                    aging["61+ días"] += installment_balance
            elif due >= today:
                days_until_due = (due - today).days
                if days_until_due <= 30:
                    forecast["Próximos 30 días"] += installment_balance
                elif days_until_due <= 60:
                    forecast["Días 31–60"] += installment_balance
                elif days_until_due <= 90:
                    forecast["Días 61–90"] += installment_balance

    overdue_total = overdue_total.quantize(CENT, rounding=ROUND_HALF_UP)
    for key in aging:
        aging[key] = aging[key].quantize(CENT, rounding=ROUND_HALF_UP)
    for key in forecast:
        forecast[key] = forecast[key].quantize(CENT, rounding=ROUND_HALF_UP)

    recovery_rate = _percent(collected_total, total_receivable)
    delinquency_rate = _percent(overdue_total, outstanding_total)
    top_exposures = sorted(
        (
            {"name": item["name"], "balance": item["balance"].quantize(CENT, rounding=ROUND_HALF_UP)}
            for item in exposures.values()
        ),
        key=lambda item: item["balance"],
        reverse=True,
    )[:5]

    insights = []
    if not credits:
        insights.append("Todavía no hay créditos registrados para generar indicadores de cartera.")
    else:
        if overdue_total > ZERO and delinquency_rate >= Decimal("20"):
            insights.append(
                f"La mora representa {delinquency_rate}% del saldo pendiente; conviene revisar primero los vencimientos de mayor antigüedad."
            )
        elif overdue_total > ZERO:
            insights.append(
                f"Hay {overdue_total.quantize(CENT)} de saldo vencido. Prioriza el seguimiento antes de que aumente su antigüedad."
            )
        else:
            insights.append("No se detecta saldo vencido en las cuotas registradas al corte del análisis.")

        if len(month_totals) >= 2 and month_totals[-2] > ZERO and month_totals[-1] < month_totals[-2]:
            insights.append("La cobranza del mes actual está por debajo del mes anterior; revisa los compromisos y seguimientos pendientes.")
        elif month_totals[-1] > ZERO:
            insights.append("La cobranza del mes actual ya registra movimientos; compara el resultado al cierre del período.")
        if recovery_rate < Decimal("50"):
            insights.append("La recuperación acumulada es inferior al 50% del total contractual registrado.")
        else:
            insights.append("La recuperación acumulada supera el 50% del total contractual registrado.")

    return {
        "total_receivable": total_receivable.quantize(CENT, rounding=ROUND_HALF_UP),
        "collected_total": collected_total.quantize(CENT, rounding=ROUND_HALF_UP),
        "outstanding_total": outstanding_total.quantize(CENT, rounding=ROUND_HALF_UP),
        "overdue_total": overdue_total,
        "recovery_rate": recovery_rate,
        "delinquency_rate": delinquency_rate,
        "monthly_labels": monthly_labels,
        "monthly_values": monthly_values,
        "overdue_aging": [{"label": key, "amount": value} for key, value in aging.items()],
        "forecast": [{"label": key, "amount": value} for key, value in forecast.items()],
        "top_exposures": top_exposures,
        "insights": insights,
        "as_of": today.isoformat(),
    }

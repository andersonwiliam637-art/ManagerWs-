from datetime import datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace

from financial_analytics import build_financial_analysis


def credit(*, credit_id=1, total="1000.00", paid="400.00", grace_days=0, installments=None, client_name="Cliente Uno"):
    return SimpleNamespace(
        id=credit_id,
        client_id=credit_id,
        total=Decimal(total),
        paid=Decimal(paid),
        grace_days=grace_days,
        installments=installments or [],
        client=SimpleNamespace(name=client_name),
    )


def installment(due_date, *, due="100.00", paid="0.00", fee="0.00", fee_paid="0.00"):
    return SimpleNamespace(
        due_date=due_date,
        amount_due=Decimal(due),
        amount_paid=Decimal(paid),
        late_fee_due=Decimal(fee),
        late_fee_paid=Decimal(fee_paid),
    )


def test_analysis_calculates_portfolio_recovery_and_delinquency():
    now = datetime(2026, 12, 4, 12, 0)
    loan = credit(
        total="1000", paid="400",
        installments=[installment(now.date() - timedelta(days=12), due="200", paid="50", fee="10")],
    )
    result = build_financial_analysis([loan], [], now=now)

    assert result["total_receivable"] == Decimal("1000.00")
    assert result["collected_total"] == Decimal("400.00")
    assert result["outstanding_total"] == Decimal("600.00")
    assert result["overdue_total"] == Decimal("160.00")
    assert result["recovery_rate"] == Decimal("40.0")
    assert result["delinquency_rate"] == Decimal("26.7")


def test_grace_period_is_applied_before_assigning_aging_bucket():
    now = datetime(2026, 12, 4, 12, 0)
    loan = credit(
        grace_days=3,
        installments=[installment(now.date() - timedelta(days=14))],
    )
    result = build_financial_analysis([loan], [], now=now)
    buckets = {row["label"]: row["amount"] for row in result["overdue_aging"]}

    assert buckets["8–30 días"] == Decimal("100.00")
    assert buckets["1–7 días"] == Decimal("0.00")


def test_forecast_groups_future_installments_into_30_60_90_day_windows():
    now = datetime(2026, 12, 4, 12, 0)
    loan = credit(installments=[
        installment(now.date() + timedelta(days=15), due="100"),
        installment(now.date() + timedelta(days=45), due="200"),
        installment(now.date() + timedelta(days=75), due="300"),
    ])
    result = build_financial_analysis([loan], [], now=now)
    forecast = {row["label"]: row["amount"] for row in result["forecast"]}

    assert forecast["Próximos 30 días"] == Decimal("100.00")
    assert forecast["Días 31–60"] == Decimal("200.00")
    assert forecast["Días 61–90"] == Decimal("300.00")


def test_monthly_trend_excludes_reversed_payments_and_outside_period():
    now = datetime(2026, 12, 4, 12, 0)
    payments = [
        SimpleNamespace(date=datetime(2026, 12, 1), amount=Decimal("100"), status="posted"),
        SimpleNamespace(date=datetime(2026, 12, 2), amount=Decimal("50"), status="reversed"),
        SimpleNamespace(date=datetime(2026, 7, 31), amount=Decimal("20"), status="posted"),
        SimpleNamespace(date=datetime(2026, 6, 30), amount=Decimal("90"), status="posted"),
    ]
    result = build_financial_analysis([], payments, now=now)

    assert result["monthly_labels"][-1] == "Dic 26"
    assert result["monthly_values"][-1] == 100.0
    assert result["monthly_values"][0] == 20.0


def test_empty_portfolio_returns_zero_rates_and_safe_insight():
    result = build_financial_analysis([], [], now=datetime(2026, 12, 4))

    assert result["recovery_rate"] == Decimal("0.0")
    assert result["delinquency_rate"] == Decimal("0.0")
    assert "Todavía no hay créditos" in result["insights"][0]

"""Fixtures compartilhadas pelos testes."""
from datetime import date
from decimal import Decimal

import pandas as pd
import pytest

import analytics as an


@pytest.fixture
def df_exemplo() -> pd.DataFrame:
    """Dezembro/2026 + um registro de novembro. Valores escolhidos para contas fáceis.
    19/12/2026 é sábado; 18/12 é sexta; 20/12 é domingo."""
    linhas = [
        # id, data, dia_semana, mes, turno, volumes, valor, dev, desc, obs
        (1, date(2026, 11, 30), "Segunda-feira", "2026-11", "Diurno", 100, Decimal("100.00"), 0, Decimal("0.00"), None),
        (2, date(2026, 12, 18), "Sexta-feira", "2026-12", "Diurno", 100, Decimal("100.00"), 5, Decimal("10.00"), None),
        (3, date(2026, 12, 18), "Sexta-feira", "2026-12", "Noturno", 50, Decimal("100.00"), 0, Decimal("0.00"), "chuva"),
        (4, date(2026, 12, 19), "Sábado", "2026-12", "Diurno", 120, Decimal("150.00"), 10, Decimal("0.00"), None),
        (5, date(2026, 12, 20), "Domingo", "2026-12", "Vespertino", 80, Decimal("150.00"), 0, Decimal("20.00"), None),
    ]
    cols = ["id", "data", "dia_semana", "mes", "turno", "volumes", "valor_diaria",
            "devolucoes", "descontos", "observacoes"]
    return an.preparar(pd.DataFrame(linhas, columns=cols))

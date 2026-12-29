import io

from openpyxl import load_workbook

import analytics as an
import exportacao as ex


def test_excel_tem_duas_abas_e_totais(df_exemplo):
    dez = an.fechamento_mensal(df_exemplo, "2026-12")
    res = an.resumo(dez)
    wb = load_workbook(io.BytesIO(ex.gerar_excel(dez, res, "Fechamento - Dezembro/2026")))
    assert wb.sheetnames == ["Resumo", "Carregamentos"]
    resumo, det = wb["Resumo"], wb["Carregamentos"]
    assert resumo["A1"].value == "Fechamento - Dezembro/2026"
    assert resumo["B5"].value == 470.0                       # líquido
    assert det.max_row == 1 + len(dez) + 1                   # cabeçalho + registros + total
    assert det.cell(det.max_row, 9).value == 470.0           # total do líquido
    assert det["A2"].value.strftime("%d/%m/%Y") == "18/12/2026"


def test_pdf_valido(df_exemplo):
    dez = an.fechamento_mensal(df_exemplo, "2026-12")
    pdf = ex.gerar_pdf(dez, an.resumo(dez), "Fechamento - Dezembro/2026")
    assert pdf.startswith(b"%PDF") and len(pdf) > 1500


def test_exporta_mes_vazio_sem_quebrar():
    vazio = an.preparar(None)
    res = an.resumo(vazio)
    assert ex.gerar_excel(vazio, res, "Vazio")[:2] == b"PK"      # xlsx é um zip
    assert ex.gerar_pdf(vazio, res, "Vazio").startswith(b"%PDF")


def test_pdf_com_muitos_registros_quebra_paginas():
    from datetime import date, timedelta
    from decimal import Decimal
    import pandas as pd
    linhas = [(i, date(2026, 12, 1) + timedelta(days=i % 28), "x", "2026-12", "Diurno", 50,
               Decimal("100"), 0, Decimal("0"), "obs " * 10) for i in range(1, 120)]
    cols = ["id", "data", "dia_semana", "mes", "turno", "volumes", "valor_diaria",
            "devolucoes", "descontos", "observacoes"]
    d = an.preparar(pd.DataFrame(linhas, columns=cols))
    pdf = ex.gerar_pdf(d, an.resumo(d), "Teste")
    assert pdf.count(b"/Type /Page\n") + pdf.count(b"/Type /Page ") >= 3 or pdf.count(b"/Page") >= 3

from datetime import date

import pandas as pd
import pytest

import analytics as an


def test_formatacao_brasileira():
    assert an.br_num(1234.5, 1) == "1.234,5"
    assert an.br_moeda(1234.5) == "R$ 1.234,50"
    assert an.br_moeda(-10) == "-R$ 10,00"
    assert an.br_pct(0.123) == "12,3%"


def test_preparar_tipos_e_colunas(df_exemplo):
    assert pd.api.types.is_float_dtype(df_exemplo["valor_diaria"])
    assert list(df_exemplo["liquido"]) == [100.0, 90.0, 100.0, 150.0, 130.0]
    # sexta 18/12 tem dois carregamentos: 1 e 2
    assert list(df_exemplo.loc[df_exemplo["data"] == "2026-12-18", "carga_no_dia"]) == [1, 2]
    assert list(df_exemplo["fim_de_semana"]) == [False, False, False, True, True]
    # a semana começa na segunda-feira (14/12)
    assert df_exemplo.loc[df_exemplo["id"] == 4, "semana"].iloc[0] == pd.Timestamp("2026-12-14")


def test_preparar_vazio():
    for entrada in (None, pd.DataFrame()):
        d = an.preparar(entrada)
        assert d.empty and "liquido" in d.columns
    assert an.resumo(an.preparar(None))["liquido"] == 0.0


def test_resumo(df_exemplo):
    r = an.resumo(an.fechamento_mensal(df_exemplo, "2026-12"))
    assert r["cargas"] == 4 and r["dias"] == 3
    assert r["volumes"] == 350 and r["devolucoes"] == 15
    assert r["bruto"] == 500.0 and r["descontos"] == 30.0 and r["liquido"] == 470.0
    assert r["media_por_carga"] == pytest.approx(117.5)
    assert r["media_por_dia"] == pytest.approx(470 / 3)
    assert r["valor_por_volume"] == pytest.approx(500 / 350)
    assert r["taxa_devolucao"] == pytest.approx(15 / 350)


def test_periodos():
    hoje = date(2026, 12, 19)
    assert an.definir_periodo("Mês atual", hoje) == (pd.Timestamp("2026-12-01"), pd.Timestamp("2026-12-19"))
    assert an.definir_periodo("Mês anterior", hoje) == (pd.Timestamp("2026-11-01"), pd.Timestamp("2026-11-30"))
    assert an.definir_periodo("Últimos 7 dias", hoje)[0] == pd.Timestamp("2026-12-13")
    assert an.definir_periodo("Ano atual", hoje)[0] == pd.Timestamp("2026-01-01")
    assert an.definir_periodo("Personalizado", hoje, custom=(date(2026, 1, 1), date(2026, 1, 31))) == \
        (pd.Timestamp("2026-01-01"), pd.Timestamp("2026-01-31"))


def test_mes_anterior_em_janeiro():
    ini, fim = an.definir_periodo("Mês anterior", date(2027, 1, 10))
    assert (ini, fim) == (pd.Timestamp("2026-12-01"), pd.Timestamp("2026-12-31"))


def test_tudo_usa_primeiro_registro(df_exemplo):
    ini, fim = an.definir_periodo("Tudo", date(2026, 12, 19), df_exemplo)
    assert ini == pd.Timestamp("2026-11-30") and fim == pd.Timestamp("2026-12-20")


def test_periodo_anterior_tem_mesma_duracao():
    ini, fim = pd.Timestamp("2026-12-01"), pd.Timestamp("2026-12-10")      # 10 dias
    a_ini, a_fim = an.periodo_anterior(ini, fim)
    assert (a_ini, a_fim) == (pd.Timestamp("2026-11-21"), pd.Timestamp("2026-11-30"))


def test_filtrar_por_periodo_e_turno(df_exemplo):
    f = an.filtrar(df_exemplo, pd.Timestamp("2026-12-01"), pd.Timestamp("2026-12-31"), ["Diurno"])
    assert list(f["id"]) == [2, 4]
    assert an.filtrar(df_exemplo, pd.Timestamp("2026-12-01"), pd.Timestamp("2026-12-31"), []).empty


def test_variacao():
    assert an.variacao(110, 100) == pytest.approx(0.10)
    assert an.variacao(90, 100) == pytest.approx(-0.10)
    assert an.variacao(10, 0) is None and an.variacao(10, None) is None


def test_por_dia_semana_sempre_sete_linhas(df_exemplo):
    t = an.por_dia_semana(df_exemplo)
    assert list(t["dia"]) == ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
    sab = t[t["dia"] == "Sáb"].iloc[0]
    assert sab["media_liquido"] == 150.0 and sab["cargas"] == 1 and bool(sab["fim_de_semana"])
    assert an.por_dia_semana(an.preparar(None))["cargas"].sum() == 0


def test_por_turno_e_agrupamentos(df_exemplo):
    dez = an.fechamento_mensal(df_exemplo, "2026-12")
    t = an.por_turno(dez)
    assert list(t["turno"]) == ["Diurno", "Vespertino", "Noturno"]
    diurno = t[t["turno"] == "Diurno"].iloc[0]
    assert diurno["cargas"] == 2 and diurno["liquido"] == 240.0
    mensal = an.agrupar_mes(df_exemplo)
    assert list(mensal["rotulo"]) == ["Novembro/2026", "Dezembro/2026"]
    assert mensal.loc[1, "liquido"] == 470.0
    assert an.agrupar_semana(df_exemplo)["liquido"].sum() == 570.0
    assert an.agrupar_dia_turno(df_exemplo)["cargas"].sum() == 5

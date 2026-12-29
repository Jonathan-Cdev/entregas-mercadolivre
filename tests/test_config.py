from datetime import date

import config as cfg


def test_listas_consistentes():
    assert len(cfg.DIAS_SEMANA) == 7 and len(cfg.DIAS_SEMANA_CURTO) == 7
    assert len(cfg.MESES) == 12
    assert cfg.TURNOS == ["Diurno", "Vespertino", "Noturno"]
    assert set(cfg.CORES_TURNO) == set(cfg.TURNOS)


def test_nome_dia_e_fim_de_semana():
    assert cfg.nome_dia(date(2026, 12, 19)) == "Sábado"
    assert cfg.nome_dia(date(2026, 12, 21)) == "Segunda-feira"
    assert cfg.eh_fim_de_semana(date(2026, 12, 19))       # sábado
    assert cfg.eh_fim_de_semana(date(2026, 12, 20))       # domingo
    assert not cfg.eh_fim_de_semana(date(2026, 12, 18))   # sexta


def test_mes():
    assert cfg.chave_mes(date(2026, 1, 5)) == "2026-01"
    assert cfg.rotulo_mes("2026-12") == "Dezembro/2026"
    assert cfg.rotulo_mes("2027-03") == "Março/2027"


def test_hoje_e_data():
    assert isinstance(cfg.hoje(), date)


def test_ajustes_padrao_tem_as_duas_chaves():
    assert set(cfg.AJUSTES_PADRAO) == {cfg.AJUSTE_VALOR_SEMANA, cfg.AJUSTE_VALOR_FIM_DE_SEMANA}

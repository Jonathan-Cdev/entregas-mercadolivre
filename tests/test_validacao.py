from datetime import date, timedelta

import config as cfg
import validacao as v

OK = dict(data=date(2026, 12, 18), turno="Diurno", volumes=100, valor_diaria=100.0,
          devolucoes=0, descontos=0.0, cargas_no_dia=0)


def validar(**mudancas):
    return v.validar_carga(**{**OK, **mudancas})


def test_carga_valida():
    assert validar() == []


def test_limite_de_volumes():
    assert validar(volumes=cfg.MAX_VOLUMES) == []
    assert any("Volumes" in p for p in validar(volumes=cfg.MAX_VOLUMES + 1))
    assert any("Volumes" in p for p in validar(volumes=0))


def test_valor_da_diaria():
    assert any("diária" in p for p in validar(valor_diaria=0))
    assert any("limite" in p for p in validar(valor_diaria=cfg.VALOR_MAXIMO + 1))


def test_devolucoes_nao_passam_dos_volumes():
    assert validar(volumes=10, devolucoes=10) == []
    assert any("Devoluções" in p for p in validar(volumes=10, devolucoes=11))
    assert any("negativo" in p for p in validar(devolucoes=-1))


def test_descontos():
    assert any("Descontos" in p for p in validar(descontos=-1))
    assert any("Descontos" in p for p in validar(descontos=cfg.VALOR_MAXIMO + 1))
    assert validar(descontos=500.0) == []


def test_data_futura_e_ausente():
    assert any("futuro" in p for p in validar(data=cfg.hoje() + timedelta(days=1)))
    assert any("dia de trabalho" in p for p in validar(data=None))
    assert validar(data=cfg.hoje()) == []


def test_turno_invalido():
    assert any("Turno" in p for p in validar(turno="Madrugada"))


def test_limite_de_cargas_por_dia():
    assert validar(cargas_no_dia=cfg.MAX_CARGAS_POR_DIA - 1) == []
    assert any("limite" in p for p in validar(cargas_no_dia=cfg.MAX_CARGAS_POR_DIA))


def test_acumula_todos_os_problemas_sem_repetir():
    problemas = validar(volumes=0, valor_diaria=0, devolucoes=-1, descontos=-1)
    assert len(problemas) >= 4 and len(problemas) == len(set(problemas))

from datetime import date
from decimal import Decimal

import database as db
from conftest_db import banco, precisa_banco  # noqa: F401

pytestmark = precisa_banco
D = date(2026, 12, 19)   # sábado


def test_init_e_idempotente(banco):
    assert banco.init_database() and banco.init_database()


def test_inserir_calcula_derivados_e_lista(banco):
    novo = banco.inserir_carga(D, "Diurno", 100, 150.0, 5, 10.5, "  chuva  ")
    assert novo == 1
    [linha] = banco.listar_cargas()
    assert linha["dia_semana"] == "Sábado" and linha["mes"] == "2026-12"
    assert linha["valor_diaria"] == Decimal("150.00") and linha["descontos"] == Decimal("10.50")
    assert linha["observacoes"] == "chuva"            # espaços removidos
    assert linha["devolucoes"] == 5 and linha["volumes"] == 100


def test_dinheiro_nao_perde_centavos(banco):
    banco.inserir_carga(D, "Diurno", 10, 0.1 + 0.2, 0, 0.0)   # 0.30000000000000004 em float
    assert banco.listar_cargas()[0]["valor_diaria"] == Decimal("0.30")


def test_filtros(banco):
    banco.inserir_carga(date(2026, 11, 30), "Diurno", 10, 100)
    banco.inserir_carga(D, "Noturno", 20, 150)
    assert len(banco.listar_cargas({"mes": "2026-12"})) == 1
    assert len(banco.listar_cargas({"turno": "Diurno"})) == 1
    assert len(banco.listar_cargas({"data_inicio": date(2026, 12, 1)})) == 1
    assert len(banco.listar_cargas({"data_fim": date(2026, 11, 30)})) == 1


def test_contar_cargas_no_dia(banco):
    a = banco.inserir_carga(D, "Diurno", 10, 100)
    banco.inserir_carga(D, "Noturno", 10, 100)
    assert banco.contar_cargas_no_dia(D) == 2
    assert banco.contar_cargas_no_dia(D, excluir_id=a) == 1
    assert banco.contar_cargas_no_dia(date(2026, 1, 1)) == 0


def test_atualizar_recalcula_data(banco):
    i = banco.inserir_carga(D, "Diurno", 10, 100)
    assert banco.atualizar_carga(i, {"data": date(2026, 12, 18), "volumes": 77, "descontos": 5})
    c = banco.obter_carga(i)
    assert c["dia_semana"] == "Sexta-feira" and c["volumes"] == 77 and c["descontos"] == Decimal("5.00")
    assert not banco.atualizar_carga(i, {"campo_inexistente": 1})
    assert not banco.atualizar_carga(9999, {"volumes": 1})


def test_deletar(banco):
    i = banco.inserir_carga(D, "Diurno", 10, 100)
    assert banco.deletar_carga(i) and banco.obter_carga(i) is None
    assert not banco.deletar_carga(i)


def test_banco_recusa_dados_invalidos_com_mensagem_amigavel(banco):
    assert banco.inserir_carga(D, "Diurno", 121, 100) is None          # acima de 120 volumes
    assert "fora do permitido" in banco.ultimo_erro()
    assert banco.inserir_carga(D, "Diurno", 10, 100, devolucoes=11) is None
    assert banco.inserir_carga(D, "Madrugada", 10, 100) is None
    assert banco.listar_cargas() == []


def test_ajustes_upsert(banco):
    assert banco.listar_ajustes() == {}
    assert banco.gravar_ajuste("valor_semana", "100.00")
    assert banco.gravar_ajuste("valor_semana", "110.00")
    assert banco.listar_ajustes() == {"valor_semana": "110.00"}


def test_sem_url_nao_levanta_excecao(monkeypatch):
    monkeypatch.setattr(db, "_ler_url", lambda: None)
    assert db.listar_cargas() == []
    assert "DATABASE_URL" in db.ultimo_erro()
    assert db.inserir_carga(D, "Diurno", 10, 100) is None
    assert db.ultimo_erro() is not None


def test_senha_errada_da_mensagem_amigavel(monkeypatch):
    from conftest_db import URL
    ruim = URL.replace("teste123", "errada")
    monkeypatch.setattr(db, "_ler_url", lambda: ruim)
    assert db.init_database() is False
    msg = db.ultimo_erro()
    assert msg and "errada" not in msg and "senha" in msg.lower()

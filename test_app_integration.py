"""Testa o app.py inteiro (AppTest do Streamlit) contra o banco de teste."""
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

import config as cfg
from conftest_db import banco, precisa_banco  # noqa: F401

pytestmark = precisa_banco
RAIZ = __file__.rsplit("/tests/", 1)[0]


@pytest.fixture
def app(banco):
    st.cache_data.clear()
    st.cache_resource.clear()
    at = AppTest.from_file(f"{RAIZ}/app.py", default_timeout=60)
    return at


def sem_erros(at):
    assert not at.exception, [e.value for e in at.exception]
    assert not at.error, [e.value for e in at.error]
    assert not any("Não foi possível montar" in w.value for w in at.warning), [w.value for w in at.warning]


def test_abre_com_banco_vazio(app):
    app.run()
    sem_erros(app)
    assert len(app.tabs) >= 5


def test_ajustes_e_registro_completo(app, banco):
    app.run()
    app.number_input(key="aj_semana").set_value(100.0)
    app.number_input(key="aj_fds").set_value(150.0)
    app.button(key="aj_salvar").click().run()
    sem_erros(app)
    assert banco.listar_ajustes() == {"valor_semana": "100.00", "valor_fim_de_semana": "150.00"}

    fds = int(cfg.eh_fim_de_semana(cfg.hoje()))
    esperado = 150.0 if fds else 100.0
    assert app.number_input(key=f"valor_0_{fds}_{esperado:.2f}").value == esperado      # valor sugerido aplicado

    app.number_input(key=f"valor_0_{fds}_{esperado:.2f}").set_value(esperado)
    app.number_input(key="vol_0").set_value(90)
    app.number_input(key="dev_0").set_value(3)
    app.number_input(key="desc_0").set_value(12.5)
    app.radio(key="turno_0").set_value("Noturno")
    app.button(key="salvar_0").click().run()
    sem_erros(app)
    [c] = banco.listar_cargas()
    assert (c["volumes"], c["devolucoes"], c["turno"]) == (90, 3, "Noturno")
    assert float(c["valor_diaria"]) == esperado and float(c["descontos"]) == 12.5
    assert any("salvo" in m.value for m in app.markdown), "faixa de sucesso não apareceu"
    assert app.number_input(key="vol_1").value == 0                       # formulário reiniciou


def test_validacao_bloqueia_gravacao(app, banco):
    app.run()
    app.button(key="salvar_0").click().run()          # volumes 0 e valor 0
    sem_erros(app)
    assert banco.listar_cargas() == []


def test_limite_de_tres_cargas_por_dia(app, banco):
    for t in cfg.TURNOS:
        banco.inserir_carga(cfg.hoje(), t, 10, 100)
    app.run()
    app.number_input(key="vol_0").set_value(10)
    fds = int(cfg.eh_fim_de_semana(cfg.hoje()))
    app.number_input(key=f"valor_0_{fds}_0.00").set_value(100.0)
    app.button(key="salvar_0").click().run()
    assert len(banco.listar_cargas()) == 3


def test_telas_com_dados(app, banco):
    from datetime import timedelta
    h = cfg.hoje()
    for i in range(12):
        banco.inserir_carga(h - timedelta(days=i * 9), cfg.TURNOS[i % 3], 40 + i, 100 + 5 * i, i % 3, i)
    app.run()
    sem_erros(app)
    assert len(app.get("plotly_chart")) >= 5           # dashboard desenhou os gráficos
    assert len(app.get("download_button")) == 2        # Excel e PDF no fechamento


def test_editar_e_excluir(app, banco):
    i = banco.inserir_carga(cfg.hoje(), "Diurno", 50, 100)
    app.run()
    app.number_input(key=f"e{i}_vol").set_value(77)
    app.button(key=f"e{i}_salvar").click().run()
    sem_erros(app)
    assert banco.obter_carga(i)["volumes"] == 77
    app.button(key=f"e{i}_excluir").click().run()      # abre o pop-up de confirmação
    app.button(key=f"confirmar_exclusao_{i}").click().run()
    sem_erros(app)
    assert banco.obter_carga(i) is None


def test_senha_protege_o_app(app, banco):
    app.secrets["APP_SENHA"] = "segredo"
    app.run()
    assert len(app.tabs) == 0 and app.text_input(key="senha_digitada")
    # o navegador deve tratar como senha EXISTENTE (senão sugere "senha forte nova" toda vez)
    assert app.text_input(key="senha_digitada").proto.autocomplete == "current-password"
    app.text_input(key="senha_digitada").set_value("errada")
    app.button(key="entrar").click().run()
    assert app.error and len(app.tabs) == 0
    app.text_input(key="senha_digitada").set_value("segredo")
    app.button(key="entrar").click().run()
    sem_erros(app)
    assert len(app.tabs) >= 5


def test_banco_fora_do_ar_mostra_tela_de_erro(app, monkeypatch):
    import database as db
    monkeypatch.setattr(db, "_ler_url", lambda: None)
    app.run()
    assert app.error and "DATABASE_URL" in app.error[0].value
    assert app.button(key="tentar_de_novo")


def test_toque_duplo_nao_grava_duas_vezes(app, banco):
    """Simula o segundo toque no Salvar: o registro idêntico já está no banco quando o clique chega
    (foi o que aconteceu com o banco lento: 2 registros). Agora o app reconhece e não duplica."""
    app.run()
    fds = int(cfg.eh_fim_de_semana(cfg.hoje()))
    app.number_input(key="vol_0").set_value(80)
    app.number_input(key=f"valor_0_{fds}_0.00").set_value(100.0)
    banco.inserir_carga(cfg.hoje(), "Diurno", 80, 100.0, 0, 0.0, "")      # o "primeiro toque" já gravou
    app.button(key="salvar_0").click().run()
    sem_erros(app)
    assert len(banco.listar_cargas()) == 1                                # não duplicou
    assert any("salvo" in m.value for m in app.markdown)                  # e mostra a tela de conclusão


def test_arquivos_do_fechamento_so_sao_gerados_no_clique(app, banco, monkeypatch):
    """Na v1.2.1 o Excel e o PDF eram gerados a cada execução e o navegador os baixava sozinho ao abrir
    o app (o Internet Download Manager abria janela). Agora só no clique."""
    import exportacao as ex
    chamadas = []
    monkeypatch.setattr(ex, "gerar_excel", lambda *a, **k: chamadas.append("xlsx") or b"x")
    monkeypatch.setattr(ex, "gerar_pdf", lambda *a, **k: chamadas.append("pdf") or b"x")
    banco.inserir_carga(cfg.hoje(), "Diurno", 50, 100.0)
    app.run()
    sem_erros(app)
    assert chamadas == [], "abrir o app não pode gerar arquivo nenhum"
    assert len(app.get("download_button")) == 2        # os dois botões continuam lá

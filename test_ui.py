"""Testes da camada visual que não dependem de navegador."""
import re
from datetime import date
from decimal import Decimal

import pandas as pd

import analytics as an
import config as cfg
import ui


def test_css_sem_marcadores_sobrando_e_com_as_cores_da_marca():
    css = ui._CSS
    assert not re.findall(r"@[A-Za-z_]+@", css), "sobrou um marcador @cor@ no CSS"
    assert cfg.TEMA["amarelo"] in css and cfg.TEMA["azul"] in css
    assert "@media (max-width: 640px)" in css          # regras de celular presentes


def test_cores_do_tema_estao_no_arquivo_de_tema_do_streamlit():
    from pathlib import Path
    toml = (Path(__file__).resolve().parents[1] / ".streamlit" / "config.toml").read_text()
    for chave in ("azul", "fundo", "tinta"):
        assert cfg.TEMA[chave].lower() in toml.lower(), f"config.toml fora de sincronia com TEMA['{chave}']"


def test_cores_de_turno_cobrem_todos_os_turnos():
    assert set(cfg.CORES_TURNO) == set(cfg.TURNOS)


def test_logo_ausente_e_presente(tmp_path, monkeypatch):
    monkeypatch.setattr(cfg, "PASTA_ASSETS", str(tmp_path))
    ui.caminho_logo.cache_clear(); ui._logo_data_uri.cache_clear()
    assert ui.caminho_logo() is None and ui._logo_data_uri() == ""
    (tmp_path / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\nxxxx")
    ui.caminho_logo.cache_clear(); ui._logo_data_uri.cache_clear()
    assert ui.caminho_logo().name == "logo.png"
    assert ui._logo_data_uri().startswith("data:image/png;base64,")
    ui.caminho_logo.cache_clear(); ui._logo_data_uri.cache_clear()


def test_logo_grande_demais_e_ignorada(tmp_path, monkeypatch):
    monkeypatch.setattr(cfg, "PASTA_ASSETS", str(tmp_path))
    (tmp_path / "logo.png").write_bytes(b"0" * 1_600_000)
    ui.caminho_logo.cache_clear(); ui._logo_data_uri.cache_clear()
    assert ui._logo_data_uri() == ""
    ui.caminho_logo.cache_clear(); ui._logo_data_uri.cache_clear()


def test_lista_de_cartoes_escapa_html_e_mostra_valores(monkeypatch):
    saidas = []
    monkeypatch.setattr(ui.st, "markdown", lambda texto, **kw: saidas.append(texto))
    monkeypatch.setattr(ui.st, "caption", lambda *a, **k: None)
    cols = ["id", "data", "dia_semana", "mes", "turno", "volumes", "valor_diaria",
            "devolucoes", "descontos", "observacoes"]
    linhas = [(7, date(2026, 12, 19), "Sábado", "2026-12", "Noturno", 90, Decimal("150.00"), 3,
               Decimal("12.50"), "<script>alert(1)</script> chuva")]
    ui.lista_cargas(an.preparar(pd.DataFrame(linhas, columns=cols)))
    html_saida = "".join(saidas)
    assert "<script>" not in html_saida and "&lt;script&gt;" in html_saida     # observação escapada
    assert "19/12" in html_saida and "Sáb" in html_saida and "Noturno" in html_saida
    assert "R$ 137,50" in html_saida and "3 devolvido(s)" in html_saida and "#7" in html_saida


def test_lista_vazia_nao_escreve_nada(monkeypatch):
    saidas = []
    monkeypatch.setattr(ui.st, "markdown", lambda texto, **kw: saidas.append(texto))
    ui.lista_cargas(an.preparar(None))
    assert saidas == []


# ----------------------------- v1.2.0: botão verde, painel "Gravando", conclusão -----------------------------
def test_css_botao_salvar_verde_painel_gravando_e_menu_inferior():
    css = ui._CSS
    assert "st-key-btn-salvar" in css and "st-key-btn-verde" in css
    assert cfg.TEMA["verde"] in css                                   # botão verde
    assert "gravando-fundo" in css and "gravando-cartao" in css       # painel central
    assert 'data-test-script-state="running"' in css                  # trava o botão enquanto processa
    mobile = css[css.index("@media (max-width: 640px)"):]
    assert "position: fixed" in mobile and "bottom: 0" in mobile      # menu fixo embaixo no celular


def test_aviso_ok_mostra_hora_e_escapa_html(monkeypatch):
    saidas = []
    monkeypatch.setattr(ui.st, "markdown", lambda texto, **kw: saidas.append(texto))
    ui.aviso_ok("Salvo <b>!</b>", "Detalhe & mais", "14:32")
    html_saida = "".join(saidas)
    assert "&lt;b&gt;" in html_saida and "<b>!</b>" not in html_saida
    assert "Concluído às 14:32" in html_saida and "Detalhe &amp; mais" in html_saida


def test_gravando_mostra_o_painel_e_remove_no_fim(monkeypatch):
    eventos = []

    class EspacoFalso:
        def markdown(self, texto, **kw):
            eventos.append(("mostrou", "Gravando" in texto))

        def empty(self):
            eventos.append(("removeu", True))

    monkeypatch.setattr(ui.st, "empty", lambda: EspacoFalso())
    with ui.gravando():
        eventos.append(("dentro", True))
    assert [e[0] for e in eventos] == ["mostrou", "dentro", "removeu"]
    assert eventos[0][1] is True


def test_gravando_remove_o_painel_mesmo_com_erro(monkeypatch):
    eventos = []

    class EspacoFalso:
        def markdown(self, texto, **kw):
            eventos.append("mostrou")

        def empty(self):
            eventos.append("removeu")

    monkeypatch.setattr(ui.st, "empty", lambda: EspacoFalso())
    try:
        with ui.gravando():
            raise ValueError("falha no banco")
    except ValueError:
        pass
    assert eventos == ["mostrou", "removeu"]


def test_hora_de_brasilia_no_formato_hh_mm():
    assert re.fullmatch(r"\d{2}:\d{2}", cfg.agora_texto())


def test_menu_inferior_nao_afeta_as_sub_abas():
    """Bug real da v1.2.0 em desenvolvimento: as sub-abas (Consultar/Editar) também iam para baixo
    e cobriam o menu principal. O seletor precisa excluir listas de abas dentro de um painel de aba."""
    css = ui._CSS
    assert '@MENU@' not in css
    assert ':not([data-testid="stTabPanel"] *)' in css
    assert "position: fixed" in css and css.count(':not([data-testid="stTabPanel"] *)') >= 4


def test_conteudo_comeca_abaixo_da_barra_do_streamlit():
    """Defeito da v1.2.0 publicada: a barra do Streamlit (60 px = 3,75 rem) cobria o topo da página.
    Todo padding-top do .block-container (computador e celular) precisa ser maior que a barra."""
    valores = [float(v) for v in re.findall(r"\.block-container \{[^}]*?padding-top: ([\d.]+)rem", ui._CSS)]
    assert len(valores) >= 2, "esperava a regra do computador e a do celular"
    assert all(v >= 3.75 for v in valores), valores

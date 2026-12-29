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

"""O README, o histórico em config.HISTORICO e a versão do código devem concordar
(falha se alguém subir a versão e esquecer de documentar)."""
from pathlib import Path

import config as cfg

README = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")


def test_versao_vem_do_topo_do_historico():
    assert cfg.VERSAO == cfg.HISTORICO[0][0] and cfg.DATA_VERSAO == cfg.HISTORICO[0][1]


def test_versoes_em_ordem_decrescente_e_sem_repeticao():
    versoes = [tuple(int(x) for x in v.split(".")) for v, _, _ in cfg.HISTORICO]
    assert versoes == sorted(versoes, reverse=True) and len(set(versoes)) == len(versoes)


def test_readme_cita_a_versao_atual():
    assert f"**{cfg.VERSAO}**" in README, "Atualize a ficha rápida do README com a versão nova."
    assert cfg.DATA_VERSAO in README


def test_readme_tem_todas_as_versoes_do_historico():
    for versao, data, _ in cfg.HISTORICO:
        assert f"**{versao}**" in README and data in README, f"Falta a versão {versao} no README (seção Histórico)."

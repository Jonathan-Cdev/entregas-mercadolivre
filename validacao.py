"""
=============================================================================
VALIDAÇÃO DE CARREGAMENTOS (Python puro: sem Streamlit, sem banco)
=============================================================================
Devolve TODOS os problemas de uma vez, cada um dizendo o que está errado e o
que é permitido, para a interface mostrá-los juntos num pop-up.

Mensagens de valores em R$ usam vírgula (padrão brasileiro).
=============================================================================
"""

from datetime import date
from typing import Optional

import config as cfg


def _brl(valor: float) -> str:
    """5000.0 -> '5.000,00' (só para mensagens)."""
    return f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def validar_carga(
    data: Optional[date],
    turno: str,
    volumes: int,
    valor_diaria: float,
    devolucoes: int = 0,
    descontos: float = 0.0,
    cargas_no_dia: int = 0,
) -> list[str]:
    """Lista de problemas encontrados (vazia = carregamento válido).

    `cargas_no_dia` = quantos OUTROS carregamentos já existem na mesma data
    (na edição, exclua o próprio registro da contagem).
    """
    problemas: list[str] = []

    if data is None:
        problemas.append("Informe o dia de trabalho.")
    elif data > cfg.hoje():
        problemas.append("A data não pode estar no futuro. Use hoje ou uma data anterior.")

    if turno not in cfg.TURNOS:
        problemas.append(f"Turno inválido. Escolha um destes: {', '.join(cfg.TURNOS)}.")

    if volumes < 1 or volumes > cfg.MAX_VOLUMES:
        problemas.append(f"Volumes fora do limite ({volumes}). Informe de 1 a {cfg.MAX_VOLUMES} pacotes.")

    if valor_diaria <= 0:
        problemas.append("Informe o valor da diária (maior que zero). "
                         "Dica: cadastre os valores padrão na aba Ajustes.")
    elif valor_diaria > cfg.VALOR_MAXIMO:
        problemas.append(f"Valor da diária acima do limite (R$ {_brl(valor_diaria)}). "
                         f"O máximo aceito é R$ {_brl(cfg.VALOR_MAXIMO)}.")

    if devolucoes < 0:
        problemas.append("Devoluções não pode ser negativo.")
    elif volumes >= 1 and devolucoes > volumes:
        problemas.append(f"Devoluções ({devolucoes}) é maior que os volumes do carregamento ({volumes}). "
                         "Devolvidos devem ser menores ou iguais ao total de pacotes.")

    if descontos < 0:
        problemas.append("Descontos não pode ser negativo.")
    elif descontos > cfg.VALOR_MAXIMO:
        problemas.append(f"Descontos acima do limite (R$ {_brl(descontos)}). "
                         f"O máximo aceito é R$ {_brl(cfg.VALOR_MAXIMO)}.")

    if cargas_no_dia >= cfg.MAX_CARGAS_POR_DIA:
        problemas.append(f"Esse dia já tem {cargas_no_dia} carregamento(s); o limite é "
                         f"{cfg.MAX_CARGAS_POR_DIA} por dia. Edite ou exclua um existente, ou escolha outra data.")

    return list(dict.fromkeys(problemas))   # sem repetidos, na mesma ordem

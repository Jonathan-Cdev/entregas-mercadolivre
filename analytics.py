"""
=============================================================================
ANALYTICS - CÁLCULOS DO DASHBOARD E DO FECHAMENTO (pandas puro)
=============================================================================
Sem Streamlit e sem banco: recebe DataFrames e devolve DataFrames/dicts, o que
permite testar tudo com pytest sem internet.

Fluxo: database.listar_cargas() -> pd.DataFrame -> preparar() -> filtrar() ->
resumo()/agrupar_*() -> telas.

Colunas do DataFrame preparado:
  id, data (datetime64), dia_semana, mes ('AAAA-MM'), turno, volumes, devolucoes,
  valor_diaria (float), descontos (float), observacoes,
  + calculadas: liquido, carga_no_dia, fim_de_semana, semana (segunda-feira da semana)

Definições dos indicadores:
  bruto   = soma das diárias
  liquido = diária - descontos (por carregamento); total = bruto - descontos
  R$/volume = bruto / volumes          (quanto cada pacote rendeu, antes dos descontos)
  taxa de devolução = devoluções / volumes
=============================================================================
"""

from datetime import date, timedelta
from typing import Optional

import pandas as pd

import config as cfg

COLUNAS_BASE = ["id", "data", "dia_semana", "mes", "turno", "volumes", "valor_diaria",
                "devolucoes", "descontos", "observacoes"]
COLUNAS_CALCULADAS = ["liquido", "carga_no_dia", "fim_de_semana", "semana"]


# =============================================================================
# FORMATAÇÃO BRASILEIRA
# =============================================================================
def br_num(valor: float, casas: int = 0) -> str:
    """1234.5 -> '1.234,5' (casas=1). Padrão brasileiro: ponto nos milhares, vírgula decimal."""
    texto = f"{valor:,.{casas}f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def br_moeda(valor: float) -> str:
    """1234.5 -> 'R$ 1.234,50'. Negativos: '-R$ 10,00'."""
    sinal = "-" if valor < 0 else ""
    return f"{sinal}R$ {br_num(abs(valor), 2)}"


def br_pct(fracao: float, casas: int = 1) -> str:
    """0.123 -> '12,3%'."""
    return f"{br_num(fracao * 100, casas)}%"


# =============================================================================
# PREPARAÇÃO
# =============================================================================
def _vazio() -> pd.DataFrame:
    """DataFrame vazio com as colunas e tipos certos (evita erros nos cálculos)."""
    return pd.DataFrame({
        "id": pd.Series(dtype="int64"), "data": pd.Series(dtype="datetime64[ns]"),
        "dia_semana": pd.Series(dtype="object"), "mes": pd.Series(dtype="object"),
        "turno": pd.Series(dtype="object"), "volumes": pd.Series(dtype="int64"),
        "valor_diaria": pd.Series(dtype="float64"), "devolucoes": pd.Series(dtype="int64"),
        "descontos": pd.Series(dtype="float64"), "observacoes": pd.Series(dtype="object"),
        "liquido": pd.Series(dtype="float64"), "carga_no_dia": pd.Series(dtype="int64"),
        "fim_de_semana": pd.Series(dtype="bool"), "semana": pd.Series(dtype="datetime64[ns]"),
    })


def preparar(df: Optional[pd.DataFrame]) -> pd.DataFrame:
    """Converte tipos (Decimal -> float, date -> datetime) e acrescenta as colunas calculadas."""
    if df is None or df.empty:
        return _vazio()
    d = df[COLUNAS_BASE].copy()
    d["data"] = pd.to_datetime(d["data"]).astype("datetime64[ns]")
    for c in ("valor_diaria", "descontos"):
        d[c] = d[c].astype(float)
    for c in ("volumes", "devolucoes"):
        d[c] = d[c].astype("int64")
    d = d.sort_values(["data", "id"]).reset_index(drop=True)
    d["liquido"] = d["valor_diaria"] - d["descontos"]
    d["carga_no_dia"] = d.groupby("data").cumcount() + 1
    d["fim_de_semana"] = d["data"].dt.weekday.isin(cfg.DIAS_FIM_DE_SEMANA)
    d["semana"] = d["data"] - pd.to_timedelta(d["data"].dt.weekday, unit="D")
    return d


# =============================================================================
# PERÍODOS E FILTROS
# =============================================================================
def definir_periodo(opcao: str, hoje: date, df: Optional[pd.DataFrame] = None,
                    custom: Optional[tuple[date, date]] = None) -> tuple[pd.Timestamp, pd.Timestamp]:
    """Devolve (início, fim) inclusivos para uma das opções de config.OPCOES_PERIODO."""
    h = pd.Timestamp(hoje)
    if opcao == "Mês atual":
        return h.replace(day=1), h
    if opcao == "Mês anterior":
        fim = h.replace(day=1) - timedelta(days=1)
        return fim.replace(day=1), fim
    if opcao == "Últimos 7 dias":
        return h - timedelta(days=6), h
    if opcao == "Últimos 30 dias":
        return h - timedelta(days=29), h
    if opcao == "Últimos 90 dias":
        return h - timedelta(days=89), h
    if opcao == "Ano atual":
        return h.replace(month=1, day=1), h
    if opcao == "Personalizado" and custom:
        return pd.Timestamp(custom[0]), pd.Timestamp(custom[1])
    # "Tudo" (ou fallback): do primeiro registro até hoje
    if df is not None and not df.empty:
        return df["data"].min(), max(h, df["data"].max())
    return h, h


def periodo_anterior(ini: pd.Timestamp, fim: pd.Timestamp) -> tuple[pd.Timestamp, pd.Timestamp]:
    """Período imediatamente anterior, com a mesma duração (para comparar)."""
    dias = (fim - ini).days + 1
    return ini - timedelta(days=dias), ini - timedelta(days=1)


def filtrar(df: pd.DataFrame, ini: pd.Timestamp, fim: pd.Timestamp,
            turnos: Optional[list[str]] = None) -> pd.DataFrame:
    """Filtra por intervalo de datas (inclusivo) e, opcionalmente, por turnos."""
    m = (df["data"] >= ini) & (df["data"] <= fim)
    if turnos is not None:
        m &= df["turno"].isin(turnos)
    return df[m]


def fechamento_mensal(df: pd.DataFrame, mes: str) -> pd.DataFrame:
    """Todos os carregamentos de um mês ('AAAA-MM'), em ordem cronológica."""
    return df[df["mes"] == mes].sort_values(["data", "id"]).reset_index(drop=True)


# =============================================================================
# INDICADORES
# =============================================================================
def resumo(df: pd.DataFrame) -> dict:
    """KPIs de um conjunto de carregamentos. Tudo zerado se estiver vazio."""
    if df.empty:
        return {"cargas": 0, "dias": 0, "volumes": 0, "devolucoes": 0, "bruto": 0.0, "descontos": 0.0,
                "liquido": 0.0, "media_por_carga": 0.0, "media_por_dia": 0.0,
                "valor_por_volume": 0.0, "taxa_devolucao": 0.0}
    cargas = len(df)
    dias = int(df["data"].nunique())
    volumes = int(df["volumes"].sum())
    devolucoes = int(df["devolucoes"].sum())
    bruto = float(df["valor_diaria"].sum())
    descontos = float(df["descontos"].sum())
    liquido = bruto - descontos
    return {
        "cargas": cargas, "dias": dias, "volumes": volumes, "devolucoes": devolucoes,
        "bruto": bruto, "descontos": descontos, "liquido": liquido,
        "media_por_carga": liquido / cargas,
        "media_por_dia": liquido / dias,
        "valor_por_volume": (bruto / volumes) if volumes else 0.0,
        "taxa_devolucao": (devolucoes / volumes) if volumes else 0.0,
    }


def variacao(atual: float, anterior: Optional[float]) -> Optional[float]:
    """Variação relativa (0.10 = +10%). None se não houver base de comparação."""
    if anterior is None or anterior == 0:
        return None
    return (atual - anterior) / abs(anterior)


# =============================================================================
# AGRUPAMENTOS (cada um devolve um DataFrame pronto para gráfico/tabela)
# =============================================================================
def agrupar_dia_turno(df: pd.DataFrame) -> pd.DataFrame:
    """Líquido, volumes e carregamentos por (data, turno)."""
    if df.empty:
        return pd.DataFrame(columns=["data", "turno", "liquido", "volumes", "cargas"])
    return (df.groupby(["data", "turno"], as_index=False)
              .agg(liquido=("liquido", "sum"), volumes=("volumes", "sum"), cargas=("id", "count")))


def agrupar_semana(df: pd.DataFrame) -> pd.DataFrame:
    """Líquido, volumes e carregamentos por semana (segunda a domingo)."""
    if df.empty:
        return pd.DataFrame(columns=["semana", "liquido", "volumes", "cargas"])
    return (df.groupby("semana", as_index=False)
              .agg(liquido=("liquido", "sum"), volumes=("volumes", "sum"), cargas=("id", "count")))


def agrupar_mes(df: pd.DataFrame) -> pd.DataFrame:
    """Bruto, descontos, líquido, volumes e carregamentos por mês, com rótulo 'Dezembro/2026'."""
    if df.empty:
        return pd.DataFrame(columns=["mes", "rotulo", "bruto", "descontos", "liquido", "volumes", "cargas"])
    g = (df.groupby("mes", as_index=False)
           .agg(bruto=("valor_diaria", "sum"), descontos=("descontos", "sum"),
                liquido=("liquido", "sum"), volumes=("volumes", "sum"), cargas=("id", "count"))
           .sort_values("mes"))
    g["rotulo"] = g["mes"].map(cfg.rotulo_mes)
    return g.reset_index(drop=True)


def por_dia_semana(df: pd.DataFrame) -> pd.DataFrame:
    """Média líquida POR CARREGAMENTO em cada dia da semana (sempre as 7 linhas, de seg a dom)."""
    base = pd.DataFrame({"idx": range(7), "dia": cfg.DIAS_SEMANA_CURTO,
                         "fim_de_semana": [i in cfg.DIAS_FIM_DE_SEMANA for i in range(7)]})
    if df.empty:
        return base.assign(media_liquido=0.0, cargas=0, liquido=0.0)
    g = (df.assign(idx=df["data"].dt.weekday).groupby("idx")
           .agg(media_liquido=("liquido", "mean"), cargas=("id", "count"), liquido=("liquido", "sum"))
           .reset_index())
    out = base.merge(g, on="idx", how="left").fillna({"media_liquido": 0.0, "cargas": 0, "liquido": 0.0})
    out["cargas"] = out["cargas"].astype(int)
    return out


def por_turno(df: pd.DataFrame) -> pd.DataFrame:
    """Por turno (na ordem de config.TURNOS): carregamentos, volumes, bruto, descontos, líquido, média."""
    cols = ["turno", "cargas", "volumes", "bruto", "descontos", "liquido", "media_por_carga"]
    if df.empty:
        return pd.DataFrame(columns=cols)
    g = (df.groupby("turno")
           .agg(cargas=("id", "count"), volumes=("volumes", "sum"), bruto=("valor_diaria", "sum"),
                descontos=("descontos", "sum"), liquido=("liquido", "sum"))
           .reindex(cfg.TURNOS).dropna(how="all").reset_index())
    g[["cargas", "volumes"]] = g[["cargas", "volumes"]].astype(int)   # o reindex os deixa float
    g["media_por_carga"] = g["liquido"] / g["cargas"]
    return g[cols]

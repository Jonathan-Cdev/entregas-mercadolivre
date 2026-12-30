"""
=============================================================================
INTERFACE: CSS, COMPONENTES VISUAIS E ESTILO DE GRÁFICOS (tema Mercado Livre)
=============================================================================
Tudo que é aparência fica aqui; as telas (app.py) só compõem componentes.
As cores vêm de config.TEMA (nada de hexadecimal espalhado pelo app.py).

CELULAR PRIMEIRO (regras que este arquivo garante):
- Página em UMA coluna; indicadores em 2 colunas abaixo de 640 px.
- Alvos de toque de pelo menos 48 px (botões, campos, opções de turno).
- Campos com fonte de 16 px no celular (abaixo disso o iPhone dá zoom sozinho).
- Listas longas aparecem como CARTÕES (lista_cargas), não como tabela larga.
- Gráficos sem zoom nem arrasto (para não brigar com a rolagem da página).
- Nada passa da largura da tela: o CSS bloqueia rolagem lateral da página.
- No celular o menu (abas) fica FIXO NA PARTE DE BAIXO, como um aplicativo; o emoji
  fica em cima do nome de cada aba. No computador as abas continuam no topo.
- Botões de salvar são VERDES e compactos (containers com chave "btn-salvar..." ou
  "btn-verde..."); abaixo de 640 px ocupam a largura toda.
- Enquanto grava, gravando() escurece a tela e mostra um painel central "Gravando... aguarde".

LOGO: se existir o arquivo assets/logo.png (ou .svg/.webp/.jpg), ele aparece no
topo. O arquivo OFICIAL é fornecido pelo usuário (a marca é registrada): este
projeto não distribui a logo. Sem arquivo, o topo mostra só o nome em texto.

ATENÇÃO: o CSS depende de data-testid do Streamlit e de containers com `key`
(classe st-key-<chave>, Streamlit >= 1.39). Se o layout quebrar depois de
atualizar o Streamlit, comece revisando _CSS_MODELO.
=============================================================================
"""

import base64
import html
import logging
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from typing import Optional

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

import config as cfg

logger = logging.getLogger(__name__)
T = cfg.TEMA

FONTE = "'Proxima Nova', -apple-system, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif"

# Opções do plotly_chart: sem barra de ferramentas, sem zoom por rolagem.
CONFIG_GRAFICO = {"displayModeBar": False, "scrollZoom": False}

# O modelo usa @cor@ no lugar das cores; abaixo elas são trocadas pelos valores de config.TEMA.
# (Assim o CSS não precisa de chaves duplicadas, que causam erros difíceis de achar.)
_CSS_MODELO = """
<style>
html, body, [class*="css"] { font-family: @FONTE@; }
.stApp { background: @fundo@; }
/* A barra do Streamlit (stHeader) tem 60 px (3,75 rem) e FLUTUA por cima do conteúdo. Na hospedagem ela fica
   visível e cobria o topo amarelo; por isso o conteúdo começa depois dela (4,5 rem no computador). */
.block-container { padding-top: 4.5rem; padding-bottom: 3rem; max-width: 1100px; }
#MainMenu, footer { visibility: hidden; }
html, body { overflow-x: hidden; }

/* ---------- Topo: faixa amarela com a logo ---------- */
.topo { background: @amarelo@; border-radius: 12px; padding: 12px 16px; margin-bottom: 12px;
        display: flex; align-items: center; gap: 14px; box-shadow: 0 1px 2px rgba(0,0,0,.12); }
.topo img { height: 38px; width: auto; max-width: 40%; object-fit: contain; flex: 0 0 auto; }
.topo .txt { min-width: 0; flex: 1 1 auto; }
.topo .nome { color: @tinta@; font-size: 1.2rem; font-weight: 700; line-height: 1.2; margin: 0; }
.topo .sub { color: #4d4d4d; font-size: .82rem; margin: 2px 0 0 0; }
.topo .versao { color: @azul_marca@; font-size: .72rem; font-weight: 700; background: rgba(255,255,255,.65);
                border-radius: 999px; padding: 2px 9px; white-space: nowrap; flex: 0 0 auto; }

/* ---------- Indicadores ---------- */
.kpis { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; margin: 6px 0 14px 0; }
.kpi { background: #fff; border-radius: 10px; padding: 12px 14px; box-shadow: 0 1px 2px rgba(0,0,0,.10);
       border-left: 4px solid @azul@; min-width: 0; }
.kpi .rot { color: @cinza@; font-size: .78rem; }
.kpi .val { color: @tinta@; font-size: 1.3rem; font-weight: 700; line-height: 1.3; overflow-wrap: anywhere; }
.kpi .rod { color: @cinza@; font-size: .72rem; min-height: 1rem; }
.kpi.destaque { border-left-color: @verde@; }
.kpi.destaque .val { color: @verde@; }
.up { color: @verde@; font-weight: 600; }
.down { color: @vermelho@; font-weight: 600; }
.neu { color: @cinza@; }

/* ---------- Títulos de painel ---------- */
.painel-t { color: @tinta@; font-size: 1.02rem; font-weight: 700; margin: 4px 0 0 0; }
.painel-s { color: @cinza@; font-size: .82rem; margin: 0 0 6px 0; }

/* ---------- Tela de conclusão (sucesso) ---------- */
.ok { background: #fff; border-left: 6px solid @verde@; border-radius: 12px; padding: 14px 16px; margin: 6px 0 14px 0;
      box-shadow: 0 2px 8px rgba(0,166,80,.22); display: flex; gap: 14px; align-items: center; }
.ok .icone { flex: 0 0 auto; width: 44px; height: 44px; border-radius: 50%; background: @verde@; color: #fff;
             font-size: 1.6rem; font-weight: 700; display: flex; align-items: center; justify-content: center; }
.ok .corpo { min-width: 0; flex: 1 1 auto; }
.ok .titulo { color: #0b6b36; font-weight: 700; font-size: 1.08rem; line-height: 1.25; }
.ok .detalhe { color: @tinta@; font-size: .9rem; margin-top: 2px; overflow-wrap: anywhere; }
.ok .hora { color: @cinza@; font-size: .75rem; margin-top: 3px; }

/* ---------- Lista de carregamentos em cartões (celular) ---------- */
.itens { display: flex; flex-direction: column; gap: 8px; margin: 6px 0 12px 0; }
.item { background: #fff; border-radius: 10px; padding: 10px 12px; box-shadow: 0 1px 2px rgba(0,0,0,.10);
        display: flex; justify-content: space-between; gap: 10px; align-items: flex-start; }
.item .esq { min-width: 0; flex: 1 1 auto; }
.item .dir { text-align: right; flex: 0 0 auto; }
.item .l1 { color: @tinta@; font-weight: 700; font-size: .95rem; }
.item .l2 { color: @cinza@; font-size: .8rem; margin-top: 2px; overflow-wrap: anywhere; }
.item .l3 { color: @cinza@; font-size: .78rem; font-style: italic; margin-top: 2px; overflow-wrap: anywhere; }
.item .liq { color: @verde@; font-weight: 700; font-size: 1.05rem; white-space: nowrap; }
.item .liq.neg { color: @vermelho@; }
.item .bruto { color: @cinza@; font-size: .72rem; white-space: nowrap; }
.chip { display: inline-block; border-radius: 999px; padding: 1px 9px; font-size: .72rem; font-weight: 600; margin-left: 6px; }
.idn { color: #999; font-weight: 400; font-size: .75rem; margin-left: 6px; }

/* ---------- Painéis e campos ---------- */
[class*="st-key-cx-"] { background: #fff; border-radius: 12px; border: none !important;
                        box-shadow: 0 1px 2px rgba(0,0,0,.10); }
[class*="st-key-keeprow-"] [data-testid="stHorizontalBlock"] { flex-wrap: nowrap !important; gap: .6rem; }
[class*="st-key-keeprow-"] [data-testid="stColumn"] { min-width: 0 !important; width: auto !important; flex: 1 1 0 !important; }

/* Botões */
button[kind="primary"] { background: @azul@; border-color: @azul@; color: #fff; font-weight: 700; border-radius: 8px; }
button[kind="primary"]:hover { background: @azul_escuro@; border-color: @azul_escuro@; color: #fff; }
button[kind="secondary"] { border-radius: 8px; font-weight: 600; }

/* Botão SALVAR: verde, compacto, com relevo. "btn-salvar" fica à direita no computador;
   "btn-verde" tem o mesmo visual mas sem alinhamento (usado ao lado do botão Excluir). */
[class*="st-key-btn-salvar"] { display: flex; flex-direction: column; align-items: flex-end; }
[class*="st-key-btn-salvar"] button, [class*="st-key-btn-verde"] button {
  background: linear-gradient(180deg, #14BA69 0%, @verde@ 55%, #008C44 100%);
  border: 1px solid #00843F; color: #fff; font-weight: 700; border-radius: 10px;
  min-height: 44px; padding: 0 26px; letter-spacing: .2px;
  box-shadow: 0 2px 6px rgba(0,166,80,.35), inset 0 1px 0 rgba(255,255,255,.25);
  transition: transform .08s ease, box-shadow .15s ease, filter .15s ease; }
[class*="st-key-btn-salvar"] button p, [class*="st-key-btn-verde"] button p,
[class*="st-key-btn-salvar"] button span, [class*="st-key-btn-verde"] button span { color: #fff !important; }
[class*="st-key-btn-salvar"] button:hover, [class*="st-key-btn-verde"] button:hover {
  filter: brightness(1.07); border-color: #00843F; transform: translateY(-1px);
  box-shadow: 0 4px 10px rgba(0,166,80,.4), inset 0 1px 0 rgba(255,255,255,.25); }
[class*="st-key-btn-salvar"] button:active, [class*="st-key-btn-verde"] button:active {
  transform: translateY(0); box-shadow: 0 1px 3px rgba(0,166,80,.4); }

/* Enquanto o app processa (atributo que o Streamlit coloca na página), os botões de salvar ficam
   apagados e não recebem toque: evita gravar duas vezes se o usuário tocar de novo. */
[data-test-script-state="running"] [class*="st-key-btn-salvar"] button,
[data-test-script-state="running"] [class*="st-key-btn-verde"] button { opacity: .55; pointer-events: none; }

/* Painel "Gravando..." : tela escurecida com um cartão no centro (sempre visível, em qualquer rolagem,
   e como cobre a tela toda também impede toques repetidos). Ver função gravando(). */
.gravando-fundo { position: fixed; inset: 0; z-index: 10000; background: rgba(34,34,34,.5);
  display: flex; align-items: center; justify-content: center; padding: 18px; }
.gravando-cartao { background: #fff; border-radius: 14px; padding: 22px 22px 20px 22px; width: 100%; max-width: 340px;
  text-align: center; border-top: 5px solid @azul@; box-shadow: 0 10px 34px rgba(0,0,0,.4); }
.gravando-cartao .roda { width: 36px; height: 36px; margin: 0 auto 12px auto; border-radius: 50%;
  border: 4px solid #D6E6FD; border-top-color: @azul@; animation: giro .8s linear infinite; }
.gravando-cartao .t { color: @tinta@; font-weight: 700; font-size: 1.08rem; }
.gravando-cartao .s { color: @cinza@; font-size: .86rem; margin-top: 5px; }
@keyframes giro { to { transform: rotate(360deg); } }

/* Abas rolam para o lado quando não cabem; a aba ativa fica azul */
/* (dois seletores por regra: Streamlit novo usa data-testid="stTab"; os antigos usavam button[data-baseweb="tab"]) */
[data-baseweb="tab-list"], [data-testid="stTabs"] [role="tablist"] { gap: 2px; overflow-x: auto; scrollbar-width: none; }
[data-baseweb="tab-list"]::-webkit-scrollbar, [data-testid="stTabs"] [role="tablist"]::-webkit-scrollbar { display: none; }
button[data-baseweb="tab"], [data-testid="stTab"] { padding: 10px 14px; font-weight: 600; white-space: nowrap; }

/* ---------- CELULAR ---------- */
@media (max-width: 640px) {
  .block-container { padding-left: .6rem; padding-right: .6rem; padding-top: 4rem; }   /* 4 rem > 3,75 rem da barra */
  .topo { padding: 10px 12px; gap: 10px; }
  .topo img { height: 30px; }
  .topo .nome { font-size: 1.02rem; }
  .topo .sub { display: none; }
  .kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
  .kpi { padding: 10px 11px; }
  .kpi .val { font-size: 1.1rem; }
  .item { padding: 9px 10px; }
  button[data-baseweb="tab"], [data-testid="stTab"] { padding: 10px 11px; font-size: .86rem; }
  /* botão salvar ocupa a largura toda no celular (mais fácil de tocar), sem ficar gigante */
  [class*="st-key-btn-salvar"] { align-items: stretch; }
  [class*="st-key-btn-salvar"] [data-testid="stElementContainer"], [class*="st-key-btn-salvar"] [data-testid="stButton"],
  [class*="st-key-btn-verde"] [data-testid="stElementContainer"], [class*="st-key-btn-verde"] [data-testid="stButton"] { width: 100% !important; }
  [class*="st-key-btn-salvar"] button, [class*="st-key-btn-verde"] button { width: 100%; min-height: 46px; }
  .ok { padding: 12px 12px; gap: 11px; }
  .ok .icone { width: 38px; height: 38px; font-size: 1.35rem; }
  /* MENU FIXO NA PARTE DE BAIXO (como um aplicativo): 5 abas de mesma largura, emoji em cima do nome.
     @MENU@ = SÓ a lista de abas principal. As sub-abas (ex.: Consultar / Editar, que ficam DENTRO de uma
     aba) NÃO entram: sem essa exclusão elas também iam para baixo e cobriam o menu principal. */
  .block-container { padding-bottom: 6.5rem; }
  @MENU@ {
    position: fixed; left: 0; right: 0; bottom: 0; z-index: 100; background: #fff; gap: 0; overflow: visible;
    justify-content: space-between; border-top: 1px solid @borda@; box-shadow: 0 -2px 8px rgba(0,0,0,.10);
    padding-bottom: env(safe-area-inset-bottom, 0); }
  @MENU@ > * { flex: 1 1 0; min-width: 0; }
  @MENU@ [data-testid="stTab"], @MENU@ button[data-baseweb="tab"] {
    flex: 1 1 0; min-width: 0; justify-content: center; text-align: center;
    white-space: normal; padding: 8px 2px 7px 2px; font-size: .68rem; line-height: 1.25; }
  @MENU@ [data-testid="stTab"] p, @MENU@ button[data-baseweb="tab"] p {
    font-size: .68rem; line-height: 1.25; margin: 0; text-align: center; }
  @MENU@ [data-baseweb="tab-highlight"], @MENU@ > [aria-hidden] { top: 0; bottom: auto; }

  /* alvos de toque e anti-zoom do iPhone (campos com 16 px) */
  .stButton button, .stDownloadButton button { min-height: 48px; }
  [data-testid="stNumberInput"] input, [data-testid="stTextInput"] input,
  [data-testid="stDateInput"] input, [data-baseweb="select"] input { font-size: 16px !important; min-height: 46px; }
  [data-testid="stRadio"] label { min-height: 44px; align-items: center; }
  [data-testid="stNumberInput"] button { min-width: 40px; }
}
@media (max-width: 360px) {
  .kpi .val { font-size: 1rem; }
  .item .liq { font-size: .98rem; }
}
</style>
"""


# Seletor da lista de abas PRINCIPAL (a do topo da página): qualquer lista de abas que NÃO esteja dentro
# do painel de outra aba. Cobre o Streamlit novo (role="tablist") e o antigo (data-baseweb="tab-list").
_MENU_PRINCIPAL = (':is([data-testid="stTabs"] [role="tablist"], [data-baseweb="tab-list"])'
                   ':not([data-testid="stTabPanel"] *):not([data-baseweb="tab-panel"] *)')


def _montar_css() -> str:
    """Troca os marcadores @cor@ pelos valores de config.TEMA (e @MENU@ pelo seletor do menu principal)."""
    css = _CSS_MODELO.replace("@FONTE@", FONTE).replace("@MENU@", _MENU_PRINCIPAL)
    for nome, valor in T.items():
        css = css.replace(f"@{nome}@", valor)
    return css


_CSS = _montar_css()


# =============================================================================
# LOGO
# =============================================================================
@lru_cache(maxsize=1)
def caminho_logo() -> Optional[Path]:
    """Arquivo da logo em assets/ (None se o usuário ainda não colocou)."""
    pasta = Path(__file__).resolve().parent / cfg.PASTA_ASSETS
    for nome in cfg.NOMES_LOGO:
        arquivo = pasta / nome
        if arquivo.is_file():
            return arquivo
    return None


@lru_cache(maxsize=1)
def _logo_data_uri() -> str:
    """Logo embutida na página (base64), para não depender de servir arquivos estáticos.
    Devolve '' se não houver arquivo, se for grande demais (> 1,5 MB) ou se não puder ser lido."""
    arquivo = caminho_logo()
    if arquivo is None:
        return ""
    try:
        if arquivo.stat().st_size > 1_500_000:
            logger.warning("Logo ignorada: arquivo maior que 1,5 MB (%s)", arquivo.name)
            return ""
        mime = {".png": "image/png", ".svg": "image/svg+xml", ".webp": "image/webp",
                ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}[arquivo.suffix.lower()]
        return f"data:{mime};base64,{base64.b64encode(arquivo.read_bytes()).decode()}"
    except Exception:
        logger.exception("Não foi possível ler a logo")
        return ""


# =============================================================================
# COMPONENTES
# =============================================================================
def aplicar_estilo() -> None:
    """Injeta o CSS. Chamar uma vez por execução, logo no início do app."""
    st.markdown(_CSS, unsafe_allow_html=True)


def topo() -> None:
    """Faixa amarela do topo: logo (se houver arquivo), nome do sistema e versão."""
    uri = _logo_data_uri()
    img = f'<img src="{uri}" alt="Mercado Livre">' if uri else ""
    st.markdown(
        f'<div class="topo">{img}<div class="txt"><p class="nome">{html.escape(cfg.APP_NOME)}</p>'
        f'<p class="sub">{html.escape(cfg.APP_SUBTITULO)}</p></div>'
        f'<span class="versao">v{cfg.VERSAO}</span></div>',
        unsafe_allow_html=True,
    )


def caixa(chave: str):
    """Container (painel branco) com chave única; o CSS é aplicado pela chave."""
    return st.container(border=True, key=f"cx-{chave}")


def linha_compacta(chave: str):
    """Container cujas colunas NÃO empilham no celular (campos/botões curtos lado a lado)."""
    return st.container(key=f"keeprow-{chave}")


def painel(titulo: str, subtitulo: str = "") -> None:
    """Título de painel com subtítulo opcional."""
    st.markdown(f'<p class="painel-t">{html.escape(titulo)}</p>', unsafe_allow_html=True)
    if subtitulo:
        st.markdown(f'<p class="painel-s">{html.escape(subtitulo)}</p>', unsafe_allow_html=True)


def delta(atual: float, anterior, inverso: bool = False) -> str:
    """HTML de variação contra o período anterior. `inverso=True` quando subir é ruim (ex.: descontos).
    Devolve '' se não houver base de comparação."""
    if anterior is None or anterior == 0:
        return ""
    var = (atual - anterior) / abs(anterior)
    if abs(var) < 0.0005:
        return '<span class="neu">= igual ao período anterior</span>'
    bom = (var > 0) != inverso
    seta = "▲" if var > 0 else "▼"
    pct = f"{abs(var) * 100:.1f}".replace(".", ",")
    return f'<span class="{"up" if bom else "down"}">{seta} {pct}% vs. período anterior</span>'


def faixa_kpis(itens: list[tuple[str, str, str]], destacar_primeiro: bool = False) -> None:
    """Grade de indicadores (4 colunas no computador, 2 no celular). Item: (rótulo, valor, rodapé_html)."""
    blocos = []
    for i, (rotulo, valor, rodape) in enumerate(itens):
        classe = "kpi destaque" if (destacar_primeiro and i == 0) else "kpi"
        blocos.append(f'<div class="{classe}"><div class="rot">{rotulo}</div>'
                      f'<div class="val">{valor}</div><div class="rod">{rodape}</div></div>')
    st.markdown(f'<div class="kpis">{"".join(blocos)}</div>', unsafe_allow_html=True)


def aviso_ok(titulo: str, detalhe: str = "", hora: str = "") -> None:
    """Tela de conclusão: cartão com selo verde, o que foi feito e a hora (horário de Brasília)."""
    det = f'<div class="detalhe">{html.escape(detalhe)}</div>' if detalhe else ""
    hr = f'<div class="hora">Concluído às {html.escape(hora)} (horário de Brasília)</div>' if hora else ""
    st.markdown(f'<div class="ok"><div class="icone">✓</div><div class="corpo">'
                f'<div class="titulo">{html.escape(titulo)}</div>{det}{hr}</div></div>', unsafe_allow_html=True)


@contextmanager
def gravando(titulo: str = "Gravando… aguarde", detalhe: str = "Isso pode levar alguns segundos. Não feche nem toque de novo."):
    """Painel central "Gravando..." enquanto o código dentro do `with` roda (gravar no banco demora um pouco).
    Uso:  with ui.gravando(): ...chamadas ao banco...
    Decisões (pop-up de erro, tela de conclusão) devem ficar FORA do `with`: a tela de conclusão
    (notificar_ok) recarrega a página e o painel some junto."""
    espaco = st.empty()
    espaco.markdown(
        f'<div class="gravando-fundo"><div class="gravando-cartao"><div class="roda"></div>'
        f'<div class="t">{html.escape(titulo)}</div><div class="s">{html.escape(detalhe)}</div></div></div>',
        unsafe_allow_html=True)
    try:
        yield
    finally:
        try:
            espaco.empty()
        except Exception:        # se a página já está sendo recarregada, não há o que limpar
            pass


def rolar_para_o_topo() -> None:
    """Rola a página até o topo (no celular a tela de conclusão fica no topo e o usuário está embaixo).
    Usa um componente de altura zero com um script curto; se a rolagem falhar, nada quebra."""
    components.html("""<script>
      try {
        const d = window.parent.document;
        [d.querySelector('[data-testid="stMain"]'), d.querySelector('section.main'),
         d.querySelector('[data-testid="stAppViewContainer"]')].forEach(a => { if (a && a.scrollTo) a.scrollTo({top: 0, behavior: 'smooth'}); });
        window.parent.scrollTo(0, 0);
      } catch (e) {}
    </script>""", height=0)


def _brl(v: float) -> str:
    """1234.5 -> 'R$ 1.234,50' (cópia mínima para não importar analytics aqui)."""
    texto = f"{abs(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{'-' if v < 0 else ''}R$ {texto}"


def lista_cargas(df: pd.DataFrame, limite: int = 60) -> None:
    """Carregamentos como cartões (cabem em qualquer tela, sem rolagem lateral).
    `df` precisa ter as colunas de analytics.preparar(); mostra os mais recentes primeiro."""
    if df.empty:
        return
    d = df.sort_values(["data", "id"], ascending=False)
    blocos = []
    for r in d.head(limite).itertuples(index=False):
        cor = cfg.CORES_TURNO.get(r.turno, T["azul"])
        texto = T["tinta"] if r.turno == "Diurno" else "#fff"
        partes = [f"{r.volumes} volumes"]
        if r.devolucoes:
            partes.append(f"{r.devolucoes} devolvido(s)")
        if r.descontos:
            partes.append(f"desconto {_brl(r.descontos)}")
        obs = "" if (r.observacoes is None or pd.isna(r.observacoes) or not str(r.observacoes).strip()) \
            else f'<div class="l3">{html.escape(str(r.observacoes))}</div>'
        blocos.append(
            f'<div class="item"><div class="esq">'
            f'<div class="l1">{r.data.strftime("%d/%m")} · {cfg.DIAS_SEMANA_CURTO[r.data.weekday()]}'
            f'<span class="chip" style="background:{cor};color:{texto}">{html.escape(r.turno)}</span>'
            f'<span class="idn">#{r.id}</span></div>'
            f'<div class="l2">Carga {r.carga_no_dia} · {" · ".join(partes)}</div>{obs}</div>'
            f'<div class="dir"><div class="liq{" neg" if r.liquido < 0 else ""}">{_brl(r.liquido)}</div>'
            f'<div class="bruto">diária {_brl(r.valor_diaria)}</div></div></div>')
    st.markdown(f'<div class="itens">{"".join(blocos)}</div>', unsafe_allow_html=True)
    if len(d) > limite:
        st.caption(f"Mostrando os {limite} mais recentes de {len(d)}. Use os filtros para ver os outros.")


@contextmanager
def protegido(nome: str):
    """Se um painel falhar, mostra aviso SÓ nele e o resto do app continua.
    Não captura st.rerun/st.stop (são BaseException no Streamlit, fora do `except Exception`)."""
    try:
        yield
    except Exception:
        logger.exception("Falha ao montar o painel '%s'", nome)
        st.warning(f"Não foi possível montar a tela «{nome}» agora. As outras telas continuam funcionando. "
                   "Se persistir, avise quem mantém o sistema (o detalhe está no log).")


def estilizar(fig, altura: int = 300, legenda: bool = True):
    """Visual padrão dos gráficos plotly (sem zoom/arrasto, legenda embaixo para caber no celular)."""
    fig.update_layout(
        height=altura, margin=dict(l=4, r=4, t=10, b=4), dragmode=False,
        font=dict(family=FONTE, size=12, color=T["tinta"]),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        showlegend=legenda, legend=dict(orientation="h", yanchor="top", y=-0.18, x=0, title_text=""),
        hoverlabel=dict(font_size=12),
    )
    fig.update_xaxes(showgrid=False, fixedrange=True, title_text="")
    fig.update_yaxes(gridcolor="#E6E6E6", fixedrange=True, title_text="")
    return fig

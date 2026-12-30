"""
=============================================================================
ENTREGAS MERCADO LIVRE - APLICATIVO (composição das telas)
=============================================================================
Rodar com:  streamlit run app.py      (não use "python app.py")

Este arquivo NÃO tem SQL nem cálculo pesado: ele só compõe as telas.
  - banco ........ database.py        - cálculos ..... analytics.py
  - validação .... validacao.py       - exportação ... exportacao.py
  - aparência .... ui.py              - regras/listas  config.py

Abas: Registrar · Dashboard · Histórico · Fechamento · Ajustes (o "Sobre" fica dentro de Ajustes)

Convenções (ver README):
  - Erros de formulário  -> abrir_erros()   (pop-up com TODOS os problemas)
  - Sucesso              -> notificar_ok()  (tela de conclusão com horário, e a página
                            rola sozinha até o topo, depois do rerun)
  - Toda gravação        -> dentro de `with gravando():` (painel central "Gravando... aguarde")
  - Toda gravação        -> limpar_cache()
  - Widgets do formulário "Registrar" usam o sufixo de reinício `r`
    (st.session_state.form_reset) para limpar os campos após salvar.
  - Edição usa o prefixo `e{id}_` nas chaves (trocar de registro recarrega os valores).
=============================================================================
"""

import hmac
import logging

import pandas as pd
import plotly.express as px
import streamlit as st

import analytics as an
import config as cfg
import database as db
import exportacao as ex
import ui
import validacao as val

logger = logging.getLogger(__name__)

# Ícone da aba do navegador: a logo, se o usuário tiver colocado em assets/; senão um emoji.
_LOGO = ui.caminho_logo()
st.set_page_config(page_title=cfg.APP_NOME, page_icon=str(_LOGO) if _LOGO else "📦",
                   layout="wide", initial_sidebar_state="collapsed")


# =============================================================================
# ACESSO (senha opcional)
# =============================================================================
def _segredo(nome: str):
    """Lê um segredo sem derrubar o app se não existir."""
    try:
        return st.secrets[nome]
    except Exception:
        return None


def exigir_senha() -> None:
    """Se APP_SENHA estiver nos Secrets, pede a senha antes de mostrar qualquer dado.
    Sem APP_SENHA o app abre direto (quem tiver o link vê e altera os dados!)."""
    senha = _segredo("APP_SENHA")
    if not senha or st.session_state.get("autenticado"):
        return
    ui.aplicar_estilo()
    ui.topo()
    # autocomplete="current-password": avisa o navegador que é uma senha JÁ EXISTENTE. Sem isso o Streamlit
    # usa "new-password" e o Edge/Chrome oferecem "usar senha forte sugerida" a cada abertura.
    digitada = st.text_input("Senha de acesso", type="password", key="senha_digitada",
                             autocomplete="current-password")
    if st.button("Entrar", type="primary", width="stretch", key="entrar"):
        if hmac.compare_digest(str(digitada).encode(), str(senha).encode()):
            st.session_state["autenticado"] = True
            st.rerun()
        st.error("Senha incorreta.")
    st.stop()


exigir_senha()
ui.aplicar_estilo()

# =============================================================================
# DADOS (com cache). Falhas viram exceção (exceções NÃO ficam em cache).
# =============================================================================
@st.cache_resource(show_spinner=False)
def iniciar_banco() -> bool:
    """Cria as tabelas uma vez por processo."""
    if not db.init_database():
        raise RuntimeError(db.ultimo_erro() or "Falha ao preparar o banco de dados.")
    return True


@st.cache_data(ttl=120, show_spinner=False)
def carregar_cargas() -> pd.DataFrame:
    """Todos os carregamentos, já preparados (tipos e colunas calculadas)."""
    linhas = db.listar_cargas()
    erro = db.ultimo_erro()
    if erro:
        raise RuntimeError(erro)
    return an.preparar(pd.DataFrame(linhas))


@st.cache_data(ttl=120, show_spinner=False)
def carregar_ajustes() -> dict[str, float]:
    """Valores sugeridos da diária (semana e fim de semana)."""
    gravados = db.listar_ajustes()
    erro = db.ultimo_erro()
    if erro:
        raise RuntimeError(erro)
    return {chave: float(gravados.get(chave, padrao)) for chave, padrao in cfg.AJUSTES_PADRAO.items()}


def limpar_cache() -> None:
    """Chamar após QUALQUER gravação."""
    st.cache_data.clear()


def tela_de_erro(mensagem: str) -> None:
    """Banco indisponível: explica a causa e oferece 'Tentar novamente'."""
    ui.topo()
    st.error(mensagem)
    st.caption("Se o projeto do Supabase está pausado, abra o painel dele e use *Restore project*.")
    if st.button("Tentar novamente", type="primary", key="tentar_de_novo"):
        st.cache_resource.clear()
        st.cache_data.clear()
        st.rerun()
    st.stop()


try:
    iniciar_banco()
    DF = carregar_cargas()
    AJUSTES = carregar_ajustes()
except RuntimeError as exc:
    tela_de_erro(str(exc))
except Exception:
    logger.exception("Falha inesperada ao carregar os dados")
    tela_de_erro("Erro inesperado ao carregar os dados. O detalhe técnico foi gravado no log.")

HOJE = cfg.hoje()


# =============================================================================
# NOTIFICAÇÕES E POP-UPS
# =============================================================================
def notificar_ok(mensagem: str, detalhe: str = "") -> None:
    """Guarda a mensagem de sucesso (com a hora), limpa o cache e recarrega.
    A tela de conclusão aparece no topo da página seguinte e a página rola até lá."""
    st.session_state["notificacao"] = (mensagem, detalhe, cfg.agora_texto())
    limpar_cache()
    st.rerun()


def gravando(titulo: str = "Gravando… aguarde"):
    """Painel central "Gravando..." enquanto o código dentro do `with` roda (gravar demora um pouco).
    Uso:  with gravando(): ...chamadas ao banco...
    Decisões (pop-up de erro, tela de conclusão) devem ficar FORA do `with`. Ver ui.gravando."""
    return ui.gravando(titulo)


@st.dialog("Não foi possível concluir")
def _dialogo_erros(titulo: str, problemas: list[str], dica: str) -> None:
    st.markdown(f"**{titulo}**")
    for p in problemas:
        st.markdown(f"- {p}")
    if dica:
        st.caption(dica)
    if st.button("Entendi", type="primary", width="stretch", key="fechar_erros"):
        st.rerun()


_DIALOGO = {"aberto": False}   # recriado a cada execução: no máximo UM pop-up por execução


def abrir_erros(titulo: str, problemas: list[str], dica: str = "") -> None:
    """Abre o pop-up de erros (Streamlit não permite dois st.dialog na mesma execução)."""
    if _DIALOGO["aberto"]:
        return
    _DIALOGO["aberto"] = True
    _dialogo_erros(titulo, problemas, dica)


@st.dialog("Excluir carregamento?")
def _dialogo_exclusao(id_: int, descricao: str) -> None:
    st.write(descricao)
    st.warning("Esta ação não pode ser desfeita.")
    c1, c2 = st.columns(2)
    if c1.button("Cancelar", width="stretch", key=f"cancelar_exclusao_{id_}"):
        st.rerun()
    if c2.button("Excluir", type="primary", width="stretch", key=f"confirmar_exclusao_{id_}"):
        with gravando("Excluindo… aguarde"):
            excluido = db.deletar_carga(id_)
        erro = db.ultimo_erro()
        if excluido:
            notificar_ok("Carregamento excluído.")
        if erro is None:       # nenhuma linha afetada e sem erro: já tinha sido excluído (toque duplo)
            notificar_ok("Carregamento excluído.", "Ele já havia sido removido.")
        st.error(erro)


# =============================================================================
# AUXILIARES DE TELA
# =============================================================================
def grafico(fig, altura: int = 330, legenda: bool = True) -> None:
    st.plotly_chart(ui.estilizar(fig, altura, legenda), width="stretch", config=ui.CONFIG_GRAFICO)


def vazio(msg: str = "Ainda não há carregamentos para mostrar aqui.") -> None:
    st.info(msg)


def seletor_periodo(chave: str, padrao: str = "Mês atual"):
    """Filtro de período. Devolve (início, fim, opção) ou None se o intervalo personalizado estiver incompleto."""
    opcao = st.selectbox("Período", cfg.OPCOES_PERIODO, index=cfg.OPCOES_PERIODO.index(padrao),
                         key=f"{chave}_periodo")
    custom = None
    if opcao == "Personalizado":
        escolhido = st.date_input("De / até", value=(HOJE.replace(day=1), HOJE), max_value=HOJE,
                                  format="DD/MM/YYYY", key=f"{chave}_custom")
        if not isinstance(escolhido, (tuple, list)) or len(escolhido) != 2:
            st.info("Escolha a data inicial e a final.")
            return None
        custom = (escolhido[0], escolhido[1])
    ini, fim = an.definir_periodo(opcao, HOJE, DF, custom)
    return ini, fim, opcao


def tabela_para_exibir(d: pd.DataFrame) -> pd.DataFrame:
    """Colunas legíveis para st.dataframe (mais recentes primeiro)."""
    t = d.sort_values(["data", "id"], ascending=False)
    return pd.DataFrame({
        "ID": t["id"], "Data": t["data"].dt.date, "Dia": t["dia_semana"], "Turno": t["turno"],
        "Carga": t["carga_no_dia"], "Volumes": t["volumes"], "Devoluções": t["devolucoes"],
        "Diária": t["valor_diaria"], "Descontos": t["descontos"], "Líquido": t["liquido"],
        "Observações": t["observacoes"].fillna(""),
    })


CONFIG_COLUNAS = {
    "Data": st.column_config.DateColumn("Data", format="DD/MM/YYYY"),
    "Diária": st.column_config.NumberColumn("Diária", format="R$ %.2f"),
    "Descontos": st.column_config.NumberColumn("Descontos", format="R$ %.2f"),
    "Líquido": st.column_config.NumberColumn("Líquido", format="R$ %.2f"),
}


# =============================================================================
# ABA: REGISTRAR
# =============================================================================
def aba_registrar() -> None:
    r = st.session_state.setdefault("form_reset", 0)
    with ui.caixa("registrar"):
        ui.painel("Novo carregamento", "Cada carregamento do dia paga uma diária.")
        data_sel = st.date_input("Dia de trabalho", value=HOJE, max_value=HOJE,
                                 format="DD/MM/YYYY", key=f"data_{r}")
        fds = cfg.eh_fim_de_semana(data_sel)
        sugerido = AJUSTES[cfg.AJUSTE_VALOR_FIM_DE_SEMANA if fds else cfg.AJUSTE_VALOR_SEMANA]
        st.caption(f"{cfg.nome_dia(data_sel)} · {cfg.rotulo_mes(cfg.chave_mes(data_sel))} · "
                   f"{'fim de semana' if fds else 'dia útil'}")
        turno = st.radio("Turno", cfg.TURNOS, horizontal=True, key=f"turno_{r}")

        with ui.linha_compacta("reg-1"):
            c1, c2 = st.columns(2)
            volumes = c1.number_input(f"Volumes (máx. {cfg.MAX_VOLUMES})", min_value=0, max_value=cfg.MAX_VOLUMES,
                                      value=0, step=1, key=f"vol_{r}")
            # A chave inclui fds E o valor sugerido: o Streamlit reaproveita o valor de um campo
            # enquanto a chave for a mesma. Assim o campo é recriado com o valor certo ao trocar a
            # data entre dia útil e fim de semana, e também depois de alterar os valores em Ajustes.
            valor = c2.number_input("Valor da diária (R$)", min_value=0.0, max_value=cfg.VALOR_MAXIMO,
                                    value=float(sugerido), step=1.0, format="%.2f",
                                    key=f"valor_{r}_{int(fds)}_{sugerido:.2f}")
        with ui.linha_compacta("reg-2"):
            c3, c4 = st.columns(2)
            devol = c3.number_input("Devoluções (pacotes)", min_value=0, max_value=cfg.MAX_VOLUMES,
                                    value=0, step=1, key=f"dev_{r}")
            desc = c4.number_input("Descontos (R$)", min_value=0.0, max_value=cfg.VALOR_MAXIMO,
                                   value=0.0, step=1.0, format="%.2f", key=f"desc_{r}")
        obs = st.text_input("Observação (opcional)", max_chars=200, key=f"obs_{r}")
        st.caption(f"Líquido deste carregamento: **{an.br_moeda(valor - desc)}**")

        # Botão verde e compacto (o CSS pega a chave "btn-salvar"; no celular ocupa a largura toda)
        with st.container(key="btn-salvar"):
            clicou = st.button("Salvar carregamento", type="primary", key=f"salvar_{r}",
                               icon=":material/check:")
        if clicou:
            # 1) trabalho lento (consulta + validação + gravação) com o cartão "Gravando..." à vista
            with gravando():
                n_dia = db.contar_cargas_no_dia(data_sel)
                problemas: list[str] = []
                novo = None
                if n_dia is not None:
                    problemas = val.validar_carga(data_sel, turno, int(volumes), float(valor),
                                                  int(devol), float(desc), n_dia)
                    if not problemas:
                        # Proteção contra TOQUE DUPLO: se um carregamento idêntico acabou de ser
                        # gravado (primeiro toque), não grava outro; trata como salvo.
                        ja_gravado = db.carga_recente_igual(data_sel, turno, int(volumes), float(valor),
                                                            int(devol), float(desc), obs)
                        if ja_gravado is False:
                            novo = db.inserir_carga(data_sel, turno, int(volumes), float(valor),
                                                    int(devol), float(desc), obs)
                        elif ja_gravado:
                            novo = 0          # já existia: segue como sucesso, sem inserir
            # 2) decisão (fora do spinner)
            if n_dia is None:
                abrir_erros("Não foi possível verificar o dia",
                            [db.ultimo_erro() or "Falha ao consultar o banco."])
            elif problemas:
                abrir_erros("Revise os dados", problemas, "Nada foi gravado.")
            elif novo is None:
                abrir_erros("Não foi possível gravar",
                            [db.ultimo_erro() or "Falha ao gravar no banco."],
                            "Seus dados continuam no formulário.")
            else:
                st.session_state["form_reset"] = r + 1
                notificar_ok("Carregamento salvo.",
                             f"{cfg.nome_dia(data_sel)}, {data_sel.strftime('%d/%m/%Y')} · {turno} · "
                             f"{volumes} volumes · {an.br_moeda(valor - desc)} líquido")

    if not DF.empty:
        ui.painel("Últimos registros")
        ui.lista_cargas(DF, limite=5)


# =============================================================================
# ABA: DASHBOARD
# =============================================================================
def aba_dashboard() -> None:
    if DF.empty:
        return vazio()
    f1, f2 = st.columns(2)
    with f1:
        periodo = seletor_periodo("dash")
    with f2:
        turnos = st.multiselect("Turnos", cfg.TURNOS, default=cfg.TURNOS, key="dash_turnos")
    if periodo is None:
        return
    ini, fim, opcao = periodo
    dfp = an.filtrar(DF, ini, fim, turnos)
    if dfp.empty:
        return vazio("Nenhum carregamento no período e turnos selecionados.")

    res = an.resumo(dfp)
    ant = None
    if opcao != "Tudo":
        p_ini, p_fim = an.periodo_anterior(ini, fim)
        ant = an.resumo(an.filtrar(DF, p_ini, p_fim, turnos))

    def d(chave, inverso=False):
        return ui.delta(res[chave], ant[chave] if ant else None, inverso)

    ui.faixa_kpis([
        ("Líquido a receber", an.br_moeda(res["liquido"]), d("liquido")),
        ("Dias trabalhados", an.br_num(res["dias"]), d("dias")),
        ("Carregamentos", an.br_num(res["cargas"]), d("cargas")),
        ("Volumes", an.br_num(res["volumes"]), d("volumes")),
        ("Média por carregamento", an.br_moeda(res["media_por_carga"]), d("media_por_carga")),
        ("Média por dia trabalhado", an.br_moeda(res["media_por_dia"]), d("media_por_dia")),
        ("Descontos", an.br_moeda(res["descontos"]), d("descontos", inverso=True)),
        ("Devoluções", f'{an.br_num(res["devolucoes"])} ({an.br_pct(res["taxa_devolucao"])})',
         "do total de volumes"),
    ], destacar_primeiro=True)

    ui.painel("Ganho líquido por dia", "Cada barra é um dia; as cores mostram o turno.")
    dia_turno = an.agrupar_dia_turno(dfp)
    grafico(px.bar(dia_turno, x="data", y="liquido", color="turno", color_discrete_map=cfg.CORES_TURNO,
                   category_orders={"turno": cfg.TURNOS}, labels={"liquido": "Líquido (R$)", "data": "Dia"}))

    g1, g2 = st.columns(2)
    with g1:
        ui.painel("Média líquida por dia da semana", "Por carregamento. Amarelo = fim de semana.")
        dow = an.por_dia_semana(dfp)
        dow["Tipo"] = dow["fim_de_semana"].map({True: "Fim de semana", False: "Dia útil"})
        grafico(px.bar(dow, x="dia", y="media_liquido", color="Tipo",
                       color_discrete_map={"Fim de semana": cfg.TEMA["ambar"], "Dia útil": cfg.TEMA["azul_marca"]},
                       labels={"media_liquido": "Média (R$)", "dia": ""}), legenda=False)
    with g2:
        ui.painel("Líquido por turno", "Total no período.")
        pt = an.por_turno(dfp)
        grafico(px.bar(pt, x="turno", y="liquido", color="turno", color_discrete_map=cfg.CORES_TURNO,
                       labels={"liquido": "Líquido (R$)", "turno": ""}), legenda=False)

    g3, g4 = st.columns(2)
    with g3:
        ui.painel("Líquido por semana", "Semanas de segunda a domingo.")
        sem = an.agrupar_semana(dfp)
        sem["Semana de"] = sem["semana"].dt.strftime("%d/%m")
        grafico(px.bar(sem, x="Semana de", y="liquido", labels={"liquido": "Líquido (R$)"},
                       color_discrete_sequence=[cfg.TEMA["azul"]]), legenda=False)
    with g4:
        ui.painel("Evolução mensal", "Líquido de cada mês (todo o histórico dos turnos escolhidos).")
        mensal = an.agrupar_mes(DF[DF["turno"].isin(turnos)])
        grafico(px.bar(mensal, x="rotulo", y="liquido", labels={"liquido": "Líquido (R$)", "rotulo": ""},
                       color_discrete_sequence=[cfg.TEMA["verde"]]), legenda=False)


# =============================================================================
# ABA: HISTÓRICO (consulta, edição e exclusão)
# =============================================================================
def aba_historico() -> None:
    if DF.empty:
        return vazio()
    sub_cons, sub_edit = st.tabs(["Consultar", "Editar ou excluir"])

    with sub_cons:
        f1, f2 = st.columns(2)
        with f1:
            periodo = seletor_periodo("hist", padrao="Tudo")
        with f2:
            turnos = st.multiselect("Turnos", cfg.TURNOS, default=cfg.TURNOS, key="hist_turnos")
        if periodo is not None:
            ini, fim, _ = periodo
            dfp = an.filtrar(DF, ini, fim, turnos)
            if dfp.empty:
                vazio("Nenhum carregamento com esses filtros.")
            else:
                res = an.resumo(dfp)
                st.caption(f"{res['cargas']} carregamento(s) · {an.br_num(res['volumes'])} volumes · "
                           f"líquido {an.br_moeda(res['liquido'])}")
                ui.lista_cargas(dfp)
                with st.expander("Ver como tabela (todas as colunas)"):
                    st.dataframe(tabela_para_exibir(dfp), hide_index=True, width="stretch",
                                 column_config=CONFIG_COLUNAS)

    with sub_edit:
        recentes = DF.sort_values(["data", "id"], ascending=False).head(200)
        rotulos = {int(x.id): f"{x.data.strftime('%d/%m/%Y')} · {x.turno} · {x.volumes} vol · "
                              f"{an.br_moeda(x.liquido)} (#{x.id})" for x in recentes.itertuples()}
        st.caption("Mostrando os 200 registros mais recentes.")
        escolhido = st.selectbox("Carregamento", list(rotulos), format_func=lambda i: rotulos[i], key="edit_sel")
        linha = DF[DF["id"] == escolhido].iloc[0]
        p = f"e{escolhido}_"      # prefixo: trocar de registro recarrega os valores
        with ui.caixa("editar"):
            nova_data = st.date_input("Dia de trabalho", value=linha["data"].date(), max_value=HOJE,
                                      format="DD/MM/YYYY", key=p + "data")
            novo_turno = st.selectbox("Turno", cfg.TURNOS, index=cfg.TURNOS.index(linha["turno"]), key=p + "turno")
            with ui.linha_compacta("edit-1"):
                c1, c2 = st.columns(2)
                n_vol = c1.number_input("Volumes", min_value=0, max_value=cfg.MAX_VOLUMES,
                                        value=int(linha["volumes"]), step=1, key=p + "vol")
                n_valor = c2.number_input("Valor da diária (R$)", min_value=0.0, max_value=cfg.VALOR_MAXIMO,
                                          value=float(linha["valor_diaria"]), step=1.0, format="%.2f",
                                          key=p + "valor")
            with ui.linha_compacta("edit-2"):
                c3, c4 = st.columns(2)
                n_dev = c3.number_input("Devoluções", min_value=0, max_value=cfg.MAX_VOLUMES,
                                        value=int(linha["devolucoes"]), step=1, key=p + "dev")
                n_desc = c4.number_input("Descontos (R$)", min_value=0.0, max_value=cfg.VALOR_MAXIMO,
                                         value=float(linha["descontos"]), step=1.0, format="%.2f", key=p + "desc")
            n_obs = st.text_input("Observação", value="" if pd.isna(linha["observacoes"]) else linha["observacoes"],
                                  max_chars=200, key=p + "obs")
            with ui.linha_compacta("edit-btn"):
                b1, b2 = st.columns(2)
                with b1, st.container(key="btn-verde-salvar"):      # mesmo visual verde do Registrar
                    salvar = st.button("Salvar", type="primary", key=p + "salvar", icon=":material/check:")
                with b2:
                    excluir = st.button("Excluir", key=p + "excluir", icon=":material/delete:")

        if salvar:
            with gravando():
                n_dia = db.contar_cargas_no_dia(nova_data, excluir_id=escolhido)
                problemas: list[str] = []
                atualizado = False
                if n_dia is not None:
                    problemas = val.validar_carga(nova_data, novo_turno, int(n_vol), float(n_valor),
                                                  int(n_dev), float(n_desc), n_dia)
                    if not problemas:
                        atualizado = db.atualizar_carga(escolhido, {
                            "data": nova_data, "turno": novo_turno, "volumes": int(n_vol),
                            "valor_diaria": float(n_valor), "devolucoes": int(n_dev),
                            "descontos": float(n_desc), "observacoes": n_obs})
            if n_dia is None:
                abrir_erros("Não foi possível verificar o dia", [db.ultimo_erro() or "Falha ao consultar o banco."])
            elif problemas:
                abrir_erros("Revise os dados", problemas, "Nada foi alterado.")
            elif atualizado:
                notificar_ok("Carregamento atualizado.", f"Registro #{escolhido}")
            else:
                abrir_erros("Não foi possível salvar", [db.ultimo_erro() or "Falha ao gravar no banco."],
                            "Seus dados continuam no formulário.")
        if excluir:
            _dialogo_exclusao(escolhido, rotulos[escolhido])


# =============================================================================
# ABA: FECHAMENTO MENSAL
# =============================================================================
def _gerar_arquivo(nome: str, gerar) -> bytes:
    """Gera um arquivo de exportação no momento do clique; se falhar, registra o detalhe no log e repassa o erro."""
    try:
        return gerar()
    except Exception:
        logger.exception("Falha ao gerar o %s do fechamento", nome)
        raise


def aba_fechamento() -> None:
    if DF.empty:
        return vazio()
    meses = sorted(DF["mes"].unique(), reverse=True)
    mes = st.selectbox("Mês", meses, format_func=cfg.rotulo_mes, key="fech_mes")
    dfm = an.fechamento_mensal(DF, mes)
    res = an.resumo(dfm)
    titulo = f"Fechamento - {cfg.rotulo_mes(mes)}"

    ui.faixa_kpis([
        ("Líquido a receber", an.br_moeda(res["liquido"]), "diárias menos descontos"),
        ("Total de diárias", an.br_moeda(res["bruto"]), f"{res['cargas']} carregamento(s)"),
        ("Descontos", an.br_moeda(res["descontos"]), ""),
        ("Dias trabalhados", an.br_num(res["dias"]), ""),
        ("Volumes", an.br_num(res["volumes"]), f"R$/volume: {an.br_moeda(res['valor_por_volume'])}"),
        ("Devoluções", an.br_num(res["devolucoes"]), f"{an.br_pct(res['taxa_devolucao'])} dos volumes"),
    ], destacar_primeiro=True)

    ui.painel("Exportar", "Arquivos prontos para guardar ou enviar.")
    with ui.linha_compacta("export"):
        b1, b2 = st.columns(2)
    # Os arquivos só são GERADOS e baixados quando o usuário CLICA: `data` recebe uma FUNÇÃO (Streamlit >= 1.52)
    # e on_click="ignore" evita recarregar a página. Na v1.2.1 o Excel e o PDF eram gerados a cada interação
    # (em qualquer aba) e o navegador os baixava sozinho ao abrir o app, o que acionava programas como o
    # Internet Download Manager e gastava processamento e dados do celular.
    def _excel() -> bytes:
        return _gerar_arquivo("Excel", lambda: ex.gerar_excel(dfm, res, titulo))

    def _pdf() -> bytes:
        return _gerar_arquivo("PDF", lambda: ex.gerar_pdf(dfm, res, titulo))

    b1.download_button("⬇️ Baixar Excel", data=_excel, file_name=f"fechamento_{mes}.xlsx", width="stretch",
                       key="dl_excel", on_click="ignore",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    b2.download_button("⬇️ Baixar PDF", data=_pdf, file_name=f"fechamento_{mes}.pdf", width="stretch",
                       key="dl_pdf", on_click="ignore", mime="application/pdf")

    ui.painel("Por turno")
    pt = an.por_turno(dfm)
    # Valores já formatados em texto (padrão brasileiro: R$ 1.050,00); a tabela é só de leitura.
    st.dataframe(pd.DataFrame({
        "Turno": pt["turno"], "Cargas": pt["cargas"].map(an.br_num), "Volumes": pt["volumes"].map(an.br_num),
        "Líquido": pt["liquido"].map(an.br_moeda),
    }), hide_index=True, width="stretch")

    ui.painel("Carregamentos do mês")
    ui.lista_cargas(dfm, limite=100)
    with st.expander("Ver como tabela (todas as colunas)"):
        st.dataframe(tabela_para_exibir(dfm), hide_index=True, width="stretch", column_config=CONFIG_COLUNAS)


# =============================================================================
# ABA: AJUSTES
# =============================================================================
def aba_ajustes() -> None:
    with ui.caixa("ajustes"):
        ui.painel("Valor sugerido da diária",
                  "Usado para preencher o campo ao registrar. Você pode alterá-lo em cada registro "
                  "(por exemplo, em feriados).")
        with ui.linha_compacta("aj"):
            c1, c2 = st.columns(2)
            v_sem = c1.number_input("Segunda a sexta (R$)", min_value=0.0, max_value=cfg.VALOR_MAXIMO, step=1.0,
                                    value=AJUSTES[cfg.AJUSTE_VALOR_SEMANA], format="%.2f", key="aj_semana")
            v_fds = c2.number_input("Sábado e domingo (R$)", min_value=0.0, max_value=cfg.VALOR_MAXIMO, step=1.0,
                                    value=AJUSTES[cfg.AJUSTE_VALOR_FIM_DE_SEMANA], format="%.2f", key="aj_fds")
        with st.container(key="btn-salvar-ajustes"):
            clicou = st.button("Salvar ajustes", type="primary", key="aj_salvar", icon=":material/check:")
        if clicou:
            with gravando():
                ok1 = db.gravar_ajuste(cfg.AJUSTE_VALOR_SEMANA, f"{v_sem:.2f}")
                ok2 = db.gravar_ajuste(cfg.AJUSTE_VALOR_FIM_DE_SEMANA, f"{v_fds:.2f}")
            if ok1 and ok2:
                notificar_ok("Ajustes salvos.", "Os novos valores já valem para os próximos registros.")
            else:
                abrir_erros("Não foi possível salvar os ajustes", [db.ultimo_erro() or "Falha ao gravar no banco."])
    st.caption(f"Regras fixas (arquivo config.py): até {cfg.MAX_VOLUMES} volumes por carregamento e "
               f"{cfg.MAX_CARGAS_POR_DIA} carregamentos por dia.")
    with st.expander("Sobre o sistema, indicadores e versões"):
        aba_sobre()


# =============================================================================
# ABA: SOBRE
# =============================================================================
def aba_sobre() -> None:
    st.markdown(f"""
**{cfg.APP_NOME}** · versão **{cfg.VERSAO}** ({cfg.DATA_VERSAO})

**Como ler os indicadores**
- **Líquido** = diária − descontos. **Bruto** = soma das diárias.
- **Média por carregamento** = líquido ÷ carregamentos. **Média por dia** = líquido ÷ dias trabalhados.
- **R$/volume** = bruto ÷ volumes (quanto cada pacote rendeu antes dos descontos).
- **Devoluções** são pacotes devolvidos: contam como informação e **não** reduzem o valor sozinhas.
  Se houve cobrança, lance o valor em **Descontos**.
- **Variações** (▲▼) comparam com o período imediatamente anterior, de mesma duração.

**Dados:** guardados no seu banco PostgreSQL. Datas no horário de Brasília.
**Acesso:** {"protegido por senha." if _segredo("APP_SENHA") else "sem senha (quem tiver o link vê e altera os dados). Veja o README para ativar."}

**Histórico de versões**
""")
    for versao, data, resumo in cfg.HISTORICO:
        st.markdown(f"- **{versao}** ({data}): {resumo}")


# =============================================================================
# MONTAGEM DA PÁGINA
# =============================================================================
ui.topo()

NOTIF = st.session_state.pop("notificacao", None)
if NOTIF:
    ui.aviso_ok(*NOTIF)          # tela de conclusão: título, detalhe e hora
    ui.rolar_para_o_topo()       # no celular o usuário está embaixo (botão Salvar); leva até a mensagem

tab_reg, tab_dash, tab_hist, tab_fech, tab_aj = st.tabs(
    ["📝 Registrar", "📊 Painel", "🗂️ Histórico", "🧾 Fechamento", "⚙️ Ajustes"])

with tab_reg, ui.protegido("Registrar"):
    aba_registrar()
with tab_dash, ui.protegido("Dashboard"):
    aba_dashboard()
with tab_hist, ui.protegido("Histórico"):
    aba_historico()
with tab_fech, ui.protegido("Fechamento"):
    aba_fechamento()
with tab_aj, ui.protegido("Ajustes"):
    aba_ajustes()

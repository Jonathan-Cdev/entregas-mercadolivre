"""
=============================================================================
CONFIGURAÇÃO CENTRAL - ENTREGAS MERCADO LIVRE
=============================================================================
Única fonte de verdade para: versão e histórico, regras de negócio, listas
fixas (turnos, dias, meses), fuso horário e tema visual (cores do Mercado Livre).

Regra de camadas: este módulo usa SÓ a biblioteca padrão do Python (sem
Streamlit, sem pandas, sem banco). Todos os outros módulos importam daqui.
=============================================================================
"""

from datetime import date, datetime
from zoneinfo import ZoneInfo

# -----------------------------------------------------------------------------
# NOME DO SISTEMA
# -----------------------------------------------------------------------------
APP_NOME = "Entregas Mercado Livre"
APP_SUBTITULO = "Carregamentos, diárias e fechamento do mês"

# -----------------------------------------------------------------------------
# VERSÃO E HISTÓRICO  (REGRA DO PROJETO: a cada mudança, suba a versão aqui,
# acrescente a linha NO TOPO da lista e copie o mesmo texto para a seção
# "Histórico de versões" do README. O teste test_readme.py confere as duas coisas.)
# Esquema: 1.X.0 = mudança visível ou funcionalidade nova; 1.X.Y = correção pequena.
# -----------------------------------------------------------------------------
HISTORICO = [
    ("1.2.3", "29/12/2026",
     "Tela de senha: o campo agora é marcado como senha já existente (current-password), então o navegador "
     "deixa de sugerir uma 'senha forte nova' a cada abertura e passa a oferecer salvar e preencher a sua senha."),
    ("1.2.2", "29/12/2026",
     "Excel e PDF do fechamento agora só são gerados e baixados quando você clica no botão: "
     "o app não baixa mais arquivos sozinho ao abrir (isso acionava o Internet Download Manager) "
     "e deixa de gastar processamento e dados do celular. Requer Streamlit 1.52 ou mais novo."),
    ("1.2.1", "29/12/2026",
     "Corrige o topo cortado na versão publicada: o conteúdo agora começa abaixo da barra do Streamlit, "
     "que fica visível na hospedagem (computador e celular)."),
    ("1.2.0", "28/12/2026",
     "Botão Salvar verde e compacto; painel central 'Gravando... aguarde' durante cada gravação; "
     "tela de conclusão com horário e rolagem automática ao topo; menu fixo na parte de baixo no celular; "
     "proteção contra gravação em dobro no toque duplo; guia de publicação no Streamlit Cloud no README."),
    ("1.1.0", "27/12/2026",
     "Reformulado para o Mercado Livre: cores e topo com logo (arquivo assets/logo.png), "
     "layout reescrito para celular (lista em cartões, tabs enxutas, alvos de toque grandes) "
     "e histórico de versões dentro do app."),
    ("1.0.0", "20/12/2026",
     "Primeira versão (Shopee): registro, consulta, edição e exclusão de carregamentos, "
     "dashboard, fechamento mensal em Excel e PDF, ajustes de valor, senha opcional."),
]
VERSAO = HISTORICO[0][0]
DATA_VERSAO = HISTORICO[0][1]

# -----------------------------------------------------------------------------
# FUSO HORÁRIO
# O servidor na nuvem costuma rodar em UTC. Sem isto, um registro feito depois
# das 21h (horário de Brasília) cairia no dia seguinte. Toda "data de hoje" do
# sistema deve vir de hoje(), nunca de date.today() nem de CURRENT_DATE do SQL.
# -----------------------------------------------------------------------------
FUSO = "America/Sao_Paulo"


def hoje() -> date:
    """Data de hoje no horário de Brasília."""
    return datetime.now(ZoneInfo(FUSO)).date()


def agora_texto() -> str:
    """Hora atual de Brasília no formato '14:32' (usada na tela de conclusão)."""
    return datetime.now(ZoneInfo(FUSO)).strftime("%H:%M")


# -----------------------------------------------------------------------------
# LISTAS FIXAS
# -----------------------------------------------------------------------------
TURNOS = ["Diurno", "Vespertino", "Noturno"]

# O índice corresponde a date.weekday(): 0 = segunda ... 6 = domingo
DIAS_SEMANA = ["Segunda-feira", "Terça-feira", "Quarta-feira", "Quinta-feira",
               "Sexta-feira", "Sábado", "Domingo"]
DIAS_SEMANA_CURTO = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]

MESES = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho",
         "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"]

# -----------------------------------------------------------------------------
# REGRAS DE NEGÓCIO (ajuste aqui se a realidade mudar)
# -----------------------------------------------------------------------------
MAX_VOLUMES = 120          # pacotes por carregamento (teto informado pelo usuário)
MAX_CARGAS_POR_DIA = 3     # carregamentos por dia (o usuário faz de 2 a 3)
VALOR_MAXIMO = 5000.00     # teto de segurança para valores em R$ (evita erro de digitação)

# Dias que usam o valor de "fim de semana" (date.weekday(): 5 = sábado, 6 = domingo).
# Feriados NÃO são detectados: nesses dias, edite o valor sugerido manualmente.
DIAS_FIM_DE_SEMANA = (5, 6)

# Chaves dos ajustes gravados no banco (tabela ent_ajustes) e seus padrões.
# Os padrões são 0,00 de propósito: os valores reais são definidos pelo usuário
# na aba Ajustes (não inventamos quanto a plataforma paga).
AJUSTE_VALOR_SEMANA = "valor_semana"
AJUSTE_VALOR_FIM_DE_SEMANA = "valor_fim_de_semana"
AJUSTES_PADRAO = {
    AJUSTE_VALOR_SEMANA: 0.0,
    AJUSTE_VALOR_FIM_DE_SEMANA: 0.0,
}

# Períodos oferecidos nos filtros do Dashboard, Histórico e afins.
OPCOES_PERIODO = ["Mês atual", "Mês anterior", "Últimos 7 dias", "Últimos 30 dias",
                  "Últimos 90 dias", "Ano atual", "Tudo", "Personalizado"]

# -----------------------------------------------------------------------------
# TEMA - cores do Mercado Livre (as cores do app inteiro vêm daqui; o tema nativo
# do Streamlit está em .streamlit/config.toml e deve ficar igual a estes valores)
# -----------------------------------------------------------------------------
TEMA = {
    "amarelo": "#FFE600",         # faixa do topo (amarelo característico da marca)
    "amarelo_claro": "#FFF9C2",   # fundos de destaque suaves
    "ambar": "#F5B800",           # fim de semana nos gráficos
    "azul_marca": "#2D3277",      # azul escuro da marca (textos de destaque, gráficos)
    "azul": "#3483FA",            # azul de ação (botões, links, destaques)
    "azul_escuro": "#2968C8",     # azul de ação ao passar o dedo/mouse
    "azul_claro": "#E3EEFD",
    "tinta": "#333333",           # texto principal
    "cinza": "#666666",           # texto secundário
    "fundo": "#EBEBEB",           # fundo da página
    "borda": "#D9D9D9",
    "verde": "#00A650",           # dinheiro a receber / variação positiva
    "verde_claro": "#E2F5EA",
    "vermelho": "#F23D4F",        # alertas / variação negativa
}

# Cores dos turnos nos gráficos (precisam se distinguir entre si e do fundo branco)
CORES_TURNO = {"Diurno": "#F5B800", "Vespertino": "#3483FA", "Noturno": "#2D3277"}

# Arquivo opcional com a logo (o usuário coloca o arquivo oficial aqui; ver README)
PASTA_ASSETS = "assets"
NOMES_LOGO = ("logo.png", "logo.svg", "logo.webp", "logo.jpg", "logo.jpeg")


# -----------------------------------------------------------------------------
# FUNÇÕES AUXILIARES DE DATA (puras, sem dependências)
# -----------------------------------------------------------------------------
def nome_dia(d: date) -> str:
    """'Sábado' para 19/12/2026."""
    return DIAS_SEMANA[d.weekday()]


def eh_fim_de_semana(d: date) -> bool:
    """True para sábado e domingo."""
    return d.weekday() in DIAS_FIM_DE_SEMANA


def chave_mes(d: date) -> str:
    """'2026-12' para qualquer data de dezembro de 2026."""
    return d.strftime("%Y-%m")


def rotulo_mes(chave: str) -> str:
    """'Dezembro/2026' a partir de '2026-12'."""
    ano, mes = chave.split("-")
    return f"{MESES[int(mes) - 1]}/{ano}"

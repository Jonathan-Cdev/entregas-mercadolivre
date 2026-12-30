# 📦 Entregas Mercado Livre — carregamentos, diárias e fechamento do mês

> Documento escrito para ser lido por **uma pessoa ou por outra IA** que vá manter o projeto.
> Leia as seções 1 a 3 antes de mudar qualquer coisa, e a seção 14 antes de abrir um pedido de alteração.

## 1. Ficha rápida

| Item | Valor |
|---|---|
| Versão do sistema | **1.2.3** (29/12/2026) |
| O que é | App web, **feito primeiro para celular**, para um entregador autônomo do Mercado Livre registrar cada carregamento, consultar/editar/excluir, ver o painel e fechar o mês (Excel e PDF) |
| Stack | Python 3.12 · Streamlit (>= 1.52) · PostgreSQL (qualquer um; usado: Supabase, *Session pooler*) · pandas · plotly · openpyxl · reportlab |
| Usuário | **Uma única pessoa** (sem `usuario_id` nas tabelas). Senha opcional via `APP_SENHA` |
| Entrada | `app.py` → `streamlit run app.py` |
| Identidade visual | Cores do Mercado Livre (amarelo `#FFE600`, azul `#3483FA`/`#2D3277`, verde `#00A650`). **A logo é o arquivo oficial que o usuário coloca em `assets/logo.png`** (seção 5) |
| Testados nesta versão | Streamlit 1.68, pandas 3.0, plotly 7.2, reportlab 5.0, PostgreSQL 16, Python 3.12, Chromium headless (69 testes + conferência visual em 390 px e 1280 px + teste de toque duplo com banco lento) |
| **Não testado** | Celular físico (iPhone/Android), Safari, e o deploy no Streamlit Cloud/Supabase reais (ver seção 13) |
| Entrega de alterações | O usuário cola **arquivos completos** (nunca trechos) por cima dos antigos; cada entrega lista os arquivos trocados |
| Regra de versão | **Toda mudança sobe a versão** (seção 16) |

## 2. Contexto do negócio (o que o usuário contou)

- Trabalha entregando pacotes **em porta**, recebendo **valor fixo por rota** (a diária).
- Pode fazer **de 2 a 3 carregamentos por dia**. **Cada carregamento paga uma diária.**
- O valor da diária **muda no fim de semana** (sábado e domingo).
- Um carregamento tem no máximo **120 pacotes (volumes)**.
- Turnos: **Diurno, Vespertino, Noturno**.
- Quer: registrar, consultar, editar, excluir; painel com gráficos; **fechamento do mês** em Excel/PDF; campos de **devolução** e **descontos**.
- Usa o app **no celular, na rua**: a tela precisa funcionar sempre bem em tela pequena.
- A versão 1.0.0 foi feita para a Shopee; a 1.1.0 troca a marca para o Mercado Livre **sem mudar as regras nem o banco**.
- Plano futuro: virar aplicativo (seção 15).

## 3. Premissas assumidas (CONFIRMAR com o usuário)

| # | Premissa | Onde mudar se estiver errada |
|---|---|---|
| P1 | **Devolução = quantidade de pacotes devolvidos** (inteiro, não pode passar dos volumes). É informativa: **não** reduz o valor sozinha | `validacao.py`, coluna `devolucoes`, `analytics.resumo` |
| P2 | **Descontos = valor em R$** retirado da diária. **Líquido = diária − descontos** | coluna `descontos`, `analytics.preparar` (coluna `liquido`) |
| P3 | **Fim de semana = sábado e domingo.** Feriados não são detectados; o usuário edita o valor sugerido no registro | `config.DIAS_FIM_DE_SEMANA` |
| P4 | Máximo de **3 carregamentos por dia** (bloqueia o 4º) | `config.MAX_CARGAS_POR_DIA` |
| P5 | Volumes: de **1 a 120** (zero não é aceito) | `config.MAX_VOLUMES`, `validacao.py` |
| P6 | Valores sugeridos da diária começam em **R$ 0,00**; o usuário define na aba Ajustes | `config.AJUSTES_PADRAO` |
| P7 | Não é permitido registrar data **futura** | `validacao.py` |
| P8 | **O Mercado Livre paga do mesmo jeito que o modelo da v1.0.0** (diária fixa por carregamento). Se o pagamento for outro (por pacote, por faixa de volume, bônus), o modelo de cálculo muda | `analytics.py`, `database.py`, `validacao.py` |

## 4. Como rodar

### 4.1 Banco de dados
Qualquer PostgreSQL serve: o app só precisa de uma `DATABASE_URL` comum (**trocar de provedor é editar essa linha, sem mexer no código**).
- **Supabase** (usado hoje): em **Connect → Session pooler**, copie a URI. Se a senha tiver `@ # / : %`, use uma só com letras e números ou codifique (`%40 %23 %2F %3A %25`). O plano gratuito **pausa o projeto após ~7 dias com pouca atividade**; é grátis retomar (*Resume project*).
- Alternativa gratuita em nuvem: Neon (não pausa por inatividade; o banco "dorme" e acorda sozinho).
- As tabelas são criadas sozinhas na primeira abertura (`database.init_database()`). Quem prefere criá-las à mão (e ligar o bloqueio da API pública do Supabase) usa o script da seção 11.

### 4.2 No computador (Windows)
```powershell
py install 3.12                                  # uma vez, se o Python 3.12 não estiver instalado
cd entregas_mercadolivre
copy .streamlit\secrets.toml.example .streamlit\secrets.toml
notepad .streamlit\secrets.toml                  # cole a DATABASE_URL e defina APP_SENHA
iniciar.bat                                      # cria .venv (Python 3.12), instala e abre o app
```
Manualmente: `py -3.12 -m venv .venv` → `.venv\Scripts\activate` → `python -m pip install -r requirements.txt` → `streamlit run app.py`.
Evite criar o projeto dentro de pastas sincronizadas (OneDrive/Área de Trabalho): a sincronização já corrompeu um `.venv`. Se `pip` der `source code string cannot contain null bytes`, apague a pasta `.venv` e recrie.

**Testar no celular:** com o celular no mesmo Wi-Fi, abra o *Network URL* que o Streamlit imprime no terminal.

### 4.3 Publicar no Streamlit Community Cloud (passo a passo)

Resultado: um endereço `https://nome-escolhido.streamlit.app` para abrir no celular, sem o computador ligado.

**A) Antes de começar (checklist de segurança)**
1. `.streamlit/secrets.toml` **não pode** ir para o GitHub (o `.gitignore` já bloqueia, **mas só vale para o Git**: se você subir arquivos pelo navegador do GitHub, não envie esse arquivo nem a pasta `.venv`).
2. A pasta `.venv` **nunca** vai para o GitHub (também está no `.gitignore`).
3. Tenha a `DATABASE_URL` (Session pooler do Supabase) e a `APP_SENHA` à mão para colar no passo C.

**B) Colocar o projeto no GitHub**
1. Crie uma conta em github.com e um repositório **Private** (ex.: `entregas-mercadolivre`).
2. No terminal, dentro da pasta do projeto (troque `SEU_USUARIO`):
```powershell
git init
git add .
git status                      # CONFIRA: não pode aparecer secrets.toml (só secrets.toml.example) nem .venv
git commit -m "v1.2.0"
git branch -M main
git remote add origin https://github.com/SEU_USUARIO/entregas-mercadolivre.git
git push -u origin main
```
(O GitHub pede login na primeira vez. Sem Git instalado: botão **Add file → Upload files** do repositório, arrastando **os arquivos e pastas de dentro** do projeto, sem `.venv` e sem `secrets.toml`.)

**C) Criar o app no Streamlit**
1. Entre em share.streamlit.io com a conta do GitHub e autorize o acesso (repositório privado exige a permissão extra de repositórios; o Streamlit cria uma *deploy key* só de leitura).
2. **Create app** → escolha o repositório, branch `main` e arquivo principal `app.py`.
3. **Advanced settings**: escolha **Python 3.12** e, em **Secrets**, cole o conteúdo do seu `secrets.toml` (as duas linhas `DATABASE_URL` e `APP_SENHA`).
4. **Deploy**. A primeira publicação leva alguns minutos (instala as dependências do `requirements.txt`).
5. Abra o endereço no celular e use **Adicionar à tela inicial** (Chrome: menu ⋮; Safari: Compartilhar) para ter um ícone como se fosse aplicativo.

**D) Atualizar depois** (cada versão nova): troque os arquivos na pasta e envie:
```powershell
git add .
git commit -m "v1.2.1"
git push
```
O Streamlit republica sozinho em segundos (limite: 5 atualizações por minuto).

**E) O que esperar do plano gratuito**
- O app **hiberna após ~12 horas sem acesso**; na primeira abertura depois disso aparece um botão para acordá-lo (leva alguns segundos).
- O **banco** (Supabase gratuito) é um serviço à parte e **pausa após ~7 dias sem uso** (*Resume project* é grátis). Uso diário evita as duas coisas.
- Sem `APP_SENHA`, qualquer pessoa com o endereço vê e altera os dados: **sempre defina uma**.
- Se a publicação falhar, abra **Manage app → Logs**: o erro aparece em português do banco (`DATABASE_URL` ausente, senha errada, projeto pausado) ou do pip (versão de pacote).

### 4.4 Segredos
```toml
DATABASE_URL = "postgresql://..."   # obrigatório
APP_SENHA    = "uma-senha-forte"    # opcional, MUITO recomendado: sem ela quem tiver o link vê e altera os dados
```
Nunca compartilhe o `secrets.toml` (nem dentro de uma pasta compactada). Se vazar, troque a senha do banco.

## 5. Logo e identidade visual

- **Logo:** coloque o arquivo oficial em `assets/logo.png` (ou `.svg`, `.webp`, `.jpg`). Ele aparece sozinho no topo e no ícone da aba do navegador. Máximo 1,5 MB; fundo transparente ou amarelo (`#FFE600`) casa melhor com a faixa do topo. Sem arquivo, o topo mostra só o nome. **A marca é registrada: o projeto não distribui a logo**, o usuário fornece a dele.
- **Cores:** definidas **uma vez** em `config.TEMA`. O tema nativo do Streamlit (`.streamlit/config.toml`) deve repetir os mesmos valores (há um teste que confere `azul`, `fundo` e `tinta`).
- Ao trocar a marca de novo: mude `config.APP_NOME`, `config.TEMA`, `config.CORES_TURNO`, `.streamlit/config.toml` e as constantes de cor no topo de `exportacao.py`.

## 6. Arquitetura em camadas

```
app.py ──► ui.py            aparência (CSS responsivo, topo com logo, KPIs, cartões, gráficos)
   │  ──► validacao.py      regras do formulário (Python puro)
   │  ──► analytics.py      cálculos com pandas (Python puro)
   │  ──► exportacao.py     bytes de Excel e PDF (sem Streamlit, sem banco)
   └────► database.py       SQL e conexão (única camada que fala com o banco)
         config.py          constantes, regras, versão/histórico e tema (só biblioteca padrão)
```

**Regra de ouro:** `config`, `validacao`, `analytics` e `exportacao` **não importam Streamlit nem banco**. `app.py` **não contém SQL**.

| Arquivo | Responsabilidade |
|---|---|
| `config.py` | nome do app, **versão e histórico (`HISTORICO`)**, listas fixas, limites, fuso `America/Sao_Paulo`, `hoje()`, paleta |
| `database.py` | conexão, criação das tabelas, CRUD de carregamentos, ajustes, tradução de erros |
| `validacao.py` | `validar_carga(...)` devolve **todos** os problemas de uma vez |
| `analytics.py` | `preparar`, períodos, `filtrar`, `resumo`, agrupamentos, formatação brasileira |
| `exportacao.py` | `gerar_excel(df, res, titulo)` e `gerar_pdf(df, res, titulo)` → `bytes` |
| `ui.py` | CSS (modelo com marcadores `@cor@`), `topo`, `faixa_kpis`, `lista_cargas`, `aviso_ok`, `protegido`, `estilizar` |
| `app.py` | uma função por aba e a montagem da página |
| `assets/` | onde o usuário coloca `logo.png` |
| `tests/` | 69 testes (seção 12) |

## 7. Modelo de dados (tabelas com prefixo `ent_`; **iguais às da v1.0.0**, não precisa migrar)

**`ent_cargas`** — uma linha por **carregamento**

| Coluna | Tipo | Regra |
|---|---|---|
| `id` | SERIAL PK | |
| `data` | DATE | dia de trabalho |
| `dia_semana` | TEXT | **derivado** da data em Python ("Sábado"); recalculado ao editar a data |
| `mes` | TEXT | **derivado**, `'AAAA-MM'` |
| `turno` | TEXT | CHECK em ('Diurno','Vespertino','Noturno') |
| `volumes` | INTEGER | CHECK 0..120 |
| `valor_diaria` | NUMERIC(10,2) | CHECK >= 0 |
| `devolucoes` | INTEGER | CHECK >= 0 e <= volumes |
| `descontos` | NUMERIC(10,2) | CHECK >= 0 |
| `observacoes` | TEXT | opcional |
| `criado_em` | TIMESTAMP | |

**`ent_ajustes`** — `chave TEXT PK`, `valor TEXT`, `atualizado_em`. Chaves: `valor_semana`, `valor_fim_de_semana`.

**Dinheiro é `NUMERIC`** (nunca float no banco). A data de "hoje" **nunca** vem de `CURRENT_DATE` (o servidor roda em UTC; um registro após 21h cairia no dia seguinte): use `config.hoje()`. O limite de 3 por dia é validado no app, **não** por constraint.

## 8. Telas (5 abas)

| Aba | O que faz |
|---|---|
| 📝 **Registrar** | Dia, turno, volumes, valor da diária (preenchido com o valor sugerido de dia útil ou de fim de semana), devoluções, descontos, observação. Mostra o líquido em tempo real. Botão **Salvar verde** (compacto à direita no computador, largura do cartão no celular). Ao salvar: painel "Gravando… aguarde" → tela de conclusão com horário. Mostra os 5 últimos registros em cartões |
| 📊 **Painel** | Filtro de período e turnos; 8 indicadores com variação ▲▼ contra o período anterior; 5 gráficos (líquido por dia colorido por turno, média por dia da semana, por turno, por semana, evolução mensal) |
| 🗂️ **Histórico** | *Consultar*: lista em **cartões** (tabela completa dentro de "Ver como tabela"). *Editar ou excluir*: os 200 mais recentes; exclusão com confirmação |
| 🧾 **Fechamento** | Escolhe o mês; indicadores, quadro por turno, cartões do mês e botões **Excel** e **PDF** |
| ⚙️ **Ajustes** | Valor sugerido da diária (semana e fim de semana) e, em "Sobre o sistema", definições dos indicadores e **histórico de versões** |

**Indicadores:** líquido = diária − descontos · bruto = soma das diárias · média por carregamento = líquido ÷ carregamentos · média por dia = líquido ÷ dias trabalhados · R$/volume = bruto ÷ volumes · taxa de devolução = devoluções ÷ volumes.

**Exportação:** o Excel grava **valores** (não fórmulas) de propósito: no celular, muitos visualizadores não calculam fórmulas criadas por biblioteca e mostrariam células vazias. O PDF usa Helvetica (cobre acentos). Cabeçalhos amarelos, títulos azuis.

## 9. Responsividade (celular primeiro)

Regras que o código garante (todas em `ui.py` e `app.py`):
1. **Uma coluna** no celular. `st.columns` empilha sozinho; campos curtos que devem ficar lado a lado usam `ui.linha_compacta(chave)` (CSS `flex-wrap: nowrap`).
2. **Indicadores:** 4 colunas no computador, **2 abaixo de 640 px** (1 linha menor abaixo de 360 px).
3. **Listas em cartões** (`ui.lista_cargas`): nenhuma tabela larga é a visão principal; a tabela completa fica escondida num expander.
4. **Toque:** botões, campos e opções do turno com no mínimo ~48 px; campos com **fonte de 16 px** (evita o zoom automático do iPhone).
5. **Menu fixo embaixo no celular** (≤ 640 px): as 5 abas ficam numa barra inferior de larguras iguais, como um aplicativo (no computador ficam no topo). A página ganha folga embaixo e respeita a área segura do iPhone (`env(safe-area-inset-bottom)`).
6. **Gráficos** sem zoom/arrasto (`dragmode=False`, `scrollZoom=False`), legenda embaixo, altura 300 px.
7. **Nada pode causar rolagem lateral da página** (`overflow-x: hidden` + elementos com `min-width: 0`).
8. **Feedback de gravação:** `with gravando():` escurece a tela e mostra um painel central "Gravando… aguarde" (fica visível em qualquer rolagem e bloqueia toques repetidos). Ao terminar, `notificar_ok` recarrega e mostra a **tela de conclusão** (selo verde, o que foi feito, horário de Brasília) e **rola a página até o topo** (no celular o usuário estava embaixo, no botão). Não há aviso flutuante (cobria o título no celular).
9. **Folga no topo:** a barra do Streamlit (`stHeader`, 60 px) flutua sobre o conteúdo e, **na hospedagem**, fica visível (localmente é transparente e não se nota). Por isso `.block-container` tem `padding-top` de pelo menos 3,75 rem (4,5 rem no computador, 4 rem no celular). Foi o defeito da v1.2.0 publicada: título da faixa amarela cortado.
10. **Downloads sob demanda:** `st.download_button` recebe uma **função** em `data` e `on_click="ignore"` (Streamlit >= 1.52). Passar os bytes prontos faz o navegador **baixar os arquivos sozinho ao abrir a página** (viu-se `GET /media/...pdf` sem clique) e gera Excel+PDF a cada interação do app, mesmo em outra aba (`st.tabs` executa todas as abas). Gerenciadores de download (IDM) abriam janela por isso. Se o IDM ainda abrir ao CLICAR em baixar, é a captura normal dele: exclua `localhost` e `*.streamlit.app` nas opções do IDM.
11. **Toque duplo:** o botão verde fica apagado e sem toque enquanto o app processa (CSS no atributo `data-test-script-state="running"`), e o banco reconhece um carregamento idêntico gravado há < 20 s (`db.carga_recente_igual`) e **não grava outro**. Motivo: com o banco lento, o segundo toque interrompia a primeira execução *depois* que ela já tinha gravado, e a segunda gravava de novo (2 registros, reproduzido em teste com banco 3 s mais lento).

**Como foi verificado (v1.1.0):** Chromium headless com Playwright, viewport 390×844 (celular) e 1280×800 (computador), as 5 abas com 70 registros de exemplo; **rolagem lateral = 0 px em todas**; capturas revisadas. **Não foi verificado em aparelho físico nem em Safari.** Para repetir: suba o app, entre (com senha, se houver) e use `page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")` em cada aba.

**Armadilhas de versão do Streamlit:** (a) a partir da 1.6x as abas são `div[data-testid="stTab"]` (antes `button[data-baseweb="tab"]`); o CSS cobre os dois. (b) O menu inferior, a trava do botão e a largura do botão no celular dependem desses seletores e do atributo `data-test-script-state`. Ao atualizar o Streamlit, rode a conferência visual acima e o teste de toque duplo.

## 10. Convenções do código (siga ao alterar)

- **Erros do banco nunca derrubam o app.** `database.py` devolve `None/False/[]` e a mensagem amigável sai de `db.ultimo_erro()`. Falha de carga vira `RuntimeError` dentro das funções com `@st.cache_*` (exceções não ficam em cache; retorno vazio ficaria).
- **Erro de formulário → pop-up** `abrir_erros(...)` (um `st.dialog` por execução; trava em `_DIALOGO`). **Sucesso → `notificar_ok(...)`** (guarda a mensagem, limpa o cache, `st.rerun()`; a faixa verde aparece no topo).
- **Toda gravação chama `limpar_cache()`** (via `notificar_ok`). O cache dos dados dura 120 s.
- **Padrão de todo botão que grava:** (1) trabalho lento dentro de `with gravando():`, só guardando resultados em variáveis; (2) **fora** do `with`, decidir: pop-up de erro (`abrir_erros`) ou `notificar_ok`. Botões de salvar ficam num `st.container(key="btn-salvar...")` (ou `btn-verde...` quando ao lado de outro botão) com `icon=":material/check:"`.
- **Gravação idempotente:** inserções criadas por um clique passam por `db.carga_recente_igual` antes de `db.inserir_carga`. Edição, exclusão e ajustes já são naturalmente repetíveis (exclusão repetida é tratada como sucesso).
- **Chaves de widgets:** no Registrar, o sufixo `r = st.session_state.form_reset` sobe após salvar (limpa os campos). O campo de valor tem chave `valor_{r}_{fds}_{valor_sugerido}`: **o valor sugerido precisa estar na chave**, senão o Streamlit mantém o valor antigo e o campo ignora mudanças feitas em Ajustes (bug real já corrigido). Na edição, o prefixo `e{id}_` recarrega os valores ao trocar de registro.
- **`st.rerun()` e `st.stop()` são `BaseException`**: `ui.protegido` usa `except Exception` e não os captura. Não troque.
- Cada aba está dentro de `ui.protegido(...)`: se uma falhar, só ela mostra aviso.
- Use `width="stretch"` (não `use_container_width`). Textos vindos do banco que entram em HTML passam por `html.escape` (ver `ui.lista_cargas`).
- Dinheiro: `Decimal` no banco, `float` no pandas, exibição por `analytics.br_moeda`. Tabelas somente leitura mostram texto já formatado (R$ 1.050,00).
- CSS: use os marcadores `@cor@` do modelo em `ui._CSS_MODELO` (as chaves de `config.TEMA`); nunca escreva hexadecimal solto.
- Comentários e mensagens em português; erros dizem o que está errado **e** o que é permitido.
- Estilo visual: textos em frase normal (sem caixa alta nos rótulos), poucas cores por tela, verde só para dinheiro a receber.

## 11. Segurança

- Segredos só em `st.secrets` (`.streamlit/secrets.toml` está no `.gitignore`).
- O campo de senha usa `autocomplete="current-password"` (o padrão do Streamlit para `type="password"` é `new-password`, que faz o navegador oferecer "senha forte sugerida" a cada abertura). Com isso o Edge/Chrome oferecem salvar e preencher a senha: só aceite em aparelho pessoal.
- `APP_SENHA`: portão simples (comparação em tempo constante), **sem limite de tentativas e sem expiração**. Suficiente para uso pessoal; não é autenticação de verdade.
- Sem `usuario_id`: para vários usuários, acrescente `usuario_id` às tabelas e filtre toda consulta.
- Mensagens de erro ao usuário nunca incluem senha ou host.
- **Supabase:** se as tabelas forem criadas pelo app, ligue o bloqueio da API pública (o app conecta direto como dono do banco e **não é afetado**). No SQL Editor:
```sql
ALTER TABLE public.ent_cargas  ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ent_ajustes ENABLE ROW LEVEL SECURITY;
```

## 12. Testes

```powershell
pip install -r requirements-dev.txt
pytest                                    # 47 testes (22 de integração são ignorados sem banco)
$env:TEST_DATABASE_URL = "postgresql://postgres:SENHA@127.0.0.1:5432/entregas_teste"
pytest                                    # 69 testes (use um banco DE TESTE: eles dão TRUNCATE)
```

| Arquivo | Cobre |
|---|---|
| `test_config`, `test_validacao`, `test_analytics`, `test_exportacao` | regras, cálculos, Excel/PDF (abre o xlsx e confere totais; valida o PDF) |
| `test_ui.py` | CSS sem marcador sobrando e com as cores da marca, `config.toml` em sincronia com o tema, logo, cartões, **botão verde, painel Gravando, menu inferior, tela de conclusão (hora e escape de HTML)** |
| `test_readme.py` | **falha se o README não tiver todas as versões de `config.HISTORICO`** (ver seção 16) |
| `test_database_integration.py` | CRUD, centavos exatos, CHECKs do banco, erros amigáveis, sem URL, senha errada, **`carga_recente_igual` (toque duplo)** |
| `test_app_integration.py` | `AppTest` do app inteiro: abertura, ajustes → registro, validação, limite de 3/dia, edição/exclusão, senha, banco fora do ar, **toque duplo não grava duas vezes** |

Ao mudar uma regra, **mude o teste junto** e atualize este README (seção 3 se for premissa).

## 13. Limitações conhecidas

1. **Celular físico não testado** (só emulação em Chromium, seção 9). A primeira abertura real deve ser feita pelo usuário; reportar com captura de tela.
2. **Deploy no Streamlit Cloud + Supabase real não foi exercitado** (testes com PostgreSQL 16 local).
3. A logo oficial **não vem no projeto** (marca registrada): sem `assets/logo.png` o topo mostra só o nome.
4. Uma conexão nova por operação (sem pool); o cache de 120 s reduz o custo.
5. **Só funciona com internet** (Streamlit reexecuta o script no servidor). Sem modo offline.
6. Feriados não mudam o valor sugerido (P3). O limite de 3/dia só é verificado no app.
7. Sem backup automático: use os backups do banco e baixe o fechamento todo mês.
8. O menu inferior e a trava do botão dependem de seletores/atributos internos do Streamlit (ver seção 9); o toque duplo só é 100% coberto pelo banco (a trava de CSS é a primeira camada).
9. O painel "Gravando" mostra animação, mas **não** o tempo decorrido (o cronômetro nativo do Streamlit sai em inglês).

## 14. Como pedir alterações (checklist para outra IA)

1. Leia as seções 3, 6 e 10. Descubra a **camada** certa (regra → `validacao`/`config`; conta → `analytics`; tela → `app`/`ui`; SQL → `database`).
2. Mudança de esquema: `CREATE TABLE IF NOT EXISTS` **não altera tabelas existentes**; escreva `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` em `init_database()` e avise o usuário.
3. Mudança visual: confira em 390 px **e** 1280 px (seção 9) e garanta rolagem lateral = 0.
4. Atualize os testes e rode `pytest` (com e sem `TEST_DATABASE_URL`).
5. **Suba a versão** (seção 16).
6. Nunca peça nem imprima o conteúdo de `secrets.toml`.

## 15. Caminho para "virar aplicativo"

O app é Streamlit (servidor Python): abre no celular como site e pode ser **adicionado à tela inicial**. Para um aplicativo de verdade em campo (sinal ruim, uso com uma mão):
1. Manter `config`, `validacao`, `analytics`, `exportacao` e o **mesmo banco** (independem de Streamlit).
2. Expor essas funções por uma **API** (FastAPI) e criar um front **PWA** (instalável, com cache offline para registrar sem sinal e sincronizar depois).
3. Empacotar o PWA como app (Capacitor ou TWA) se for preciso publicar na loja.

## 16. Política de versão e histórico

**Toda mudança sobe a versão.** Esquema: `1.X.0` = mudança visível ou funcionalidade nova; `1.X.Y` = correção pequena. Passos: (1) acrescente a linha **no topo** de `config.HISTORICO`; (2) copie o mesmo texto para a lista abaixo; (3) `pytest`. O topo de `HISTORICO` define `config.VERSAO`, mostrada no topo do app e em Ajustes → Sobre.

- **1.2.3** (29/12/2026) — Tela de senha: o campo agora é marcado como senha já existente (current-password), então o navegador deixa de sugerir uma 'senha forte nova' a cada abertura e passa a oferecer salvar e preencher a sua senha.
- **1.2.2** (29/12/2026) — Excel e PDF do fechamento agora só são gerados e baixados quando você clica no botão: o app não baixa mais arquivos sozinho ao abrir (isso acionava o Internet Download Manager) e deixa de gastar processamento e dados do celular. Requer Streamlit 1.52 ou mais novo.
- **1.2.1** (29/12/2026) — Corrige o topo cortado na versão publicada: o conteúdo agora começa abaixo da barra do Streamlit, que fica visível na hospedagem (computador e celular).
- **1.2.0** (28/12/2026) — Botão Salvar verde e compacto; painel central 'Gravando... aguarde' durante cada gravação; tela de conclusão com horário e rolagem automática ao topo; menu fixo na parte de baixo no celular; proteção contra gravação em dobro no toque duplo; guia de publicação no Streamlit Cloud no README.
- **1.1.0** (27/12/2026) — Reformulado para o Mercado Livre: cores e topo com logo (arquivo `assets/logo.png`), layout reescrito para celular (lista em cartões, abas enxutas, alvos de toque grandes), histórico de versões dentro do app. Banco inalterado.
- **1.0.0** (20/12/2026) — Primeira versão (Shopee): registro, consulta, edição e exclusão de carregamentos, dashboard, fechamento mensal em Excel e PDF, ajustes de valor, senha opcional.

"""
=============================================================================
CAMADA DE PERSISTÊNCIA (PostgreSQL / Supabase) - ENTREGAS MERCADO LIVRE
=============================================================================
Toda a comunicação com o banco acontece aqui. Nenhuma lógica de interface.

Contratos (leia antes de alterar):
- Funções públicas NUNCA levantam exceção: em falha devolvem None / False / [] / {}.
- Quando algo falha, `ultimo_erro()` devolve UMA mensagem amigável em português
  (sem senha, sem host) que a interface mostra ao usuário.
- O detalhe técnico vai para o log (módulo logging).
- A conexão vem de st.secrets["DATABASE_URL"] (Secrets na nuvem ou
  .streamlit/secrets.toml no computador). Se faltar, o app não cai.
- O banco NUNCA usa CURRENT_DATE: a data de "hoje" vem de config.hoje() (fuso de Brasília).

Tabelas (prefixo ent_ para conviver com outros projetos no mesmo Supabase):
- ent_cargas  : um registro por CARREGAMENTO (cada carregamento paga uma diária)
- ent_ajustes : pares chave/valor (valor sugerido da diária em semana e fim de semana)
=============================================================================
"""

import logging
import threading
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from typing import Any, Optional

import psycopg2
import psycopg2.errors
import streamlit as st
from psycopg2.extras import RealDictCursor

import config as cfg

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# Cada execução do Streamlit roda numa thread própria: a "última falha" é por thread.
_estado = threading.local()


class ConfiguracaoAusente(Exception):
    """DATABASE_URL não está configurada nos Secrets."""


def _ler_url() -> Optional[str]:
    """Lê DATABASE_URL dos Secrets sem derrubar o app se estiver ausente.
    (Os testes substituem esta função para apontar para um banco local.)"""
    try:
        return st.secrets["DATABASE_URL"]
    except Exception:
        return None


# =============================================================================
# TRATAMENTO DE ERROS
# =============================================================================
def _traduzir_erro(e: Exception) -> str:
    """Converte uma exceção técnica em mensagem amigável (sem dados sensíveis)."""
    texto = str(e).lower()
    if isinstance(e, ConfiguracaoAusente):
        return ("A variável DATABASE_URL não está configurada. Adicione-a em Secrets "
                "(Streamlit Cloud) ou em .streamlit/secrets.toml (uso local).")
    if isinstance(e, psycopg2.OperationalError):
        if "authentication failed" in texto:
            return "O banco recusou o usuário ou a senha. Confira a senha no DATABASE_URL."
        if ("could not translate host name" in texto or "name or service not known" in texto
                or "temporary failure in name resolution" in texto):
            return ("O endereço do banco não foi encontrado. Confira o DATABASE_URL e use a "
                    "string do Session pooler do Supabase.")
        if ("timeout" in texto or "timed out" in texto or "refused" in texto
                or "could not connect" in texto or "server closed the connection" in texto):
            return ("Sem conexão com o banco. O projeto do Supabase pode estar pausado "
                    "(acontece no plano gratuito após alguns dias sem uso) ou a internet está instável.")
        if "ssl" in texto:
            return "Falha na conexão segura (SSL) com o banco. Tente novamente em instantes."
        return "Não foi possível conectar ao banco de dados. Tente novamente em instantes."
    if isinstance(e, psycopg2.errors.UndefinedTable):
        return "As tabelas do sistema ainda não existem no banco. Recarregue a página para criá-las."
    if isinstance(e, (psycopg2.DataError, psycopg2.IntegrityError)):
        return "O banco recusou os dados informados (algum valor está fora do permitido). Revise e tente de novo."
    return "Erro inesperado no banco de dados. Os detalhes técnicos foram gravados no log."


def _falha(e: Exception, contexto: str) -> None:
    """Registra o erro técnico no log e guarda a versão amigável."""
    logger.error("%s: %s", contexto, e)
    _estado.erro = _traduzir_erro(e)


def ultimo_erro() -> Optional[str]:
    """Mensagem amigável da última falha desta execução (e a limpa). None se não houve."""
    erro = getattr(_estado, "erro", None)
    _estado.erro = None
    return erro


# =============================================================================
# INFRAESTRUTURA
# =============================================================================
@contextmanager
def _conexao():
    """Abre conexão (timeout de 10 s), faz commit/rollback e SEMPRE fecha."""
    _estado.erro = None
    url = _ler_url()
    if not url:
        raise ConfiguracaoAusente()
    conn = psycopg2.connect(url, cursor_factory=RealDictCursor, connect_timeout=10)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _consultar(sql: str, params: tuple | list = ()) -> list[dict]:
    """SELECT genérico. Retorna lista de dicts ([] em caso de erro)."""
    try:
        with _conexao() as conn, conn.cursor() as cur:
            cur.execute(sql, params)
            return [dict(r) for r in cur.fetchall()]
    except Exception as e:
        _falha(e, "Erro em consulta")
        return []


def _executar(sql: str, params: tuple | list = ()) -> int:
    """INSERT/UPDATE/DELETE genérico. Retorna linhas afetadas (-1 em erro)."""
    try:
        with _conexao() as conn, conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.rowcount
    except Exception as e:
        _falha(e, "Erro em comando")
        return -1


def _dinheiro(valor: Any) -> Decimal:
    """Converte para Decimal com 2 casas. Dinheiro NUNCA fica em float no banco."""
    return Decimal(str(valor)).quantize(Decimal("0.01"))


def _derivados(d: date) -> dict[str, str]:
    """Campos calculados a partir da data: dia da semana por extenso e mês 'AAAA-MM'."""
    return {"dia_semana": cfg.nome_dia(d), "mes": cfg.chave_mes(d)}


# =============================================================================
# CRIAÇÃO DAS TABELAS
# =============================================================================
def init_database() -> bool:
    """Cria tabelas e índices se não existirem. Idempotente. True se deu certo."""
    turnos_sql = ", ".join(f"'{t}'" for t in cfg.TURNOS)
    try:
        with _conexao() as conn, conn.cursor() as cur:
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS ent_cargas (
                    id           SERIAL PRIMARY KEY,
                    data         DATE          NOT NULL,
                    dia_semana   TEXT          NOT NULL,
                    mes          TEXT          NOT NULL,
                    turno        TEXT          NOT NULL CHECK (turno IN ({turnos_sql})),
                    volumes      INTEGER       NOT NULL CHECK (volumes BETWEEN 0 AND {cfg.MAX_VOLUMES}),
                    valor_diaria NUMERIC(10,2) NOT NULL CHECK (valor_diaria >= 0),
                    devolucoes   INTEGER       NOT NULL DEFAULT 0 CHECK (devolucoes >= 0),
                    descontos    NUMERIC(10,2) NOT NULL DEFAULT 0 CHECK (descontos >= 0),
                    observacoes  TEXT,
                    criado_em    TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    CHECK (devolucoes <= volumes)
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS ent_ajustes (
                    chave         TEXT PRIMARY KEY,
                    valor         TEXT NOT NULL,
                    atualizado_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)
            cur.execute("CREATE INDEX IF NOT EXISTS idx_ent_cargas_data ON ent_cargas(data)")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_ent_cargas_mes ON ent_cargas(mes)")
        logger.info("Banco inicializado com sucesso.")
        return True
    except Exception as e:
        _falha(e, "Erro ao inicializar banco")
        return False


# =============================================================================
# CARREGAMENTOS: INSERT / SELECT / UPDATE / DELETE
# =============================================================================
def inserir_carga(
    data: date,
    turno: str,
    volumes: int,
    valor_diaria: float,
    devolucoes: int = 0,
    descontos: float = 0.0,
    observacoes: str = "",
) -> Optional[int]:
    """Insere um carregamento. `dia_semana` e `mes` são calculados a partir da data.
    Retorna o id novo, ou None em caso de erro (veja `ultimo_erro()`)."""
    der = _derivados(data)
    try:
        with _conexao() as conn, conn.cursor() as cur:
            cur.execute(
                """INSERT INTO ent_cargas
                   (data, dia_semana, mes, turno, volumes, valor_diaria, devolucoes, descontos, observacoes)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id""",
                (data, der["dia_semana"], der["mes"], turno, int(volumes), _dinheiro(valor_diaria),
                 int(devolucoes), _dinheiro(descontos), (observacoes or "").strip()),
            )
            novo_id = cur.fetchone()["id"]
        logger.info("Carregamento inserido com id=%s", novo_id)
        return novo_id
    except Exception as e:
        _falha(e, "Erro ao inserir carregamento")
        return None


def carga_recente_igual(
    data: date,
    turno: str,
    volumes: int,
    valor_diaria: float,
    devolucoes: int = 0,
    descontos: float = 0.0,
    observacoes: str = "",
    segundos: int = 20,
) -> Optional[bool]:
    """True se JÁ existe um carregamento idêntico gravado nos últimos `segundos` segundos.

    Protege contra TOQUE DUPLO no botão Salvar: com o banco lento, o segundo toque interrompe a
    primeira execução depois que ela já gravou e a segunda execução gravaria de novo. Antes de
    inserir, o app pergunta aqui; se já existe, trata como salvo e NÃO insere outra vez.
    Retorna None se a consulta falhar (veja `ultimo_erro()`).
    """
    linhas = _consultar(
        """SELECT COUNT(*) AS n FROM ent_cargas
           WHERE data = %s AND turno = %s AND volumes = %s AND valor_diaria = %s
             AND devolucoes = %s AND descontos = %s AND COALESCE(observacoes, '') = %s
             AND criado_em > CURRENT_TIMESTAMP - make_interval(secs => %s)""",
        (data, turno, int(volumes), _dinheiro(valor_diaria), int(devolucoes), _dinheiro(descontos),
         (observacoes or "").strip(), int(segundos)),
    )
    return (int(linhas[0]["n"]) > 0) if linhas else None


def listar_cargas(filtros: Optional[dict[str, Any]] = None) -> list[dict]:
    """Lista carregamentos. Filtros opcionais: data_inicio, data_fim, turno, mes, limite (padrão 5000).
    Ordenado por data e id (mais antigo primeiro: a ordem natural dos cálculos)."""
    filtros = filtros or {}
    sql = "SELECT * FROM ent_cargas WHERE 1=1"
    params: list[Any] = []
    for chave, condicao in [("data_inicio", "data >= %s"), ("data_fim", "data <= %s"),
                            ("turno", "turno = %s"), ("mes", "mes = %s")]:
        if filtros.get(chave):
            sql += f" AND {condicao}"
            params.append(filtros[chave])
    sql += " ORDER BY data ASC, id ASC LIMIT %s"
    params.append(int(filtros.get("limite", 5000)))
    return _consultar(sql, params)


def obter_carga(id_: int) -> Optional[dict]:
    """Retorna um carregamento pelo ID, ou None."""
    linhas = _consultar("SELECT * FROM ent_cargas WHERE id = %s", (id_,))
    return linhas[0] if linhas else None


def contar_cargas_no_dia(data: date, excluir_id: Optional[int] = None) -> Optional[int]:
    """Quantos carregamentos já existem na data (opcionalmente ignorando um id, para edição).
    Retorna None se a consulta falhar (veja `ultimo_erro()`)."""
    sql = "SELECT COUNT(*) AS n FROM ent_cargas WHERE data = %s"
    params: list[Any] = [data]
    if excluir_id is not None:
        sql += " AND id <> %s"
        params.append(excluir_id)
    linhas = _consultar(sql, params)
    return int(linhas[0]["n"]) if linhas else None


def atualizar_carga(id_: int, dados: dict[str, Any]) -> bool:
    """Atualiza qualquer subconjunto dos campos editáveis. Se a data mudar,
    `dia_semana` e `mes` são recalculados. True se alguma linha foi alterada."""
    permitidos = {"data", "turno", "volumes", "valor_diaria", "devolucoes", "descontos", "observacoes"}
    campos = {k: v for k, v in dados.items() if k in permitidos}
    if not campos:
        return False
    for k in ("valor_diaria", "descontos"):
        if k in campos:
            campos[k] = _dinheiro(campos[k])
    if "data" in campos:
        campos.update(_derivados(campos["data"]))
    set_clause = ", ".join(f"{k} = %s" for k in campos)
    n = _executar(f"UPDATE ent_cargas SET {set_clause} WHERE id = %s", list(campos.values()) + [id_])
    return n > 0


def deletar_carga(id_: int) -> bool:
    """Remove o carregamento. False se não existir ou se houver erro."""
    return _executar("DELETE FROM ent_cargas WHERE id = %s", (id_,)) > 0


# =============================================================================
# AJUSTES (valor sugerido da diária)
# =============================================================================
def listar_ajustes() -> dict[str, str]:
    """Todos os ajustes gravados, como {chave: valor_texto}. {} se não houver (ou em erro)."""
    return {r["chave"]: r["valor"] for r in _consultar("SELECT chave, valor FROM ent_ajustes")}


def gravar_ajuste(chave: str, valor: str) -> bool:
    """Grava (ou atualiza) um ajuste. True se deu certo."""
    return _executar(
        """INSERT INTO ent_ajustes (chave, valor) VALUES (%s, %s)
           ON CONFLICT (chave) DO UPDATE SET valor = EXCLUDED.valor, atualizado_em = CURRENT_TIMESTAMP""",
        (chave, str(valor)),
    ) > 0


if __name__ == "__main__":
    # Uso: python database.py  (cria as tabelas; precisa de DATABASE_URL em .streamlit/secrets.toml)
    ok = init_database()
    print("Banco inicializado." if ok else f"Falha: {ultimo_erro()}")

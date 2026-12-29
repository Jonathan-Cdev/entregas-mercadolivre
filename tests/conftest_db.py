"""Ajuda compartilhada pelos testes de integração (precisam de um PostgreSQL de teste)."""
import os

import pytest

import database as db

URL = os.environ.get("TEST_DATABASE_URL")
precisa_banco = pytest.mark.skipif(not URL, reason="defina TEST_DATABASE_URL para rodar os testes de integração")


@pytest.fixture
def banco(monkeypatch):
    """Aponta o database.py para o banco de teste e deixa as tabelas limpas."""
    monkeypatch.setattr(db, "_ler_url", lambda: URL)
    assert db.init_database(), db.ultimo_erro()
    db._executar("TRUNCATE ent_cargas RESTART IDENTITY")
    db._executar("TRUNCATE ent_ajustes")
    yield db

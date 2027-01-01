from app.database import database


def test_sqlite_engine_uses_sqlite_connection_options(monkeypatch):
    captured = {}
    expected_engine = object()

    def fake_create_engine(url, **kwargs):
        captured["url"] = url
        captured.update(kwargs)
        return expected_engine

    monkeypatch.setattr(
        database,
        "create_engine",
        fake_create_engine,
    )

    result = database.create_database_engine(
        "sqlite:///test.db"
    )

    assert result is expected_engine
    assert captured["connect_args"] == {
        "check_same_thread": False,
    }


def test_postgresql_engine_does_not_use_sqlite_options(monkeypatch):
    captured = {}
    expected_engine = object()

    def fake_create_engine(url, **kwargs):
        captured["url"] = url
        captured.update(kwargs)
        return expected_engine

    monkeypatch.setattr(
        database,
        "create_engine",
        fake_create_engine,
    )

    result = database.create_database_engine(
        "postgresql://user:password@localhost/emailshield"
    )

    assert result is expected_engine
    assert captured["connect_args"] == {}

"""The application's own log lines must actually be emitted.

Nothing configured logging, so the root logger kept Python's default level of
WARNING with no handler. Uvicorn configures its own loggers, so access lines
showed up in production while the application itself was silent — a WhatsApp
order alert could be accepted by Meta and reported undelivered without either
fact appearing anywhere. We found that out by reading an *absence* of log lines.

These tests pin the floor: INFO from our loggers reaches a handler, and the
level stays configurable so it can be turned down without a code change.
"""

from __future__ import annotations

import logging

from app.core.config import settings
from app.main import configure_logging


def _restore() -> None:
    """Put logging back as the test session found it."""
    configure_logging()


def test_info_from_an_app_logger_is_emitted(capsys):
    # Asserted against the real stream rather than caplog: basicConfig(force=True)
    # replaces every root handler, pytest's capture handler included, so caplog
    # would see nothing even though the line was written. What matters here is
    # that it reaches stderr, which is what `docker logs` shows.
    configure_logging()
    logging.getLogger("app.services.order_notification_service").info("alert accepted")
    assert "alert accepted" in capsys.readouterr().err


def test_the_root_logger_is_not_left_at_its_default_warning():
    configure_logging()
    # The bug in one line: without configuration this is WARNING (30), so
    # logger.info() goes nowhere.
    assert logging.getLogger().level <= logging.INFO
    assert logging.getLogger().handlers, "no handler means nothing is written anywhere"


def test_the_level_is_configurable(monkeypatch):
    monkeypatch.setattr(settings, "log_level", "WARNING")
    try:
        configure_logging()
        assert logging.getLogger().level == logging.WARNING
    finally:
        monkeypatch.undo()
        _restore()


def test_an_unrecognised_level_falls_back_to_info_rather_than_crashing(monkeypatch):
    # A typo in an env var must not stop the container booting.
    monkeypatch.setattr(settings, "log_level", "verbose-please")
    try:
        configure_logging()
        assert logging.getLogger().level == logging.INFO
    finally:
        monkeypatch.undo()
        _restore()


def test_library_chatter_is_kept_out_of_info(monkeypatch):
    monkeypatch.setattr(settings, "log_level", "INFO")
    try:
        configure_logging()
        # httpx logs every outbound request at INFO, including the WhatsApp and
        # gateway calls - useful at DEBUG, noise in a production log.
        assert logging.getLogger("httpx").level >= logging.WARNING
    finally:
        monkeypatch.undo()
        _restore()

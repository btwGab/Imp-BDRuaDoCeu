"""Criação da aplicação web Flask do sistema Rua do Céu."""

from __future__ import annotations

import datetime
import decimal
from typing import Any

from flask import Flask
from flask.json.provider import DefaultJSONProvider

from web.routes import bp


class CustomJSONProvider(DefaultJSONProvider):
    """Serializa date, datetime, time, Decimal e bytes de forma limpa para o frontend."""

    def default(self, obj: Any) -> Any:
        if isinstance(obj, datetime.datetime):
            return obj.strftime("%Y-%m-%dT%H:%M")
        if isinstance(obj, datetime.date):
            return obj.strftime("%Y-%m-%d")
        if isinstance(obj, datetime.time):
            return obj.strftime("%H:%M")
        if isinstance(obj, decimal.Decimal):
            return float(obj)
        if isinstance(obj, (bytes, bytearray, memoryview)):
            raw = bytes(obj)
            return f"<{len(raw)} bytes>"
        return super().default(obj)


def create_app() -> Flask:
    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
    )
    app.json = CustomJSONProvider(app)
    app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024  # 25 MB para anexos BYTEA

    app.register_blueprint(bp)
    return app

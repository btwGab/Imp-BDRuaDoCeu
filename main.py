"""Ponto de entrada web do sistema Rua do Céu (Flask + psycopg2 + PostgreSQL Aiven)."""

from __future__ import annotations

import os
import threading
import webbrowser

from web import create_app


def main() -> None:
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "5000"))
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    auto_open = os.environ.get("OPEN_BROWSER", "1") == "1"

    app = create_app(auto_connect=True)
    url = f"http://{host}:{port}"

    print("=" * 60)
    print(f"  Rua do Céu — Sistema Web (Flask + psycopg2)")
    print(f"  Acesse: {url}")
    print("=" * 60)

    if auto_open and not debug:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()

    app.run(host=host, port=port, debug=debug, threaded=True)


if __name__ == "__main__":
    main()

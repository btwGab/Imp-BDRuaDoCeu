"""Ponto de entrada do sistema Rua do Céu (PyQt5 + PostgreSQL Aiven)."""

from __future__ import annotations

import sys

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication

from ui.app_window import AppWindow


def main() -> int:
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    app.setApplicationName("Rua do Céu")
    app.setOrganizationName("RuaDoCeu")
    app.setStyle("Fusion")

    window = AppWindow()
    window.show()
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())

"""Punto de entrada principal de SMC-Operaciones (Windows, Linux y macOS)."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

from src.core.database import DatabaseManager
from src.core.excel_service import import_operations_from_excel
from src.ui.app import SMCOperacionesApp


def resolve_bundle_dir() -> Path:
    """Resuelve el directorio donde viven los recursos empaquetados."""
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        # En macOS (.app/Contents/MacOS/SMC_Operaciones), los recursos están en Contents/Resources
        if sys.platform == "darwin" and exe_dir.name == "MacOS":
            resources_dir = exe_dir.parent / "Resources"
            if (resources_dir / "data").exists():
                return resources_dir
        return exe_dir
    return Path(__file__).resolve().parent


def resolve_writable_data_dir(bundle_dir: Path) -> Path:
    """Resuelve el directorio de datos escribible para SQLite y exportaciones.

    En macOS empaquetado (.app), guarda la base de datos y exportados en
    ~/Documents/SMC_Operaciones/data para evitar bloqueos de solo lectura
    cuando la aplicación se mueve a /Applications o se abre con App Translocation.
    """
    if getattr(sys, "frozen", False) and sys.platform == "darwin":
        data_dir = Path.home() / "Documents" / "SMC_Operaciones" / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        bundled_data = bundle_dir / "data"
        if bundled_data.exists():
            for xlsx in bundled_data.glob("*.xlsx"):
                target = data_dir / xlsx.name
                if not target.exists():
                    shutil.copy2(xlsx, target)
        return data_dir

    data_dir = bundle_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def bootstrap_application() -> SMCOperacionesApp:
    """Inicializa la base de datos SQLite, precarga la planilla base si está vacía y crea la UI."""
    bundle_dir = resolve_bundle_dir()
    data_dir = resolve_writable_data_dir(bundle_dir)

    db_path = data_dir / "smc_operaciones.db"
    db = DatabaseManager(db_path)
    db.init_db()

    base_excel = data_dir / "Control de Operaciones Iquique.xlsx"
    if not db.list_operaciones() and base_excel.exists():
        operaciones = import_operations_from_excel(base_excel)
        db.bulk_insert_operaciones(operaciones)

    return SMCOperacionesApp(db_manager=db, data_dir=data_dir)


if __name__ == "__main__":
    app = bootstrap_application()
    app.mainloop()

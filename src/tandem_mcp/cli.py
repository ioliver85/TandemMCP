import argparse
import json
import sqlite3
import sys
from pathlib import Path

from .dates import Invalid
from .source_csv import import_csv


def main():
    parser = argparse.ArgumentParser(prog="tandem-mcp")
    modes = parser.add_subparsers(dest="command", required=True)
    load = modes.add_parser("import-csv", help="Importar un lote de CSV locales")
    load.add_argument("paths", type=Path, nargs="+")
    watch = modes.add_parser("watch", help="Importar CSV y ZIP de una carpeta local")
    watch.add_argument(
        "folder",
        nargs="?",
        type=Path,
        help="Carpeta dedicada (por defecto Downloads/TandemMCP)",
    )
    watch.add_argument(
        "--interval", type=int, default=5, help="Segundos entre consultas (5)"
    )
    watch.add_argument(
        "--settle",
        type=int,
        default=10,
        help="Segundos de estabilidad antes de importar (10)",
    )
    watch.add_argument(
        "--once",
        action="store_true",
        help="Esperar estabilidad, procesar una vez y salir",
    )
    watch.add_argument(
        "--log",
        action="store_true",
        help="Guardar resúmenes en watch.log junto a SQLite",
    )
    for mode in (load, watch):
        mode.add_argument("--tz", help="Zona IANA para fechas sin desfase")
        mode.add_argument("--series", help="Serie de bomba seleccionada")
    serve = modes.add_parser("serve", help="Consultas MCP por stdio")
    for mode in (load, watch, serve):
        mode.add_argument(
            "--db",
            type=Path,
            default=(
                Path.home() / "AppData" / "Local"
                if sys.platform == "win32"
                else Path.home()
            )
            / "TandemMCP"
            / "history.sqlite3",
        )
    args = parser.parse_args()
    if args.command == "serve":
        from .server import build

        build(args.db).run(transport="stdio")
        return
    try:
        if args.command == "watch":
            from .watch import run

            return run(args)
        print(json.dumps(import_csv(args.paths, args.db, args.tz, args.series)))
    except KeyboardInterrupt:
        return 0
    except Invalid as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except (OSError, sqlite3.Error):
        print("Error de acceso a la carpeta o al almacén local.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

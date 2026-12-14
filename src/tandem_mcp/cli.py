import argparse
import json
import sqlite3
import sys
import sysconfig
from pathlib import Path

from . import __version__
from .dates import Invalid
from .messages import message
from .source_csv import import_csv


class Parser(argparse.ArgumentParser):
    def __init__(self, *, lang="es", **kwargs):
        super().__init__(allow_abbrev=False, add_help=False, **kwargs)
        self.lang = lang

    def error(self, message):
        # argparse normally echoes paths, serial numbers and other input values.
        self.exit(
            2,
            "Invalid arguments. See --help.\n"
            if self.lang == "en"
            else "Argumentos incorrectos. Consulte --help.\n",
        )

    def format_help(self):
        text = super().format_help()
        if self.lang == "es":
            return (
                text.replace("usage:", "uso:")
                .replace("options:", "opciones:")
                .replace("positional arguments:", "argumentos:")
            )
        return text


def parse_args():
    early = Parser()
    early.add_argument("--lang", choices=["en", "es"], default="es")
    lang = early.parse_known_args()[0].lang

    def tr(es, en):
        return en if lang == "en" else es

    parser = Parser(prog="tandem-mcp", lang=lang)
    parser.add_argument(
        "--version",
        action="version",
        version=f"TandemMCP {__version__}",
        help=tr("Mostrar versión", "Show version"),
    )
    modes = parser.add_subparsers(
        dest="command", required=True, title=tr("comandos", "commands")
    )

    def command(name, es, en):
        return modes.add_parser(name, lang=lang, help=tr(es, en))

    load = command(
        "import-csv",
        "Importar un lote de CSV locales",
        "Import a batch of local CSV files",
    )
    load.add_argument("paths", type=Path, nargs="+", metavar="CSV")
    load.add_argument(
        "--confirm-capillary",
        action="store_true",
        help=tr("Confirmar Glucosa.csv como capilar", "Confirm BG.csv as capillary"),
    )
    context = command(
        "import-context",
        "Importar diario y ajustes locales",
        "Import local diary and settings",
    )
    context.add_argument("path", type=Path, metavar="CSV")
    context.add_argument("--tz", help=tr("Zona IANA", "IANA zone"))
    report = command(
        "report",
        "Crear informe HTML local imprimible",
        "Create printable local HTML report",
    )
    report.add_argument("output", type=Path, metavar="HTML")
    for arg in ("--start", "--end"):
        report.add_argument(
            arg, required=True, help=tr("ISO con desfase", "ISO with offset")
        )
    report.add_argument("--tz", default="Europe/Madrid")
    report.add_argument("--low", type=float, default=70)
    report.add_argument("--high", type=float, default=180)
    watch = command(
        "watch",
        "Importar CSV, ZIP y PDF de una carpeta local",
        "Watch a local folder for CSV, ZIP and PDF files",
    )
    watch.add_argument(
        "folder",
        nargs="?",
        type=Path,
        metavar=tr("CARPETA", "FOLDER"),
        help=tr("Carpeta dedicada", "Dedicated folder") + " (~/Downloads/TandemMCP)",
    )
    watch.add_argument(
        "--interval",
        type=int,
        default=5,
        help=tr("Segundos entre consultas (5)", "Polling interval in seconds (5)"),
    )
    watch.add_argument(
        "--settle",
        type=int,
        default=10,
        help=tr(
            "Segundos de estabilidad antes de importar (10)",
            "Seconds without changes before import (10)",
        ),
    )
    watch.add_argument(
        "--once",
        action="store_true",
        help=tr(
            "Esperar estabilidad, procesar una vez y salir",
            "Wait for stable files, scan once and exit",
        ),
    )
    watch.add_argument(
        "--log",
        action="store_true",
        help=tr(
            "Guardar resúmenes en watch.log junto a SQLite",
            "Save summaries to watch.log beside SQLite",
        ),
    )
    watch.add_argument(
        "--isolate-hourly",
        action="store_true",
        help=tr(
            "Conservar el agregado basal horario previo y aislar discrepancias sin sumarlas.",
            "Keep existing hourly basal totals and record conflicts separately.",
        ),
    )
    for mode in (load, watch):
        mode.add_argument(
            "--tz",
            help=tr(
                "Zona IANA para fechas sin desfase",
                "IANA zone for timestamps without offsets",
            ),
        )
        mode.add_argument(
            "--series",
            help=tr("Serie de bomba seleccionada", "Selected pump serial number"),
        )
    serve = command("serve", "Servidor MCP por stdio", "Serve MCP over stdio")
    config = command(
        "config",
        "Mostrar la configuración local del cliente MCP",
        "Print local MCP client configuration",
    )
    for mode in (serve, config):
        mode.add_argument(
            "--allow-diary-writes",
            action="store_true",
            help=tr(
                "Habilitar cambios solo en el diario local",
                "Allow writes to the local diary only",
            ),
        )
    for mode in (parser, load, watch, serve, config, context, report):
        mode.add_argument(
            "-h",
            "--help",
            action="help",
            help=tr("Mostrar esta ayuda", "Show this help"),
        )
        mode.add_argument(
            "--lang",
            choices=("en", "es"),
            default=lang,
            help=tr("Idioma de la interfaz", "Interface language"),
        )
        if mode is not parser:
            mode.add_argument(
                "--db", type=Path, help=tr("Ruta de SQLite", "SQLite path")
            )
    return parser.parse_args()


def client_config(args):
    executable = "tandem-mcp.exe" if sys.platform == "win32" else "tandem-mcp"
    command = Path(sysconfig.get_path("scripts")) / executable
    argv = ["serve", "--lang", args.lang]
    if args.allow_diary_writes:
        argv.append("--allow-diary-writes")
    if not command.is_file():
        command = Path(sys.executable)
        argv = ["-m", "tandem_mcp.cli", *argv]
    if args.db is not None:
        argv.extend(["--db", str(args.db.absolute())])
    return {"mcpServers": {"tandem": {"command": str(command), "args": argv}}}


def main():
    args = parse_args()
    if args.command == "config":
        print(json.dumps(client_config(args), indent=2))
        return 0
    if args.db is None:
        base = Path.home()
        if sys.platform == "win32":
            base = base / "AppData" / "Local"
        args.db = base / "TandemMCP" / "history.sqlite3"
    if args.command == "serve":
        from .server import build

        build(args.db, args.lang, allow_diary_writes=args.allow_diary_writes).run(
            transport="stdio"
        )
        return
    try:
        if args.command == "report":
            from . import analysis, store
            from .report import render

            if args.output.suffix.lower() != ".html":
                raise Invalid("Se requiere un archivo HTML nuevo.")
            with store.reader(args.db) as db:
                data = analysis.run(
                    db,
                    "prepare_clinical_review",
                    args.start,
                    args.end,
                    {"tz": args.tz, "low": args.low, "high": args.high},
                    args.lang,
                )
            content = render(data, args.lang)
            try:
                with args.output.open("x", encoding="utf-8") as stream:
                    stream.write(content)
            except FileExistsError:
                raise Invalid("Se requiere un archivo HTML nuevo.") from None
            return 0
        if args.command == "watch":
            from .watch import run

            return run(args)
        if args.command == "import-context":
            from .context import import_context

            print(json.dumps(import_context(args.path, args.db, args.tz)))
            return 0
        print(
            json.dumps(
                import_csv(
                    args.paths,
                    args.db,
                    args.tz,
                    args.series,
                    confirm_capillary=args.confirm_capillary,
                )
            )
        )
    except KeyboardInterrupt:
        return 0
    except Invalid as exc:
        print(message(str(exc), args.lang), file=sys.stderr)
        return 2
    except (OSError, sqlite3.Error):
        print(
            message("Error de acceso a la carpeta o al almacén local.", args.lang),
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    sys.exit(main())

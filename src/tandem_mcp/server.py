import sqlite3
from contextlib import contextmanager
from typing import Any

from mcp import types as protocol
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import StrictInt, ValidationError

from . import __version__, analysis, store
from .dates import Invalid
from .messages import message

READ_ONLY = protocol.ToolAnnotations(
    readOnlyHint=True, destructiveHint=False, openWorldHint=False, idempotentHint=True
)


@contextmanager
def query(path, lang):
    try:
        with store.reader(path) as db:
            yield db
    except Invalid as exc:
        raise ToolError(message(str(exc), lang)) from None
    except (OSError, sqlite3.Error, ValueError, TypeError):
        raise ToolError(message("No se pudo consultar la base local.", lang)) from None


class HistoricalServer(MCPServer):
    lang: str = "es"
    diary_fields: dict[str, set[str]] | None = None

    async def call_tool(self, name, arguments, context=None):
        # Reject unknown write arguments before the SDK can silently discard them.
        if self.diary_fields and name in self.diary_fields:
            args = arguments or {}
            if not self.diary_fields[name].issuperset(args) or (
                args.get("open_ended") is not None
                and type(args["open_ended"]) is not bool
            ):
                raise ToolError(message("Argumentos de consulta inválidos.", self.lang))
        # The SDK normally echoes input values in argument validation errors.
        try:
            return await super().call_tool(name, arguments, context)
        except ToolError as exc:
            if isinstance(exc.__cause__, ValidationError):
                raise ToolError(
                    message("Argumentos de consulta inválidos.", self.lang)
                ) from None
            raise


def build(path, lang="es", *, allow_diary_writes=False):
    def tr(es, en):
        return en if lang == "en" else es

    instructions = tr(
        "Historial importado y diario local. Resultados UTC. Sin recomendaciones ni control de bomba. Los huecos no implican ausencia de tratamiento.",
        "Imported history and local diary. UTC results. No dosing advice or pump control. Gaps do not establish absence of treatment.",
    )
    diary = None
    if allow_diary_writes:
        from .diary_mcp import DiaryTools

        diary = DiaryTools(path, lang)
        instructions += tr(
            " Modifica solo el diario y solo a petición del usuario. Usa get_diary para identificar la entrada. Pide confirmación tras la vista previa de borrado.",
            " Change the diary only at user request. Identify entries with get_diary. Ask for confirmation after the deletion preview.",
        )
    server = HistoricalServer(
        "TandemMCP",
        log_level="CRITICAL",
        version=__version__,
        instructions=instructions,
    )
    server.lang = lang

    @server.tool(
        annotations=READ_ONLY,
        description=tr(
            "MCG en [start,end), ISO con desfase, hasta 30 días. Límite 1–1000. Repetir argumentos con next_cursor.",
            "CGM readings in [start,end), ISO timestamps with offsets, up to 30 days. Limit 1–1000. Repeat arguments with next_cursor.",
        ),
    )
    def get_glucose_history(
        start: str, end: str, limit: StrictInt = 250, cursor: str | None = None
    ) -> dict[str, Any]:
        with query(path, lang) as db:
            return store.page(db, start, end, limit, cursor)

    @server.tool(
        annotations=READ_ONLY,
        description=tr(
            "Cronología en [start,end), ISO con desfase, hasta 30 días. Tipos glucose, basal, bolus, carbs por defecto. Opcionales diary, capillary, settings, bolus_settings, site_change, pump_config, pdf_summary, alert, sleep, exercise, suspension, profile_change, manual_stop y maintenance. Gráficas estimadas. Límite 1–1000. Reutiliza next_cursor con iguales argumentos. No sumar agregados y dosis. Carbs usa el hito del bolo.",
            "Timeline in [start,end), ISO timestamps with offsets, up to 30 days. Defaults to glucose, basal, bolus and carbs. Optional diary, capillary, settings, bolus_settings, site_change, pump_config, pdf_summary, alert, sleep, exercise, suspension, profile_change, manual_stop and maintenance. Chart times are estimates. Limit 1–1000. Repeat arguments with next_cursor. Never add aggregates to individual doses. Carb times are bolus timestamps.",
        ),
    )
    def get_therapy_timeline(
        start: str,
        end: str,
        types: list[str] | None = None,
        limit: StrictInt = 250,
        cursor: str | None = None,
    ) -> dict[str, Any]:
        with query(path, lang) as db:
            return store.page(
                db,
                start,
                end,
                limit,
                cursor,
                list(store.DEFAULT_TYPES) if types is None else types,
            )

    @server.tool(
        annotations=READ_ONLY,
        description=tr(
            "Última lectura MCG almacenada y hora de la última importación. Datos históricos.",
            "Latest stored CGM reading and last import time. Historical data only.",
        ),
    )
    def get_latest_glucose() -> dict[str, Any]:
        with query(path, lang) as db:
            return store.latest(db)

    @server.tool(
        annotations=READ_ONLY,
        description=tr(
            "Disponibilidad por tipo (imported, not_imported, unsupported), recuentos, extremos y última importación. Puede haber huecos.",
            "Availability by type (imported, not_imported, unsupported), counts, date ranges and last import. Gaps are possible.",
        ),
    )
    def get_source_status() -> dict[str, Any]:
        with query(path, lang) as db:
            return store.status(db)

    from .report import UI, render

    @server.resource(UI, mime_type="text/html;profile=mcp-app", meta={"ui": {}})
    def charts() -> str:
        return render(None, lang)

    def register(name, model, es, en):
        ui = (
            {"ui": {"resourceUri": UI}}
            if name
            in (
                "prepare_clinical_review",
                "find_similar_situations",
                "get_episode_context",
                "get_glucose_metrics",
            )
            else None
        )

        @server.tool(
            name=name,
            annotations=READ_ONLY,
            meta=ui,
            description=tr(es, en)
            + tr(
                ". ISO con desfase, hasta 366 días (contexto 24 h). Análisis histórico en mg/dL. Opciones en options.",
                ". ISO with offset, up to 366 days (context 24 h). Historical analysis in mg/dL. Use options for filters.",
            ),
        )
        def analyze(
            start: str, end: str, options: model | None = None
        ) -> dict[str, Any]:
            with query(path, lang) as db:
                result = analysis.run(db, name, start, end, options, lang)
                if diary and name == "get_diary":
                    diary.identify(db, result["entries"])
                return result

    for name, (model, _, es, en) in analysis.TOOLS.items():
        register(name, model, es, en)
    if diary:
        server.diary_fields = diary.register(server, tr)
    return server

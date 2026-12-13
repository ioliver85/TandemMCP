import sqlite3
from contextlib import contextmanager
from typing import Any

from mcp import types as protocol
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import StrictInt, ValidationError

from . import store
from .dates import Invalid

READ_ONLY = protocol.ToolAnnotations(
    readOnlyHint=True, destructiveHint=False, openWorldHint=False, idempotentHint=True
)


@contextmanager
def query(path):
    try:
        with store.reader(path) as db:
            yield db
    except Invalid as exc:
        raise ToolError(str(exc)) from None
    except (OSError, sqlite3.Error, ValueError, TypeError):
        raise ToolError("No se pudo consultar la base local.") from None


class HistoricalServer(MCPServer):
    async def call_tool(self, name, arguments, context=None):
        # The SDK normally echoes input values in argument validation errors.
        try:
            return await super().call_tool(name, arguments, context)
        except ToolError as exc:
            if isinstance(exc.__cause__, ValidationError):
                raise ToolError("Argumentos de consulta inválidos.") from None
            raise


def build(path):
    server = HistoricalServer(
        "TandemMCP",
        log_level="CRITICAL",
        instructions="Solo historial importado. Horas UTC. Sin recomendaciones ni control de bomba. Los huecos no implican ausencia de tratamiento.",
    )

    @server.tool(annotations=READ_ONLY)
    def get_glucose_history(
        start: str, end: str, limit: StrictInt = 250, cursor: str | None = None
    ) -> dict[str, Any]:
        """MCG en [start,end), ISO con desfase, hasta 30 días. Límite 1–1000. Repetir argumentos con next_cursor."""
        with query(path) as db:
            return store.page(db, start, end, limit, cursor)

    @server.tool(annotations=READ_ONLY)
    def get_therapy_timeline(
        start: str,
        end: str,
        types: list[str] | None = None,
        limit: StrictInt = 250,
        cursor: str | None = None,
    ) -> dict[str, Any]:
        """Cronología en [start,end), ISO con desfase, hasta 30 días. Tipos glucose, basal, bolus, carbs por defecto. También suspension, sleep, exercise, alert, site_change. Límite 1–1000. Reutiliza next_cursor con iguales argumentos. No sumar agregados y dosis. Carbs usa el hito del bolo."""
        with query(path) as db:
            return store.page(
                db,
                start,
                end,
                limit,
                cursor,
                list(store.SUPPORTED) if types is None else types,
            )

    @server.tool(annotations=READ_ONLY)
    def get_latest_glucose() -> dict[str, Any]:
        """Última lectura MCG almacenada y hora de la última importación. Datos históricos."""
        with query(path) as db:
            return store.latest(db)

    @server.tool(annotations=READ_ONLY)
    def get_source_status() -> dict[str, Any]:
        """Disponibilidad por tipo (imported, not_imported, unsupported), recuentos, extremos y última importación. Puede haber huecos."""
        with query(path) as db:
            return store.status(db)

    return server

# Contributing to TandemMCP

[Español](#cómo-contribuir) · [Security and privacy](SECURITY.md)

1. Describe the behaviour you expect and give the smallest example that reproduces the problem. Use **synthetic data only**. Never share exports, screenshots, logs or personal databases.
2. For a new layout, invent values that preserve the header, units, delimiters and timestamp format. Add a regression test under [tests](tests). Cover unknown values, repeated imports and conflicting rows. Keep original dose meanings and time intervals intact.
3. Keep imports separate from MCP tools. Only the [opt-in diary tools](specs/006-chat-diary/plan.md) may change annotations. If behaviour changes, update both READMEs and the relevant [Spec Kit documents](specs). The [project principles](.specify/memory/constitution.md) and [MCP contract](specs/001-tandem-glucose-mcp/contracts/mcp-tools.md) are in Spanish.
4. Run the checks below. In your pull request, explain what changed, how you verified it and which formats still need confirmation. Review every staged file for private content.

## Cómo contribuir

1. Describe el resultado esperado y aporta el ejemplo mínimo que reproduce el problema. Usa **solo datos sintéticos**. Evita exportaciones, capturas, registros y bases de datos personales.
2. Para admitir otro formato, inventa valores que conserven la cabecera, las unidades, los separadores y el formato de fecha. Añade una prueba en [tests](tests). Incluye valores desconocidos, reimportaciones y conflictos. Respeta el significado de las dosis y los intervalos originales.
3. Mantén la importación separada del MCP. Solo las [herramientas opcionales del diario](specs/006-chat-diary/plan.md) pueden modificar anotaciones. Si cambia el comportamiento, actualiza ambos README y los [documentos de Spec Kit](specs) correspondientes. Consulta los [principios del proyecto](.specify/memory/constitution.md) y el [contrato MCP](specs/001-tandem-glucose-mcp/contracts/mcp-tools.md).
4. Ejecuta las comprobaciones siguientes. En la solicitud de cambios explica qué has modificado, cómo lo has verificado y qué formatos quedan por confirmar. Revisa cada archivo antes de subirlo para detectar información privada.

## Checks / Comprobaciones

```sh
uv sync --locked
uv run --locked ruff check src tests examples
uv run --locked ruff format --check src tests examples
uv run --locked coverage run -m pytest -q
uv run --locked coverage combine
uv run --locked coverage report
uv run --locked python examples/check_client.py --lang en
uv run --locked python examples/render_demo.py --check
uv audit --locked
uv build
```

CI runs on Windows and Linux with a 90% line coverage threshold. Review Dependabot proposals, lockfile changes and the audit result before merging. Automation does not publish releases.

La integración continua se ejecuta en Windows y Linux y exige un 90 % de cobertura de líneas. Revisa las propuestas de Dependabot, los cambios de uv.lock y la auditoría antes de integrar. La automatización no publica versiones.

# Tareas de la beta privada

## Preparación

- [X] T001 Verificar privacidad, exclusiones de .gitignore y estado de main.

## Fundamentos

- [X] T002 Contrastar specs/003-private-beta/contracts/beta.md con los contratos 001 y 002.

## US1 · Integridad (SC1)

- [X] T003 [P] [US1] Reproducir FR1–FR3 en tests/test_beta.py con datos aislados.
- [X] T004 [US1] Persistir la zona de horas locales en src/tandem_mcp/dates.py y src/tandem_mcp/store.py.
- [X] T005 [US1] Verificar selección, duplicados y EGV en src/tandem_mcp/source_csv.py y src/tandem_mcp/watch.py.

## US2 · Interfaz (SC2)

- [X] T006 [P] [US2] Probar idiomas y privacidad en tests/test_language.py.
- [X] T007 [US2] Localizar src/tandem_mcp/cli.py, server.py y watch.py con un catálogo común (FR5).
- [X] T008 [US2] Facilitar instalación y prueba en Install.cmd y examples/check_client.py (FR4).

## US3 · Distribución (SC3)

- [X] T009 [P] [US3] Crear identidad, ejemplo y guías en README.md, README.es.md y docs/ (FR6).
- [X] T010 [P] [US3] Medir cobertura y revisar dependencias en .github/workflows/ci.yml, .github/dependabot.yml y pyproject.toml (FR7).
- [X] T011 [US3] Verificar versiones, paquetes y notas en CHANGELOG.md y uv.lock (FR8).

## Cierre

- [X] T012 Contrastar las comprobaciones de CONTRIBUTING.md con la copia limpia y preparar el borrador privado (SC3).

## Dependencias y ejecución

T001 → T002 → US1 → US2 → US3 → cierre. Es posible preparar las pruebas T003 y T006 en paralelo, y separar documentación T009 de automatización T010. Entregar primero la integridad del historial y comprobar cada incremento antes de empaquetar.

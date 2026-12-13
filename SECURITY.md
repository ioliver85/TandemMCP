# Security and privacy

[Español](#seguridad-y-privacidad)

- Keep downloads, SQLite databases, logs and backups outside the checkout. Restrict access to your operating system account. The application does not encrypt these files.
- Only import files from a trusted source. Use one pump per database and grant access only to trusted MCP clients. Any connected client may read the entire imported history across multiple requests.
- Enable `--allow-diary-writes` only for trusted clients. This allows editing and deleting diary entries, including imported annotations. The server verifies a single-use preview token. The client must ask for human confirmation. Remove the flag and restart the server to restore read-only mode.
- Check where your AI client sends tool results and how it retains conversations. A local stdio connection does not control what the client shares.
- Report security concerns privately to the repository owner. Use GitHub's private vulnerability reporting option if available. If no private channel is listed, request one without disclosing details. Include the affected version, potential impact and synthetic reproduction steps. Never send real health data or credentials.

## Seguridad y privacidad

- Guarda descargas, bases de datos SQLite, registros y copias fuera del repositorio. Limita el acceso a tu cuenta del sistema operativo. La aplicación no cifra estos archivos.
- Importa solo archivos de confianza. Usa una base por bomba y conecta únicamente clientes MCP de confianza. Con varias solicitudes, cualquier cliente conectado puede leer todo el historial importado.
- Activa `--allow-diary-writes` solo en clientes de confianza. Permite modificar y borrar anotaciones, incluidas las importadas del diario. El servidor comprueba un código de vista previa de un solo uso. El cliente debe pedir confirmación humana. Retira la opción y reinicia el servidor para volver al modo de consulta.
- Comprueba dónde envía tu cliente de IA los resultados y cómo conserva las conversaciones. La conexión local por stdio no controla lo que comparte el cliente.
- Comunica los problemas de seguridad en privado a quien mantiene el repositorio. Usa la opción de GitHub para informar de vulnerabilidades en privado si está disponible. Si falta un canal privado, solicítalo sin revelar detalles. Indica versión, posible impacto y pasos con datos ficticios. Nunca envíes datos de salud reales ni credenciales.

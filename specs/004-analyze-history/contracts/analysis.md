# Contrato aditivo
MCP stdio de solo lectura. start, end en ISO con desfase. options opcional tipado por herramienta, con zona IANA, límites en mg/dL y filtros pertinentes. Fechas de importación y medición separadas. Unidades, denominadores y detalles acotados en resultados estructurados. Sin acceso a rutas desde MCP.
- US1 get_glucose_metrics, compare_periods. Referencia anterior de igual duración por defecto.
- US2 find_glucose_episodes, analyze_overnight, get_episode_context.
- US3 analyze_meals, compare_meals, get_post_bolus_response, analyze_control_iq, get_pump_settings_history, compare_pump_settings, compare_before_after_change.
- US4 get_diary, compare_capillary, analyze_site_changes. CLI import-context y confirmación de fuente de glucemia.
- US5 find_similar_situations, detect_recurring_patterns.
- US6 prepare_clinical_review y CLI report a HTML local imprimible.
Los cuatro contratos de 0.1 permanecen. La cronología por defecto solo incluye los tipos históricos. Datos sin evidencia devuelven colecciones vacías o null. Errores sin entradas privadas.

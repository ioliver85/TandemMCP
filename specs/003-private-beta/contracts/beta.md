# Contrato de la beta

La opción --lang en|es selecciona los textos. Los identificadores, las respuestas JSON y los estados de máquina se mantienen. El idioma por defecto es español. El servidor y la CLI anuncian 0.1.0-beta.1. Python usa 0.1.0b1.

Una base corresponde a una serie y una zona para horas locales sin desfase. La primera importación aceptada que requiera zona fija su clave IANA. Las bases anteriores carecen de zona registrada. Debe conservarse la zona original al actualizar. Un cambio incompatible revierte el lote. Las filas de otras series quedan excluidas y los lotes con estructura inválida se rechazan. El perfil español de MCG admite EGV y rechaza otras etiquetas de sensor sin confirmar. El CSV independiente de glucemia capilar se sigue excluyendo.

# Guía de interpretación del índice de riesgo

Para quien consulta el tablero «Riesgo Robos en León» (rol Mando, Analista o Admin de datos). Complementa las leyendas de cada pantalla; no las sustituye.

## 1. Qué muestra el tablero
- **Índice de riesgo (0–100):** prioridad **relativa** entre colonias para un periodo (día o semana). **No es una probabilidad** ni una medida del delito real: un 80 significa «esta colonia está más arriba en el ranking», no «hay 80 % de que ocurra un robo».
- **Niveles:** Bajo (< 30), Moderado (30–55), Alto (56–70), Muy alto (> 70). Cambian con el ranking del periodo, no con un umbral absoluto de seguridad.
- **Ranking y mapa:** un círculo por colonia (tamaño y color según el índice). El mapa es de puntos: no hay polígonos de colonia validados, así que no se interpreta el área entre círculos.

## 2. Estimado frente a histórico
- **Histórico:** robos *reportados* (denuncias a la Fiscalía) ya ocurridos. Se dibujan con borde continuo.
- **Estimado:** lo que el **modelo activo** calcula para un periodo futuro. Borde punteado. Cada pantalla indica el modelo (nombre y versión), cuándo se entrenó y hasta qué fecha llegan sus datos.
- Si aparece «datos modificados desde el entrenamiento», se corrigieron o cargaron registros después de entrenar: el índice puede estar desactualizado. El sistema **no reentrena solo**; lo decide el responsable de datos.
- Si dice que **no hay modelo activo**, solo se muestra el histórico.

## 3. Qué modelo hay hoy
Los modelos activos son el **baseline** (`BASELINE_PROMEDIO`, media móvil de los últimos días/semanas por colonia): ningún modelo candidato lo superó de forma estable en validación (regla D21), así que se conservó el más simple. En la prueba de 2026 acierta mucho más que el azar (Recall@10 ≈ 0.075 frente a 0.009 en día; ver `docs/ml/reporte_final.md`) pero **sigue siendo modesto**: sirve para ordenar prioridades, no para predecir eventos.

## 4. Límites que hay que tener presentes
1. **Subregistro:** solo hay denuncias. Colonias con menos cultura de denuncia pueden parecer «más seguras».
2. **Sin hora:** el dato trae solo el día; no se estima por turno ni por hora.
3. **Colonia faltante:** cerca del 30 % de los registros históricos no trae colonia utilizable y queda fuera del modelo.
4. **Retroalimentación:** más patrullaje suele generar más reportes; el índice puede reforzarse a sí mismo si se usa sin criterio.
5. **Datos hasta la fecha de corte** del modelo; nada posterior se usa.

## 5. Uso responsable
- Es **apoyo a la decisión**: requiere revisión humana y contexto local. No automatiza rondines ni asignaciones.
- **No** usar para señalar domicilios, personas ni eventos concretos: el sistema no tiene calle ni datos personales y solo agrega por colonia.
- **No** comparar el índice entre periodos como si fuera una medida absoluta de «más o menos delito».
- Contrastar siempre con otra información (inteligencia operativa, denuncias recientes, eventos).

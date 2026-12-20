# Memoria del proyecto

## Estado actual

**ETAPAS 1–5 completadas y verificadas. ETAPA 6 completada.** El repositorio está publicado en [GitHub](https://github.com/Niel-Anth/online-retail-analisis-ciencia-datos), en la rama `main`. GitHub Pages publica desde `/docs` en [la página del proyecto](https://niel-anth.github.io/online-retail-analisis-ciencia-datos/); el dashboard público y sus cuatro gráficos fueron verificados.

## Decisiones confirmadas

- Objetivo: explorar ventas/transacciones, revisar calidad, limpiar con reglas auditables, resumir estadísticamente y visualizar.
- Lenguaje: Python 3.12.10 al verificar ETAPA 1. Al reanudar ETAPA 2 se encontró que `.venv/pyvenv.cfg` apuntaba a un alias de Microsoft Store no disponible; se reconectó al Python 3.12.16 del runtime local. pandas/openpyxl/ipykernel/nbformat/nbclient siguen en las versiones indicadas en `requirements.txt`.
- Paquetes de ETAPA 1: pandas 3.1.2, openpyxl 3.1.5, ipykernel 7.4.0, nbformat 5.11.1, nbclient 0.11.0 (`requirements.txt`).
- Alcance de ETAPA 1: diagnóstico del libro; sin limpieza ni eliminación de filas.
- El Excel de la raíz no se modificó. La copia en `data/raw/Online Retail.xlsx` tiene el mismo SHA-256: `43465a06f2ccf7c8b5bd2892bc7defb52f97487934fe93b16ae4c3936424676d`.
- En ETAPA 2 el duplicado exacto se definió comparando las ocho columnas originales antes de normalizar. Se conservó la primera aparición por orden de origen y se archivaron como excluidas 5.268 copias en 4.879 grupos; no se aplicó otra exclusión.
- Se normalizaron identificadores a texto sin inventar ceros iniciales, se recortaron espacios exteriores de textos y se convirtieron fechas, cantidades y precios sin fallos. No se imputaron valores faltantes.
- Las facturas `C`, devoluciones presuntas, líneas de precio cero y ajustes `A` se mantuvieron en el dataset limpio con etiquetas distintas. Los identificadores especiales y extremos se conservaron.
- Al cierre original de ETAPA 2, se esperó la autorización expresa para ETAPA 3; esa autorización se recibió y el análisis está completado.

## Resultados verificados

| Comprobación | Resultado | Estado |
| --- | --- | --- |
| Libro/hoja | 1 hoja `Online Retail`; 541.909 filas; 8 columnas | Completada |
| Periodo | 2010-12-01 08:26:00 a 2011-12-09 12:50:00; cero faltantes o fechas no interpretables | Completada |
| Faltantes | 135.080 `CustomerID` (24,927%); 1.454 `Description` (0,268%) | Completada |
| Duplicados exactos | 5.268 copias sobrantes, 4.879 grupos y 10.147 filas afectadas; ninguna eliminada | Completada |
| Valores de negocio a revisar | 9.288 facturas con prefijo C; 10.624 cantidades negativas; 2.517 precios no positivos (2.515 cero, 2 negativos) | Completada |
| Cruce cancelación/cantidad | Las 9.288 filas C también tienen cantidad negativa; otras 1.336 cantidades negativas no tienen C | Completada |
| Tipos/extremos | InvoiceNo y StockCode mezclan enteros y cadenas; una celda numérica en Description; Quantity −80.995 a 80.995; UnitPrice −11.062,06 a 38.970 | Completada |
| Comparación inicial | 15 comprobaciones de filas, columnas, faltantes, duplicados, banderas, bordes y fechas coinciden | Completada |
| Conteos distintos | XML preliminar incluyó vacíos como una categoría; pandas excluye faltantes: Description 4.223 y CustomerID 4.372 valores no vacíos | Reconciliado |
| ETAPA 2: filas | 541.909 originales = 536.641 conservadas + 5.268 copias exactas archivadas; diferencia 0 | Completada |
| ETAPA 2: excepciones | 9.251 filas C conservadas; 1.336 devoluciones presuntas sin C (todas precio cero); 3 ajustes de deuda; 2 precios negativos y 2.510 precios cero en datos conservados | Completada |
| ETAPA 2: identificadores especiales | 3 facturas A (todas `Adjust bad debt`) y 12 códigos StockCode solo alfabéticos tras normalizar (2.790 filas conservadas); se inventariaron y conservaron, no se asumieron errores | Completada |
| ETAPA 2: conciliación | Neto original 9.747.747,934 GBP; excluidas 21.740,980 GBP; conservado 9.726.006,954 GBP; diferencias de neto, importes positivos/negativos y líneas cero: 0 | Completada |
| ETAPA 2: fuente/validaciones | Hash original antes/después idéntico; original y copia idénticos; 15 validaciones cumplidas y 0 diferencias; 0 colisiones de duplicados tras normalización | Completada |
| ETAPA 2: verificación final | Script ejecutado desde cero; 2 celdas de código del notebook ejecutadas sin errores; las 6 tablas renderizadas coinciden celda a celda con sus CSV; conciliación de filas e importes en cero | Completada |
| ETAPA 3: fuente y entorno | Dataset limpio 536.641 × 19, hash sin cambios; Python 3.12.16, pandas 3.1.2, NumPy 2.5.5 | Completada |
| ETAPA 3: resultados | 25.900 facturas distintas; 10.631.048,744 GBP en venta normal; 9.726.006,954 GBP netos de todos los tipos; 53 facturas mixtas por líneas de venta normal y precio cero | Completada |
| ETAPA 3: validaciones | 12 comprobaciones críticas cumplidas, 0 diferencias; agrupaciones por país, producto, mes y factura concilian líneas e importes | Completada |
| ETAPA 4: visualización | 4 PNG, tablas de datos, informe; 13 validaciones cumplidas y 0 diferencias | Completada |
| ETAPA 5: síntesis | 3 hallazgos, 3 conclusiones, limitaciones y aporte IA; 40 validaciones, 0 diferencias | Completada |

## Archivos de ETAPA 1

- `analysis/01_exploracion_diagnostico.ipynb`: notebook ejecutado; 8 celdas de código.
- `outputs/informe_exploracion_inicial.md`: informe reproducido por el notebook.
- `outputs/diagnostico/`: 12 tablas CSV de estructura, variables, faltantes, duplicados, rangos, excepciones y comparación.
- `data/raw/Online Retail.xlsx`: copia de entrada idéntica al original.
- `requirements.txt`, `.gitignore` y entorno `.venv/`.
- `analysis/02_limpieza_preparacion.py` y `analysis/02_limpieza_preparacion.ipynb`: script ejecutado desde cero; notebook actualizado con identificadores especiales y formato de tablas íntegro, ejecutado con las 2 celdas sin errores.
- `data/clean/online_retail_limpio.csv`, `data/clean/cancelaciones.csv` y `data/clean/registros_excluidos.csv`: tabla conservada, subconjunto de cancelaciones y copias excluidas con trazabilidad.
- `outputs/etapa2/`: tablas de resumen, conciliaciones, validaciones, decisiones, inventario de identificadores especiales e informe de limpieza.
- `analysis/03_analisis_descriptivo.py` y `analysis/03_analisis_descriptivo.ipynb`: análisis descriptivo reproducible; el notebook ejecutó sus 2 celdas sin errores.
- `outputs/etapa3/`: perfil de fuente, estadísticas numéricas globales y por tipo, resúmenes por tipo/país/StockCode/mes/factura, validaciones e informe descriptivo.
- `analysis/04_visualizacion.py` y `analysis/04_visualizacion.ipynb`: script reproducible y notebook ejecutado (3 celdas de código, 0 errores); regeneran las figuras y tablas de ETAPA 4.
- `outputs/figuras/`: cuatro PNG; `outputs/etapa4/`: cuatro tablas de datos de gráficos, criterio de exclusión de productos, validaciones e informe de interpretaciones.
- `requirements-etapa4.txt`: dependencias adicionales fijadas para Matplotlib 3.11.2 y Seaborn 0.13.2.
- `analysis/05_hallazgos_conclusiones.py`: recalcula las métricas clave y genera los entregables de cierre de análisis.
- `outputs/etapa5/`: informe de hallazgos y limitaciones, conclusiones, tabla de indicadores, documentación de IA y validaciones/hashes.

## Próximo paso

El repositorio y la página pública están publicados y verificados. El estudiante aún debe grabar y entregar personalmente el video de exposición de 2–3 minutos.

## Registro de IA

- **Solicitud:** implementar la ETAPA 1: entorno Python, estructura de carpetas, diagnóstico reproducible con pandas, tablas, informe y documentación de comprobaciones.
- **Decisiones aplicadas:** entorno virtual local; copia del libro a `data/raw`; solo perfilado y exportación de diagnósticos; ninguna regla de limpieza aplicada.
- **Verificación:** notebook validado y ejecutado; coincidencia de SHA-256 original/copia; 15 métricas comparadas con el diagnóstico inicial y reconciliación de la convención de faltantes en los conteos distintos.
- **Límite de trabajo al cerrar ETAPA 1:** se detuvo antes de limpieza/preparación y análisis final, a la espera de autorización; la autorización de ETAPA 2 llegó después y quedó registrada en su entrada a continuación.

### ETAPA 2

- **Solicitud:** limpiar y preparar los datos con Python/pandas, conservar decisiones auditables, crear salidas y validar conteos, tipos, casos especiales, integridad de la fuente y conciliación monetaria.
- **Decisiones aplicadas:** excluir solo las copias exactas sobrantes (comparación sobre las ocho columnas originales); normalizar tipos y bordes de texto; mantener faltantes, cancelaciones, devoluciones presuntas, líneas no positivas, ajustes y extremos con etiquetas; expresar importes conciliados a milésimas de GBP.
- **Resultado:** 541.909 filas iniciales; 5.268 copias exactas archivadas; 536.641 filas conservadas. 9.251 líneas C, 1.336 devoluciones presuntas sin C y 3 ajustes comerciales conservados. Se inventariaron 12 StockCode solo alfabéticos/espacios (2.790 líneas) y las tres facturas A. Conciliación de filas e importes con diferencia cero.
- **Verificación final:** script ETL ejecutado desde cero con Python 3.12.16/pandas 3.1.2/openpyxl 3.1.5. El notebook ejecutó sus 2 celdas sin errores. Sus 6 tablas renderizadas se compararon celda a celda con `resumen_limpieza.csv`, `comparacion_registros.csv`, `resumen_tipos_registro.csv`, `conciliacion_importes.csv`, `validaciones_etapa2.csv` e `identificadores_especiales.csv`; todas coinciden. Conciliación: 541.909 = 536.641 + 5.268; diferencia de importes netos/positivos/negativos/líneas cero = 0. 15 validaciones críticas cumplidas; 0 diferencias. SHA-256 original/copia sin cambios.
- **Causa/solución del kernel:** el `.venv` apuntaba inicialmente a un alias de Microsoft Store que ya no existía; se reconectó a Python 3.12.16 local. Aun así, la ejecución dentro del sandbox dejaba al kernel vivo sin iniciar las comunicaciones TCP locales de ZeroMQ. Al ejecutar el notebook fuera del sandbox con autorización, el kernel arrancó y completó ambas celdas. Se ajustó el formato de pandas en el notebook para evitar que la salida visible abrevie textos o redondee importes; no se cambiaron reglas ni resultados.
- **Límite al cierre de ETAPA 2:** ETAPA 3 y sus análisis definitivos no iniciados; se esperó la autorización expresa que llegó después y se registra en la entrada siguiente.

### ETAPA 3

- **Solicitud:** análisis estadístico descriptivo con pandas y NumPy a partir de `data/clean/online_retail_limpio.csv`; no generar visualizaciones ni iniciar ETAPA 4.
- **Resultados:** 536.641 líneas, 25.900 facturas distintas, 19 columnas en fuente. Venta normal: 524.877 líneas, 19.959 facturas distintas en esas líneas, 5.572.419 unidades y 10.631.048,744 GBP. Cancelaciones: 9.251 líneas/3.836 facturas y −893.979,730 GBP. Devoluciones presuntas: 1.336 líneas/1.336 facturas, importe 0 GBP. Ajustes de deuda: 3 líneas, neto −11.062,060 GBP. Importe neto total: 9.726.006,954 GBP.
- **Interpretación de facturas:** 53 invoices son mixtas porque combinan `venta_normal` y `linea_precio_cero`; por eso el conteo de facturas distintas por tipo de línea se solapa. En el resumen a nivel de invoice se clasifican como `mixta`.
- **Resultados principales:** `Quantity` media 9,620 y mediana 3; `UnitPrice` media 4,633 GBP y mediana 2,080 GBP; importe de línea medio 18,124 GBP y mediano 9,870 GBP. Reino Unido concentra el mayor importe de venta normal (8.990.682,034 GBP); `DOT` encabeza los códigos por ventas normales, pero corresponde a postage; noviembre de 2011 es el mes de mayor importe normal (1.503.866,780 GBP).
- **Verificación:** script ejecutado desde notebook; 2 celdas ejecutadas sin errores; 10 tablas renderizadas coinciden celda a celda con los CSV correspondientes. 12 validaciones críticas cumplidas, 0 diferencias; conciliación por tipo, país, producto, mes y factura; hash de dataset limpio sin cambios.
- **Límite:** no se generaron gráficos; esperar autorización expresa para ETAPA 4.

### ETAPA 4

- **Solicitud:** producir cuatro figuras PNG y tablas trazables usando el dataset limpio y los agregados de ETAPA 3; verificar coherencia, reproducibilidad e integridad de los insumos.
- **Entorno:** Matplotlib 3.11.2 y Seaborn 0.13.2 instalados en `.venv`; versiones reproducibles en `requirements-etapa4.txt` junto con las dependencias base.
- **Decisiones:** países y meses usan registros `venta_normal`; el ranking de productos excluye códigos identificados como servicios de envío, cargos, ajustes, descuentos, muestras y entradas manuales según `outputs/etapa4/criterio_exclusion_codigos_producto.csv`. No se recortaron extremos; el histograma usa escala y bins logarítmicos para exponer la cola sin omitir observaciones.
- **Resultados:** Reino Unido encabeza países con 8.990.682,034 GBP; noviembre de 2011 es el máximo mensual con 1.503.866,780 GBP; diciembre de 2011 es parcial (archivo hasta el día 9). El principal producto comercial tras excluir códigos especiales es `22423`, con 174.156,540 GBP. La distribución de importes por línea incluye 524.877 líneas, mediana 9,920 GBP, P95 59,800 GBP y máximo 168.469,600 GBP (StockCode `23843`, 80.995 unidades en una línea).
- **Entregables:** `analysis/04_visualizacion.py`, `analysis/04_visualizacion.ipynb`, cuatro PNG en `outputs/figuras/`, cuatro tablas CSV asociadas, criterio de exclusión, `outputs/etapa4/validaciones_etapa4.csv` e `informe_visualizaciones.md`.
- **Verificación:** script ejecutado con éxito; notebook ejecutado con 3 celdas de código sin errores; 13 validaciones cumplidas y 0 diferencias. Ventas mensuales ordenadas de 2010-12 a 2011-12. Agregados por país/producto/mes coinciden con el dataset limpio; el importe total del histograma coincide con las ventas normales de ETAPA 3 y `Quantity × UnitPrice` coincide a 0,001 GBP en todas las líneas del histograma. SHA-256 del dataset limpio y de las tablas de ETAPA 3 sin cambios. El SHA-256 del Excel original coincide con la copia en `data/raw/`.
- **Problema corregido:** la función de conciliación referenciaba un nombre de columna con sufijo que el `merge` de pandas no generaba, al no haber colisión de nombre entre columnas de importe. Se corrigió la referencia y las tres conciliaciones coinciden.
- **Kernel de notebook:** dentro del sandbox, Jupyter quedó esperando la comunicación TCP/ZeroMQ local; se ejecutó fuera del sandbox y las 3 celdas finalizaron sin errores.
- **Cierre:** no se inició ETAPA 5, no se preparó el informe final y no se publicó contenido web. Esperar autorización expresa.

### ETAPA 5

- **Solicitud:** sintetizar de dos a tres hallazgos y tres conclusiones que respondan cómo se comportaron las ventas; documentar limitaciones, ética, aporte de IA y verificación.
- **Hallazgos:** Reino Unido registra 8.990.682,034 GBP, 84,57% de las ventas normales; los diez primeros países suman 97,21%. El máximo mensual es noviembre de 2011, con 1.503.866,780 GBP (14,15% del total normal); diciembre termina el día 9 y es parcial. El producto comercial líder tras exclusiones documentadas es `22423` (174.156,540 GBP). Para 19.906 facturas puras de venta normal la mediana es 303,220 GBP y la media 529,341 GBP; hay 53 facturas mixtas clasificadas aparte. Una línea del producto `23843` totaliza 168.469,600 GBP en 80.995 unidades y se conserva como valor extremo, sin afirmar que sea un error.
- **Limitaciones documentadas:** faltan 135.037 `CustomerID` (25,16%) y 1.454 `Description` (0,271%) en las 536.641 filas limpias. Permanecen distinguidas 9.251 líneas de cancelación C (−893.979,730 GBP), 1.336 devoluciones presuntas sin C con precio cero, 2.510 precios cero y 2 precios negativos dentro de los ajustes de deuda. El periodo es de un minorista y no permite generalizar causalidad o comportamiento actual.
- **Entregables:** informe, conclusiones, tabla CSV de ocho indicadores, documentación del uso de IA y `validaciones_etapa5.csv` en `outputs/etapa5/`; script reproducible `analysis/05_hallazgos_conclusiones.py`.
- **Verificación:** 40 comprobaciones aprobadas, 0 diferencias. Los totales y agrupaciones recalculados coinciden con ETAPAS 3 y 4; los hashes de Excel original/copia, dataset limpio, todos los resultados de ETAPAS 3 y 4 y sus cuatro figuras no cambiaron. Se corrigió el validador para tratar la fila informativa de facturas mixtas de ETAPA 3 como informativa, no como diferencia.
- **Uso de IA:** apoyo para código, revisión y redacción; los números se calcularon en Python/pandas/NumPy y se conciliaron contra los archivos aprobados. No se usó IA predictiva ni se intentó reidentificar clientes; se recomienda publicar únicamente agregados.
- **Cierre:** no se modificaron datasets/estadísticas/figuras previos, no se generó el PDF ni se inició publicación web. Esperar autorización expresa para ETAPA 6.

### ETAPA 6

- **Solicitud:** integrar el proyecto, preparar informe editable y PDF académico, portada, página adaptable, repositorio sanitizado, README, guion y checklist; intentar publicación y comprobar enlaces.
- **Entregables locales:** informe de cinco páginas de cuerpo y cuatro figuras en anexos; PDF total de 12 páginas; portada independiente; guion de exposición de 2–3 minutos; lista de comprobación; estado de publicación.
- **Sitio y repositorio:** página adaptable en outputs/etapa6/repositorio_online_retail/docs/. El JSON se genera desde agregados aprobados. El repositorio local incluye código Python, notebooks sin resultados almacenados, documentación, tablas agregadas, requirements y PNG aprobados.
- **Privacidad:** no se copiaron Online Retail.xlsx, el dataset limpio, CustomerID ni las tablas por línea o factura. El CSV del histograma no se incluye. Los directorios de entrada/salida transaccional están excluidos por .gitignore.
- **Verificación:** hashes del Excel original/copia, dataset limpio, archivos de outputs/diagnostico y outputs/etapa2–5, scripts/notebooks previos y cuatro PNG comparados antes y después; sin cambios. La conciliación de filas es 541.909 = 536.641 + 5.268. Cuatro figuras revisadas; PDF renderizado e inspeccionado en sus 12 páginas.
- **Rúbrica y metadatos:** el PDF oficial Trabajo final se recibió y se contrastó con el informe; ver outputs/etapa6/auditoria_final_rubrica.md. Portada completa: NRC 3000, docente Eddy Santiago Zevallos Quispe, estudiante Daniel Anthony Mendoza Ramos, periodo 2026-20.
- **Publicación:** repositorio público en `https://github.com/Niel-Anth/online-retail-analisis-ciencia-datos`, rama `main`; GitHub Pages en `https://niel-anth.github.io/online-retail-analisis-ciencia-datos/`, desde `/docs`. El dashboard se comprobó públicamente con el JSON agregado, los indicadores y los cuatro gráficos cargados.
- **Procedencia:** la referencia UCI Online Retail (Chen, 2015; CC BY 4.0) concuerda en nombre, esquema y periodo, pero la fecha de descarga/procedencia exacta de la copia local no quedó registrada.

- **Cierre de auditoría:** audiencia objetivo fijada en responsables de gestión comercial de pequeños comercios electrónicos; uso descriptivo, sin causalidad. El script UCI se ejecutó en temporal (541.909 × 8); el SHA-256 del archivo descargado coincidió con el Excel local. Original y dataset limpio quedaron intactos. Ver `outputs/etapa6/registro_prueba_descarga_uci.md`. Push y GitHub Pages completados y verificados; el video continúa pendiente de grabación y entrega por el estudiante.

# Online Retail: análisis descriptivo y visual

Proyecto académico en español. La página estática muestra resultados agregados y cuatro gráficos aprobados.

## Pregunta

¿Cómo se comportaron las ventas de diciembre de 2010 a diciembre de 2011 por país, mes, producto e importe?

## Privacidad

El repositorio excluye el Excel original, el CSV limpio, CustomerID y tablas por factura o línea. Las carpetas data/raw, data/clean y outputs locales están ignoradas por Git. No agregues registros transaccionales.

## Reproducción local

Requiere Python 3.12 o compatible. La procedencia de la copia original de este espacio de trabajo no está registrada. Para reproducir la obtención desde UCI en una copia nueva del repositorio, ejecuta el script siguiente; guarda el libro en data/raw/ y no lo versiona:

    .venv\Scripts\python.exe scripts/descargar_datos_uci.py

PowerShell:

    py -m venv .venv
    .venv\Scripts\python.exe -m pip install -r requirements.txt
    .venv\Scripts\python.exe analysis/02_limpieza_preparacion.py
    .venv\Scripts\python.exe analysis/03_analisis_descriptivo.py
    .venv\Scripts\python.exe analysis/04_visualizacion.py
    .venv\Scripts\python.exe analysis/05_hallazgos_conclusiones.py

La ETAPA 1 se documenta y ejecuta mediante el [notebook de exploración](analysis/01_exploracion_diagnostico.ipynb). Ábrelo en Jupyter o VS Code y ejecuta sus celdas con el archivo de datos descargado localmente.

Las salidas por fila y factura se crean solo localmente y están ignoradas por Git. Revisa validaciones antes de reutilizar resultados.

## Sitio

El sitio está en docs. Para rehacer sus indicadores, usa los agregados versionados:

    .venv\Scripts\python.exe scripts/generar_datos_sitio.py --repo-url "https://github.com/Niel-Anth/online-retail-analisis-ciencia-datos" --pages-url "https://niel-anth.github.io/online-retail-analisis-ciencia-datos/"

El repositorio y la página pública están disponibles en los enlaces al final de este README. La página comprobada se sirve desde la rama `main` y la carpeta `/docs`.

## Fuente y licencia

Chen, D. (2015), Online Retail, UCI Machine Learning Repository, DOI [https://doi.org/10.24432/C5BW33](https://doi.org/10.24432/C5BW33). La ficha informa CC BY 4.0. La atribución corresponde al dataset de referencia; el archivo local no tiene fecha de descarga registrada.

Repositorio: [online-retail-analisis-ciencia-datos](https://github.com/Niel-Anth/online-retail-analisis-ciencia-datos). Página publicada: [Online Retail | Análisis de ventas](https://niel-anth.github.io/online-retail-analisis-ciencia-datos/). El código del proyecto no declara una licencia propia.

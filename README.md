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
    .venv\Scripts\python.exe analysis/01_exploracion_diagnostico.py
    .venv\Scripts\python.exe analysis/02_limpieza_preparacion.py
    .venv\Scripts\python.exe analysis/03_analisis_descriptivo.py
    .venv\Scripts\python.exe analysis/04_visualizacion.py
    .venv\Scripts\python.exe analysis/05_hallazgos_conclusiones.py

Las salidas por fila y factura se crean solo localmente y están ignoradas por Git. Revisa validaciones antes de reutilizar resultados.

## Sitio

El sitio está en docs. Para rehacer sus indicadores, usa los agregados versionados:

    .venv\Scripts\python.exe scripts/generar_datos_sitio.py

Después de crear un repositorio público, regenera los enlaces con:

    .venv\Scripts\python.exe scripts/generar_datos_sitio.py --repo-url "https://github.com/USUARIO/REPOSITORIO" --pages-url "https://USUARIO.github.io/REPOSITORIO/"

Activa GitHub Pages en Settings > Pages, con Deploy from a branch, main y carpeta /docs. Comprueba la página sin iniciar sesión antes de declararla publicada.

## Fuente y licencia

Chen, D. (2015), Online Retail, UCI Machine Learning Repository, DOI [https://doi.org/10.24432/C5BW33](https://doi.org/10.24432/C5BW33). La ficha informa CC BY 4.0. La atribución corresponde al dataset de referencia; el archivo local no tiene fecha de descarga registrada.

Enlaces GitHub y Pages: pendientes de publicación verificada. El código del proyecto no declara una licencia propia.

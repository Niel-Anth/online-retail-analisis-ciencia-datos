"""Limpieza auditable de Online Retail: solo excluye copias exactas sobrantes."""

from __future__ import annotations

from datetime import datetime
from importlib.metadata import version
from pathlib import Path
import hashlib
import numbers
import platform

import numpy as np
import pandas as pd


COLUMNAS_ESPERADAS = [
    "InvoiceNo", "StockCode", "Description", "Quantity",
    "InvoiceDate", "UnitPrice", "CustomerID", "Country",
]
SHA256_ESPERADO_ETAPA1 = "43465a06f2ccf7c8b5bd2892bc7defb52f97487934fe93b16ae4c3936424676d"


def buscar_raiz(propuesta: Path = Path.cwd()) -> Path:
    for candidato in [propuesta, *propuesta.parents]:
        if (candidato / "data" / "raw" / "Online Retail.xlsx").is_file():
            return candidato
        if (candidato / "Online Retail.xlsx").is_file():
            return candidato
    raise FileNotFoundError("No se encontró Online Retail.xlsx en data/raw ni en la raíz.")


def sha256_archivo(ruta: Path) -> str:
    resumen = hashlib.sha256()
    with ruta.open("rb") as archivo:
        for bloque in iter(lambda: archivo.read(1024 * 1024), b""):
            resumen.update(bloque)
    return resumen.hexdigest()


def es_valor_numerico_no_vacio(valor: object) -> bool:
    return not pd.isna(valor) and isinstance(valor, numbers.Number)


def normalizar_identificador(valor: object) -> object:
    if pd.isna(valor):
        return pd.NA
    if isinstance(valor, numbers.Integral):
        return str(int(valor))
    if isinstance(valor, numbers.Real) and float(valor).is_integer():
        return str(int(valor))
    return str(valor).strip().upper()


def normalizar_texto(valor: object, mayusculas: bool = False) -> object:
    if pd.isna(valor):
        return pd.NA
    texto = str(valor).strip()
    return texto.upper() if mayusculas else texto


def a_bool(serie: pd.Series) -> np.ndarray:
    return serie.fillna(False).to_numpy(dtype=bool, na_value=False)


def moneda_gbp(miles: int) -> float:
    return round(int(miles) / 1000, 3)


def resumen_importe(nombre: str, mascara: pd.Series, importe_miles: pd.Series) -> dict:
    montos = importe_miles.loc[mascara]
    return {
        "conjunto": nombre,
        "filas": int(mascara.sum()),
        "filas_importe_positivo": int(montos.gt(0).sum()),
        "importe_positivo_gbp": moneda_gbp(montos.loc[montos.gt(0)].sum()),
        "filas_importe_negativo": int(montos.lt(0).sum()),
        "importe_negativo_gbp": moneda_gbp(montos.loc[montos.lt(0)].sum()),
        "filas_importe_cero": int(montos.eq(0).sum()),
        "importe_neto_gbp": moneda_gbp(montos.sum()),
    }


def ejecutar() -> dict:
    raiz = buscar_raiz()
    original_path = raiz / "Online Retail.xlsx"
    raw_path = raiz / "data" / "raw" / "Online Retail.xlsx"
    if not raw_path.is_file():
        raw_path = original_path
    clean_dir = raiz / "data" / "clean"
    output_dir = raiz / "outputs" / "etapa2"
    clean_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    hash_original_antes = sha256_archivo(original_path)
    hash_entrada_antes = sha256_archivo(raw_path)
    if hash_original_antes != hash_entrada_antes:
        raise ValueError("La copia de trabajo no coincide con el Excel original.")
    if hash_original_antes != SHA256_ESPERADO_ETAPA1:
        raise ValueError("El hash del Excel difiere del verificado en la ETAPA 1; revisar la fuente.")

    print(f"Python: {platform.python_version()} | pandas: {pd.__version__} | openpyxl: {version('openpyxl')}")
    print(f"Entrada de solo lectura: {raw_path}")

    # raw se conserva sin cambios; todas las transformaciones van a copias nuevas.
    raw = pd.read_excel(raw_path, sheet_name="Online Retail", engine="openpyxl")
    columnas_originales = list(raw.columns)
    if columnas_originales != COLUMNAS_ESPERADAS:
        raise ValueError(f"El esquema difiere del esperado: {columnas_originales}")
    filas_originales = len(raw)
    filas_excel = pd.Series(np.arange(2, filas_originales + 2), index=raw.index, name="fila_origen_excel")

    # Detección previa a cualquier normalización: las ocho columnas deben coincidir.
    mascara_duplicados_todos = raw.duplicated(keep=False)
    mascara_copias_sobrantes = raw.duplicated(keep="first")
    duplicados_todos = raw.loc[mascara_duplicados_todos].copy()
    duplicados_todos.insert(0, "fila_origen_excel", filas_excel.loc[mascara_duplicados_todos].to_numpy())
    if len(duplicados_todos):
        grupos = duplicados_todos.groupby(columnas_originales, dropna=False, sort=False)
        duplicados_todos["grupo_duplicado_exacto"] = grupos.ngroup().to_numpy() + 1
        fila_conservada = grupos["fila_origen_excel"].transform("min")
        duplicados_todos["fila_origen_conservada"] = fila_conservada.to_numpy()
        duplicados_todos["es_copia_sobrante"] = duplicados_todos["fila_origen_excel"].ne(fila_conservada).to_numpy()
    else:
        duplicados_todos["grupo_duplicado_exacto"] = pd.Series(dtype="int64")
        duplicados_todos["fila_origen_conservada"] = pd.Series(dtype="int64")
        duplicados_todos["es_copia_sobrante"] = pd.Series(dtype="bool")

    copias_duplicadas = int(mascara_copias_sobrantes.sum())
    grupos_duplicados = int(duplicados_todos["grupo_duplicado_exacto"].nunique()) if len(duplicados_todos) else 0
    excluidos = duplicados_todos.loc[duplicados_todos["es_copia_sobrante"]].copy()
    if len(excluidos) != copias_duplicadas:
        raise AssertionError("La asignación de copias sobrantes no concilia con duplicated().")

    # Conversión y normalización en una copia; no se imputan faltantes.
    normalizado = raw.copy(deep=True)
    normalizado.insert(0, "fila_origen_excel", filas_excel.to_numpy())
    conteo_ids_numericos = {
        col: int(raw[col].map(es_valor_numerico_no_vacio).sum())
        for col in ["InvoiceNo", "StockCode", "CustomerID"]
    }
    normalizado["InvoiceNo"] = raw["InvoiceNo"].map(normalizar_identificador).astype("string")
    normalizado["StockCode"] = raw["StockCode"].map(normalizar_identificador).astype("string")
    normalizado["CustomerID"] = raw["CustomerID"].map(normalizar_identificador).astype("string")

    description_no_texto = raw["Description"].notna() & ~raw["Description"].map(lambda v: isinstance(v, str))
    descripcion_bordes = raw["Description"].notna() & raw["Description"].map(lambda v: str(v) != str(v).strip())
    pais_bordes = raw["Country"].notna() & raw["Country"].map(lambda v: str(v) != str(v).strip())
    descripcion_normalizada = raw["Description"].map(normalizar_texto).astype("string")
    descripcion_vacia_tras_trim = descripcion_normalizada.notna() & descripcion_normalizada.eq("").fillna(False)
    descripcion_normalizada = descripcion_normalizada.mask(descripcion_vacia_tras_trim, pd.NA)
    normalizado["Description"] = descripcion_normalizada
    normalizado["Country"] = raw["Country"].map(normalizar_texto).astype("string")
    normalizado["descripcion_no_texto_original"] = description_no_texto.astype(bool).to_numpy()

    quantity_numerica = pd.to_numeric(raw["Quantity"], errors="coerce")
    price_numerico = pd.to_numeric(raw["UnitPrice"], errors="coerce")
    fechas = pd.to_datetime(raw["InvoiceDate"], errors="coerce")
    errores_quantity = int((raw["Quantity"].notna() & quantity_numerica.isna()).sum())
    errores_price = int((raw["UnitPrice"].notna() & price_numerico.isna()).sum())
    errores_fecha = int((raw["InvoiceDate"].notna() & fechas.isna()).sum())
    faltantes_quantity = int(quantity_numerica.isna().sum())
    faltantes_price = int(price_numerico.isna().sum())
    faltantes_fecha = int(fechas.isna().sum())
    if any([errores_quantity, errores_price, errores_fecha, faltantes_quantity, faltantes_price, faltantes_fecha]):
        raise ValueError("Hay valores de fecha o numéricos faltantes/no interpretables; no se guardaron salidas.")
    normalizado["Quantity"] = quantity_numerica.astype("Int64")
    normalizado["UnitPrice"] = price_numerico.astype("Float64")
    normalizado["InvoiceDate"] = fechas

    # Etiquetas conservadoras: las clases no retiran filas del conjunto limpio.
    invoice = normalizado["InvoiceNo"]
    description = normalizado["Description"].astype("string")
    qty = normalizado["Quantity"]
    price = normalizado["UnitPrice"]
    mask_cancelacion = invoice.str.startswith("C", na=False)
    mask_ajuste_deuda = invoice.str.startswith("A", na=False) & description.str.casefold().eq("adjust bad debt").fillna(False)
    mask_invoice_numerica = invoice.str.fullmatch("[0-9]+", na=False)
    mask_invoice_especial = invoice.notna() & ~mask_invoice_numerica & ~mask_cancelacion & ~mask_ajuste_deuda
    mask_devolucion = qty.lt(0).fillna(False) & ~mask_cancelacion & ~mask_ajuste_deuda
    mask_precio_negativo = price.lt(0).fillna(False) & ~mask_cancelacion & ~mask_ajuste_deuda & ~mask_devolucion
    mask_precio_cero = price.eq(0).fillna(False) & ~mask_cancelacion & ~mask_ajuste_deuda & ~mask_devolucion
    mask_venta = qty.gt(0).fillna(False) & price.gt(0).fillna(False) & mask_invoice_numerica & ~mask_cancelacion & ~mask_ajuste_deuda
    condiciones = [
        a_bool(mask_cancelacion), a_bool(mask_ajuste_deuda), a_bool(mask_invoice_especial),
        a_bool(mask_devolucion), a_bool(mask_precio_negativo), a_bool(mask_precio_cero), a_bool(mask_venta),
    ]
    etiquetas = [
        "cancelacion_C", "ajuste_comercial_deuda", "ajuste_identificador_especial",
        "devolucion_sin_prefijo_C", "ajuste_precio_negativo", "linea_precio_cero", "venta_normal",
    ]
    normalizado["tipo_registro"] = pd.Series(np.select(condiciones, etiquetas, default="caso_especial"), index=raw.index, dtype="string")
    normalizado["tipo_precio"] = pd.Series(np.select(
        [a_bool(price.lt(0)), a_bool(price.eq(0)), a_bool(price.gt(0))],
        ["negativo", "cero", "positivo"], default="faltante",
    ), index=raw.index, dtype="string")
    normalizado["tipo_cantidad"] = pd.Series(np.select(
        [a_bool(qty.lt(0)), a_bool(qty.eq(0)), a_bool(qty.gt(0))],
        ["negativa", "cero", "positiva"], default="faltante",
    ), index=raw.index, dtype="string")
    normalizado["es_cancelacion"] = a_bool(mask_cancelacion)
    normalizado["es_devolucion_presunta_sin_C"] = a_bool(mask_devolucion)
    normalizado["es_ajuste_comercial_deuda"] = a_bool(mask_ajuste_deuda)
    normalizado["precio_no_positivo"] = a_bool(price.le(0))
    normalizado["id_factura_especial"] = a_bool(mask_invoice_especial)

    # El precio observado tiene como máximo tres decimales. Enteros en milésimas
    # evitan errores binarios de coma flotante en la conciliación de GBP.
    precio_miles_estimado = price.astype("float64").to_numpy() * 1000
    precio_miles = np.rint(precio_miles_estimado).astype("int64")
    errores_precision = int((np.abs(precio_miles_estimado - precio_miles) > 1e-6).sum())
    if errores_precision:
        raise ValueError("Hay UnitPrice con más de tres decimales; revisar conciliación monetaria.")
    importe_miles = pd.Series(
        normalizado["Quantity"].astype("int64").to_numpy() * precio_miles,
        index=raw.index, name="importe_linea_miles_gbp", dtype="int64",
    )
    normalizado["importe_linea_gbp"] = np.round(importe_miles.to_numpy() / 1000, 3)

    # Partición: solo las copias exactas sobrantes salen del dataset limpio.
    limpio = normalizado.loc[~mascara_copias_sobrantes].copy()
    excluidos = excluidos.copy()
    excluidos["motivo_exclusion"] = "copia exacta sobrante: coincidía en las ocho columnas originales"
    excluidos["tipo_registro"] = normalizado.loc[excluidos.index, "tipo_registro"].to_numpy()
    excluidos["importe_linea_gbp"] = normalizado.loc[excluidos.index, "importe_linea_gbp"].to_numpy()
    cancelaciones = limpio.loc[limpio["es_cancelacion"]].copy()

    # Inventariar IDs no numéricos especiales sin tratarlos como errores ni excluirlos.
    identificadores_especiales = []

    def registrar_id_especial(tipo: str, identificador: str, grupo: pd.DataFrame, columna: str) -> None:
        originales = sorted({str(valor) for valor in raw.loc[grupo.index, columna].dropna().unique()})
        descripciones = sorted({str(valor) for valor in grupo["Description"].dropna().unique()})
        categorias = sorted({str(valor) for valor in grupo["tipo_registro"].dropna().unique()})
        lineas_miles = importe_miles.loc[grupo.index]
        identificadores_especiales.append({
            "tipo_identificador": tipo,
            "identificador_normalizado": identificador,
            "formas_originales": " | ".join(originales),
            "filas_conservadas": len(grupo),
            "descripciones_observadas": " | ".join(descripciones),
            "tipos_registro": " | ".join(categorias),
            "filas_precio_cero": int(grupo["UnitPrice"].eq(0).sum()),
            "filas_precio_negativo": int(grupo["UnitPrice"].lt(0).sum()),
            "importe_neto_gbp": moneda_gbp(int(lineas_miles.sum())),
        })

    facturas_a = limpio.loc[limpio["InvoiceNo"].str.fullmatch("A[0-9]+", na=False)]
    for identificador, grupo in facturas_a.groupby("InvoiceNo", sort=True):
        registrar_id_especial("InvoiceNo", str(identificador), grupo, "InvoiceNo")

    mascara_stockcode_sin_digitos = limpio["StockCode"].str.fullmatch("[A-Z ]+", na=False)
    stockcodes_sin_digitos = limpio.loc[mascara_stockcode_sin_digitos]
    for identificador, grupo in stockcodes_sin_digitos.groupby("StockCode", sort=True):
        registrar_id_especial("StockCode", str(identificador), grupo, "StockCode")
    tabla_identificadores_especiales = pd.DataFrame(identificadores_especiales)

    # Revisar posibles duplicados creados por la normalización, pero conservarlos.
    mascara_colision = limpio[columnas_originales].duplicated(keep=False)
    if mascara_colision.any():
        colisiones = limpio.loc[mascara_colision, ["fila_origen_excel", *columnas_originales]].copy()
        grupos_colision = colisiones.groupby(columnas_originales, dropna=False, sort=False)
        colisiones["grupo_colision_normalizacion"] = grupos_colision.ngroup().to_numpy() + 1
    else:
        colisiones = pd.DataFrame(columns=["fila_origen_excel", *columnas_originales, "grupo_colision_normalizacion"])

    def suma_miles(mascara: pd.Series) -> int:
        return int(importe_miles.loc[mascara].sum())

    categorias = list(pd.unique(normalizado["tipo_registro"]))
    comparacion_filas = []
    resumen_tipos = []
    for categoria in categorias:
        antes = normalizado["tipo_registro"].eq(categoria)
        excluida = antes & mascara_copias_sobrantes
        despues = antes & ~mascara_copias_sobrantes
        antes_n, excluida_n, despues_n = int(antes.sum()), int(excluida.sum()), int(despues.sum())
        comparacion_filas.append({
            "tipo_registro": categoria, "filas_antes": antes_n,
            "copias_excluidas": excluida_n, "filas_despues": despues_n,
            "diferencia_reconciliacion": antes_n - excluida_n - despues_n,
        })
        antes_m, excluida_m, despues_m = suma_miles(antes), suma_miles(excluida), suma_miles(despues)
        resumen_tipos.append({
            "tipo_registro": categoria, "filas_despues": despues_n,
            "importe_neto_gbp": moneda_gbp(despues_m),
            "importe_positivo_gbp": moneda_gbp(importe_miles.loc[despues & importe_miles.gt(0)].sum()),
            "importe_negativo_gbp": moneda_gbp(importe_miles.loc[despues & importe_miles.lt(0)].sum()),
            "lineas_importe_cero": int((despues & importe_miles.eq(0)).sum()),
            "diferencia_importe_gbp": moneda_gbp(antes_m - excluida_m - despues_m),
        })
    comparacion = pd.DataFrame(comparacion_filas)
    comparacion.loc[len(comparacion)] = {
        "tipo_registro": "TOTAL", "filas_antes": filas_originales,
        "copias_excluidas": copias_duplicadas, "filas_despues": len(limpio),
        "diferencia_reconciliacion": filas_originales - copias_duplicadas - len(limpio),
    }
    resumen_tipos = pd.DataFrame(resumen_tipos)

    dinero_original = resumen_importe("Original completo", pd.Series(True, index=raw.index), importe_miles)
    dinero_excluido = resumen_importe("Copias exactas excluidas", mascara_copias_sobrantes, importe_miles)
    dinero_limpio = resumen_importe("Dataset limpio conservado", ~mascara_copias_sobrantes, importe_miles)
    dinero = pd.DataFrame([dinero_original, dinero_excluido, dinero_limpio])
    diferencia_dinero = {"conjunto": "Diferencia: original - excluidas - limpio"}
    for columna in dinero.columns:
        if columna != "conjunto":
            diferencia_dinero[columna] = dinero_original[columna] - dinero_excluido[columna] - dinero_limpio[columna]
    dinero.loc[len(dinero)] = diferencia_dinero

    # Resumen de operaciones y cambios, distinguiendo recorte de exclusión.
    descripcion_bordes = raw["Description"].notna() & raw["Description"].map(lambda v: str(v) != str(v).strip())
    pais_bordes = raw["Country"].notna() & raw["Country"].map(lambda v: str(v) != str(v).strip())
    desc_no_texto = raw["Description"].notna() & ~raw["Description"].map(lambda v: isinstance(v, str))
    resumen = [
        ("Filas totales", filas_originales, copias_duplicadas, len(limpio), "filas", "Original = conservadas + copias exactas excluidas"),
        ("Grupos de duplicados exactos", grupos_duplicados, 0, grupos_duplicados, "grupos", "Se conserva la fila de origen más baja de cada grupo"),
        ("Cancelaciones con prefijo C", int(mask_cancelacion.sum()), int((mask_cancelacion & mascara_copias_sobrantes).sum()), int(limpio["es_cancelacion"].sum()), "filas", "Se conservan; archivo CSV aparte es subconjunto"),
        ("Devoluciones presuntas sin prefijo C", int(mask_devolucion.sum()), int((mask_devolucion & mascara_copias_sobrantes).sum()), int(limpio["es_devolucion_presunta_sin_C"].sum()), "filas", "Todas las líneas negativas no C tienen UnitPrice cero"),
        ("Ajustes comerciales Adjust bad debt", int(mask_ajuste_deuda.sum()), int((mask_ajuste_deuda & mascara_copias_sobrantes).sum()), int(limpio["es_ajuste_comercial_deuda"].sum()), "filas", "Ajustes A; no ventas normales"),
        ("UnitPrice cero", int(price.eq(0).sum()), int((price.eq(0) & mascara_copias_sobrantes).sum()), int(limpio["UnitPrice"].eq(0).sum()), "filas", "Se conservan y etiquetan"),
        ("UnitPrice negativo", int(price.lt(0).sum()), int((price.lt(0) & mascara_copias_sobrantes).sum()), int(limpio["UnitPrice"].lt(0).sum()), "filas", "Se conservan y etiquetan"),
        ("CustomerID faltante", int(raw["CustomerID"].isna().sum()), int(excluidos["CustomerID"].isna().sum()), int(limpio["CustomerID"].isna().sum()), "filas", "No se imputa"),
        ("Description faltante", int(raw["Description"].isna().sum()), int(excluidos["Description"].isna().sum()), int(limpio["Description"].isna().sum()), "filas", "No se imputa"),
        ("Description con bordes recortados", int(descripcion_bordes.sum()), int((descripcion_bordes & mascara_copias_sobrantes).sum()), int((descripcion_bordes & ~mascara_copias_sobrantes).sum()), "filas", "Trim solo en filas conservadas"),
        ("Description original no textual", int(desc_no_texto.sum()), int((desc_no_texto & mascara_copias_sobrantes).sum()), int(limpio["descripcion_no_texto_original"].sum()), "filas", "Convertida a texto y marcada"),
        ("Country con bordes recortados", int(pais_bordes.sum()), int((pais_bordes & mascara_copias_sobrantes).sum()), int((pais_bordes & ~mascara_copias_sobrantes).sum()), "filas", "No se detectaron bordes en el perfil inicial"),
        ("Fallos de conversión fecha/números", errores_fecha + errores_quantity + errores_price, 0, 0, "valores", "No se encontraron valores no interpretables"),
        ("Errores de precisión de UnitPrice", errores_precision, 0, errores_precision, "valores", "Importes conciliados a milésimas de GBP"),
        ("Filas en colisiones tras normalización", int(mascara_colision.sum()), 0, int(mascara_colision.sum()), "filas", "Se conservan; no eran duplicados exactos antes de normalizar"),
    ]
    resumen_limpieza = pd.DataFrame(resumen, columns=["control", "antes", "excluidos_o_cambiados", "despues", "unidad", "observacion"])

    decisiones = pd.DataFrame([
        {"regla": "Duplicados exactos", "acción": "Conservar primera aparición y exportar copias sobrantes", "justificación": "Igualdad en las ocho columnas originales; evita repetir la misma línea sin perder su traza.", "filas_afectadas": copias_duplicadas},
        {"regla": "InvoiceNo, StockCode, CustomerID", "acción": "Guardar como texto; números enteros sin .0; trim y mayúsculas en cadenas", "justificación": "Son identificadores; no se añaden ceros iniciales ni se imputan IDs.", "filas_afectadas": sum(conteo_ids_numericos.values())},
        {"regla": "Description y Country", "acción": "Guardar como texto y recortar solo bordes", "justificación": "Normaliza formatos, conserva espacios internos y valores faltantes.", "filas_afectadas": int(descripcion_bordes.sum() + desc_no_texto.sum() + pais_bordes.sum())},
        {"regla": "Prefijo C", "acción": "Etiquetar como cancelación, conservar en dataset y exportar subconjunto", "justificación": "El prefijo identifica cancelaciones; el archivo aparte no es una exclusión adicional.", "filas_afectadas": int(mask_cancelacion.sum())},
        {"regla": "InvoiceNo A / Adjust bad debt", "acción": "Etiquetar como ajuste comercial", "justificación": "El identificador A coincide con la descripción local Adjust bad debt; no es una venta normal.", "filas_afectadas": int(mask_ajuste_deuda.sum())},
        {"regla": "StockCode solo alfabético/espacios", "acción": "Inventariar y conservar como códigos de producto", "justificación": "Los códigos especiales tienen etiquetas descriptivas variadas; la forma no numérica por sí sola no prueba un error ni un ajuste.", "filas_afectadas": int(mascara_stockcode_sin_digitos.sum())},
        {"regla": "Cantidad negativa sin C", "acción": "Etiquetar como devolución presunta y conservar", "justificación": "Basado en Quantity < 0; todas las filas tienen UnitPrice cero y no valoran reembolso.", "filas_afectadas": int(mask_devolucion.sum())},
        {"regla": "Precio cero/negativo", "acción": "Etiquetar y conservar", "justificación": "Evita confundir estas líneas con ventas ordinarias o borrar ajustes.", "filas_afectadas": int(price.le(0).sum())},
        {"regla": "Valores extremos", "acción": "Conservar y documentar", "justificación": "No se aplica recorte automático sin contexto adicional.", "filas_afectadas": int(qty.abs().isin([80995]).sum() + price.abs().isin([11062.06, 38970]).sum())},
    ])

    filas_reconciliacion = filas_originales - copias_duplicadas - len(limpio)
    reconciliacion_neta_miles = int(importe_miles.sum()) - int(importe_miles.loc[mascara_copias_sobrantes].sum()) - int(importe_miles.loc[~mascara_copias_sobrantes].sum())
    reconciliacion_positiva_miles = int(importe_miles.loc[importe_miles.gt(0)].sum()) - int(importe_miles.loc[mascara_copias_sobrantes & importe_miles.gt(0)].sum()) - int(importe_miles.loc[(~mascara_copias_sobrantes) & importe_miles.gt(0)].sum())
    reconciliacion_negativa_miles = int(importe_miles.loc[importe_miles.lt(0)].sum()) - int(importe_miles.loc[mascara_copias_sobrantes & importe_miles.lt(0)].sum()) - int(importe_miles.loc[(~mascara_copias_sobrantes) & importe_miles.lt(0)].sum())
    reconciliacion_ceros = int(importe_miles.eq(0).sum()) - int((mascara_copias_sobrantes & importe_miles.eq(0)).sum()) - int(((~mascara_copias_sobrantes) & importe_miles.eq(0)).sum())
    exactos_restantes = int(raw.loc[~mascara_copias_sobrantes].duplicated().sum())

    hash_original_despues = sha256_archivo(original_path)
    hash_entrada_despues = sha256_archivo(raw_path)
    validaciones = pd.DataFrame([
        {"comprobacion": "Filas y columnas originales", "resultado": f"{filas_originales} x {len(columnas_originales)}", "estado": "Cumple" if raw.shape == (541909, 8) else "Diferencia"},
        {"comprobacion": "Copias exactas identificadas", "resultado": f"{copias_duplicadas} en {grupos_duplicados} grupos", "estado": "Cumple" if copias_duplicadas == 5268 and grupos_duplicados == 4879 else "Diferencia"},
        {"comprobacion": "Copias exactas registradas para auditoría", "resultado": str(len(excluidos)), "estado": "Cumple" if len(excluidos) == copias_duplicadas else "Diferencia"},
        {"comprobacion": "Conciliación de filas", "resultado": f"original - excluidas - limpio = {filas_reconciliacion}", "estado": "Cumple" if filas_reconciliacion == 0 else "Diferencia"},
        {"comprobacion": "Duplicados exactos en filas conservadas antes de normalizar", "resultado": str(exactos_restantes), "estado": "Cumple" if exactos_restantes == 0 else "Diferencia"},
        {"comprobacion": "Conversiones de fechas/números", "resultado": f"{errores_fecha + errores_quantity + errores_price} fallos; {faltantes_fecha + faltantes_quantity + faltantes_price} faltantes", "estado": "Cumple" if errores_fecha + errores_quantity + errores_price + faltantes_fecha + faltantes_quantity + faltantes_price == 0 else "Diferencia"},
        {"comprobacion": "Precisión de precios", "resultado": f"{errores_precision} errores a milésimas GBP", "estado": "Cumple" if errores_precision == 0 else "Diferencia"},
        {"comprobacion": "Clasificación completa", "resultado": f"{int(normalizado['tipo_registro'].isna().sum())} sin etiqueta; {int(limpio['tipo_registro'].eq('caso_especial').sum())} casos especiales sin regla", "estado": "Cumple" if normalizado["tipo_registro"].notna().all() and int(limpio["tipo_registro"].eq("caso_especial").sum()) == 0 else "Diferencia"},
        {"comprobacion": "Conciliación de importes netos", "resultado": f"{reconciliacion_neta_miles / 1000:.3f} GBP", "estado": "Cumple" if reconciliacion_neta_miles == 0 else "Diferencia"},
        {"comprobacion": "Conciliación de importes positivos y negativos", "resultado": f"{reconciliacion_positiva_miles / 1000:.3f} GBP positivos; {reconciliacion_negativa_miles / 1000:.3f} GBP negativos", "estado": "Cumple" if reconciliacion_positiva_miles == reconciliacion_negativa_miles == 0 else "Diferencia"},
        {"comprobacion": "Conciliación de líneas con importe cero", "resultado": f"{reconciliacion_ceros} filas", "estado": "Cumple" if reconciliacion_ceros == 0 else "Diferencia"},
        {"comprobacion": "Cancelaciones exportadas", "resultado": f"{len(cancelaciones)}; todas conservadas", "estado": "Cumple" if len(cancelaciones) == int(limpio["es_cancelacion"].sum()) else "Diferencia"},
        {"comprobacion": "Exclusiones justificadas", "resultado": f"{len(excluidos)} copias exactas; ningún otro motivo", "estado": "Cumple" if excluidos["motivo_exclusion"].eq("copia exacta sobrante: coincidía en las ocho columnas originales").all() else "Diferencia"},
        {"comprobacion": "Trazabilidad de filas", "resultado": f"{len(limpio) + len(excluidos)} filas contabilizadas", "estado": "Cumple" if len(limpio) + len(excluidos) == filas_originales and limpio["fila_origen_excel"].is_unique and excluidos["fila_origen_excel"].is_unique else "Diferencia"},
        {"comprobacion": "Excel original/copia sin modificar", "resultado": f"original igual antes/después={hash_original_antes == hash_original_despues}; copia igual al original={hash_entrada_despues == hash_original_despues}", "estado": "Cumple" if hash_original_antes == hash_original_despues == hash_entrada_antes == hash_entrada_despues else "Diferencia"},
        {"comprobacion": "Colisiones posteriores a normalización", "resultado": f"{int(mascara_colision.sum())} filas conservadas y señaladas", "estado": "Informativa"},
    ])
    if validaciones["estado"].eq("Diferencia").any():
        display(validaciones)
        raise AssertionError("Una validación crítica no concilia; no se exportaron resultados.")

    # Los CSV se escriben después de las validaciones críticas.
    dataset_path = clean_dir / "online_retail_limpio.csv"
    cancel_path = clean_dir / "cancelaciones.csv"
    excluded_path = clean_dir / "registros_excluidos.csv"
    limpio.to_csv(dataset_path, index=False, encoding="utf-8-sig", date_format="%Y-%m-%d %H:%M:%S", float_format="%.3f")
    cancelaciones.to_csv(cancel_path, index=False, encoding="utf-8-sig", date_format="%Y-%m-%d %H:%M:%S", float_format="%.3f")
    excluidos.to_csv(excluded_path, index=False, encoding="utf-8-sig", date_format="%Y-%m-%d %H:%M:%S", float_format="%.3f")

    output_files = {
        "resumen_limpieza.csv": resumen_limpieza,
        "comparacion_registros.csv": comparacion,
        "resumen_tipos_registro.csv": resumen_tipos,
        "conciliacion_importes.csv": dinero,
        "decisiones_limpieza.csv": decisiones,
        "validaciones_etapa2.csv": validaciones,
        "colisiones_post_normalizacion.csv": colisiones,
        "identificadores_especiales.csv": tabla_identificadores_especiales,
    }
    for nombre, tabla in output_files.items():
        tabla.to_csv(output_dir / nombre, index=False, encoding="utf-8-sig")

    # Relectura ligera de los ficheros escritos para verificar filas de salida.
    limpio_escrito = pd.read_csv(dataset_path, usecols=["fila_origen_excel"])
    cancelaciones_escritas = pd.read_csv(cancel_path, usecols=["fila_origen_excel"])
    excluidos_escritos = pd.read_csv(excluded_path, usecols=["fila_origen_excel"])
    if len(limpio_escrito) != len(limpio) or len(cancelaciones_escritas) != len(cancelaciones) or len(excluidos_escritos) != len(excluidos):
        raise AssertionError("La cantidad de filas de algún CSV escrito no coincide con el DataFrame.")
    if sha256_archivo(original_path) != hash_original_antes:
        raise AssertionError("El Excel original cambió durante la etapa.")

    lineas_clasificacion = [
        f"- {fila.tipo_registro}: {int(fila.filas_despues):,} filas; neto {float(fila.importe_neto_gbp):,.3f} GBP."
        for fila in resumen_tipos.itertuples(index=False)
    ]
    lineas_dinero = [
        f"- {fila.conjunto}: {int(fila.filas):,} filas; importe neto {float(fila.importe_neto_gbp):,.3f} GBP; positivos {float(fila.importe_positivo_gbp):,.3f} GBP; negativos {float(fila.importe_negativo_gbp):,.3f} GBP."
        for fila in dinero.itertuples(index=False)
    ]
    lineas_ids_especiales = [
        f"- {fila.tipo_identificador} `{fila.identificador_normalizado}`: {int(fila.filas_conservadas):,} filas conservadas; descripciones: {fila.descripciones_observadas or 'sin descripción'}; tipo(s): {fila.tipos_registro}; neto {float(fila.importe_neto_gbp):,.3f} GBP."
        for fila in tabla_identificadores_especiales.itertuples(index=False)
    ]
    informe = [
        "# Informe de limpieza y preparación — ETAPA 2",
        "",
        f"Generado desde analysis/02_limpieza_preparacion.py el {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}.",
        "",
        "## Alcance",
        "",
        "Se leyó data/raw/Online Retail.xlsx en modo de solo lectura y se trabajó en copias pandas. No se hizo el análisis estadístico definitivo ni se generaron gráficos finales.",
        "",
        "## Reglas aplicadas",
        "",
        f"- Se compararon las ocho columnas originales antes de normalizar. Se conservaron las primeras apariciones y se excluyeron {copias_duplicadas:,} copias exactas sobrantes en {grupos_duplicados:,} grupos. Cada copia está en data/clean/registros_excluidos.csv con fila de Excel, grupo, fila conservada y motivo.",
        "- InvoiceNo, StockCode y CustomerID son texto en las salidas. Los valores numéricos se convirtieron sin ceros inventados; cadenas de identificador se recortaron y pasaron a mayúsculas.",
        f"- En la entrada, {int(descripcion_bordes.sum()):,} descripciones tenían espacios en los bordes; se recortaron {int((descripcion_bordes & ~mascara_copias_sobrantes).sum()):,} filas conservadas y {int((descripcion_bordes & mascara_copias_sobrantes).sum()):,} estaban en copias exactas excluidas. Se convirtió a texto una celda de Description originalmente numérica. Se mantuvieron sin imputar {int(limpio['Description'].isna().sum()):,} Description y {int(limpio['CustomerID'].isna().sum()):,} CustomerID faltantes.",
        f"- Fechas, cantidades y precios se convirtieron sin fallos. UnitPrice tiene precisión máxima de 0,001 GBP; la conciliación usa milésimas enteras para evitar errores de coma flotante.",
        f"- Las {int(mask_cancelacion.sum()):,} filas C se etiquetaron como cancelaciones y se conservaron; el archivo de cancelaciones es un subconjunto del dataset limpio.",
        f"- Las {int(mask_ajuste_deuda.sum()):,} filas A cuya descripción es Adjust bad debt se etiquetaron como ajustes comerciales, fuera de ventas normales.",
        f"- Las {int(mask_devolucion.sum()):,} cantidades negativas sin C se etiquetaron como devoluciones presuntas y se conservaron. Todas tienen UnitPrice cero; su importe de línea es cero y no permite inferir el importe de reembolso.",
        f"- Se conservaron {int(price.eq(0).sum()):,} filas con precio cero y {int(price.lt(0).sum()):,} con precio negativo; ninguna se eliminó por su precio.",
        "- Los valores extremos y los identificadores especiales se conservaron y etiquetaron. No se imputaron valores ni se recortaron extremos.",
        "",
        "## Conteo y trazabilidad",
        "",
        f"- Original: {filas_originales:,} filas.",
        f"- Copias exactas sobrantes excluidas y archivadas: {copias_duplicadas:,}.",
        f"- Dataset limpio: {len(limpio):,} filas.",
        f"- Conciliación: {filas_originales:,} = {len(limpio):,} + {copias_duplicadas:,}; diferencia {filas_reconciliacion}.",
        f"- Filas que reaparecen duplicadas tras normalizar: {int(mascara_colision.sum()):,}; se conservaron y están listadas en outputs/etapa2/colisiones_post_normalizacion.csv.",
        "",
        "## Clasificación conservada",
        "",
        *lineas_clasificacion,
        "",
        "## Identificadores especiales revisados",
        "",
        "Se inventariaron las facturas A y los StockCode compuestos solo por letras/espacios. Se conservaron; un código no numérico no se considera error por sí solo.",
        *lineas_ids_especiales,
        "",
        "## Conciliación de importes",
        "",
        "Importe de línea = Quantity × UnitPrice, en GBP. Las líneas se agrupan en incrementos de 0,001 GBP, que es la precisión máxima observada.",
        *lineas_dinero,
        "",
        f"Diferencias de conciliación: neto {reconciliacion_neta_miles / 1000:.3f} GBP; positivos {reconciliacion_positiva_miles / 1000:.3f} GBP; negativos {reconciliacion_negativa_miles / 1000:.3f} GBP; líneas de importe cero {reconciliacion_ceros}.",
        "",
        "## Validaciones",
        "",
        f"Validaciones críticas cumplidas: {int(validaciones['estado'].eq('Cumple').sum())}; diferencias: {int(validaciones['estado'].eq('Diferencia').sum())}.",
        f"SHA-256 original antes/después: {hash_original_antes} / {hash_original_despues}. Original y copia permanecen idénticos: {hash_original_antes == hash_original_despues == hash_entrada_despues}.",
        "",
        "## Archivos generados",
        "",
        "- data/clean/online_retail_limpio.csv",
        "- data/clean/cancelaciones.csv",
        "- data/clean/registros_excluidos.csv",
        *[f"- outputs/etapa2/{nombre}" for nombre in output_files],
        "- outputs/etapa2/informe_limpieza_etapa2.md",
        "",
        "No se generaron gráficos finales ni se inició la ETAPA 3.",
    ]
    report_path = output_dir / "informe_limpieza_etapa2.md"
    report_path.write_text(chr(10).join(informe) + chr(10), encoding="utf-8")

    print("Filas originales:", filas_originales)
    print("Copias exactas excluidas:", copias_duplicadas)
    print("Filas conservadas:", len(limpio))
    print("Cancelaciones en el dataset limpio:", len(cancelaciones))
    print("Importe neto original:", dinero_original["importe_neto_gbp"], "GBP")
    print("Importe neto excluido:", dinero_excluido["importe_neto_gbp"], "GBP")
    print("Importe neto limpio:", dinero_limpio["importe_neto_gbp"], "GBP")
    print("Diferencia monetaria:", moneda_gbp(reconciliacion_neta_miles), "GBP")
    print("Informe:", report_path)
    print("Errores de validación:", int(validaciones["estado"].eq("Diferencia").sum()))
    return {
        "filas_originales": filas_originales,
        "copias_excluidas": copias_duplicadas,
        "filas_limpias": len(limpio),
        "cancelaciones": len(cancelaciones),
        "importe_neto_original_gbp": dinero_original["importe_neto_gbp"],
        "importe_neto_excluido_gbp": dinero_excluido["importe_neto_gbp"],
        "importe_neto_limpio_gbp": dinero_limpio["importe_neto_gbp"],
        "diferencia_monetaria_gbp": moneda_gbp(reconciliacion_neta_miles),
        "diferencias_validacion": int(validaciones["estado"].eq("Diferencia").sum()),
    }


if __name__ == "__main__":
    ejecutar()

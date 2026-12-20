"""Análisis estadístico descriptivo reproducible de Online Retail (ETAPA 3)."""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "clean" / "online_retail_limpio.csv"
OUTPUT = ROOT / "outputs" / "etapa3"
CURRENCY = "GBP (£)"
EXPECTED_ROWS = 536_641
EXPECTED_COLUMNS = 19
EXPECTED_SHA256 = "6d2205b0882900f048d9c3d325366eae66cb29d5cccf5b132a7ee200f086075c"
EXPECTED_DATE_START = pd.Timestamp("2010-12-01 08:26:00")
EXPECTED_DATE_END = pd.Timestamp("2011-12-09 12:50:00")
EXPECTED_TYPES = {
    "venta_normal": 524_877,
    "cancelacion_C": 9_251,
    "devolucion_sin_prefijo_C": 1_336,
    "linea_precio_cero": 1_174,
    "ajuste_comercial_deuda": 3,
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def money_from_mills(value: int | float) -> float:
    return round(int(value) / 1000, 3)


def format_mode(value: object, variable: str) -> str:
    if variable in {"Quantity", "lineas", "unidades_netos"}:
        return str(int(value))
    return f"{float(value):.3f}"


def describe_series(
    series: pd.Series,
    *,
    variable: str,
    unidad: str,
    grupo: str,
) -> dict[str, object]:
    values = pd.to_numeric(series, errors="coerce").dropna().to_numpy(dtype="float64")
    modes = pd.Series(values).mode(dropna=True).to_list() if len(values) else []
    if not modes:
        mode_text = ""
    elif len(modes) <= 10:
        mode_text = " | ".join(format_mode(value, variable) for value in modes)
    else:
        first_modes = " | ".join(format_mode(value, variable) for value in modes[:10])
        mode_text = f"múltiple ({len(modes)} valores); primeros: {first_modes} | …"

    result: dict[str, object] = {
        "grupo": grupo,
        "variable": variable,
        "unidad": unidad,
        "n_registros": int(len(values)),
        "valores_faltantes": int(series.isna().sum()),
        "media": float(np.mean(values)) if len(values) else np.nan,
        "mediana": float(np.median(values)) if len(values) else np.nan,
        "moda": mode_text,
        "numero_de_modas": int(len(modes)),
        "minimo": float(np.min(values)) if len(values) else np.nan,
        "maximo": float(np.max(values)) if len(values) else np.nan,
        "rango": float(np.max(values) - np.min(values)) if len(values) else np.nan,
        "desviacion_estandar_muestral": float(np.std(values, ddof=1)) if len(values) > 1 else np.nan,
        "varianza_muestral": float(np.var(values, ddof=1)) if len(values) > 1 else np.nan,
        "p05": float(np.quantile(values, 0.05)) if len(values) else np.nan,
        "p25": float(np.quantile(values, 0.25)) if len(values) else np.nan,
        "p75": float(np.quantile(values, 0.75)) if len(values) else np.nan,
        "p95": float(np.quantile(values, 0.95)) if len(values) else np.nan,
    }
    return result


def describe_variables(data: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    numeric_variables = {
        "Quantity": "unidades por línea",
        "UnitPrice": CURRENCY + " por unidad",
        "importe_linea_gbp": CURRENCY + " por línea",
    }
    global_rows = [
        describe_series(data[column], variable=column, unidad=unit, grupo="todos_los_registros")
        for column, unit in numeric_variables.items()
    ]
    by_type_rows = []
    for record_type, group in data.groupby("tipo_registro", sort=True, observed=True):
        for column, unit in numeric_variables.items():
            by_type_rows.append(
                describe_series(group[column], variable=column, unidad=unit, grupo=str(record_type))
            )
    return pd.DataFrame(global_rows), pd.DataFrame(by_type_rows)


def summarize_dimensions(data: pd.DataFrame, dimensions: list[str]) -> pd.DataFrame:
    group_columns = dimensions + ["tipo_registro"]
    grouped = data.groupby(group_columns, dropna=False, observed=True, sort=True)
    result = grouped.agg(
        registros=("InvoiceNo", "size"),
        facturas_distintas=("InvoiceNo", "nunique"),
        unidades_positivas=("Quantity", lambda values: int(values[values.gt(0)].sum())),
        unidades_negativas_firmadas=("Quantity", lambda values: int(values[values.lt(0)].sum())),
        unidades_netos=("Quantity", "sum"),
        lineas_importe_positivo=("importe_miles_gbp", lambda values: int(values[values.gt(0)].count())),
        importe_positivo_bruto_miles=("importe_miles_gbp", lambda values: int(values[values.gt(0)].sum())),
        lineas_importe_negativo=("importe_miles_gbp", lambda values: int(values[values.lt(0)].count())),
        importe_negativo_firmado_miles=("importe_miles_gbp", lambda values: int(values[values.lt(0)].sum())),
        lineas_importe_cero=("importe_miles_gbp", lambda values: int(values.eq(0).sum())),
        importe_neto_miles=("importe_miles_gbp", "sum"),
    ).reset_index()
    for source_column, target_column in [
        ("importe_positivo_bruto_miles", "importe_positivo_bruto_gbp"),
        ("importe_negativo_firmado_miles", "importe_negativo_firmado_gbp"),
        ("importe_neto_miles", "importe_neto_gbp"),
    ]:
        result[target_column] = result[source_column].map(money_from_mills)
    return result.drop(
        columns=["importe_positivo_bruto_miles", "importe_negativo_firmado_miles", "importe_neto_miles"]
    )


def summarize_invoices(data: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    rows: list[dict[str, object]] = []
    for invoice, group in data.groupby("InvoiceNo", dropna=False, sort=True, observed=True):
        types = sorted(group["tipo_registro"].dropna().astype(str).unique().tolist())
        record_type = types[0] if len(types) == 1 else "mixta"
        amount_mills = group["importe_miles_gbp"]
        rows.append(
            {
                "InvoiceNo": invoice,
                "tipo_transaccion": record_type,
                "tipos_registro": " | ".join(types),
                "lineas": len(group),
                "fecha_inicio": group["InvoiceDate"].min(),
                "fecha_fin": group["InvoiceDate"].max(),
                "unidades_positivas": int(group.loc[group["Quantity"].gt(0), "Quantity"].sum()),
                "unidades_negativas_firmadas": int(group.loc[group["Quantity"].lt(0), "Quantity"].sum()),
                "unidades_netos": int(group["Quantity"].sum()),
                "lineas_importe_cero": int(amount_mills.eq(0).sum()),
                "importe_positivo_bruto_gbp": money_from_mills(amount_mills[amount_mills.gt(0)].sum()),
                "importe_negativo_firmado_gbp": money_from_mills(amount_mills[amount_mills.lt(0)].sum()),
                "importe_neto_gbp": money_from_mills(amount_mills.sum()),
            }
        )
    invoices = pd.DataFrame(rows)

    summary_rows: list[dict[str, object]] = []
    stats_rows: list[dict[str, object]] = []
    invoice_variables = {
        "lineas": "líneas por factura",
        "unidades_netos": "unidades netas por factura",
        "importe_positivo_bruto_gbp": CURRENCY + " por factura",
        "importe_negativo_firmado_gbp": CURRENCY + " por factura",
        "importe_neto_gbp": CURRENCY + " por factura",
    }
    for record_type, group in invoices.groupby("tipo_transaccion", sort=True, observed=True):
        summary_rows.append(
            {
                "tipo_transaccion": record_type,
                "facturas_distintas": int(group["InvoiceNo"].nunique()),
                "lineas_totales": int(group["lineas"].sum()),
                "media_lineas_por_factura": float(group["lineas"].mean()),
                "mediana_lineas_por_factura": float(group["lineas"].median()),
                "importe_positivo_bruto_total_gbp": round(float(group["importe_positivo_bruto_gbp"].sum()), 3),
                "importe_negativo_firmado_total_gbp": round(float(group["importe_negativo_firmado_gbp"].sum()), 3),
                "importe_neto_total_gbp": round(float(group["importe_neto_gbp"].sum()), 3),
            }
        )
        for column, unit in invoice_variables.items():
            stats_rows.append(
                describe_series(group[column], variable=column, unidad=unit, grupo=str(record_type))
            )
    return invoices, pd.DataFrame(summary_rows), pd.DataFrame(stats_rows)


def main() -> dict[str, object]:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    source_hash_before = sha256(SOURCE)
    if source_hash_before != EXPECTED_SHA256:
        raise AssertionError("El hash del dataset limpio no coincide con la copia aprobada en ETAPA 2.")

    string_columns = [
        "InvoiceNo", "StockCode", "Description", "CustomerID", "Country",
        "tipo_registro", "tipo_precio", "tipo_cantidad",
    ]
    data = pd.read_csv(SOURCE, dtype={column: "string" for column in string_columns})
    required_columns = {
        "fila_origen_excel", "InvoiceNo", "StockCode", "Description", "Quantity", "InvoiceDate",
        "UnitPrice", "CustomerID", "Country", "tipo_registro", "es_cancelacion",
        "es_devolucion_presunta_sin_C", "es_ajuste_comercial_deuda", "importe_linea_gbp",
    }
    missing_columns = sorted(required_columns.difference(data.columns))
    if missing_columns:
        raise ValueError(f"Faltan columnas requeridas en el dataset limpio: {missing_columns}")
    if data.shape != (EXPECTED_ROWS, EXPECTED_COLUMNS):
        raise AssertionError(f"Dimensiones distintas a ETAPA 2: {data.shape}.")
    clean_shape = data.shape

    data["InvoiceDate"] = pd.to_datetime(data["InvoiceDate"], errors="coerce")
    data["Quantity"] = pd.to_numeric(data["Quantity"], errors="coerce")
    data["UnitPrice"] = pd.to_numeric(data["UnitPrice"], errors="coerce")
    data["importe_linea_gbp"] = pd.to_numeric(data["importe_linea_gbp"], errors="coerce")
    if data[["InvoiceNo", "Quantity", "InvoiceDate", "UnitPrice", "importe_linea_gbp", "tipo_registro"]].isna().any().any():
        raise AssertionError("Hay faltantes en campos requeridos para el análisis descriptivo.")
    data["mes"] = data["InvoiceDate"].dt.to_period("M").astype("string")

    # La tabla limpia ya trae el importe de línea; se contrasta sin escribir sobre ella.
    calculated_mills = np.rint(
        data["Quantity"].to_numpy(dtype="float64")
        * data["UnitPrice"].to_numpy(dtype="float64")
        * 1000
    ).astype("int64")
    saved_mills = np.rint(data["importe_linea_gbp"].to_numpy(dtype="float64") * 1000).astype("int64")
    line_amount_mismatches = int(np.count_nonzero(calculated_mills != saved_mills))
    data["importe_miles_gbp"] = saved_mills

    baseline_counts = pd.read_csv(OUTPUT.parent / "etapa2" / "resumen_tipos_registro.csv")
    baseline_rows = pd.read_csv(OUTPUT.parent / "etapa2" / "resumen_limpieza.csv")
    baseline_money = pd.read_csv(OUTPUT.parent / "etapa2" / "conciliacion_importes.csv")
    counts_by_type = data.groupby("tipo_registro", observed=True).size().to_dict()
    amounts_by_type_mills = data.groupby("tipo_registro", observed=True)["importe_miles_gbp"].sum().to_dict()

    type_summary_rows = []
    for record_type, group in data.groupby("tipo_registro", sort=True, observed=True):
        amounts = group["importe_miles_gbp"]
        type_summary_rows.append(
            {
                "tipo_registro": record_type,
                "registros": len(group),
                "facturas_distintas": int(group["InvoiceNo"].nunique()),
                "unidades_positivas": int(group.loc[group["Quantity"].gt(0), "Quantity"].sum()),
                "unidades_negativas_firmadas": int(group.loc[group["Quantity"].lt(0), "Quantity"].sum()),
                "unidades_netos": int(group["Quantity"].sum()),
                "lineas_importe_positivo": int(amounts.gt(0).sum()),
                "importe_positivo_bruto_gbp": money_from_mills(amounts[amounts.gt(0)].sum()),
                "lineas_importe_negativo": int(amounts.lt(0).sum()),
                "importe_negativo_firmado_gbp": money_from_mills(amounts[amounts.lt(0)].sum()),
                "lineas_importe_cero": int(amounts.eq(0).sum()),
                "importe_neto_gbp": money_from_mills(amounts.sum()),
            }
        )
    type_summary = pd.DataFrame(type_summary_rows)

    stats_global, stats_by_type = describe_variables(data)
    by_country = summarize_dimensions(data, ["Country"])
    by_product = summarize_dimensions(data, ["StockCode"])
    by_month = summarize_dimensions(data, ["mes"])

    description_lookup_rows = []
    for stock_code, group in data.groupby("StockCode", dropna=False, sort=True, observed=True):
        descriptions = group["Description"].dropna()
        modes = descriptions.mode().sort_values().tolist() if len(descriptions) else []
        description_lookup_rows.append(
            {
                "StockCode": stock_code,
                "descripcion_representativa": modes[0] if modes else pd.NA,
                "descripciones_distintas_no_vacias": int(descriptions.nunique()),
            }
        )
    description_lookup = pd.DataFrame(description_lookup_rows)
    by_product = by_product.merge(description_lookup, on="StockCode", how="left", validate="many_to_one")

    invoices, invoice_summary, invoice_stats = summarize_invoices(data)

    # Validación de los conteos e importes aprobados en ETAPA 2.
    baseline_count_map = baseline_counts.set_index("tipo_registro")["filas_despues"].to_dict()
    baseline_amount_map = baseline_counts.set_index("tipo_registro")["importe_neto_gbp"].to_dict()
    baseline_type_counts_match = set(counts_by_type) == set(EXPECTED_TYPES) and all(
        int(counts_by_type.get(record_type, -1)) == int(baseline_count_map.get(record_type, -2))
        for record_type in EXPECTED_TYPES
    )
    baseline_type_amounts_match = all(
        int(amounts_by_type_mills.get(record_type, -1))
        == int(round(float(baseline_amount_map.get(record_type, np.nan)) * 1000))
        for record_type in EXPECTED_TYPES
    )
    baseline_clean_rows = int(
        baseline_rows.loc[baseline_rows["control"].eq("Filas totales"), "despues"].iloc[0]
    )
    baseline_clean_net = int(
        round(
            float(
                baseline_money.loc[
                    baseline_money["conjunto"].eq("Dataset limpio conservado"), "importe_neto_gbp"
                ].iloc[0]
            )
            * 1000
        )
    )

    def group_reconciles(table: pd.DataFrame) -> tuple[bool, int, int]:
        records_match = int(table["registros"].sum()) == len(data)
        amount_mills = int(np.rint(table["importe_neto_gbp"].to_numpy(dtype="float64") * 1000).sum())
        positive_mills = int(np.rint(table["importe_positivo_bruto_gbp"].to_numpy(dtype="float64") * 1000).sum())
        negative_mills = int(np.rint(table["importe_negativo_firmado_gbp"].to_numpy(dtype="float64") * 1000).sum())
        source_mills = int(data["importe_miles_gbp"].sum())
        source_positive_mills = int(data.loc[data["importe_miles_gbp"].gt(0), "importe_miles_gbp"].sum())
        source_negative_mills = int(data.loc[data["importe_miles_gbp"].lt(0), "importe_miles_gbp"].sum())
        agrees = records_match and amount_mills == source_mills and positive_mills == source_positive_mills and negative_mills == source_negative_mills
        return agrees, int(table["registros"].sum()), amount_mills

    country_ok, country_rows, country_mills = group_reconciles(by_country)
    product_ok, product_rows, product_mills = group_reconciles(by_product)
    month_ok, month_rows, month_mills = group_reconciles(by_month)
    invoice_rows = int(invoices["lineas"].sum())
    invoice_mills = int(np.rint(invoices["importe_neto_gbp"].to_numpy(dtype="float64") * 1000).sum())
    total_mills = int(data["importe_miles_gbp"].sum())
    invoice_ok = invoice_rows == len(data) and invoice_mills == total_mills

    source_hash_after = sha256(SOURCE)
    dates_match = data["InvoiceDate"].min() == EXPECTED_DATE_START and data["InvoiceDate"].max() == EXPECTED_DATE_END
    validaciones = pd.DataFrame(
        [
            {"comprobacion": "Dataset limpio coincide con dimensiones aprobadas", "resultado": f"{clean_shape[0]} x {clean_shape[1]} en disco", "estado": "Cumple" if clean_shape == (EXPECTED_ROWS, EXPECTED_COLUMNS) else "Diferencia"},
            {"comprobacion": "Conteos por tipo coinciden con ETAPA 2", "resultado": str(baseline_type_counts_match), "estado": "Cumple" if baseline_type_counts_match else "Diferencia"},
            {"comprobacion": "Importes netos por tipo coinciden con ETAPA 2", "resultado": str(baseline_type_amounts_match), "estado": "Cumple" if baseline_type_amounts_match else "Diferencia"},
            {"comprobacion": "Filas limpias coinciden con resumen ETAPA 2", "resultado": f"{len(data)} vs {baseline_clean_rows}", "estado": "Cumple" if len(data) == baseline_clean_rows else "Diferencia"},
            {"comprobacion": "Importe neto limpio coincide con ETAPA 2", "resultado": f"{money_from_mills(total_mills):.3f} vs {money_from_mills(baseline_clean_net):.3f} GBP", "estado": "Cumple" if total_mills == baseline_clean_net else "Diferencia"},
            {"comprobacion": "Recalculo Quantity x UnitPrice vs importe de línea guardado", "resultado": f"{line_amount_mismatches} diferencias a 0,001 GBP", "estado": "Cumple" if line_amount_mismatches == 0 else "Diferencia"},
            {"comprobacion": "Suma por país concilia registros e importes", "resultado": f"{country_rows} registros; {money_from_mills(country_mills):.3f} GBP", "estado": "Cumple" if country_ok else "Diferencia"},
            {"comprobacion": "Suma por producto concilia registros e importes", "resultado": f"{product_rows} registros; {money_from_mills(product_mills):.3f} GBP", "estado": "Cumple" if product_ok else "Diferencia"},
            {"comprobacion": "Suma por mes concilia registros e importes", "resultado": f"{month_rows} registros; {money_from_mills(month_mills):.3f} GBP", "estado": "Cumple" if month_ok else "Diferencia"},
            {"comprobacion": "Agrupación por factura concilia líneas e importes", "resultado": f"{invoice_rows} líneas; {money_from_mills(invoice_mills):.3f} GBP en {invoices['InvoiceNo'].nunique()} facturas", "estado": "Cumple" if invoice_ok else "Diferencia"},
            {"comprobacion": "Fechas interpretables y en periodo esperado", "resultado": f"{data['InvoiceDate'].min()} a {data['InvoiceDate'].max()}; {int(data['InvoiceDate'].isna().sum())} faltantes/no interpretables", "estado": "Cumple" if data['InvoiceDate'].notna().all() and dates_match else "Diferencia"},
            {"comprobacion": "Dataset limpio sin modificaciones", "resultado": f"hash antes={source_hash_before}; hash después={source_hash_after}", "estado": "Cumple" if source_hash_before == source_hash_after else "Diferencia"},
            {"comprobacion": "Facturas con más de un tipo de registro", "resultado": str(int((invoices['tipo_transaccion'] == 'mixta').sum())), "estado": "Informativa"},
        ]
    )
    if validaciones["estado"].eq("Diferencia").any():
        validaciones.to_csv(OUTPUT / "validaciones_etapa3.csv", index=False, encoding="utf-8-sig")
        raise AssertionError("Falló una validación de ETAPA 3; revise outputs/etapa3/validaciones_etapa3.csv.")

    # Rankings descriptivos auxiliares para el informe, limitados a ventas normales.
    normal = type_summary[type_summary["tipo_registro"].eq("venta_normal")]
    country_normal = by_country[by_country["tipo_registro"].eq("venta_normal")].sort_values(
        "importe_positivo_bruto_gbp", ascending=False
    )
    product_normal = by_product[by_product["tipo_registro"].eq("venta_normal")].sort_values(
        "importe_positivo_bruto_gbp", ascending=False
    )
    month_normal = by_month[by_month["tipo_registro"].eq("venta_normal")].sort_values(
        "importe_neto_gbp", ascending=False
    )

    outputs = {
        "perfil_dataset_limpio.csv": pd.DataFrame(
            [
                {"variable": column, "tipo_pandas": str(data[column].dtype), "faltantes": int(data[column].isna().sum()), "valores_distintos": int(data[column].nunique(dropna=True))}
                for column in data.columns if column not in {"importe_miles_gbp", "mes"}
            ]
        ),
        "estadisticos_variables_numericas.csv": stats_global,
        "estadisticos_variables_por_tipo.csv": stats_by_type,
        "resumen_registros_por_tipo.csv": type_summary,
        "ventas_por_pais_y_tipo.csv": by_country,
        "ventas_por_producto_y_tipo.csv": by_product,
        "ventas_por_mes_y_tipo.csv": by_month,
        "resumen_facturas.csv": invoices,
        "resumen_facturas_por_tipo.csv": invoice_summary,
        "estadisticos_facturas_por_tipo.csv": invoice_stats,
        "validaciones_etapa3.csv": validaciones,
    }
    for filename, table in outputs.items():
        table.to_csv(OUTPUT / filename, index=False, encoding="utf-8-sig", float_format="%.6f", date_format="%Y-%m-%d %H:%M:%S")

    net_gbp = money_from_mills(total_mills)
    positive_gbp = money_from_mills(int(data.loc[data["importe_miles_gbp"].gt(0), "importe_miles_gbp"].sum()))
    negative_gbp = money_from_mills(int(data.loc[data["importe_miles_gbp"].lt(0), "importe_miles_gbp"].sum()))
    normal_gbp = float(normal["importe_positivo_bruto_gbp"].iloc[0])
    normal_rows = int(normal["registros"].iloc[0])
    normal_invoices = int(normal["facturas_distintas"].iloc[0])
    normal_quantity = int(normal["unidades_netos"].iloc[0])
    cancellation = type_summary[type_summary["tipo_registro"].eq("cancelacion_C")].iloc[0]
    returns = type_summary[type_summary["tipo_registro"].eq("devolucion_sin_prefijo_C")].iloc[0]
    adjustment = type_summary[type_summary["tipo_registro"].eq("ajuste_comercial_deuda")].iloc[0]
    quantity_stats = stats_global[stats_global["variable"].eq("Quantity")].iloc[0]
    price_stats = stats_global[stats_global["variable"].eq("UnitPrice")].iloc[0]
    line_stats = stats_global[stats_global["variable"].eq("importe_linea_gbp")].iloc[0]
    invoice_net_stats = invoice_stats[
        invoice_stats["variable"].eq("importe_neto_gbp") & invoice_stats["grupo"].eq("venta_normal")
    ].iloc[0]
    top_country = country_normal.iloc[0]
    top_product = product_normal.iloc[0]
    top_month = month_normal.iloc[0]
    distinct_invoices = int(data["InvoiceNo"].nunique())
    invoice_mixed_count = int((invoices["tipo_transaccion"] == "mixta").sum())

    report_lines = [
        "# Informe de análisis estadístico descriptivo — ETAPA 3",
        "",
        "Generado reproduciblemente desde `data/clean/online_retail_limpio.csv` por `analysis/03_analisis_descriptivo.py`.",
        "",
        "## Alcance y definiciones",
        "",
        f"Se analizaron {len(data):,} líneas limpias, del {data['InvoiceDate'].min():%Y-%m-%d} al {data['InvoiceDate'].max():%Y-%m-%d}. El dataset fuente no se modificó. Todas las cifras monetarias están en libras esterlinas ({CURRENCY}).",
        "`registros` cuenta líneas; `facturas_distintas` cuenta identificadores de factura. `importe_positivo_bruto_gbp` suma solo importes de línea positivos; `importe_negativo_firmado_gbp` conserva el signo negativo; `importe_neto_gbp` es la suma de ambos y los ceros.",
        "Las facturas `C`, devoluciones presuntas y ajustes comerciales se resumen por sus etiquetas aprobadas en ETAPA 2. Los análisis de país, producto y mes incluyen una fila por tipo de registro para no mezclar ventas normales y excepciones.",
        "Las desviaciones estándar y varianzas de las tablas son muestrales (`ddof=1`). Los percentiles se calculan con el método lineal de NumPy/pandas. La moda muestra todos los valores modales hasta 10; si hay más, indica cuántos y presenta los primeros 10.",
        "",
        "## Comprobación de fuente",
        "",
        f"Dimensiones: {EXPECTED_ROWS:,} × {EXPECTED_COLUMNS} columnas en disco. Para calcular agrupaciones se añadieron en memoria, sin guardarlas en el dataset, las variables auxiliares mes e importe en milésimas. Facturas distintas: {distinct_invoices:,}. El importe de línea guardado coincide con `Quantity × UnitPrice` a 0,001 GBP en {len(data):,} líneas.",
        f"Hash SHA-256 antes/después de la lectura: `{source_hash_before}` / `{source_hash_after}`.",
        "",
        "## Resultados globales",
        "",
        f"- Venta normal: {normal_rows:,} líneas, {normal_invoices:,} facturas distintas y {normal_quantity:,} unidades netas; importe positivo de {normal_gbp:,.3f} GBP.",
        f"- Cancelaciones `C`: {int(cancellation['registros']):,} líneas, {int(cancellation['facturas_distintas']):,} facturas distintas; importe neto {float(cancellation['importe_neto_gbp']):,.3f} GBP.",
        f"- Devoluciones presuntas sin `C`: {int(returns['registros']):,} líneas, {int(returns['facturas_distintas']):,} facturas distintas; importe neto {float(returns['importe_neto_gbp']):,.3f} GBP. El valor cero no permite inferir el importe de reembolso.",
        f"- Ajustes comerciales de deuda: {int(adjustment['registros']):,} líneas en {int(adjustment['facturas_distintas']):,} facturas; neto {float(adjustment['importe_neto_gbp']):,.3f} GBP. Se muestran separados de las ventas normales.",
        f"- Todos los tipos juntos: importes positivos {positive_gbp:,.3f} GBP, negativos firmados {negative_gbp:,.3f} GBP y neto {net_gbp:,.3f} GBP.",
        "",
        "### Estadísticos numéricos globales",
        "",
        f"- `Quantity`: media {float(quantity_stats['media']):,.3f}, mediana {float(quantity_stats['mediana']):,.3f}, moda(s) {quantity_stats['moda']}, rango {float(quantity_stats['minimo']):,.0f} a {float(quantity_stats['maximo']):,.0f} unidades; desviación estándar muestral {float(quantity_stats['desviacion_estandar_muestral']):,.3f} y varianza muestral {float(quantity_stats['varianza_muestral']):,.3f} unidades².",
        f"- `UnitPrice`: media {float(price_stats['media']):,.3f}, mediana {float(price_stats['mediana']):,.3f}, moda(s) {price_stats['moda']}, rango {float(price_stats['minimo']):,.3f} a {float(price_stats['maximo']):,.3f} GBP por unidad; desviación estándar muestral {float(price_stats['desviacion_estandar_muestral']):,.3f} y varianza muestral {float(price_stats['varianza_muestral']):,.3f} (GBP/unidad)².",
        f"- Importe de línea: media {float(line_stats['media']):,.3f}, mediana {float(line_stats['mediana']):,.3f}, moda(s) {line_stats['moda']}, rango {float(line_stats['minimo']):,.3f} a {float(line_stats['maximo']):,.3f} GBP por línea; desviación estándar muestral {float(line_stats['desviacion_estandar_muestral']):,.3f} y varianza muestral {float(line_stats['varianza_muestral']):,.3f} GBP².",
        "La tabla CSV incluye también cantidad de registros, varianza y desviación estándar muestrales, cuartiles y percentiles para estas variables, tanto globalmente como por tipo de registro.",
        "",
        "## País, producto y periodo",
        "",
        f"Entre las ventas normales, el país con mayor importe positivo es {top_country['Country']}: {float(top_country['importe_positivo_bruto_gbp']):,.3f} GBP en {int(top_country['registros']):,} líneas y {int(top_country['facturas_distintas']):,} facturas distintas.",
        f"El código (`StockCode`) con mayor importe positivo en ventas normales es {top_product['StockCode']} — {top_product['descripcion_representativa']}: {float(top_product['importe_positivo_bruto_gbp']):,.3f} GBP en {int(top_product['registros']):,} líneas y {int(top_product['facturas_distintas']):,} facturas distintas. `DOT` corresponde a DOTCOM POSTAGE, un servicio de envío, no a un artículo físico.",
        f"El mes con mayor importe neto de ventas normales es {top_month['mes']}: {float(top_month['importe_neto_gbp']):,.3f} GBP en {int(top_month['registros']):,} líneas y {int(top_month['facturas_distintas']):,} facturas distintas.",
        "Estos resúmenes se presentan también para cancelaciones, devoluciones presuntas, líneas de precio cero y ajustes. Los conteos por producto se solapan entre productos porque una factura puede contener varias referencias.",
        "",
        "## Facturas y distribución de importes",
        "",
        f"Las {distinct_invoices:,} facturas se resumieron a nivel de identificador, con líneas, unidades e importes positivos, negativos y netos. Las facturas mixtas (con más de una etiqueta `tipo_registro`) son {invoice_mixed_count:,}; las 53 combinan líneas `venta_normal` y `linea_precio_cero`. Por eso, los conteos de facturas distintas en tablas por tipo de línea pueden solaparse; `resumen_facturas_por_tipo.csv` las clasifica una sola vez como `mixta`.",
        f"Para facturas de venta normal, el importe neto mediano por factura es {float(invoice_net_stats['mediana']):,.3f} GBP; media {float(invoice_net_stats['media']):,.3f} GBP, mínimo {float(invoice_net_stats['minimo']):,.3f} y máximo {float(invoice_net_stats['maximo']):,.3f} GBP. La tabla de estadísticos de factura añade percentiles y medidas por tipo de transacción.",
        "",
        "## Validaciones y límites",
        "",
        f"Validaciones críticas cumplidas: {int(validaciones['estado'].eq('Cumple').sum())}; diferencias: {int(validaciones['estado'].eq('Diferencia').sum())}. Los resúmenes por país, producto, mes y factura concilian con las filas y los importes del dataset limpio.",
        "Este informe es descriptivo de las transacciones observadas. No establece causalidad ni predice ventas. Las devoluciones presuntas sin `C` tienen precio cero, y por tanto no permiten recuperar un importe de reembolso. No se generaron visualizaciones finales en esta etapa.",
        "",
        "## Archivos generados",
        "",
        *[f"- `outputs/etapa3/{name}`" for name in outputs],
        "- `analysis/03_analisis_descriptivo.py`",
        "- `analysis/03_analisis_descriptivo.ipynb`",
        "",
        "La ETAPA 4 (visualización) queda pendiente de autorización expresa.",
    ]
    report_path = OUTPUT / "informe_analisis_descriptivo.md"
    report_path.write_text("\n".join(report_lines) + "\n", encoding="utf-8")

    print("Fuente limpia:", SOURCE)
    print("Dimensiones:", data.shape[0], "x", EXPECTED_COLUMNS, "(en disco)")
    print("Filas por tipo:", counts_by_type)
    print("Facturas distintas:", distinct_invoices)
    print("Importes positivos/negativos/neto:", positive_gbp, negative_gbp, net_gbp, CURRENCY)
    print("Validaciones críticas cumplidas:", int(validaciones["estado"].eq("Cumple").sum()))
    print("Diferencias:", int(validaciones["estado"].eq("Diferencia").sum()))
    print("Informe:", report_path)
    return {
        "filas": len(data),
        "facturas": distinct_invoices,
        "importe_neto_gbp": net_gbp,
        "validaciones_cumplidas": int(validaciones["estado"].eq("Cumple").sum()),
        "diferencias": int(validaciones["estado"].eq("Diferencia").sum()),
    }


if __name__ == "__main__":
    main()

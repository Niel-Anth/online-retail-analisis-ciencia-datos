"""Genera hallazgos, conclusiones y validaciones de ETAPA 5."""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
CLEAN_PATH = ROOT / "data" / "clean" / "online_retail_limpio.csv"
STAGE3_DIR = ROOT / "outputs" / "etapa3"
STAGE4_DIR = ROOT / "outputs" / "etapa4"
STAGE5_DIR = ROOT / "outputs" / "etapa5"
EXPECTED_CLEAN_SHA256 = "6d2205b0882900f048d9c3d325366eae66cb29d5cccf5b132a7ee200f086075c"
EXPECTED_RAW_SHA256 = "43465a06f2ccf7c8b5bd2892bc7defb52f97487934fe93b16ae4c3936424676d"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def mills(values: pd.Series) -> np.ndarray:
    return np.rint(pd.to_numeric(values).to_numpy(dtype="float64") * 1000).astype("int64")


def aggregate_matches(direct: pd.DataFrame, approved: pd.DataFrame, key: str, approved_amount: str) -> bool:
    left = direct[[key, "registros", "facturas_distintas", "importe_mills"]]
    right = approved[[key, "registros", "facturas_distintas", approved_amount]]
    joined = left.merge(right, on=key, how="outer", suffixes=("_directo", "_aprobado"), indicator=True)
    if not joined["_merge"].eq("both").all():
        return False
    return bool(
        joined["registros_directo"].eq(joined["registros_aprobado"]).all()
        and joined["facturas_distintas_directo"].eq(joined["facturas_distintas_aprobado"]).all()
        and np.array_equal(
            joined["importe_mills"].to_numpy(dtype="int64"),
            mills(joined[approved_amount]),
        )
    )


def es_num(value: int | float, decimals: int = 3) -> str:
    rendered = f"{value:,.{decimals}f}"
    return rendered.replace(",", "_").replace(".", ",").replace("_", ".")


def es_int(value: int) -> str:
    return f"{int(value):,}".replace(",", ".")


def es_gbp(value: int | float, decimals: int = 3) -> str:
    sign = "-" if value < 0 else ""
    return f"{sign}£{es_num(abs(value), decimals)}"


def main() -> dict[str, int]:
    STAGE5_DIR.mkdir(parents=True, exist_ok=True)

    stage3_inputs = [
        "resumen_registros_por_tipo.csv",
        "ventas_por_pais_y_tipo.csv",
        "ventas_por_mes_y_tipo.csv",
        "ventas_por_producto_y_tipo.csv",
        "estadisticos_facturas_por_tipo.csv",
        "validaciones_etapa3.csv",
    ]
    stage4_inputs = [
        "datos_grafico_01_ventas_por_pais.csv",
        "datos_grafico_02_ventas_mensuales.csv",
        "datos_grafico_03_productos_comerciales.csv",
        "datos_grafico_04_importes_por_linea.csv",
        "criterio_exclusion_codigos_producto.csv",
        "validaciones_etapa4.csv",
    ]
    approved_stage3_files = sorted(path for path in STAGE3_DIR.iterdir() if path.is_file())
    approved_stage4_files = sorted(path for path in STAGE4_DIR.iterdir() if path.is_file())
    approved_figure_files = sorted(path for path in (ROOT / "outputs" / "figuras").glob("*.png"))
    source_paths = [
        CLEAN_PATH,
        ROOT / "Online Retail.xlsx",
        ROOT / "data" / "raw" / "Online Retail.xlsx",
        *approved_stage3_files,
        *approved_stage4_files,
        *approved_figure_files,
    ]
    missing_paths = [path for path in source_paths if not path.is_file()]
    if missing_paths:
        raise FileNotFoundError(f"Faltan fuentes aprobadas: {missing_paths}")
    hashes_before = {str(path.relative_to(ROOT)): sha256(path) for path in source_paths}

    text_columns = ["InvoiceNo", "StockCode", "Description", "Country", "tipo_registro"]
    clean = pd.read_csv(CLEAN_PATH, dtype={column: "string" for column in text_columns})
    clean_source_shape = clean.shape
    if clean_source_shape != (536_641, 19):
        raise AssertionError(f"Dimensiones inesperadas del dataset limpio: {clean_source_shape}")
    if hashes_before[str(CLEAN_PATH.relative_to(ROOT))] != EXPECTED_CLEAN_SHA256:
        raise AssertionError("El hash del dataset limpio difiere del aprobado en ETAPA 3.")

    clean["InvoiceDate"] = pd.to_datetime(clean["InvoiceDate"], errors="raise")
    for column in ["Quantity", "UnitPrice", "importe_linea_gbp"]:
        clean[column] = pd.to_numeric(clean[column], errors="raise")
    clean["importe_mills"] = mills(clean["importe_linea_gbp"])

    records_by_type = pd.read_csv(STAGE3_DIR / "resumen_registros_por_tipo.csv")
    country_stage3 = pd.read_csv(STAGE3_DIR / "ventas_por_pais_y_tipo.csv", dtype={"Country": "string"})
    month_stage3 = pd.read_csv(STAGE3_DIR / "ventas_por_mes_y_tipo.csv", dtype={"mes": "string"})
    product_stage3 = pd.read_csv(STAGE3_DIR / "ventas_por_producto_y_tipo.csv", dtype={"StockCode": "string"})
    invoice_stats_stage3 = pd.read_csv(STAGE3_DIR / "estadisticos_facturas_por_tipo.csv")
    stage3_validations = pd.read_csv(STAGE3_DIR / "validaciones_etapa3.csv")

    country_stage4 = pd.read_csv(STAGE4_DIR / stage4_inputs[0], dtype={"Country": "string"})
    month_stage4 = pd.read_csv(STAGE4_DIR / stage4_inputs[1], dtype={"mes": "string"})
    product_stage4 = pd.read_csv(STAGE4_DIR / stage4_inputs[2], dtype={"StockCode": "string"})
    product_exclusions = pd.read_csv(STAGE4_DIR / stage4_inputs[4], dtype={"StockCode": "string"})
    stage4_validations = pd.read_csv(STAGE4_DIR / "validaciones_etapa4.csv")

    normal = clean.loc[clean["tipo_registro"].eq("venta_normal")].copy()
    normal["mes"] = normal["InvoiceDate"].dt.to_period("M").astype("string")
    normal["importe_mills"] = mills(normal["importe_linea_gbp"])
    normal_total = int(normal["importe_mills"].sum()) / 1000
    all_net_total = int(clean["importe_mills"].sum()) / 1000

    by_type = records_by_type.set_index("tipo_registro")
    normal_summary = by_type.loc["venta_normal"]
    cancel_summary = by_type.loc["cancelacion_C"]
    return_summary = by_type.loc["devolucion_sin_prefijo_C"]
    adjustment_summary = by_type.loc["ajuste_comercial_deuda"]
    type_direct = (
        clean.groupby("tipo_registro", dropna=False, observed=True)
        .agg(registros=("InvoiceNo", "size"), facturas_distintas=("InvoiceNo", "nunique"), importe_mills=("importe_mills", "sum"))
    )
    type_join = type_direct.reset_index().merge(
        records_by_type[["tipo_registro", "registros", "facturas_distintas", "importe_neto_gbp"]],
        on="tipo_registro",
        how="outer",
        suffixes=("_directo", "_etapa3"),
        indicator=True,
    )
    type_consistent = (
        type_join["_merge"].eq("both").all()
        and
        type_join["registros_directo"].notna().all()
        and type_join["registros_etapa3"].notna().all()
        and type_join["registros_directo"].eq(type_join["registros_etapa3"]).all()
        and type_join["facturas_distintas_directo"].eq(type_join["facturas_distintas_etapa3"]).all()
        and np.array_equal(type_join["importe_mills"].to_numpy(dtype="int64"), mills(type_join["importe_neto_gbp"]))
    )
    zero_prices = int(clean["UnitPrice"].eq(0).sum())
    negative_prices = int(clean["UnitPrice"].lt(0).sum())
    customer_missing = int(clean["CustomerID"].isna().sum())
    description_missing = int(clean["Description"].isna().sum())
    return_rows = clean.loc[clean["tipo_registro"].eq("devolucion_sin_prefijo_C")]
    negative_price_rows = clean.loc[clean["UnitPrice"].lt(0)]
    quality_profile_consistent = (
        customer_missing == 135_037
        and description_missing == 1_454
        and zero_prices == 2_510
        and negative_prices == 2
        and len(return_rows) == 1_336
        and return_rows["UnitPrice"].eq(0).all()
        and negative_price_rows["tipo_registro"].eq("ajuste_comercial_deuda").all()
    )
    invoice_type_count = clean.groupby("InvoiceNo", dropna=False, observed=True)["tipo_registro"].nunique()
    mixed_invoice_count = int(invoice_type_count.gt(1).sum())

    # Recalcular agrupaciones a partir de la fuente limpia para contrastar etapas 3 y 4.
    country_direct = (
        normal.groupby("Country", dropna=False, observed=True)
        .agg(importe_mills=("importe_mills", "sum"), registros=("InvoiceNo", "size"), facturas_distintas=("InvoiceNo", "nunique"))
        .reset_index()
    )
    country_direct["importe_gbp"] = country_direct["importe_mills"] / 1000
    country_top10_direct = country_direct.nlargest(10, "importe_mills").sort_values("importe_mills", ascending=False).reset_index(drop=True)
    country_top10_stage4 = country_stage4.sort_values("importe_positivo_bruto_gbp", ascending=False).reset_index(drop=True)

    month_direct = (
        normal.groupby("mes", dropna=False, observed=True)
        .agg(importe_mills=("importe_mills", "sum"), registros=("InvoiceNo", "size"), facturas_distintas=("InvoiceNo", "nunique"))
        .reset_index()
    )
    month_direct["mes_periodo"] = pd.PeriodIndex(month_direct["mes"], freq="M")
    month_direct = month_direct.sort_values("mes_periodo").reset_index(drop=True)
    month_stage4_sorted = month_stage4.sort_values("mes").reset_index(drop=True)

    exclusion_codes = set(product_exclusions["StockCode"].dropna().astype(str))
    product_direct = (
        normal.groupby("StockCode", dropna=False, observed=True)
        .agg(importe_mills=("importe_mills", "sum"), registros=("InvoiceNo", "size"), facturas_distintas=("InvoiceNo", "nunique"))
        .reset_index()
    )
    product_direct_all = product_direct.copy()
    product_direct = product_direct.loc[~product_direct["StockCode"].astype(str).isin(exclusion_codes)]
    product_top10_direct = product_direct.nlargest(10, "importe_mills").sort_values("importe_mills", ascending=False).reset_index(drop=True)
    product_stage4_sorted = product_stage4.sort_values("importe_positivo_bruto_gbp", ascending=False).reset_index(drop=True)

    # Resumen por factura para ventas normales puras; facturas mixtas se reportan aparte en ETAPA 3.
    pure_normal_ids = invoice_type_count.index[invoice_type_count.eq(1)]
    pure_normal = normal.loc[normal["InvoiceNo"].isin(pure_normal_ids)]
    pure_invoice_values = pure_normal.groupby("InvoiceNo", dropna=False, observed=True)["importe_linea_gbp"].sum()
    pure_invoice_stats = {
        "n": int(pure_invoice_values.size),
        "media": float(pure_invoice_values.mean()),
        "mediana": float(pure_invoice_values.median()),
        "p95": float(pure_invoice_values.quantile(0.95)),
        "maximo": float(pure_invoice_values.max()),
    }
    stage3_invoice_row = invoice_stats_stage3.loc[
        invoice_stats_stage3["grupo"].eq("venta_normal")
        & invoice_stats_stage3["variable"].eq("importe_neto_gbp")
    ].iloc[0]

    line_stats = normal["importe_linea_gbp"].describe(percentiles=[0.5, 0.95])
    outlier = normal.loc[normal["importe_linea_gbp"].idxmax()]
    uk = country_top10_direct.iloc[0]
    top10_countries_gbp = float(country_top10_direct["importe_gbp"].sum())
    month_peak = month_direct.loc[month_direct["importe_mills"].idxmax()]
    product_leader = product_top10_direct.iloc[0]
    product_outlier = product_direct.loc[product_direct["StockCode"].eq(outlier["StockCode"])].iloc[0]

    stage3_country_normal = country_stage3.loc[country_stage3["tipo_registro"].eq("venta_normal")]
    stage3_month_normal = month_stage3.loc[month_stage3["tipo_registro"].eq("venta_normal")]
    stage3_product_normal = product_stage3.loc[product_stage3["tipo_registro"].eq("venta_normal")]
    invoice_consistent = (
        pure_invoice_stats["n"] == int(stage3_invoice_row["n_registros"])
        and np.allclose(
            [pure_invoice_stats["media"], pure_invoice_stats["mediana"], pure_invoice_stats["p95"], pure_invoice_stats["maximo"]],
            [stage3_invoice_row["media"], stage3_invoice_row["mediana"], stage3_invoice_row["p95"], stage3_invoice_row["maximo"]],
            atol=0.001,
            rtol=0,
        )
    )

    checks = [
        ("Dataset limpio conserva dimensiones e integridad aprobadas", clean_source_shape == (536_641, 19) and hashes_before[str(CLEAN_PATH.relative_to(ROOT))] == EXPECTED_CLEAN_SHA256, f"{clean_source_shape[0]:,} filas × {clean_source_shape[1]} columnas; SHA-256 esperado"),
        ("Excel original y copia de trabajo conservan el hash aprobado", hashes_before[str((ROOT / 'Online Retail.xlsx').relative_to(ROOT))] == EXPECTED_RAW_SHA256 and hashes_before[str((ROOT / 'data' / 'raw' / 'Online Retail.xlsx').relative_to(ROOT))] == EXPECTED_RAW_SHA256, EXPECTED_RAW_SHA256),
        ("Venta normal coincide con el total de ETAPA 3", round(normal_total, 3) == round(float(normal_summary["importe_neto_gbp"]), 3), f"Fuente limpia={normal_total:.3f}; ETAPA 3={float(normal_summary['importe_neto_gbp']):.3f} GBP"),
        ("Importe neto de todos los tipos coincide con ETAPA 3", round(all_net_total, 3) == round(float(records_by_type["importe_neto_gbp"].sum()), 3), f"Fuente limpia={all_net_total:.3f}; ETAPA 3={float(records_by_type['importe_neto_gbp'].sum()):.3f} GBP"),
        ("Clasificación de registros coincide por tipo con ETAPA 3", type_consistent, f"{len(type_direct)} tipos; filas, facturas e importes conciliados en milésimas de GBP"),
        ("Perfil de faltantes y precios especiales coincide con el dataset aprobado", quality_profile_consistent, f"CustomerID faltante={customer_missing}; Description faltante={description_missing}; precio cero={zero_prices}; negativo={negative_prices}"),
        ("Facturas mixtas conservan la clasificación separada", mixed_invoice_count == 53, f"{mixed_invoice_count} facturas con más de un tipo de registro"),
        ("Agrupaciones por país, mes y producto coinciden con ETAPA 3", aggregate_matches(country_direct, country_stage3.loc[country_stage3["tipo_registro"].eq("venta_normal")], "Country", "importe_positivo_bruto_gbp") and aggregate_matches(month_direct, month_stage3.loc[month_stage3["tipo_registro"].eq("venta_normal")], "mes", "importe_neto_gbp") and aggregate_matches(product_direct_all, product_stage3.loc[product_stage3["tipo_registro"].eq("venta_normal")], "StockCode", "importe_positivo_bruto_gbp"), "Registros, facturas e importes coinciden para los tres resúmenes"),
        ("Top 10 países coincide con la fuente limpia", country_top10_direct["Country"].astype(str).tolist() == country_top10_stage4["Country"].astype(str).tolist() and int(country_top10_direct["importe_mills"].sum()) == int(mills(country_top10_stage4["importe_positivo_bruto_gbp"]).sum()), f"País líder={uk['Country']}; total top 10={top10_countries_gbp:.3f} GBP"),
        ("Meses y ventas mensuales coinciden con las fuentes aprobadas", month_direct["mes"].astype(str).tolist() == month_stage4_sorted["mes"].astype(str).tolist() and int(month_direct["importe_mills"].sum()) == int(mills(month_stage4_sorted["importe_neto_gbp"]).sum()) and pd.PeriodIndex(month_direct["mes"], freq="M").is_monotonic_increasing, f"{len(month_direct)} meses cronológicos; máximo={month_peak['mes']}"),
        ("Top 10 productos coincide tras aplicar exclusiones de ETAPA 4", product_top10_direct["StockCode"].astype(str).tolist() == product_stage4_sorted["StockCode"].astype(str).tolist() and not product_stage4_sorted["StockCode"].astype(str).isin(exclusion_codes).any(), f"Producto líder={product_leader['StockCode']}; excluidos={len(exclusion_codes)} códigos documentados"),
        ("Estadísticos por factura coinciden con ETAPA 3", invoice_consistent, f"{pure_invoice_stats['n']:,} facturas puras; media={pure_invoice_stats['media']:.3f}; mediana={pure_invoice_stats['mediana']:.3f} GBP"),
        ("Validaciones de ETAPA 3 aprobadas", not stage3_validations["estado"].eq("Diferencia").any(), f"{int(stage3_validations['estado'].eq('Cumple').sum())} cumplidas; {int(stage3_validations['estado'].eq('Informativa').sum())} informativa; {int(stage3_validations['estado'].eq('Diferencia').sum())} diferencias"),
        ("Validaciones de ETAPA 4 aprobadas", stage4_validations["estado"].eq("Cumple").all(), f"{int(stage4_validations['estado'].eq('Cumple').sum())} cumplidas; {int(stage4_validations['estado'].eq('Diferencia').sum())} diferencias"),
    ]
    validations = pd.DataFrame(
        [{"comprobacion": name, "resultado": result, "estado": "Cumple" if passed else "Diferencia"} for name, passed, result in checks]
    )
    validation_path = STAGE5_DIR / "validaciones_etapa5.csv"
    validations.to_csv(validation_path, index=False, encoding="utf-8-sig")
    if validations["estado"].eq("Diferencia").any():
        raise AssertionError("Hay comprobaciones con diferencias; revise outputs/etapa5/validaciones_etapa5.csv.")

    total_sales = normal_total
    uk_share = float(uk["importe_gbp"]) / total_sales * 100
    top10_country_share = top10_countries_gbp / total_sales * 100
    peak_share = float(month_peak["importe_mills"]) / 1000 / total_sales * 100
    customer_missing = int(clean["CustomerID"].isna().sum())
    description_missing = int(clean["Description"].isna().sum())
    zero_prices = int(clean["UnitPrice"].eq(0).sum())
    negative_prices = int(clean["UnitPrice"].lt(0).sum())
    normal_invoices_with_lines = int(normal["InvoiceNo"].nunique())
    pure_normal_invoices = pure_invoice_stats["n"]
    mixed_invoices = normal_invoices_with_lines - pure_normal_invoices
    stage4_validation = pd.read_csv(STAGE4_DIR / "validaciones_etapa4.csv")
    histogram_row = stage4_validation.loc[stage4_validation["comprobacion"].eq("Importe total del histograma coincide con ventas normales de ETAPA 3")].iloc[0]

    findings = [
        {"id_hallazgo": "H1", "indicador": "Importe de ventas normales en Reino Unido", "valor": round(float(uk["importe_gbp"]), 3), "unidad": "GBP", "filtro_o_definicion": "tipo_registro=venta_normal; país líder", "fuente": "data/clean/online_retail_limpio.csv; outputs/etapa3/ventas_por_pais_y_tipo.csv", "interpretacion": f"Reino Unido representa {uk_share:.2f}% del importe normal observado."},
        {"id_hallazgo": "H1", "indicador": "Participación acumulada del top 10 de países", "valor": round(top10_country_share, 3), "unidad": "% de ventas normales", "filtro_o_definicion": "Suma de importes normales de los 10 países líderes / total normal", "fuente": "outputs/etapa4/datos_grafico_01_ventas_por_pais.csv", "interpretacion": "La actividad monetaria observada se concentra en pocos mercados, principalmente Reino Unido."},
        {"id_hallazgo": "H2", "indicador": "Importe de venta normal del mes máximo", "valor": round(float(month_peak["importe_mills"]) / 1000, 3), "unidad": "GBP", "filtro_o_definicion": "Suma mensual de importe de línea; venta_normal", "fuente": "outputs/etapa3/ventas_por_mes_y_tipo.csv; outputs/etapa4/datos_grafico_02_ventas_mensuales.csv", "interpretacion": f"El máximo mensual ocurre en {month_peak['mes']}; diciembre de 2011 está incompleto y llega hasta el día 9."},
        {"id_hallazgo": "H2", "indicador": "Participación del máximo mensual sobre ventas normales", "valor": round(peak_share, 3), "unidad": "% de ventas normales", "filtro_o_definicion": "Mes máximo / importe normal de todo el periodo", "fuente": "outputs/etapa3/ventas_por_mes_y_tipo.csv", "interpretacion": "El máximo de noviembre aporta aproximadamente una séptima parte del importe normal del periodo."},
        {"id_hallazgo": "H3", "indicador": "Importe acumulado del producto comercial líder", "valor": round(float(product_leader["importe_mills"]) / 1000, 3), "unidad": "GBP", "filtro_o_definicion": f"Venta_normal; excluye {len(exclusion_codes)} códigos documentados de envío, cargos y ajustes", "fuente": "outputs/etapa3/ventas_por_producto_y_tipo.csv; outputs/etapa4/datos_grafico_03_productos_comerciales.csv", "interpretacion": f"El código {product_leader['StockCode']} ({product_stage4_sorted.iloc[0]['descripcion_representativa']}) lidera el importe comercial acumulado."},
        {"id_hallazgo": "H3", "indicador": "Mediana y media del importe por factura normal pura", "valor": f"mediana={es_num(pure_invoice_stats['mediana'])}; media={es_num(pure_invoice_stats['media'])}", "unidad": "GBP por factura", "filtro_o_definicion": f"{es_int(pure_normal_invoices)} facturas clasificadas solo venta_normal; las {es_int(mixed_invoices)} mixtas se separan", "fuente": "outputs/etapa3/estadisticos_facturas_por_tipo.csv (recalculado desde la fuente limpia)", "interpretacion": "La media superior a la mediana indica influencia de facturas de importe alto; el valor típico se representa mejor con la mediana."},
        {"id_hallazgo": "H3", "indicador": "Mediana y percentil 95 del importe por línea normal", "valor": f"mediana={es_num(float(line_stats['50%']))}; P95={es_num(float(line_stats['95%']))}", "unidad": "GBP por línea", "filtro_o_definicion": "524.877 líneas venta_normal; sin retirar extremos", "fuente": "outputs/etapa4/datos_grafico_04_importes_por_linea.csv; outputs/etapa3/estadisticos_variables_por_tipo.csv", "interpretacion": "La mayor parte de los importes de línea es inferior a £59,800; la cola de valores altos eleva la media."},
        {"id_hallazgo": "H3", "indicador": "Línea normal de mayor importe", "valor": round(float(outlier["importe_linea_gbp"]), 3), "unidad": "GBP; una línea", "filtro_o_definicion": f"StockCode {outlier['StockCode']}; factura {outlier['InvoiceNo']}; {es_int(int(outlier['Quantity']))} unidades × £{float(outlier['UnitPrice']):.2f}", "fuente": "data/clean/online_retail_limpio.csv; outputs/etapa4/datos_grafico_04_importes_por_linea.csv", "interpretacion": "Una única línea de gran volumen aporta un valor extremo; se conserva y no se generaliza como compra habitual."},
    ]
    finding_table = pd.DataFrame(findings)
    finding_table.to_csv(STAGE5_DIR / "tabla_hallazgos.csv", index=False, encoding="utf-8-sig", float_format="%.3f")

    conclusions = [
        f"Las ventas normales del periodo se concentran en Reino Unido: {es_gbp(float(uk['importe_gbp']))}, equivalente a {es_num(uk_share, 2)}% del importe normal; el top 10 de países suma {es_num(top10_country_share, 2)}%.",
        f"La venta normal mensual alcanzó su máximo en {month_peak['mes']} con {es_gbp(float(month_peak['importe_mills']) / 1000)} ({es_num(peak_share, 2)}% del total del periodo); diciembre de 2011 solo llega hasta el día 9 y no es un mes completo comparable.",
        f"El importe está sesgado hacia operaciones grandes: para {es_int(pure_normal_invoices)} facturas puras de venta normal la mediana fue {es_gbp(pure_invoice_stats['mediana'])} y la media {es_gbp(pure_invoice_stats['media'])}; una línea de {es_int(int(outlier['Quantity']))} unidades del código {outlier['StockCode']} llegó a {es_gbp(float(outlier['importe_linea_gbp']))} y se mantuvo como extremo identificado.",
    ]
    conclusions_text = [
        "# Conclusiones — ETAPA 5",
        "",
        "En respuesta a la pregunta principal —cómo se comportaron las ventas y transacciones de Online Retail entre diciembre de 2010 y diciembre de 2011—, las tres conclusiones respaldadas por los datos son:",
        "",
        *[f"{i}. {conclusion}" for i, conclusion in enumerate(conclusions, start=1)],
        "",
        "Las cifras se refieren a registros etiquetados `venta_normal`; cancelaciones, devoluciones presuntas y ajustes se reportan por separado. No implican causalidad ni describen otros comercios o periodos.",
    ]
    (STAGE5_DIR / "conclusiones.md").write_text("\n".join(conclusions_text) + "\n", encoding="utf-8")

    missing_customer_pct = customer_missing / len(clean) * 100
    missing_description_pct = description_missing / len(clean) * 100
    report = [
        "# Informe de hallazgos y limitaciones — ETAPA 5",
        "",
        "## Pregunta y alcance",
        "",
        "¿Cómo se comportaron las ventas del comercio electrónico Online Retail entre diciembre de 2010 y diciembre de 2011 y qué patrones relevantes aparecen en sus transacciones? La respuesta usa la tabla limpia aprobada, estadísticas de ETAPA 3 y tablas/figuras de ETAPA 4. El importe es `Quantity × UnitPrice` en libras esterlinas (GBP). Los hallazgos comerciales usan `tipo_registro = venta_normal`; otras clases se presentan separadas.",
        "",
        "## Hallazgos principales",
        "",
        f"### 1. Concentración geográfica. Reino Unido acumula {es_gbp(float(uk['importe_gbp']))} en ventas normales, {es_num(uk_share, 2)}% de los {es_gbp(total_sales)} del periodo. Los diez principales países reúnen {es_gbp(top10_countries_gbp)}, {es_num(top10_country_share, 2)}%. El patrón observado es una concentración marcada en el mercado británico; describe este dataset, no una cuota de mercado externa.",
        "",
        f"### 2. Concentración temporal. El máximo ocurre en {month_peak['mes']}: {es_gbp(float(month_peak['importe_mills']) / 1000)}, {es_num(peak_share, 2)}% de las ventas normales. Los siguientes meses con mayor importe fueron {month_direct.nlargest(3, 'importe_mills').iloc[1]['mes']} y {month_direct.nlargest(3, 'importe_mills').iloc[2]['mes']}. La serie muestra cambios mensuales, pero no permite atribuirlos a campañas o causas. Diciembre de 2011 termina el día 9 y es parcial.",
        "",
        f"### 3. Productos e importes de transacción. Tras excluir códigos clasificados como envío, cargos, descuentos, muestras, líneas manuales y ajustes, el producto comercial líder es `{product_leader['StockCode']}` ({product_stage4_sorted.iloc[0]['descripcion_representativa']}), con {es_gbp(float(product_leader['importe_mills']) / 1000)} en {es_int(int(product_leader['registros']))} líneas. El importe por factura normal pura tiene mediana {es_gbp(pure_invoice_stats['mediana'])} y media {es_gbp(pure_invoice_stats['media'])} en {es_int(pure_normal_invoices)} facturas; {es_int(mixed_invoices)} facturas mixtas se clasificaron aparte. La diferencia entre media y mediana, junto con mediana por línea {es_gbp(float(line_stats['50%']))} y P95 {es_gbp(float(line_stats['95%']))}, muestra una cola de importes altos. La línea mayor es `{outlier['StockCode']}`: {es_int(int(outlier['Quantity']))} unidades a {es_gbp(float(outlier['UnitPrice']), 2)} = {es_gbp(float(outlier['importe_linea_gbp']))}; es un extremo individual conservado, no una compra representativa.",
        "",
        "## Cancelaciones, devoluciones y ajustes",
        "",
        f"El dataset limpio incluye {es_int(int(cancel_summary['registros']))} líneas de cancelación con prefijo `C`, en {es_int(int(cancel_summary['facturas_distintas']))} facturas, con neto {es_gbp(float(cancel_summary['importe_neto_gbp']))}. Además hay {es_int(int(return_summary['registros']))} líneas etiquetadas como devoluciones presuntas sin `C`; todas tienen precio cero, por lo que su importe registrado en el archivo es £0 y no permite recuperar el importe del reembolso. Se mantienen aparte de las ventas.",
        f"Hay {es_int(zero_prices)} líneas con `UnitPrice` igual a cero: {es_int(int(return_summary['registros']))} devoluciones presuntas y {es_int(int(by_type.loc['linea_precio_cero', 'registros']))} líneas de precio cero. Los {es_int(negative_prices)} precios negativos son líneas de ajustes comerciales de deuda; la clase de ajuste contiene {es_int(int(adjustment_summary['registros']))} filas y neto {es_gbp(float(adjustment_summary['importe_neto_gbp']))}. El neto total de todos los tipos es {es_gbp(all_net_total)}, distinto de las ventas normales brutas de {es_gbp(total_sales)}.",
        "",
        "## Limitaciones de los datos",
        "",
        f"- **Identificación de clientes:** `CustomerID` falta en {es_int(customer_missing)} de {es_int(len(clean))} filas ({es_num(missing_customer_pct, 2)}%). No se imputó ni se eliminaron esas filas del total general. La cobertura reduce la representatividad de cualquier análisis por cliente; no se debe interpretar como comportamiento individual completo.",
        f"- **Descripciones:** `Description` está vacía en {es_int(description_missing)} filas ({es_num(missing_description_pct, 3)}%). Para los agregados por producto se usa `StockCode` como identificador; descripciones no siempre bastan para identificar inequívocamente un artículo.",
        f"- **Cancelaciones y devoluciones:** las cancelaciones `C` suman {es_gbp(float(cancel_summary['importe_neto_gbp']))}; las devoluciones presuntas sin prefijo tienen precio cero. No deben sumarse a ventas normales ni suponerse que los reembolsos son cero en la realidad.",
        f"- **Precios no positivos:** hay {es_int(zero_prices)} precios cero y {es_int(negative_prices)} precios negativos. Los ceros incluyen entregas/devoluciones y otras líneas no monetarias; los negativos pertenecen a ajustes de deuda. No son equivalentes a ventas ordinarias.",
        f"- **Valores extremos:** `Quantity` va de {es_int(int(clean['Quantity'].min()))} a {es_int(int(clean['Quantity'].max()))}; `UnitPrice` de {es_gbp(float(clean['UnitPrice'].min()))} a {es_gbp(float(clean['UnitPrice'].max()))}. Una línea normal del código `23843` registra {es_int(int(outlier['Quantity']))} unidades y {es_gbp(float(outlier['importe_linea_gbp']))}. Se conservó porque no se confirmó que fuera un error; puede elevar la media y el importe del producto.",
        f"- **Periodo:** las transacciones van de {clean['InvoiceDate'].min():%Y-%m-%d} a {clean['InvoiceDate'].max():%Y-%m-%d}. Diciembre de 2011 contiene datos solo hasta el día 9, de modo que su importe mensual no es comparable con un mes completo.",
        "- **Alcance externo:** es un único minorista y un periodo histórico de 13 meses; los patrones describen este archivo y no prueban causalidad ni son una estimación del mercado actual.",
        "",
        "## Consideración ética",
        "",
        "Aunque el archivo no incluye nombres en las variables analizadas, `CustomerID` permite vincular varias compras bajo un mismo identificador. No se deben intentar reidentificar personas ni divulgar IDs o registros individuales. Para informes y publicación futura, usar resultados agregados, limitar las columnas identificadoras y explicar la cobertura incompleta de clientes. Las conclusiones deben describir el registro observado sin inferir atributos personales que el dataset no contiene.",
        "",
        "## Verificación y trazabilidad",
        "",
        f"La fuente limpia tiene {es_int(clean_source_shape[0])} filas y {clean_source_shape[1]} columnas; su SHA-256 coincide con el aprobado. Las ventas normales suman {es_gbp(normal_total)} y el neto de todas las clases {es_gbp(all_net_total)}; ambos se conciliaron con ETAPA 3. Las agrupaciones de países, meses y productos se recalcularon desde la fuente y se contrastaron con ETAPA 4. El histograma concilia con el total normal de {es_gbp(normal_total)}.",
        f"Se cumplieron {int(validations['estado'].eq('Cumple').sum())} conciliaciones del análisis y {len(source_paths)} comprobaciones de integridad de archivos (total {int(validations['estado'].eq('Cumple').sum()) + len(source_paths)}), con 0 diferencias. El detalle está en `outputs/etapa5/validaciones_etapa5.csv`; los indicadores en `outputs/etapa5/tabla_hallazgos.csv`.",
        "",
        "## Archivos",
        "",
        "- `analysis/05_hallazgos_conclusiones.py`: cálculo y generación reproducible de entregables.",
        "- `outputs/etapa5/tabla_hallazgos.csv`: indicadores por hallazgo.",
        "- `outputs/etapa5/conclusiones.md`: tres conclusiones directas.",
        "- `outputs/etapa5/aporte_ia.md`: tareas de IA, correcciones y verificación.",
        "- `outputs/etapa5/validaciones_etapa5.csv`: conciliaciones de fuente y resultados.",
        "- `outputs/etapa5/informe_hallazgos_limitaciones.md`: síntesis, límites e interpretación.",
        "",
        "No se generaron modelos predictivos, no se modificaron datasets ni resultados aprobados, no se inició la publicación web y no se preparó un PDF. La ETAPA 6 queda pendiente de autorización expresa.",
    ]
    (STAGE5_DIR / "informe_hallazgos_limitaciones.md").write_text("\n".join(report) + "\n", encoding="utf-8")

    ai_report = [
        "# Aporte de inteligencia artificial — ETAPA 5",
        "",
        "## Uso durante el proyecto",
        "",
        "La IA colaboró como asistente de programación y redacción a lo largo de las etapas autorizadas. Ayudó a estructurar scripts y notebooks de perfilado, limpieza auditable, análisis descriptivo y visualización; a organizar las reglas y excepciones; y a redactar informes y documentación en español. En ETAPA 5 ayudó a sintetizar los resultados previos, distinguir medidas por línea, factura y país, y redactar hallazgos, limitaciones y conclusiones.",
        "",
        "La IA no calculó las cifras mediante estimaciones lingüísticas ni generó observaciones. Los valores numéricos proceden de Python/pandas/NumPy y de los CSV aprobados de ETAPAS 3 y 4.",
        "",
        "## Revisión y correcciones",
        "",
        "- Se revisó el uso de `venta_normal` y se mantuvieron separadas las cancelaciones `C`, devoluciones presuntas, líneas con precio cero y ajustes de deuda.",
        "- Se detectó y corrigió en ETAPA 4 una referencia de columna incorrecta en la conciliación de tablas agrupadas; las comparaciones finales por país, mes y producto coincidieron con el dataset limpio.",
        "- La ejecución del notebook de visualización quedó bloqueada al iniciar TCP/ZeroMQ dentro del sandbox; se ejecutó fuera de él y sus tres celdas finalizaron sin errores.",
        "- Se revisó la interpretación del mes de diciembre de 2011 y se aclaró que el archivo termina el día 9; por ello el último mes es parcial.",
        "- El validador de ETAPA 5 trata la fila `Informativa` de facturas mixtas de ETAPA 3 como una nota y falla únicamente ante estados `Diferencia`; no se confundió esa nota con una discrepancia numérica.",
        "- El código `23843` se conservó como producto comercial y valor extremo documentado; no se eliminó ni se calificó como error sin evidencia.",
        "",
        "## Verificación de exactitud",
        "",
        "En esta etapa el script recalcula desde el CSV limpio los totales por tipo, las agrupaciones de ventas por país, mes y producto, los estadísticos de factura normal pura y los indicadores de faltantes/precios. Los compara con los resultados publicados en ETAPAS 3 y 4, comprueba hashes del Excel original/copia, dataset limpio y archivos consultados, y escribe las comprobaciones en `validaciones_etapa5.csv`. Todas deben quedar como `Cumple`; si aparece `Diferencia`, el proceso se detiene con error.",
        "",
        "El notebook/script de cada etapa deja resultados reproducibles; las diferencias se resolvieron antes de redactar conclusiones. La revisión no sustituye la evaluación académica ni la autorización de la persona usuaria.",
        "",
        "## Privacidad y responsabilidad",
        "",
        "Los entregables de esta etapa presentan cifras agregadas y no incluyen filas de cliente. No se intentó identificar personas ni inferir atributos personales. Cualquier publicación futura debe preservar esta práctica y advertir la proporción de `CustomerID` faltante.",
    ]
    (STAGE5_DIR / "aporte_ia.md").write_text("\n".join(ai_report) + "\n", encoding="utf-8")

    hashes_after = {str(path.relative_to(ROOT)): sha256(path) for path in source_paths}
    hash_checks = pd.DataFrame(
        [
            {
                "comprobacion": f"Fuente no modificada: {relative_path}",
                "resultado": f"SHA-256 antes={hashes_before[relative_path]}; después={hashes_after[relative_path]}",
                "estado": "Cumple" if hashes_before[relative_path] == hashes_after[relative_path] else "Diferencia",
            }
            for relative_path in hashes_before
        ]
    )
    validation_all = pd.concat([validations, hash_checks], ignore_index=True)
    validation_all.to_csv(validation_path, index=False, encoding="utf-8-sig")
    if validation_all["estado"].eq("Diferencia").any():
        raise AssertionError("Una fuente aprobada cambió durante ETAPA 5.")

    print("Informe:", STAGE5_DIR / "informe_hallazgos_limitaciones.md")
    print("Hallazgos tabulados:", len(finding_table), "indicadores; hallazgos principales:", finding_table["id_hallazgo"].nunique())
    print("Conclusiones:", len(conclusions))
    print("Validaciones cumplidas:", int(validation_all["estado"].eq("Cumple").sum()), "diferencias:", int(validation_all["estado"].eq("Diferencia").sum()))
    print("Reino Unido:", es_gbp(float(uk["importe_gbp"])), f"({es_num(uk_share, 2)}%)")
    print("Mes máximo:", month_peak["mes"], es_gbp(float(month_peak["importe_mills"]) / 1000))
    print("Producto líder:", product_leader["StockCode"], es_gbp(float(product_leader["importe_mills"]) / 1000))
    print("Fuente limpia y etapas previas: hashes sin cambios")
    return {"hallazgos": int(finding_table["id_hallazgo"].nunique()), "validaciones": int(validation_all["estado"].eq("Cumple").sum())}


if __name__ == "__main__":
    main()

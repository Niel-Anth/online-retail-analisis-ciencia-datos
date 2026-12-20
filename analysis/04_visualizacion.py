"""Genera las cuatro visualizaciones académicas de Online Retail (ETAPA 4)."""

from __future__ import annotations

import hashlib
import os
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
CLEAN_PATH = ROOT / "data" / "clean" / "online_retail_limpio.csv"
STAGE3_DIR = ROOT / "outputs" / "etapa3"
STAGE4_DIR = ROOT / "outputs" / "etapa4"
FIGURES_DIR = ROOT / "outputs" / "figuras"
EXPECTED_CLEAN_SHA256 = "6d2205b0882900f048d9c3d325366eae66cb29d5cccf5b132a7ee200f086075c"
CURRENCY = "GBP (£)"

# Matplotlib guarda su caché en una carpeta temporal escribible, sin tocar el proyecto.
MPL_CONFIG_DIR = Path(tempfile.gettempdir()) / "online-retail-etapa4-matplotlib"
MPL_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
os.environ["MPLCONFIGDIR"] = str(MPL_CONFIG_DIR)

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import seaborn as sns
from matplotlib.ticker import FuncFormatter


EXCLUDED_CODES = {
    "POST": "POSTAGE: servicio postal/envío",
    "DOT": "DOTCOM POSTAGE: servicio de envío de compras web",
    "C2": "CARRIAGE: cargo de transporte",
    "23444": "Next Day Carriage: servicio de entrega",
    "M": "Manual: línea manual sin producto identificable",
    "D": "Discount: ajuste/descuento comercial",
    "S": "SAMPLES: muestras; no es venta de producto comercial",
    "BANK CHARGES": "Bank Charges: cargo bancario",
    "AMAZONFEE": "AMAZON FEE: tarifa/cargo de plataforma",
    "CRUK": "CRUK Commission: comisión",
    "B": "Adjust bad debt: ajuste de deuda",
    "23595": "adjustment: código de ajuste",
}

COLOR = "#2F6B8A"
COLOR_DARK = "#174A63"
COLOR_LIGHT = "#8AB6C8"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def as_mills(series: pd.Series) -> pd.Series:
    return pd.Series(
        np.rint(pd.to_numeric(series, errors="raise").to_numpy(dtype="float64") * 1000).astype("int64"),
        index=series.index,
    )


def to_gbp_mills(value: int | float) -> float:
    return round(int(value) / 1000, 3)


def aggregate_commercial_lines(lines: pd.DataFrame, dimension: str) -> pd.DataFrame:
    return (
        lines.groupby(dimension, dropna=False, observed=True)
        .agg(
            registros=("InvoiceNo", "size"),
            facturas_distintas=("InvoiceNo", "nunique"),
            importe_miles=("importe_miles_gbp", "sum"),
        )
        .reset_index()
    )


def matches_stage3(stage3: pd.DataFrame, direct: pd.DataFrame, key: str, amount_column: str) -> bool:
    left = stage3[[key, "registros", "facturas_distintas", amount_column]].copy()
    right = direct[[key, "registros", "facturas_distintas", "importe_miles"]].copy()
    joined = left.merge(right, on=key, how="outer", suffixes=("_etapa3", "_fuente"), indicator=True)
    if not joined["_merge"].eq("both").all():
        return False
    left_mills = np.rint(joined[amount_column].to_numpy(dtype="float64") * 1000).astype("int64")
    return bool(
        joined["registros_etapa3"].eq(joined["registros_fuente"]).all()
        and joined["facturas_distintas_etapa3"].eq(joined["facturas_distintas_fuente"]).all()
        and np.array_equal(left_mills, joined["importe_miles"].to_numpy(dtype="int64"))
    )


def add_source_note(fig: plt.Figure, note: str) -> None:
    fig.text(0.01, 0.015, note, ha="left", va="bottom", fontsize=8, color="#4B5563", wrap=True)


def main() -> dict[str, object]:
    STAGE4_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    clean_hash_before = sha256(CLEAN_PATH)
    if clean_hash_before != EXPECTED_CLEAN_SHA256:
        raise AssertionError("El dataset limpio no coincide con el hash verificado en ETAPA 3.")

    source_table_names = [
        "ventas_por_pais_y_tipo.csv",
        "ventas_por_producto_y_tipo.csv",
        "ventas_por_mes_y_tipo.csv",
    ]
    stage3_hashes_before = {name: sha256(STAGE3_DIR / name) for name in source_table_names}
    for name in source_table_names:
        if not (STAGE3_DIR / name).is_file():
            raise FileNotFoundError(f"No existe el resultado de ETAPA 3 requerido: {name}")

    string_columns = ["InvoiceNo", "StockCode", "Description", "Country", "tipo_registro"]
    clean = pd.read_csv(CLEAN_PATH, dtype={column: "string" for column in string_columns})
    clean["InvoiceDate"] = pd.to_datetime(clean["InvoiceDate"], errors="coerce")
    for column in ["Quantity", "UnitPrice", "importe_linea_gbp"]:
        clean[column] = pd.to_numeric(clean[column], errors="coerce")
    if clean.shape != (536_641, 19):
        raise AssertionError(f"Dimensiones de la fuente limpia distintas a ETAPA 3: {clean.shape}")
    if clean[["InvoiceNo", "StockCode", "InvoiceDate", "Quantity", "UnitPrice", "importe_linea_gbp", "tipo_registro"]].isna().any().any():
        raise AssertionError("Hay faltantes en las columnas requeridas para las visualizaciones.")

    country_stage3 = pd.read_csv(STAGE3_DIR / "ventas_por_pais_y_tipo.csv")
    product_stage3 = pd.read_csv(STAGE3_DIR / "ventas_por_producto_y_tipo.csv", dtype={"StockCode": "string"})
    month_stage3 = pd.read_csv(STAGE3_DIR / "ventas_por_mes_y_tipo.csv", dtype={"mes": "string"})

    normal = clean.loc[clean["tipo_registro"].eq("venta_normal")].copy()
    normal["importe_miles_gbp"] = as_mills(normal["importe_linea_gbp"])
    normal["mes"] = normal["InvoiceDate"].dt.to_period("M").astype("string")
    if not normal["importe_linea_gbp"].gt(0).all():
        raise AssertionError("La clase venta_normal contiene importes no positivos.")

    # Verificar que los CSV agregados en ETAPA 3 coinciden con el dataset limpio.
    direct_country = aggregate_commercial_lines(normal, "Country")
    direct_product = aggregate_commercial_lines(normal, "StockCode")
    direct_month = aggregate_commercial_lines(normal, "mes")
    country_normal_stage3 = country_stage3.loc[country_stage3["tipo_registro"].eq("venta_normal")].copy()
    product_normal_stage3 = product_stage3.loc[product_stage3["tipo_registro"].eq("venta_normal")].copy()
    month_normal_stage3 = month_stage3.loc[month_stage3["tipo_registro"].eq("venta_normal")].copy()
    country_consistent = matches_stage3(country_normal_stage3, direct_country, "Country", "importe_positivo_bruto_gbp")
    product_consistent = matches_stage3(product_normal_stage3, direct_product, "StockCode", "importe_positivo_bruto_gbp")
    month_consistent = matches_stage3(month_normal_stage3, direct_month, "mes", "importe_neto_gbp")

    # Gráfico 1: top diez países por importe positivo de ventas normales.
    country_data = country_normal_stage3.nlargest(10, "importe_positivo_bruto_gbp").copy()
    country_data = country_data.sort_values("importe_positivo_bruto_gbp", ascending=False).reset_index(drop=True)
    country_csv = STAGE4_DIR / "datos_grafico_01_ventas_por_pais.csv"
    country_data.to_csv(country_csv, index=False, encoding="utf-8-sig", float_format="%.3f")

    fig, ax = plt.subplots(figsize=(10.5, 6.6))
    country_plot = country_data.sort_values("importe_positivo_bruto_gbp").reset_index(drop=True)
    country_colors = [COLOR_LIGHT] * max(len(country_plot) - 1, 0) + [COLOR_DARK]
    ax.barh(
        country_plot["Country"],
        country_plot["importe_positivo_bruto_gbp"],
        color=country_colors,
        height=0.68,
    )
    max_country_value = float(country_data["importe_positivo_bruto_gbp"].max())
    for bar in ax.patches:
        value = float(bar.get_width())
        ax.text(value + max_country_value * 0.012, bar.get_y() + bar.get_height() / 2, f"£{value:,.0f}", va="center", fontsize=8)
    ax.set_xlim(0, max_country_value * 1.17)
    ax.set_title("Top 10 países por ventas normales", loc="left", fontsize=15, weight="bold", pad=12)
    ax.set_xlabel("Importe de ventas normales (GBP £)")
    ax.set_ylabel("País")
    ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f"£{value:,.0f}"))
    ax.grid(axis="x", color="#D9E2E8", linewidth=0.7)
    ax.grid(axis="y", visible=False)
    sns.despine(ax=ax, left=True, bottom=True)
    add_source_note(fig, "Fuente: data/clean/online_retail_limpio.csv y outputs/etapa3/ventas_por_pais_y_tipo.csv. Filtro: tipo_registro = venta_normal; métrica: suma de importes de línea positivos.")
    fig.subplots_adjust(left=0.27, right=0.97, top=0.88, bottom=0.15)
    figure_country = FIGURES_DIR / "01_ventas_por_pais.png"
    fig.savefig(figure_country, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    # Gráfico 2: evolución mensual de las ventas normales.
    month_data = month_normal_stage3.copy()
    month_data["mes_periodo"] = pd.PeriodIndex(month_data["mes"], freq="M")
    month_data = month_data.sort_values("mes_periodo").reset_index(drop=True)
    month_data["fecha_mes"] = month_data["mes_periodo"].dt.to_timestamp()
    month_data = month_data.drop(columns="mes_periodo")
    month_csv = STAGE4_DIR / "datos_grafico_02_ventas_mensuales.csv"
    month_data.to_csv(month_csv, index=False, encoding="utf-8-sig", float_format="%.3f", date_format="%Y-%m-%d")

    peak_month = month_data.loc[month_data["importe_neto_gbp"].idxmax()]
    fig, ax = plt.subplots(figsize=(11, 5.8))
    sns.lineplot(data=month_data, x="fecha_mes", y="importe_neto_gbp", marker="o", linewidth=2.3, markersize=6, color=COLOR_DARK, ax=ax)
    ax.scatter([peak_month["fecha_mes"]], [peak_month["importe_neto_gbp"]], color="#C75B39", s=75, zorder=3, label="Máximo mensual")
    ax.annotate(
        f"Máximo: {peak_month['mes']}\n£{float(peak_month['importe_neto_gbp']):,.0f}",
        xy=(peak_month["fecha_mes"], peak_month["importe_neto_gbp"]),
        xytext=(-85, 24),
        textcoords="offset points",
        arrowprops={"arrowstyle": "->", "color": "#6B7280", "lw": 1},
        fontsize=9,
        ha="center",
    )
    ax.set_title("Evolución mensual de las ventas normales", loc="left", fontsize=15, weight="bold", pad=12)
    ax.set_xlabel("Mes de la factura")
    ax.set_ylabel("Importe mensual (GBP £)")
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=1))
    meses_es = {1: "ene", 2: "feb", 3: "mar", 4: "abr", 5: "may", 6: "jun", 7: "jul", 8: "ago", 9: "sep", 10: "oct", 11: "nov", 12: "dic"}
    ax.set_xticks(month_data["fecha_mes"])
    ax.set_xticklabels(
        [f"{meses_es[fecha.month]}-{fecha.year}" for fecha in month_data["fecha_mes"]]
    )
    ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"£{value:,.0f}"))
    ax.tick_params(axis="x", rotation=45, labelsize=8)
    ax.grid(axis="y", color="#D9E2E8", linewidth=0.7)
    ax.grid(axis="x", visible=False)
    ax.legend(frameon=False, loc="upper left")
    sns.despine(ax=ax, left=True, bottom=True)
    add_source_note(fig, "Fuente: data/clean/online_retail_limpio.csv y outputs/etapa3/ventas_por_mes_y_tipo.csv. Filtro: tipo_registro = venta_normal; importe = Quantity × UnitPrice. Diciembre de 2011 es parcial: el archivo termina el 9 de diciembre.")
    fig.subplots_adjust(left=0.12, right=0.98, top=0.88, bottom=0.23)
    figure_month = FIGURES_DIR / "02_evolucion_mensual_ventas.png"
    fig.savefig(figure_month, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    # Gráfico 3: top diez mercancías, excluyendo servicios, cargos y códigos de ajuste.
    product_all_descriptions = product_stage3.groupby("StockCode", dropna=False, observed=True)["descripcion_representativa"].first()
    excluded_products = []
    for stock_code, reason in EXCLUDED_CODES.items():
        rows = product_normal_stage3.loc[product_normal_stage3["StockCode"].eq(stock_code)]
        description = product_all_descriptions.get(stock_code, pd.NA)
        excluded_products.append(
            {
                "StockCode": stock_code,
                "descripcion_observada": description,
                "motivo_exclusion": reason,
                "lineas_venta_normal_excluidas": int(rows["registros"].sum()),
                "importe_positivo_excluido_gbp": round(float(rows["importe_positivo_bruto_gbp"].sum()), 3),
            }
        )
    exclusion_table = pd.DataFrame(excluded_products)
    exclusion_table.to_csv(STAGE4_DIR / "criterio_exclusion_codigos_producto.csv", index=False, encoding="utf-8-sig", float_format="%.3f")
    commercial_products = product_normal_stage3.loc[~product_normal_stage3["StockCode"].isin(EXCLUDED_CODES)].copy()
    if commercial_products["StockCode"].isin(EXCLUDED_CODES).any():
        raise AssertionError("Un código excluido aparece en la tabla de productos comerciales.")
    product_data = commercial_products.nlargest(10, "importe_positivo_bruto_gbp").copy()
    product_data["etiqueta_producto"] = product_data.apply(
        lambda row: f"{row['StockCode']} — {row['descripcion_representativa']}", axis=1
    )
    product_data = product_data.sort_values("importe_positivo_bruto_gbp", ascending=False).reset_index(drop=True)
    product_csv = STAGE4_DIR / "datos_grafico_03_productos_comerciales.csv"
    product_data.to_csv(product_csv, index=False, encoding="utf-8-sig", float_format="%.3f")

    fig, ax = plt.subplots(figsize=(11, 7.2))
    order = product_data.sort_values("importe_positivo_bruto_gbp")["etiqueta_producto"].tolist()
    sns.barplot(
        data=product_data,
        x="importe_positivo_bruto_gbp",
        y="etiqueta_producto",
        order=order,
        color=COLOR,
        errorbar=None,
        ax=ax,
    )
    max_product_value = float(product_data["importe_positivo_bruto_gbp"].max())
    for bar in ax.patches:
        value = float(bar.get_width())
        ax.text(value + max_product_value * 0.012, bar.get_y() + bar.get_height() / 2, f"£{value:,.0f}", va="center", fontsize=8)
    ax.set_xlim(0, max_product_value * 1.19)
    ax.set_title("10 códigos comerciales con mayor importe de ventas normales", loc="left", fontsize=14, weight="bold", pad=12)
    ax.set_xlabel("Importe de ventas normales (GBP £)")
    ax.set_ylabel("StockCode — descripción representativa")
    ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f"£{value:,.0f}"))
    ax.tick_params(axis="y", labelsize=8.5)
    ax.grid(axis="x", color="#D9E2E8", linewidth=0.7)
    ax.grid(axis="y", visible=False)
    sns.despine(ax=ax, left=True, bottom=True)
    add_source_note(fig, "Fuente: outputs/etapa3/ventas_por_producto_y_tipo.csv. Filtro: venta_normal; excluye envío, cargos, muestras, descuentos, líneas manuales y ajustes (criterio detallado en outputs/etapa4/criterio_exclusion_codigos_producto.csv).")
    fig.subplots_adjust(left=0.43, right=0.98, top=0.88, bottom=0.16)
    figure_product = FIGURES_DIR / "03_productos_comerciales_mayores_ventas.png"
    fig.savefig(figure_product, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    # Gráfico 4: todos los importes normales por línea; bins logarítmicos preservan la cola extrema.
    amount_data = normal[["fila_origen_excel", "InvoiceNo", "StockCode", "Description", "InvoiceDate", "Quantity", "UnitPrice", "importe_linea_gbp"]].copy()
    amount_data = amount_data.sort_values("fila_origen_excel").reset_index(drop=True)
    amount_csv = STAGE4_DIR / "datos_grafico_04_importes_por_linea.csv"
    amount_data.to_csv(amount_csv, index=False, encoding="utf-8-sig", float_format="%.3f", date_format="%Y-%m-%d %H:%M:%S")
    values = amount_data["importe_linea_gbp"].to_numpy(dtype="float64")
    median_amount = float(np.median(values))
    p95_amount = float(np.quantile(values, 0.95))
    max_amount = float(np.max(values))
    max_line = amount_data.loc[amount_data["importe_linea_gbp"].idxmax()]
    bins = np.logspace(np.log10(float(np.min(values))), np.log10(max_amount), 48)

    fig, ax = plt.subplots(figsize=(10.8, 6.2))
    sns.histplot(data=amount_data, x="importe_linea_gbp", bins=bins, color=COLOR, edgecolor="white", linewidth=0.35, ax=ax)
    ax.set_xscale("log")
    ax.axvline(median_amount, color=COLOR_DARK, linestyle="--", linewidth=1.8, label=f"Mediana: £{median_amount:,.2f}")
    ax.axvline(p95_amount, color="#C75B39", linestyle=":", linewidth=2, label=f"Percentil 95: £{p95_amount:,.2f}")
    ax.set_title("Distribución de importes por línea de venta normal", loc="left", fontsize=15, weight="bold", pad=12)
    ax.set_xlabel("Importe de línea (GBP £, escala logarítmica)")
    ax.set_ylabel("Número de líneas")
    histogram_ticks = [tick for tick in [0.001, 0.01, 0.1, 1, 10, 100, 1_000, 10_000, 100_000] if tick <= max_amount]
    ax.set_xticks(histogram_ticks)
    ax.set_xticklabels([f"£{tick:g}" for tick in histogram_ticks])
    ax.legend(frameon=False, loc="upper right")
    ax.grid(axis="y", color="#D9E2E8", linewidth=0.7)
    ax.grid(axis="x", visible=False)
    sns.despine(ax=ax, left=True, bottom=True)
    add_source_note(fig, f"Fuente: data/clean/online_retail_limpio.csv. Filtro: tipo_registro = venta_normal; n = {len(amount_data):,}; se conservan todos los importes, incluido el máximo £{max_amount:,.2f} (fila de origen {int(max_line['fila_origen_excel'])}, StockCode {max_line['StockCode']}).")
    fig.subplots_adjust(left=0.12, right=0.98, top=0.88, bottom=0.17)
    figure_amount = FIGURES_DIR / "04_distribucion_importes_linea.png"
    fig.savefig(figure_amount, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    # Validar las selecciones y los archivos exportados antes de redactar el informe.
    monthly_order = pd.PeriodIndex(month_data["mes"], freq="M").is_monotonic_increasing
    expected_peak = month_normal_stage3.loc[month_normal_stage3["importe_neto_gbp"].idxmax(), "mes"]
    clean_hash_after = sha256(CLEAN_PATH)
    stage3_hashes_after = {name: sha256(STAGE3_DIR / name) for name in source_table_names}
    image_paths = [figure_country, figure_month, figure_product, figure_amount]
    histogram_total_mills = int(as_mills(amount_data["importe_linea_gbp"]).sum())
    stage3_month_total_mills = int(as_mills(month_normal_stage3["importe_neto_gbp"]).sum())
    validaciones = pd.DataFrame(
        [
            {"comprobacion": "Dataset limpio coincide con la fuente aprobada", "resultado": f"{len(clean)} filas; SHA-256 {clean_hash_before}", "estado": "Cumple" if clean.shape == (536_641, 19) and clean_hash_before == EXPECTED_CLEAN_SHA256 else "Diferencia"},
            {"comprobacion": "Dataset limpio no fue modificado", "resultado": f"hash antes={clean_hash_before}; después={clean_hash_after}", "estado": "Cumple" if clean_hash_before == clean_hash_after else "Diferencia"},
            {"comprobacion": "Tablas de ETAPA 3 no fueron modificadas", "resultado": str(stage3_hashes_before == stage3_hashes_after), "estado": "Cumple" if stage3_hashes_before == stage3_hashes_after else "Diferencia"},
            {"comprobacion": "País: CSV de ETAPA 3 coincide con dataset limpio", "resultado": str(country_consistent), "estado": "Cumple" if country_consistent else "Diferencia"},
            {"comprobacion": "Mes: CSV de ETAPA 3 coincide con dataset limpio", "resultado": str(month_consistent), "estado": "Cumple" if month_consistent else "Diferencia"},
            {"comprobacion": "Producto: CSV de ETAPA 3 coincide con dataset limpio", "resultado": str(product_consistent), "estado": "Cumple" if product_consistent else "Diferencia"},
            {"comprobacion": "Gráfico de países usa top 10 de venta normal", "resultado": f"{len(country_data)} países; {float(country_data['importe_positivo_bruto_gbp'].sum()):,.3f} GBP acumulados", "estado": "Cumple" if len(country_data) == 10 and country_consistent else "Diferencia"},
            {"comprobacion": "Serie mensual completa y cronológica", "resultado": f"{len(month_data)} meses; máximo {expected_peak}", "estado": "Cumple" if len(month_data) == 13 and monthly_order else "Diferencia"},
            {"comprobacion": "Productos comerciales excluyen todos los códigos marcados", "resultado": f"{len(product_data)} productos; códigos excluidos {', '.join(EXCLUDED_CODES)}", "estado": "Cumple" if len(product_data) == 10 and not product_data['StockCode'].isin(EXCLUDED_CODES).any() else "Diferencia"},
            {"comprobacion": "Histograma conserva todas las líneas de venta normal", "resultado": f"{len(amount_data)} de {len(normal)} líneas; min={float(np.min(values)):.3f}, max={max_amount:.3f} GBP", "estado": "Cumple" if len(amount_data) == len(normal) and amount_data['importe_linea_gbp'].gt(0).all() else "Diferencia"},
            {"comprobacion": "Importe total del histograma coincide con ventas normales de ETAPA 3", "resultado": f"histograma={to_gbp_mills(histogram_total_mills):,.3f} GBP; etapa3={to_gbp_mills(stage3_month_total_mills):,.3f} GBP", "estado": "Cumple" if histogram_total_mills == stage3_month_total_mills else "Diferencia"},
            {"comprobacion": "Importe por línea coincide con Quantity × UnitPrice", "resultado": f"{int(np.count_nonzero(np.rint(amount_data['Quantity'].to_numpy()*amount_data['UnitPrice'].to_numpy()*1000).astype('int64') != np.rint(amount_data['importe_linea_gbp'].to_numpy()*1000).astype('int64')))} diferencias a 0,001 GBP", "estado": "Cumple" if np.array_equal(np.rint(amount_data['Quantity'].to_numpy()*amount_data['UnitPrice'].to_numpy()*1000).astype('int64'), np.rint(amount_data['importe_linea_gbp'].to_numpy()*1000).astype('int64')) else "Diferencia"},
            {"comprobacion": "Cuatro gráficos PNG creados", "resultado": "; ".join(f"{path.name} ({path.stat().st_size} bytes)" if path.is_file() else f"{path.name} (falta)" for path in image_paths), "estado": "Cumple" if all(path.is_file() and path.stat().st_size > 10_000 for path in image_paths) else "Diferencia"},
        ]
    )
    validation_path = STAGE4_DIR / "validaciones_etapa4.csv"
    validaciones.to_csv(validation_path, index=False, encoding="utf-8-sig")
    if validaciones["estado"].eq("Diferencia").any():
        raise AssertionError("Falló una validación de ETAPA 4; revise outputs/etapa4/validaciones_etapa4.csv.")

    country_top = country_data.iloc[0]
    product_top = product_data.iloc[0]
    month_peak = month_data.loc[month_data["importe_neto_gbp"].idxmax()]
    outlier_quantity = int(max_line["Quantity"])
    outlier_invoice = max_line["InvoiceNo"]
    exclusion_lines = [
        f"| `{row.StockCode}` | {row.descripcion_observada if pd.notna(row.descripcion_observada) else '—'} | {row.motivo_exclusion} | {int(row.lineas_venta_normal_excluidas):,} | {float(row.importe_positivo_excluido_gbp):,.3f} |"
        for row in exclusion_table.itertuples(index=False)
    ]
    top_product_lines = [
        f"| `{row.StockCode}` | {row.descripcion_representativa} | {int(row.registros):,} | {float(row.importe_positivo_bruto_gbp):,.3f} |"
        for row in product_data.itertuples(index=False)
    ]
    report = [
        "# Informe de visualizaciones — ETAPA 4",
        "",
        "## Fuente y filtros",
        "",
        f"Fuente principal: `data/clean/online_retail_limpio.csv` ({len(clean):,} filas); los agregados proceden de `outputs/etapa3/`. Las ventas normales se definen por `tipo_registro = venta_normal`; el importe es `Quantity × UnitPrice` en GBP (£). Dataset y tablas de etapas anteriores conservaron sus hashes durante esta etapa.",
        "Los gráficos 1 y 2 usan resúmenes de ETAPA 3 filtrados a venta normal. Para el gráfico 3, el universo de productos parte de ventas normales y excluye códigos de servicios de envío, cargos, muestras, descuentos, entradas manuales y ajustes. Los códigos alfanuméricos que describen productos se conservan, por ejemplo `DCGSSBOY`, `DCGSSGIRL` y `PADS`.",
        "",
        "### Códigos excluidos del ranking de productos",
        "",
        "| StockCode | Descripción observada | Motivo | Líneas normales excluidas | Importe positivo excluido (GBP) |",
        "| --- | --- | --- | ---: | ---: |",
        *exclusion_lines,
        "",
        "## Interpretación de los gráficos",
        "",
        "### 1. Ventas normales por país",
        "",
        f"{country_top['Country']} lidera el top 10 con {float(country_top['importe_positivo_bruto_gbp']):,.3f} GBP. Las barras comparan el importe positivo de las líneas clasificadas como venta normal; no mezclan cancelaciones ni ajustes. Los valores exactos usados en la figura están en `outputs/etapa4/datos_grafico_01_ventas_por_pais.csv`.",
        "",
        "### 2. Evolución mensual de ventas normales",
        "",
        f"La serie respeta el orden cronológico de {len(month_data)} meses, desde {month_data.iloc[0]['mes']} hasta {month_data.iloc[-1]['mes']}. El máximo se observa en {month_peak['mes']}, con {float(month_peak['importe_neto_gbp']):,.3f} GBP. La línea muestra importes por mes, no número de transacciones. Diciembre de 2011 es parcial porque el archivo termina el día 9; no debe compararse como mes completo.",
        "",
        "### 3. Productos comerciales con mayores ventas",
        "",
        f"Tras excluir los códigos de servicios y ajustes listados arriba, el código de mayor importe es `{product_top['StockCode']}` ({product_top['descripcion_representativa']}), con {float(product_top['importe_positivo_bruto_gbp']):,.3f} GBP. El código `23843` aparece entre los primeros por una línea extrema de {outlier_quantity:,} unidades en la factura `{outlier_invoice}`; se conserva porque no se aplicaron filtros de valores extremos.",
        "",
        "| StockCode | Descripción representativa | Líneas | Importe positivo (GBP) |",
        "| --- | --- | ---: | ---: |",
        *top_product_lines,
        "",
        "### 4. Distribución de importes por línea normal",
        "",
        f"El histograma conserva las {len(amount_data):,} líneas de venta normal, sin quitar extremos. Se usa escala logarítmica y bins logarítmicos para mostrar los importes pequeños y la cola de valores altos en una misma figura. La mediana es {median_amount:,.3f} GBP y el percentil 95 es {p95_amount:,.3f} GBP; el máximo alcanza {max_amount:,.3f} GBP en una línea de {outlier_quantity:,} unidades. Ese extremo amplía mucho el rango y, en escala lineal, comprimiría la concentración de importes habituales cerca del origen.",
        "",
        "## Archivos y validaciones",
        "",
        "Las tablas CSV de cada gráfico contienen exactamente los datos exportados a la figura. El CSV del histograma conserva una fila por cada línea normal junto con sus identificadores y valores de línea.",
        f"Validaciones críticas cumplidas: {int(validaciones['estado'].eq('Cumple').sum())}; diferencias: {int(validaciones['estado'].eq('Diferencia').sum())}. Matplotlib {matplotlib.__version__}; Seaborn {sns.__version__}.",
        "No se generaron modelos ni contenido de publicación web. La ETAPA 5 queda pendiente de autorización expresa.",
        "",
        "## Figuras",
        "",
        *[f"- `outputs/figuras/{path.name}`" for path in image_paths],
    ]
    report_path = STAGE4_DIR / "informe_visualizaciones.md"
    report_path.write_text("\n".join(report) + "\n", encoding="utf-8")

    print("Dataset utilizado:", CLEAN_PATH)
    print("Gráficos creados:", len(image_paths))
    print("Importes:", CURRENCY)
    print("Máximo mensual de venta normal:", month_peak["mes"], f"{float(month_peak['importe_neto_gbp']):,.3f} GBP")
    print("Top producto comercial:", product_top["StockCode"], product_top["descripcion_representativa"], f"{float(product_top['importe_positivo_bruto_gbp']):,.3f} GBP")
    print("Validaciones cumplidas:", int(validaciones["estado"].eq("Cumple").sum()), "Diferencias:", int(validaciones["estado"].eq("Diferencia").sum()))
    print("Informe:", report_path)
    return {
        "figuras": [str(path) for path in image_paths],
        "validaciones_cumplidas": int(validaciones["estado"].eq("Cumple").sum()),
        "diferencias": int(validaciones["estado"].eq("Diferencia").sum()),
    }


if __name__ == "__main__":
    main()

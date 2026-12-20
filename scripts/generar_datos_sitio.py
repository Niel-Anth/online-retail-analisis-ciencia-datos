from __future__ import annotations
import argparse, json
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"resultados"/"publicos"
OUT=ROOT/"docs"/"data"/"resumen_publico.json"
def read(name): return pd.read_csv(DATA/name)
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--repo-url",default="")
    p.add_argument("--pages-url",default="")
    a=p.parse_args()
    types=read("resumen_registros_por_tipo.csv")
    countries=read("datos_grafico_01_ventas_por_pais.csv")
    months=read("datos_grafico_02_ventas_mensuales.csv")
    products=read("datos_grafico_03_productos_comerciales.csv")
    line=read("estadisticos_importe_linea_venta_normal.csv").iloc[0]
    period=read("periodo.csv").iloc[0]
    normal=types.loc[types.tipo_registro=="venta_normal"].iloc[0]
    cancel=types.loc[types.tipo_registro=="cancelacion_C"].iloc[0]
    returns=types.loc[types.tipo_registro=="devolucion_sin_prefijo_C"].iloc[0]
    quality=read("resumen_limpieza_publico.csv").iloc[0]
    countries=countries.loc[countries.tipo_registro=="venta_normal"].sort_values("importe_positivo_bruto_gbp",ascending=False).head(10)
    months=months.loc[months.tipo_registro=="venta_normal"].sort_values("fecha_mes")
    products=products.loc[products.tipo_registro=="venta_normal"].sort_values("importe_positivo_bruto_gbp",ascending=False).head(10)
    peak=months.loc[months.importe_neto_gbp.idxmax()]
    uk=countries.loc[countries.Country=="United Kingdom"].iloc[0]
    top=products.iloc[0]
    payload={
      "period":{"start":str(period.fecha_minima),"end":str(period.fecha_maxima)},
      "counts":{"raw_rows":int(quality.filas_originales),"clean_rows":int(quality.filas_limpias),"duplicates_removed":int(quality.duplicados_excluidos),
        "normal_lines":int(normal.registros),"normal_invoice_ids":int(normal.facturas_distintas),
        "cancel_lines":int(cancel.registros),"presumed_return_lines":int(returns.registros)},
      "amounts":{"normal_gross_gbp":float(normal.importe_positivo_bruto_gbp),
        "all_types_net_gbp":float(types.importe_neto_gbp.sum()),"cancel_net_gbp":float(cancel.importe_neto_gbp)},
      "country":{"leader":str(uk.Country),"leader_gbp":float(uk.importe_positivo_bruto_gbp),
        "leader_share_pct":float(uk.importe_positivo_bruto_gbp/normal.importe_positivo_bruto_gbp*100),
        "top10_share_pct":float(countries.importe_positivo_bruto_gbp.sum()/normal.importe_positivo_bruto_gbp*100)},
      "month":{"leader":str(peak["mes"]),"leader_gbp":float(peak.importe_neto_gbp),
        "leader_share_pct":float(peak.importe_neto_gbp/normal.importe_positivo_bruto_gbp*100),
        "series":[{"month":str(r.mes),"gbp":float(r.importe_neto_gbp)} for r in months.itertuples()]},
      "product":{"leader_code":str(top.StockCode),"leader_description":str(top.descripcion_representativa),
        "leader_gbp":float(top.importe_positivo_bruto_gbp),"leader_lines":int(top.registros)},
      "line":{"median_gbp":float(line.mediana_gbp),"p95_gbp":float(line.percentil_95_gbp),
        "max_gbp":float(line.maximo_gbp),"max_quantity":int(line.unidades_linea_maxima),
        "count":int(line.lineas_venta_normal)},
      "limitations":{"customer_missing":int(quality.customerid_faltantes),
        "customer_missing_pct":float(quality.customerid_faltantes/quality.filas_limpias*100),
        "description_missing":int(quality.description_faltantes),
        "description_missing_pct":float(quality.description_faltantes/quality.filas_limpias*100),
        "zero_price":int(quality.precio_cero),"negative_price":int(quality.precio_negativo),"december_partial":True},
      "links":{"repository":a.repo_url.strip(),"page":a.pages_url.strip()},
      "source":{"name":"Online Retail, Chen (2015), UCI Machine Learning Repository",
        "url":"https://archive.ics.uci.edu/dataset/352/online%2Bretail","doi":"https://doi.org/10.24432/C5BW33",
        "license":"CC BY 4.0","license_url":"https://creativecommons.org/licenses/by/4.0/deed.es"}
    }
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding="utf-8")
    print("Resumen agregado para el sitio:",OUT)
if __name__=="__main__": main()

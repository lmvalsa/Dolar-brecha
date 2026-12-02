"""Actualiza la serie diaria de brecha entre el dólar oficial (BCRA) y el dólar CCL.

Fuentes:
  - Oficial: API pública del BCRA (Estadísticas Cambiarias, Com. A 3500 mayorista).
  - CCL: ArgentinaDatos (histórico) y DolarApi (valor del día). El CCL no lo publica
    ningún organismo oficial: es un precio de mercado que surge de bonos/acciones.

Solo usa la librería estándar de Python (3.9+). Escribe:
  docs/brecha.csv   -> tabla completa
  docs/data.json    -> mismo contenido para el dashboard
"""

import csv
import json
import ssl
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "docs" / "brecha.csv"
JSON_PATH = ROOT / "docs" / "data.json"

START_DATE = date(2024, 1, 1)  # inicio del histórico la primera vez
BCRA_URL = "https://api.bcra.gob.ar/estadisticascambiarias/v1.0/Cotizaciones/USD"
CCL_HIST_URL = "https://api.argentinadatos.com/v1/cotizaciones/dolares/contadoconliqui"
CCL_NOW_URL = "https://dolarapi.com/v1/dolares/contadoconliqui"

FIELDS = ["fecha", "oficial", "ccl_compra", "ccl_venta", "brecha_ars", "brecha_pct"]


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "dolar-brecha-monitor/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.URLError as e:
        # El certificado del BCRA a veces viene con la cadena incompleta.
        # Son datos públicos de solo lectura, así que reintentamos sin verificar.
        if isinstance(getattr(e, "reason", None), ssl.SSLError):
            print(f"  aviso: error SSL en {url}, reintentando sin verificar", file=sys.stderr)
            ctx = ssl._create_unverified_context()
            with urllib.request.urlopen(req, timeout=30, context=ctx) as r:
                return json.load(r)
        raise


def fetch_oficial(desde, hasta):
    """Devuelve {fecha_iso: cotizacion} del BCRA, paginando de a 1000."""
    out, offset = {}, 0
    while True:
        url = f"{BCRA_URL}?fechadesde={desde}&fechahasta={hasta}&limit=1000&offset={offset}"
        data = get_json(url)
        results = data.get("results", [])
        for r in results:
            for d in r.get("detalle", []):
                if d.get("codigoMoneda") == "USD" and d.get("tipoCotizacion"):
                    out[r["fecha"]] = round(float(d["tipoCotizacion"]), 4)
        count = data.get("metadata", {}).get("resultset", {}).get("count", 0)
        offset += len(results)
        if not results or offset >= count:
            return out


def fetch_ccl():
    """Devuelve {fecha_iso: (compra, venta)}."""
    out = {}
    for r in get_json(CCL_HIST_URL):
        if r.get("venta"):
            out[r["fecha"]] = (r.get("compra"), r["venta"])
    try:  # valor del día (el histórico a veces llega con un día de atraso)
        now = get_json(CCL_NOW_URL)
        fecha = now["fechaActualizacion"][:10]
        if now.get("venta"):
            out[fecha] = (now.get("compra"), now["venta"])
    except Exception as e:  # no es crítico
        print(f"  aviso: no se pudo leer DolarApi: {e}", file=sys.stderr)
    return out


def load_existing():
    if not CSV_PATH.exists():
        return {}
    with CSV_PATH.open(newline="", encoding="utf-8") as f:
        return {row["fecha"]: row for row in csv.DictReader(f)}


def main():
    rows = load_existing()
    hoy = datetime.now(timezone(timedelta(hours=-3))).date()  # hora Argentina
    if rows:
        desde = date.fromisoformat(max(rows)) - timedelta(days=10)
    else:
        desde = START_DATE

    print(f"Oficial BCRA desde {desde} hasta {hoy}...")
    oficial = fetch_oficial(desde.isoformat(), hoy.isoformat())
    print(f"  {len(oficial)} días")
    print("CCL...")
    ccl = fetch_ccl()
    print(f"  {len(ccl)} días")

    nuevos = 0
    # Solo días hábiles con dato oficial (el CCL de fin de semana es copia del viernes).
    for fecha, of in oficial.items():
        if fecha not in ccl:
            continue
        compra, venta = ccl[fecha]
        brecha = venta - of
        row = {
            "fecha": fecha,
            "oficial": f"{of:.2f}",
            "ccl_compra": f"{compra:.2f}" if compra else "",
            "ccl_venta": f"{venta:.2f}",
            "brecha_ars": f"{brecha:.2f}",
            "brecha_pct": f"{brecha / of * 100:.2f}",
        }
        if rows.get(fecha) != row:
            nuevos += 1
        rows[fecha] = row

    ordered = [rows[k] for k in sorted(rows)]
    CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    with CSV_PATH.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(ordered)

    payload = {
        "actualizado": datetime.now(timezone.utc).isoformat(timespec="minutes"),
        "fuentes": {
            "oficial": "BCRA - Estadísticas Cambiarias (Com. A 3500)",
            "ccl": "ArgentinaDatos / DolarApi (precio de mercado)",
        },
        "datos": [
            [r["fecha"], float(r["oficial"]), float(r["ccl_venta"]),
             float(r["brecha_ars"]), float(r["brecha_pct"])]
            for r in ordered
        ],
    }
    JSON_PATH.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    if ordered:
        u = ordered[-1]
        print(f"Último: {u['fecha']}  oficial {u['oficial']}  CCL {u['ccl_venta']}  "
              f"brecha ${u['brecha_ars']} ({u['brecha_pct']}%)")
    print(f"{nuevos} filas nuevas o cambiadas, {len(ordered)} en total.")


if __name__ == "__main__":
    main()

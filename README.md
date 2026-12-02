# Brecha dólar oficial vs CCL

Monitor diario de la brecha entre el dólar oficial y el dólar contado con liquidación (CCL):
precio de cada uno, diferencia en pesos y en porcentaje, y en qué percentil está la brecha de hoy
respecto del último mes, trimestre, año o todo el histórico (desde 2024).

## Cómo funciona

- `scripts/fetch.py` descarga las cotizaciones y actualiza `docs/brecha.csv` y `docs/data.json`.
- GitHub Actions lo corre solo de lunes a viernes a las 18:30 (hora Argentina) y guarda los datos en el repo.
- `docs/index.html` es el dashboard, publicado gratis con GitHub Pages.

## Fuentes

| Dato | Fuente |
|---|---|
| Oficial | API del BCRA, Estadísticas Cambiarias: tipo de cambio de referencia Com. A 3500 (mayorista) |
| CCL | ArgentinaDatos (histórico) + DolarApi (día). El CCL es un precio de mercado: no lo publica el BCRA ni otro organismo oficial. |

Brecha $ = CCL venta − oficial. Brecha % = brecha $ / oficial × 100.

## Puesta en marcha (una sola vez)

1. Crear un repo en GitHub (por ejemplo `dolar-brecha`) y subir esta carpeta.
2. **Settings → Pages**: Source = *Deploy from a branch*, Branch = `main`, carpeta `/docs`.
3. **Actions**: abrir *Actualizar brecha* → *Run workflow* para probarlo.
4. El dashboard queda en `https://<tu-usuario>.github.io/dolar-brecha/`.

Para correrlo en tu compu: `python scripts/fetch.py` y abrir `docs/` con un servidor local
(`python -m http.server -d docs`) en http://localhost:8000.

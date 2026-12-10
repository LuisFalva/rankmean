# rankmean

Ranking de 70 acciones por *up/down capture* contra el MSCI (MXWDU) y backtest mensual de las 10 mejores.

```bash
pip install pandas numpy openpyxl matplotlib
python model1.py          # datos originales de data.xlsx (2007-2020)
python fetch_data.py      # precios ajustados de Alpha Vantage (requiere ALPHAVANTAGE_API_KEY)
python model1.py --av     # backtest con datos hasta hoy
```

El plan gratuito de Alpha Vantage permite 25 consultas al día: `fetch_data.py` guarda cada serie en `cache/` y, al volver a correrlo, solo pide las que faltan. Las acciones que no cotizan en EE. UU. se sustituyen por su ADR, el índice MXWDU por el ETF ACWX y los futuros de oro y paladio por GLD y PALL.

- **Capture:** mediana acumulada de (rendimiento de la acción / rendimiento del benchmark) en los meses de alza o de baja.
- **Señal:** al cierre del mes t−1 se ordena por up capture si t−1 fue de alza, o por down capture si fue de baja. La cartera se mantiene durante el mes t, sin información del futuro.
- **Comparación:** contra el benchmark y contra las 70 acciones con peso igual.

**Limitaciones:** el universo de acciones se eligió en 2020, así que el backtest tiene sesgo de supervivencia. Usa precios sin dividendos y no descuenta costos de transacción.

## Publicación mensual

```bash
python fetch_data.py --max-age-days 20   # actualiza los precios (toma ~3 días con el plan gratuito)
python publish.py --dry-run              # muestra la lista del mes sin escribir nada
python publish.py                        # escribe track/AAAA-MM.md (newsletter), track/AAAA-MM.png (LinkedIn) y agrega la lista a track/picks.csv
```

`track/picks.csv` es el registro público: cada lista se agrega una sola vez, con su fecha, y nunca se reescribe. El historial de cada publicación se calcula con esas listas, no con el backtest. Solo publica cuando los precios ya llegan al cierre del mes anterior.

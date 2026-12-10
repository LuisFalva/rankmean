# rankmean

Ranking de 70 acciones por *up/down capture* contra el MSCI (MXWDU) y backtest mensual de las 10 mejores.

```bash
pip install pandas numpy scipy openpyxl matplotlib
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

## Riesgo: Sharpe, Sortino y frontera eficiente

- `model1.py` reporta Sharpe y Sortino anualizados, con el bono del Tesoro de EE. UU. a 3 meses como tasa libre de riesgo (`fetch_data.py` la descarga; sin ella se usa 0). Sortino mide la desviación a la baja sobre todos los meses.
- También compara la cartera con peso igual contra una variante de **mínima varianza** con las mismas acciones (covarianza de 36 meses, sin cortos, tope de 25% por posición). Solo usa covarianzas: estimar rendimientos esperados es lo que vuelve inestable a la frontera.
- `python frontier.py` dibuja la frontera eficiente de la lista vigente (últimos 60 meses) y marca la cartera con peso igual, la de mínima varianza, la de máximo Sharpe y el mercado global. Es para análisis: la frontera depende mucho de los rendimientos pasados.
- La publicación mensual agrega Sharpe y Sortino cuando el historial tiene al menos 12 meses.
- `python frontier_viz.py` genera `frontera.html`, una página interactiva con la frontera de la lista y la del universo, la nube de carteras posibles, la línea del mercado de capitales y un selector de riesgo que muestra los pesos (ventanas de 3, 5 y 10 años).
- La publicación mensual incluye la imagen `track/AAAA-MM-frontera.png` y el Sharpe esperado de la lista contra el máximo posible y el mercado.

## Sitio público

`python build_site.py` regenera `docs/` (GitHub Pages): la lista más reciente, el archivo de publicaciones y la frontera eficiente interactiva. La tarea mensual lo corre y lo sube junto con `track/`.

## Validación

```bash
pip install pytest empyrical-reloaded cvxpy
python -m pytest tests     # modelo, métricas (contra empyrical) y frontera (contra cvxpy)
python validate_data.py    # precios de Alpha Vantage contra Bloomberg, serie por serie
```

- `tests/test_model.py`: sin información del futuro (alterar precios posteriores no cambia nada anterior), ranking calculado a mano, selección del mes previo, y que una acción que deja de cotizar no vuelva a entrar a la lista.
- `tests/test_metrics.py`: rendimiento, volatilidad, drawdown, Sharpe y Sortino iguales a empyrical.
- `tests/test_frontier.py`: mínima varianza y puntos de la frontera iguales a cvxpy; el máximo Sharpe de la malla a menos de 1% del óptimo exacto.

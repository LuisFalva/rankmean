# rankmean

Ranking de 70 acciones por *up/down capture* contra el MSCI (MXWDU) y backtest mensual de las 10 mejores.

```bash
pip install pandas numpy openpyxl
python model1.py
```

- **Capture:** mediana acumulada de (rendimiento de la acción / rendimiento del benchmark) en los meses de alza o de baja.
- **Señal:** al cierre del mes t−1 se ordena por up capture si t−1 fue de alza, o por down capture si fue de baja. La cartera se mantiene durante el mes t, sin información del futuro.
- **Comparación:** contra el benchmark y contra las 70 acciones con peso igual.

**Limitaciones:** el universo de acciones se eligió en 2020, así que el backtest tiene sesgo de supervivencia. Usa precios sin dividendos y no descuenta costos de transacción.

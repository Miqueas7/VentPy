# Ejemplo 7 - Validación contra referencias independientes

[English](README.md) | [Español](README.es.md)

## Qué hace

Compara 20 resultados de VentPy con referencias que no usan el código de
VentPy e imprime el error relativo de cada uno:

| Caso | Referencia | Tolerancia |
|---|---|---|
| Red en serie (3 ramales) | Q = √(p / ΣR), ley cuadrática de Atkinson | 1e-4 |
| Red en paralelo | reparto en forma cerrada con la R equivalente | 1e-4 |
| Red en puente (7 ramales, no reducible) | `scipy.optimize.fsolve` sobre las leyes de Kirchhoff | 1e-4 |
| Ventilador con curva cuadrática en una red en serie | intersección en forma cerrada, con la curva corregida a la densidad del lugar | 1e-4 |
| Atmósfera estándar a 0, 1500, 3000 y 4500 m | ISO 2533:1975 (g₀ = 9.80665 m/s²) | 5e-4 |
| Caudal diésel por HP en las cuatro normas | cálculo a mano con el factor de cada norma | exacta |

La atmósfera difiere en 1.8e-4 a 4500 m porque VentPy usa g = 9.81 m/s²
(exponente 5.2576) y la ISO usa g₀ = 9.80665 (5.25588). La diferencia es
menor que la resolución de un barómetro de campo.

## Ejecútalo

```bash
pip install ventpy scipy
python run.py            # prints the table and checks it
python run.py output/    # also saves output/validation.csv
```

Termina en `assert`: si corre sin errores, los 20 casos están dentro de su
tolerancia. scipy solo hace falta para la red en puente.

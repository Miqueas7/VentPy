# Ejemplo 7 - Validación contra referencias independientes

[English](README.md) | [Español](README.es.md)

## Qué hace

Compara 31 resultados de VentPy con referencias que no usan el código de
VentPy e imprime el error relativo de cada uno:

| Caso | Referencia | Tolerancia |
|---|---|---|
| Red en serie (3 ramales) | Q = √(p / ΣR), ley cuadrática de Atkinson | 1e-4 |
| Red en paralelo | reparto en forma cerrada con la R equivalente | 1e-4 |
| Red en puente (7 ramales, no reducible) | `scipy.optimize.fsolve` sobre las leyes de Kirchhoff | 1e-4 |
| Nueve ramales reducidos a una resistencia (0.548 N·s²/m⁸) | McPherson (2009), fig. 7.2, pp. 7-8 y 7-9 | media unidad de la última cifra impresa |
| Red de Hardy Cross (10 ramales, no reducible), sus 10 caudales | McPherson (2009), fig. 7.5, pp. 7-17 a 7-24 | media unidad de la última cifra impresa |
| Ventilador con curva cuadrática en una red en serie | intersección en forma cerrada, con la curva corregida a la densidad del lugar | 1e-4 |
| Atmósfera estándar a 0, 1500, 3000 y 4500 m | ISO 2533:1975 (g₀ = 9.80665 m/s²) | 5e-4 |
| Caudal diésel por HP en las cuatro normas | cálculo a mano con el factor de cada norma | exacta |

La atmósfera difiere en 1.8e-4 a 4500 m porque VentPy usa g = 9.81 m/s²
(exponente 5.2576) y la ISO usa g₀ = 9.80665 (5.25588). La diferencia es
menor que la resolución de un barómetro de campo.

Los dos casos de McPherson son ejemplos resueltos impresos en *Subsurface
Ventilation Engineering*. En el segundo, el libro fija 10 m³/s en el ramal 3 y
obtiene un regulador de 11.4 N·s²/m⁸; VentPy no tiene ramales de caudal fijo, así
que esa resistencia es aquí un dato y lo que se compara son los caudales.

## Ejecútalo

```bash
pip install ventpy scipy
python run.py            # prints the table and checks it
python run.py output/    # also saves output/validation.csv
```

Termina en `assert`: si corre sin errores, los 31 casos están dentro de su
tolerancia. scipy solo hace falta para la red en puente.

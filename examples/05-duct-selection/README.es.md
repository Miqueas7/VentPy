# Ejemplo 5 - Selección del diámetro del ducto, técnico frente a económico

[English](README.md) | [Español](README.es.md)

## Qué calcula

El dimensionamiento de un ducto de ventilación auxiliar
(`DuctSizingCalculator`) para llevar 1200 m3/min por 400 m de manga flexible
espiralada (`AirwayLining.DuctFlexibleSpiral`), con una velocidad máxima del
aire de 25 m/s, con dos criterios de selección distintos:

- **Técnico** (`DuctSizingCalculator.calculate`): entre los 8 diámetros
  comerciales del catálogo (0.30 a 1.22 m), elige el **más pequeño** que
  cumple la velocidad máxima.
- **Económico** (`DuctSizingCalculator.calculate_full`): entre los diámetros
  factibles (la misma restricción de velocidad), elige el de **menor costo
  total** (energía del ventilador + capital del ducto) en un horizonte de
  operación, con una tarifa de energía de 0.12 USD/kWh, un costo del ducto de
  40 USD/(m·m de diámetro), 4000 horas de operación y una eficiencia del
  ventilador de 0.65.

## No hay comando de la CLI para este caso (fuera del alcance de la v1)

La CLI de este repositorio (`python/ventpy/cli.py`) expone 5 subcomandos:
`demand`, `gas-limits`, `coverage`, `network`, `fan`. Ninguno envuelve a
`DuctSizingCalculator`: agregar un subcomando `duct` exigiría decidir su
esquema de entrada y salida (¿un solo ducto, o una comparación técnica y
económica como este ejemplo? ¿cómo se expone `EconomicParams`, que es
opcional?), una decisión sobre el alcance de la CLI que se dejó fuera de la
v1 a propósito. Este ejemplo documenta el caso con la API hasta que ese
subcomando exista.

## Salida esperada

| Criterio  | Diámetro | Costo total  |
|-----------|----------|--------------|
| Técnico   | 1.07 m   | ~137712 USD  |
| Económico | 1.22 m   | ~82101 USD   |

El diámetro económico (1.22 m) es **mayor** que el técnico (1.07 m): NO es
«el más pequeño que cumple» sino el de menor costo total. Aun así cuesta
**~40% menos** en el horizonte de operación: un ducto más ancho baja la
velocidad del aire y, con ella, la caída de presión y el consumo de energía
del ventilador; ese ahorro de energía pesa más que el mayor costo de capital
del ducto más ancho.

## Fundamento (literatura de ingeniería, NO normativa)

La física de la resistencia del ducto usa las tablas de Atkinson de
McPherson (2009), Cap. 5 (a través de `AtkinsonCalculator`, que
`DuctSizingCalculator` reutiliza internamente). La lista de diámetros
comerciales (`{0.30, 0.40, 0.50, 0.60, 0.76, 0.91, 1.07, 1.22}` m) y la
velocidad máxima por defecto son **parámetros de ingeniería del proyecto,
NO normativos**: documentados como tales en `include/ventpy/duct.hpp`.

## Ejecútalo

```bash
python examples/05-duct-selection/run.py
```

El script usa solo la API pública de `ventpy` (`DuctSizingParams`,
`EconomicParams`, `DuctSizingCalculator`) y termina en `assert`.

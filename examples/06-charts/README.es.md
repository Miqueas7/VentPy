# Ejemplo 6 - Todos los gráficos

[English](README.md) | [Español](README.es.md)

## Qué hace

Arma los 28 gráficos de `ventpy.visualization` con los casos de los ejemplos
1 a 5, 9, 10 y 11 (frente con 15 trabajadores a 4200 msnm, levantamiento de
cobertura, red con el ventilador AX-001, selección de ducto y diseño de
ventilador) y otros casos sintéticos (disparo de 100 kg, polvo con 5 % de
sílice, labor caliente a 400 m de profundidad). Cada figura mide 16 cm de
ancho, el ancho útil de una página A4 en Word.

```bash
pip install ventpy[viz]
python run.py          # writes the figures to ./output/
python run.py img      # regenerates the figures of this README (./img/)
```

El script verifica sus propios números con `assert`: el caudal total del
ejemplo 1 (412 m³/min), el déficit del ejemplo 3 (66 m³/min), el punto de
operación del ejemplo 4 (2797 m³/min) y el diámetro del ejemplo 5 (1.22 m).

## Los gráficos

| Archivo | Función | Qué muestra |
|---|---|---|
| 01 | `plot_flow_comparison` | Caudal por criterio, fugas y total |
| 02 | `plot_flow_breakdown` | Participación de cada criterio en la demanda |
| 03 | `plot_altitude_corrections` | Presión, densidad, factor volumétrico, de-rating diésel y O₂ según la altitud |
| 04 | `plot_personnel_flow_vs_altitude` | Caudal por persona de las cuatro normas |
| 05 | `plot_diesel_flow` | Caudal diésel según la potencia, por norma |
| 06 | `plot_demand_sensitivity` | Tornado: cuánto mueve cada parámetro el caudal total |
| 07 | `plot_blasting_flow_vs_time` | Caudal de voladura según el tiempo de dilución |
| 08 | `plot_dust_flow` | Caudal por polvo según la supresión y la sílice |
| 09 | `plot_thermal_flow_vs_temperature` | Caudal térmico y la zona que la ventilación no alcanza |
| 10 | `plot_leakage` | Caudal en el ventilador según el factor de fugas |
| 11 | `plot_gas_limits` | Límites de exposición por gas y por norma |
| 12 | `plot_coverage` | Requerido frente a medido por zona |
| 13 | `plot_station_velocities` | Velocidad de cada estación frente a la franja de la norma |
| 14 | `plot_balance_by_year` | Balance de aire y cobertura por año |
| 15 | `plot_fan_operating_point` | Curva del ventilador, curva del sistema y punto de operación |
| 16 | `plot_fan_altitude` | La misma curva a varias altitudes |
| 17 | `plot_system_curves` | Curvas P = R·Q² de varias resistencias |
| 18 | `plot_network` | Diagrama de la red resuelta |
| 19 | `plot_pressure_losses` | Adónde se va la presión |
| 20 | `plot_pressure_profile` | Presión a lo largo de un recorrido |
| 21 | `plot_duct_options` | Costos e hidráulica por diámetro de ducto |
| 22 | `plot_fan_design` | Ventilador diseñado por semejanza: su familia de curvas y su punto de trabajo |
| 23 | `plot_gauging_trend` | Tendencia de la cobertura y las fugas de aforos periódicos, con su banda de predicción |
| 24 | `plot_temperature_by_year` | Temperaturas de roca y aire por año y nivel, con las franjas de 24 y 29 °C |
| 25 | `plot_methane_by_year` | Caudal para diluir el metano por año y zona, frente al caudal suministrado |
| 26 | `plot_energy_by_year` | Energía de ventilación por año, apilada por ventilador, con el total con variador de frecuencia donde aplica |
| 27 | `plot_gas_forecast` | Pronóstico a corto plazo de lecturas de gas, en % del límite, con su banda de predicción (no es un sistema de alarma) |
| 28 | `plot_compliance` | Margen de cada comprobación normativa frente a su límite, con las no reguladas y las que no tienen dato |

![Red de ventilación](img/18_network.png)
![Punto de operación del ventilador](img/15_fan.png)
![Selección de ducto](img/21_duct.png)

# Ejemplo 6 — Todos los gráficos

## Qué hace

Arma los 21 gráficos de `ventpy.visualization` con los casos de los ejemplos 1
a 5 (frente de 15 trabajadores a 4200 msnm, levantamiento de cobertura, red con
ventilador AX-RED y selección de ducto) y otros sintéticos (voladura de 100 kg,
polvo con 5 % de sílice, labor caliente a 800 m de profundidad). Cada figura
sale a 16 cm de ancho, el ancho útil de una página A4 en Word.

```bash
pip install ventpy[viz]
python run.py          # escribe las figuras en ./salida/
python run.py img      # regenera las figuras de este README (./img/)
```

El script verifica sus propios números con `assert`: el caudal total del
ejemplo 1 (1923 m³/min), el déficit del ejemplo 3 (66 m³/min), el punto de
operación del ejemplo 4 (2797 m³/min) y el diámetro del ejemplo 5 (1,22 m).

## Los gráficos

| Archivo | Función | Qué muestra |
|---|---|---|
| 01 | `plot_flow_comparison` | Caudal por criterio, fugas y total |
| 02 | `plot_flow_breakdown` | Peso de cada criterio en la demanda |
| 03 | `plot_altitude_corrections` | Presión, densidad, factor volumétrico, pérdida diésel y O₂ según la altitud |
| 04 | `plot_personnel_flow_vs_altitude` | Caudal por persona de las cuatro normas |
| 05 | `plot_diesel_flow` | Caudal diésel según la potencia, por norma |
| 06 | `plot_demand_sensitivity` | Tornado: cuánto mueve cada parámetro el caudal total |
| 07 | `plot_blasting_flow_vs_time` | Caudal de voladura según el tiempo de dilución |
| 08 | `plot_dust_flow` | Caudal de polvo según la supresión y la sílice |
| 09 | `plot_thermal_flow_vs_temperature` | Caudal térmico y zona no alcanzable por ventilación |
| 10 | `plot_leakage` | Caudal en el ventilador según el factor de fugas |
| 11 | `plot_gas_limits` | Límites de exposición por gas y por norma |
| 12 | `plot_coverage` | Requerido contra medido por zona |
| 13 | `plot_station_velocities` | Velocidad de cada estación contra la franja de la norma |
| 14 | `plot_balance_by_year` | Balance de aire y cobertura por año |
| 15 | `plot_fan_operating_point` | Curva del ventilador, curva del sistema y punto de operación |
| 16 | `plot_fan_altitude` | La misma curva a varias altitudes |
| 17 | `plot_system_curves` | Curvas P = R·Q² de varias resistencias |
| 18 | `plot_network` | Esquema de la red resuelta |
| 19 | `plot_pressure_losses` | Dónde se va la presión |
| 20 | `plot_pressure_profile` | Presión a lo largo de un recorrido |
| 21 | `plot_duct_options` | Costos e hidráulica por diámetro de ducto |

![Red de ventilación](img/18_red.png)
![Punto de operación del ventilador](img/15_ventilador.png)
![Selección de ducto](img/21_ducto.png)

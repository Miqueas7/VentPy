# VentPy

[English](https://github.com/Miqueas7/VentPy/blob/master/README.md) | [Español](https://github.com/Miqueas7/VentPy/blob/master/README.es.md)

[![PyPI version](https://img.shields.io/pypi/v/ventpy)](https://pypi.org/project/ventpy/)
[![Python versions](https://img.shields.io/pypi/pyversions/ventpy)](https://pypi.org/project/ventpy/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/Miqueas7/VentPy/blob/master/LICENSE)
[![Tests](https://img.shields.io/github/actions/workflow/status/Miqueas7/VentPy/tests.yml?branch=master&label=tests)](https://github.com/Miqueas7/VentPy/actions/workflows/tests.yml)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25163537.svg)](https://doi.org/10.5281/zenodo.25163537)

> **Documentación:** **https://miqueas.dev/ventpy** — bilingüe, con casos resueltos, las tablas normativas generadas desde la propia librería y la matriz de trazabilidad que cruza cada artículo con su código y su prueba.
>
> Por dónde empezar: [Instalación](https://miqueas.dev/ventpy/guia/instalacion/) · [Primer cálculo](https://miqueas.dev/ventpy/guia/primer-calculo/) · [El resultado auditable](https://miqueas.dev/ventpy/guia/resultado-auditable/) · [Casos resueltos](https://miqueas.dev/ventpy/casos/demanda/) · [Criterios de ingeniería](https://miqueas.dev/ventpy/fundamento/criterios/)

Cálculos de ventilación subterránea de alto rendimiento para Python, respaldados por un núcleo en C++20.

VentPy ayuda a ingenieros de minas a estimar la demanda de ventilación en operaciones subterráneas mediante una API auditable que cubre personal, flotas diesel, voladura, polvo, carga térmica, correcciones atmosféricas, diseño de ductos/red, selección de ventilador y el cumplimiento normativo de las mediciones, actualmente bajo los marcos regulatorios peruano (`DS 024-2016-EM` / `DS 023-2017-EM`), chileno (`DS 132` / `DS 594`), colombiano (`Decreto 1886 de 2015`) y mexicano (`NOM-023-STPS-2012` / `NOM-010-STPS-2014`; minas de carbón: `NOM-032-STPS-2008`), con preajustes para minas de carbón en Perú, Colombia y México. Los cálculos corren en un núcleo C++ tipado y probado en vez de una hoja de cálculo: cada resultado trae su criterio gobernante y su cita normativa, no solo un número.

## Qué hace VentPy

- Demanda de caudal por personal (escala de `DS 024-2016-EM, Art. 247` por altitud / `DS 132, Art. 138`)
- Demanda de caudal por flota diesel con el factor por HP de la norma, y verificación aparte de la dilución de CO/NO2 según el tier de emisión del motor
- Dilución de gases de voladura
- Caudal por polvo respirable y por carga térmica, integrados a la demanda consolidada
- Ajustes por fugas en ventilación con ductos
- Correcciones atmosféricas por altitud (presión, densidad, presión parcial de oxígeno)
- Demanda consolidada de ventilación con selección del factor gobernante (`VentilationGovernor`)
- Análisis de cobertura/déficit: caudal medido vs. requerido, por zona y para toda la mina
- Resistencia de Atkinson en labores y dimensionamiento de ducto (criterio técnico y económico)
- Balance de red de ventilación por el método de Hardy Cross, con detección automática de mallas
- Curva de ventilador, punto de operación y margen de stall, independiente o acoplado a una red
- Límites máximos permisibles (LMP) de gases regulados, por norma
- Minas de carbón en Perú, Colombia y México: zonas gaseadas, factor diésel según el CO del escape y velocidad mínima por tipo de vía
- Cumplimiento normativo de las mediciones en 13 temas (balance de aire, intervalo de aforo, panel del ventilador principal, reingreso, gases del escape y del ambiente diésel, ventilación auxiliar, polvo, metano, frecuencia de medición de metano, exposición a gases, velocidad del aire y carga térmica), cada comprobación con su límite, su margen y su artículo
- Límites de exposición corregidos por jornada, y carga térmica por TGBH o temperatura efectiva, tal como los fija cada norma
- Una interfaz de línea de comandos `ventpy` y un módulo opcional de gráficos (uno por cálculo, listo para informes en Word) con reportes HTML

## Soporte multi-norma

VentPy trae preajustes oficiales para los cuatro países, minas de carbón incluidas, cada constante citando su artículo:

```python
import ventpy

peru = ventpy.calculate_personnel_flow(15, 4200.0, ventpy.RegulatoryConfig.peru())
chile = ventpy.calculate_personnel_flow(15, 4200.0, ventpy.RegulatoryConfig.chile())
colombia = ventpy.calculate_personnel_flow(15, 4200.0, ventpy.RegulatoryConfig.colombia())
mexico = ventpy.calculate_personnel_flow(15, 4200.0, ventpy.RegulatoryConfig.mexico())

print(f"Peru:     {peru.q_personnel} m3/min ({peru.flow_per_person_base} m3/min/person)")
print(f"Chile:    {chile.q_personnel} m3/min ({chile.flow_per_person_base} m3/min/person)")
print(f"Colombia: {colombia.q_personnel} m3/min ({colombia.flow_per_person_base} m3/min/person)")
print(f"Mexico:   {mexico.q_personnel} m3/min ({mexico.flow_per_person_base} m3/min/person)")
```

Salida:

```
Peru:     90.0 m3/min (6.0 m3/min/person)
Chile:    45.0 m3/min (3.0 m3/min/person)
Colombia: 90.0 m3/min (6.0 m3/min/person)
Mexico:   23.0 m3/min (1.5 m3/min/person)
```

- `RegulatoryConfig.peru()`: `DS 024-2016-EM` / `DS 023-2017-EM`.
- `RegulatoryConfig.chile()`: `DS 132`, Reglamento de Seguridad Minera (los límites de gases también usan el `DS 594`).
- `RegulatoryConfig.colombia()`: `Decreto 1886 de 2015`, Reglamento de Seguridad en las Labores Mineras Subterráneas (consolidado con el `Decreto 944 de 2022`). Un solo escalón de altitud a los 1.500 msnm; 6 m³/min por HP.
- `RegulatoryConfig.mexico()`: `NOM-023-STPS-2012`, para minas subterráneas que no son de carbón. No escala por altitud; los límites de gases llegan por remisión a la `NOM-010-STPS-2014`. Las minas de carbón se rigen por la `NOM-032-STPS-2008`: usa `mexico_coal()`.
- `RegulatoryConfig.chile_small_mining()`: `DS 132`, Título XV, para faenas de hasta 5.000 t/mes (3 m³/min por HP, Art. 627, y los aforos del Art. 628).
- `RegulatoryConfig.chile_coal()`: `DS 132`, Título V. Los caudales y velocidades de `chile()` (Art. 266), el metano de los Arts. 274, 279 y 285, y el polvo de carbón bituminoso del `DS 594`, Art. 66 (1,7 mg/m³).
- `RegulatoryConfig.peru_coal()`: `DS 024-2016-EM`, Arts. 258 y 259. 4,5 m³/min por persona hasta 1.500 msnm, aumentados con los porcentajes del Art. 247 (6,3 / 7,65 / 9,0), y el doble en zona gaseada (`ch4_percent` sobre 0,5 %).
- `RegulatoryConfig.colombia_coal()`: `Decreto 1886 de 2015` para minas de carbón. 4 m³/min por HP si `diesel_exhaust_co_ppm` no pasa de 800 ppm (Art. 54 par. 2, también con `colombia()`), y la velocidad mínima del Art. 56 según `coal_airway`.
- `RegulatoryConfig.mexico_coal()`: `NOM-032-STPS-2008`, norma propia (`RegulatoryStandard.NOM032_Mexico`). 3 m³/min por trabajador, 6 m³/min por HP y de 0,5 a 8,0 m/s; no toma ningún valor de la `NOM-023-STPS-2012`.
- `RegulatoryConfig.for_standard(standard)` construye un preajuste a partir de un miembro del enum `RegulatoryStandard`. Las tablas y el flag `--standard` de la CLI reciben los nombres `peru`, `chile`, `colombia`, `mexico`, `chile-small-mining`, `chile-coal`, `peru-coal`, `colombia-coal` y `mexico-coal`.

Donde una norma no regula un concepto (tiempo de dilución tras la voladura, fugas en ductos, velocidad mínima fuera del carbón en Colombia, oxígeno mínimo en labores en México), la cita impresa lo declara y atribuye el valor a criterio de ingeniería.

Agregar la norma de otro país es la contribución que más necesita VentPy — ver [Contribuir](#contribuir).

## Estado del proyecto

VentPy se encuentra en **beta**. Los cálculos de personal, diesel, voladura, polvo, térmico, cobertura, red, ventilador y atmósfera están implementados, probados (428 pruebas en C++ y 1545 en Python, incluidas pruebas basadas en propiedades y de escala hasta 500 ramales) y expuestos a Python para todos los preajustes.

> **En la 0.5.0 cambia la demanda.** El cálculo completo se comparó con cálculos publicados de los cuatro países y se retiraron cuatro criterios propios: el caudal por persona y por HP es el de la norma, sin corrección adicional por altitud (ahora es la opción `altitude_correction`); la velocidad mínima solo cuenta en frentes con sección dada, como término propio `q_velocity_m3min`, nunca en el total de mina; en frentes, tajos y rampas el personal se suma al diésel; y con el Decreto 1886 de 2015 y la NOM-023-STPS-2012 la dilución de gases de voladura se informa pero no se suma. También cambian tres valores por defecto: la supresión de polvo con agua solo cuenta si se declara en `DustParams.water_suppression` (antes venía activa, al 70 %); el caudal por velocidad mínima usa la velocidad de la norma y no un valor de ingeniería por tipo de labor; y el piso térmico de 30 m/min se mantiene sobre 29 °C. Si calculaste una demanda con la 0.4.0 o anterior, vuelve a calcularla. El detalle está en el [registro de cambios](https://github.com/Miqueas7/VentPy/blob/master/CHANGELOG.md).
>
> **En la 0.4.0 cambia el caudal diésel.** Hasta la 0.3.1 el caudal diésel era el mayor entre el factor por HP de la norma y la dilución de CO y NOx, con todo el NOx tomado como NO2, así que la dilución del NOx mandaba en todas las normas (unas cuatro veces la cifra del DS 024-2016-EM). Desde la 0.4.0 `q_diesel` es siempre la cifra del factor por HP de la norma. La dilución de CO y NO2 se informa como verificación de ingeniería, con el NO2 igual al 15 % del NOx (NAEI del Reino Unido, 2012) salvo que `DieselEquipment.no2_fraction_of_nox` diga otra cosa, y deja un aviso cuando supera la cifra de la norma. Con el límite de NO2 de 0,2 ppm de los preajustes colombiano y mexicano ese aviso es frecuente.

> **En la 0.3.0 cambia el caudal de voladura.** Hasta la 0.2.1, declarar `gas_volume_per_kg` hacía que la voladura se calculara como volumen de gases entre tiempo de dilución, sin llevarlo a un límite de exposición: el resultado era del orden de 1 m³/min. Desde la 0.3.0 la voladura se calcula por defecto por dilución de CO y NOx, y `gas_volume_per_kg` solo fija el volumen de gases que se reporta. Si calculaste una demanda con voladura y ese parámetro, recalcúlala: el caudal de voladura sube varios órdenes de magnitud y puede pasar a gobernar. Con el preajuste peruano ese modelo es criterio de ingeniería para el frente; el total de mina (`ZoneType.GeneralMine`) sigue el Anexo 38 del DS 024-2016-EM: con equipos diésel la voladura no se suma y, sin ellos, rige el mayor entre el total y `Q_Ex = A × V × N`. Detalle en el [`CHANGELOG.md`](https://github.com/Miqueas7/VentPy/blob/master/CHANGELOG.md).
>
> **En la 0.2.1 cambian las citas, no los números.** Hasta la 0.2.0, todo resultado citaba el marco peruano aunque se construyera con `RegulatoryConfig.chile()`: el caudal era correcto, pero la referencia legal impresa junto a él no. Desde la 0.2.1 la cita sigue a la norma configurada, y donde el `DS 132` no regula un concepto, la cita lo declara explícitamente en vez de tomar prestado un artículo peruano. Si emitiste informes con el preajuste chileno, conviene reemitirlos.

> **Los resultados cambian entre 0.1.0 y 0.2.0.** La versión 0.2.0 corrige tres citas normativas del núcleo. Si calculaste algo con 0.1.0, conviene rehacerlo, especialmente por encima de 1.500 msnm.
>
> - **Escala de caudal por persona** (`DS 024-2016-EM, Art. 247`): ahora es 3/4/5/6 m³/min por persona con umbrales en 1.500 / 3.000 / 4.000 msnm, que es el texto vigente del artículo. La 0.1.0 usaba una escala 3/4/5 con umbrales solo en 3.000 y 4.000 msnm, y calculaba de menos para toda mina por encima de 1.500 msnm.
> - **Polvo respirable**: la cita correcta es el `Art. 111` (límite de 3 mg/m³ para jornada de 8 h, con paralización obligatoria de la labor si se supera), no "Art. 103-107" como se citaba antes.
> - **Temperatura efectiva máxima**: la cita "Art. 240: 30 °C" no existe en la norma vigente, proviene del derogado `DS 055-2010-EM`. El criterio aplicable es el `Art. 252 lit. d` (velocidad mínima de 30 m/min con temperatura seca entre 24 y 29 °C) más el `Art. 104` / Anexo 13 para estrés térmico.

## Instalación

```bash
pip install ventpy
```

Hay ruedas precompiladas para Python 3.9 a 3.15 en Linux, macOS y Windows, así que no se necesita compilador ni CMake.

Para renderizado de gráficos y generación de reportes HTML, instala el extra de visualización:

```bash
pip install ventpy[viz]
```

## Inicio rápido

```python
import ventpy

config = ventpy.RegulatoryConfig.peru()
governor = ventpy.VentilationGovernor(config)

inp = ventpy.VentilationInput()
inp.zone_type = ventpy.ZoneType.DevelopmentFace
inp.num_workers = 15
inp.altitude_masl = 4200.0

result = governor.calculate_total_demand(inp)

print(f"Q_total = {result.q_total_m3min} m3/min")
print(f"Q_total = {result.q_total_cfm:.1f} cfm")
print(f"Governing factor = {result.governing_factor}")
```

Salida:

```
Q_total = 104.0 m3/min
Q_total = 3672.7 cfm
Governing factor = personnel (Q_Per)
```

Catorce ejemplos resueltos y auto-verificables (cada `run.py` afirma sus propios números documentados) viven en [`examples/`](https://github.com/Miqueas7/VentPy/tree/master/examples/), cubriendo demanda limitada por diésel, el preajuste chileno, cobertura y déficit (con la tendencia de los aforos periódicos), un ventilador acoplado a una red, dimensionamiento de ducto, los 28 gráficos, validación contra referencias independientes, una mina sintética completa, cálculo por tablas (con el balance de aire, las temperaturas de roca y aire, el metano y la energía de los ventiladores de un plan de minado, y un pronóstico de gases a corto plazo), diseño de ventilador por semejanza, el cumplimiento normativo de las mediciones de una mina, once problemas de libro, cuatro redes publicadas y siete problemas de examen.

## Cálculo por tablas

`ventpy.tables` calcula una tabla completa en una sola llamada: una fila por escenario, con los mismos nombres de columna que las tablas de la CLI. Recibe una lista de diccionarios o un DataFrame de pandas y devuelve el mismo tipo de objeto. pandas es opcional.

```python
import pandas as pd
from ventpy import tables

scenarios = pd.DataFrame({
    "scenario": ["Ramp 4200", "Stope 12"],
    "zone_type": ["Ramp", "Stope"],
    "num_workers": [6, 12],
    "altitude_masl": [4200, 4200],
    "face_area_m2": [16, 20],
})
result = tables.demand_table(scenarios, standard="peru")
print(result[["scenario", "governing_factor", "q_total_m3min"]])
```

Una columna desconocida o una fila inválida detiene la corrida antes de calcular, y el error lista las filas por número. `coverage_table`, `network_table` y `balance_table` (el plan de minado año por año, con el primer año en déficit) funcionan igual; ver [`examples/09-tables`](https://github.com/Miqueas7/VentPy/tree/master/examples/09-tables).

## Cumplimiento normativo

`tables.compliance_table` verifica mediciones contra una norma: una fila por medición, con un `id`, un `topic` y las columnas de ese tema. Devuelve una fila por comprobación con `measured`, `limit`, `comparison`, `status`, `margin`, `citation` y `notes`.

```python
from ventpy import tables

rows = [
    {"id": "MINE", "topic": "air_balance", "q_in_m3min": 5200, "q_out_m3min": 4600},
    {"id": "FAN-1", "topic": "main_fan_panel", "fan_q_m3min": 3400, "has_control_panel": "no"},
    {"id": "RP-450", "topic": "auxiliary_ventilation", "single_access": "yes",
     "advance_m": 85, "has_auxiliary_fan": "yes", "duct_to_face_m": 12},
]
for r in tables.compliance_table(rows, standard="peru"):
    margin = "-" if r["margin"] is None else f"{r['margin']:.1%}"
    print(f"{r['id']:<7} {r['check']:<24} {r['status']:<14} {margin}")
```

Salida:

```
MINE    balance                  non_compliant  -15.4%
FAN-1   control_panel            non_compliant  -
RP-450  auxiliary_fan_required   compliant      -
RP-450  duct_to_face             compliant      20.0%
```

`status` es `compliant` (cumple), `non_compliant` (no cumple), `not_regulated` (la norma no fija el valor, y la cita lo dice) o `insufficient_data` (una celda vacía es «no medido», nunca un cumplimiento). Los 13 temas y sus columnas están en el docstring de `compliance_table` y en [`examples/11-compliance`](https://github.com/Miqueas7/VentPy/tree/master/examples/11-compliance). `shift_factor`, `heat_index` y `heat_limit` también se usan por separado.

Desde la 0.5.0 los avisos, los errores y la CLI de VentPy están solo en inglés; los nombres oficiales de las normas no se traducen. Las equivalencias están en [`GLOSSARY_ES_EN.md`](https://github.com/Miqueas7/VentPy/blob/master/GLOSSARY_ES_EN.md).

## Interfaz de línea de comandos

Instalar VentPy también instala el comando `ventpy`, una capa de presentación delgada sobre la misma API pública (sin lógica de cálculo propia) con 13 subcomandos; `ventpy -h` los lista todos. La entrada es una tabla CSV o Excel y `--out result.csv` guarda el resultado como tabla:

- `ventpy demand <scenarios.csv> [--fleet fleet.csv] [--standard NORMA] [--out ARCHIVO]`: demanda total de ventilación, una fila por escenario
- `ventpy gas-limits [--standard NORMA] [--gas GAS] [--out ARCHIVO]`: límites máximos permisibles (LMP) de gases regulados
- `ventpy coverage <zones.csv> [--stations stations.csv] [--standard ...] [--out ARCHIVO]`: análisis de déficit/cobertura de un levantamiento de zonas
- `ventpy network <branches.csv> [--singularities ARCHIVO] [--standard ...] [--out ARCHIVO]`: balance de una red de ventilación (Hardy Cross)
- `ventpy fan <curve.csv> (--resistance R | --branches branches.csv --fan-branch ID) [--out ARCHIVO]`: punto de operación de un ventilador (independiente o acoplado a una red)
- `ventpy fan-design <family.csv> --flow Q --pressure P --catalog-diameter D --catalog-speed N [--plot fan.png] [--out ARCHIVO]`: diámetro y velocidad de un ventilador por semejanza, con el motor y el gráfico de sus curvas
- `ventpy compliance <measurements.csv> [--standard NORMA] [--as-of MM/DD/YYYY] [--out ARCHIVO]`: cumplimiento normativo de las mediciones, una fila por comprobación

`NORMA` es una de `peru` (la que va por defecto), `chile`, `colombia`, `mexico`, `chile-small-mining`, `chile-coal`, `peru-coal`, `colombia-coal` y `mexico-coal`.

Los códigos de salida son significativos: `0` éxito, `1` entrada inválida, `2` un resultado calculado pero no confiable (una red que no convergió, una zona en déficit, un punto de operación de ventilador fuera de su curva de catálogo, una comprobación que no cumple). Ver la ayuda de cada subcomando (`ventpy <subcomando> -h`).

```
$ ventpy gas-limits --standard peru --gas CO
standard: DS024_Peru
gas: CO
unit: PPM
twa_8h: 25.0
stel: None
ceiling: None
floor_min: None
regulation_ref: DS 024-2016-EM, Anexo 15, row 33 (via Art. 246)
```

## API principal

VentPy expone 133 nombres públicos (`ventpy.__all__`). Puntos de entrada principales:

- `RegulatoryConfig` (`.peru()`, `.chile()`, `.colombia()`, `.mexico()`, `.chile_small_mining()`, `.chile_coal()`, `.peru_coal()`, `.colombia_coal()`, `.mexico_coal()`, `.for_standard(...)`), `regulation_reference(topic, config)` / `RegulatoryTopic`
- `VentilationGovernor`, `VentilationInput`
- `DieselFleet`, `AtmosphericParams`, `PersonnelParams`, `BlastingParams`, `DustParams`, `ThermalParams`

Calculadores directos:

- `calculate_personnel_flow`, `calculate_diesel_flow`, `calculate_blasting_flow`, `calculate_dust_flow`, `calculate_thermal_flow`, `calculate_atmospheric_corrections`

Red, ducto y ventilador:

- `AtkinsonCalculator`, `DuctSizingCalculator`, `NetworkSolver`, `FanCalculator`

Cobertura y límites de gases:

- `CoverageCalculator`, `gas_limits(standard)`, `lmp_for(standard, gas)`
- `TrendCalculator` (tendencia por mínimos cuadrados con intervalo de predicción, para aforos periódicos), `student_t_quantile`
- `project_thermal` / `ThermalProjection` (temperaturas de roca y aire para el caudal que llega a una labor, año por año)
- `project_methane` / `MethaneProjection` / `methane_specific_emission` (emisión de metano y caudal de dilución de una mina de carbón, año por año, y la emisión específica a partir de un aforo del retorno)
- `project_fan_energy` / `FanEnergyParams` / `FanEnergyProjection` (potencia, energía y costo de un ventilador en un año del plan, con el escenario de variador de frecuencia por las leyes de afinidad)
- `forecast_gas` / `GasForecast` (pronóstico a corto plazo de lecturas de gas a intervalos regulares por el suavizado exponencial de Holt, con su banda de predicción; no es un sistema de alarma)

Cumplimiento, jornada y carga térmica:

- `ComplianceCalculator` / `ComplianceCheck` / `ComplianceStatus` (una comprobación por tema, con su límite, su margen y su cita), `tables.compliance_table`
- `shift_factor` / `ShiftFactor` (límites corregidos por jornada), `altitude_factor_chile`
- `heat_index` / `heat_limit` / `Workload` / `workload_from_metabolic_chile` (TGBH o temperatura efectiva y su límite)

Utilidades:

- `calculate_pressure_kpa`, `calculate_density_kg_m3`, `calculate_volume_correction_factor`, `calculate_diesel_derate_factor`, `get_min_velocity`, `min_air_velocity_mpm`, `max_air_velocity_mpm`, `dilution_target_ppm`, `timber_production_factor`, `safety_ceil`, `safety_ceil_decimals`

## Visualización

`ventpy.visualization` dibuja un gráfico por cada cálculo, listo para un informe en Word o para una clase. Cada valor dibujado sale de una función de VentPy, y la cita normativa o bibliográfica al pie de cada gráfico sale del propio resultado, así que sigue la norma configurada.

| | |
|---|---|
| ![Red de ventilación](https://raw.githubusercontent.com/Miqueas7/VentPy/master/examples/06-charts/img/18_network.png) | ![Punto de operación del ventilador](https://raw.githubusercontent.com/Miqueas7/VentPy/master/examples/06-charts/img/15_fan.png) |
| ![Cobertura por zona](https://raw.githubusercontent.com/Miqueas7/VentPy/master/examples/06-charts/img/12_coverage.png) | ![Caudal por persona según la altitud](https://raw.githubusercontent.com/Miqueas7/VentPy/master/examples/06-charts/img/04_personnel_altitude.png) |

| Familia | Funciones |
|---|---|
| Demanda | `plot_flow_comparison`, `plot_flow_breakdown`, `plot_altitude_corrections`, `plot_personnel_flow_vs_altitude`, `plot_diesel_flow`, `plot_demand_sensitivity` (tornado), `create_dashboard`, `generate_html_report` |
| Criterios | `plot_blasting_flow_vs_time`, `plot_dust_flow`, `plot_thermal_flow_vs_temperature`, `plot_leakage`, `plot_gas_limits` |
| Cobertura | `plot_coverage`, `plot_station_velocities`, `plot_balance_by_year`, `plot_gauging_trend`, `plot_temperature_by_year`, `plot_methane_by_year`, `plot_energy_by_year`, `plot_gas_forecast` |
| Ventilador y ducto | `plot_fan_operating_point`, `plot_fan_altitude`, `plot_duct_options` |
| Red | `plot_system_curves`, `plot_pressure_losses`, `plot_network`, `plot_pressure_profile` |
| Cumplimiento | `plot_compliance` |

```python
import ventpy
from ventpy import visualization as viz

entrada = ventpy.VentilationInput()
entrada.zone_type = ventpy.ZoneType.DevelopmentFace
entrada.num_workers = 15
entrada.altitude_masl = 4200.0
resultado = ventpy.VentilationGovernor(ventpy.RegulatoryConfig.peru()).calculate_total_demand(entrada)
fig, ax = viz.plot_flow_comparison(resultado)
viz.savefig("demanda.png", fig=fig, width_cm=16)   # 16 cm de ancho a 300 dpi: una página A4 en Word
```

Los gráficos vienen en dos temas, `VentPyStyle.report()` (el que sale por defecto) y `VentPyStyle.editorial()`, y los colores se definen por rol, así que una línea les pone los colores de tu empresa:

```python
from ventpy import visualization as viz

viz.set_default_style(viz.VentPyStyle.report(primary="#1C1917", accent="#C2410C"))
```

[`examples/06-charts`](https://github.com/Miqueas7/VentPy/tree/master/examples/06-charts) arma los 28 gráficos con los casos de los ejemplos 1 a 5 y 9 a 11. El renderizado requiere `matplotlib` 3.8 o posterior, incluido en el extra `viz` (`pip install ventpy[viz]`).

## Contribuir

Ver [`CONTRIBUTING.md`](https://github.com/Miqueas7/VentPy/blob/master/CONTRIBUTING.md). La contribución más buscada es agregar la norma de otro país, siguiendo el patrón del preajuste chileno (`RegulatoryConfig::chile()`): ubicar los valores en el reglamento, citar cada artículo, agregar un preajuste y agregar un test con un caso conocido. Ver [`CHANGELOG.md`](https://github.com/Miqueas7/VentPy/blob/master/CHANGELOG.md) para el historial completo de versiones.

## Cómo citar

Si VentPy te sirve en tu trabajo, cítalo así (los metadatos están en [`CITATION.cff`](https://github.com/Miqueas7/VentPy/blob/master/CITATION.cff)):

> Quintanilla Ventura, M. (2026). *VentPy: underground mine ventilation demand, coverage and network calculations*
> (versión 0.5.1) [Software]. https://doi.org/10.5281/zenodo.25163537

Cada resultado indica además su criterio y la norma que cita; cita también esa norma original.

## Descargo de ingeniería

VentPy es una librería de cálculo, no un sustituto del criterio ingenieril, los aforos de ventilación, las mediciones de campo ni la revisión regulatoria.

Úsalo como apoyo computacional. Las decisiones finales de diseño de ventilación siguen siendo responsabilidad del ingeniero competente a cargo.

## Licencia

MIT — ver [`LICENSE`](https://github.com/Miqueas7/VentPy/blob/master/LICENSE).

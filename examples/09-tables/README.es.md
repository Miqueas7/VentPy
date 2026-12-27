# Ejemplo 9 - Cálculo en lote a partir de tablas

[English](README.md) | [Español](README.es.md)

## Qué calcula

La demanda de ventilación de cuatro escenarios en una sola llamada y después el plan de minado año por año. Los escenarios y su
flota diésel salen de dos archivos CSV; `ventpy.tables.demand_table` los lee como
tablas y devuelve una fila por escenario. Datos sintéticos.

| Archivo | Una fila es | Columnas |
|---|---|---|
| `scenarios.csv` | un escenario | `scenario`, los campos de `VentilationInput`, `standard` opcional y `blasting_params.*` para los datos anidados de la voladura |
| `fleet.csv` | una máquina | `scenario` y los campos de `DieselEquipment` |

Una celda vacía quiere decir «no dado»: se mantiene el valor por defecto de la librería. Un escenario
cuyas celdas `blasting_params.*` están todas vacías no tiene voladura. La columna `standard`
reemplaza la norma para esa fila (`Face S-07` usa Chile).

## Ejecútalo

```
python run.py
```

```
scenario     standard     governing                           Q total [m3/min]
Ramp 4200    DS024_Peru   personnel + diesel (Q_Per + Q_Eq)                570
Face N-02    DS024_Peru   blasting (Q_Exp)                               10352
Stope 310    DS024_Peru   personnel + diesel (Q_Per + Q_Eq)                664
Face S-07    DS132_Chile  minimum air velocity (Q_Vel)                     207

year     required   supplied  coverage %
2027          541        900      166.4%
2028          653        900      137.8%
2029          927        900       97.1%
2030         1203       1400      116.4%
2031         1698       1400       82.4%
first year in deficit: 2029

year   zone          rock C  air C  band
2027   Level 3300      28.0   25.9  24-29 C
2027   Level 3600      19.0   19.6  below 24 C
2028   Level 3300      31.0   31.2  above 29 C
2028   Level 3600      19.0   21.2  below 24 C
2029   Level 3300      34.0   36.4  above 29 C
2029   Level 3600      19.0   21.2  below 24 C
first years by zone: {'Level 3300': {'from_24_c': 2027, 'above_29_c': 2028}, 'Level 3600': {'from_24_c': None, 'above_29_c': None}}

year   zone       CH4 m3/min  dilution  supplied  coverage %
2027   Face 1           8.33      1250      1600      128.0%
2027   Return A         9.72      1042      1600      153.6%
2028   Face 1          10.00      1500      1600      106.7%
2028   Return A        11.67      1250      1600      128.0%
2029   Face 1          12.00      1800      1600       88.9%
2029   Return A        14.00      1500      1600      106.7%
first deficit year by zone: {'Face 1': 2029, 'Return A': None}

year   fan             kW      MWh      cost  VFD %
2027   Main fan     225.0   1971.0   197,100  80.0%
2028   Booster 1     42.9    375.4    37,543      -
2028   Main fan     250.0   2190.0   219,000  90.0%
2029   Booster 1     42.9    375.4    37,543      -
2029   Main fan     300.0   2628.0   262,800 100.0%
total 2027: 1,971.0 MWh, 197,100 USD; with VFD 1,009.2 MWh
total 2028: 2,565.4 MWh, 256,543 USD; with VFD 1,971.9 MWh
total 2029: 3,003.4 MWh, 300,343 USD; with VFD 3,003.4 MWh

gas  time              forecast            band  limit
CO   03/02/2027 11:00     25.54   23.02-28.06       25
CO   03/02/2027 11:25     28.75   20.37-37.12       25
CO   03/02/2027 11:55     32.59   16.42-48.76       25
NO2  03/02/2027 11:00      2.49    2.17-2.80         5
NO2  03/02/2027 11:25      3.61    0.74-6.48         5
NO2  03/02/2027 11:55      4.97    0.00-12.63        5
first time at the limit (forecast / upper band): {'Level 3300': {'CO': {'forecast': '03/02/2027 11:00', 'upper': '03/02/2027 11:00'}, 'NO2': {'forecast': None, 'upper': '03/02/2027 11:20'}}}
OK
```

En un frente, un tajo o una rampa, el caudal del personal se suma al caudal
diésel, y esa suma se compara con la voladura y con la velocidad mínima del
aire por la sección (`face_area_m2`, que no tiene valor por defecto). En
`Face N-02` gobierna la dilución de los gases de 40 kg de explosivo; en
`Face S-07`, sin diésel, gobierna la velocidad mínima del aire
(12 m2 × 15 m/min = 180 m3/min, × 1.15 por fugas = 207).

Después viene el plan de minado año por año: `lom.csv` tiene una fila por año (`year`, el
caudal que suministran los ventiladores ese año en `q_supplied_m3min` y los datos de entrada de ese
año) y `lom_fleet.csv` la flota de cada año. `tables.balance_table` da la
demanda de cada año frente a ese caudal, y `tables.first_deficit_year` el
primer año en déficit: 2029, así que el ventilador previsto para 2030 llega con un año de retraso. Es
una proyección (criterio de ingeniería), no un dictamen de cumplimiento. El año es un
número entero (2027); una fecha es un error.

Luego, las temperaturas a medida que los niveles profundizan: `lom_temperature.csv` tiene una fila por
año y nivel, con el caudal que llega al nivel, su profundidad, la temperatura de la roca
en superficie, el gradiente geotérmico, el calor de los equipos y de la
oxidación en kW y el aire de ingreso. `tables.temperature_table` da la roca virgen
y el aire estimado de cada fila: el Level 3300 pasa los 24 C en 2027 y los 29 C en 2028.
El aire deja fuera el calor de la roca, así que es una cota inferior.

Después, el metano de una mina de carbón con la norma colombiana. `tables.methane_calibration`
convierte un aforo del retorno (producción, caudal de retorno, metano a la entrada y a la salida) en la
emisión específica en m3/t: 7.0 para Return A. `lom_methane.csv` tiene una fila por año y
zona, con el sitio (`Face`, `StopeReturn` o `MainReturn`), la producción, esa emisión
específica, el metano del aire de ingreso, el factor de pico y el caudal suministrado.
`tables.methane_table` da la emisión y el caudal que mantiene el pico por debajo del
límite del sitio (1.0 % en un frente, 1.5 % en el retorno de un tajo): Face 1 necesita 1800 m3/min en
2029 y recibe 1600, así que `first_methane_deficit_years` le devuelve 2029.

Luego, la energía de los ventiladores. `lom_energy.csv` tiene una fila por año y ventilador, con el
punto de operación (caudal y presión), la eficiencia global, las horas, la tarifa y
el caudal que necesita la mina ese año. `tables.energy_table` da la potencia
(Q/60 x dp / eficiencia), la energía y el costo; donde la mina necesita menos aire del que
entrega el ventilador, agrega el escenario con variador de frecuencia por las leyes de afinidad: en 2027 el ventilador principal
giraría al 80 % de su velocidad y usaría 0.8^3 = 51 % de la potencia. `tables.energy_totals` suma
los ventiladores de cada año. Ninguna norma lo exige: es un criterio de ingeniería.

Y el pronóstico a corto plazo del monitoreo continuo. `gas_readings.csv` tiene el CO
y el NO2 de un sensor cada 5 minutos. `tables.gas_forecast` ajusta el suavizado exponencial de Holt
a cada serie y pronostica la hora siguiente con su banda de predicción; el límite
es el de la norma para el gas (Perú: el TWA de 8 h de 25 ppm para el CO, con un
aviso, y el STEL de 5 ppm para el NO2). `tables.first_gas_crossings` da la primera
hora en que el pronóstico y su banda superior llegan al límite: las 11:00 para el CO y, para el NO2, solo la banda,
a las 11:20. Es una proyección de la tendencia, no un sistema de alarma.

El script verifica que una fila de la tabla sea igual al mismo escenario calculado
por separado con `VentilationGovernor` y, si pandas está instalado, que
los DataFrames den los mismos números que las listas de filas.

## Otras tablas

- `balance_table(years, fleet=None)`: el balance proyectado del plan de minado, una fila por año (también `ventpy balance lom.csv --fleet lom_fleet.csv --plot balance.png`).
- `temperature_table(years)`: las temperaturas proyectadas de roca y aire, una fila por año y nivel, a partir de `lom_temperature.csv` (también `ventpy temperature lom_temperature.csv --plot temperature.png`). `first_temperature_years` da, por nivel, el primer año a 24 C o más y el primer año por encima de 29 C.
- `methane_table(years, standard)`: la emisión de metano y el caudal de dilución proyectados, una fila por año y zona, a partir de `lom_methane.csv` (también `ventpy methane lom_methane.csv --standard colombia --plot methane.png`). `methane_calibration` da la emisión específica a partir de un aforo del retorno, y `first_methane_deficit_years` el primer año en déficit por zona.
- `energy_table(fans, currency)`: la potencia, la energía y el costo proyectados de cada ventilador, una fila por año y ventilador, con el escenario de variador de frecuencia, a partir de `lom_energy.csv` (también `ventpy energy lom_energy.csv --plot energy.png`). `energy_totals` suma los ventiladores de cada año.
- `gas_forecast(readings, horizon_min, confidence, standard)`: el pronóstico a corto plazo de cada sensor y gas, una fila por paso, a partir de `gas_readings.csv` (también `ventpy gas-forecast gas_readings.csv --plot forecast.png`). `first_gas_crossings` da la primera hora en el límite. No es un sistema de alarma.
- `coverage_table(zones, stations=None)`: caudal requerido frente a medido, una fila por zona.
- `network_table(branches, singularities=None)`: una red resuelta, una fila por ramal.
- `fleet_from_table`, `fan_curve_from_table`, `fan_family_from_table`, `network_from_table`: arman un objeto a partir de muchas filas (`fan_family_from_table` da una curva por `fan_id`, la entrada de `FanCalculator.design`).

Una columna que la librería no conoce es un error antes de calcular nada,
y las filas inválidas se informan juntas, con su número de fila.

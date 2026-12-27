# Ejemplo 1 - Demanda de ventilación, frente de avance (Perú)

[English](README.md) | [Español](README.es.md)

## Qué calcula

La demanda total de ventilación (`Q_total`) de un frente de avance
(`DevelopmentFace`) con:

- 15 trabajadores, a 4200 msnm, en una sección de 12 m2
- 1 scoop diésel de 150 HP (disponibilidad 0.85, utilización 0.70)
- sin voladura (ver la nota al final)

con la norma peruana `DS 024-2016-EM` (el preajuste por defecto de
`RegulatoryConfig`).

## Comando de la CLI

La entrada son dos tablas (CSV, o Excel con las mismas columnas):
`scenarios.csv` tiene una fila por escenario y `fleet.csv` una fila por
máquina diésel, unidas por la columna `scenario`.

```bash
ventpy demand examples/01-demand-peru/scenarios.csv --fleet examples/01-demand-peru/fleet.csv
```

Agrega `--out result.csv` (o `result.xlsx`) para guardar el resultado como
tabla, una fila por escenario.

## Salida esperada (líneas relevantes)

```text
SCENARIO: Face 4200
  standard: DS024_Peru
  q_personnel_m3min: 90.0
  q_diesel_m3min: 268.0
  q_blasting_m3min: 0.0
  q_velocity_m3min: 240.0
  governing_factor: personnel + diesel (Q_Per + Q_Eq)
  q_total_m3min: 412.0
  velocity_at_face_mps: 0.49722222222222223
  velocity_ok: True
```

`q_total_m3min == 412.0` = ceil((90 + 268) × 1.15) = ceil(411.7).

## Por qué gobierna el personal más el diésel

En un frente, un tajo o una rampa, el `VentilationGovernor` suma el caudal
del personal al caudal diésel y compara esa suma con la voladura, el polvo,
el calor y la velocidad mínima del aire (`select_governing_flow`,
`include/ventpy/governor.hpp`):

`Q_governing = max(Q_Per + Q_Eq, Q_Exp, Q_Dust, Q_Thermal, Q_Vel)`

Aquí `Q_Per + Q_Eq` = 90 + 268 = 358 m3/min es mayor que `Q_Vel` (240) y no
hay voladura, así que **"personnel + diesel (Q_Per + Q_Eq)"** es el
criterio gobernante.

- `Q_Per` = 15 trabajadores × 6 m3/min = 90 (Art. 247: 6 m3/min por persona
  por encima de 4000 msnm).
- `Q_Eq` (`DieselFlowCalculator::calculate_full`,
  `include/ventpy/diesel_flow.hpp`) es el **factor por HP de la norma**
  (Art. 252 lit. e y Anexo 38: Q_Eq = 3 × HP × Dm × Fu):
  150 HP × 0.85 × 0.70 × 3 = 267.75 m3/min → 268. El factor de
  simultaneidad es 1.0 porque la norma no lo contempla: Dm × Fu ya cumple
  ese papel.

Las dos cifras son las de la norma, sin corrección adicional por altitud:
el Art. 247 ya escalona el caudal por persona según la altitud y el
Anexo 38 fija 3 m3/min por HP. La corrección por densidad que VentPy
aplicaba hasta la 0.4.0 es un criterio de ingeniería opcional,
`altitude_correction = True` (columna `altitude_correction` en `scenarios.csv`),
desactivado por defecto.

## La verificación de los gases de escape (no forma parte de Q_Eq)

Además de la cifra de la norma, VentPy calcula el aire que diluiría el CO y
el NO2 del escape hasta su límite de 8 h del Anexo 15 (por remisión del
Art. 110). Es un criterio de ingeniería: no forma parte de `Q_Eq` y, si pide
más que la norma, se informa como aviso en `diesel.warnings` y en
`result.warnings`.

1. CO a 25 ppm: 137.26 m3/min.
2. NO2 a 3 ppm: 250.68 m3/min. Solo una parte del NOx del motor sale como
   NO2; el resto es NO, con un límite mucho más alto. VentPy usa
   f-NO2 = 0.15, el valor que recomienda el inventario de emisiones del
   Reino Unido para motores diésel fuera de carretera sin postratamiento
   avanzado (NAEI, *Primary NO2 Emission Factors for Aviation and Other
   Transport Sources*, 2012). Un catalizador de oxidación de platino eleva
   esa fracción (NIOSH RI 9687): en ese caso el valor medido se indica en
   `DieselEquipment.no2_fraction_of_nox`.

Deducción de la cifra del NO2: HP con de-rating = 89.25 × 0.84 = 74.97 HP;
NOx = 6.0 g/kWh × 74.97 × 0.7457 kW / 60 = 5.5905 g/min; NO2 = 0.15 × 5.5905 =
0.83858 g/min; volumen = 0.83858 / 46.01 × 24.45 = 0.44563 L/min; aire =
0.44563 × 10^6 / 3 / 1000 = 148.54 m3/min; × corrección volumétrica a
4200 msnm (1.6876) = 250.68.

Las dos están por debajo de los 268 m3/min de la norma, así que no hay aviso.

### Por qué cambiaron los números

- **0.5.0.** Hasta la 0.4.0 este ejemplo daba 520 m3/min: el factor por HP
  se multiplicaba por una corrección volumétrica por altitud (452 m3/min
  para el diésel), el frente tomaba el mayor entre el personal y el diésel
  en vez de su suma, y la velocidad mínima del aire quedaba escondida dentro
  de `Q_Per` (240). Ahora `Q_Per` y `Q_Eq` son las cifras de la norma, se
  suman, y la velocidad mínima del aire es un término propio, `Q_Vel`.
- **0.4.0.** Hasta la 0.3.1 la dilución del NOx entraba en el máximo de
  `Q_Eq` y tomaba todo el NOx como NO2: este ejemplo daba 1672 m3/min para
  el diésel y 1923 en total, casi cuatro veces la cifra de la norma. Ahora
  `Q_Eq` es la cifra de la norma y la dilución de gases es un aviso aparte.
- **0.3.0.** Hasta la 0.2.1 daba 981 m3/min: diluía el NOx a 5 ppm (el
  STEL del NO2, no su TWA de 3 ppm) y aplicaba un factor de simultaneidad
  de 0.85 que la norma no tiene. La velocidad mínima del aire era 0.25 m/s
  (15 m/min), por debajo de los 20 m/min del Art. 248.

Ver `CHANGELOG.md`.

## La velocidad mínima del aire (no es lo que gobierna aquí)

El **DS 024-2016-EM, Art. 248** pide al menos 20 m/min en las labores de
explotación, desarrollo y preparación
(`get_min_velocity(ZoneType.DevelopmentFace)`). Con la sección dada en
`face_area_m2`, eso es un término propio: `Q_Vel` = 12 m2 × 20 m/min =
240 m3/min, menos que los 358 que gobiernan. La velocidad resultante es
358 / 12 = 29.8 m/min (`velocity_at_face_mps ~= 0.50 m/s`), entre los 20 y
los 250 m/min del Art. 248, así que `velocity_ok = true`.

`face_area_m2` no tiene valor por defecto: sin él `Q_Vel` es 0 y la
velocidad no se verifica.

## Nota. Por qué este ejemplo no tiene voladura

Hasta la 0.2.1 este caso tenía un disparo de 50 kg de ANFO con
`gas_volume_per_kg = 0.04`, y `Q_Exp` salía en 1 m3/min: la librería
dividía el volumen de gases entre el tiempo de dilución, sin llevarlo a un
límite de exposición. Desde la 0.3.0 la voladura se calcula por dilución de
CO y NOx (desde la 0.5.0 la fórmula empírica es una opción,
`empirical_dilution`). Con ese mismo disparo, `Q_Exp` es 11251 m3/min y
pasa a ser el caudal gobernante (`Q_total` = 12939 m3/min). Se retiró del
ejemplo para que siga mostrando el caso gobernado por el personal y el
diésel; el detalle del cambio está en `CHANGELOG.md`.

## Ejecútalo

```bash
python examples/01-demand-peru/run.py
```

El script usa solo la API pública de `ventpy` (sin pasar por `ventpy.cli`)
y termina en `assert`: si corre sin errores, los números de arriba siguen
valiendo.

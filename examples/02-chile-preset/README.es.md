# Ejemplo 2 - El mismo frente con equipo diésel, con el preajuste chileno (DS 132)

[English](README.md) | [Español](README.es.md)

## Qué calcula

La misma idea del Ejemplo 1 (demanda de un frente con equipo diésel a gran
altitud), pero con **10** trabajadores y el flag `--standard chile`, que
selecciona el preajuste `RegulatoryConfig.for_standard(RegulatoryStandard.DS132_Chile)`
en vez del `DS024_Peru` por defecto:

- 10 trabajadores, a 4200 msnm, en una sección de 12 m2
- 1 scoop diésel de 150 HP (disponibilidad 0.85, utilización 0.70)
- sin voladura

## Comando de la CLI

```bash
ventpy demand examples/02-chile-preset/scenarios.csv --fleet examples/02-chile-preset/fleet.csv --standard chile
```

## Salida esperada (líneas relevantes)

```text
SCENARIO: Level 4200
  standard: DS132_Chile
  q_personnel_m3min: 30.0
  q_diesel_m3min: 253.0
  q_velocity_m3min: 180.0
  governing_factor: personnel + diesel (Q_Per + Q_Eq)
  q_total_m3min: 326.0
```

`q_total_m3min == 326.0`. Gobierna el mismo criterio del Ejemplo 1 (el
personal más el diésel), con las cifras de cada norma y sin corrección
adicional por altitud:

| | Perú (Ejemplo 1, 15 trabajadores) | Chile (este ejemplo, 10 trabajadores) |
|---|---|---|
| Caudal por persona | 6 m3/min (DS 024, Art. 247, por encima de 4000 msnm) | 3 m3/min (DS 132, Art. 138) |
| `Q_Per` | 15 × 6 = 90 | 10 × 3 = 30 |
| Factor por HP | 3.0 (DS 024, Anexo 38) | 2.83 (DS 132, Art. 132) |
| `Q_Eq` = 89.25 HP × factor | 267.75 → 268 | 252.58 → 253 |
| `Q_Per + Q_Eq` | 358 | 283 |
| `Q_total` = ceil(suma × 1.15) | 412 | 326 |
| Límite de 8 h del NO2 | 3 ppm (DS 024, Anexo 15) | 2.6 ppm (DS 594, Art. 66, LPP) |
| Verificación: dilución del NO2 | 250.68 | 250.68 × 3 / 2.6 = 289.24 |

La verificación del NO2 (15 % del NOx, ver el Ejemplo 1) queda por debajo
de la cifra de la norma en Perú (250.68 < 268). En Chile queda por encima
(289.24 > 253): `Q_Eq` se queda en la cifra de la norma y VentPy informa la
diferencia como aviso en `diesel.warnings` y en `warnings`, para verificarla
con mediciones de gases.

Con la sección de 12 m2 dada en `face_area_m2`, la velocidad mínima del aire
del **DS 132, Art. 138 inc. 3** (15 m/min) da `Q_Vel` = 180 m3/min, menos que
los 283 que gobiernan; 283 m3/min dan 23.6 m/min en el frente, dentro del
rango de 15 a 150 m/min.

Hasta la 0.4.0 este ejemplo daba 492 m3/min: el factor por HP se
multiplicaba por una corrección volumétrica por altitud (427 m3/min) y el
frente tomaba el mayor entre el personal y el diésel en vez de su suma. Esa
corrección ahora es la opción `altitude_correction = True`, desactivada por
defecto. Hasta la 0.3.1 daba 2219 m3/min: la dilución del NOx, con todo el
NOx tomado como NO2, entraba en `Q_Eq`. Hasta la 0.2.1 los dos ejemplos
daban 981 m3/min: el NOx se diluía a 5 ppm con cualquier norma y se aplicaba
un factor de simultaneidad de 0.85. Ver `CHANGELOG.md`.

## Qué cambia con el preajuste chileno

`RegulatoryConfig.for_standard(DS132_Chile)` (`include/ventpy/regulations.hpp`,
`RegulatoryConfig::chile()`) fija:

- **Art. 132 (DS 132)**: factor diésel de **2.83 m3/min/HP** por cada HP
  efectivo al freno (frente a 3.0 en Perú, Art. 252 lit. e y Anexo 38 del
  DS 024-2016-EM), el mínimo cuando el fabricante no especifica el caudal.
- **Art. 138 inc. 3 (DS 132)**: velocidad promedio entre 15 y 150 m/min.
- **Art. 138 (DS 132)**: **3.0 m3/min por persona** y, a diferencia del
  Art. 247 peruano (que sube a 4/5/6 m3/min por encima de 1500/3000/4000
  msnm), el DS 132 **NO escala este caudal con la altitud**: los 3 umbrales
  de altitud se neutralizan con el mismo valor (3.0 en los 4 tramos), de
  modo que `min_flow_per_person == flow_above_threshold_1 ==
  flow_above_threshold_2 == flow_above_threshold_3 == 3.0`.

## Ejecútalo

```bash
python examples/02-chile-preset/run.py
```

El script arma el mismo `VentilationInput` que la CLI, pero selecciona el
preajuste chileno por la API (`RegulatoryConfig.for_standard`), imprime los
factores de `RegulatoryConfig` para mostrar el «sin escalón por altitud» del
Art. 138 y termina en `assert`.

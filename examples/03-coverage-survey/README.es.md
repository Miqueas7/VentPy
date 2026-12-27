# Ejemplo 3 - Levantamiento de cobertura, la mina está cubierta y una zona no

[English](README.md) | [Español](README.es.md)

## Qué calcula

El análisis de déficit y cobertura de un levantamiento de ventilación en
campo (`CoverageCalculator.analyze_survey`) con 2 zonas de tipo
`DevelopmentFace` (10 trabajadores y una sección de 12 m2 cada una):

| Zona           | Altitud       | Requerido  | Medido   | Cobertura   |
|----------------|---------------|------------|----------|-------------|
| Ramp 4200      | 4200 msnm     | 276 m3/min | 350      | 126.8 %     |
| Face N-02      | 2500 msnm     | 276 m3/min | 210      | 76.1 %      |
| **Total mina** |               | **552**    | **560**  | **101.4 %** |

Requerido por zona: la velocidad mínima del aire del DS 024-2016-EM,
Art. 248 (20 m/min) en la sección de 12 m2 dada en `face_area_m2` da
`Q_Vel` = 240 m3/min, que supera el caudal por personal del Art. 247
(10 × 6 = 60 a 4200 msnm; 10 × 4 = 40 a 2500 msnm), así que la velocidad
mínima del aire gobierna en las dos zonas. Con 15 % de fugas:
ceil(240 × 1.15) = 276.

Desde la 0.5.0 la sección no tiene valor por defecto y hay que darla: sin
`face_area_m2` no hay `Q_Vel`, cada zona requeriría solo su caudal por
personal (69 y 46 m3/min con fugas) y ninguna estaría en déficit.

Hasta la 0.2.1 el mínimo era 0.25 m/s (15 m/min), por debajo del Art. 248,
y cada zona requería 207 m3/min; los aforos del ejemplo (antes 270 y 150)
se subieron a 350 y 210 para mantener el mismo caso: la mina está cubierta
y una zona no.

## Comando de la CLI

La entrada es `zones.csv`: una fila por zona del levantamiento, con sus
datos de demanda y el caudal medido (`q_measured_m3min`).

```bash
ventpy coverage examples/03-coverage-survey/zones.csv
```

## Salida esperada y código de salida 2 INTENCIONAL

```text
ZONE                         REQUIRED     MEASURED   COVERAGE %  STATUS
-----------------------------------------------------------------------------
Ramp 4200                      276.00       350.00       126.8%  OK
Face N-02                      276.00       210.00        76.1%  DEFICIT

TOTAL REQUIRED  : 552.00 m3/min
TOTAL MEASURED  : 560.00 m3/min
GLOBAL COVERAGE : 101.4 %
GLOBAL DEFICIT  : 0.00 m3/min
global_compliant=True  all_zones_compliant=False  compliant=False
WARNINGS:
  - Zone 'Face N-02': DEFICIT of 66 m3/min (coverage 76.087%) - DS 024-2016-EM (as amended by DS 023-2017-EM), Art. 252 lit. g - coverage of the airflow demand per working
```

`GLOBAL DEFICIT` es el déficit de la mina en su conjunto (Art. 252,
lit. f): 0 aquí, porque la mina recibe 560 de los 552 m3/min que necesita.
El déficit de cada zona está en los avisos y en la columna `deficit_m3min`
de `--out`.

El comando de arriba **termina con `exit code 2`**, no con 0. Es
intencional: la CLI usa los códigos de salida para distinguir un «error de
entrada» (1) de un «resultado calculado correctamente pero no confiable»
(2: `cmd_coverage` en `python/ventpy/cli.py` devuelve 2 cuando `compliant` es falso). Aquí
`compliant = false` porque, aunque la mina en su conjunto cubre el caudal
total requerido (560 >= 552), la zona «Face N-02» por sí sola está en
déficit: un resultado que un ingeniero de guardia NO debería poder pasar
por alto mirando solo el agregado. Las corridas de `pytest` o de CI que
llamen a este comando deben esperar `exit == 2` para este `zones.csv`, no
`0`.

## Fundamento normativo

- **DS 024-2016-EM (mod. DS 023-2017-EM), Art. 252, lit. f**: la mina en su
  conjunto debe recibir un caudal igual o mayor que el requerido. Es el
  criterio de `global_compliant` (Σ medido ≥ Σ requerido). Aquí se cumple:
  560 ≥ 552.
- **DS 024-2016-EM (mod. DS 023-2017-EM), Art. 252, lit. g**: cada zona del
  levantamiento debe estar cubierta por separado. Es el criterio de
  `all_zones_compliant`. Aquí NO se cumple: «Face N-02» tiene un déficit de
  **66 m3/min** (276 requeridos − 210 medidos).

El campo `compliant` del resultado es la conjunción estricta de ambos
(lit. f Y lit. g), exactamente el criterio que hace cumplir el código de salida 2.

## Ejecútalo

```bash
python examples/03-coverage-survey/run.py
```

El script arma los 2 objetos `ZoneSurvey` con la API pública
(`ZoneMeasurement`/`VentilationInput`) y llama directamente a
`CoverageCalculator.analyze_survey`, sin pasar por `ventpy.cli`. Termina en
`assert` con código de salida 0 (es un script de Python normal, no la CLI): el `exit 2`
documentado arriba es un comportamiento del subcomando `coverage` de la
CLI, no de este script.

## Tendencia de los aforos

`gaugings.csv` tiene diez aforos mensuales de la misma mina (datos
sintéticos): `date` (MM/DD/YYYY), `q_required_m3min`, `q_measured_m3min` y
`q_fan_m3min`, el caudal en los ventiladores. El final de `run.py` ajusta
una recta por mínimos cuadrados a la cobertura (medido / requerido) y a las
fugas ((ventilador − medido) / ventilador) con `tables.trend_summary` y
`tables.gauging_trend`:

```
coverage -13.9 points per year, fitted 100 % on 12/02/2026; leakage +6.0 points per year, over the 15 % allowance since 03/04/2026
```

La cobertura ajustada llega al 100 % dos meses después del último aforo, y
las fugas están por encima del 15 % que admite la demanda desde marzo. Es
una proyección (criterio de ingeniería), con una banda de predicción del
95 %: dónde caería el próximo aforo. Desde la línea de comandos:

```bash
ventpy trend examples/03-coverage-survey/gaugings.csv --plot trend.png
```

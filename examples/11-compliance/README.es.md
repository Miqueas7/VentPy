# Ejemplo 11 - Cumplimiento normativo de las mediciones, tema por tema

[English](README.md) | [Español](README.es.md)

## Qué calcula

Las mediciones de una mina metálica sintética vienen en una sola tabla, una
fila por medición. Cada fila tiene un `id`, un `topic` (tema) y las columnas
de ese tema. `tables.compliance_table` revisa cada fila contra una norma y
devuelve una fila por comprobación con el valor medido, el límite, la
comparación, el estado, el margen y el artículo que fija el límite.

La tabla cubre los 11 temas:

| Tema | Columnas que se usan aquí |
|---|---|
| `air_balance` | `q_in_m3min`, `q_out_m3min` |
| `survey_interval` | `survey` (`general` o `inlet_outlet`), `last_survey` (MM/DD/YYYY) |
| `main_fan_panel` | `fan_q_m3min`, `has_control_panel` |
| `reentry` | `minutes_since_blast`, `gases_below_limits`, `initiation`, `misfire`, `no_smoke` |
| `diesel_exhaust` | `co_ppm`, `no2_ppm` |
| `diesel_ambient` | `co_ppm`, `no2_ppm`, `formaldehyde_ppm` |
| `auxiliary_ventilation` | `single_access`, `advance_m`, `has_auxiliary_fan`, `duct_to_face_m`, `working` |
| `dust` | `inhalable_mgm3`, `respirable_mgm3`, `hours_day`, `hours_week`, `altitude_masl` |
| `methane` | `site`, `ch4_percent`, `before_blasting` |
| `air_velocity` | `velocity_ms`, `zone_type`, `diesel` |
| `heat` | `wet_bulb_c`, `globe_c`, `dry_bulb_c`, `air_velocity_ms`, `solar`, `workload`, `work_fraction` |

Después del CSV, el script revisa dos temas más con filas escritas en el código: `gas_exposure` y el polvo total contra el DS 594 (Chile: el promedio de CO de una jornada de 10 h contra 44 ppm × Fj = 30,8 ppm, los picos de NO2 contra el LPT y la lectura más baja de oxígeno), y `methane_monitoring` con `chile-coal` (cada 30 min, DS 132, Art. 279) y `colombia-coal` (categoría II: cada 2 h, al inicio del turno y antes de la voladura, Decreto 1886 de 2015, Art. 60).

El docstring de `compliance_table` lista todas las columnas de cada tema. La
celda de otro tema tiene que quedar vacía: llenarla es un error de la fila.

Cada comprobación termina en uno de cuatro estados:

- `compliant` y `non_compliant` (cumple y no cumple): el margen es la
  distancia al límite, en partes del límite, negativo cuando no se cumple;
- `not_regulated` (no regulado): la norma no fija límite para esa
  comprobación (el metano de una mina metálica en el Perú, el intervalo del
  aforo de entradas y salidas);
- `insufficient_data` (sin dato): una celda vacía quiere decir «no medido» y
  nunca cuenta como que cumple (la fila `R-02`, un reingreso sin lectura de
  gases).

La misma tabla se revisa contra el Perú (DS 024-2016-EM) y Chile (DS 132,
DS 594): cambian los límites y cambian los veredictos. Un caso corto de
carbón (metano en un frente antes de la voladura y velocidad en una galería
de producción) se revisa contra `colombia-coal` (Decreto 1886 de 2015).

Los meses desde el último aforo se cuentan hasta una fecha fija,
`as_of="12/26/2026"`, para que el resultado no cambie según el día en que
lo corras. Sin `as_of`, se cuentan hasta hoy.

## Tabla de entrada

```text
id,topic,q_in_m3min,q_out_m3min,survey,last_survey,...
B-01,air_balance,5200,5000,,,...
S-01,survey_interval,,,general,03/16/2026,...
...
```

## Comando de la CLI

```bash
ventpy compliance examples/11-compliance/compliance.csv --standard peru --as-of 12/26/2026 --out result.csv
```

`--standard` acepta cualquiera de los ocho nombres (`peru`, `chile`,
`colombia`, `mexico` y sus versiones `-coal`). `--out` guarda la tabla de
comprobaciones en CSV o Excel.

## Salida esperada y `exit code 2` INTENCIONAL

```text
REGULATORY COMPLIANCE (peru)
ID       TOPIC                  CHECK                      MEASURED      LIMIT UNIT    STATUS
---------------------------------------------------------------------------------------------
B-01     air_balance            balance                       3.846 <=      10 %       compliant
S-01     survey_interval        interval                      9.323 <=       6 months  non_compliant
S-02     survey_interval        interval                      2.806          - months  not_regulated
...
E-01     diesel_exhaust         co                              650  <     500 ppm     non_compliant
...
X-01     auxiliary_ventilation  duct_to_face                     25 <=      15 m       non_compliant
...
V-01     air_velocity           min                            10.8 >=      20 m/min   non_compliant
V-01     air_velocity           max                            10.8 <=     250 m/min   compliant
H-01     heat                   wbgt                          25.05 <=      28 C       compliant

SUMMARY: 11 compliant, 4 non_compliant, 5 not_regulated, 1 insufficient_data
```

El comando **termina con `exit code 2`** porque cuatro comprobaciones no se
cumplen: el aforo general tiene 9.3 meses (límite 6), el CO del escape está
en 650 ppm (límite 500), la manga está a 25 m del frente (límite 15) y el
aire corre a 10.8 m/min (mínimo 20). Un script o un job de CI que llame al
comando tiene que esperar `exit == 2` con esta tabla. Si todas las
comprobaciones se cumplen (o no están reguladas, o no tienen dato) termina
con 0; un error de entrada termina con 1.

Contra Chile (`--standard chile`) el resumen es 10 cumplen, 3 no cumplen y
7 no reguladas: se cumplen el aforo de entradas y salidas (cada 3 meses) y
el CO del escape (2000 ppm), y no se cumple el polvo respirable
(DS 594, Art. 66: el límite de 2.4 mg/m3 baja a 1.27 con los factores de
la semana de 48 horas, Art. 62, y de los 4200 msnm, Art. 63).

## El gráfico

`visualization.plot_compliance(table, lang="es")` dibuja el margen de cada
comprobación como una barra horizontal, verde cuando se cumple y roja
cuando no. Las comprobaciones sin margen (no reguladas, sin dato o un
requisito de sí o no) llevan su estado escrito en el cero. El script lo
guarda en los dos temas (`report` y `editorial`) y en los dos idiomas (`en`
y `es`), con 16 cm de ancho.

## Fundamento normativo

Cada comprobación trae su cita en la columna `citation`, por ejemplo:

- **DS 024-2016-EM, Art. 252**: evaluación integral semestral; lit. c, las
  entradas y las salidas no difieren en más de 10 %.
- **DS 024-2016-EM, Art. 254 lit. c y d**: CO por debajo de 500 ppm y NO2
  no mayor de 100 ppm en el escape de los equipos diésel.
- **DS 024-2016-EM, Art. 246 lit. f**: ventilación auxiliar en labores de un
  solo acceso con más de 60 m de avance, con la manga a no más de 15 m del
  frente.
- **DS 024-2016-EM, Art. 248**: velocidad mínima y máxima del aire.

## Ejecútalo

```bash
python examples/11-compliance/run.py              # tablas y gráficos en ./output/
python examples/11-compliance/run.py <carpeta>    # en otra carpeta
```

Imprime las comprobaciones contra el Perú, Chile y el caso de carbón, escribe
`compliance_peru.csv`, `compliance_chile.csv` y los cuatro gráficos, y
termina en `assert` con exit 0 (es un script de Python, no la CLI: el
`exit 2` de arriba es un comportamiento del comando `compliance`).

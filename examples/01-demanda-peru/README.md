# Ejemplo 1 — Demanda de ventilacion, frente de desarrollo (Peru)

## Que calcula

La demanda total de ventilacion (`Q_total`) de un frente de desarrollo
(`DevelopmentFace`) con:

- 15 trabajadores, a 4200 msnm
- 1 scoop diesel de 150 HP (disponibilidad 0.85, utilizacion 0.70)
- sin voladura (ver la nota al final)

usando la norma peruana `DS 024-2016-EM` (el preset por defecto de
`RegulatoryConfig`).

## Comando CLI

```bash
ventpy demanda examples/01-demanda-peru/input.json --json
```

## Salida esperada (claves relevantes)

```json
{
  "standard": "DS024_Peru",
  "q_personnel_m3min": 240.0,
  "q_diesel_m3min": 452.0,
  "q_blasting_m3min": 0.0,
  "governing_factor": "diesel (Q_Eq)",
  "q_total_m3min": 520.0,
  "velocity_at_face_mps": 0.6277777777777778,
  "velocity_ok": true
}
```

`q_total_m3min == 520.0` = ceil(452 × 1.15) = ceil(519.8).

## Por que gobierna el diesel

El Governor toma el `max()` de los caudales de personal, diesel y
explosivos para una zona de tipo frente/rampa (`select_governing_flow`,
`include/ventpy/governor.hpp`). Aqui `Q_Eq` (452 m3/min) es mayor que
`Q_Per` (240) y no hay voladura, asi que **"diesel (Q_Eq)"** es el criterio
gobernante.

`Q_Eq` (`DieselFlowCalculator::calculate_full`,
`include/ventpy/caudal_equipo.hpp`) es la cifra de la norma:

**Factor HP normativo** (Art. 252 lit. e y Anexo 38: Q_Eq = 3 × HP × Dm × Fu):
451.85 m3/min → 452
(`total_effective_hp * hp_factor_corrected * simultaneity_factor` =
`89.25 HP * 5.0628 m3/min/HP * 1.0`: HP con disponibilidad/utilizacion
pero SIN de-rating por altitud, ya que `hp_factor_corrected` ya trae su
propia correccion volumetrica, que es criterio de ingenieria; la
simultaneidad vale 1.0 porque la norma no la preve: Dm × Fu ya lo es).

## La verificacion de gases del escape (no entra en Q_Eq)

Ademas de la cifra de la norma, VentPy calcula el aire que diluiria el CO y
el NO2 del escape a su limite de 8 h del Anexo 15 (via Art. 110). Es un
criterio de ingenieria: no entra en `Q_Eq` y, si pide mas que la norma,
queda como aviso en `diesel.warnings` y en `result.warnings`.

1. CO a 25 ppm: 137.26 m3/min.
2. NO2 a 3 ppm: 250.68 m3/min. Del NOx del motor solo una parte sale como
   NO2; el resto es NO, con un limite mucho mas alto. VentPy usa
   f-NO2 = 0.15, el valor que recomienda el inventario de emisiones del
   Reino Unido para motores diesel fuera de carretera sin postratamiento
   avanzado (NAEI, *Primary NO2 Emission Factors for Aviation and Other
   Transport Sources*, 2012). Un catalizador de oxidacion con platino sube
   esa fraccion (NIOSH RI 9687): en ese caso se indica el valor medido en
   `DieselEquipment.no2_fraction_of_nox`.

Derivacion del NO2: HP derateado = 89.25 × 0.84 = 74.97 HP; NOx =
6.0 g/kWh × 74.97 × 0.7457 kW / 60 = 5.5905 g/min; NO2 = 0.15 × 5.5905 =
0.83858 g/min; volumen = 0.83858 / 46.01 × 24.45 = 0.44563 L/min; aire =
0.44563 × 10^6 / 3 / 1000 = 148.54 m3/min; × correccion volumetrica a
4200 msnm (1.6876) = 250.68.

Los dos quedan bajo los 452 m3/min de la norma, asi que no hay aviso.

### Por que cambiaron los numeros

- **0.4.0.** Hasta la 0.3.1 la dilucion del NOx entraba en el maximo de
  `Q_Eq` y tomaba todo el NOx como NO2: este ejemplo daba 1672 m3/min de
  diesel y 1923 de total, casi cuatro veces la cifra de la norma. Ahora
  `Q_Eq` es la cifra de la norma y la dilucion de gases es un aviso aparte.
- **0.3.0.** Hasta la 0.2.1 daba 981 m3/min: diluia el NOx a 5 ppm (el
  STEL de NO2, no su TWA de 3 ppm) y aplicaba una simultaneidad de 0.85
  que la norma no tiene. El piso de velocidad era 0.25 m/s (15 m/min), por
  debajo de los 20 m/min del Art. 248.

Ver `CHANGELOG.md`.

## El piso de velocidad (no es lo que gobierna aqui)

Independientemente del criterio anterior, el Governor verifica que la
velocidad resultante en el frente (`q_governing / area`) supere el minimo
de **DS 024-2016-EM, Art. 248** (20 m/min en las labores de explotacion,
desarrollo y preparacion; `get_min_velocity(ZoneType.DevelopmentFace)`).
`Q_Per` ya lo incluye: 12 m2 × 20 m/min = 240 m3/min. En este caso
`velocity_at_face_mps ~= 0.63 m/s` (38 m/min), entre los 20 y los 250 m/min
del Art. 248, asi que `velocity_ok = true`.

## Nota: por que este ejemplo no incluye voladura

Hasta la 0.2.1 este caso llevaba un disparo de 50 kg de ANFO con
`gas_volume_per_kg = 0.04`, y `Q_Exp` salia en 1 m3/min: la libreria dividia
el volumen de gases entre el tiempo de dilucion, sin llevarlo a un limite de
exposicion. Desde la 0.3.0 la voladura se calcula siempre por dilucion de CO
y NOx. Con ese mismo disparo, `Q_Exp` vale 11251 m3/min y pasa a gobernar
(`Q_total` = 12939 m3/min). Se quito del ejemplo para que siga mostrando el
caso gobernado por el diesel; el detalle del cambio esta en `CHANGELOG.md`.

## Ejecutar

```bash
python examples/01-demanda-peru/run.py
```

El script usa solo el API publico de `ventpy` (sin pasar por `ventpy.cli`)
y termina en `assert` — si corre sin errores, los numeros de arriba siguen
vigentes.

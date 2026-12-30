# Example 12 - Eleven textbook problems solved

[English](README.md) | [Español](README.es.md)

## What it does

Solves with VentPy eleven problems of McPherson, *Subsurface Ventilation
Engineering* (2009), a [free textbook](https://www.srk.com/en/products/ventilation-textbook),
and compares each result with the published answer:

| No. | Problem | Pages | Published | VentPy |
|---|---|---|---|---|
| 1 | Tunnel with a bend: resistance and pressure drop | pp. 5-12 to 5-13 | 0.04296 N·s²/m⁸; 155 Pa | 0.04297; 154.7 |
| 2 | Auxiliary duct: fan pressure and power | pp. 4-22 to 4-23 | 2649 Pa; 66.2 kW | 2648.8; 66.2 |
| 3 | Fan at another speed and density | p. 10-25 | 194.1 m³/s; 3.377 kPa; 874 kW | 194.12; 3.3774; 874.1 |
| 4 | Airflow to dilute respirable dust | pp. 9-8 to 9-9 | 30.1 m³/s | 30.1 |
| 5 | Nine airways reduced to one resistance | pp. 7-8 to 7-9 | 0.548 N·s²/m⁸ | 0.54804 |
| 6 | Pressure of a booster fan and five airflows | pp. 7-10 to 7-12 | 2450 Pa | 2450.5 |
| 7 | Regulator that gives a fixed airflow, and the airflows of the network | pp. 7-17 to 7-24 | 11.4 N·s²/m⁸ | 11.399 |
| 8 | Friction in a shaft: pressure drop and work | pp. 2-29 to 2-30 | 54.91 Pa; 45.76 J/kg | 54.906; 45.755 |
| 9 | Airflow to dilute methane at a face | p. 9-7 | 19.84 m³/s | 19.841 |
| 10 | Yearly cost of owning and ventilating an airway | p. 9-23 | $63 072; $274 724 | $63 072; $274 724 |
| 11 | Economic diameter of a shaft and its yearly cost | pp. 9-25 to 9-27 | 4.93 m; $841 502 | 4.932 m; $841 492 |

Every result matches the published one within its rounding (in problems 1 and 11 the
book adds terms already rounded). Problems 6 and 7 also check the airflow
of each branch to 0.01 m³/s.

## Notes

- **Only the statement is used.** In problems 6 and 7 the book fixes an airflow.
  VentPy has no fixed-flow branches, so the script searches for the pressure or the
  resistance that produces it.
- **Problem 7:** branch 5 has 0.15 N·s²/m⁸, as in Fig. 7.5(a). Fig. 7.5(e) prints
  0.1, but its 317 Pa at 45.95 m³/s match 0.15.
- **Problem 4:** VentPy takes the net dilution capacity, the limit minus the dust
  already in the intake air (2 - 0.5 mg/m³).
- **Problem 3:** the shaft power is scaled by the density ratio in the script; VentPy
  scales it with the speed only.
- **Problem 9:** the 0.5 % is the design limit of the book, half of its legal limit; it is also
  the limit of the Peruvian coal preset, which the script uses.
- **Problems 10 and 11:** VentPy gives the resistance and the energy cost; the script adds
  the equivalent annual cost of the capital and, in 11, searches for the minimum.
- These problems check physics, not the reading of any regulation.

## Run it

```bash
pip install ventpy scipy
python run.py
```

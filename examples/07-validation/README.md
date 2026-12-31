# Example 7 - Validation against independent references

[English](README.md) | [Español](README.es.md)

## What it does

Compares 31 VentPy results with references that do not use the VentPy code
and prints the relative error of each one:

| Case | Reference | Tolerance |
|---|---|---|
| Series network (3 branches) | Q = √(p / ΣR), Atkinson square law | 1e-4 |
| Parallel network | closed-form split with the equivalent R | 1e-4 |
| Bridge network (7 branches, not reducible) | `scipy.optimize.fsolve` on Kirchhoff's laws | 1e-4 |
| Nine airways reduced to one resistance (0.548 N·s²/m⁸) | McPherson (2009), Fig. 7.2, pp. 7-8 and 7-9 | half a unit of the last printed digit |
| Hardy Cross network (10 branches, not reducible), its 10 airflows | McPherson (2009), Fig. 7.5, pp. 7-17 to 7-24 | half a unit of the last printed digit |
| Fan with a quadratic curve in a series network | closed-form intersection, with the curve corrected to the site density | 1e-4 |
| Standard atmosphere at 0, 1500, 3000 and 4500 m | ISO 2533:1975 (g₀ = 9.80665 m/s²) | 5e-4 |
| Diesel airflow per HP in the four standards | hand calculation with the factor of each standard | exact |

The atmosphere differs by 1.8e-4 at 4500 m because VentPy uses g = 9.81 m/s²
(exponent 5.2576) and ISO uses g₀ = 9.80665 (5.25588). The difference is
smaller than the resolution of a field barometer.

The two McPherson cases are worked examples printed in *Subsurface Ventilation
Engineering*. In the second one the book fixes 10 m³/s in branch 3 and obtains a
regulator of 11.4 N·s²/m⁸; VentPy has no fixed-flow branch, so that resistance is
an input here and the airflows are what is compared.

## Run it

```bash
pip install ventpy scipy
python run.py            # prints the table and checks it
python run.py output/    # also saves output/validation.csv
```

It ends in `assert`: if it runs without errors, the 31 cases are within their
tolerance. scipy is only needed for the bridge network.

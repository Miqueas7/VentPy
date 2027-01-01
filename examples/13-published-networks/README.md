# Example 13 - Four published networks

[English](README.md) | [Español](README.es.md)

## What it does

Solves four complete networks with published airflows and compares them branch by branch:

| Network | Branches | Source | Published solution | Largest difference |
|---|---|---|---|---|
| Two-level mine | 35 | [McPherson (2009)](https://www.srk.com/en/products/ventilation-textbook), Fig. 7.8, Tables 7.2 to 7.5 | VNETPC program | 0.004 m³/s |
| Metal mine | 13 | [Mining 2026, 6(2), 43](https://doi.org/10.3390/mining6020043), Table 2 | Hardy Cross, 10 iterations | 0.031 m³/s |
| Coal mine | 46 | [Mathematics 2026, 14(9), 1446](https://doi.org/10.3390/math14091446), Fig. 4, Table 4 | Hardy Cross | 0.051 m³/s, with one resistance corrected |
| Two fans | 3 | [Int. J. Min. & Geo-Eng. 55-2 (2021)](https://ijmge.ut.ac.ir/article_84221.html), Table 1 | Hardy Cross, 24 iterations, and Ventsim | below 0.0001 m³/s |

In the first network VentPy also finds the operating point of the fan (293.43 m³/s and
3809 Pa), the three regulators and the 1895 Pa of the booster fan.

## Notes

- **Two-level mine:** four branches have a fixed airflow. VentPy has no fixed-flow
  branches, so the script searches for the three resistances and the booster pressure.
- **Metal mine:** the article stops at a loop error of 0.30 %, so its airflows are close
  to the exact ones, not equal.
- **Coal mine:** with the printed resistances, the published airflows leave 33 Pa without
  balance in the loop 6-9-8-7, and VentPy differs by up to 1.98 m³/s. With 0.0204 instead
  of 0.0104 N·s²/m⁸ in branch 6, the 46 airflows match. It is most likely a misprint, but
  the authors have not confirmed it. The CSV file keeps the printed value.
- The CSV files hold the resistances and the published airflows. Node 0 is the surface.
  The data of the three articles are used under CC BY 4.0.

## Run it

```bash
pip install ventpy scipy
python run.py
```

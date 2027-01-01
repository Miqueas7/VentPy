# Example 14 - Seven exam problems solved

[English](README.md) | [Español](README.es.md)

## What it does

Solves seven ventilation questions of the GATE exam in Mining Engineering (India) and
checks each result against the official answer key:

| No. | Problem | Question | Official key | VentPy |
|---|---|---|---|---|
| 1 | Three airways in parallel: equivalent resistance | [2025, Q.32](https://gate2026.iitg.ac.in/doc/download/2025/MN2025.pdf) ([key](https://gate2026.iitg.ac.in/doc/download/2025_Key/MN_Keys.pdf)) | 0.50 to 0.80 | 0.6574 N·s²/m⁸ |
| 2 | Friction pressure drop of a gate road | [2025, Q.61](https://gate2026.iitg.ac.in/doc/download/2025/MN2025.pdf) ([key](https://gate2026.iitg.ac.in/doc/download/2025_Key/MN_Keys.pdf)) | 35 to 45 | 41.82 Pa |
| 3 | Diameter that passes twice the airflow with the same drop | [2026, Q.33](https://gate2026.iitg.ac.in/doc/download/2026/QPs/MN.pdf) ([key](https://gate2026.iitg.ac.in/doc/download/2026/Keys/MN_Keys.pdf)) | 6.40 to 6.80 | 6.598 m |
| 4 | Two fans in series: resistance of the mine | [2019, Q.40](https://gate2026.iitg.ac.in/doc/download/2019/mn_2019.pdf) | 0.40 to 0.45 | 0.4204 N·s²/m⁸ |
| 5 | Main fan when a booster stops the air of a parallel section | [2019, Q.42](https://gate2026.iitg.ac.in/doc/download/2019/mn_2019.pdf) | 858.25 to 865.25 | 861.31 Pa |
| 6 | Booster that raises the airflow of a district by 20 % | [2023, Q.64](https://gate2026.iitg.ac.in/doc/download/2023/mn_2023.pdf) ([key](https://gate2026.iitg.ac.in/doc/download/Answer_keys2023/MN_ANS_GATE2023.pdf)) | 305 to 325 | 317.02 Pa |
| 7 | Critical pressure of a booster fan | [2014, Q.47](https://gate2024.iisc.ac.in/wp-content/uploads/2014/mn_2014.pdf) | 874 to 876 | 875.00 Pa |

## Notes

- **The official key is a range**, wide in some questions. That is why each result is also
  compared with the exact solution worked by hand: they match to 0.01 %.
- The statements are reworded. The papers of 2014 and 2019 include their key at the end.
- **Problems 3, 5, 6 and 7** ask for the cause of a known airflow, so the script searches
  for the value that produces it.
- These problems check physics, not the reading of any regulation.

## Run it

```bash
pip install ventpy scipy
python run.py
```

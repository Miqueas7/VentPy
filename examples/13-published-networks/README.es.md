# Ejemplo 13 - Cuatro redes publicadas

[English](README.md) | [Español](README.es.md)

## Qué hace

Resuelve cuatro redes completas con caudales publicados y los compara ramal por ramal:

| Red | Ramales | Fuente | Solución publicada | Mayor diferencia |
|---|---|---|---|---|
| Mina de dos niveles | 35 | [McPherson (2009)](https://www.srk.com/en/products/ventilation-textbook), fig. 7.8, tablas 7.2 a 7.5 | Programa VNETPC | 0.004 m³/s |
| Mina metálica | 13 | [Mining 2026, 6(2), 43](https://doi.org/10.3390/mining6020043), tabla 2 | Hardy Cross, 10 iteraciones | 0.031 m³/s |
| Mina de carbón | 46 | [Mathematics 2026, 14(9), 1446](https://doi.org/10.3390/math14091446), fig. 4, tabla 4 | Hardy Cross | 0.051 m³/s, con una resistencia corregida |
| Dos ventiladores | 3 | [Int. J. Min. & Geo-Eng. 55-2 (2021)](https://ijmge.ut.ac.ir/article_84221.html), tabla 1 | Hardy Cross, 24 iteraciones, y Ventsim | menos de 0.0001 m³/s |

En la primera red, VentPy también halla el punto de operación del ventilador
(293.43 m³/s y 3809 Pa), los tres reguladores y los 1895 Pa del ventilador reforzador.

## Notas

- **Mina de dos niveles:** cuatro ramales tienen caudal fijo. VentPy no tiene ramales de
  caudal fijo, así que el script busca las tres resistencias y la presión del reforzador.
- **Mina metálica:** el artículo se detiene con un error de malla de 0.30 %, así que sus
  caudales se acercan a los exactos, pero no son iguales.
- **Mina de carbón:** con las resistencias impresas, los caudales publicados dejan 33 Pa
  sin equilibrar en la malla 6-9-8-7, y VentPy se aparta hasta 1.98 m³/s. Con 0.0204 en
  lugar de 0.0104 N·s²/m⁸ en el ramal 6, los 46 caudales coinciden. Lo más probable es una
  errata, pero los autores no la han confirmado. El archivo CSV conserva el valor impreso.
- Los archivos CSV tienen las resistencias y los caudales publicados. El nudo 0 es la
  superficie. Los datos de los tres artículos se usan bajo CC BY 4.0.

## Ejecútalo

```bash
pip install ventpy scipy
python run.py
```

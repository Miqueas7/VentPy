# Ejemplo 12 - Siete problemas de libro resueltos

[English](README.md) | [Español](README.es.md)

## Qué hace

Resuelve con VentPy siete problemas de McPherson, *Subsurface Ventilation
Engineering* (2009), un [libro gratuito](https://www.srk.com/en/products/ventilation-textbook),
y compara cada resultado con la respuesta publicada:

| N.º | Problema | Páginas | Publicado | VentPy |
|---|---|---|---|---|
| 1 | Túnel con una curva: resistencia y caída de presión | pp. 5-12 a 5-13 | 0.04296 N·s²/m⁸; 155 Pa | 0.04297; 154.7 |
| 2 | Ducto auxiliar: presión y potencia del ventilador | pp. 4-22 a 4-23 | 2649 Pa; 66.2 kW | 2648.8; 66.2 |
| 3 | Ventilador a otra velocidad y densidad | p. 10-25 | 194.1 m³/s; 3.377 kPa; 874 kW | 194.12; 3.3774; 874.1 |
| 4 | Caudal para diluir polvo respirable | pp. 9-8 a 9-9 | 30.1 m³/s | 30.1 |
| 5 | Nueve ramales reducidos a una resistencia | pp. 7-8 a 7-9 | 0.548 N·s²/m⁸ | 0.54804 |
| 6 | Presión de un ventilador reforzador y cinco caudales | pp. 7-10 a 7-12 | 2450 Pa | 2450.5 |
| 7 | Regulador que da un caudal fijo, y los caudales de la red | pp. 7-17 a 7-24 | 11.4 N·s²/m⁸ | 11.399 |

Todos los resultados coinciden con el publicado dentro de su redondeo (en el
problema 1 el libro suma dos términos ya redondeados). Los problemas 6 y 7 comprueban además
el caudal de cada ramal a 0.01 m³/s.

## Notas

- **Solo se usa el enunciado.** En los problemas 6 y 7 el libro fija un caudal.
  VentPy no tiene ramales de caudal fijo, así que el script busca la presión o la
  resistencia que lo produce.
- **Problema 7:** el ramal 5 tiene 0.15 N·s²/m⁸, como en la fig. 7.5(a). La
  fig. 7.5(e) imprime 0.1, pero sus 317 Pa a 45.95 m³/s corresponden a 0.15.
- **Problema 4:** VentPy recibe la capacidad neta de dilución, el límite menos el
  polvo que ya trae el aire de ingreso (2 - 0.5 mg/m³).
- **Problema 3:** el script corrige la potencia al eje por la razón de densidades;
  VentPy la escala solo con la velocidad.
- Estos problemas comprueban la física, no la lectura de ninguna norma.

## Ejecútalo

```bash
pip install ventpy scipy
python run.py
```

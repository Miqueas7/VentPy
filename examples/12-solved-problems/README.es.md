# Ejemplo 12 - Once problemas de libro resueltos

[English](README.md) | [Español](README.es.md)

## Qué hace

Resuelve con VentPy once problemas de McPherson, *Subsurface Ventilation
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
| 8 | Fricción en un pique: caída de presión y trabajo | pp. 2-29 a 2-30 | 54.91 Pa; 45.76 J/kg | 54.906; 45.755 |
| 9 | Caudal para diluir metano en un frente | p. 9-7 | 19.84 m³/s | 19.841 |
| 10 | Costo anual de tener y ventilar una galería | p. 9-23 | $63 072; $274 724 | $63 072; $274 724 |
| 11 | Diámetro económico de un pique y su costo anual | pp. 9-25 a 9-27 | 4.93 m; $841 502 | 4.932 m; $841 492 |

Todos los resultados coinciden con el publicado dentro de su redondeo (en los
problemas 1 y 11 el libro suma términos ya redondeados). Los problemas 6 y 7 comprueban además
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
- **Problema 9:** el 0.5 % es el límite de diseño del libro, la mitad de su límite legal; también
  es el límite del preset de carbón de Perú, que usa el script.
- **Problemas 10 y 11:** VentPy da la resistencia y el costo de energía; el script suma el
  costo anual equivalente del capital y, en el 11, busca el mínimo.
- Estos problemas comprueban la física, no la lectura de ninguna norma.

## Ejecútalo

```bash
pip install ventpy scipy
python run.py
```

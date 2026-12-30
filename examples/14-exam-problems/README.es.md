# Ejemplo 14 - Siete problemas de examen resueltos

[English](README.md) | [Español](README.es.md)

## Qué hace

Resuelve siete preguntas de ventilación del examen GATE de Ingeniería de Minas (India) y
comprueba cada resultado con la clave oficial:

| N.º | Problema | Pregunta | Clave oficial | VentPy |
|---|---|---|---|---|
| 1 | Tres ramales en paralelo: resistencia equivalente | [2025, Q.32](https://gate2026.iitg.ac.in/doc/download/2025/MN2025.pdf) ([clave](https://gate2026.iitg.ac.in/doc/download/2025_Key/MN_Keys.pdf)) | 0.50 a 0.80 | 0.6574 N·s²/m⁸ |
| 2 | Caída de presión por fricción en una galería | [2025, Q.61](https://gate2026.iitg.ac.in/doc/download/2025/MN2025.pdf) ([clave](https://gate2026.iitg.ac.in/doc/download/2025_Key/MN_Keys.pdf)) | 35 a 45 | 41.82 Pa |
| 3 | Diámetro que deja pasar el doble de caudal con la misma caída | [2026, Q.33](https://gate2026.iitg.ac.in/doc/download/2026/QPs/MN.pdf) ([clave](https://gate2026.iitg.ac.in/doc/download/2026/Keys/MN_Keys.pdf)) | 6.40 a 6.80 | 6.598 m |
| 4 | Dos ventiladores en serie: resistencia de la mina | [2019, Q.40](https://gate2026.iitg.ac.in/doc/download/2019/mn_2019.pdf) | 0.40 a 0.45 | 0.4204 N·s²/m⁸ |
| 5 | Ventilador principal cuando un reforzador detiene el aire de una sección paralela | [2019, Q.42](https://gate2026.iitg.ac.in/doc/download/2019/mn_2019.pdf) | 858.25 a 865.25 | 861.31 Pa |
| 6 | Reforzador que sube 20 % el caudal de un distrito | [2023, Q.64](https://gate2026.iitg.ac.in/doc/download/2023/mn_2023.pdf) ([clave](https://gate2026.iitg.ac.in/doc/download/Answer_keys2023/MN_ANS_GATE2023.pdf)) | 305 a 325 | 317.02 Pa |
| 7 | Presión crítica de un ventilador reforzador | [2014, Q.47](https://gate2024.iisc.ac.in/wp-content/uploads/2014/mn_2014.pdf) | 874 a 876 | 875.00 Pa |

## Notas

- **La clave oficial es un rango**, amplio en algunas preguntas. Por eso cada resultado se
  compara también con la solución exacta hecha a mano: coinciden al 0.01 %.
- Los enunciados están reformulados. Los exámenes de 2014 y 2019 traen su clave al final.
- **Los problemas 3, 5, 6 y 7** piden la causa de un caudal conocido, así que el script
  busca el valor que lo produce.
- Estos problemas comprueban la física, no la lectura de ninguna norma.

## Ejecútalo

```bash
pip install ventpy scipy
python run.py
```

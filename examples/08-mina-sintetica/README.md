# Ejemplo 8 — Caso completo de una mina sintética a 4200 msnm

Una mina inventada (ningún dato sale de una mina real) recorrida de punta a
punta con VentPy.

## La mina

- 4200 msnm, 8 °C, 90 trabajadores por guardia, 1500 t por guardia.
- Tres niveles unidos por una rampa de 5.0 × 4.5 m. En cada nivel hay un tajo
  con su scoop de 150 HP y un frente de avance con su jumbo de 100 HP. Dos
  camiones de 300 HP sacan el mineral por la rampa.
- El aire entra por la rampa y sale por chimeneas raise bore de 3.1 m hacia
  un ventilador principal en superficie.
- La red tiene 15 labores, 10 nodos y 6 mallas. La resistencia de cada labor
  sale de su revestimiento, sección y longitud (Atkinson). Los niveles 1 y 2
  llevan reguladores (factor de choque X = 88 y 18) para repartir el aire.

## Qué calcula

1. Demanda del total de mina (DS 024-2016-EM, Anexo 38) y de cada labor.
2. Reparto de caudales con Hardy Cross y punto de operación del ventilador,
   con la curva de catálogo corregida a la densidad del sitio (0.744 kg/m³).
3. Cobertura: caudal requerido frente al que entrega la red en cada labor y
   en el total de mina.
4. La misma mina bajo las cuatro normas de VentPy. Colombia y México avisan
   que diluir el NO₂ a su TWA pediría más aire que su factor por HP.

## Cómo correrlo

```bash
pip install ventpy
python run.py            # imprime y verifica
python run.py salida/    # además guarda salida/caso.json
```

Termina en `assert`: la red converge, el ventilador opera lejos del stall y
todas las labores cumplen.

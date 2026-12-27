# Ejemplo 8 - Caso completo de una mina sintética a 4200 msnm

[English](README.md) | [Español](README.es.md)

Una mina inventada (ningún dato viene de una mina real) resuelta de principio
a fin con VentPy.

## La mina

- 4200 msnm, 8 °C, 90 trabajadores por guardia, 1500 t por guardia.
- Tres niveles unidos por una rampa de 5.0 × 4.5 m. Cada nivel tiene un tajo
  con su scoop de 150 HP y un frente de avance con su jumbo de 100 HP. Dos
  volquetes de 300 HP suben el mineral por la rampa.
- El aire entra por la rampa y sale por chimeneas raise bore de 3.1 m hacia
  un ventilador principal en superficie.
- La red tiene 15 labores, 10 nodos y 6 mallas. La resistencia de cada labor
  sale de su revestimiento, su sección y su longitud (Atkinson). Los niveles
  1 y 2 tienen reguladores (factor de choque X = 88 y 18) para repartir el
  aire.

## Qué calcula

1. La demanda del total mina (DS 024-2016-EM, Anexo 38) y de cada labor.
2. El reparto de caudales con Hardy Cross y el punto de operación del
   ventilador, con la curva del catálogo corregida a la densidad del lugar
   (0.744 kg/m³).
3. La cobertura: el caudal requerido frente al que entrega la red en cada
   labor y en el total mina.
4. La misma mina con las cuatro normas de VentPy. Chile, Colombia y México
   avisan que diluir el NO₂ hasta su TWA pediría más aire que su factor por
   HP.

## Ejecútalo

```bash
pip install ventpy
python run.py            # prints and checks
python run.py output/    # also saves output/case.json
```

Termina en `assert`: la red converge, el ventilador opera lejos del stall y
todas las labores cumplen.

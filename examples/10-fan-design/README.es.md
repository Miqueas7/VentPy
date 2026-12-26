# Ejemplo 10 - Diseño de ventilador por semejanza (leyes de los ventiladores)

[English](README.md) | [Español](README.es.md)

## Qué calcula

Una familia de curvas de ventilador (una curva por ángulo de álabe) medida
en un tamaño de catálogo de **1.6 m** y **1180 rpm** se escala con las leyes
de los ventiladores para hallar el diámetro y la velocidad que atienden un
punto de trabajo de **8400 m3/min a 2200 Pa** en una mina a **4200 msnm** y
**10 °C** (aire a 0.739 kg/m3):

- se elige la curva de mayor eficiencia (aquí `AX-001 30°`);
- su punto de máxima eficiencia (BEP) se lleva al punto de trabajo;
- la potencia en el eje es (Q/60)·P/η y el motor es el más pequeño de la
  lista que la cubre.

Con una velocidad fija (`--speed 1180`), solo cambia el diámetro y el punto
de trabajo se sale del BEP, así que la eficiencia baja.

La familia de `family.csv` es sintética, no el catálogo de un fabricante.
Las curvas escaladas son referenciales: siempre mandan las curvas del
fabricante.

## Tabla de entrada

`family.csv` tiene una fila por punto. Toda fila necesita `fan_id`,
`q_m3min` y `pressure_pa`; el diseño necesita además `efficiency` como
fracción (0.78 para 78 %). `power_kw` es opcional.

```text
fan_id,q_m3min,pressure_pa,efficiency
AX-001 25°,2600,2800,0.60
AX-001 25°,4400,2600,0.74
...
```

## Comando de la CLI

```bash
ventpy fan-design examples/10-fan-design/family.csv --flow 8400 --pressure 2200 --catalog-diameter 1.6 --catalog-speed 1180 --altitude-masl 4200 --dry-bulb-temp-c 10 --motors 250,315,355,400,450 --plot fan.png --lang es
```

`--plot` dibuja las curvas del ventilador con el aire de la mina, la curva
del sistema y el punto de trabajo (`--theme report` o `editorial`,
`--lang en` o `es`). `--out curves.csv` guarda las curvas escaladas como
tabla.

## Salida esperada

```text
FAN: AX-001 30° (design curve 2 of 2)
DUTY POINT:  Q = 8400.00 m3/min  P = 2200.00 Pa at 0.739 kg/m3
DIAMETER:    1.6029 m
SPEED:       1408 rpm
EFFICIENCY:  82.0 % (highest of the curve 82.0 %)
SHAFT POWER: 375.6 kW
MOTOR:       400 kW
```

Con `--speed 1180`: diámetro 1.8088 m, eficiencia 78.4 %, potencia en el
eje 392.6 kW, motor 400 kW.

El comando termina con `exit code 2` cuando ningún motor de la lista cubre
la potencia en el eje, o cuando el punto de trabajo cae en la zona de stall
de la curva escalada.

## Fundamento (literatura de ingeniería, NO normativa)

McPherson, M.J., *Subsurface Ventilation Engineering* (2009), Cap. 10
"Fans": sec. 10.4 (leyes de los ventiladores, semejanza) y ec. 10.28
(densidad).

## Ejecútalo

```bash
python examples/10-fan-design/run.py
```

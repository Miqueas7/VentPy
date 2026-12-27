# Example 10 - Fan design by similarity (fan laws)

[English](README.md) | [Español](README.es.md)

## What it calculates

A family of fan curves (one curve per blade angle) measured at a catalog
size of **1.6 m** and **1180 rpm** is scaled with the fan laws to find the
diameter and speed that serve a duty point of **8400 m3/min at 2200 Pa** in
a mine at **4200 m a.s.l.** and **10 °C** (air at 0.739 kg/m3):

- the curve with the highest efficiency is chosen (here `AX-001 30°`);
- its point of highest efficiency (BEP) is moved onto the duty point;
- the shaft power is (Q/60)·P/η and the motor is the smallest one in the
  list that covers it.

With a fixed speed (`--speed 1180`), only the diameter changes and the duty
point falls off the BEP, so the efficiency drops.

The family in `family.csv` is synthetic, not a manufacturer's catalog. The
scaled curves are referential: the manufacturer's curves always govern.

## Input table

`family.csv` has one row per point. Every row needs `fan_id`, `q_m3min`
and `pressure_pa`; the design also needs `efficiency` as a fraction
(0.78 for 78 %). `power_kw` is optional.

```text
fan_id,q_m3min,pressure_pa,efficiency
AX-001 25°,2600,2800,0.60
AX-001 25°,4400,2600,0.74
...
```

## CLI command

```bash
ventpy fan-design examples/10-fan-design/family.csv --flow 8400 --pressure 2200 --catalog-diameter 1.6 --catalog-speed 1180 --altitude-masl 4200 --dry-bulb-temp-c 10 --motors 250,315,355,400,450 --plot fan.png --lang es
```

`--plot` draws the fan curves at the air of the mine, the system curve and
the duty point (`--theme report` or `editorial`, `--lang en` or `es`).
`--out curves.csv` saves the scaled curves as a table.

## Expected output

```text
FAN: AX-001 30° (design curve 2 of 2)
DUTY POINT:  Q = 8400.00 m3/min  P = 2200.00 Pa at 0.739 kg/m3
DIAMETER:    1.6029 m
SPEED:       1408 rpm
EFFICIENCY:  82.0 % (highest of the curve 82.0 %)
SHAFT POWER: 375.6 kW
MOTOR:       400 kW
```

With `--speed 1180`: diameter 1.8088 m, efficiency 78.4 %, shaft power
392.6 kW, motor 400 kW.

The command ends with `exit code 2` when no motor of the list covers the
shaft power, or when the duty point falls in the stall zone of the scaled
curve.

## Basis (engineering literature, NOT regulatory)

McPherson, M.J., *Subsurface Ventilation Engineering* (2009), Ch. 10
"Fans": sec. 10.4 (fan laws, similarity) and eq. 10.28 (density).

## Run it

```bash
python examples/10-fan-design/run.py
```

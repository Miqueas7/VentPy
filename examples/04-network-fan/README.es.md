# Ejemplo 4 - Ventilador acoplado a una red (Hardy Cross + curva)

[English](README.md) | [Español](README.es.md)

## Qué calcula

El punto de operación de un ventilador axial (curva "AX-001") instalado en
el ramal `F` de la Red A: una red de ventilación con una malla en paralelo
(ramales `P1`/`P2` entre los nodos `A` y `B`) alimentada desde el nodo `S`
por el ramal del ventilador (`F`) y cerrada por el ramal de retorno (`R`).

```
S --F(fan)--> A --P1--> B --R--> S
              A --P2--> B
```

`FanCalculator.operating_point_in_network` resuelve a la vez:

1. El balance de la red (Hardy Cross, `NetworkSolver`) para una presión dada
   del ventilador.
2. La curva del ventilador (interpolación lineal entre los puntos del
   catálogo).

iterando por punto fijo hasta que las dos convergen al mismo `(Q, P)`.

## Comando de la CLI

La entrada son dos tablas: `curve.csv` (la curva del catálogo, una fila por
punto) y `branches.csv` (la red, una fila por ramal).

```bash
ventpy fan examples/04-network-fan/curve.csv --branches examples/04-network-fan/branches.csv --fan-branch F
```

## Salida esperada (líneas relevantes)

```text
FAN: AX-001
OPERATING POINT: Q = 2797.44 m3/min  P = 519.30 Pa
converged=True  in_curve_range=True  stall_ok=True
WARNINGS:
  - Monotonically decreasing curve within the catalog: no observable stall zone (peak at the first point)
```

`q_m3min ~= 2797.4 m3/min` (dentro de la tolerancia numérica de ±1.0 de la
iteración de punto fijo). `exit code == 0`: los 3 indicadores de
confiabilidad (`converged`, `stall_ok`, `in_curve_range`) son `true`.

## Por qué no hay riesgo de stall

La curva del catálogo del ventilador "AX-001" es **monótonamente
decreciente** en todo su rango (de 900 Pa a 1200 m3/min hasta 200 Pa a
3600 m3/min, sin pico interior): el `FanCalculator` no encuentra ninguna
región de la curva donde la presión suba con el caudal (la firma clásica de
la zona de bombeo o stall), así que informa `stall_ok = true` con el aviso
informativo "no observable stall zone (peak at the first point)" en vez de
calcular un margen de stall frente a un pico que no existe.

## Fundamento (literatura de ingeniería, NO normativa)

McPherson, M.J., *"Subsurface Ventilation Engineering"* (2009):

- **Cap. 7, §7.3.2**: solución de redes con mallas por el método de Hardy
  Cross (balance iterativo de caudales en ramales en paralelo).
- **Cap. 10**: curvas de ventilador, punto de operación por intersección con
  la curva del sistema y detección de stall.

## Ejecútalo

```bash
python examples/04-network-fan/run.py
```

El script arma la `NetworkDefinition` y la `FanCurve` con la API pública y
llama directamente a `FanCalculator.operating_point_in_network`, sin pasar
por `ventpy.cli`. Termina en `assert`.

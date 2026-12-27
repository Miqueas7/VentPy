# Example 8 - Complete case of a synthetic mine at 4200 m a.s.l.

[English](README.md) | [Español](README.es.md)

An invented mine (no data comes from a real mine) worked through from end to
end with VentPy.

## The mine

- 4200 m a.s.l., 8 °C, 90 workers per shift, 1500 t per shift.
- Three levels joined by a ramp of 5.0 × 4.5 m. Each level has a stope with
  its 150 HP scoop and a development face with its 100 HP jumbo. Two 300 HP
  trucks haul the ore up the ramp.
- The air enters through the ramp and leaves through raise-bored raises of
  3.1 m towards a main fan on surface.
- The network has 15 workings, 10 nodes and 6 meshes. The resistance of each
  working comes from its lining, cross-section and length (Atkinson). Levels
  1 and 2 have regulators (shock loss factor X = 88 and 18) to distribute the
  air.

## What it calculates

1. Demand of the mine total (DS 024-2016-EM, Anexo 38) and of each working.
2. Airflow distribution with Hardy Cross and operating point of the fan, with
   the catalog curve corrected to the site density (0.744 kg/m³).
3. Coverage: required airflow against the one the network delivers in each
   working and in the mine total.
4. The same mine under the four standards of VentPy. Chile, Colombia and
   Mexico warn that diluting the NO₂ to its TWA would ask for more air than
   their HP factor.

## Run it

```bash
pip install ventpy
python run.py            # prints and checks
python run.py output/    # also saves output/case.json
```

It ends in `assert`: the network converges, the fan operates far from stall
and every working complies.

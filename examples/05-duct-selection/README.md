# Example 5 - Duct diameter selection: technical vs economic

[English](README.md) | [Español](README.es.md)

## What it calculates

The sizing of an auxiliary ventilation duct (`DuctSizingCalculator`) to
carry 1200 m3/min through 400 m of spiral flexible duct
(`AirwayLining.DuctFlexibleSpiral`), with a maximum air velocity of 25 m/s,
under two different selection criteria:

- **Technical** (`DuctSizingCalculator.calculate`): among the 8 commercial
  catalog diameters (0.30 to 1.22 m), it chooses the **smallest** one that
  meets the maximum velocity.
- **Economic** (`DuctSizingCalculator.calculate_full`): among the feasible
  diameters (same velocity constraint), it chooses the one with the
  **lowest total cost** (fan energy + duct capital) over an operating
  horizon, with an energy tariff of 0.12 USD/kWh, a duct cost of 40
  USD/(m·m of diameter), 4000 operating hours and a fan efficiency of 0.65.

## There is no CLI command for this case (out of scope for v1)

The CLI of this repo (`python/ventpy/cli.py`) exposes 5 subcommands:
`demand`, `gas-limits`, `coverage`, `network`, `fan`. None of them wraps
`DuctSizingCalculator`: adding a `duct` subcommand would require deciding
its input/output schema (a single duct, or a technical/economic comparison
like this example? how is `EconomicParams`, which is optional, exposed?): a
decision on the scope of the CLI that was explicitly left out of v1. This
example documents the case through the API until that subcommand exists.

## Expected output

| Criterion | Diameter | Total cost   |
|-----------|----------|--------------|
| Technical | 1.07 m   | ~137712 USD  |
| Economic  | 1.22 m   | ~82101 USD   |

The economic diameter (1.22 m) is **larger** than the technical one
(1.07 m): it is NOT "the smallest that complies" but the one with the lowest
total cost. Even so it costs **~40% less** over the operating horizon: a
wider duct lowers the air velocity and, with it, the pressure drop and the
energy consumption of the fan; that energy saving outweighs the higher
capital cost of the wider duct.

## Basis (engineering literature, NOT regulatory)

The duct resistance physics uses the Atkinson tables of McPherson (2009),
Ch. 5 (through `AtkinsonCalculator`, reused internally by
`DuctSizingCalculator`). The list of commercial diameters
(`{0.30, 0.40, 0.50, 0.60, 0.76, 0.91, 1.07, 1.22}` m) and the default
maximum velocity are **engineering parameters of the project, NOT
regulatory**: documented as such in `include/ventpy/duct.hpp`.

## Run it

```bash
python examples/05-duct-selection/run.py
```

The script uses only the public API of `ventpy` (`DuctSizingParams`,
`EconomicParams`, `DuctSizingCalculator`) and ends in `assert`.

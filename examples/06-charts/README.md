# Example 6 - All the charts

[English](README.md) | [Español](README.es.md)

## What it does

Builds the 28 charts of `ventpy.visualization` with the cases of examples 1 to
5, 9, 10 and 11 (face with 15 workers at 4200 m a.s.l., coverage survey, network with
the AX-001 fan, duct selection and fan design) and other synthetic ones (blast of 100 kg, dust
with 5 % silica, hot working at a depth of 400 m). Each figure is 16 cm wide,
the usable width of an A4 page in Word.

```bash
pip install ventpy[viz]
python run.py          # writes the figures to ./output/
python run.py img      # regenerates the figures of this README (./img/)
```

The script checks its own numbers with `assert`: the total airflow of
example 1 (412 m³/min), the deficit of example 3 (66 m³/min), the operating
point of example 4 (2797 m³/min) and the diameter of example 5 (1.22 m).

## The charts

| File | Function | What it shows |
|---|---|---|
| 01 | `plot_flow_comparison` | Airflow per criterion, leakage and total |
| 02 | `plot_flow_breakdown` | Share of each criterion in the demand |
| 03 | `plot_altitude_corrections` | Pressure, density, volumetric factor, diesel derating and O₂ against altitude |
| 04 | `plot_personnel_flow_vs_altitude` | Airflow per person of the four standards |
| 05 | `plot_diesel_flow` | Diesel airflow against power, per standard |
| 06 | `plot_demand_sensitivity` | Tornado: how much each parameter moves the total airflow |
| 07 | `plot_blasting_flow_vs_time` | Blasting airflow against dilution time |
| 08 | `plot_dust_flow` | Dust airflow against suppression and silica |
| 09 | `plot_thermal_flow_vs_temperature` | Thermal airflow and the zone that ventilation cannot reach |
| 10 | `plot_leakage` | Airflow at the fan against the leakage factor |
| 11 | `plot_gas_limits` | Exposure limits per gas and per standard |
| 12 | `plot_coverage` | Required against measured per zone |
| 13 | `plot_station_velocities` | Velocity of each station against the band of the standard |
| 14 | `plot_balance_by_year` | Air balance and coverage per year |
| 15 | `plot_fan_operating_point` | Fan curve, system curve and operating point |
| 16 | `plot_fan_altitude` | The same curve at several altitudes |
| 17 | `plot_system_curves` | P = R·Q² curves of several resistances |
| 18 | `plot_network` | Diagram of the solved network |
| 19 | `plot_pressure_losses` | Where the pressure goes |
| 20 | `plot_pressure_profile` | Pressure along a path |
| 21 | `plot_duct_options` | Costs and hydraulics per duct diameter |
| 22 | `plot_fan_design` | Fan designed by similarity: its family of curves and duty point |
| 23 | `plot_gauging_trend` | Trend of the coverage and leakage of periodic gaugings, with its prediction band |
| 24 | `plot_temperature_by_year` | Rock and air temperatures by year and level, with the 24 and 29 °C bands |
| 25 | `plot_methane_by_year` | Airflow to dilute the methane by year and zone, against the supplied airflow |
| 26 | `plot_energy_by_year` | Ventilation energy by year, stacked by fan, with the total with a VFD where it applies |
| 27 | `plot_gas_forecast` | Short-term forecast of gas readings, in % of the limit, with its prediction band (not an alarm system) |
| 28 | `plot_compliance` | Margin of each regulatory check against its limit, with the checks not regulated or without data |

![Ventilation network](img/18_network.png)
![Fan operating point](img/15_fan.png)
![Duct selection](img/21_duct.png)

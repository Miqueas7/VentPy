# Roadmap · VentPy

VentPy nació con la norma peruana (**DS 024-2016-EM**), desde la 0.2.0 incluye la chilena
(**DS 132**) y desde la 0.3.0 la colombiana y la mexicana. La 0.5.1 agrega las minas de
carbón de Perú, Chile, Colombia y México y verifica el cumplimiento de cada norma tema por tema.
El objetivo es que sirva en toda Latinoamérica y cubra el cálculo de ventilación completo.

> **¿Quieres contribuir?** Lee [`CONTRIBUTING.md`](CONTRIBUTING.md). Las tareas marcadas
> **`buena primera tarea`** están pensadas para quien nunca ha contribuido a open source:
> son de conocimiento del dominio, no de programación avanzada.

---

## 1. Multi-norma: la prioridad

Cada país es un preajuste de `RegulatoryConfig` (`peru()`, `chile()`, `colombia()`,
`mexico()` y las variantes `chile_small_mining()`, `peru_coal()`, `chile_coal()`,
`colombia_coal()` y `mexico_coal()`), seleccionable con `for_standard(...)` o con `--standard` en la línea de
comandos y en las tablas (`peru`, `chile`, `colombia`, `mexico`, `chile-small-mining`,
`peru-coal`, `chile-coal`, `colombia-coal`, `mexico-coal`). Cada valor cita su artículo y la cita impresa
en el resultado sigue a la norma configurada.

| País | Norma | Estado | Etiqueta |
|---|---|---|---|
| 🇵🇪 Perú | DS 024-2016-EM / DS 023-2017-EM | ✅ implementado | |
| 🇨🇱 Chile | DS 132 · Reglamento de Seguridad Minera (gases: DS 594) | ✅ implementado (0.2.0) | |
| 🇨🇴 Colombia | Decreto 1886 de 2015 (mod. Decreto 944 de 2022) | ✅ implementado (0.3.0) | |
| 🇲🇽 México | NOM-023-STPS-2012 (gases: NOM-010-STPS-2014) | ✅ implementado (0.3.0) | |
| 🇵🇪 Perú, minas de carbón | DS 024-2016-EM, Arts. 258 y 259 | ✅ implementado (0.5.1): `peru_coal()` | |
| 🇨🇱 Chile, minas de carbón | DS 132, Título V (Arts. 266, 274, 279 y 285; polvo de carbón del DS 594, Art. 66) | ✅ implementado (0.5.1): `chile_coal()` | |
| 🇨🇴 Colombia, minas de carbón | Decreto 1886 de 2015, Arts. 53, 54 par. 2, 56 y 162 | ✅ implementado (0.5.1): `colombia_coal()` | |
| 🇲🇽 México, minas de carbón | NOM-032-STPS-2008 (con proyecto de reemplazo en consulta; rige la de 2008) | ✅ implementado (0.5.1): `mexico_coal()`, norma propia `RegulatoryStandard.NOM032_Mexico` | |
| 🇨🇱 Chile, pequeña minería | DS 132, Título XV (faenas de hasta 5.000 t/mes) | ✅ factor diésel (0.3.0) y aforos del Art. 628 (0.5.1): `chile_small_mining()` | |
| Otros países | Bolivia, Ecuador, Argentina, Brasil… | ⬜ **abierto** | `buena primera tarea` |

Ningún valor entra al código antes de que su tabla valor → artículo → cita esté validada
contra el texto vigente. Si conoces la norma de tu país, armar o revisar esa tabla es la
ayuda que más sirve.

**Qué implica agregar una norma** (los preajustes existentes son el modelo a copiar):

1. Ubicar en el reglamento los valores de: caudal mínimo por persona, factor por equipo
   diésel (m³/min por HP o kW), tiempo o caudal de dilución tras la voladura, velocidades
   mínimas y máximas permitidas, factor de fugas y límites de gases.
2. Añadirlos como un preajuste en `regulations.hpp` y su tabla de gases en `gas_limits.hpp`,
   **citando el artículo de cada valor**. Si la norma no regula un concepto, la cita lo dice;
   no se toma prestado el artículo de otro país.
3. Escribir un test con un caso conocido de ese país.

Si no sabes programar en C++, **abre un issue con los valores y la cita del artículo**: eso
ya es la mitad del trabajo y alguien más lo integra.

---

## 2. Módulos

| Módulo | Estado |
|---|---|
| Personal, diésel, voladura, atmósfera, fugas, gobernador | ✅ maduro |
| Polvo y térmico | ✅ implementados (0.2.0). Fuera de Perú la cita declara qué fija la norma y qué queda como criterio de ingeniería |
| Carga térmica: TGBH (Perú, Chile, México) o temperatura efectiva (Colombia) y su límite, `heat_index` y `heat_limit` | ✅ implementado (0.5.1) |
| Corrección de límites por jornada, `shift_factor`, y Fa de Chile, `altitude_factor_chile` | ✅ implementado (0.5.1) |
| Cumplimiento normativo tema por tema: `ComplianceCalculator`, `tables.compliance_table` y `ventpy compliance` (13 temas, una fila por comprobación con su cita) | ✅ implementado (0.5.1) |
| Cobertura y déficit (caudal medido frente al requerido) | ✅ implementado (0.2.0) |
| Resistencia de Atkinson, ducto, red por Hardy Cross, ventilador | ✅ implementado (0.2.0) |
| Límites de gases por norma | ✅ implementado (0.2.0) |
| Un gráfico por cada cálculo, con dos temas | ✅ implementado (0.4.0; rediseño en 0.5.0) |
| Cálculo por tablas: `tables` y la línea de comandos (tabla entra, tabla sale) | ✅ implementado (0.5.0) |
| Diseño de ventilador por semejanza (leyes del ventilador) | ✅ implementado (0.5.0) |
| Proyección del plan de minado año por año: balance de aire, temperaturas de roca y aire, metano en minas de carbón, energía y costo de los ventiladores | ✅ implementado (0.5.0), criterio de ingeniería |
| Tendencia de los aforos periódicos y pronóstico de gases a corto plazo | ✅ implementado (0.5.0), criterio de ingeniería; el pronóstico no es un sistema de alarma |

### Pendientes normativos

Valores que las normas fijan y la librería no calculaba ni verificaba. Los 13 de la 0.5.0
entraron en la 0.5.1, salvo las partes de la tabla siguiente. Donde la norma no fija un
valor, la comprobación sale `not_regulated` y la cita lo dice.

| Norma | Pendiente | Implementado en la 0.5.1 |
|---|---|---|
| Chile, DS 132 | Pequeña minería (Título XV): aforo trimestral con control anual (Art. 628) | ✅ tema `survey_interval` con `production_tpm`; hasta 1.000 t/mes la norma no fija intervalo |
| Perú, DS 024 | Minas de carbón (Arts. 258 y 259): 4,5 m³/min por hombre hasta 1.500 msnm con la escala del Art. 247, y el doble en zona «gaseada» (CH4 > 0,5 %) | ✅ `peru_coal()` (6,3 / 7,65 / 9,0 m³/min) y `ch4_percent` en la zona |
| Colombia, Decreto 1886 | Minas de carbón: mínimas por tipo de vía (Art. 56), metano (Arts. 53 y 162) y 4 m³/min por HP con CO en el escape ≤ 0,08 % (Art. 54 par. 2 num. 2) | ✅ `colombia_coal()`, `coal_airway` (`CoalAirway`), temas `methane` y `methane_monitoring` (medición del Art. 60 por la categoría del Art. 58) y `diesel_exhaust_co_ppm`. La categoría indicativa del Art. 58 ya estaba en `methane_table` (0.5.0) |
| México | Minas de carbón (NOM-032-STPS-2008) | ✅ `mexico_coal()`: personal y diésel (8.1.10.1 a), velocidad 0,5 a 8,0 m/s (8.1.10.2), metano y su medición (8.2.13.2), escape, reingreso, gases y polvo de carbón (NOM-010, filas 143 y 144: 0,4 mg/m³ antracita y 0,9 bituminoso) |
| Perú, Chile | Balance de ingresos y salidas de aire: Perú ≤ 10 % (Art. 252 lit. c), Chile pérdidas ≤ 15 % (Art. 139) | ✅ tema `air_balance`; la base del porcentaje (`q_in`) es criterio de ingeniería, declarado en la cita |
| Perú, Chile, México | Gases en el escape diésel (Perú Art. 254; Chile Art. 135; México NOM-023 8.11.6 e y NOM-032 13.5.15 e) y en el ambiente para detener el equipo | ✅ temas `diesel_exhaust` y `diesel_ambient`. El CO de 0,0025 % de la NOM-032 se copia tal como lo escribe la norma |
| Perú, Chile, Colombia, México | Ventilación auxiliar: obligatoria y distancia del ducto al frente (Perú Art. 246 lit. f; Chile Art. 141; Colombia Art. 61 num. 4; México 8.4.4 c y e) | ✅ tema `auxiliary_ventilation` |
| Perú, DS 024 | Panel de control en ventiladores principales de 2.831 m³/min o más (Art. 251) | ✅ tema `main_fan_panel` |
| Perú, México | Polvo inhalable: Perú 10 mg/m³ (Anexo 15); México 10 mg/m³ (NOM-010, fila 609) | ✅ tema `dust`, con el límite corregido por jornada, y la sílice por `SilicaType` (trípoli 0,1 mg/m³ en Perú) |
| Todas | Reingreso tras la voladura: Perú Arts. 240 y 237 lit. h; Chile Art. 585; Colombia Arts. 157 y 158; México 8.6.9 g y NOM-032 7.10 s | ✅ tema `reentry` |
| Perú, Chile, Colombia, México | Carga térmica: TGBH (Perú, Guía N.º 2 del Art. 104; Chile, DS 594 Art. 96; México, NOM-015-STPS-2001) o temperatura efectiva (Colombia, Arts. 217 y 218) | ✅ `heat_index`, `heat_limit` y tema `heat`. En Perú, sobre el nivel de acción y bajo el límite sale `compliant` con una nota en `notes` |
| Chile, Colombia, México | Corrección de límites por jornada: Chile Fj (DS 594, Art. 62) y Fa (Art. 63), Colombia Brief y Scala (Art. 39 par. 2), México (NOM-010, 10.4.1) | ✅ `shift_factor` y `altitude_factor_chile`; Perú no da método y el factor queda en 1,0 con una nota. Un factor mayor que 1 nunca se aplica |
| Todas | Exposición a gases: promedio de 8 h por jornada, STEL, techo, oxígeno y excursiones (Chile, DS 594, Art. 60) | ✅ tema `gas_exposure`; en Chile también el polvo total (DS 594, Art. 66) |
| Perú, DS 024 | Piso térmico sobre 29 °C: el Art. 252 lit. d fija 30 m/min «de 24 °C hasta 29 °C como máximo» y no dice qué pasa encima | ✅ cerrado: la norma calla y el piso se mantiene como criterio de ingeniería desde la 0.5.0, con aviso; la cita remite a `heat_index` y `heat_limit` |

Lo que queda abierto después de la 0.5.1:

| Norma | Pendiente | Por qué no entró |
|---|---|---|
| Colombia, Decreto 1886 | Art. 56 num. 3: 10 m/min a 30 m detrás del personal en frente ciego | No estaba en el plan de la 0.5.1; `CoalAirway` cubre las mínimas por tipo de vía |
| Chile, DS 594 | Fa del Art. 63 sobre los límites en mg/m³ que no son polvo | Fa se aplica al polvo; los gases van en ppm, donde el Art. 63 no rige. Para otro límite en mg/m³, el factor lo da `altitude_factor_chile` |
| Perú, DS 024 | Aforo de entradas y salidas principales | La norma solo fija la evaluación integral semestral (Art. 252): sale `not_regulated`. Si otra disposición fija un plazo, falta agregarlo |

---

## 3. Buenas primeras tareas (no normativas)

- ✅ **Ejemplos resueltos**: once casos en [`examples/`](examples/), cada uno verifica sus
  propios números. Falta todavía un caso con datos de campo. `buena primera tarea`
- ✅ **Interfaz de línea de comandos**: `ventpy demand`, `ventpy gas-limits`, `ventpy coverage`, `ventpy compliance` y más.
- ⬜ **Traducir el README** al portugués (ya está en español e inglés). `buena primera tarea`
- ✅ **Gráficos** (0.4.0): un gráfico por cálculo, esquema de la red incluido; ver
  [`examples/06-charts`](examples/06-charts/).
- ⬜ **Reportar un número que no calce** con tu experiencia de campo (¡con el valor esperado!).
  `buena primera tarea`

---

## 4. Cómo se decide

Este proyecto se usa para decisiones de **seguridad en minas**. Por eso:

- Ningún número entra sin su **referencia normativa**.
- La documentación es **conservadora**: si un módulo no está maduro, se dice.
- Se prefiere **rechazar un aporte** antes que publicar un cálculo que alguien use mal.

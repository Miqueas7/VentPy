# Glosario español → inglés de VentPy

Una sola traducción por término. Vale para avisos, errores, ayuda de la CLI, docstrings y la doc en inglés.
Referencia de uso: McPherson, *Subsurface Ventilation Engineering*, y el vocabulario de SME.

## Regla de las normas

Los nombres oficiales no se traducen: «DS 024-2016-EM», «Art. 247», «Anexo 38», «inc. 3», «DS 132»,
«Decreto 1886 de 2015», «NOM-023-STPS-2012», «NOM-032-STPS-2008», «Guía N.º 2», «LMP». Solo se traduce la explicación que los acompaña.

## Aire y demanda

| Español | Inglés | Nota |
|---|---|---|
| caudal | airflow | con unidad: «airflow (m³/min)»; no «flow rate» ni «quantity» |
| demanda / requerimiento de aire | airflow demand | igual que la API (`demand`) |
| cobertura | coverage | igual que la API |
| déficit | deficit | |
| fugas | leakage | |
| dilución | dilution | |
| velocidad mínima / máxima del aire | minimum / maximum air velocity | |
| corrección por altitud | altitude correction | |
| factor de simultaneidad | simultaneity factor | igual que la API |
| disponibilidad mecánica | mechanical availability | |
| utilización | utilization | |
| potencia efectiva | effective power | |
| criterio de ingeniería | engineering criterion | se aclara «not a legal requirement» donde el aviso lo dice |
| aforo | airflow measurement | |
| estación de aforo | measuring station | |
| levantamiento de ventilación | ventilation survey | |

## Labores

| Español | Inglés | Nota |
|---|---|---|
| labor / labores | working / workings | |
| frente | face | «working face» si hace falta precisar |
| frente ciego | blind heading | |
| tajo | stope | |
| chimenea | raise | |
| galería | drift | |
| crucero | crosscut | |
| rampa | ramp | |
| pique | shaft | |
| nivel | level | |
| sección | cross-section | área: «cross-sectional area» |
| ingreso / retorno | intake / return | |
| faena (Chile) | mining operation | |
| mina de carbón | coal mine | |
| pequeña minería | small-scale mining | |
| minería artesanal | artisanal mining | |
| guardia | shift | |

## Red, ductos y ventiladores

| Español | Inglés | Nota |
|---|---|---|
| ramal | branch | |
| nodo | node | igual que la API; decidido por Miqueas (22-dic) |
| malla | mesh | Hardy Cross |
| resistencia | resistance | Atkinson |
| pérdida por choque | shock loss | |
| expansión / contracción brusca | abrupt expansion / contraction | |
| manga de ventilación | ventilation duct | flexible: «flexible duct» |
| ducto | duct | |
| desgaste | wear | |
| ventilador principal / auxiliar | main / auxiliary fan | |
| curva del ventilador | fan curve | |
| curva del sistema | system curve | |
| punto de operación | operating point | |
| zona de bombeo (stall) | stall | |
| convergió / no convergió | converged / did not converge | |
| infactible | infeasible | |
| error de dominio | domain error | |

## Voladura, gases, polvo y calor

| Español | Inglés | Nota |
|---|---|---|
| voladura / disparo | blasting / blast | |
| explosivo | explosive | |
| agentes de voladura | blasting agents | |
| polvorín | explosives magazine | |
| tiempo de reingreso | re-entry time | |
| guía corriente (Chile, DS 132 Art. 585) | safety fuse | mecha de seguridad común, encendida a fuego; el agente de Chile confirma con el texto del artículo |
| límite máximo permisible (LMP) | maximum permissible limit | la sigla LMP se conserva en la cita |
| subcomando `lmp` | `gas-limits` | decidido por Miqueas (22-dic) |
| polvo respirable | respirable dust | |
| sílice cristalina | crystalline silica | |
| consumo de oxígeno | oxygen consumption | |
| oxidación de madera | timber oxidation | |
| autocompresión | autocompression | |
| temperatura de roca virgen | virgin rock temperature | |
| calor sensible | sensible heat | |
| estrés térmico | heat stress | |
| TGBH | WBGT | |
| refrigeración | refrigeration | |
| criterio gobernante | governing criterion | |
| de-rating por altitud | altitude derating | |
| postratamiento | aftertreatment | |
| escalón por altitud | altitude step | los tramos son `bands` |
| total mina | mine total | |
| frente de avance | development face | |
| labor caliente | hot working | |
| regulador | regulator | |
| factor de choque | shock loss factor | |
| revestimiento | lining | |
| chimenea raise bore | raise-bored raise | |
| chimenea de extracción | exhaust raise | |
| red en puente | bridge network | |
| ley cuadrática | square law | |
| curva característica | fan curve | |
| ingeniero de guardia | shift engineer | |
| fundamento normativo | regulatory basis | |
| franja de la norma | band of the standard | |
| labores de explotación, desarrollo y preparación | mining, development and preparation workings | DS 024-2016-EM, Art. 248 |

## Cumplimiento normativo, carbón y jornada (0.5.1)

| Español | Inglés | Nota |
|---|---|---|
| cumplimiento normativo | regulatory compliance | igual que la API (`compliance_table`, `ventpy compliance`) |
| comprobación | check | columna `check` |
| cumple / no cumple | compliant / non-compliant | en las tablas, `compliant` / `non_compliant` |
| la norma no lo fija | not regulated | `not_regulated`; la cita dice «fixes no …» |
| dato insuficiente | insufficient data | `insufficient_data`; una celda vacía nunca cumple |
| margen | margin | |
| balance de aire | air balance | tema `air_balance` |
| intervalo entre aforos | survey interval | tema `survey_interval` |
| panel de control | control panel | DS 024-2016-EM, Art. 251 |
| tiro fallado | misfire | |
| escape diésel / ambiente de la labor | diesel exhaust / ambient | temas `diesel_exhaust` y `diesel_ambient` |
| tubería de emergencia | emergency pipe | NOM-023-STPS-2012, 8.4.4 e |
| polvo inhalable | inhalable dust | |
| zona gaseada | gassy zone | DS 024-2016-EM, Art. 259 |
| vía (de una mina de carbón) | airway | `coal_airway`, Decreto 1886 de 2015, Art. 56 |
| vía con trole | trolley airway | `CoalAirway.Trolley` |
| jornada | shift | igual que «guardia»; el límite corregido es «limit … for the shift» (`shift_factor`) |
| temperatura efectiva | effective temperature | Decreto 1886 de 2015, Art. 217 |
| tiempo de permanencia | permitted exposure time | Decreto 1886 de 2015, Art. 218 |
| valor límite / nivel de acción | limit value / action level | Guía N.º 2 del DS 024-2016-EM |
| carga de trabajo | workload | `Workload` |
| fracción de trabajo en el ciclo | work fraction | `work_fraction` |

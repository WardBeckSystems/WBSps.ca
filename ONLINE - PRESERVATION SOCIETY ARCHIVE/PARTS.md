# Ward-Beck Parts

Built from the **WBS-INVENTORY** folder (`WBSps.env/Company sort 2026/WBS-INVENTORY-…`). Everything in that folder is about parts and stock, not device history, so it lives here. Parts that belong to a specific product are listed under [Parts by device](#parts-by-device). The source files are copied into [`PARTS/`](PARTS/).

- [Internal parts](#internal-parts) — custom potentiometers, Elma knobs and caps, switch caps
- [Part naming convention](#part-naming-convention)
- [Shelf locations](#shelf-locations)
- [Parts by device](#parts-by-device)
- [EuroBlock cross-reference](#euroblock-cross-reference)
- [Inventory count log](#inventory-count-log)
- [Footprints and datasheets](#footprints-and-datasheets)
- [Full parts list](#full-parts-list)

<!-- internal-parts -->
## Internal parts

Parts Ward-Beck numbered and stocked for itself. Gathered from every parts list, schematic and drawing in the archive. A blank taper means no source prints one: it is not guessed.

### Potentiometers (WBS 10-0XX)

63 custom potentiometers, many stacked: duals, quads, concentric pairs, and three-section frequency + Q controls. Makers: Allen-Bradley (A/B) to 1988, then Clarostat, with Bourns, Philips, Piher and TOCOS on some. Value, taper, build, maker and the modules each is in: [WBS 10 Series Potentiometers](PAGES/Potentiometers.md).

### Elma knobs

Collet knobs. 02T-SHCF: T = line (0 none, 1 line, 3 wing and line), S = size, H = shaft, C = colour, F = finish (0 glossy, 5 matte).

| Part | Description | Maker | Status | Used in | Source |
|---|---|---|---|---|---|
| 020-2225 | Knob 10mm Black with 1/8 in. Shaft and no line Elma | Elma | LEGACY |  | ERP parts list, 2015 |
| 020-3225 | Knob 14.5mm Black with 1/8 in. Shaft and no line Elma | Elma | CURRENT |  | ERP parts list, 2015 |
| 020-3620 | knob 14.5mm, shaft code 6 shaft, black, glossy, no line (decoded from the number) | Elma |  | [M490F](https://github.com/WardBeckSystems/MODULES.INPUT-PRE-AMPS.M490F-Stereo-Input-Module) | parts lists |
| 021-1220 | KNOB / 9mm - 1/8" / GLOSSY / BLACK / TOP | Elma | LEGACY | [M462](https://github.com/WardBeckSystems/MODULES.FILTERS.M462-Equalizer-Module), [M609](https://github.com/WardBeckSystems/MODULES.AMPLIFIERS.M609-Remote-Sensitivity-Distribution-Amplifier), [M612A](https://github.com/WardBeckSystems/MODULES.AMPLIFIERS.M612A-Audio-Distribution-Amplifier) | Vintage Parts price list |
| 021-1225 | KNOB / 9mm - 1/8" / MATT / BLACK / TOP | Elma | LEGACY |  | Vintage Parts price list |
| 021-2220 | KNOB / 10mm - 1/8" / GLOSSY / BLACK | Elma | LEGACY | [M462C](https://github.com/WardBeckSystems/MODULES.FILTERS.M462C-Stereo-Equalizer-Module), [M475A](https://github.com/WardBeckSystems/MODULES.MONITORING.M475A-Stereo-Monitor-Module), [M562C](https://github.com/WardBeckSystems/MODULES.FILTERS.M562C-Stereo-Equalizer-Module) | Vintage Parts price list |
| 021-2225 | Knob 10mm Black with 1/8 in. Shaft and White line Elma | Elma | CURRENT | D8212F, [M445](https://github.com/WardBeckSystems/MODULES.METER.M445-Extended-Range-Meter), [M462C](https://github.com/WardBeckSystems/MODULES.FILTERS.M462C-Stereo-Equalizer-Module), [M472A](https://github.com/WardBeckSystems/MODULES.FILTERS.M472A-Stereo-Equalizer-Module), [M520A](https://github.com/WardBeckSystems/MODULES.INPUT-PRE-AMPS.M520A-Mono-Input-Module), [M521A](https://github.com/WardBeckSystems/MODULES.INPUT-PRE-AMPS.M521A-Stereo-Input-Module), [M522](https://github.com/WardBeckSystems/MODULES.FILTERS.M522-Equalizer-Module), [M522B](https://github.com/WardBeckSystems/MODULES.FILTERS.M522B-Equalizer-Module), [M523](https://github.com/WardBeckSystems/MODULES.SUMMING.M523-Stereo-Submaster-Module), [M562C](https://github.com/WardBeckSystems/MODULES.FILTERS.M562C-Stereo-Equalizer-Module), [M7880](https://github.com/WardBeckSystems/MODULES.COMMUNICATION.M7880-Intercom-System), [M7880H](https://github.com/WardBeckSystems/MODULES.COMMUNICATION.M7880H-Intercom-Module), [M8205](https://github.com/WardBeckSystems/MODULES.AMPLIFIERS.M8205-Audio-Distribution-Amplifier), M8205B, [M901](https://github.com/WardBeckSystems/MODULES.RENAISSANCE.M901-Input-Module), [M905B](https://github.com/WardBeckSystems/MODULES.RENAISSANCE.M905B-Studio-Monitor-Module), [M922](https://github.com/WardBeckSystems/MODULES.RENAISSANCE.M922-Equalizer-Module), microCOM, microCOM II | ERP parts list, 2015 |
| 021-2520 | knob 10mm, 1/4" shaft, black, glossy, with line (decoded from the number) | Elma |  | [M405](https://github.com/WardBeckSystems/MODULES.METER.M405-Extended-Range-VU-Meter) | parts lists |
| 021-3225 | knob 14.5mm, 1/8" shaft, black, matte, with line (decoded from the number) | Elma |  |  |  |
| 021-3520 | KNOB / 14.5mm - 1/4" / GLOSSY / BLACK | Elma | LEGACY | [880651](https://github.com/WardBeckSystems/CONSOLE.880651-TVO-M1204B), [L1202A](https://github.com/WardBeckSystems/CONSOLE.MODEL.L1202A), [M453A](https://github.com/WardBeckSystems/MODULES.AMPLIFIERS.M453A-Cue-Amplifier), [M462](https://github.com/WardBeckSystems/MODULES.FILTERS.M462-Equalizer-Module), [M467](https://github.com/WardBeckSystems/MODULES.DYNAMICS.M467-Noise-Gate-and-Meter-Module), [M471C](https://github.com/WardBeckSystems/MODULES.INPUT-PRE-AMPS.M471C-Stereo-Input-Module), [M475A](https://github.com/WardBeckSystems/MODULES.MONITORING.M475A-Stereo-Monitor-Module), [M490F](https://github.com/WardBeckSystems/MODULES.INPUT-PRE-AMPS.M490F-Stereo-Input-Module), [M490N](https://github.com/WardBeckSystems/MODULES.INPUT-PRE-AMPS.M490N-Stereo-Input-Module), [M609](https://github.com/WardBeckSystems/MODULES.AMPLIFIERS.M609-Remote-Sensitivity-Distribution-Amplifier) | Vintage Parts price list |
| 021-3525 | KNOB / 14.5mm - 1/4" / MATT / BLACK | Elma | LEGACY | [M462](https://github.com/WardBeckSystems/MODULES.FILTERS.M462-Equalizer-Module), [M467](https://github.com/WardBeckSystems/MODULES.DYNAMICS.M467-Noise-Gate-and-Meter-Module), [M529](https://github.com/WardBeckSystems/MODULES.COMMUNICATION.M529-Communications-Module), [M7880](https://github.com/WardBeckSystems/MODULES.COMMUNICATION.M7880-Intercom-System), WBS-St-Series-Stereo-Console, microCOM, microCOM II | Vintage Parts price list |
| 021-4104 | knob size code 4, shaft code 1 shaft, colour code 0, with line (decoded from the number) | Elma |  | [M463LA](https://github.com/WardBeckSystems/MODULES.SUMMING.M463LA-Submaster-Module) | parts lists |
| 021-4520 | knob size code 4, 1/4" shaft, black, glossy, with line (decoded from the number) | Elma |  | [790236](https://github.com/WardBeckSystems/CONSOLE.790236-Maryland-L3242A) | parts lists |
| 021-4525 | knob size code 4, 1/4" shaft, black, matte, with line (decoded from the number) | Elma |  | [880134](https://github.com/WardBeckSystems/CONSOLE.880134-CFTO-ST) | parts lists |
| 021-5520 | knob size code 5, 1/4" shaft, black, glossy, with line (decoded from the number) | Elma |  | [M405](https://github.com/WardBeckSystems/MODULES.METER.M405-Extended-Range-VU-Meter) | parts lists |
| 021-5525 | knob size code 5, 1/4" shaft, black, matte, with line (decoded from the number) | Elma |  |  |  |
| 023-2220 | KNOB / 10mm - 1/8" / GLOSSY / BLACK / WING | Elma | LEGACY | [M471C](https://github.com/WardBeckSystems/MODULES.INPUT-PRE-AMPS.M471C-Stereo-Input-Module) | Vintage Parts price list |
| 023-2225 | Knob 10mm Black with 1/8 in. Shaft with wing and White line Elma | Elma | LEGACY | [M520A](https://github.com/WardBeckSystems/MODULES.INPUT-PRE-AMPS.M520A-Mono-Input-Module), [M521](https://github.com/WardBeckSystems/MODULES.INPUT-PRE-AMPS.M521-Stereo-Input-Module), [M521A](https://github.com/WardBeckSystems/MODULES.INPUT-PRE-AMPS.M521A-Stereo-Input-Module), [M523](https://github.com/WardBeckSystems/MODULES.SUMMING.M523-Stereo-Submaster-Module), [M529](https://github.com/WardBeckSystems/MODULES.COMMUNICATION.M529-Communications-Module) | ERP parts list, 2015 |
| 023-2325 | knob 10mm, shaft code 3 shaft, black, matte, wing and line (decoded from the number) | Elma |  |  |  |
| 023-3220 | knob 14.5mm, 1/8" shaft, black, glossy, wing and line (decoded from the number) | Elma |  | [M490M](https://github.com/WardBeckSystems/MODULES.INPUT-PRE-AMPS.M490M-Stereo-Input-Module), [M490N](https://github.com/WardBeckSystems/MODULES.INPUT-PRE-AMPS.M490N-Stereo-Input-Module), [SA14](https://github.com/WardBeckSystems/SUBASSEMBLY.SA14-001-Cue-Line-Selector) | parts lists |
| 023-3225 | knob 14.5mm, 1/8" shaft, black, matte, wing and line (decoded from the number) | Elma |  |  |  |
| 023-3520 | KNOB / 14.5mm - 1/4" / GLOSSY / BLACK / WING | Elma | LEGACY | [M459](https://github.com/WardBeckSystems/MODULES.ROUTING.M459-Effects-Switcher-Module), [M462](https://github.com/WardBeckSystems/MODULES.FILTERS.M462-Equalizer-Module), [M462C](https://github.com/WardBeckSystems/MODULES.FILTERS.M462C-Stereo-Equalizer-Module), [M471C](https://github.com/WardBeckSystems/MODULES.INPUT-PRE-AMPS.M471C-Stereo-Input-Module), [M473B](https://github.com/WardBeckSystems/MODULES.SUMMING.M473B-Stereo-Submaster-Module), [M490F](https://github.com/WardBeckSystems/MODULES.INPUT-PRE-AMPS.M490F-Stereo-Input-Module), [M490L](https://github.com/WardBeckSystems/MODULES.INPUT-PRE-AMPS.M490L-Stereo-Input-Module), [M562C](https://github.com/WardBeckSystems/MODULES.FILTERS.M562C-Stereo-Equalizer-Module) | Vintage Parts price list |
| 023-3525 | KNOB / 14.5mm - 1/4" / MATT / BLACK / WING | Elma | LEGACY | [880651](https://github.com/WardBeckSystems/CONSOLE.880651-TVO-M1204B), [M462](https://github.com/WardBeckSystems/MODULES.FILTERS.M462-Equalizer-Module), [M462C](https://github.com/WardBeckSystems/MODULES.FILTERS.M462C-Stereo-Equalizer-Module), [M472A](https://github.com/WardBeckSystems/MODULES.FILTERS.M472A-Stereo-Equalizer-Module), [M522](https://github.com/WardBeckSystems/MODULES.FILTERS.M522-Equalizer-Module), [M522B](https://github.com/WardBeckSystems/MODULES.FILTERS.M522B-Equalizer-Module), [M562C](https://github.com/WardBeckSystems/MODULES.FILTERS.M562C-Stereo-Equalizer-Module), [M901](https://github.com/WardBeckSystems/MODULES.RENAISSANCE.M901-Input-Module), [M922](https://github.com/WardBeckSystems/MODULES.RENAISSANCE.M922-Equalizer-Module) | Vintage Parts price list |
| 023-4520 | knob size code 4, 1/4" shaft, black, glossy, wing and line (decoded from the number) | Elma |  | [M405](https://github.com/WardBeckSystems/MODULES.METER.M405-Extended-Range-VU-Meter) | parts lists |
| 023-4525 | knob size code 4, 1/4" shaft, black, matte, wing and line (decoded from the number) | Elma |  |  |  |
| S150-250-BLACK | Knob 15mm Matte Black 1/4" S.DIA |  | CURRENT |  | ERP parts list, 2015 |
| S151-125-BLACK | Knob 15mm Matte Black 1/8" S.DIA |  | CURRENT |  | ERP parts list, 2015 |

### Elma knob caps

Caps for the knobs. 040-SLCF: S = size, L = line (0 none, 6 line), C = colour (1 grey, 2 black, 3 red, 5 yellow, 6 green), F = finish (0 glossy, 5 matte).

| Part | Description | Maker | Status | Used in | Source |
|---|---|---|---|---|---|
| 040-1025 | Knob Cap 7mm Matte Black without line for 10mm knob Elma | Elma | CURRENT |  | ERP parts list, 2015 |
| 040-1035 | CAP / 7mm / MATT / RED / NO LINE | Elma | NOS |  | Vintage Parts price list |
| 040-1055 | Knob Cap 7mm Matte Yellow without line for 10mm knob Elma | Elma | NOS |  | ERP parts list, 2015 |
| 040-1065 | Knob Cap 7mm Matte Green without line for 10mm knob Elma | Elma | CURRENT |  | ERP parts list, 2015 |
| 040-1610 | CAP / 7mm / MATT / GREY / WITH LINE | Elma | LEGACY | [M471C](https://github.com/WardBeckSystems/MODULES.INPUT-PRE-AMPS.M471C-Stereo-Input-Module) | Vintage Parts price list |
| 040-1615 | Knob Cap 7mm Matte Grey with line for 10mm knob Elma | Elma | LEGACY | D8212F, [M445](https://github.com/WardBeckSystems/MODULES.METER.M445-Extended-Range-Meter), [M520A](https://github.com/WardBeckSystems/MODULES.INPUT-PRE-AMPS.M520A-Mono-Input-Module), [M529](https://github.com/WardBeckSystems/MODULES.COMMUNICATION.M529-Communications-Module), [M8205](https://github.com/WardBeckSystems/MODULES.AMPLIFIERS.M8205-Audio-Distribution-Amplifier), M8205B | ERP parts list, 2015 |
| 040-1620 | CAP / 7mm / GLOSSY / BLACK / WITH LINE | Elma | LEGACY | [M471C](https://github.com/WardBeckSystems/MODULES.INPUT-PRE-AMPS.M471C-Stereo-Input-Module), [M609](https://github.com/WardBeckSystems/MODULES.AMPLIFIERS.M609-Remote-Sensitivity-Distribution-Amplifier), [M612A](https://github.com/WardBeckSystems/MODULES.AMPLIFIERS.M612A-Audio-Distribution-Amplifier) | Vintage Parts price list |
| 040-1625 | Knob Cap 7mm Matte Black with line for 10mm knob Elma | Elma | LEGACY | [M520A](https://github.com/WardBeckSystems/MODULES.INPUT-PRE-AMPS.M520A-Mono-Input-Module), [M7880](https://github.com/WardBeckSystems/MODULES.COMMUNICATION.M7880-Intercom-System), [M7880H](https://github.com/WardBeckSystems/MODULES.COMMUNICATION.M7880H-Intercom-Module), [M905B](https://github.com/WardBeckSystems/MODULES.RENAISSANCE.M905B-Studio-Monitor-Module), microCOM, microCOM II | ERP parts list, 2015 |
| 040-1630 | CAP / 7mm / GLOSSY / RED / WITH LINE | Elma | LEGACY | [M462](https://github.com/WardBeckSystems/MODULES.FILTERS.M462-Equalizer-Module), [M462C](https://github.com/WardBeckSystems/MODULES.FILTERS.M462C-Stereo-Equalizer-Module), [M475A](https://github.com/WardBeckSystems/MODULES.MONITORING.M475A-Stereo-Monitor-Module), [M562C](https://github.com/WardBeckSystems/MODULES.FILTERS.M562C-Stereo-Equalizer-Module) | Vintage Parts price list |
| 040-1635 | Knob Cap 7mm Matte Red with line for 10mm knob Elma | Elma | LEGACY | [M462](https://github.com/WardBeckSystems/MODULES.FILTERS.M462-Equalizer-Module), [M462C](https://github.com/WardBeckSystems/MODULES.FILTERS.M462C-Stereo-Equalizer-Module), [M522](https://github.com/WardBeckSystems/MODULES.FILTERS.M522-Equalizer-Module), [M522B](https://github.com/WardBeckSystems/MODULES.FILTERS.M522B-Equalizer-Module), [M562C](https://github.com/WardBeckSystems/MODULES.FILTERS.M562C-Stereo-Equalizer-Module), [M901](https://github.com/WardBeckSystems/MODULES.RENAISSANCE.M901-Input-Module), [M922](https://github.com/WardBeckSystems/MODULES.RENAISSANCE.M922-Equalizer-Module) | ERP parts list, 2015 |
| 040-1650 | CAP / 7mm / GLOSSY / YELLOW / WITH LINE | Elma | LEGACY | [M462](https://github.com/WardBeckSystems/MODULES.FILTERS.M462-Equalizer-Module), [M462C](https://github.com/WardBeckSystems/MODULES.FILTERS.M462C-Stereo-Equalizer-Module) | Vintage Parts price list |
| 040-1655 | Knob Cap 7mm Matte Yellow with line for 10mm knob Elma | Elma | LEGACY | [M462](https://github.com/WardBeckSystems/MODULES.FILTERS.M462-Equalizer-Module), [M462C](https://github.com/WardBeckSystems/MODULES.FILTERS.M462C-Stereo-Equalizer-Module), [M522](https://github.com/WardBeckSystems/MODULES.FILTERS.M522-Equalizer-Module), [M522B](https://github.com/WardBeckSystems/MODULES.FILTERS.M522B-Equalizer-Module), [M562C](https://github.com/WardBeckSystems/MODULES.FILTERS.M562C-Stereo-Equalizer-Module), [M901](https://github.com/WardBeckSystems/MODULES.RENAISSANCE.M901-Input-Module), [M922](https://github.com/WardBeckSystems/MODULES.RENAISSANCE.M922-Equalizer-Module) | ERP parts list, 2015 |
| 040-1660 | CAP / 7mm / GLOSSY / GREEN / WITH LINE | Elma | LEGACY | [M462](https://github.com/WardBeckSystems/MODULES.FILTERS.M462-Equalizer-Module), [M462C](https://github.com/WardBeckSystems/MODULES.FILTERS.M462C-Stereo-Equalizer-Module), [M562C](https://github.com/WardBeckSystems/MODULES.FILTERS.M562C-Stereo-Equalizer-Module) | Vintage Parts price list |
| 040-1665 | Knob Cap 7mm Matte Green with line for 10mm knob Elma | Elma | LEGACY | [M462](https://github.com/WardBeckSystems/MODULES.FILTERS.M462-Equalizer-Module), [M462C](https://github.com/WardBeckSystems/MODULES.FILTERS.M462C-Stereo-Equalizer-Module), [M522](https://github.com/WardBeckSystems/MODULES.FILTERS.M522-Equalizer-Module), [M522B](https://github.com/WardBeckSystems/MODULES.FILTERS.M522B-Equalizer-Module), [M901](https://github.com/WardBeckSystems/MODULES.RENAISSANCE.M901-Input-Module), [M922](https://github.com/WardBeckSystems/MODULES.RENAISSANCE.M922-Equalizer-Module) | ERP parts list, 2015 |
| 040-2515 | cap size code 2, grey, matte, line code 5 (decoded from the number) | Elma |  | [M462](https://github.com/WardBeckSystems/MODULES.FILTERS.M462-Equalizer-Module) | parts lists |
| 040-3020 | cap 10mm (for 14.5mm knob), black, glossy, no line (decoded from the number) | Elma |  | [M459](https://github.com/WardBeckSystems/MODULES.ROUTING.M459-Effects-Switcher-Module) | parts lists |
| 040-3025 | Knob Cap 10mm Matte Black without line for 14.5mm knob Elma | Elma | NOS |  | ERP parts list, 2015 |
| 040-3035 | Knob Cap 10mm Matte Red without line for 14.5mm knob Elma | Elma | LEGACY |  | ERP parts list, 2015 |
| 040-3055 | Knob Cap 10mm Matte Yellow without line for 14.5mm knob Elma | Elma | LEGACY |  | ERP parts list, 2015 |
| 040-3065 | Knob Cap 10mm Matte Green without line for 14.5mm knob Elma | Elma | CURRENT |  | ERP parts list, 2015 |
| 040-3610 | CAP / 10mm / GLOSSY / GREY / WITH LINE | Elma | LEGACY | [L1202A](https://github.com/WardBeckSystems/CONSOLE.MODEL.L1202A), [M475A](https://github.com/WardBeckSystems/MODULES.MONITORING.M475A-Stereo-Monitor-Module) | Vintage Parts price list |
| 040-3615 | Knob Cap 10mm Matte Grey with line for 14.5mm knob Elma | Elma | LEGACY |  | ERP parts list, 2015 |
| 040-3620 | CAP / 10mm / GLOSSY / BLACK / WITH LINE | Elma | LEGACY | [M453A](https://github.com/WardBeckSystems/MODULES.AMPLIFIERS.M453A-Cue-Amplifier), [M467](https://github.com/WardBeckSystems/MODULES.DYNAMICS.M467-Noise-Gate-and-Meter-Module), [M471C](https://github.com/WardBeckSystems/MODULES.INPUT-PRE-AMPS.M471C-Stereo-Input-Module), [M473B](https://github.com/WardBeckSystems/MODULES.SUMMING.M473B-Stereo-Submaster-Module), [M490F](https://github.com/WardBeckSystems/MODULES.INPUT-PRE-AMPS.M490F-Stereo-Input-Module), [M490M](https://github.com/WardBeckSystems/MODULES.INPUT-PRE-AMPS.M490M-Stereo-Input-Module), [M490N](https://github.com/WardBeckSystems/MODULES.INPUT-PRE-AMPS.M490N-Stereo-Input-Module), [M497A](https://github.com/WardBeckSystems/MODULES.SUMMING.M497A-Dual-Master-Module), [M609](https://github.com/WardBeckSystems/MODULES.AMPLIFIERS.M609-Remote-Sensitivity-Distribution-Amplifier) | Vintage Parts price list |
| 040-3625 | Knob Cap 10mm Matte Black with line for 14.5mm knob Elma | Elma | LEGACY | [880651](https://github.com/WardBeckSystems/CONSOLE.880651-TVO-M1204B), [M467](https://github.com/WardBeckSystems/MODULES.DYNAMICS.M467-Noise-Gate-and-Meter-Module), [M529](https://github.com/WardBeckSystems/MODULES.COMMUNICATION.M529-Communications-Module), [M7880](https://github.com/WardBeckSystems/MODULES.COMMUNICATION.M7880-Intercom-System), WBS-St-Series-Stereo-Console, microCOM, microCOM II | ERP parts list, 2015 |
| 040-3630 | CAP / 10mm / GLOSSY / RED / WITH LINE | Elma | LEGACY | [L1202A](https://github.com/WardBeckSystems/CONSOLE.MODEL.L1202A), [M462](https://github.com/WardBeckSystems/MODULES.FILTERS.M462-Equalizer-Module), [M462C](https://github.com/WardBeckSystems/MODULES.FILTERS.M462C-Stereo-Equalizer-Module), [M562C](https://github.com/WardBeckSystems/MODULES.FILTERS.M562C-Stereo-Equalizer-Module) | Vintage Parts price list |
| 040-3635 | Knob Cap 10mm Matte Red with line for 14.5mm knob Elma | Elma | LEGACY | [M462](https://github.com/WardBeckSystems/MODULES.FILTERS.M462-Equalizer-Module), [M462C](https://github.com/WardBeckSystems/MODULES.FILTERS.M462C-Stereo-Equalizer-Module), [M522](https://github.com/WardBeckSystems/MODULES.FILTERS.M522-Equalizer-Module), [M901](https://github.com/WardBeckSystems/MODULES.RENAISSANCE.M901-Input-Module), [M922](https://github.com/WardBeckSystems/MODULES.RENAISSANCE.M922-Equalizer-Module) | ERP parts list, 2015 |
| 040-3650 | CAP / 10mm / GLOSSY / YELLOW / WITH LINE | Elma | LEGACY | [M462](https://github.com/WardBeckSystems/MODULES.FILTERS.M462-Equalizer-Module), [M462C](https://github.com/WardBeckSystems/MODULES.FILTERS.M462C-Stereo-Equalizer-Module) | Vintage Parts price list |
| 040-3655 | Knob Cap 10mm Matte Yellow with line for 14.5mm knob Elma | Elma | LEGACY | [M462C](https://github.com/WardBeckSystems/MODULES.FILTERS.M462C-Stereo-Equalizer-Module), [M522](https://github.com/WardBeckSystems/MODULES.FILTERS.M522-Equalizer-Module), [M522B](https://github.com/WardBeckSystems/MODULES.FILTERS.M522B-Equalizer-Module), [M901](https://github.com/WardBeckSystems/MODULES.RENAISSANCE.M901-Input-Module), [M922](https://github.com/WardBeckSystems/MODULES.RENAISSANCE.M922-Equalizer-Module) | ERP parts list, 2015 |
| 040-3660 | CAP / 10mm / GLOSSY / GREEN / WITH LINE | Elma | LEGACY | [L1202A](https://github.com/WardBeckSystems/CONSOLE.MODEL.L1202A), [M462](https://github.com/WardBeckSystems/MODULES.FILTERS.M462-Equalizer-Module), [M462C](https://github.com/WardBeckSystems/MODULES.FILTERS.M462C-Stereo-Equalizer-Module) | Vintage Parts price list |
| 040-3665 | Knob Cap 10mm Matte Green with line for 14.5mm knob Elma | Elma | LEGACY | [M462](https://github.com/WardBeckSystems/MODULES.FILTERS.M462-Equalizer-Module), [M462C](https://github.com/WardBeckSystems/MODULES.FILTERS.M462C-Stereo-Equalizer-Module), [M522](https://github.com/WardBeckSystems/MODULES.FILTERS.M522-Equalizer-Module), [M522B](https://github.com/WardBeckSystems/MODULES.FILTERS.M522B-Equalizer-Module), [M901](https://github.com/WardBeckSystems/MODULES.RENAISSANCE.M901-Input-Module), [M922](https://github.com/WardBeckSystems/MODULES.RENAISSANCE.M922-Equalizer-Module) | ERP parts list, 2015 |
| 040-4610 | cap size code 4, grey, glossy, with line (decoded from the number) | Elma |  | [880134](https://github.com/WardBeckSystems/CONSOLE.880134-CFTO-ST) | parts lists |
| 040-4615 | cap size code 4, grey, matte, with line (decoded from the number) | Elma |  |  |  |
| 040-4620 | cap size code 4, black, glossy, with line (decoded from the number) | Elma |  | [790236](https://github.com/WardBeckSystems/CONSOLE.790236-Maryland-L3242A) | parts lists |
| 040-4625 | cap size code 4, black, matte, with line (decoded from the number) | Elma |  |  |  |
| 040-5025 | cap size code 5, black, matte, no line (decoded from the number) | Elma |  |  |  |
| 040-5620 | cap size code 5, black, glossy, with line (decoded from the number) | Elma |  | [M405](https://github.com/WardBeckSystems/MODULES.METER.M405-Extended-Range-VU-Meter) | parts lists |
| C150-BLACK | Knob Cap 15mm Matte Black No Line |  | CURRENT |  | ERP parts list, 2015 |

### Switch caps

Caps, buttons and lenses for the push switches.

| Part | Description | Maker | Status | Used in | Source |
|---|---|---|---|---|---|
| 325-0071 | Switch Cap Red |  |  |  | ERP parts list, 2015 |
| 325-0073 | Switch Cap Yellow |  |  | [M490F](https://github.com/WardBeckSystems/MODULES.INPUT-PRE-AMPS.M490F-Stereo-Input-Module), [M490G](https://github.com/WardBeckSystems/MODULES.INPUT-PRE-AMPS.M490G-Mic-Input-Module), [M490H](https://github.com/WardBeckSystems/MODULES.INPUT-PRE-AMPS.M490H-Line-Input-Module), [M490L](https://github.com/WardBeckSystems/MODULES.INPUT-PRE-AMPS.M490L-Stereo-Input-Module), [M490M](https://github.com/WardBeckSystems/MODULES.INPUT-PRE-AMPS.M490M-Stereo-Input-Module), [M490N](https://github.com/WardBeckSystems/MODULES.INPUT-PRE-AMPS.M490N-Stereo-Input-Module), [M901A](https://github.com/WardBeckSystems/MODULES.RENAISSANCE.M901A-Universal-Input-Module), [M901B](https://github.com/WardBeckSystems/MODULES.RENAISSANCE.M901B-Mic-Input-Module), [M901C](https://github.com/WardBeckSystems/MODULES.RENAISSANCE.M901C-Line-Input-Module), [M901D](https://github.com/WardBeckSystems/MODULES.RENAISSANCE.M901D-Input-Module), [M901NW](https://github.com/WardBeckSystems/MODULES.RENAISSANCE.M901NW-Input-Module) | ERP parts list, 2015 |
| 326-0071 | 5/8 x 3/4 Red Switch Cap (Dialight) | Dialight |  | [M901A](https://github.com/WardBeckSystems/MODULES.RENAISSANCE.M901A-Universal-Input-Module), [M901B](https://github.com/WardBeckSystems/MODULES.RENAISSANCE.M901B-Mic-Input-Module), [M901C](https://github.com/WardBeckSystems/MODULES.RENAISSANCE.M901C-Line-Input-Module), [M901D](https://github.com/WardBeckSystems/MODULES.RENAISSANCE.M901D-Input-Module), [M901NW](https://github.com/WardBeckSystems/MODULES.RENAISSANCE.M901NW-Input-Module) | label database |
| F01-01 | BUTTON / F01-FMR /  / BLACK | ITT | LEGACY |  | Vintage Parts price list |
| F01-02 | BUTTON / F01-FMR /  / WHITE | ITT | LEGACY | microCOM II | Vintage Parts price list |
| F01-03 | BUTTON / F02-FG /  / RED | ITT | LEGACY |  | Vintage Parts price list |
| F01-04 | BUTTON / F01-FMR /  / GREY | ITT | LEGACY |  | Vintage Parts price list |
| F02-01 | BUTTON / F02-FG /  / BLACK | ITT | LEGACY |  | Vintage Parts price list |
| F02-02 | BUTTON / F02-FG /  / WHITE | ITT | LEGACY |  | Vintage Parts price list |
| F02-04 | BUTTON / F02-FG /  / GREY | ITT | LEGACY |  | Vintage Parts price list |
| G003A | Switch Cap Black |  |  |  | ERP parts list, 2015 |
| ITT M470 LED lens | BUTTON / M470 Lens - LED /  / RED | ITT | LEGACY |  | Vintage Parts price list |
| KD0101 | Switch Cap Black | ITT |  |  | ERP parts list, 2015 |
| KD0102 | Switch Cap White | ITT |  |  | ERP parts list, 2015 |
| KD0103 | Switch Cap Red | ITT |  |  | ERP parts list, 2015 |
| KD0104 | Switch Cap Grey | ITT |  |  | ERP parts list, 2015 |
| KD0106 | Switch Cap Yellow | ITT |  |  | ERP parts list, 2015 |
| KD0108 | Switch Cap Green | ITT |  |  | ERP parts list, 2015 |
| TS-1-B6D1 | Switch Tactile Circle Red Cap with Red LED |  |  |  | ERP parts list, 2015 |
| TS-1-B6D5 | Switch Tactile Circle Grey Cap with Red LED |  |  |  | ERP parts list, 2015 |
| TS-1-B6D6 | Switch Tactile Circle Black Cap with Red LED |  |  |  | ERP parts list, 2015 |

_Synthesized by `tools/internal_parts.py` from `_catalog/internal_parts.json`._
<!-- /internal-parts -->
## Part naming convention

_MiSys part naming convention (from `#Inventory #Part #NamingConventions.xlsx`)._

|  |
|---|
| MiSys Part Naming Convention |

### BNC's

|  |  |  |  |  |
|---|---|---|---|---|
| Type | hyphen | Style | Data Rate |  |
| example | BNC | - | CE | 3G |
|  |  | CE - Card edge | 3G - 3gig |  |
|  |  | RA - Right Angle | 1G5 - 1.5g |  |
|  |  | OG - opengear | 1G  - 1Gig |  |

### Capacitors (1xx)

|  |  |  |  |  |  |  |  |  |  |  |  |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Type: | Voltage | Material | Hyphen | Value | 0 places | tolerance | slash | Mounting | (space) | Package size |  |
| Example: | C | 6v3 | C | - | 10 | 5 | K | / | SM |  | 402 |
|  | V - decimal place for x10^0 units | C - Ceramic |  | * referenced to pico farad ie. 106 = 10uF, 100 = 10pF |  | F +-1% |  | SM - surface mount |  | 402 |  |
|  | K - decimal place for x10^3 | T - Tantalum |  |  |  | G +- 2% |  |  |  | 802 |  |
|  |  |  |  |  |  | J +-5% |  |  |  | 602 |  |
|  |  |  |  |  |  | K +-10% |  |  |  | C - CCASE |  |
|  |  |  |  |  |  | M +-20% |  |  |  |  |  |

### Capacitors (any integer)

|  |  |  |  |  |  |  |  |  |  |  |  |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Type: | Voltage | Material | Hyphen | Value | Multiplier | tolerance | slash | Mounting | (space) | Package size |  |
| Example: | C | 6V3 | C | - | 47 | M | K | / | SM |  | 402 |
|  | V - decimal place for x10^0 units | C - Ceramic |  |  | # referenced to pico | F +-1% |  | SM - serface mount |  | 402 |  |
|  | K - decimal place for x10^3 | T - Tantalum |  |  |  | G +- 2% |  |  |  | 802 |  |
|  |  |  |  |  |  | J +-5% |  |  |  | 602 |  |
|  |  |  |  |  |  | K +-10% |  |  |  | C - CCASE |  |
|  |  |  |  |  |  | M +-20% |  |  |  |  |  |

### Inductors

|  |  |  |  |  |  |  |  |  |  |  |  |  |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Type | Current (Amps) |  | Hyphen | Value (H) | Hyphen | Quality Factor | value | slash | Mounting | (space) | Package Size |  |
| Inductors | L | 300m |  | - | 2u2 | - | Q | 8 | / | SM |  | 402 |
|  | M - x10^-3 |  |  | H - x10^0 |  |  |  |  | SM - surface mount |  | 402 |  |
|  | u - x10^-6 |  |  | M - x10^-3 |  |  |  |  |  |  | 602 |  |
|  | A - x10^0 |  |  | u - x10^6 |  |  |  |  |  |  | 802 |  |
|  |  |  |  | n - x10^-9 |  |  |  |  |  |  | 1206 |  |
|  |  |  |  | p - x10^-12 |  |  |  |  |  |  |  |  |

### Resistors

|  |  |  |  |  |  |  |  |  |  |
|---|---|---|---|---|---|---|---|---|---|
| Value(Ohm) | - | Power Rating | - | Tolerance | / | Mounting | (space) | Package size |  |
| Example: | 3R2 | - | 1/16w | - | 0.01 | / | SM |  | 402 |
| R - x10^0 |  |  |  |  |  | SM - surface mount |  | 402 |  |
| M - x10^6 |  |  |  |  |  |  |  | 602 |  |
| K - x10^3 |  |  |  |  |  |  |  | 802 |  |

## Shelf locations

Location codes are **unit letter + shelf letter + bin number** (e.g. `BB4` = unit B, shelf B, bin 4). From `WBS Shelf Naming.xlsx` / `WBS-WORKFLOW-Shelf Labels.xlsx`.

| Unit | Locations |
|---|---|
| A | AA1, AA2, AA3, AA4, AA5, AB1, AB2, AB3, AB4, AB5, AC1, AC2, AC3, AC4, AC5 |
| B | BA1, BA2, BA3, BA4, BA5, BB1, BB2, BB3, BB4, BB5, BC1, BC2, BC3, BC4, BC5 |
| C | CA1, CA2, CA3, CA4, CA5, CB1, CB2, CB3, CB4, CB5, CC1, CC2, CC3, CC4, CC5 |
| D | DA1, DA2, DA3, DA4, DA5, DB1, DB2, DB3, DB4, DB5, DC1, DC2, DC3, DC4, DC5 |
| E | EA1, EA2, EA3, EA4, EA5, EB1, EB2, EB3, EB4, EB5 |
| F | FA1, FA2, FA3, FA4, FA5 |
| H | HA1, HA2, HA3, HA4, HA5, HB1, HB2, HB3, HB4, HB5 |
| J | JA1, JA2, JA3, JA4, JA5, JB1, JB2, JB3, JB4, JB5 |
| K | KA1, KA2, KA3, KA4, KA5, KB1, KB2, KB3, KB4, KB5, KC1, KC2, KC3, KC4, KC5 |
| M | MA1, MA2, MA3, MA4, MA5, MB1, MB2, MB3, MB4, MB5 |
| P | PA1, PA2, PA3, PA4, PA5, PB1, PB2, PB3, PB4, PB5, PC1, PC2, PC3, PC4, PC5, PD1, PD2, PD3, PD4, PD5 |

## Parts by device

<!-- split: tools/split_parts.py -->
320 parts whose part number names a product. A section for each of the 81 devices, on its own sheet: [Parts by device](PAGES/Parts-by-device.md).

## EuroBlock cross-reference

| WBS part number | Description | Manufacturer part |
|---|---|---|
| EB-FP-8P-5.08 | EuroBlock Female Plug 8 Position 5.08mm Pin Spacing | 3.95300008E8 |
| EB-FP-16P-5.08 | EuroBlock Female Plug 16 Position 5.08mm Pin Spacing | 3.95300016E8 |
| EB-FP-3P-3.81 | EuroBlock Female Plug 3 Position 3.81mm Pin Spacing | 15EDGK-3.81-03P-14-00AH & MC1.5/3-ST-3.81 |
| EB-MH-3P-3.81-RA | EuroBlock Male Header 3 Position 3.81mm Pin Spacing Right Angle | 15EDGRC-3.81-03P-14-00AH & MC1.5/3-G-3.81 |
| EB-MH-3P-3.81 | EuroBlock Male Header 3 Position 3.81mm Pin Spacing | 15EDGVC-3.81-03P-14-00AH & MCV1.5/3-G-3.81 |
| EB-SC-3P-3.81-RA | EuroBlock Spring Cage 3 Position 3.81mm Pin Spacing Right Angle | 277-1418-ND |
| EB-SC-3P-3.81 | EuroBlock Spring Cage 3 Position 3.81mm Pin Spacing | 277-8666-ND |
| EB-MHPM-3P-5.08 | EuroBlock Male Header Panel Mount 3 Position 5.08mm Pin Spacing | DFK-MSTB2.5/3-ST-5.08 |
| EB-FP-9P-3.5 | EuroBlock Female Plug 9 Position 3.5mm Pin Spacing | MC1.5/9-ST-3.5 |
| EB-FP-9P-3.81 | EuroBlock Female Plug 9 Position 3.81mm Pin Spacing | MC1.5/9-ST-3.81 |
| EB-MH-9P-3.5 | EuroBlock Male Header 9 Position 3.5mm Pin Spacing | MCV1.5/9-G-3.5 |
| EB-MH-9P-3.81 | EuroBlock Male Header 9 Position 3.81mm Pin Spacing | MCV1.5/9-G-3.81 |
| EB-FP-3P-5.08 | EuroBlock Female Plug 3 Position 5.08mm Pin Spacing | MSTB2.5/3-ST-5.08 |
| EB-ST-3P-3.5 | EuroBlock Screw Terminal 3 Position 3.5mm Pin Spacing | SMKDS1/3-3.5 |
| EB-ST-9P-3.5 | EuroBlock Screw Terminal 9 Position 3.5mm Pin Spacing | SMKDS1/9-3.5 |

## Inventory count log

_From the `Inventory (Responses).xlsx` scan form (July 2015)._

| Timestamp | Location Scan | Item Scan | Quantity | Project Number / MO | person | UPLOADED |
|---|---|---|---|---|---|---|
| 2015-07-06 18:14 | AC1 | NC3FXX | 5.0 |  | apk | NO |
| 2015-07-06 18:15 | BB3 | QTP-DB25-PCB | 70.0 |  | apk | NO |
| 2015-07-06 18:24 | BB4 | POD22-PCB1 | 61.0 |  | apk | NO |

## Footprints and datasheets

PCB footprints, mechanical drawings and vendor datasheets (copied into `PARTS/Footprints/`; duplicate sub-folders kept as received).

- 1635F _Dunbar_ with Header May 2011.pdf
- **Assman RJ45 Connector** — 24 files: ASSMAN_0574_COrev04.cdr, ASSMAN_0574_COrev04.pdf, ASSMAN_PCB_and_side.dwg, ASSMAN_PCB_and_side_metric.dwg, ASSMAN_PCB_and_side_metric_ACD_0.jpg, ASSMAN_PCB_and_side_metric_ACD_1.jpg, Assman - APK drawn V-Crushed.dxf, Assman - APK drawn V2.dxf, Assman - APK drawn V3 - crushed.dxf, Assman - APK drawn V4.dxf, Assman - APK drawn V5-Crushed new holes .dxf, Assman - APK drawn.dxf
- **CON - BNC - CTP-7BR-1001-L-B** — 2 files: CTP-BR-1001-L-B.pdf, connect tech - CTP-BR-1001-L-B.dxf
- **Custom Neutrik XLR connector Bisexual footprint** — 1 files: Custom Neutrik bisexual connector footprint.dxf
- **Neutrik A - for QTP** — 8 files: Drawing+NC3FAH.dxf, Drawing+NC3FAH.pdf, Drawing+NC3MAH.dxf, Drawing+NC3MAH.pdf, Neutrik A - Combined.dxf, Neutrik A - male and female combined.dxf, QTP - Drawing+NC3FAH-0.pdf, QTP - Drawing+NC3MAH.pdf
- **Power Supplies** — 2 files: Meanwel EPS-15-spec.pdf, grn80m +-12V.pdf
- **TI** — 1 files: TI ina137.pdf
- **Transformer** — 1 files: Schott 61454 - Transformer pad footprint .dxf
- **cosel** — 3 files: Cosel - SUS1R50505.pdf, SFE_SUW.pdf, cosel_SFJ_SUS.pdf

## Full parts list

<!-- split: tools/split_parts.py -->
1907 parts from `Fixing ERP Parts - V3 - 20150828.xlsx` (the August 2015 ERP clean-up). "Old description" is the name before the clean-up. One sheet per category:

- [WBS-CUSTOM](PAGES/Parts-wbs-custom.md) — 576 parts
- [Passive](PAGES/Parts-passive.md) — 502 parts
- [Electromechanical](PAGES/Parts-electromechanical.md) — 264 parts
- [Semiconductor](PAGES/Parts-semiconductor.md) — 255 parts
- [Hardware](PAGES/Parts-hardware.md) — 136 parts
- [Other categories](PAGES/Parts-other.md) — 174 parts (Amplifier, Audio Products, Development, Finished Goods, Labour, Power, TH, Ward-Beck Metal Shop, Wire, Wiring, power)


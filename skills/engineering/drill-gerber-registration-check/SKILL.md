---
name: drill-gerber-registration-check
description: Use when a PCB order package (Gerber and Excellon drill files) must be checked before fabrication, when the drill holes appear scaled, shifted or off the pads in a viewer, or when a board house reports a drill format, missing hole or annular ring problem.
---

# Drill to Gerber Registration Check

Puts the drill file on the copper layers and checks that the holes hit the pads. An Excellon file without
decimal points is ambiguous: `X015` can be 1.5 inch, 0.0015 inch or 15 mm. The traps:

- **`LZ` in Excellon means leading zeros are *in* the file.** In Gerber, `L` in `%FSLAX...` means leading
  zeros are *left out*. The same letter means the opposite.
- **The digits are often not in the header.** `INCH,TZ` alone does not say 2.4 or 3.5. Some programs, such
  as Allegro, write no unit and no format at all.
- **A wrong format still draws holes.** They are only in the wrong place, and only a comparison with the pads
  shows it.
- **Copper and drill files can have different origins** (page corner and drill origin).
- **Non-plated holes are often in a second file,** which is easy to forget in the ZIP.

## When to use

- Last check before you send a package to the board house.
- Holes and pads do not match in a Gerber viewer.
- Files from someone else, without the CAD project.

Not for: design rules such as track spacing (run the DRC in the CAD program), solder mask or silkscreen,
trace width (`pcb-trace-current`), or panels made with step and repeat.

## Inputs

- All drill files, plated and non-plated (`.drl`, `.xln`, `.txt`, `.DRL`).
- **The top and bottom copper Gerbers (RS-274X), not the inner layers.** Inner planes have clearances and
  leave out unused pads, so they give false errors. A one-sided board has one file.
- `--min-ring MM`: the smallest ring the board house accepts. The default 0.13 mm (5 mil) is common, not
  universal; take the number from its capability page.

## Steps

1. Unpack the ZIP **that will be sent** into a new folder. Do not check the project folder, it can be newer.
2. Run the check:

   ```bash
   python3 scripts/drill_check.py --min-ring 0.13 examples/sensor-PTH.drl examples/sensor-NPTH.drl examples/sensor-F_Cu.gbr examples/sensor-B_Cu.gbr
   ```

3. Solve `format`, `offset` and `no-fit` first. All other findings depend on them.

   | Rule | Meaning and fix |
   |---|---|
   | `format` (error) | The header is wrong. Export again, best with decimal points |
   | `format` (warning) | The header is silent. Send the reading as a note, or export with a complete header |
   | `offset` | Export both with the same origin |
   | `no-fit` | Files from different boards or revisions, or one is mirrored |
   | `no-pad` (error) | A plated hole without copper on a layer: missing pad, wrong revision |
   | `breakout`, `thin-ring` | Larger pad or smaller drill |
   | `no-pad` (warning), `npth-in-pad` | Plated and non-plated are mixed up or not marked |
   | `pad-without-hole` | Look for a missing drill file |
   | `double-hole`, `overlap` | Remove the second hole; it breaks drills |
   | `no-tool` | The tool list is missing or cut off |

4. Compare the hole count per drill size with the drill report or the CAD project.
5. Correct the export settings, export everything again, and check the new ZIP. Do not edit the files by hand.

## Expected output

One line per layer with its pads, one per drill file with hole count, the format used, the share of holes on
pads and the smallest ring. Then findings with positions in mm. Exit code 1 if there is an error, 0 if not,
2 if a file cannot be read.

The ring is measured with the diameter in the file. For plated holes that is usually the finished size, and
the board house drills about 0.1 mm larger, so the real ring is about 0.05 mm smaller. Ask which size it
measures.

## Worked example

`examples/` has a made-up sensor board with a six-pin header, a screw terminal, seven vias and two mounting
holes:

```bash
$ python3 scripts/drill_check.py examples/sensor-PTH.drl examples/sensor-NPTH.drl examples/sensor-F_Cu.gbr examples/sensor-B_Cu.gbr
sensor-F_Cu.gbr: 21 pads
sensor-B_Cu.gbr: 16 pads
sensor-PTH.drl: 16 holes (16 plated), mm 3.3, trailing zeros kept, 100% on pads, smallest ring 0.100 mm
sensor-NPTH.drl: 2 holes (2 non-plated), mm 3.3, trailing zeros kept
sensor-PTH.drl [error] format: read as mm 3.3, leading zeros kept only 0% of the holes are on pads, read as mm 3.3, trailing zeros kept it is 100%; the header is wrong, set the format by hand at import or export again
sensor-PTH.drl [error] no-pad: hole 0.300 mm (T2) has no copper in sensor-B_Cu.gbr, at (24.750, 16.500)
sensor-PTH.drl [warning] thin-ring: hole 0.250 mm (T1) leaves a ring of less than 0.13 mm in sensor-F_Cu.gbr, at (20.000, 12.500) (21.000, 12.500)
sensor-PTH.drl [warning] thin-ring: hole 0.250 mm (T1) leaves a ring of less than 0.13 mm in sensor-B_Cu.gbr, at (20.000, 12.500) (21.000, 12.500)
sensor-NPTH.drl [warning] format: no plated holes to test the format with; read as mm 3.3, trailing zeros kept like the plated file
sensor-F_Cu.gbr [warning] pad-without-hole: round pad at the same place on all copper layers, but no hole; a drill file may be missing, at (33.000, 13.080)
2 errors, 6 warnings
```

How to read it:

- **The header says `LZ`, the numbers are `TZ`.** `X5000` is 5.000 mm; read by the header it is 500 mm.
  The non-plated file has the same header. It has no pads to compare with, so it is read the same way.
- **The via at (24.75, 16.5) has no pad on the bottom,** so it does not connect.
- **The two vias at (20, 12.5) and (21, 12.5):** (0.45 - 0.25) / 2 = 0.1 mm ring.
- **(33, 13.08) is pin 2 of the screw terminal.** Pin 1 has a hole and pin 2 has none, so this is a real error.

## Failure cases

- **`need at least one drill file and one copper Gerber`.** Something is missing, or a file with a drill name
  is a Gerber drawing of the drill map. The machine file starts with `M48` or has `T01` lines.
- **`is not a copper layer but Soldermask,Top`.** Mask openings are larger than pads and would hide a thin
  ring. Pass the copper file.
- **`no-fit`, but the viewer looks right.** Fewer than 60 % of the holes hit a pad. Check that both files are
  from the same export, then whether one is mirrored: compare the X order of a connector.
- **`drawn-pads` or `no-pads`.** Old or special exports draw pads with strokes or areas. The place of the
  holes is checked, the ring is not. Measure it in a viewer.
- **`pad-without-hole` for good boards.** Edge connectors, blind vias and round SMD pads or test points on both
  sides look the same. Check one position, then ignore the group.
- **A wrong `offset` on a regular grid.** If all holes are on one raster, several offsets fit. Confirm it with
  a hole that is not on the raster.
- **`not-read`.** The file has arcs, pattern repeats or step and repeat. These holes are missing in the check;
  look at them in a viewer.

## Verify

```bash
$ python3 scripts/drill_check.py --self-test
self-test ok
```

The positions were compared with the parser of `gerbonara` 1.6 on 115 files from its test data, exported by
KiCad, EAGLE, Allegro, OrCAD, P-CAD, PADS, DipTrace, EasyEDA and pcb-rnd: 109 are equal. Of the
others, `gerbonara` cannot read three, two differ only in ends of tracks that are not pads, and one is the
MinnowMax drill file without a header. For that one this script finds 3.5 inch from the pads, and the
`nc_param.txt` of the board says the same.

After a new export the check must report `0 errors` and `100% on pads`. Then open the ZIP in a viewer
(`gerbv`, or the one of the board house) and look at one connector and one mounting hole.

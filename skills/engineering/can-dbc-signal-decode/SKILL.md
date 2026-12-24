---
name: can-dbc-signal-decode
description: Use when CAN bus frames (candump logs) must be decoded into physical values with a DBC file, when decoded values look wrong or jump, or when a DBC written by hand needs a check of start bits, byte order and ids.
---

# CAN DBC Signal Decode

Decodes `candump` logs with a DBC file and checks the DBC layout. A wrong layout rarely fails. It gives a
plausible wrong number. The traps:

- **For `@0` (Motorola) the start bit is the most significant bit; for `@1` (Intel) it is the least.**
  A Motorola byte in byte 4 starts at bit 39, not at 32. Many datasheets give the lowest bit.
- **Motorola signals run down to bit 0, then go on at bit 7 of the *next* byte.** `7|16@0` is bytes 0
  and 1. Adding the length to the start bit gives nonsense.
- **29-bit ids have bit 31 set in the DBC.** `0x0CF004FE` is written `2364540158`, not `217056510`.
  Without the flag no frame ever matches.
- **J1939 ids contain priority and source address.** The DBC has one id, the bus has another for the same
  message. Match by PGN (`--j1939`).
- **All ones in J1939 is "not available", not a value.** Read as a number, a stopped engine shows
  8191.875 rpm, and every maximum and average is wrong.
- **Multiplexed signals share bytes.** `m1` is valid only in frames where the `M` signal is 1.

## When to use

- "What do these CAN frames say?" with a DBC at hand.
- A decoded signal jumps, has the wrong sign, or is constant.
- Review of a DBC made from a datasheet or a spreadsheet.

Not for: finding unknown signals without a DBC, multi-frame transport (ISO-TP, UDS, J1939 TP; put the
payload together first), or binary logs (`.blf`, `.asc`, `.mf4`; convert them to candump format).

## Inputs

- The DBC file, UTF-8 or Windows-1252.
- A log from `candump -L` or plain `candump` output, CAN or CAN FD. Without a log only the DBC is
  checked.
- `--j1939` for trucks, tractors, generators and boats (also NMEA 2000 single frames). It is on by itself
  if the DBC has the attribute `ProtocolType "J1939"`.
- `--message NAME` (repeatable), `--csv` for one row per value, `--json` for the summary.

## Steps

1. Record with timestamps: `candump -L can0 > drive.log`.
2. Check the DBC alone first, and fix each `error`:

   ```bash
   python3 scripts/can_decode.py pack.dbc
   ```

   | Rule | Fix |
   |---|---|
   | `no-extended-flag` | Write the id with bit 31, the number is in the message |
   | `outside-message`, `overlap` with `@0` | The start bit is probably the lowest bit. For a signal inside one byte add `length - 1`; for a longer one take the top bit of its first byte |
   | `overlap` with `@1` only | Compare start and length with the datasheet; one of the two signals is wrong |
   | `no-multiplexor` | Mark the selector signal with `M` |
   | `range` | Factor, offset, sign or length does not fit the declared limits |
   | `bad-signal`, `bad-float`, `duplicate-id` | Correct the line |

3. Decode the log and look for `outside the declared range`, `never valid`, `too short`, and ids that are
   `not in the DBC`.
4. Compare one signal with a value you know from elsewhere: a multimeter, the dashboard, the outside
   temperature. A check against the declared range alone does not find a wrong start bit.
5. Export for a plot or analysis. Invalid values are empty cells there, so they do not enter an average:

   ```bash
   python3 scripts/can_decode.py --j1939 --message EEC1 --csv pack.dbc drive.log > eec1.csv
   ```

## Expected output

One block per bus and id with frame count, cycle time, and minimum, maximum and last value per signal.
Then unknown ids, unread lines and DBC findings as `FILE:LINE [severity] rule: message`. Exit code 1 if
the DBC has an error, 0 if not, 2 if a file cannot be read.

## Worked example

`examples/drive.log` is one second from a made-up electric vehicle with a range extender, and
`examples/pack.dbc` was typed from its datasheet:

```bash
$ python3 scripts/can_decode.py --j1939 examples/pack.dbc examples/drive.log
can0 0CF00400 EEC1: 10 frames, every 100 ms
    EngineSpeed: 800 .. 1200 rpm (last 1200, 2 not available or error)
    ActualTorque: 22 .. 29 % (last 29, 2 not available or error)
can0 320 PackStatus: 10 frames, every 100 ms
    PackVoltage: 396.6 .. 398.4 V (last 396.6)
    PackCurrent: -42 .. 15 A (last 15)
    PackTemp: 8 degC (last 8)
    State: 1 (last 1 = Drive)
can0 321 CellVoltages: 10 frames, every 100 ms
    Page: 0 .. 1 (last 1)
    Cell1: 3.644 .. 3.652 V (last 3.644)
    Cell2: 3.641 .. 3.649 V (last 3.641)
    Cell3: 3.646 .. 3.654 V (last 3.646)
    Cell4: 3.32 .. 3.392 V (last 3.32)
not in the DBC: 18FF0400 x5, 18FEF100 x2
examples/pack.dbc:17 [warning] overlap: PackStatus.State shares 4 bits with PackTemp, check the start bits: @0 counts from the most significant bit
examples/pack.dbc:26 [error] no-extended-flag: ChargerStatus: id 419365888 is over 11 bits, but bit 31 is not set, so no frame matches; write 2566849536
4 messages in the DBC, 37 frames read, 1 errors, 1 warnings
```

How to read it:

- **`PackTemp: 8 degC` is wrong,** although it is in range. The overlap with `State` gives it away: the
  signal starts at 32, the lowest bit of byte 4. The byte is `0x16`, so the pack has 22 degC.
- **`18FF0400` is the charger.** It is in the DBC, but without the extended flag.
- **`EngineSpeed` has 2 frames with `FFFF`,** sent before the engine controller had a value. They are not
  part of the maximum.
- `Cell4` is 0.3 V below the others, a real finding.

With both lines corrected:

```bash
$ sed 's/32|8@0-/39|8@0-/; s/BO_ 419365888/BO_ 2566849536/' examples/pack.dbc > /tmp/pack-fixed.dbc
$ python3 scripts/can_decode.py --j1939 --message PackStatus --message ChargerStatus /tmp/pack-fixed.dbc examples/drive.log
can0 320 PackStatus: 10 frames, every 100 ms
    PackVoltage: 396.6 .. 398.4 V (last 396.6)
    PackCurrent: -42 .. 15 A (last 15)
    PackTemp: 22 degC (last 22)
    State: 1 (last 1 = Drive)
can0 18FF0400 ChargerStatus: 5 frames, every 200 ms
    ChargerVoltage: 399 V (last 399)
not in the DBC: 18FEF100 x2
4 messages in the DBC, 37 frames read, 0 errors, 0 warnings
```

## Failure cases

- **`0 frames read` and `not read: N lines`.** The log has another format. Convert it with
  `python3 -m can.logconvert in.blf out.log` (package `python-can`), or bring the lines to
  `(time) can0 1F0#804A0F`.
- **Everything is `not in the DBC`.** Wrong bus or wrong DBC, or a J1939 bus without `--j1939`.
- **Two J1939 messages in the DBC have the same PGN.** Only the exact id tells them apart; without an exact
  match the last one in the file is used. Check with `--message`.
- **`too short for all signals`.** The sender uses fewer bytes than the DBC says. The signals that fit are
  decoded, the others are left out. Look for an older version of the DBC.
- **A counter or a checksum "jumps".** That is normal. Look at the physical signals.
- **Overlap warnings in a DBC that works.** Some vendors describe the same bits twice on purpose, for
  example a byte and its flags. Leave them.
- **Names are cut at 32 characters.** Editors keep the long name in the attribute
  `SystemSignalLongSymbol`; this tool shows the short one.

## Verify

```bash
$ python3 scripts/can_decode.py --self-test
self-test ok
```

The self-test uses the printed example of the `cantools` README and the J1939 definition of engine speed.
The decoder was also compared with `cantools` 46 on random frames for 194 public DBC files (opendbc and the
cantools test files): 347,925 values are equal. The 252 differences are all signal names, not values: long names,
and one malformed file. After a fix the DBC check must report `0 errors`, and the signal from step 4 must agree
with the independent reading.

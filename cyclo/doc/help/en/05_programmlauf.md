# Program run

[← Contents](README.md)

![Program run](bilder/programmlauf.png)

1. **Select program…** in the function bar (or in Files *Select (Program run)*, or in Programming
   *Select in program run*). The program is translated; if there are errors, starting is blocked
   and the message names the block.
2. Check the datum (positions at the top: `⌖ 0 (G54)`) and the tools in the tool table.
3. **NC start** in the manufacturer bar.

During the run the **execution cursor** marks the dialog block currently being processed – even
inside cycles it stays on the calling block. The simulation shows the path travelled in green.

| Function | Effect |
|---|---|
| Single block | every block individually with NC start |
| Stop at M1 | the optional program stop `M1` stops (off: it is ignored) |
| Skip / | blocks with `/` (e.g. `5 /L X+20`) are skipped; takes effect at the next start |
| GOTO block number | put the cursor on a block (e.g. for block scan) |
| Block scan | start the program from the block under the cursor (see below) |
| Open in editor | open the same program in Programming, cursor on the same block; back with *Select in program run* |
| NC stop | once: hold (continue with NC start), twice: abort |
| Internal stop | abort the program |
| Override controls | feed rate, rapid traverse, spindle speed during the run |

## Block scan

Tap the start block in the **Structure** (or select it with GOTO or the cursor), then
**Block scan**. The user interface determines from the program what applies up to that point –
tool, datum, unit of measure, spindle, coolant – and the point at which the program is at that
block. It shows the approach path and, after confirmation, moves it via MDI:

1. Retract (`G53 G0 Z0`, adjustable with `[CYCLO] BLOCKSCAN_RETRACT`)
2. Load the tool (`T… M6 G43`), switch on datum, spindle and coolant
3. In the plane at rapid traverse to X/Y (and rotary axes), then **at feed rate** to Z
   (`[CYCLO] BLOCKSCAN_FEED`, default 1000 mm/min)

After that the program runs from the selected block. Turn the override controls down beforehand
and watch the approach move. It is safest to start at a `TOOL CALL`, a cycle or a structure block
(`* - …`). Blocks inside subprograms (`LBL`) cannot be selected.

As in Programming, the view of the program can be switched to **G-code**.

Tool change: with manual change (`hal_manualtoolchange`) LinuxCNC asks for the tool. Before
`TOOL CALL`, move up in machine coordinates with `L Z-10 R0 FMAX M91`.

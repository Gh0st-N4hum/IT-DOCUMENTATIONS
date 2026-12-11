# DDR5 Mixed RAM Speeds: No Boot After Install, Runs at 4800 MHz

A short write-up of a boot problem after adding a second DDR5 module, and why the two mismatched sticks ended up running at the slower speed.

## Summary

| | |
|---|---|
| **Problem** | PC would not boot after installing an additional DDR5 RAM stick |
| **Symptom** | Black screen, then the message `CPU or Memory Changed! Please enter setup to configure your system.` |
| **Fix** | Reseated both RAM sticks and waited for the BIOS to finish memory training |
| **Result** | System booted normally. Both sticks run at 4800 MHz |

## Hardware

- RAM stick 1: DDR5, rated 5600 MHz
- RAM stick 2: DDR5, rated 4800 MHz
- CPU: _(fill in)_
- Motherboard: _(fill in)_

## What Happened

1. Installed the second DDR5 stick alongside the existing one.
2. On power-up the PC did not boot. The screen stayed black and showed:
   `CPU or Memory Changed! Please enter setup to configure your system.`
3. Reseated both RAM sticks (removed and firmly re-inserted each one).
4. After that the system booted into the OS.
5. Checked the memory speed afterwards and found both sticks running at **4800 MHz**, even though one is rated for 5600 MHz.

## Why the "CPU or Memory Changed!" Message Appeared

This is normal behavior after a hardware change. The BIOS detected that the memory configuration was different from the last boot and had to re-run **memory training**. DDR5 training can take anywhere from several seconds to a couple of minutes, and the screen can stay black the whole time. Reseating the sticks forced a clean retrain, which likely explains why it "just started working."

## Why Both Sticks Run at 4800 MHz

- The CPU has a single memory controller, so all installed modules on it share one clock speed. One stick cannot run at 5600 MHz while the other runs at 4800 MHz.
- The system therefore drops to the speed that **both** modules can run reliably. The slowest stick sets the limit.
- Two different kits usually have different XMP/EXPO profiles, and possibly different memory chips and timings. With mismatched modules, the board falls back to a safe default, which is 4800 MHz, the standard JEDEC speed for DDR5.

## Notes and Recommendations

- Mixing DDR5 kits generally works but is not guaranteed to be stable, especially with all four slots populated.
- If random crashes or blue screens appear, run **MemTest86** for several passes.
- With two sticks, use the slots recommended in the motherboard manual (commonly A2 and B2).
- To get 5600 MHz, replace the 4800 MHz stick with a matching 5600 MHz module, ideally from the same kit.
- Avoid forcing 5600 MHz in BIOS on the mixed pair unless you are ready to test for stability.

## Takeaways

- A black screen after a RAM change may just be memory training. Give it a couple of minutes before assuming failure.
- Reseating the modules is a cheap first fix.
- In a mixed-speed setup, the slowest module determines the speed for all modules.

# Epson L3210: Scanner Not Working (Error E425-B301)

**Date:** 2026-11-23
**Device:** Epson L3210 Series (USB connection)
**Environment:** Windows PC, Epson Scan 2

## Summary

The scanner stopped working after the printer's internals were opened. Printing was unaffected, but scanning failed in Epson Scan 2 with error `E425-B301`. The cause was a loosely seated internal scanner cable. Reseating the cables restored scanning.

## Symptoms

- Ink, power, and paper LEDs blinking together.
- Printing from the PC worked normally (nozzle check clean).
- Epson Scan 2 showed: "Epson Scan 2 error has occurred and Epson Scan 2 will close. Check the scanner status and try again. (E425-B301)".
- Epson Printer Connection Checker showed Epson Scan 2 installed, with the L3210 selected over USB.
- The scan bar lit up on power-on but did not move.

## Diagnosis

| Check                                                | Result                       |
| ---------------------------------------------------- | ---------------------------- |
| Nozzle check pattern                                 | Clean, print head fine       |
| Waste ink pad                                        | Recently replaced, ruled out |
| Epson Scan 2 installed and printer detected over USB | Yes                          |
| Scan bar movement on startup                         | Lit but did not move         |

Since the software detected the scanner but the hardware did not respond, the fault was mechanical or a connection issue, not a driver problem. `E425-B301` indicates the scanner unit is not communicating with the main board.

## Fix

1. Powered off and unplugged the printer.
2. Opened the scanner unit and inspected the internal ribbon cables and connectors.
3. Reseated the scanner ribbon and motor cables.
4. Closed the scanner unit fully, plugged in, and powered on.
5. Confirmed the scan bar moved on startup and scanning worked in Epson Scan 2.

## Root Cause

Opening the printer's internals loosened or partially unseated the flat ribbon cable between the scanner unit and the main board. The scan bar lost its motor/signal connection, so Epson Scan 2 could not initialize the scanner.

## Notes and Prevention

- After opening an inkjet's internals, always check that ribbon cables are fully seated before closing.
- If all three LEDs blink and printing stops, check the waste ink pad counter first (this unit had heavy use, about 57,500 pages since 2025-12-31).
- If `E425-B301` returns, check the scan bar's movement first. If it does not move, the problem is hardware, not software.

## Quick Troubleshooting Checklist

- [X] Power-cycle the printer (unplug for 1 minute).
- [X] Check that the scan bar moves at startup.
- [X] Slide the carriage by hand (power off) to check for obstruction.
- [X] Reseat scanner ribbon and motor cables.
- [X] Try a different USB port or cable, connected directly to the PC.
- [X] Reinstall Epson Scan 2 and confirm the WIA service is running.

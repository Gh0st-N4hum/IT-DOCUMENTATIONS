# Epson L5290 Printing With Lines (Operating Room)

**Date:** 2026-12-23
**Category:** Printer
**Status:** Resolved

---

## Problem Summary

The Epson L5290 in the Operating Room was printing with lines. The end user had already run nozzle cleaning twice, but the lines still appeared on the test print.

---

## Symptoms

* Lines on printed output
* Lines still present on the test print after two nozzle cleanings

**Error Message (if applicable):**

`None reported`

---

## Investigation

### Step 1: Nozzle cleaning (done by the end user)

The end user ran nozzle cleaning two times and did a test print.

**Result:** The lines were still there.

### Step 2: Power Cleaning (done by IT)

Ran Power Cleaning on the printer.

**Result:** The issue was fixed after the Power Cleaning finished.

---

## Root Cause

> **Root cause:** Not confirmed
> **Most likely cause:** Clogged print head nozzles (dried ink or air) that normal cleaning could not clear.

---

## Resolution

1. Ran Power Cleaning on the Epson L5290.
2. Waited for the process to finish.

---

## Verification

* Print output after Power Cleaning: **PASS**

**Final Status:** Resolved

---

## Lessons Learned

Power Cleaning pushes much more ink through the print head than a normal cleaning, so it can clear blockages that normal cleaning leaves behind. It is the next step, not the first one.

### Recommended procedure for next time

Based on Epson's general guidance for its ink tank printers. Check the L5290 User's Guide for exact menu names.

1. Print a nozzle check to confirm there are gaps.
2. Run a normal head cleaning, then check again. Stop after about three tries.
3. Before Power Cleaning, make sure every ink tank is at least one third full. Running it on low ink can damage the printer.
4. Run Power Cleaning, then print a nozzle check.
5. If gaps remain, turn the printer off and wait at least 12 hours before checking and cleaning again.
6. If it still fails, contact an Epson service center.

**Caution:** Power Cleaning uses a lot of ink and fills the waste ink pad or maintenance box faster. Do not run it repeatedly.

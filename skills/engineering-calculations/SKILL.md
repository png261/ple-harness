---
name: engineering-calculations
description: Reliable engineering calculation workflow - reproducible scripts, unit discipline, verification against published examples, option screening and cost optimization. Use for any load, capacity, sizing, cost or analysis computation.
---
# Engineering calculations

- **Scripts, not hand math.** Put parameters in one Python dict or JSON (with source citations), and do the calculations in work/calc_*.py that write all outputs. Re-run after every change, so the deliverables never drift from the calculations.
- **Units:** pick one system per quantity (for example kips, ft, plf, psf, in) and convert at input. Assert dimensional sanity (orders of magnitude, sign) before writing results.
- **Verify the method first.** If a criteria document publishes a worked or verification example, implement it and match it within its tolerance before running the project case. Report the comparison in the calculation package.
- **Cases:** enumerate every load case, direction, scenario or combination the criteria require. A missing case is a common silent failure. Report the governing case for each element.
- **Numerical models:** do a refinement / convergence study when the brief or criteria ask (or when results are mesh-sensitive), and report the levels and the converged values.
- **Capacity checks:** demand ≤ capacity with the factors of the stated method (ASD vs LRFD, as specified). Do not mix them. Tabulate utilization ratios.
- **Optimization:** once every requirement passes, screen the catalogue options (sections, gauges, patterns, connectors, equipment) and choose the cheapest that passes, element by element or zone by zone where the documents allow. Recompute the cost from the stated unit rates and keep it consistent everywhere.
- **Consistency:** each quantity appears with the same value in every deliverable (schedule, drawing, calculations, narrative). Generate them all from the same script outputs.

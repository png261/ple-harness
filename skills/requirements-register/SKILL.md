---
name: requirements-register
description: Build a complete, verifiable register of requirements, constraints or references - one row per applied requirement with document, clause, value, units and governed items. Use whenever a deliverable asks for a register, a references list, citations or traceability.
---
# Requirements / constraint register

Registers are often scored on recall (every governing requirement present) and precision (every row correct). Missing rows usually cost more than extra correct rows.

## Build it as you work
- Keep work/requirements_log.md from the start. Each time you apply a criterion, factor, coefficient, limit, procedure step, catalogue capacity, cost rate or acceptance limit, add a row: document (exact file name or document number), clause / section / table / figure id **exactly as written in the document**, the requirement in a few words, value(s), units, and the items it governs.
- Cover every category: design criteria and their load cases or combinations, code provisions the criteria invoke, owner or basis-of-design requirements, project protocols or procedures, vendor or catalogue capacity tables, survey or as-built data sources, submittal or format requirements, acceptance limits, cost data, and safety regulations.

## Verify every row
- grep the extracted text of the cited document for the clause id and the value. If it is not there, fix the row or drop it.
- Never cite a superseded revision, an archive copy or another project's document.
- Use the units and numbers the document states. Do not round in a way that contradicts the clause.
- Respect any format limits the brief sets (columns, max clauses or numbers per row, max rows). Split rows rather than overload them.

## Before you submit
- Cross-check: every check or design decision in your calculations has at least one register row; every hard or safety requirement you applied is present.
- Re-open the file and confirm the sheet and column names match the brief exactly.

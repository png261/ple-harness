---
name: deliverable-qa
description: Produce and check deliverable files - XLSX, DXF, PDF, DOCX, Markdown, JSON, ZIP - so they exactly match the requested names, structure and formats and parse cleanly. Use when writing any deliverable and before finishing.
---
# Deliverable production and QA

## Writing
- **XLSX** (openpyxl): use the exact sheet names and header text the brief or template gives, one header row, numbers as numbers (not strings), no merged cells in data tables. Start from the provided template when there is one.
- **DXF** (ezdxf): create the exact layer names required, draw in the stated units and coordinate system, use TEXT/MTEXT for labels, values and units, and include the title or revision block contents asked for. Set `$INSUNITS`.
- **PDF** (reportlab): a real paginated document with the required section headings, input tables, method, results, governing checks and references. Not a screenshot.
- **Markdown / JSON:** follow the template keys exactly. For JSON, validate with `json.load` and check the types.
- **ZIP:** use exactly the requested file names at the archive root (no enclosing folder) unless told otherwise: `cd outdir && zip -j ../submission.zip f1 f2 …`. Then `unzip -l` to check it.

## Checking (every time you change something)
1. Re-open every file with the same library a grader would use, and print its structure: sheet names, headers, row counts, layers, entity counts, page count, JSON keys.
2. Compare it against the brief's checklist (write_todos). Look for missing items, wrong names and empty cells.
3. Check that numbers in different files agree.
4. Make sure the final deliverable sits at the exact required path. An early complete version beats a late perfect one: overwrite it in place as you improve it.

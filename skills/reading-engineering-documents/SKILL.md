---
name: reading-engineering-documents
description: How to extract text, tables and geometry from PDF, XLSX, DOCX, DXF, IFC, PLY/point-cloud, CSV and JSON project files with Python in an offline container. Use before reading any non-text project document.
---
# Reading engineering documents

First check which libraries exist: `python3 -c "import pdfplumber, fitz, openpyxl, ezdxf, docx"` (try each; fall back as below).

## PDF
- Text per page: `pdfplumber.open(p).pages[i].extract_text()` or PyMuPDF `fitz.open(p)[i].get_text()` (faster for big codes/standards). CLI fallback: `pdftotext -layout file.pdf -`.
- Dump every PDF once to `work/text/<name>.txt` with page markers (`=== page N ===`) and then use grep on the text files instead of re-parsing.
- Tables: `page.extract_tables()`; check the numbers against the page text, since merged cells shift columns.
- Find clauses: grep for the clause number and the key phrase; record the page number.

## Spreadsheets (XLSX)
- `openpyxl.load_workbook(p, data_only=True)` for cached values, `data_only=False` to see formulas. List `wb.sheetnames`, print header rows, watch merged cells and units rows.

## Word (DOCX)
- `python-docx` if present; otherwise `unzip -p file.docx word/document.xml` and strip tags. Tables are in `<w:tbl>`.

## DXF drawings
- `doc = ezdxf.readfile(p); msp = doc.modelspace()`; check `doc.header['$INSUNITS']` (units) before trusting coordinates.
- Inventory: count entities per layer and type; read TEXT/MTEXT (`e.dxf.text`, `e.plain_text()`), LINE/LWPOLYLINE points, INSERT blocks plus their attributes, DIMENSION measurements.
- Grid lines and labels give the building coordinate system; title-block text gives the revision.

## IFC models
- `ifcopenshell` if present; otherwise IFC is STEP text: grep for entity types (IFCWALL, IFCSLAB, IFCCOLUMN, IFCCARTESIANPOINT, IFCPROPERTYSINGLEVALUE) and follow #ids.

## Point clouds (PLY) and survey CSV
- Read the PLY header (ascii or binary_little_endian, vertex count, properties), then use numpy (`np.fromfile` with the right dtype and offset). Summarize with bounding boxes, histograms per axis and plane fits. Survey control CSVs give the transforms.

## Always
- Record, for each fact you use: file, page / sheet / layer, and the exact value. You will need it for citations.

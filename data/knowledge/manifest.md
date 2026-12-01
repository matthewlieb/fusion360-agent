# Knowledge corpus — manifest

Every source in `data/knowledge/` is **non-confidential**. No proprietary, export-controlled, or under-NDA material lives here. This manifest is the provenance record.

| File | Source | Type | Provenance | Use in demo |
| --- | --- | --- | --- | --- |
| `01_energy_amplifier_overview.md` | Compiled from public Rubbia / Energy Amplifier writing (CERN, 1990s) | summary | public-domain summary, no verbatim copy | knowledge layer narrative; cited when explaining the system context |
| `02_srf_cavity_primer.md` | Compiled from public SRF lab explainer material (Fermilab, JLab, SLAC overview pages) | summary | public-domain summary, no verbatim copy | source for cavity-skill reference parameters (cell/iris ratio family, target frequency relations) |
| `03_nrc_part_70_30_summary.md` | Compiled from the NRC's public Part 70 / Part 30 materials-license pages | summary | public, paraphrased | RFP/procurement compliance context |
| `05_asme_y14_5_gdt_primer.md` | Compiled summary of ASME Y14.5 (Geometric Dimensioning and Tolerancing) — symbols, datum reference frames, material condition modifiers, feature-control frames | summary | public-domain summary, no verbatim copy of the copyrighted standard | grounds GD&T notation in RFPs and manufacturing drawings |

## Adding a new source

1. Add the markdown file under `data/knowledge/` (`.md` only — no PDFs in git; if a PDF is needed, drop it locally and `.gitignore` it).
2. Append a row above with provenance and the non-confidential confirmation.
3. Re-run `make ingest`.

## Hard rules

- If a source's confidentiality status is unclear, **do not add it**.
- Never paste verbatim from copyrighted material; summarise and cite.
- Anything labelled "internal," "proprietary," "ITAR," "export-controlled," "draft," or "NDA" never enters this directory.

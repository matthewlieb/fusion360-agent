---
name: manufacturing-drawing
description: Generate a real Fusion 360 engineering drawing (4 views — front, top, right, iso — plus bounding-box dimensions and a title block, exported as PDF) for the active body. Use this skill whenever the user asks for a "drawing," "manufacturing drawing," "engineering drawing," "shop drawing," "drawing for procurement," or any phrase that implies a dimensioned 2D drawing of a 3D body. NEVER hand-draft drawing layouts in Python; always invoke the bundled deterministic script. Output is labeled as an AI-generated draft requiring engineer review and references ASME Y14.5 for any GD&T notation pulled in from the RAG corpus.
---

# manufacturing-drawing skill

Generate a **real Fusion 360 engineering drawing** for the body currently in the active design. The drawing is a native Fusion drawing document — not a rendered screenshot — so the views project actual geometry and the dimensions are native CAD dimensions.

## When to use

Invoke this skill whenever the user requests a drawing of the design. Examples:

- "Generate a manufacturing drawing of the plate."
- "Make a shop drawing for procurement."
- "Draft an engineering drawing of the cavity."
- "Drawing with dimensions, please."

Also invoke this skill automatically when drafting an RFP/RFI and a Fusion body is in scope — a procurement RFI without a drawing reference is incomplete.

## How to use

1. **Confirm a body exists.** Before running, the active design must contain at least one B-Rep body. If `root.bRepBodies.count == 0`, tell the user "no body to draw" instead of invoking the script.

2. **Optionally fetch GD&T grounding from RAG.** If the user asks for specific tolerances or callouts, call `rag_search` with a query like *"ASME Y14.5 datum reference frame feature control frame position tolerance"* and pass any retrieved callouts as the script's `gdt_annotations` argument. Never invent GD&T notation; either pull it from the corpus or omit it.

3. **Run the bundled script via `fusion_execute`.** Pattern:

   ```python
   import sys
   sys.path.insert(0, "<REPO_ROOT>/.claude/skills/manufacturing-drawing/scripts")  # <REPO_ROOT> = absolute repo path from the system prompt
   from build_drawing import build_manufacturing_drawing

   pdf_path = build_manufacturing_drawing(
       body_name=None,                # use first body in the active design
       title="SRF Cavity — 3-cell, 1.3 GHz",
       drawing_number="DEMO-001",
       gdt_annotations=[              # optional, ASME Y14.5 strings from RAG
           # e.g., "PERPENDICULARITY ⊥ 0.05 A on mounting face"
       ],
   )
   print(pdf_path)
   ```

   The script saves the PDF to `<repo>/data/drawings/<timestamp>.pdf` and prints the absolute path. Capture that path from the tool result.

4. **Pass the PDF path to `draft_rfp_section`** as `drawing_pdf_path` if you're drafting an RFP. The RFP markdown will embed a download link with a thumbnail.

5. **Always label the output** in your reply: *"Generated a draft engineering drawing — not for fabrication without engineer review. Dimensions are inferred from CAD geometry; tolerances and GD&T callouts require qualified engineering sign-off."*

## Hard rules

- **Never** hand-write drawing layout or projection code in Python. Always invoke the bundled script.
- The drawing is a **draft**; the safety label is required on every drawing this skill produces.
- All GD&T notation in the drawing must be drawn from the RAG corpus (ASME Y14.5 primer) or supplied by the user — never invented.
- If the Fusion Drawing API rejects a view or dimension request, capture the error in the response — do not silently swap to a screenshot composite.

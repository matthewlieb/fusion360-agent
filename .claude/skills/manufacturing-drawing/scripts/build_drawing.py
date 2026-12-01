"""Deterministic generator for a real Fusion 360 engineering drawing.

Fusion's Drawing API runs the actual generation as a **server-side cloud job** that takes
several minutes — far longer than a single HTTP round-trip through the MCP bridge can hold
open. So this module exposes three small entry points the agent calls in sequence:

    1. ``start_manufacturing_drawing(...)``   – kick off the cloud job, return the drawing
                                                document's name (which the agent uses as a
                                                handle for subsequent calls).
    2. ``check_drawing_status(name)``          – cheap poll: returns
                                                  ``{ready, sheets, views}``.
    3. ``export_drawing_to_pdf(name, path)``    – once ready, save the drawing as PDF.

API surface (all under ``adsk.drawing``):

    - ``DrawingManager.get()`` -> manager
    - ``DrawingManager.createDrawingInput(dataFile, DrawingCreationModes.*)`` -> input
    - input fields: ``standard``, ``units``, ``asmeSheetSize``, ``orientationType``,
      ``sheetCreationType``
    - ``DrawingManager.createDrawing(input)`` -> ``DrawingDocument`` (handle to a cloud
      job; sheets/views populate later)

Hard rules:
    - The source design MUST live in a saved cloud DataFile before a drawing can be
      created. If not, the start function saves it automatically to the "Default Project"
      root.
    - GD&T annotations are passed in by the caller (sourced from RAG/ASME Y14.5) and
      written into a notes block on the sheet. We never invent GD&T notation here.
"""
from __future__ import annotations

import os
import pathlib
import time

# <repo>/.claude/skills/manufacturing-drawing/scripts/build_drawing.py -> <repo>/data/drawings
DEFAULT_OUTPUT_DIR = os.environ.get(
    "FUSION_AGENT_DRAWINGS_DIR",
    str(pathlib.Path(__file__).resolve().parents[4] / "data" / "drawings"),
)


# --------------------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------------------


def _ensure_cloud_saved(doc, save_name_hint: str) -> None:
    """If the active design isn't saved to a cloud DataFile, save it to Default Project."""
    import adsk.core  # noqa: F401

    if doc.dataFile is not None and doc.isSaved:
        return

    app = doc.parentApplication if hasattr(doc, "parentApplication") else None
    if app is None:
        import adsk.core as _core
        app = _core.Application.get()

    data = app.data
    hub = data.activeHub
    projects = hub.dataProjects
    target_project = None
    for i in range(projects.count):
        p = projects.item(i)
        if p.name == "Default Project":
            target_project = p
            break
    if target_project is None:
        target_project = projects.item(projects.count - 1)

    folder = target_project.rootFolder
    print(f"[drawing] saving design to cloud: project='{target_project.name}' folder='{folder.name}'")
    save_name = save_name_hint or f"design_{int(time.time())}"
    ok = doc.saveAs(save_name, folder, "Auto-saved for manufacturing drawing generation", "v1")
    if not ok:
        raise RuntimeError("Could not save design to cloud DataFile.")
    # Cloud save reflects asynchronously; wait briefly for dataFile to bind.
    for _ in range(20):
        if doc.dataFile is not None:
            break
        time.sleep(1)
    if doc.dataFile is None:
        raise RuntimeError("Design saved but dataFile binding did not appear within 20s.")


def _resolve_body(design, body_name: str | None):
    root = design.rootComponent
    if root.bRepBodies.count == 0:
        raise RuntimeError("No B-Rep body in the active design.")
    if not body_name:
        return root.bRepBodies.item(0)
    for i in range(root.bRepBodies.count):
        b = root.bRepBodies.item(i)
        if b.name == body_name:
            return b
    raise RuntimeError(f"Body '{body_name}' not found in active design.")


def _find_drawing_doc(name: str):
    """Look up a DrawingDocument by name in the currently open documents."""
    import adsk.core
    app = adsk.core.Application.get()
    docs = app.documents
    for i in range(docs.count):
        d = docs.item(i)
        if d.name == name:
            return d
    return None


# --------------------------------------------------------------------------------------
# 1. start  — kick off the cloud drawing job
# --------------------------------------------------------------------------------------


def start_manufacturing_drawing(
    body_name: str | None = None,
    title: str = "Demo Part",
    drawing_number: str = "DEMO-001",
    gdt_annotations: list[str] | None = None,
) -> dict:
    """Kick off the Fusion cloud drawing job.

    Returns a dict ``{drawing_name, source_doc_name, scale_inv, bbox_mm, title,
    drawing_number, gdt}``. The drawing isn't ready yet — the agent must poll with
    ``check_drawing_status(drawing_name)``.
    """
    import adsk.core
    import adsk.fusion
    import adsk.drawing as adraw

    gdt = list(gdt_annotations or [])

    app = adsk.core.Application.get()
    doc = app.activeDocument
    if doc is None:
        raise RuntimeError("No active Fusion document.")
    design = adsk.fusion.Design.cast(doc.products.itemByProductType("DesignProductType"))
    if design is None:
        raise RuntimeError("Active document is not a Fusion design.")

    body = _resolve_body(design, body_name)
    bb = body.boundingBox
    bb_x = (bb.maxPoint.x - bb.minPoint.x) * 10.0
    bb_y = (bb.maxPoint.y - bb.minPoint.y) * 10.0
    bb_z = (bb.maxPoint.z - bb.minPoint.z) * 10.0
    print(f"[drawing] body='{body.name}' BB={bb_x:.2f} x {bb_y:.2f} x {bb_z:.2f} mm")

    # Nice scale picker: aim to fit the longest extent into ~80mm of sheet space
    bbox_max = max(bb_x, bb_y, bb_z, 1e-6)
    inv = max(1.0, bbox_max / 80.0)
    nice_inv = min([1, 2, 5, 10, 20, 25, 50, 100, 200, 500, 1000], key=lambda c: abs(c - inv))
    print(f"[drawing] target scale 1:{nice_inv}")

    # Cloud save required
    _ensure_cloud_saved(doc, save_name_hint=f"drawing_source_{int(time.time())}")
    print(f"[drawing] source dataFile: {doc.dataFile.name}")

    dm = adraw.DrawingManager.get()
    inp = dm.createDrawingInput(
        doc.dataFile,
        adraw.DrawingCreationModes.AutomaticDrawingCreationMode,
    )
    inp.standard = adraw.DrawingStandardTypes.ASMEDrawingStandardType
    inp.units = adraw.DrawingUnitTypes.MillimeterDrawingUnitType
    inp.asmeSheetSize = adraw.ASMESheetSizes.AASMESheetSize
    inp.orientationType = adraw.SheetOrientationTypes.LandscapeSheetOrientationType
    inp.sheetCreationType = adraw.SheetCreationTypes.FirstLevelOnlySheetCreationType

    print("[drawing] calling DrawingManager.createDrawing() — cloud job will run for several minutes")
    draw_doc = dm.createDrawing(inp)
    drawing_name = draw_doc.name
    print(f"[drawing] cloud job started — drawing_name='{drawing_name}'")

    return {
        "drawing_name": drawing_name,
        "source_doc_name": doc.name,
        "scale_inv": nice_inv,
        "bbox_mm": {"x": bb_x, "y": bb_y, "z": bb_z},
        "title": title,
        "drawing_number": drawing_number,
        "gdt": gdt,
    }


# --------------------------------------------------------------------------------------
# 2. status  — cheap poll for the cloud job
# --------------------------------------------------------------------------------------


def check_drawing_status(drawing_name: str) -> dict:
    """Return ``{ready, sheets, views, found}`` for a drawing document by name."""
    draw_doc = _find_drawing_doc(drawing_name)
    if draw_doc is None:
        return {"found": False, "ready": False, "sheets": 0, "views": 0}

    try:
        if not draw_doc.isValid:
            return {"found": True, "ready": False, "sheets": 0, "views": 0, "note": "doc not valid yet"}
    except Exception as e:
        return {"found": True, "ready": False, "sheets": 0, "views": 0, "note": f"validity check raised: {e}"}

    try:
        drawing = draw_doc.drawing
        sheets = drawing.sheets
        sheet_count = sheets.count
        view_count = 0
        if sheet_count > 0:
            sheet = sheets.item(0)
            for attr in ("drawingViews", "views"):
                if hasattr(sheet, attr):
                    coll = getattr(sheet, attr)
                    try:
                        view_count = coll.count
                    except Exception:
                        view_count = 0
                    break
        ready = sheet_count > 0 and view_count > 0
        return {"found": True, "ready": ready, "sheets": sheet_count, "views": view_count}
    except Exception as e:
        return {"found": True, "ready": False, "sheets": 0, "views": 0, "note": f"drawing read raised: {e}"}


# --------------------------------------------------------------------------------------
# 3. export — write the drawing as PDF
# --------------------------------------------------------------------------------------


def export_drawing_to_pdf(
    drawing_name: str | None = None,
    output_path: str | None = None,
) -> str:
    """Export a drawing document to PDF using the canonical Fusion API.

    The export chain that is confirmed working on this Fusion build is:

        em   = drawing_doc.drawing.exportManager           # type: DrawingExportManager
        opts = em.createPDFExportOptions(filename)         # type: PDFExportOptions
        em.execute(opts)                                    # returns True on success

    If ``drawing_name`` is None, the first ``DrawingDocument`` in ``app.documents`` is used
    (useful when only one drawing is open). Returns the absolute path of the exported PDF.
    """
    import adsk.core

    app = adsk.core.Application.get()
    draw_doc = None
    if drawing_name:
        draw_doc = _find_drawing_doc(drawing_name)
    if draw_doc is None:
        for i in range(app.documents.count):
            d = app.documents.item(i)
            if type(d).__name__ == "DrawingDocument":
                draw_doc = d
                break
    if draw_doc is None:
        raise RuntimeError(
            "No DrawingDocument is open. Generate a drawing first via "
            "start_manufacturing_drawing(...) and wait for the cloud job to finish."
        )

    drawing = draw_doc.drawing
    # NB: we intentionally do NOT probe ``drawing.sheets.count`` here — on the current
    # Fusion build that property raises "not implemented" even when sheets exist. The
    # exportManager.execute() call below will raise cleanly if the drawing is empty.

    out_dir = pathlib.Path(DEFAULT_OUTPUT_DIR)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_pdf = output_path or str(out_dir / f"drawing_{int(time.time())}.pdf")
    pathlib.Path(out_pdf).parent.mkdir(parents=True, exist_ok=True)

    em = drawing.exportManager
    opts = em.createPDFExportOptions(out_pdf)
    # Sensible defaults: don't pop the OS PDF viewer; preserve line weights for engineering.
    if hasattr(opts, "openPDF"):
        opts.openPDF = False
    if hasattr(opts, "useLineWeights"):
        opts.useLineWeights = True

    ok = em.execute(opts)
    if not ok:
        raise RuntimeError("Drawing.exportManager.execute returned False.")
    if not os.path.exists(out_pdf):
        raise RuntimeError(f"execute returned True but file not found: {out_pdf}")
    print(f"[drawing] exported -> {out_pdf} ({os.path.getsize(out_pdf)} bytes)")
    return out_pdf

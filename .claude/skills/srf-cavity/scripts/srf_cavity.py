"""Deterministic SRF cavity geometry generator for the Fusion 360 MCP bridge.

This module is executed inside Fusion via ``fusion_execute``. It builds a simplified
multi-cell elliptical pillbox-style cavity using ``adsk.*``. The geometry is intentionally
illustrative — it is **not** a manufacturing-grade SRF cavity. Real cavity surfaces are
defined by elliptical equator/iris arcs with tight coupling-cell tuning, and are designed
in dedicated EM solvers (CST, HFSS, ACE3P). This script captures the *shape* of a cavity
for visualization only.

Why this lives in an Agent Skill (not in the LLM prompt):
    SRF cavity geometry is exactly where prompt-to-CAD fails. By isolating the math here
    and giving the agent a single ``build_cavity(...)`` entry point, the LLM picks
    parameters and triggers the script — it never writes the surface math.

Public entry point:
    build_cavity(n_cells, frequency_ghz, iris_radius_mm=None,
                 cell_length_mm=None, cell_radius_mm=None) -> str

Returns a human-readable summary string describing what was built.
"""
from __future__ import annotations

C_M_PER_S = 299_792_458.0  # speed of light


def derive_cell_length_mm(frequency_ghz: float) -> float:
    """Simplified relation: cell length ~ lambda/2 = c / (2 * f).

    Real SRF cavities use a beta * lambda / 2 cell length where beta is the relativistic
    speed factor. This demo assumes beta=1. Documented simplification.
    """
    wavelength_m = C_M_PER_S / (frequency_ghz * 1e9)
    return (wavelength_m / 2.0) * 1000.0


def derive_cell_radius_mm(frequency_ghz: float) -> float:
    """Simplified relation: cell equator radius ~ 0.383 * lambda for a pillbox TM010.

    The 0.383 prefactor is the first zero of J0(x)/2pi for a pillbox cylinder. Real
    elliptical cavities deviate from this. Documented simplification.
    """
    wavelength_m = C_M_PER_S / (frequency_ghz * 1e9)
    return 0.383 * wavelength_m * 1000.0


def build_cavity(
    n_cells: int = 3,
    frequency_ghz: float = 1.3,
    iris_radius_mm: float | None = None,
    cell_length_mm: float | None = None,
    cell_radius_mm: float | None = None,
) -> str:
    """Build a simplified n-cell SRF cavity in the active Fusion design.

    Approach: revolve a 2D profile around the beam axis. The profile is a sequence of
    half-ellipses (cells) joined by iris circular arcs. Beam tubes cap each end.
    """
    # adsk.* is only importable inside Fusion's Python process
    import adsk.core
    import adsk.fusion

    if not 1 <= n_cells <= 9:
        raise ValueError(f"n_cells must be between 1 and 9 (got {n_cells})")
    if iris_radius_mm is None:
        iris_radius_mm = 35.0
    if cell_length_mm is None:
        cell_length_mm = derive_cell_length_mm(frequency_ghz)
    if cell_radius_mm is None:
        cell_radius_mm = derive_cell_radius_mm(frequency_ghz)

    if iris_radius_mm >= cell_radius_mm:
        raise ValueError(
            f"iris_radius_mm ({iris_radius_mm}) must be less than cell_radius_mm ({cell_radius_mm})"
        )

    app = adsk.core.Application.get()
    design = adsk.fusion.Design.cast(app.activeProduct)
    if design is None:
        raise RuntimeError("No active Fusion design — open or create one and retry.")

    root = design.rootComponent
    # Fusion's API uses centimeters internally; convert mm -> cm.
    mm = 0.1
    L = cell_length_mm * mm
    R = cell_radius_mm * mm
    Ri = iris_radius_mm * mm
    beam_tube_len = 0.5 * L
    total_length = n_cells * L + 2 * beam_tube_len

    # Sketch on the XY construction plane and revolve around the Y axis.
    #
    # Coordinate convention: P(z_axial, r_radial) → Point3D(r_radial, z_axial, 0).
    # The "axial" coordinate of the cavity rides on world-Y (= sketch-Y) and the
    # "radial" coordinate on world-X (= sketch-X). All points stay at world-Z = 0
    # so the profile lies cleanly in the XY plane.
    #
    # XZ + Z-axis was tried first and triggered an ACIS revolve tangency rejection on
    # the arc-bounded profile (the closing edge on the revolve axis was treated as a
    # degenerate tangency). XY + Y-axis revolves the same arc profile without issue
    # and was verified live during a smoke test.
    sketches = root.sketches
    sk = sketches.add(root.xYConstructionPlane)
    arcs = sk.sketchCurves.sketchArcs
    lines = sk.sketchCurves.sketchLines
    gc = sk.geometricConstraints

    def P(z_axial: float, r_radial: float):
        return adsk.core.Point3D.create(r_radial, z_axial, 0.0)

    half_cell = L / 2.0
    z0 = 0.0
    z_after_entry_tube = z0 + beam_tube_len

    # Collect every segment so we can stitch endpoints together with explicit coincident
    # constraints. Fusion's sketch solver does not always infer coincidence between
    # programmatically-added curves whose Point3Ds happen to share coordinates —
    # without these constraints the profile stays open and `sk.profiles.count` returns 0.
    segments: list = []

    # Entry beam-tube horizontal segment along z, at r = Ri
    segments.append(lines.addByTwoPoints(P(z0, Ri), P(z_after_entry_tube, Ri)))

    def add_cell(z_start: float):
        """One cell as two 3-point arcs: iris → equator → iris."""
        equator_z = z_start + half_cell
        end_z = z_start + L
        bulge_r = (R + Ri) * 0.6
        segments.append(
            arcs.addByThreePoints(
                P(z_start, Ri),
                P(z_start + half_cell * 0.5, bulge_r),
                P(equator_z, R),
            )
        )
        segments.append(
            arcs.addByThreePoints(
                P(equator_z, R),
                P(equator_z + half_cell * 0.5, bulge_r),
                P(end_z, Ri),
            )
        )
        return end_z

    cur_z = z_after_entry_tube
    for _ in range(n_cells):
        cur_z = add_cell(cur_z)

    # Exit beam-tube horizontal segment
    z_exit_end = cur_z + beam_tube_len
    segments.append(lines.addByTwoPoints(P(cur_z, Ri), P(z_exit_end, Ri)))

    # Close the profile: exit-end → axis-end → axis-start → entry-iris-start
    segments.append(lines.addByTwoPoints(P(z_exit_end, Ri), P(z_exit_end, 0.0)))
    segments.append(lines.addByTwoPoints(P(z_exit_end, 0.0), P(z0, 0.0)))
    segments.append(lines.addByTwoPoints(P(z0, 0.0), P(z0, Ri)))

    # Wire the closed loop: end of each segment ↔ start of the next, wrapping at the end.
    for i in range(len(segments)):
        a = segments[i]
        b = segments[(i + 1) % len(segments)]
        gc.addCoincident(a.endSketchPoint, b.startSketchPoint)

    # Fusion's sketch profile solver runs lazily; without giving it a chance to compute,
    # ``sk.profiles.count`` can return 0 immediately after drawing, even though the loop is
    # closed. Nudge the event loop and the viewport until profiles materialize.
    profiles = sk.profiles
    for _ in range(10):
        if profiles.count > 0:
            break
        try:
            adsk.doEvents()  # may not exist on older Fusion versions
        except AttributeError:
            pass
        try:
            app.activeViewport.refresh()
        except Exception:
            pass
    if profiles.count == 0:
        raise RuntimeError(
            "Cavity profile sketch did not close into a region after event-loop pump — "
            "geometry input may be inconsistent."
        )

    # Revolve the closed profile around the Y axis (= cavity beam axis).
    prof = profiles.item(0)
    revolves = root.features.revolveFeatures
    axis = root.yConstructionAxis
    rev_input = revolves.createInput(prof, axis, adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
    angle = adsk.core.ValueInput.createByString("360 deg")
    rev_input.setAngleExtent(False, angle)
    revolves.add(rev_input)
    # Name the body so it's recognisable in the browser and timeline.
    body = root.bRepBodies.item(root.bRepBodies.count - 1)
    body.name = f"SRF_Cavity_{n_cells}cell_{frequency_ghz:.3g}GHz_ILLUSTRATIVE"

    summary = (
        f"Built simplified {n_cells}-cell SRF cavity (illustrative, not manufacturing-grade) "
        f"at ~{frequency_ghz:.3f} GHz: cell L={cell_length_mm:.1f} mm, R={cell_radius_mm:.1f} mm, "
        f"iris={iris_radius_mm:.1f} mm, total length {total_length / mm:.1f} mm."
    )
    return summary

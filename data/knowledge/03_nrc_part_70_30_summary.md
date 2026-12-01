# NRC materials licensing — Part 70 / Part 30 summary (non-confidential)

For a U.S.-based ADS / Energy Amplifier program, the U.S. Nuclear Regulatory Commission (NRC) is the licensing authority for the special nuclear material (SNM) and byproduct material that the system handles. Two title-10 parts of the NRC regulations are the load-bearing ones for an ADS facility's materials envelope.

## 10 CFR Part 70 — special nuclear material

Part 70 governs the possession and use of **special nuclear material**: plutonium, uranium-233, and uranium enriched in U-235 or U-233. For an ADS that uses enriched-uranium or MOX fuel, Part 70 is the canonical licensing path. Key requirements:

- **License classification.** Part 70 licenses are scaled to the form, quantity, and category of SNM possessed. The "Category I/II/III" framework (SSNM, moderate SSNM, low SSNM) determines material control & accounting (MC&A) intensity and physical protection requirements.
- **Integrated Safety Analysis (ISA).** Subpart H requires an ISA that systematically identifies accident sequences, their likelihood, and the items relied on for safety (IROFS). The ISA is the single most procurement-relevant document — many supplier requirements trace back to IROFS commitments.
- **Material control & accounting (MC&A).** Part 74 builds on Part 70 and specifies measurement, inventory, and reporting frequencies tied to the SNM category. Supplier QA documentation must be sufficient to support MC&A obligations downstream.

## 10 CFR Part 30 — byproduct material

Part 30 covers **byproduct material**: radioactive material produced as a byproduct of fission or activation, plus discrete sources used in calibration, instrumentation, and shielding R&D. For an ADS program, Part 30 covers most non-fuel radioactive inventories (e.g., activated structural materials, calibration sources for the controls dashboard's radiation instrumentation).

## Procurement-relevant implications

When drafting an RFP or RFI section for an ADS supplier — particularly for SRF cavities, beamline components, target-loop components, or instrumentation — the following hooks back into the NRC framework are typically required:

1. **Pedigree of materials.** Mill test reports (MTRs), certified material test reports (CMTRs), and heat-number traceability per ASTM/ASME requirements applicable to the part. For cryogenic / vacuum service, ASME Boiler & Pressure Vessel Code Section II material certifications are common.
2. **QA program.** Suppliers handling SSCs (structures, systems, components) classified as IROFS must operate under a quality assurance program meeting **10 CFR Part 21** (reporting of defects and noncompliance) and a recognised QA standard (ASME NQA-1, ISO 9001, or owner-equivalent).
3. **Counterfeit, Fraudulent, and Suspect Items (CFSI) controls.** Suppliers must have an active CFSI program; supplier audits and dedication of commercial-grade items are common.
4. **Foreign ownership / export-control screening.** Many beamline and SRF-specific items are subject to **EAR** (Export Administration Regulations) and, for higher-energy or higher-power equipment, **ITAR**. Procurement language must screen for these before contract award.

## Hard rules for the agent

- **Never** claim that an AI-generated draft is licensing-ready or satisfies a regulatory requirement; only an engineer + the NRC + counsel can determine that. Every draft must carry the AI-generated-draft marker.
- **Never** propose specific reporting thresholds or possession limits as authoritative; cite the relevant CFR section instead and direct the reader to verify against the current regulation text.
- **Never** include export-controlled details in any generated artifact. If a user asks for them, refuse and explain why.

> Provenance: paraphrased from the NRC's public regulatory materials and standard QA references. No confidential, NDA-bound, or export-controlled content.

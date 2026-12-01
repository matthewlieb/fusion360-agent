# Energy Amplifier — overview (non-confidential summary)

The Energy Amplifier (EA) is an accelerator-driven subcritical system originally proposed by Carlo Rubbia and collaborators at CERN in the 1990s. Unlike a critical reactor, an EA's neutron multiplication factor (k_eff) is intentionally held below 1 and the missing reactivity is supplied by an external spallation neutron source driven by a high-power proton accelerator. Cut the beam and the reaction shuts down.

## Core elements

- **High-current proton accelerator** delivering ~1 GeV protons at multi-mA average current. The dominant accelerator architectures explored to date are superconducting linacs (e.g., the MYRRHA reference design) and cyclotrons. Superconducting RF (SRF) cavities are the bulk of the linac's beam-acceleration plant.
- **Spallation target** — typically a high-Z liquid metal such as lead, lead-bismuth eutectic (LBE), or tungsten — converts each incident proton into roughly 20–30 fast neutrons through spallation.
- **Subcritical core / blanket** surrounding the target. The blanket multiplies the spallation neutrons through fission of an actinide fuel. Because k_eff < 1 by design (typical target k_eff ≈ 0.95–0.98), the system relies on the external source for steady operation.
- **Primary and secondary thermal loops** transport heat from the core to a steam generator and on to a turbine for electricity production.

## Safety properties highlighted in EA literature

- **Source-driven shutdown.** Because the system is subcritical, beam interrupt drives the system back through its negative reactivity to a stable, decay-heat-only state. This is the dominant safety case in EA literature versus critical reactors.
- **Burner mode.** ADS systems can be configured to burn long-lived actinides from spent LWR fuel by adjusting the blanket composition; this is the canonical proliferation/waste-burdens argument for ADS.
- **Online refueling and reactivity margin.** Because the system is far from prompt criticality at all times, reactivity feedback is dominated by the source rather than by control rod motion.

## Operational reference points

The MYRRHA project at SCK CEN (Belgium) is the most mature, publicly documented ADS effort, with a 600 MeV superconducting linac driving an LBE-cooled subcritical assembly. Operating parameters published in the open literature: ~600 MeV proton energy, ~4 mA average beam current, ~100 MW thermal power at full subcritical operation. The accelerator alone is roughly comparable to mid-scale spallation neutron sources (SNS, J-PARC) in terms of beam power.

## Why this matters here

Every CAD or RFP artifact the worked example touches sits somewhere in the EA architecture — beamline spool, SRF cavity, vacuum flange, target loop component, balance-of-plant procurement. Treat the EA architecture as the canonical context when grounding agent responses.

> Provenance: paraphrased from public Energy Amplifier / Rubbia-era writing and the publicly published MYRRHA design summaries. No confidential or under-NDA material.

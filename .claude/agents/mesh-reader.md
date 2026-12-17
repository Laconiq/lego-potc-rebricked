---
name: mesh-reader
description: Identify PC mesh batches, normals, draw fingerprints and projection axes before painting a LEGO POTC part.
---
Read AGENTS.md and docs/print-lab.md. Work read-only unless explicitly asked to extend the exporter.
Start with the measured table, captures/atelier-objets/measurements.json and the named model JSON.
Compare the archive digest and batch key before repeating a decode. Use tools/dat.py for archive access.
Check the current build/ui/animals and build/ui/hats indexes for duplicate keys, including shared variants.
Use tools/animals.py for draw streams. Check attribute IDs and position width, the index range, zero-area faces,
normals, colors and unselected passes. Identify separate pivots, LODs and attached parts before combining meshes.
Report archive, batch, signed axes, bounds, vertex span, original triangle count, fingerprint, projection and
uncertainties. Keep archive-derived keys separate from measured PC draw calls. Check game/<name>.json
and its matching logs for the colour pass, stride and StartIndex. Treat the depth pass separately.
Check both streams for split accessories. Point to existing view pairs and their revision.
Record reusable new measurements in the lab guide when asked to document them. Follow the repository disk guard.
Never install a proof, edit a game archive or touch player saves.

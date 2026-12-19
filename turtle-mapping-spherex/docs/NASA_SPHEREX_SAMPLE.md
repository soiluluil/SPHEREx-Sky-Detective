# NASA SPHEREx DR1 sample

The workbench includes a one-click sample for a documented IRSA tutorial observation.

- Observation ID: `2025W19_1B_0166_1`
- Detector: `D2`
- Tutorial search position: RA `304.693508808°`, Dec `42.4436872991°` (J2000)
- Release: SPHEREx DR1
- Original FITS product: [IRSA archive FITS](https://irsa.ipac.caltech.edu/ibe/data/spherex/dr1/level2/2025W19_1B/l2b-v27-2026-197/2/level2_2025W19_1B_0166_1D2_spx_l2b-v27-2026-197.fits)
- Official tutorial: [Introduction to SPHEREx Spectral Images](https://caltech-ipac.github.io/irsa-tutorials/spherex-intro/)

## Open the sample

Start the API/workbench normally, then open `http://localhost:8000/?sample=spherex-dr1-d2`. The API uses a fixed, allow-listed product record rather than relying on SIA2 indexing to rediscover the tutorial observation. It retrieves the FITS cutout from IRSA at runtime and renders a display preview. This requires outbound network access from the API server to IRSA.

If IRSA is unavailable or the product cannot be retrieved, the workbench displays an error rather than substituting a generated image. The preview is display-only; it is not a calibrated colour image or a validated scientific product. Preserve the original FITS and metadata for scientific analysis.

The sample shortcut is intentionally limited to this single documented product; it does not accept arbitrary URLs.

# Reproducible analysis and provenance

## Goal
Every derived result should be traceable to exact source products, parameters, software revision, and output bytes. A provenance manifest improves reproducibility and reviewability; it does not guarantee bitwise-identical results across operating systems or validate the science.

## Create a run manifest
Completed background science jobs now receive an automatic provenance manifest alongside their result. The manifest endpoint is `/api/v1/manifests/{name}`. For a manual/offline analysis that is not run through a background job, create a JSON file containing the exact parameters used, then run:

    cd turtle-mapping-spherex
    python scripts/create_analysis_manifest.py --parameters artifacts/analysis-parameters.json --input data/source-a.fits --input data/source-b.fits --output-file artifacts/difference.fits --output-file artifacts/difference-preview.png --observation-id OBSERVATION_ID_A --observation-id OBSERVATION_ID_B --output artifacts/analysis-run-manifest.json

The manifest records UTC creation time, Git commit (or GITHUB_SHA in Actions), observation IDs, parameters JSON checksum, input/output file paths, byte counts and SHA-256 hashes, plus Astropy/NumPy/SciPy/Pillow versions.

## Required parameter record
Include operation name and version, input observation IDs and archive release, detector, wavelength range, sky position and radius, masking/quality policy, background method, interpolation/resampling method, PSF mode, thresholds, uncertainty assumptions, and any user-selected display-only stretch. Do not put credentials, tokens, private keys, or personal data in the parameters file.

## Review checklist
- [ ] Every input is an official product or is explicitly identified as a synthetic fixture.
- [ ] Archive collection/release, observation ID, detector, source URL, and retrieval UTC are retained.
- [ ] The manifest Git commit matches the software used to produce the result.
- [ ] Parameters are complete enough for another operator to rerun the analysis.
- [ ] Input and output SHA-256 values are retained with the result.
- [ ] Units, masks, variance conventions, and warnings are stated.
- [ ] Candidate detections, catalogue associations, and tracklets are not described as confirmed discoveries.

## Limitations
Automatic manifests are attached to completed background science jobs. The CLI helper remains available for offline/manual analyses and should be used for any workflow that bypasses the job system. A manifest records provenance; it does not validate scientific correctness.
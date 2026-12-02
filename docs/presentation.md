# Presentation draft and reproducible content


The current presentation has 14 main slides and four optional appendices. Use `deliverables/chloride-slides-three-speakers.pptx` with `deliverables/video-transcript-three-speakers.txt`. The technical script is approximately 8:45 before additional spoken remarks. Rehearse the complete recording.

## Cloud-deck status

The earlier Spaces page (`page_da0efa6aaa6081918a4888a893839f76`) is an **older draft**. Its connection expired, and reconnecting returned “The Page request does not belong to an active authorized task.” The saved cloud deck was not updated. The local PowerPoint is the current fallback deliverable. Do not assume the old viewer matches it.

## Sources and rendering

1. `uv run python scripts/prepare_slides.py` generates `results/slides-content.json` from current primary results and the committed exploratory receipts. It records input hashes. Charts retain six decimal places in their editable data; displayed labels use one decimal (integer event counts). This presentation rounding does not alter experiment results.
2. `scripts/slides.mjs` renders those values and editable text/charts using Artifact Tool. It can be called by a connected Artifact Session or the local builder. It no longer contains manually copied chart values.
3. `scripts/build_slides.mjs` combines slide content and narration, renders previews, exports a PPTX and runs package/layout/font/native-chart checks. It intentionally embeds workbook snapshots for the new literal-data charts; there are no source workbook formulas to preserve.
4. `uv run python scripts/verify_slides.py deliverables/chloride-slides-draft.pptx` checks displayed slide order/count, titles, body/code text, sources, exact narration, chart labels/values and zero-based bar axes against the generated specification. Code excerpts must also occur as consecutive lines inside the named current source function; this catches an implementation change even if the deck and old specification still agree. The separate finalizer checks workbook relationships and structural/layout requirements.

The optional local presentation builder needs the optional Artifact Tool runtime; it is not part of the Python experiment dependencies. The committed PPTX can be opened and edited without that runtime. The scientific reproduction command still works without the presentation builder.

To rebuild, supply Node, Node packages, Python and the presentation helper directory from the presentation-authoring runtime. Set `RUNTIME_NODE_MODULES` to the returned Node-packages directory. Copy `scripts/build_slides.mjs` into a private build directory under `results/` with `node_modules` linked to that runtime, and run it with the bundled Node:

```text
node results/deck-build/build.mjs <absolute-repository-root> <presentation-skill-directory> <bundled-python> <new-output-name.pptx>
```

The builder rejects an existing build directory or final export before writing previews or candidates; supply a new output name for a revision. The finalizer also refuses to overwrite a final output. Temporary chart workbooks stay under ignored `results/`. Render and visually review the revised export before replacing the committed draft. Font choice is Arial, verified available on the authoring host. The file has not been opened in native Microsoft PowerPoint. Artifact Tool import/render and OOXML/workbook validation are supplemented by the independent LibreOffice check described below.

## Recording structure

The classifier comparison is now main slide 10, with its purpose, implementation, same-cohort chart and tradeoff explained in the narration. Main slide 11 illustrates availability/censoring sensitivity on the same 10,630 uncensored visits. All eight bar charts start at zero. Slides 15–18 are optional appendices.

`docs/video-evidence-map.md` maps each main experiment to the course's purpose/code/illustration/insight requirement. `docs/receipts/narration-plan.json` records word counts and the planned timing, not a measured video duration. The latest export adds optional slide 18 for the weather pilot. All 17 original final-export renders remain pixel-identical to the preceding reviewed deck. The original chart, relationship and workbook parts were preserved byte-for-byte; the new chart has a separately generated literal-data workbook snapshot. Package and content checks pass; see `docs/receipts/slides-weather-appendix.json`.

## PDF visual preview

`deliverables/chloride-slides-visual-preview.pdf` contains the 18-slide presentation exported through LibreOffice. The PowerPoint remains the editable version with narration and source notes. Optional slide 17 covers the weather pilot.

## Rendering verification

The revised presentation was exported through LibreOffice and visually checked alongside the report. The deck contains 13 main slides, four appendices and eight editable charts. Package, layout, chart-data and narration checks passed. This does not establish native Microsoft PowerPoint execution or measured recording duration. Earlier rendering receipts refer to previous revisions; use the current revision receipt for the present files.

## Final monochrome presentation

Use `deliverables/chloride-slides-final.pptx` or its matching PDF, and `deliverables/technical-report-final.pdf`. The optional `scripts/build_final_slides_bw.py` authoring utility requires python-pptx, matplotlib, pandas and Google Chrome on macOS, plus the generated study results. It is not required by the scientific reproduction runner. The slide PDF preserves the intended fonts across viewers; other presentation applications may substitute Helvetica Neue and Menlo.

# Presentation draft and reproducible content

The current reviewed file is `deliverables/chloride-slides-draft.pptx`. It contains **14 main slides and four optional appendix slides**. The main narration is `docs/video-script.md`; it has 1,067 technical words, with a planned final minute for the group's own AI reflection and actual contribution summary. Timing must be verified by rehearsal. The deck includes the narration and source references in speaker notes.

The group must replace slide 14 before recording. No student contributions or personal reflection have been invented. Submit a copy of the slides actually used in the video, after completing this section.

## Cloud-deck status

The earlier Spaces page (`page_da0efa6aaa6081918a4888a893839f76`) is an **older draft**. Its connection expired, and reconnecting returned “The Page request does not belong to an active authorized task.” The saved cloud deck was not updated. The local PowerPoint is the current fallback deliverable. Do not assume the old viewer matches it.

## Sources and rendering

1. `uv run python scripts/prepare_slides.py` generates `results/slides-content.json` from current primary results and the committed exploratory receipts. It records input hashes. Charts retain six decimal places in their editable data; displayed labels use one decimal (integer event counts). This presentation rounding does not alter experiment results.
2. `scripts/slides.mjs` renders those values and editable text/charts using Artifact Tool. It can be called by a connected Artifact Session or the local builder. It no longer contains manually copied chart values.
3. `scripts/build_slides.mjs` combines slide content and narration, renders previews, exports a PPTX and runs package/layout/font/native-chart checks. It intentionally embeds workbook snapshots for the new literal-data charts; there are no source workbook formulas to preserve.
4. `uv run python scripts/verify_slides.py deliverables/chloride-slides-draft.pptx` checks displayed slide order/count, titles, body/code text, sources, exact narration, chart labels/values and zero-based bar axes against the generated specification. Code excerpts must also occur as consecutive lines inside the named current source function; this catches an implementation change even if the deck and old specification still agree. The separate finalizer checks workbook relationships and structural/layout requirements.

The optional local presentation builder needs the Codex bundled Artifact Tool runtime; it is not part of the Python experiment dependencies. The committed PPTX can be opened and edited without that runtime. The scientific reproduction command still works without the presentation builder.

To rebuild inside Codex, locate the bundled Node, Node packages, Python and presentation skill using `load_workspace_dependencies`. Set `RUNTIME_NODE_MODULES` to the returned Node-packages directory. Copy `scripts/build_slides.mjs` into a private build directory under `results/` with `node_modules` linked to that runtime, and run it with the bundled Node:

```text
node results/deck-build/build.mjs <absolute-repository-root> <presentation-skill-directory> <bundled-python> <new-output-name.pptx>
```

The builder rejects an existing build directory or final export before writing previews or candidates; supply a new output name for a revision. The finalizer also refuses to overwrite a final output. Temporary chart workbooks stay under ignored `results/`. Render and visually review the revised export before replacing the committed draft. Font choice is Arial, verified available on the authoring host. The file has not been opened in native Microsoft PowerPoint. Artifact Tool import/render and OOXML/workbook validation are supplemented by the independent LibreOffice check described below.

## Recording structure

The classifier comparison is now main slide 10, with its purpose, implementation, same-cohort chart and tradeoff explained in the narration. Main slide 11 illustrates availability/censoring sensitivity on the same 10,630 uncensored visits. All eight bar charts start at zero. The final reflection/contribution section is slide 14; slides 15–18 are optional appendices.

`docs/video-evidence-map.md` maps each main experiment to the course's purpose/code/illustration/insight requirement. `docs/receipts/narration-plan.json` records word counts and the planned timing, not a measured video duration. The latest export adds optional slide 18 for the weather pilot. All 17 original final-export renders remain pixel-identical to the preceding reviewed deck. The original chart, relationship and workbook parts were preserved byte-for-byte; the new chart has a separately generated literal-data workbook snapshot. Package and content checks pass; see `docs/receipts/slides-weather-appendix.json`.

## PDF visual preview

`deliverables/chloride-slides-visual-preview.pdf` provides the 18 reviewed slide images with slide-title bookmarks for reading without presentation software. It is a raster preview at 1280×720, without editable charts, selectable slide text or speaker notes. Use the PPTX and `docs/video-script.md` for editing and recording. Slide 14 is still unfinished group content in both versions.

The optional `scripts/build_slide_preview.py <reviewed-final-render-directory> <new-output.pdf>` packages the final-export PNG renders. It does not render PowerPoint itself and refuses existing PDF/receipt paths. The generated receipt binds image and specification hashes; `docs/receipts/slide-preview.json` records the subsequent visual review and original PPTX hash. A newly edited deck requires new reviewed renders and a new preview.

Optional slide 18 illustrates the weather experiment documented in report Appendix E and `docs/weather-results.md`. Its notes explain purpose, code, interpretation and limits. It is not added to the timed main story; presenting it would require replacing other material and explaining its purpose, code, illustration and limitations within ten minutes. The physical-source appendix explicitly distinguishes its inventory audit from that experiment.

## Independent LibreOffice compatibility check

LibreOfficeDev 26.8.0.0.alpha0 opened the unchanged PPTX and exported all 18 slides to PDF. Every title, body and code excerpt was found on its corresponding exported page after Unicode and whitespace normalization. The contact sheet for all slides and full-size renders of the eight chart slides plus the code slide were visually reviewed; no obvious clipping or missing charts was observed. `docs/receipts/slides-libreoffice-review.json` binds this observation to the source PPTX and exported PDF hashes.

This checks a second rendering engine, but it is a development build and does not establish Microsoft PowerPoint compatibility, animation playback or measured presentation timing. The independent audit files remain under ignored `results/libreoffice-review/`; the committed visual preview and editable PPTX are unchanged.

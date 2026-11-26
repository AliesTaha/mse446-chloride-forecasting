// Run from a private build directory linked to the bundled Artifact Tool runtime.
// Arguments: repository root, presentation skill directory, bundled Python, output basename.
import fs from 'node:fs/promises';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { Presentation, PresentationFile } from '@oai/artifact-tool';

const [root, skillDir, python, outputName = 'chloride-project-v2.pptx'] = process.argv.slice(2);
if (!root || !skillDir || !python) {
  throw new Error('Expected root, skill directory, bundled Python');
}
if (path.basename(outputName) !== outputName || !outputName.endsWith('.pptx')) {
  throw new Error('Output must be a PPTX basename');
}

const build = path.join(root, 'results/deck-build', path.basename(outputName, '.pptx'));
const finalPath = path.join(root, 'results/presentation', outputName);
// Fail before changing any previews or candidate files from an earlier review.
for (const existingPath of [build, finalPath]) {
  try {
    await fs.stat(existingPath);
  } catch (error) {
    if (error.code === 'ENOENT') continue;
    throw error;
  }
  throw new Error(`Refusing to replace an existing build or export: ${existingPath}`);
}
await fs.mkdir(path.dirname(build), { recursive: true });
await fs.mkdir(build);

const { addBatch } = await import(pathToFileURL(path.join(root, 'scripts/slides.mjs')));
const toolsDir = path.join(skillDir, 'container_tools');
const { finalizePresentation, resolvePresentationFont } = await import(
  pathToFileURL(path.join(toolsDir, 'artifact_tool_utils.mjs'))
);
const input = JSON.parse(await fs.readFile(path.join(root, 'results/slides-content.json'), 'utf8'));
const fontFamily = resolvePresentationFont({ fontFamily: 'Arial' });
const presentation = Presentation.create({ slideSize: { width: 1280, height: 720 } });
await addBatch({
  presentation,
  input: { slides: input.slides, start: 0, end: input.slides.length, fontFamily },
});

for (const [index, slide] of presentation.slides.items.entries()) {
  const png = await presentation.export({ slide, format: 'png', scale: 1 });
  const filename = `slide-${String(index + 1).padStart(2, '0')}.png`;
  await fs.writeFile(path.join(build, filename), new Uint8Array(await png.arrayBuffer()));
}
const candidatePath = path.join(build, 'candidate.pptx');
await (await PresentationFile.exportPptx(presentation)).save(candidatePath);

const result = await finalizePresentation({
  // Keep temporary chart workbooks and validation artifacts inside ignored results/.
  workspaceDir: path.join(root, 'results'),
  candidatePath,
  finalPath,
  pythonExecutable: python,
  integrityValidatorPath: path.join(toolsDir, 'inspect_presentation_package_integrity.py'),
  layoutValidatorPath: path.join(toolsDir, 'inspect_presentation_layout_geometry.py'),
  layoutArgs: [
    '--expected-slide-size-emu', '12192000,6858000',
    '--validate-bullet-geometry', '--validate-heading-fit',
  ],
  explicitTotalSlideCount: input.slides.length,
  // The new charts contain literal data, so embed editable workbook snapshots.
  // There are no source workbook formulas to preserve.
  materializeLiteralChartWorkbooks: true,
  requiredNativeChartOwnerSlides: input.slides.flatMap((slide, index) => slide.chart ? [index + 1] : []),
  fontPolicy: { basis: 'design', families: [fontFamily] },
  verifyArtifactToolImport: true,
  receiptPath: path.join(build, 'validation.json'),
});
console.log(JSON.stringify({ fontFamily, result }, null, 2));

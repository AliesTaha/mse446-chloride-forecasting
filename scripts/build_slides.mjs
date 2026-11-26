// Run from a private build directory linked to the bundled artifact-tool runtime.
// Arguments: repository root, skill directory, bundled Python executable.
import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {Presentation, PresentationFile} from '@oai/artifact-tool';
const [root,skillDir,python,outputName='chloride-project-v2.pptx']=process.argv.slice(2);
if(path.basename(outputName)!==outputName||!outputName.endsWith('.pptx'))throw new Error('Output must be a PPTX basename');
if(!root||!skillDir||!python)throw new Error('Expected root, skill directory, bundled Python');
const {addBatch}=await import(pathToFileURL(path.join(root,'scripts/slides.mjs')));
const {finalizePresentation,resolvePresentationFont}=await import(pathToFileURL(path.join(skillDir,'container_tools/artifact_tool_utils.mjs')));
const input=JSON.parse(await fs.readFile(path.join(root,'results/slides-content.json'),'utf8'));
const script=await fs.readFile(path.join(root,'docs/video-script.md'),'utf8');
for(const part of script.split(/^## Slide /m).slice(1)){
 const number=Number(part.match(/^\d+/)?.[0]);
 if(number&&input.slides[number-1])input.slides[number-1].narration=part.slice(part.indexOf('\n')).trim();
}
const fontFamily=resolvePresentationFont({fontFamily:'Arial'});
const presentation=Presentation.create({slideSize:{width:1280,height:720}});
await addBatch({presentation,input:{slides:input.slides,start:0,end:input.slides.length,fontFamily}});
const build=path.join(root,'results/deck-build');
await fs.mkdir(build,{recursive:true});
for(const [index,slide] of presentation.slides.items.entries()){
 const png=await presentation.export({slide,format:'png',scale:1});
 await fs.writeFile(path.join(build,`slide-${String(index+1).padStart(2,'0')}.png`),new Uint8Array(await png.arrayBuffer()));
}
const candidatePath=path.join(build,'candidate.pptx');
await(await PresentationFile.exportPptx(presentation)).save(candidatePath);
const finalPath=path.join(root,'results/presentation',outputName);
const result=await finalizePresentation({workspaceDir:root,candidatePath,finalPath,
 pythonExecutable:python,
 integrityValidatorPath:path.join(skillDir,'container_tools/inspect_presentation_package_integrity.py'),
 layoutValidatorPath:path.join(skillDir,'container_tools/inspect_presentation_layout_geometry.py'),
 layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-bullet-geometry','--validate-heading-fit'],
 explicitTotalSlideCount:17,
 // New charts use complete literal data from the hashed slide-content receipt.
 // Embed editable workbook snapshots; there are no source workbook formulas.
 materializeLiteralChartWorkbooks:true,
 requiredNativeChartOwnerSlides:input.slides.flatMap((s,i)=>s.chart?[i+1]:[]),
 fontPolicy:{basis:'design',families:[fontFamily]},
 verifyArtifactToolImport:true,
 receiptPath:path.join(build,'validation.json')});
console.log(JSON.stringify({fontFamily,result},null,2));

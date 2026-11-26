// Renderer shared by a connected Artifact Session and the local fallback.
// Input: {slides, start, end, fontFamily}; content comes from prepare_slides.py.
export async function addBatch({presentation,input}) {
 const text=(s,value,x,y,w,h,size=28,bold=false)=>{
  const t=s.shapes.add({geometry:'textbox',position:{left:x,top:y,width:w,height:h},
   fill:'none',line:{fill:'none',width:0}});
  t.text=value;t.text.style={fontSize:size,typeface:input.fontFamily,color:'#173D3B',bold};return t;
 };
 for(let i=input.start;i<input.end;i++){
  const d=input.slides[i];const s=presentation.slides.add({width:1280,height:720});
  s.background.fill='#F6F4EE';
  text(s,d.title,64,48,1152,i===0?190:112,i===0?60:44,true);
  if(i===0){text(s,d.body,70,300,1110,260,32);}
  else if(d.chart){
   const opts=d.chart;
   s.charts.add('bar',{categories:opts.categories,series:opts.series,
    hasLegend:opts.series.length>1,position:{left:75,top:170,width:1110,height:330},
    dataLabels:{showValue:true,position:'outEnd',numberFormatCode:opts.unit==='Count'?'0':'0.0',
     textStyle:{fontSize:19,typeface:input.fontFamily,bold:true}},
    xAxis:{textStyle:{fontSize:19,typeface:input.fontFamily}},
    legend:{position:'bottom',textStyle:{fontSize:20,typeface:input.fontFamily}},
    yAxis:{title:opts.unit,min:0,...(opts.unit==='Percent'?{max:100}:{}),textStyle:{fontSize:18,typeface:input.fontFamily},
     majorGridlines:{style:'solid',fill:'#D8DFDA',width:1}}});
   text(s,d.body,75,530,1110,115,27);
  } else if(d.code){
   text(s,d.code,70,190,1135,210,27);
   text(s,d.body,70,435,1135,190,27);
  } else {text(s,d.body,70,185,1130,440,29);}
  text(s,`${i+1}  |  ${d.appendix?'Optional appendix':'MSE 446 · Group 7'}`,70,677,900,24,17);
  s.speakerNotes.text=d.source+(d.narration?'\n\nNARRATION DRAFT\n'+d.narration:'');
 }
 return {slideCount:presentation.slides.items.length};
}

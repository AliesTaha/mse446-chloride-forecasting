// Shared renderer for a connected Artifact Session and the local PPTX builder.
// The slide content and source references come from prepare_slides.py.
const BACKGROUND = '#F6F4EE';
const TEXT_COLOR = '#173D3B';
const GRID_COLOR = '#D8DFDA';

export async function addBatch({ presentation, input }) {
  function addText(slide, value, x, y, width, height, fontSize = 28, bold = false) {
    const shape = slide.shapes.add({
      geometry: 'textbox',
      position: { left: x, top: y, width, height },
      fill: 'none',
      line: { fill: 'none', width: 0 },
    });
    shape.text = value;
    shape.text.style = {
      fontSize,
      typeface: input.fontFamily,
      color: TEXT_COLOR,
      bold,
    };
    return shape;
  }

  for (let index = input.start; index < input.end; index++) {
    const content = input.slides[index];
    const slide = presentation.slides.add({ width: 1280, height: 720 });
    slide.background.fill = BACKGROUND;
    const isTitle = index === 0;
    addText(slide, content.title, 64, 48, 1152, isTitle ? 190 : 112, isTitle ? 60 : 44, true);

    if (isTitle) {
      addText(slide, content.body, 70, 300, 1110, 260, 32);
    } else if (content.chart) {
      const chart = content.chart;
      slide.charts.add('bar', {
        categories: chart.categories,
        series: chart.series,
        hasLegend: chart.series.length > 1,
        position: { left: 75, top: 170, width: 1110, height: 330 },
        dataLabels: {
          showValue: true,
          position: 'outEnd',
          numberFormatCode: chart.unit === 'Count' ? '0' : '0.0',
          textStyle: { fontSize: 19, typeface: input.fontFamily, bold: true },
        },
        xAxis: { textStyle: { fontSize: 19, typeface: input.fontFamily } },
        legend: {
          position: 'bottom',
          textStyle: { fontSize: 20, typeface: input.fontFamily },
        },
        yAxis: {
          title: chart.unit,
          // Bar length encodes magnitude: never let automatic bounds truncate zero.
          min: 0,
          ...(chart.unit === 'Percent' ? { max: 100 } : {}),
          textStyle: { fontSize: 18, typeface: input.fontFamily },
          majorGridlines: { style: 'solid', fill: GRID_COLOR, width: 1 },
        },
      });
      addText(slide, content.body, 75, 530, 1110, 115, 27);
    } else if (content.code) {
      addText(slide, content.code, 70, 190, 1135, 210, 27);
      addText(slide, content.body, 70, 435, 1135, 190, 27);
    } else {
      addText(slide, content.body, 70, 185, 1130, 440, 29);
    }

    const footer = `${index + 1}  |  ${content.appendix ? 'Optional appendix' : 'MSE 446 · Group 7'}`;
    addText(slide, footer, 70, 677, 900, 24, 17);
    slide.speakerNotes.text = content.source
      + (content.narration ? '\n\nNARRATION DRAFT\n' + content.narration : '');
  }
  return { slideCount: presentation.slides.items.length };
}

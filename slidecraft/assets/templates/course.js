// Measure in canvas pixels so letterboxing and playback scale do not affect the composition.
function arrangeMediaGrid(slide) {
  /* Arrange the optional focus poster here. */
  const page = slide.querySelector('.media-content');
  if (!page || !page.clientWidth || !page.clientHeight) return;
  const grid = page.querySelector('.media-grid');
  const figures = [...grid.querySelectorAll('figure')];
  const images = figures.map(figure => figure.querySelector('img'));
  if (images.some(image => !image.naturalWidth || !image.naturalHeight)) return;
  const ratios = images.map(image => image.naturalWidth / image.naturalHeight);
  const count = figures.length;
  const split = page.classList.contains('media-with-copy');
  const limit = split ? 630 : count === 1 ? 700 : count === 2 ? 650 : count === 3 ? 610 : 530;
  const gapX = parseFloat(getComputedStyle(grid).columnGap);
  const gapY = parseFloat(getComputedStyle(grid).rowGap);
  const head = page.querySelector('.adaptive-head');
  const headingSpace = !split && head ? head.offsetHeight + parseFloat(getComputedStyle(page).rowGap) : 0;
  const available = page.clientHeight - headingSpace;
  if (split) {
    const artWidth = Math.min(/* Extra width for panoramic images. */880, Math.max(310, ratios[0] * limit));
    const copyWidth = Math.min(844, page.clientWidth - artWidth - parseFloat(getComputedStyle(page).columnGap));
    page.style.setProperty('--art-width', artWidth + 'px');
    page.style.setProperty('--copy-width', copyWidth + 'px');
    /* Arrange the optional media title note here. */
  }
  const columns = count < 3 ? [count] :
    Array.from({length: count - Math.ceil(count/2) + 1}, (_, i) => Math.ceil(count/2) + i);
  let best;
  for (const cols of columns) {
    const rows = Math.ceil(count / cols);
    const room = (available - (rows - 1) * gapY) / rows;
    const maxHeight = Math.min(limit, room);
    const trackRatios = rows === 1 ? ratios.map(r => Math.min(2.4, Math.max(.55, r))) :
      Array(cols).fill(Math.min(2.4, Math.max(...ratios)));
    const width = grid.clientWidth - gapX * (cols - 1);
    const scale = Math.min(maxHeight, width / trackRatios.reduce((a,b) => a+b, 0));
    const tracks = trackRatios.map(r => Math.max(1, Math.floor(r * scale)));
    // Give two portraits separate caption columns using some of the unused side space.
    const unusedWidth = Math.max(0, width - tracks.reduce((sum,w) => sum + w, 0));
    const extra = count === 2 ? Math.min(176, Math.floor(unusedWidth * .24)) : 0;
    const template = tracks.map(w => (w + extra) + 'px').join(' ');
    grid.style.gridTemplateColumns = template;
    const heights = [], areas = [];
    for (let start = 0; start < count; start += cols) {
      const group = figures.slice(start, start + cols);
      const caption = Math.max(...group.map(f => f.querySelector('figcaption')?.offsetHeight || 0));
      const height = Math.max(1, Math.min(maxHeight, room - caption,
        Math.max(...group.map((_, i) => tracks[i] / ratios[start+i]))));
      heights.push(Math.floor(height));
      for (let i=0; i<group.length; i++) {
        const visibleHeight = Math.min(height, tracks[i] / ratios[start+i]);
        areas.push(visibleHeight * visibleHeight * ratios[start+i]);
      }
    }
    const mean = areas.reduce((a,b) => a+b, 0) / count;
    const score = (Math.min(...areas) + mean) * (1 - .04 * (rows*cols-count));
    if (!best || score > best.score) best = {cols, heights, tracks, template, score};
  }
  grid.style.gridTemplateColumns = best.template;
  const lastCount = count % best.cols;
  figures.forEach((figure, i) => {
    // Center a partial final row without stretching the remaining pictures.
    const shift = lastCount && i >= count - lastCount ? (best.cols-lastCount)*(best.tracks[0]+gapX)/2 : 0;
    figure.style.insetInlineStart = shift + 'px';
    if (count === 2) figure.style.setProperty('--photo-width', best.tracks[i] + 'px');
    figure.style.setProperty('--media-height', best.heights[Math.floor(i / best.cols)] + 'px');
  });
}

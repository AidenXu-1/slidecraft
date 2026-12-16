function arrangeFocusPoster(slide) {
  const poster = slide.querySelector('.focus-text-poster');
  if (!poster?.clientWidth) return;
  const title = poster.querySelector('h1');
  const [first, second] = title.querySelectorAll('.focus-title-line');
  title.style.removeProperty('font-size');
  if (second) second.style.removeProperty('margin-inline-start');
  const scale = poster.getBoundingClientRect().width / poster.clientWidth;
  if (!scale) return;

  const glyphs = [...new Intl.Segmenter().segment(first.textContent.trimEnd())];
  function anchor(fromEnd) {
    let index = glyphs.at(-Math.min(fromEnd, glyphs.length)).index;
    const walker = document.createTreeWalker(first, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const node = walker.currentNode;
      if (index < node.length) {
        const range = document.createRange();
        range.setStart(node, index);
        range.collapse(true);
        return Math.max(0, (range.getBoundingClientRect().left - first.getBoundingClientRect().left) / scale);
      }
      index -= node.length;
    }
    return 0;
  }
  const size = parseFloat(getComputedStyle(title).fontSize);
  const padding = parseFloat(getComputedStyle(title).paddingInlineStart);
  const available = poster.clientWidth - padding - 2;
  const span = offset => Math.max(first.offsetWidth, second ? second.offsetWidth + offset : 0);
  const overlap = second && span(anchor(1)) > available ? 2 : 1;
  const offset = second ? anchor(overlap) : 0;
  if (span(offset) > available) title.style.fontSize = `${Math.floor(size * (available - 2) / span(offset))}px`;
  if (second) second.style.marginInlineStart = `${anchor(overlap)}px`;
}

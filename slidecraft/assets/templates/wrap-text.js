// Keep short controls, quantities and Chinese words together on soft wraps.
// The underlying text, including user-supplied line breaks, stays unchanged.
if (typeof Intl.Segmenter === 'function') {
  const words = new Intl.Segmenter('zh', {granularity: 'word'});
  const groups = /(「[^「」\n]{1,24}」|\d+(?:[.,]\d+)*[ \t]?(?:%|％|(?:分钟|小时|秒|天|年|月)[内前后]?|元|人|次|笔|个))/g;
  for (const el of document.querySelectorAll('[data-balance]')) {
    const width = Number(el.dataset.balance);
    const fragment = document.createDocumentFragment();
    function append(text) {
      const size = Array.from(text).reduce((n, c) => n + (c.codePointAt(0) > 255 ? 1 : .6), 0);
      if (size > width - 1 || size <= 1) return fragment.append(text);
      const span = document.createElement('span');
      span.className = 'word';
      span.textContent = text;
      fragment.append(span);
    }
    const terms = el.textContent.split('、');
    if (terms.length > 1 && terms.every(t => /^[\u3400-\u9fff]{1,6}$/.test(t))) {
      terms.forEach((t, i) => append(t + (i < terms.length - 1 ? '、' : '')));
    } else {
      for (const [index, part] of el.textContent.split(groups).entries()) {
        if (index % 2) append(part);
        else for (const {segment} of words.segment(part)) append(segment);
      }
    }
    el.replaceChildren(fragment);
  }
}

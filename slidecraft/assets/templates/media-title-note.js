    const title = head?.querySelector('.media-title-lockup h1');
    const note = head?.querySelector('.media-script-note');
    const lastLine = title?.lastChild;
    if (note && lastLine?.length && title.offsetWidth) {
      const glyph = [...new Intl.Segmenter().segment(lastLine.textContent)].at(-1);
      const range = document.createRange();
      range.setStart(lastLine, glyph.index);
      range.setEnd(lastLine, lastLine.length);
      const titleBox = title.getBoundingClientRect();
      const scale = titleBox.width / title.offsetWidth;
      const start = (range.getBoundingClientRect().left - titleBox.left) / scale;
      const rightmost = title.offsetWidth - note.offsetWidth;
      note.style.marginInlineStart = Math.max(0, Math.min(start + 12, rightmost)) + 'px';
    }

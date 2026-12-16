// Play a generated deck offline and measure its actual typeset text at two sizes.
const fs = require('node:fs/promises');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

function measure(row) {
  const slide = document.querySelector('.slide.active');
  const canvas = slide.getBoundingClientRect();
  const tolerance = canvas.width / 1920 * 2;
  const restoredMedia = row.版式 === 'media-panel' && row.图文样式;
  const issues = [];
  const all = (selector, root = slide) => [...root.querySelectorAll(selector)];
  const box = element => element.getBoundingClientRect();
  function textBoxes(element) {
    const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
    const rects = [];
    while (walker.nextNode()) {
      if (!walker.currentNode.textContent.trim()) continue;
      const range = document.createRange();
      range.selectNodeContents(walker.currentNode);
      rects.push(...[...range.getClientRects()].filter(r => r.width && r.height));
    }
    return rects;
  }
  function outside(rect, frame) {
    return rect.left < frame.left-tolerance || rect.right > frame.right+tolerance ||
      rect.top < frame.top-tolerance || rect.bottom > frame.bottom+tolerance;
  }
  function intersect(a,b) {
    return Math.min(a.right,b.right)-Math.max(a.left,b.left)>tolerance &&
      Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>tolerance;
  }
  const midX = rect => (rect.left + rect.right) / 2;
  const midY = rect => (rect.top + rect.bottom) / 2;
  const near = (a, b) => Math.abs(a - b) <= tolerance;
  function levelPanels(elements) {
    if (elements.length < 2) return true;
    const [first, ...rest] = elements.map(box);
    return rest.every(rect => near(rect.width, first.width) && near(rect.height, first.height) && near(rect.top, first.top));
  }
  function separate(groups) {
    const sorted = groups.filter(Boolean).map(group => [group,textBoxes(group)]);
    for (const [i,[a,rects]] of sorted.entries()) {
      for (const [b,others] of sorted.slice(i+1)) {
        if (rects.some(r => others.some(s => intersect(r,s)))) {
          issues.push('文字相压「'+a.textContent.trim().slice(0,18)+'」与「'+b.textContent.trim().slice(0,18)+'」');
        }
      }
    }
  }
  const audit = deckContent.audit();
  issues.push(...audit.missingSlots.map(key => '缺少内容位置 '+key),...audit.overflow.map(key => '文字越界 '+key));
  for (const key of audit.lineWarnings) {
    const slot = deckContent.textNodes.get(key)?.slot;
    if (slot?.fontRole === 'art') issues.push('手写题签需要一行显示「'+slot.value+'」');
  }
  for (const element of all('h1,h2,h3,p,blockquote,figcaption,td,th,time,pre,.milestone-date')) {
    if (!element.closest('.sr-only') && textBoxes(element).some(rect => outside(rect,canvas))) {
      issues.push('文字超出画面「'+element.textContent.trim().slice(0,24)+'」');
    }
  }
  for (const element of all('.text-col,.result-list li,.media-copy,.phone-example figcaption,.quote-reading figure,.photo-notes li,.ratio-item,.milestone-card,.roadmap-stage,td,th')) {
    if (textBoxes(element).some(r => r.left<box(element).left-tolerance || r.right>box(element).right+tolerance)) {
      issues.push('文字超出本栏「'+element.textContent.trim().slice(0,24)+'」');
    }
  }
  separate(all('.lesson-title,.columns .text-col,.action-line'));
  separate(all('.adaptive-head,.media-copy,.media-grid figcaption,.phone-example figcaption'));
  const data = slide.querySelector('.value-table table,.quantitative-chart svg,.media-grid,.phones-row,.ratio-row,.quote-reading,.directory-grid,.roadmap-board');
  const header = slide.querySelector('.adaptive-head');
  const flow = slide.querySelector('[data-flow]');
  if (flow) {
    const labels = all('svg text', flow);
    if (flow.querySelectorAll('.act.on[aria-pressed=true]').length !== 1) issues.push('流程图应突出一个当前节点');
    if (flow.dataset.flow === 'steps') {
      const steps = all('.act',flow);
      if (steps.length !== row.里程碑.length || steps.some((node,i) => {
        const item = row.里程碑[i];
        return node.getAttribute('aria-label') !== item.时间+'，'+item.事件 ||
          node.querySelector('.number')?.textContent !== item.时间.match(/[0-9]+/)[0].padStart(2,'0');
      })) issues.push('步骤的编号或内容与清单不符');
    }
    for (const [i, label] of labels.entries()) {
      const bounds = box(label);
      if (outside(bounds, canvas)) issues.push('流程图文字越界「'+label.textContent+'」');
      if (all('h1, p', header).some(h => intersect(bounds, box(h))) ||
          labels.slice(i+1).some(other => intersect(bounds, box(other)))) {
        issues.push('流程图文字相压「'+label.textContent+'」');
      }
    }
  }
  if (data && header && intersect(box(header), box(data))) issues.push('标题与主体相压');
  separate(all('.result-intro,.result-list li'));
  if (row.版式 === 'video-playlist') {
    const groups = all('.film-row');
    const heading = slide.querySelector('.film-heading');
    const pager = slide.querySelector('.film-pager');
    const original = groups.find(group => !group.hidden);
    if (!original || !heading || all('.film-choice').length !== row.片单.length)
      issues.push('选片画面与片单不符');
    else {
      for (const group of groups) {
        groups.forEach(item => item.hidden = item !== group);
        const stills = all('.film-still', group);
        const labels = all('.film-caption', group);
        if (stills.some(el => {
          const r = box(el);
          const [w,h] = row.片单[Number(el.closest('[data-clip]').dataset.clip)].尺寸;
          const first = box(stills[0]);
          return outside(r,canvas) || intersect(r,box(heading)) || !near(r.top,first.top) ||
            !near(r.height,first.height) || Math.abs(r.width - r.height*w/h) > tolerance ||
            r.height < canvas.height * .22;
        })) issues.push('请核对视频封面的原片比例、高度和对齐');
        if (labels.some(el => textBoxes(el).some(r => outside(r,canvas) ||
            (pager && intersect(r,box(pager))))) || (pager && outside(box(pager),canvas)))
          issues.push('请缩短片名或观察点，为视频留出空间');
        separate(all('.film-heading h1,.film-heading .title-writer-note,.film-caption strong,.film-note,.film-caption time'));
      }
      groups.forEach(item => item.hidden = item !== original);
    }
  }
  if (row.版式 === 'semantic-title-card') {
    const heading = slide.querySelector('.semantic-keyword');
    const art = slide.querySelector('.semantic-icon img');
    if (!heading || !art?.naturalWidth || outside(box(art),canvas) ||
        textBoxes(heading).some(rect => rect.left < box(art).right-tolerance)) {
      issues.push('封面主题图须完整显示在标题左侧');
    }
  }
  if (row.英文副题 && ['semantic-title-card','chapter-break'].includes(row.版式)) {
    const heading = slide.querySelector('h1');
    const script = slide.querySelector('.semantic-subtitle.script-en,.chapter-teaser.is-script');
    if (!heading || script?.textContent !== row.英文副题 ||
        !getComputedStyle(script).fontFamily.includes('White Script') ||
        box(script).top < box(heading).bottom-tolerance) {
      issues.push('标题下方须显示手写英文字体的题签');
    }
  }
  if (row.英文副题 && (row.版式 === 'quote-pair' || restoredMedia === '引语对读')) {
    if (slide.querySelector('.adaptive-script-lead')?.textContent !== row.英文副题) {
      issues.push('引语的手写题签与清单不符');
    }
  }
  if (row.版式 === 'english-signoff' && slide.querySelector('.signoff-script')?.textContent !== row.落款) {
    issues.push('英文手写落款与清单不符');
  }
  if (restoredMedia === '界面讲解') {
    const art = box(slide.querySelector('.demo-main .crop'));
    const title = textBoxes(slide.querySelector('.editorial-head h1'));
    if (!title.length || title.some(r => r.bottom >= art.top || !near(midX(r),midX(art)))) {
      issues.push('界面标题未在图片正上方居中');
    }
    const features = all('.feature-row');
    if (features.some(el => box(el).left <= art.right)) issues.push('讲解文字与界面图相压');
    separate(all('.feature-row h2,.feature-row p'));
  }
  if (row.版式 === 'deliverable-list') {
    for (const [key,selector] of [['页尾','.result-foot'],['出处','.result-source']]) {
      const node = slide.querySelector(selector);
      if (row[key] && (node?.textContent !== row[key].trim() || !textBoxes(node).length)) {
        issues.push('纵向清单未显示原' + key);
      }
    }
    const labels = all('.result-index');
    if (labels.length !== row.成果.length || labels.some((el,i)=>Number(el.textContent) !== (row.起始序号 || 1)+i)) {
      issues.push('纵向清单编号与起始序号不符');
    }
  }
  if (row.版式 === 'point-summary' && row.页尾) {
    const foot = slide.querySelector('.point-summary-foot');
    if (foot?.textContent !== row.页尾) issues.push('收尾句与清单不符');
    if (foot?.childElementCount || (foot && getComputedStyle(foot).textDecorationLine !== 'none')) {
      issues.push('收尾句须使用统一字重且无下划线');
    }
    if (foot && [foot, ...all('*',foot)].some(el => getComputedStyle(el).color !== 'rgb(163, 49, 60)')) {
      issues.push('收尾句须整句使用暗红色');
    }
  }
  if (row.版式 === 'chapter-tabs') {
    const english = slide.querySelector('.directory-heading-en');
    const echo = slide.querySelector('.directory-heading-echo');
    if (row.标题.trim() === '目录') {
      if (english?.textContent !== 'CONTENTS' || echo?.textContent !== english.textContent ||
          echo.getAttribute('aria-hidden') !== 'true') issues.push('目录英文标题或背景字缺失');
    } else if (english || echo) {
      issues.push('自定义目录标题附带了多余的英文标题');
    }
    const strips = all('.directory-grid > .directory-strip');
    if (strips.length !== row.目录.length || strips.length > 4) issues.push('目录条数与清单不符');
    for (let start = 0; start < strips.length; start += 2) {
      const line = strips.slice(start, start + 2);
      const [left, right] = [box(line[0]).left, box(line.at(-1)).right];
      if (!near((left + right) / 2, midX(canvas)) || !levelPanels(line)) issues.push('同排目录条尺寸不齐或整体偏向一侧');
    }
    strips.forEach((strip, index) => {
      const item = row.目录[index];
      if (!item) return;
      const number = strip.querySelector('.directory-number');
      const title = strip.querySelector('h2');
      if (number?.textContent.trim() !== String((row.起始章号 || 1) + index).padStart(2, '0') ||
          title?.textContent !== item.标题) issues.push('目录章号或标题与清单不符');
      const details = [item.说明, ...(item.要点 || [])].filter(Boolean);
      if (all('p', strip).map(note => note.textContent).join('\n') !== details.join('\n')) issues.push('目录说明与清单不符');
      if (outside(box(strip), canvas) || textBoxes(strip).some(rect => outside(rect, box(strip)))) issues.push('目录条或文字越界');
      if (number && title && textBoxes(title).some(rect => intersect(rect, box(number)))) issues.push('目录文字压到章号');
      if (number) {
        const back = getComputedStyle(strip, '::before');
        const plate = getComputedStyle(number, '::before');
        const numberStyle = getComputedStyle(number);
        const hasLayer = style => !['none', 'normal'].includes(style.content) && style.position === 'absolute';
        const hasShadow = style => style.boxShadow !== 'none' || /drop-shadow/.test(style.filter);
        if (!hasLayer(back) || !hasLayer(plate) || plate.clipPath === 'none' ||
            (!hasShadow(plate) && !hasShadow(numberStyle)) ||
            (back.backgroundColor === plate.backgroundColor && back.backgroundImage === plate.backgroundImage)) {
          issues.push('目录缺少错层的底板与编号纸片');
        }
      }
      if (strips.slice(index + 1).some(other => intersect(box(strip), box(other)))) issues.push('目录条相压');
      const target = item.起页 && document.getElementById('slide-' + item.起页);
      if ((item.起页 && (!target || strip.hash !== '#' + target.id || strip.dataset.jumpPage !== target.dataset.slide)) ||
          (!item.起页 && strip.matches('a'))) issues.push('目录跳转与实际页码不符');
    });
  }
  if (row.版式 === 'phase-roadmap') {
    const stages = all('.roadmap-stage');
    const track = slide.querySelector('.roadmap-track path');
    if (stages.length !== row.阶段.length || (stages.length > 1) !== Boolean(track)) issues.push('路线节点数量与清单不符');
    const matrix = track?.getScreenCTM();
    function trackAt(x) {
      let low = 0;
      let high = track.getTotalLength();
      for (let iteration = 0; iteration < 18; iteration++) {
        const mid = (low + high) / 2;
        if (track.getPointAtLength(mid).matrixTransform(matrix).x < x) low = mid;
        else high = mid;
      }
      return track.getPointAtLength((low + high) / 2).matrixTransform(matrix);
    }
    let previous;
    for (const [index, stage] of stages.entries()) {
      const item = row.阶段[index];
      const node = stage.querySelector('.roadmap-node');
      if (!node || !item) {
        issues.push('路线缺少对应的阶段节点');
        continue;
      }
      const rect = box(node);
      const title = stage.querySelector('h2');
      if (node.textContent.trim() !== String((row.起始序号 || 1) + index).padStart(2, '0') ||
          title?.textContent !== item.标题) issues.push('阶段标题或序号与清单不符');
      const details = [item.说明, item.例子].filter(Boolean);
      if (all('p', stage).map(note => note.textContent).join('\n') !== details.join('\n') ||
          stage.classList.contains('is-key') !== (row.重点阶段 === index + 1)) issues.push('阶段说明或强调与清单不符');
      if (previous && (midX(previous) >= midX(rect) || midY(previous) <= midY(rect))) issues.push('路线节点的阅读方向不连贯');
      if (track) {
        const point = trackAt(midX(rect));
        if (!near(point.x, midX(rect)) || !near(point.y, midY(rect))) issues.push('路线没有经过节点中心');
      }
      if (outside(box(stage), canvas) || (title && intersect(rect, box(title)))) issues.push('路线节点或文字越界、相压');
      previous = rect;
    }
    separate(stages);
  }
  if (row.版式 === 'quote-pair' || restoredMedia === '引语对读') {
    const figures = all('.quote-reading figure');
    if (figures.length !== row.引语.length) issues.push('引语数量与清单不符');
    if (!levelPanels(figures)) issues.push('两段引语的纸卡不等大');
    const credits = all('.quote-reading figcaption');
    if (credits.some(credit => !near(box(credit).bottom, box(credits[0]).bottom))) issues.push('并排引语的出处底线不齐');
    const start = figures.length && box(figures[0].querySelector('blockquote')).top;
    figures.forEach((figure, index) => {
      const quote = figure.querySelector('blockquote'), credit = figure.querySelector('figcaption');
      const entry = row.引语[index];
      if (!entry || quote.textContent !== entry.原话 || (credit?.textContent || '') !== (entry.出处 || '')) issues.push('原话或出处与清单不符');
      if (Math.abs(box(quote).top - start) > tolerance) issues.push('并排引语起读线不齐');
      const opening = figure.querySelector('.quote-open'), closing = figure.querySelector('.quote-close');
      if (opening?.textContent !== '“' || closing?.textContent !== '”' ||
          [opening, closing].some(mark => mark?.getAttribute('aria-hidden') !== 'true' ||
            outside(box(mark), box(figure)))) {
        issues.push('引语卡的开合引号缺失或越界');
      } else if (box(opening).bottom > box(quote).top+tolerance || box(closing).top < box(quote).bottom-tolerance ||
                 midX(box(opening)) >= midX(box(figure)) || midX(box(closing)) <= midX(box(figure))) {
        issues.push('引号须位于引语卡左上与右下');
      }
      separate([quote,credit]);
    });
  }
  if (row.版式 === 'ratio-indicators') {
    const figures = all('.ratio-item');
    if (figures.length !== row.比例指标.length) issues.push('比例指标数量与清单不符');
    figures.forEach((figure,index) => {
      const item = row.比例指标[index], disc = figure.querySelector('.ratio-disc'), value = disc.querySelector('.ratio-value');
      const fraction = parseFloat(String(item.百分比).trim());
      if (parseFloat(disc.style.getPropertyValue('--portion')) !== fraction || parseFloat(value.textContent) !== fraction ||
          figure.querySelector('strong').textContent !== item.名称 || (figure.querySelector('p')?.textContent || '') !== (item.口径 || '')) {
        issues.push('百分比、圆环或口径与原值不符');
      }
      if (Math.abs(box(disc).width - box(disc).height) > tolerance || textBoxes(value).some(rect => outside(rect,box(disc)))) {
        issues.push('比例读数超出圆环');
      }
      if (figure.classList.contains('is-key') !== (row.重点指标 === item.名称)) issues.push('比例强调与清单不符');
      separate([value,figure.querySelector('figcaption')]);
    });
  }
  if (row.要点 && slide.querySelector('.photo-notes')) {
    const notes = all('.photo-notes li');
    if (all('.media-grid img').length !== 1 || notes.length !== row.要点.length) issues.push('主图或要点数量与清单不符');
    notes.forEach((element,index) => {
      const number = Number(element.querySelector('.note-index').textContent);
      if (number !== (row.起始要点 || 1) + index) issues.push('图旁要点的序号不连续');
    });
    separate([header,...notes,...all('.media-grid figcaption')]);
  }
  if (slide.querySelector('.milestone-board')) {
    const nodes = all('.milestone-item'), axis = box(slide.querySelector('.milestone-axis'));
    const board = box(slide.querySelector('.milestone-board')), heading = box(slide.querySelector('.sample-head'));
    if (intersect(heading,board) || outside(board,canvas)) issues.push('时间轴与标题相压或越界');
    nodes.forEach((node,index) => {
      const dot = box(node.querySelector('.milestone-dot'));
      if (Math.abs(dot.top + dot.height/2 - axis.top) > tolerance) issues.push('里程碑没有落在同一条时间线上');
      const marker = node.querySelector('.milestone-date'), detail = node.querySelector('.milestone-card');
      if (slide.matches('.milestone-cards') && [marker,detail].some(el => !near(midX(box(el)), midX(dot)))) {
        issues.push('里程碑的日期、圆点和卡片没有对齐');
      }
      const item = row.里程碑?.[index];
      if (item && (marker?.textContent !== item.时间 || detail.querySelector('p:not(.milestone-date)').textContent !== item.事件 ||
          (detail.querySelector('.milestone-value:not(.milestone-date)')?.textContent || '') !== (item.成果 || '') ||
          (detail.querySelector('.milestone-detail')?.textContent || '') !== (item.补充 || '') ||
          node.classList.contains('is-key') !== (index + 1 === row.重点节点))) issues.push('日期或编号、事件、说明或重点对应不符');
      if (row.节点类型 === '时长') {
        if (!detail.contains(marker) || all('.milestone-date',node).length !== 1) issues.push('时长须与动作同组');
        separate(all('p',detail));
      } else {
        separate([marker,detail]);
      }
    });
  }
  for (const figure of all('.phone-example')) {
    const player=figure.querySelector('img,video');
    const shell=figure.querySelector('.phone-frame');
    const caption=figure.querySelector('figcaption');
    if (!player || outside(box(shell),canvas) || !['contain','cover'].includes(getComputedStyle(player).objectFit)) {
      issues.push('手机中的素材尺寸或显示方式不合适');
    }
    if (caption && textBoxes(caption).some(r=>outside(r,box(figure)) || intersect(r,box(shell)))) issues.push('图注碰到手机边框');
  }
  const copy = slide.querySelector('.media-with-copy .media-copy');
  if (copy && header) {
    const scale = canvas.width / 1920;
    const gap = box(copy).top - box(header).bottom;
    if (Math.abs(box(copy).left - box(header).left) > tolerance || gap < 0 ||
        (!row.图文题记 && gap > 65 * scale)) {
      issues.push('图旁的标题与正文没有对齐或距离过大');
    }
    if (row.图文题记) {
      const signature = header.querySelector('.media-script-note');
      const title = header.querySelector('h1');
      const image = slide.querySelector('.media-window');
      if (!signature || signature.textContent !== row.图文题记) issues.push('手写题记应在标题组');
      if (signature && title) separate([title,signature]);
      if (copy.textContent && image && !near(box(copy).bottom,box(image).bottom)) {
        issues.push('正文底边没有对齐图片底边');
      }
    }
  }
  for (const figure of all('.media-grid figure')) {
    const image = figure.querySelector('img');
    const frame = box(figure.querySelector('.media-window'));
    const caption = figure.querySelector('figcaption');
    if (!(frame.width>0 && frame.height>0 && image.naturalWidth>0)) issues.push('没有可见图片空间');
    if (caption && textBoxes(caption).some(r => outside(r,box(figure)) || intersect(frame,r))) issues.push('图注超出本图区域');
  }
  if (row.版式 === 'manuscript-gallery' || restoredMedia === '手稿相纸') {
    const title = slide.querySelector('.editorial-head');
    const signature = slide.querySelector('.manuscript-signature');
    const cards = slide.querySelector('.paper-gallery');
    if ((signature?.textContent || '') !== (row.手写尾题 || '').trim()) issues.push('手写题记与内容不符');
    separate([title,slide.querySelector('.head-summary'),cards]);
    if (signature && (outside(box(signature),canvas) || box(signature).bottom >= box(cards).top)) {
      issues.push('英文题记越界或压到手稿');
    }
    if (restoredMedia && (all('.paper-gallery .paper-card').length !== 3 ||
        all('.paper-gallery .paper-card').some(card => outside(box(card),canvas)))) {
      issues.push('手稿相纸的卡片数量或位置不符');
    }
  }
  if ((row.版式 === 'featured-project' || restoredMedia === '项目成果') && slide.querySelector('.project-layout')) {
    const title = box(slide.querySelector('.sample-head'));
    const results = box(slide.querySelector('.project-results'));
    if (results.top <= title.bottom || results.top-title.bottom > canvas.height*.12 ||
        Math.abs(results.left-title.left)>tolerance) issues.push('项目标题需要和数据同列，并保留适度间距');
    if (restoredMedia) {
      const devices = all('.project-device .sample-phone').map(box);
      if (devices.length !== 3 || devices.some(device => outside(device,canvas) || intersect(device,results)) ||
          devices[1].height <= Math.max(devices[0].height,devices[2].height)) {
        issues.push('项目成果的三个手机画面应靠右排列，中间画面突出');
      }
    }
  }
  if (restoredMedia === '手稿引文') {
    const paper = box(slide.querySelector('.quote-manuscript'));
    const quote = box(slide.querySelector('.type-quote'));
    if (paper.right >= quote.left || !near(midY(paper),midY(quote)) || outside(paper,canvas)) {
      issues.push('手稿和引文应分列并垂直居中');
    }
  }
  if (restoredMedia === '参考到成品') {
    const reference = box(slide.querySelector('.reference-print'));
    const result = box(slide.querySelector('.result-print'));
    const prompt = box(slide.querySelector('.prompt-panel'));
    const arrow = slide.querySelector('.reference-arrow path');
    if (reference.right >= result.left || result.right >= prompt.left || result.height <= reference.height ||
        [reference,result,prompt].some(group => outside(group,canvas)) || !arrow?.getTotalLength()) {
      issues.push('参考到成品需保留从小参考图到大成品、再到说明的读序');
    }
  }
  if (restoredMedia === '作品墙') {
    const grid = box(slide.querySelector('.work-grid'));
    const summary = box(slide.querySelector('.works-summary'));
    const works = all('.work-item .sample-phone');
    if (works.length !== 8 || !levelPanels(works) || summary.bottom >= grid.top || outside(grid,canvas)) {
      issues.push('作品墙需要在总览下方等高展示八件作品');
    }
  }
  if (row.版式 === 'notes-to-book' && slide.querySelector('.book-copy')) {
    const cover = box(slide.querySelector('.book-material'));
    const coverTitle = box(slide.querySelector('.book-heading'));
    const contents = box(slide.querySelector('.book-copy'));
    if (outside(coverTitle,cover) || intersect(cover,contents)) issues.push('书封文字越出封面或书封碰到右栏');
    separate([slide.querySelector('.editorial-head'),...all('.production-list li')]);
  }
  const table = slide.querySelector('.value-table table');
  if (table) {
    if ([...table.tHead.rows[0].cells].map(th => th.textContent).join('\n') !== row.表头.join('\n')) {
      issues.push('表头或单位与清单不一致');
    }
    const tableText = [...all('.adaptive-head :is(h1,p)'), ...all('caption,th,td',table)];
    if (tableText.some(element => getComputedStyle(element).textAlign !== 'center') ||
        all('.table-answer',table).some(answer => !near(midX(box(answer)), midX(box(answer.closest('td,th')))))) {
      issues.push('表格标题、表头、读数或状态未居中');
    }
    const focus = row.表头.indexOf(row.重点列);
    for (const tr of table.rows) {
      for (const cell of tr.cells) {
        if (cell.classList.contains('column-focus') !== (cell.cellIndex===focus)) issues.push('重点列与清单不一致');
      }
    }
    if ([...table.tBodies[0].rows].some(tr=>tr.cells[0].scope!=='row')) issues.push('行名缺少明确的标识');
    const cells = [...table.tBodies[0].rows].map(tr => [...tr.cells].map(td => td.textContent));
    const original = row.tableText;
    function sameCell(value, text) {
      if (typeof value === 'number') return text !== '' && Number(text) === value;
      return text === (value ?? '');
    }
    if (cells.length !== original.length || cells.some((record, i) =>
      record.length !== original[i].length || record.some((text, j) => !sameCell(original[i][j], text)))) {
      issues.push('表格读数与清单不一致');
    }
  }
  const canvasChart = slide.querySelector('.interactive-canvas');
  if (canvasChart) {
    const plot = canvasChart.querySelector('.chart-interactive svg');
    const title = canvasChart.querySelector('h1');
    const tag = canvasChart.querySelector('.title-writer-note');
    const labels = all('.chart-interactive text').filter(node => node.textContent.trim());
    if (!plot || !title || !labels.length) issues.push('互动图表缺少标题或数据');
    if (row.图形 !== '前后对照' && (tag || title?.hasAttribute('data-handwritten-title') ||
        canvasChart.querySelector('.adaptive-head p'))) issues.push('此构图只放主标题');
    if (row.图形 === '前后对照' && (tag?.textContent || '') !== (row.手写尾题 || '').trim())
      issues.push('前后对照的手写尾题与清单不符');
    if (['分组走势','构成对比'].includes(row.图形) && title &&
        (!near(midX(box(title)),midX(canvas)) || getComputedStyle(title).textAlign !== 'center'))
      issues.push('分组走势和构成对比的标题应居中');
    if (title && row.图形 === '百格占比' && box(title).right > midX(canvas))
      issues.push('百格占比的标题应留在左栏');
    for (const [i, el] of labels.entries()) {
      const r = box(el);
      if (outside(r,canvas) || [title,tag].some(node => node && intersect(r,box(node))) ||
          labels.slice(i+1).some(other => intersect(r,box(other))))
        issues.push('图表文字越界或相压「'+el.textContent+'」');
    }
    if (tag && outside(box(tag),canvas)) issues.push('请缩短手写尾题');
  }
  const svg = slide.querySelector('.quantitative-chart svg');
  if (svg) {
    const ticks = all('.axis-label',svg);
    const a = {v:Number(ticks[0].textContent),y:Number(ticks[0].getAttribute('y'))};
    const b = {v:Number(ticks.at(-1).textContent),y:Number(ticks.at(-1).getAttribute('y'))};
    const y = v => a.y + (v-a.v)/(b.v-a.v)*(b.y-a.y);
    const marks = all('[data-value]',svg);
    if (marks.length!==row.系列.length*row.类别.length) issues.push('缺少图表读数');
    for (const mark of marks) {
      const value = row.系列[Number(mark.dataset.series)].数值[Number(mark.dataset.category)];
      const position = y(value), zero = y(0);
      const mismatch = mark.matches('circle')
        ? Math.abs(Number(mark.getAttribute('cy'))-position)>.1
        : Math.abs(Number(mark.getAttribute('height'))-Math.abs(position-zero))>.1 ||
          Math.abs(Number(mark.getAttribute('y'))-Math.min(zero,position))>.1;
      if (mismatch || Number(mark.dataset.value)!==value) issues.push('图形位置或标值不符 '+value);
    }
    const labels=all('text',svg).filter(el => el.getBoundingClientRect().width);
    for (let i=0;i<labels.length;i++) {
      if (labels.slice(i+1).some(el => intersect(box(labels[i]),box(el)))) issues.push('坐标标签相压「'+labels[i].textContent+'」');
    }
  }
  return [...new Set(issues)];
}

const handwritten = [
  '[data-type-role="art"]', '.script-en', '.chapter-teaser.is-script', '.media-script-note', '.adaptive-script-lead',
  '.manuscript-signature', '.title-writer-note', '.signoff-script',
].join(',');

async function checkArtFonts(page, cdp) {
  const expected = await page.locator('.slide.active').evaluate((slide, handwritten) => {
    return {
      words: [...slide.querySelectorAll(handwritten)].map(el => el.getClientRects().length ? el.textContent.trim() : ''),
      tail: slide.querySelector('h1[data-handwritten-title]')?.dataset.handwrittenTitle,
      footer: slide.querySelector('.point-summary-foot')?.textContent.trim(),
    };
  }, handwritten);
  if (!expected.words.some(Boolean) && !expected.tail && !expected.footer) return [];
  const {root} = await cdp.send('DOM.getDocument');
  const {nodeId} = await cdp.send('DOM.querySelector', {nodeId:root.nodeId, selector:'.slide.active'});
  const issues = [];
  async function verify(nodeId, label, font, wholeText=true) {
    const used = nodeId ? (await cdp.send('CSS.getPlatformFontsForNode', {nodeId})).fonts : [];
    const glyphs = used.filter(entry => entry.glyphCount > 0);
    const matches = entry => font.test(entry.familyName + entry.postScriptName);
    if (!glyphs.length || !(wholeText ? glyphs.every(matches) : glyphs.some(matches))) {
      issues.push(`「${label}」实际字体与设计规范不符`);
    }
  }
  if (expected.words.some(Boolean)) {
    const {nodeIds} = await cdp.send('DOM.querySelectorAll', {nodeId, selector:handwritten});
    for (const [index, word] of expected.words.entries()) {
      if (word) await verify(nodeIds[index], word, /Cherolina/i);
    }
  }
  if (expected.tail) {
    const heading = await cdp.send('DOM.querySelector', {nodeId, selector:'h1[data-handwritten-title]'});
    const {node} = await cdp.send('DOM.describeNode', heading);
    const tail = node.pseudoElements?.find(el => el.pseudoType === 'after');
    await verify(tail?.nodeId, expected.tail, /Cherolina/i);
  }
  if (expected.footer) {
    const footer = await cdp.send('DOM.querySelector', {nodeId, selector:'.point-summary-foot'});
    await verify(footer.nodeId, expected.footer, /HouZun/i, false);
  }
  return issues;
}

async function main() {
  if (!process.argv[2]) throw Error('用法：node check_layout.cjs 成品目录 [截图目录]');
  const chromium = require('./browser.cjs')(require);
  const folder = path.resolve(process.argv[2]);
  const proof = process.argv[3] && path.resolve(process.argv[3]);
  if (proof) await fs.mkdir(proof,{recursive:true});
  const source = await fs.readFile(path.join(folder,'brief.json'),'utf8');
  const rows = JSON.parse(source).页面;
  // Keep the original numeric spelling for printed cells, including 0.0 and long integers.
  const printed = JSON.parse(source, (key, value, context) =>
    typeof value === 'number' ? context?.source ?? value : value).页面;
  const browser = await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']});
  const failures = [];
  try {
    const ctx = await browser.newContext({deviceScaleFactor:1,reducedMotion:'reduce'});
    await ctx.route(/^https?:/, route => { failures.push('外部请求 '+route.request().url()); return route.abort(); });
    const page = await ctx.newPage();
    page.on('pageerror',error => failures.push(error.message));
    const cdp = await ctx.newCDPSession(page);
    await cdp.send('DOM.enable');
    await cdp.send('CSS.enable');
    for (const size of [{width:1920,height:1080},{width:960,height:720}]) {
      await page.setViewportSize(size);
      await page.goto(pathToFileURL(path.join(folder,'index.html')).href+'?motion=off');
      await page.waitForFunction(() => document.documentElement.dataset.fontsReady==='true');
      if (await page.locator('.slide').count()!==rows.length) throw Error('成品页数与清单不符');
      for (const [i,row] of rows.entries()) {
        await page.evaluate(n => deckMotion.goTo(n,{instant:true}),i+1);
        await page.locator('.slide.active img').evaluateAll(images => Promise.all(images.map(im => im.decode())));
        const issues = await page.evaluate(measure,{...row,tableText:printed[i].行});
        issues.push(...await checkArtFonts(page, cdp));
        failures.push(...issues.map(s => size.width+'px 第 '+(i+1)+' 页 '+row.标识+' · '+s));
        if (proof && size.width===1920) {
          await page.screenshot({path:path.join(proof,String(i+1).padStart(2,'0')+'.jpg'),type:'jpeg',quality:80});
        }
      }
    }
  } finally { await browser.close(); }
  if (failures.length) throw Error(failures.join('\n'));
  console.log(rows.length+' 页已在 1920×1080 和 960×720 离线播放并完成排版检查。');
}

main().catch(error => {console.error(error.message); process.exitCode=1;});

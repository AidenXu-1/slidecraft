function attachCoursePlaylists(data, slides) {
  const controllers = new Map();
  for (const page of data.pages) {
    if (!page.playlist) continue;
    const slide = slides[page.number - 1];
    const layout = slide.querySelector('.film-layout');
    const screen = slide.querySelector('.film-screen');
    const close = screen.querySelector('.film-close');
    const template = screen.querySelector('.course-media');
    const choices = [...layout.querySelectorAll('[data-clip]')];
    const groups = [...layout.querySelectorAll('.film-row')];
    const pager = layout.querySelector('.film-pager');
    const playlist = page.playlist;
    let group = 0;
    let selected = -1;
    let media = null;
    let outgoing = null;
    let suspended = true;
    template.remove();
    screen.hidden = false;
    screen.inert = true;

    // Longer captions take space from the frame without changing its proportions.
    function fitProgram() {
      if (suspended || layout.hasAttribute('data-portrait')) return;
      const heading = layout.querySelector('.film-heading');
      const program = layout.querySelector('.film-program');
      const available = layout.clientHeight - heading.offsetHeight - parseFloat(getComputedStyle(layout).rowGap);
      for (const row of groups) {
        groups[group].hidden = true;
        row.hidden = false;
        row.style.removeProperty('--fit-height');
        const excess = program.offsetHeight - available;
        if (excess > 0) {
          const height = parseFloat(row.style.getPropertyValue('--height'));
          row.style.setProperty('--fit-height', Math.max(120, height - excess - 1) + 'px');
        }
        row.hidden = true;
      }
      groups[group].hidden = false;
    }
    typefacesReady.then(fitProgram);

    function fade(element, from, to, milliseconds) {
      const mode = document.documentElement.dataset.motionMode;
      if (mode === 'off' || !element.animate) return Promise.resolve();
      const duration = mode === 'reduced' ? 90 : milliseconds;
      const animation = element.animate([{opacity:from}, {opacity:to}], {
        duration, easing: 'ease-in-out', fill: 'backwards'
      });
      return animation.finished.catch(() => {});
    }

    function showGroup(index) {
      if (index === group || !groups[index]) return;
      groups[group].hidden = true;
      group = index;
      groups[group].hidden = false;
      pager.querySelector('span').textContent = (group + 1) + ' / ' + groups.length;
      const buttons = pager.querySelectorAll('button');
      buttons[0].disabled = group === 0;
      buttons[1].disabled = group === groups.length - 1;
      fade(groups[group], 0, 1, 190);
    }

    function showClip(index) {
      if (suspended || !playlist[index]) return;
      const clip = playlist[index];
      const entering = screen.inert;
      const previous = media;
      previous?.querySelector('video').pause();
      outgoing?.remove();
      outgoing = null;
      selected = index;
      showGroup(groups.indexOf(choices[index].closest('.film-row')));
      choices.forEach((choice, i) => choice.setAttribute('aria-current', String(i === index)));

      // Keep the paused frame during a switch. Only the incoming video can play.
      media = template.cloneNode(true);
      const video = media.querySelector('video');
      const fallback = media.querySelector('.course-video-fallback');
      const source = media.querySelector('[data-source-link]');
      function sizePlayer(width, height) {
        media.style.setProperty('--media-ratio', width / height);
        media.toggleAttribute('data-portrait', width < height);
      }
      sizePlayer(...clip.size);
      media.querySelector('strong').textContent = clip.title;
      media.querySelector('.course-focus').textContent = clip.focus;
      media.querySelector('[data-excerpt]').hidden = !clip.excerpt;
      source.hidden = !clip.source;
      if (clip.source) source.href = clip.source;
      video.setAttribute('aria-label', clip.title);
      video.poster = clip.poster;
      video.addEventListener('loadedmetadata', () => {
        if (media?.querySelector('video') !== video) return;
        if (video.videoWidth && video.videoHeight) {
          sizePlayer(video.videoWidth, video.videoHeight);
        }
        if (Number.isFinite(video.duration)) {
          const seconds = Math.floor(video.duration);
          choices[index].querySelector('time').textContent =
            Math.floor(seconds / 60) + ':' + String(seconds % 60).padStart(2, '0');
        }
      });
      video.addEventListener('error', () => {
        video.hidden = true;
        fallback.querySelector('img').src = clip.poster;
        fallback.hidden = false;
      });
      if (previous) {
        if (entering) {
          previous.remove();
        } else {
          outgoing = previous;
          previous.inert = true;
          previous.querySelectorAll('[id]').forEach(node => node.removeAttribute('id'));
          previous.classList.add('film-outgoing');
          fade(previous, 1, 0, 175).then(() => {
            previous.remove();
            if (outgoing === previous) outgoing = null;
          });
        }
      }
      screen.append(media);
      if (entering) {
        layout.inert = true;
        screen.inert = false;
        screen.classList.add('is-open');
        close.focus({preventScroll: true});
      } else {
        fade(media, 0, 1, 220);
      }
      video.src = clip.src;
      // A browser may require a second gesture. Keep native playback controls available.
      video.play().catch(() => {});
    }

    function dismiss(restoreFocus) {
      if (screen.inert) return;
      media.querySelector('video').pause();
      outgoing?.remove();
      outgoing = null;
      screen.classList.remove('is-open');
      screen.inert = true;
      layout.inert = false;
      if (restoreFocus) choices[selected].focus({preventScroll:true});
    }

    function pause() {
      suspended = true;
      dismiss(false);
    }

    choices.forEach((button, index) => {
      const clip = playlist[index];
      button.setAttribute('aria-label', '播放' + clip.title + '，' + clip.focus);
      button.addEventListener('click', () => showClip(index));
    });
    if (pager) {
      const [back, next] = pager.querySelectorAll('button');
      back.addEventListener('click', () => showGroup(group - 1));
      next.addEventListener('click', () => showGroup(group + 1));
    }
    close.addEventListener('click', () => dismiss(true));
    screen.addEventListener('click', event => {
      event.stopPropagation();
      if (event.target === screen) dismiss(true);
    });
    screen.addEventListener('keydown', event => {
      if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey) return;
      if (event.key === 'Escape' && !document.fullscreenElement?.matches('video')) {
        event.preventDefault();
        dismiss(true);
      } else if (playlist.length > 1 && !event.target.closest('video') &&
                 (event.key === 'ArrowLeft' || event.key === 'ArrowRight')) {
        event.preventDefault();
        if (!event.repeat) move(event.key === 'ArrowLeft' ? -1 : 1);
      }
    });
    function move(delta) {
      showClip((selected + delta + playlist.length) % playlist.length);
    }
    screen.querySelector('.film-back')?.addEventListener('click', () => move(-1));
    screen.querySelector('.film-next')?.addEventListener('click', () => move(1));
    controllers.set(slide, {pause, activate() { suspended = false; fitProgram(); }});
  }
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) document.querySelectorAll('.slide.active .film-screen video').forEach(v => v.pause());
  });
  return controllers;
}

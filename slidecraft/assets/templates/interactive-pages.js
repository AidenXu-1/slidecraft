(() => {
  // The inputs stay native for keyboard and assistive controls. Pointer motion
  // follows the full visual track so its divider stays directly under a finger.
  function followPointer(range, update) {
    function follow(event) {
      const bounds = range.getBoundingClientRect();
      if (!bounds.width) return;
      const fraction = Math.max(0, Math.min(1, (event.clientX - bounds.left) / bounds.width));
      range.value = Math.round(Number(range.min) + fraction * (Number(range.max) - Number(range.min)));
      update();
    }
    range.addEventListener('input', update);
    range.addEventListener('pointerdown', event => {
      if (range.disabled || !event.isPrimary || event.button !== 0) return;
      event.preventDefault();
      range.focus({preventScroll: true});
      range.setPointerCapture(event.pointerId);
      follow(event);
    });
    range.addEventListener('pointermove', event => {
      if (range.hasPointerCapture(event.pointerId)) follow(event);
    });
    range.addEventListener('pointerup', event => {
      if (range.hasPointerCapture(event.pointerId)) follow(event);
    });
  }

  function reading(slide) {
    const image = slide.querySelector('.interact-manuscript img');
    const controls = [...slide.querySelectorAll('[data-reading]')];
    const details = [...slide.querySelectorAll('[data-reading-detail]')];
    function matchImage() {
      if (image.naturalWidth && image.naturalHeight) {
        image.parentElement.style.setProperty('--original-ratio', image.naturalWidth / image.naturalHeight);
      }
    }
    image.addEventListener('load', matchImage);
    matchImage();
    function select(index) {
      for (const control of controls) {
        control.setAttribute('aria-pressed', String(control.dataset.reading === index));
      }
      for (const detail of details) {
        detail.setAttribute('aria-hidden', String(detail.dataset.readingDetail !== index));
      }
    }
    for (const control of controls) {
      control.addEventListener('click', () => select(control.dataset.reading));
    }
  }

  function comparison(slide) {
    const figure = slide.querySelector('.interact-comparison');
    const range = figure.querySelector('.interact-divider');
    const before = figure.querySelector('.interact-before-label');
    const after = figure.querySelector('.interact-after-label');
    const divider = figure.querySelector('.interact-split');
    const presets = [...slide.querySelectorAll('[data-split]')];
    function update() {
      const split = Number(range.value);
      figure.style.setProperty('--split', split + '%');
      before.hidden = split < 13;
      after.hidden = split > 87;
      divider.classList.toggle('at-edge', split === 0 || split === 100);
      range.setAttribute('aria-valuetext', '左侧原图占 ' + split + '%');
      for (const preset of presets) {
        preset.setAttribute('aria-pressed', String(Number(preset.dataset.split) === split));
      }
    }
    followPointer(range, () => {
      figure.classList.remove('is-preset');
      update();
    });
    for (const preset of presets) {
      preset.addEventListener('click', () => {
        figure.classList.add('is-preset');
        range.value = preset.dataset.split;
        update();
      });
    }
    update();
  }

  function time(seconds) {
    const whole = Math.max(0, Math.floor(seconds || 0));
    return Math.floor(whole / 60) + ':' + String(whole % 60).padStart(2, '0');
  }

  function listening(slide) {
    const tracks = [...slide.querySelectorAll('.interact-track')];
    const player = tracks.map(track => track.querySelector('audio'));
    const error = slide.querySelector('.interact-audio-error');
    let requested = null;
    slide.addEventListener('slidecraft:leave', () => {
      requested = null;
      player.forEach(audio => audio.pause());
    });
    for (const [index, track] of tracks.entries()) {
      const audio = player[index];
      const button = track.querySelector('.interact-play');
      const range = track.querySelector('.interact-seek');
      const label = track.querySelector('h2').textContent;
      const meter = track.querySelector('.interact-wave-control');
      const bars = [...meter.querySelectorAll('i')];
      const elapsed = track.querySelector('.interact-elapsed');
      let frame = 0;
      const duration = () => Number.isFinite(audio.duration) ? audio.duration : 0;

      function update() {
        const length = duration();
        const played = length ? audio.currentTime / length : 0;
        const playing = !audio.paused && !audio.ended;
        const clock = time(audio.currentTime) + ' / ' + (length ? time(length) : '–:––');
        track.classList.toggle('playing', playing);
        button.setAttribute('aria-pressed', String(playing));
        button.setAttribute('aria-label', (playing ? '暂停 ' : '播放 ') + label);
        range.disabled = !length;
        range.value = Math.round(played * 1000);
        range.setAttribute('aria-valuetext', clock);
        elapsed.textContent = clock;
        meter.style.setProperty('--played', played * 100 + '%');
        bars.forEach((bar, i) => bar.classList.toggle('played', (i + .5) / bars.length <= played));
      }

      function animate() {
        update();
        frame = audio.paused || audio.ended ? 0 : requestAnimationFrame(animate);
      }

      button.addEventListener('click', async () => {
        if (requested === audio && !audio.paused) {
          requested = null;
          audio.pause();
          return;
        }
        requested = audio;
        player.forEach(other => { if (other !== audio) other.pause(); });
        error.hidden = true;
        if (audio.ended) audio.currentTime = 0;
        try {
          await audio.play();
          if (requested !== audio) audio.pause();
        } catch {
          if (requested !== audio) return;
          requested = null;
          error.textContent = '无法播放「' + label + '」。';
          error.hidden = false;
        }
      });
      followPointer(range, () => {
        if (duration()) audio.currentTime = Number(range.value) / 1000 * duration();
      });
      audio.addEventListener('play', () => {
        if (requested !== audio) { audio.pause(); return; }
        if (!frame) animate();
      });
      for (const name of ['loadedmetadata', 'durationchange', 'timeupdate', 'pause', 'ended', 'seeking']) {
        audio.addEventListener(name, update);
      }
      update();
    }
  }

  document.querySelectorAll('.slide.close-read').forEach(reading);
  document.querySelectorAll('.slide.image-compare').forEach(comparison);
  document.querySelectorAll('.slide.audio-compare').forEach(listening);
})();

// Handle the stop before the slide's background click handler. Keep arrow keys for page turns.
for (const diagram of document.querySelectorAll('[data-flow]')) {
  const choices = diagram.querySelectorAll('.act');
  function choose(event) {
    const target = event.target.closest('.act');
    if (!target || event.ctrlKey || event.metaKey || event.altKey) return;
    if (event.type === 'keydown' && !['Enter', ' '].includes(event.key)) return;
    event.preventDefault();
    for (const item of choices) {
      item.classList.toggle('on', item === target);
      item.setAttribute('aria-pressed', String(item === target));
    }
  }
  diagram.addEventListener('click', choose);
  diagram.addEventListener('keydown', choose);
}

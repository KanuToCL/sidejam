'use strict';
// The textarea is the source of truth for both Live and Takes.
(() => {
  const field = $('#style');
  const styles = styleBanks.flatMap(bank => bank.styles.map(([name, ...lines]) => ({
    name, bank: bank.name,
    variations: lines.flatMap(line => bank.textures.map(t => [name, line, t].join(', ')))
  })));
  const previous = [];
  let bag = [], current = styles[0], detail = current.variations[0], rich = true;

  function pick(items) {
    return items[Math.floor(Math.random() * items.length)];
  }
  function remember() {
    previous.push({current, detail, rich, text:field.value, bag:[...bag]});
    if (previous.length > 64) previous.shift();
  }
  function fitText() {
    field.classList.toggle('long', field.value.length > 28);
    field.rows = 1;
    const line = parseFloat(getComputedStyle(field).lineHeight);
    field.rows = Math.min(3, Math.round(field.scrollHeight / line) || 1);
    field.scrollTop = 0;
  }
  function sync() {
    $('#undoStyle').hidden = !previous.length;
    $('#varyStyle').hidden = !current;
    for (const [button, flag] of [[$('#shortStyle'), !rich], [$('#richStyle'), rich]]) {
      button.classList.toggle('selected', flag);
      button.setAttribute('aria-pressed', String(flag));
    }
    if (current) field.value = rich ? detail : current.name;
    fitText();
  }
  function use(style, variation, expanded = rich) {
    remember();
    current = style;
    detail = variation;
    rich = expanded;
    sync();
  }
  function vary() {
    if (current) use(current, pick(current.variations.filter(v => v !== detail)), true);
  }
  function roll() {
    if (!bag.length) bag = [...styles];
    const choices = bag.filter(style => style !== current);
    if (!choices.length) {
      bag = [];
      return roll();
    }
    const next = pick(choices);
    use(next, pick(next.variations));
    bag.splice(bag.indexOf(next), 1);
  }
  $('#random').onclick = e => (e.shiftKey && current) ? vary() : roll();
  $('#varyStyle').onclick = vary;
  $('#undoStyle').onclick = () => {
    if (!previous.length) return;
    const last = previous.pop();
    ({current, detail, rich, bag} = last);
    field.value = last.text;
    sync();
  };
  $('#shortStyle').onclick = () => {rich=false;sync()};
  $('#richStyle').onclick = () => {rich=true;sync()};
  field.oninput = () => {
    current = null;
    $('#varyStyle').hidden = true;
    const top = field.scrollTop;
    fitText();
    field.scrollTop = top;
  };
  // The prompt is a single CLI argument; wrapping is purely visual.
  field.onkeydown = e => {
    if (e.key==='Enter') {e.preventDefault();field.blur()}
  };
  const filter = $('#styleBank'), search = $('#findStyle'), list = $('#styleList');
  filter.add(new Option('All genres ('+styles.length+')',''));
  styleBanks.forEach(b => filter.add(new Option(b.name,b.name)));
  function browse() {
    list.replaceChildren();
    const query = search.value.toLowerCase().trim();
    for (const [index, style] of styles.entries()) {
      if (filter.value && filter.value!==style.bank) continue;
      const preferred = style===current ? detail : style.variations[index % style.variations.length];
      const matches = text => text.toLowerCase().includes(query);
      const sample = matches(preferred) ? preferred : style.variations.find(matches);
      if (!sample) continue;
      const row = document.createElement('button');
      row.textContent = style.name;
      row.classList.toggle('selected',style===current);
      const tags = document.createElement('small');
      tags.textContent = sample.slice(style.name.length + 2);
      row.append(tags);
      row.onclick = () => {use(style,sample);hidePanel()};
      list.append(row);
    }
    if (!list.childElementCount) list.textContent = 'No matches. Try another sound or genre.';
    list.scrollTop=0;
  }
  filter.onchange = search.oninput = browse;
  $('[data-open="presets"]').onclick = () => {
    panel('presets');
    search.value = filter.value = '';
    browse();
    search.focus();
  };
  sync();
  document.fonts.ready.then(fitText);
  window.addEventListener('resize',fitText);
})();

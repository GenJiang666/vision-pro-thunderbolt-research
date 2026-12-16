'use strict';
const search = document.querySelector('#search');
const rows = [...document.querySelectorAll('.entry-row')];
const summary = document.querySelector('#summary');
const originalSummary = summary.textContent;
search.addEventListener('input', () => {
  const query = search.value.trim().toLocaleLowerCase();
  let visible = 0;
  for (const row of rows) {
    row.hidden = !row.dataset.name.toLocaleLowerCase().includes(query);
    if (!row.hidden) visible += 1;
  }
  summary.textContent = query ? `${visible} matching items` : originalSummary;
  document.querySelector('#no-results').hidden = !query || visible !== 0;
});

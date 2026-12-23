// Run on ONE open advert page of immobiliare.it or casa.it. Prints @@adv url|flags|length|the words that raised each flag
(() => {
  const n = document.getElementById('__NEXT_DATA__'); let t = '', cat = '';
  if (location.host.includes('immobiliare')) {
    const re = JSON.parse(n.textContent).props.pageProps.detailData?.realEstate || {}, p = (re.properties || [])[0] || {};
    cat = p.category?.name || ''; t = [re.title, p.caption, p.description, p.defaultDescription, p.typologyValue].filter(Boolean).join(' . ');
  } else {
    const b = document.body.innerText, i = b.search(/\nDescrizione\s*\n/i); t = document.title + ' . ' + (i < 0 ? '' : b.slice(i, i + 5000).split(/\n(?:Caratteristiche|Mappa|Posizione|Calcola)/)[0]);
  }
  t = t.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
  const R = { auction: /\basta\b|\baste\b|all'asta|offerta minima|tribunale|esecuzione immobiliare/i, bare: /nuda[\s-]+propriet|usufrutt/i, sold: /\bvendut[oa]\b/i,
    occupied: /inquilin|affittat[oa]|locat[oa]\b|occupat[oa]|contratto di locazione|contratto in corso/i, investment: /a reddito|investiment/i,
    notHome: /\b[CD]\s?\/\s?\d\b|laboratorio|uso ufficio|allo stato grezzo|cambio (?:di )?destinazione/i };
  const f = [], s = [];
  for (const k in R) { const m = R[k].exec(t); if (m) { f.push(k); s.push(k + ': ' + t.slice(Math.max(0, m.index - 60), m.index + 70)); } }
  return '@@adv ' + location.origin + location.pathname + '|' + f.join(',') + '|' + t.length + '|' + cat + ' ' + s.join(' ~ ').replace(/\|/g, '/');
})()

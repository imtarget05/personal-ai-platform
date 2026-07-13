// Proof gallery mini preview + modal for Shipyard lanes (vanilla JS)
window._proofGallery = (() => {
  const CAP = 8;
  const proofCache = new Map();

  function proofUrl(n, slug, g, img) {
    return `/proof/${n}/${encodeURIComponent(slug)}/${encodeURIComponent(g)}/${encodeURIComponent(img)}`;
  }

  async function openProof(n, base) {
    const modal = document.getElementById('proof-gallery');
    const title = document.getElementById('pg-title');
    const box = document.getElementById('pg-content');
    if (!modal) return;
    title.textContent = `Lane ${n} · Proof gallery`;
    modal.style.display = 'block';
    box.innerHTML = '<div class="dash-item"><span>Đang tải…</span></div>';
    try {
      const r = await fetch(`${base}/api/proof/${n}`, { signal: AbortSignal.timeout(4000) });
      const d = await r.json();
      proofCache.set(n, d);
      renderProofModal(n, base, d);
    } catch (e) {
      box.innerHTML = '<div class="dash-item"><span>Không tải được proof</span></div>';
    }
  }

  function renderProofModal(n, base, d) {
    const box = document.getElementById('pg-content');
    const features = d.features || [];
    const cur = d.current || (features[0] && features[0].slug);
    const f = features.find((x) => x.slug === cur) || {};
    const groups = f.groups || {};
    const hasShots = !!Object.keys(groups).length;
    if (!hasShots) {
      box.innerHTML = '<span class="pg-empty">no QC proof captured yet for this feature</span>';
      return;
    }

    const stateBar = cur !== d.current
      ? `<div class="pf-grp"><b>${f.slug}</b> · ${new Date().toLocaleString()}</div>` 
      : '';

    const imagesHtml = Object.entries(groups)
      .map(([g, imgs]) => {
        const vis = imgs.slice(0, CAP - 1);
        return `
          <div class="pf-grp">
            <b>${g}</b> · ${imgs.length} screenshots
            <button class="pf-clear warn" data-group="${g}" data-slug="${f.slug}">🗑</button>
            <div class="pf-thumbs">
              ${vis
                .map(
                  (name, idx) => `
                <a href="javascript:void(0)" onclick="window._proofGallery.openShot('${f.slug}','${g}',${idx},'${base}',${n})" title="${name}">
                  <img loading="lazy" src="${proofUrl(n, f.slug, g, name)}" onerror="this.style.opacity='.12'">
                </a>`
                )
                .join('')}
              ${imgs.length > CAP - 1 ? `<a class="pf-more" onclick="window._proofGallery.openGallery('${f.slug}','${g}','${base}',${n})>+${imgs.length - (CAP - 1)}</a>` : ''}
            </div>
          </div>`;
      })
      .join('');

    box.innerHTML = `
      <div class="pf-grp">
        <b>${cur || '(current feature)'}</b>
        <button id="proof-clean" class="pf-clean">🧹 cleanup</button>
        <button onclick="document.getElementById('proof-gallery').style.display='none'">close</button>
      </div>
      ${stateBar}
      ${imagesHtml}
    `;

    document.getElementById('proof-clean').onclick = () => {
      alert('cleanup mode: select screenshots to delete');
    };
  }

  async function renderProofMini(base, n) {
    const box = document.getElementById(`lproof-${n}`);
    if (!box) return;
    try {
      const r = await fetch(`${base}/api/proof/${n}`);
      const d = await r.json();
      proofCache.set(n, d);
      const features = d.features || [];
      const cur = d.current || (features[0] && features[0].slug);
      const f = features.find((x) => x.slug === cur) || {};
      const groups = f.groups || {};
      const imgs = Object.values(groups).flat();
      if (!imgs.length) {
        box.innerHTML = '<span class="pg-empty">no QC proof captured yet</span>';
        return;
      }
      box.innerHTML = `<div class="pf-thumbs" onclick="event.stopPropagation()">
        ${imgs
          .slice(0, 6)
          .map((name) => {
            const grp = Object.keys(groups).find((g) => groups[g].includes(name)) || '';
            return `<a href="javascript:void(0)" onclick="window._proofGallery.openProof(${n},'${base}')" title="${name}">
              <img loading="lazy" src="${proofUrl(n, cur, grp, name)}" onerror="this.style.opacity='.12'">
            </a>`;
          })
          .join('')}
        ${imgs.length > 6 ? `<a class="pf-more" onclick="event.stopPropagation();window._proofGallery.openProof(${n},'${base}')">+${imgs.length - 6}</a>` : ''}
      </div>`;
    } catch (e) {
      box.innerHTML = '<span class="pg-empty">Không có proof</span>';
    }
  }

  return { openProof, renderProofMini, proofUrl };
})();

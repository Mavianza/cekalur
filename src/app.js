'use strict';

(() => {
  const by = id => document.getElementById(id);
  const kinds = { start: 'Mulai', step: 'Proses', choice: 'Keputusan', end: 'Selesai' };
  const actions = ['demo', 'name', 'rename', 'add-node', 'add-edge', 'import', 'backup', 'clear', 'download', 'reload'];
  const example = {
    version: 1, name: 'Contoh fiktif · Berkas praktikum',
    nodes: [
      { id: 'n1', kind: 'start', title: 'Mulai' },
      { id: 'n2', kind: 'step', title: 'Buka formulir' },
      { id: 'n3', kind: 'choice', title: 'Berkas lengkap?' },
      { id: 'n4', kind: 'step', title: 'Kirim berkas' },
      { id: 'n5', kind: 'step', title: 'Perbaiki berkas' },
      { id: 'n6', kind: 'end', title: 'Selesai' },
      { id: 'n7', kind: 'step', title: 'Arsip lokal' }
    ],
    edges: [
      { id: 'e1', source: 'n1', target: 'n2', label: '' },
      { id: 'e2', source: 'n2', target: 'n3', label: '' },
      { id: 'e3', source: 'n3', target: 'n4', label: 'Ya' },
      { id: 'e4', source: 'n3', target: 'n5', label: 'Tidak' },
      { id: 'e5', source: 'n4', target: 'n6', label: '' },
      { id: 'e6', source: 'n5', target: 'n5', label: 'Ulangi' }
    ]
  };
  let current = null;
  let pending = false;
  let chosen = null;
  let edit = null;
  let refreshNeeded = false;

  function el(tag, text, className = '') {
    const result = document.createElement(tag);
    if (text !== undefined) result.textContent = text;
    if (className) result.className = className;
    return result;
  }

  function show(message, error = false) {
    by('notice').textContent = message;
    by('notice').dataset.state = error ? 'error' : '';
    by('reload').hidden = !refreshNeeded;
  }

  function controls() {
    for (const id of actions) by(id).disabled = pending || (!current && id !== 'reload');
    if (current && !pending) {
      const { nodes, edges } = current.project;
      by('add-node').disabled = nodes.length >= 32;
      by('add-edge').disabled = !nodes.length || edges.length >= 80;
      by('download').disabled = !nodes.length;
      by('clear').disabled = !nodes.length && current.project.name === 'Alur baru';
    }
    for (const id of ['save', 'remove', 'cancel']) by(id).disabled = pending;
    for (const entry of document.querySelectorAll('.entry')) entry.disabled = pending;
  }

  async function request(path, options) {
    const response = await fetch(path, options);
    if (!response.ok) {
      if (response.status === 409) refreshNeeded = true;
      const reason = await response.json();
      throw new Error(reason.error || 'Operasi gagal.');
    }
    return response;
  }

  async function refresh() {
    if (pending) return;
    pending = true;
    controls();
    try {
      current = await (await request('/api/project')).json();
      refreshNeeded = false;
      chosen = null;
      render();
      show('Proyek dimuat · revisi ' + current.revision + '.');
    } catch (error) {
      refreshNeeded = true;
      show('Proyek gagal dimuat. ' + error.message, true);
    } finally {
      pending = false;
      controls();
    }
  }

  async function save(project, message, dialog = false) {
    if (!current || pending) return false;
    pending = true;
    controls();
    try {
      const response = await request('/api/project', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ revision: current.revision, project })
      });
      current = await response.json();
      chosen = null;
      refreshNeeded = false;
      if (dialog) by('dialog').close();
      render();
      show(message + ' · revisi ' + current.revision + '.');
      return true;
    } catch (error) {
      if (dialog) {
        const alert = by('dialog-error');
        alert.textContent = error.message + (refreshNeeded ? ' Tutup dialog untuk memakai tombol Muat ulang proyek.' : '');
        alert.hidden = false;
      }
      show(error.message, true);
      return false;
    } finally {
      pending = false;
      controls();
    }
  }

  function editEntry(kind, data) {
    if (pending || !current) return;
    edit = { kind, data };
    const isNode = kind === 'node';
    by('dialog-title').textContent = (data ? 'Ubah ' : 'Tambah ') + (isNode ? 'simpul' : 'panah');
    by('node-fields').hidden = !isNode;
    by('edge-fields').hidden = isNode;
    by('dialog-error').hidden = true;
    by('remove').hidden = !data;
    if (isNode) {
      by('node-title').value = data?.title ?? '';
      by('kind').value = data?.kind ?? (current.project.nodes.length ? 'step' : 'start');
    } else {
      for (const [field, property] of [['from', 'source'], ['to', 'target']]) {
        const select = by(field);
        const nodes = current.project.nodes;
        select.replaceChildren(...nodes.map(node => {
          const option = el('option', node.title + ' (' + node.id + ')');
          option.value = node.id;
          return option;
        }));
        select.value = data?.[property] ?? nodes[field === 'to' && nodes.length > 1 ? 1 : 0].id;
      }
      by('edge-label').value = data?.label ?? '';
    }
    by('dialog').showModal();
    by(isNode ? 'node-title' : 'from').focus();
  }

  function createItem(title, description, open) {
    const li = el('li');
    const button = el('button', undefined, 'entry');
    button.type = 'button';
    button.append(el('span', title), el('small', description));
    button.addEventListener('click', open);
    li.append(button);
    return li;
  }

  function render() {
    const { project, report } = current;
    const { nodes, edges } = project;
    const titles = new Map(nodes.map(node => [node.id, node.title]));
    by('name').value = project.name;
    by('node-count').textContent = nodes.length;
    by('edge-count').textContent = edges.length;
    by('no-nodes').hidden = nodes.length > 0;
    by('no-edges').hidden = edges.length > 0;
    by('nodes').replaceChildren(...nodes.map(node => createItem(node.title, kinds[node.kind] + ' · ' + node.id,
      () => editEntry('node', node))));
    by('edges').replaceChildren(...edges.map(edge => createItem(titles.get(edge.source) + ' → ' + titles.get(edge.target),
      (edge.label || 'Tanpa label') + ' · ' + edge.id, () => editEntry('edge', edge))));

    by('map-empty').hidden = nodes.length > 0;
    by('viewport').hidden = nodes.length === 0;
    by('map-sub').textContent = nodes.length ? 'Klik simpul untuk mengubahnya. Geser diagram jika diperlukan.' : 'Simpul akan ditata otomatis.';
    const errors = report.issues.filter(issue => issue.severity === 'error').length;
    const warnings = report.issues.length - errors;
    by('check-meta').textContent = !nodes.length ? 'Hasil akan muncul setelah simpul ditambahkan.' :
      (report.startUnique ? report.reached + ' dari ' + nodes.length + ' terjangkau · ' + report.canFinish + ' punya jalur ke Selesai' :
        'Keterjangkauan memerlukan satu simpul Mulai.');
    const verdict = by('verdict');
    verdict.hidden = nodes.length === 0;
    verdict.dataset.kind = errors ? 'error' : 'ok';
    verdict.textContent = errors ? errors + ' masalah struktur · ' + warnings + ' catatan' :
      'Struktur lolos · semua simpul terjangkau memiliki jalur ke Selesai' + (warnings ? ' · ' + warnings + ' catatan' : '.');
    by('issues').replaceChildren(...(nodes.length ? report.issues : []).map((issue, index) => {
      const li = el('li');
      const hasTarget = issue.nodes.length > 0 || issue.path.length > 0;
      const item = el(hasTarget ? 'button' : 'div', undefined, 'issue' + (hasTarget ? '' : ' note-only'));
      item.dataset.code = issue.code;
      item.dataset.severity = issue.severity;
      if (hasTarget) {
        item.type = 'button';
        item.setAttribute('aria-pressed', 'false');
        item.addEventListener('click', () => {
          chosen = index;
          drawSelection();
        });
      }
      const details = el('span');
      details.append(el('strong', issue.title), el('small', issue.detail));
      item.append(el('span', issue.severity === 'error' ? 'Perlu perbaikan' : 'Catatan', 'issue-label'), details);
      li.append(item);
      return li;
    }));
    drawSelection();
    controls();
  }

  function drawSelection() {
    if (!current) return;
    const { project, report, layout } = current;
    const issue = report.issues[chosen];
    const trace = by('trace');
    trace.hidden = !issue;
    by('clear-trace').hidden = !issue;
    const titles = new Map(project.nodes.map(node => [node.id, node.title]));
    trace.textContent = issue ? (issue.path.length ? 'Rute dari Mulai: ' + issue.path.map(id => titles.get(id)).join(' → ') :
      'Simpul terkait: ' + issue.nodes.map(id => titles.get(id)).join(', ')) : '';
    for (const [index, row] of [...by('issues').children].entries()) {
      if (row.firstElementChild.tagName === 'BUTTON') row.firstElementChild.setAttribute('aria-pressed', String(index === chosen));
    }
    Diagram.paint(by('canvas'), current, issue);
    if (issue) {
      const point = layout.positions[issue.path.at(-1) || issue.nodes[0]];
      const viewport = by('viewport');
      if (point) {
        const margin = 12;
        const shift = (start, size, offset, visible) => {
          if (start - margin < offset) return start - margin;
          if (start + size + margin > offset + visible) return start + size + margin - visible;
          return offset;
        };
        viewport.scrollLeft = shift(point.x, point.w, viewport.scrollLeft, viewport.clientWidth);
        viewport.scrollTop = shift(point.y, point.h, viewport.scrollTop, viewport.clientHeight);
      }
    }
  }

  function newId(items, prefix) {
    const used = new Set(items.map(item => item.id));
    let next = 1;
    while (used.has(prefix + next)) next++;
    return prefix + next;
  }

  function download(blob, name) {
    const url = URL.createObjectURL(blob);
    const link = el('a');
    link.href = url;
    link.download = name;
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  by('form').addEventListener('submit', async event => {
    event.preventDefault();
    if (!current || !edit || pending) return;
    const next = structuredClone(current.project);
    const isNode = edit.kind === 'node';
    const items = isNode ? next.nodes : next.edges;
    const id = edit.data?.id ?? newId(items, isNode ? 'n' : 'e');
    const updated = isNode ? { id, kind: by('kind').value, title: by('node-title').value } :
      { id, source: by('from').value, target: by('to').value, label: by('edge-label').value };
    if (edit.data) items[items.findIndex(item => item.id === id)] = updated;
    else items.push(updated);
    const saved = await save(next, isNode ? 'Simpul disimpan' : 'Panah disimpan', true);
    if (saved) by(isNode ? 'add-node' : 'add-edge').focus();
  });
  by('remove').addEventListener('click', async () => {
    if (!current || !edit?.data || pending) return;
    const isNode = edit.kind === 'node';
    if (!window.confirm(isNode ? 'Hapus simpul ini beserta panah yang terhubung?' : 'Hapus panah ini?')) return;
    const id = edit.data.id;
    const next = structuredClone(current.project);
    if (isNode) {
      next.nodes = next.nodes.filter(node => node.id !== id);
      next.edges = next.edges.filter(edge => edge.source !== id && edge.target !== id);
    } else {
      next.edges = next.edges.filter(edge => edge.id !== id);
    }
    const done = await save(next, isNode ? 'Simpul dan panah terkait dihapus' : 'Panah dihapus', true);
    if (done) by(isNode ? 'add-node' : 'add-edge').focus();
  });

  by('dialog').addEventListener('cancel', event => { if (pending) event.preventDefault(); });
  by('cancel').addEventListener('click', () => by('dialog').close());
  by('add-node').addEventListener('click', () => editEntry('node'));
  by('add-edge').addEventListener('click', () => editEntry('edge'));
  by('reload').addEventListener('click', refresh);
  by('clear-trace').addEventListener('click', () => { chosen = null; drawSelection(); by('viewport').focus(); });
  by('canvas').addEventListener('click', event => {
    if (!current || pending) return;
    const node = Diagram.hit(by('canvas'), current, event);
    if (node) editEntry('node', node);
  });
  by('rename').addEventListener('click', () => {
    if (current) save({ ...current.project, name: by('name').value }, 'Nama proyek disimpan');
  });
  by('demo').addEventListener('click', () => {
    if (current && (!current.project.nodes.length || window.confirm('Ganti proyek saat ini dengan contoh fiktif?'))) {
      save(example, 'Contoh fiktif dimuat');
    }
  });
  by('clear').addEventListener('click', () => {
    if (current && window.confirm('Kosongkan proyek ini? Simpan JSON terlebih dahulu jika ingin memulihkannya.')) {
      save({ version: 1, name: 'Alur baru', nodes: [], edges: [] }, 'Proyek dikosongkan');
    }
  });
  by('backup').addEventListener('click', () => {
    if (current) download(new Blob([JSON.stringify(current.project, null, 2) + '\n'], { type: 'application/json' }), 'cekalur.json');
  });
  by('import').addEventListener('click', () => by('file').click());
  by('file').addEventListener('change', async event => {
    const input = event.currentTarget;
    const file = input.files[0];
    input.value = '';
    if (!file || pending || !current) return;
    const revision = current.revision;
    try {
      if (file.size > 95 * 1024) throw new Error('Cadangan JSON melebihi 95 KiB.');
      const project = JSON.parse(await file.text());
      if (pending || revision !== current.revision) throw new Error('Proyek berubah sebelum pemulihan. Pilih JSON kembali.');
      if (!current.project.nodes.length || window.confirm('Ganti proyek saat ini dengan isi cadangan?')) {
        await save(project, 'Cadangan dipulihkan');
      }
    } catch (error) {
      show('Cadangan tidak dibuka. ' + (error instanceof SyntaxError ? 'Berkas bukan JSON yang valid.' : error.message), true);
    }
  });
  by('download').addEventListener('click', async () => {
    if (!current || pending) return;
    pending = true;
    controls();
    try {
      const response = await request('/api/drawio?rev=' + current.revision);
      download(await response.blob(), 'cekalur.drawio');
      show('Diagram draw.io siap diunduh.');
    } catch (error) {
      show(error.message, true);
    } finally {
      pending = false;
      controls();
    }
  });

  refresh();
})();

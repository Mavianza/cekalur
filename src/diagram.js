'use strict';

const Diagram = (() => {
  const bg = '#f3f4ec';

  function compact(ctx, value, width) {
    const letters = [...value];
    if (ctx.measureText(value).width <= width) return value;
    while (letters.length && ctx.measureText(letters.join('') + '…').width > width) letters.pop();
    return letters.join('') + '…';
  }

  function triangle(ctx, x, y, angle) {
    const radius = 7;
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.lineTo(x - radius * Math.cos(angle - .53), y - radius * Math.sin(angle - .53));
    ctx.lineTo(x - radius * Math.cos(angle + .53), y - radius * Math.sin(angle + .53));
    ctx.closePath();
    ctx.fill();
  }

  function edgePath(ctx, a, b, edge, index, chosen) {
    const self = edge.source === edge.target;
    const src = { x: a.x + a.w, y: a.y + a.h / 2 };
    const dst = { x: b.x, y: b.y + b.h / 2 };
    let labelX, labelY;
    let angle = 0;
    ctx.strokeStyle = chosen ? '#14694d' : '#526c70';
    ctx.fillStyle = ctx.strokeStyle;
    ctx.lineWidth = chosen ? 2.5 : 1.4;
    ctx.beginPath();
    if (self) {
      const x = a.x + a.w / 2;
      const y = a.y;
      const up = y - 32 - index % 3 * 5;
      ctx.moveTo(x + 22, y);
      ctx.bezierCurveTo(x + 36, up, x - 36, up, x - 22, y);
      dst.x = x - 22;
      dst.y = y;
      angle = Math.atan2(y - up, 14);
      labelX = x;
      labelY = up + 2;
    } else if (b.x > a.x) {
      const middle = (src.x + dst.x) / 2;
      ctx.moveTo(src.x, src.y);
      ctx.bezierCurveTo(middle, src.y, middle, dst.y, dst.x, dst.y);
      labelX = middle;
      labelY = (src.y + dst.y) / 2 - 9;
    } else {
      const lane = Math.max(a.y, b.y) + a.h + 22 + index % 4 * 7;
      src.x = a.x + a.w / 2 + 8;
      src.y = a.y + a.h;
      dst.x = b.x + b.w / 2 - 8;
      dst.y = b.y + b.h;
      angle = -Math.PI / 2;
      ctx.moveTo(src.x, src.y);
      ctx.lineTo(src.x, lane);
      ctx.lineTo(dst.x, lane);
      ctx.lineTo(dst.x, dst.y);
      labelX = (src.x + dst.x) / 2;
      labelY = lane + 11;
    }
    ctx.stroke();
    triangle(ctx, dst.x, dst.y, angle);
    if (edge.label) {
      ctx.font = '600 11px system-ui, sans-serif';
      const value = compact(ctx, edge.label, 88);
      const width = ctx.measureText(value).width + 7;
      ctx.fillStyle = bg;
      ctx.fillRect(labelX - width / 2, labelY - 8, width, 16);
      ctx.fillStyle = '#274b48';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(value, labelX, labelY);
    }
  }

  function nodeLabel(ctx, value, x, y, width, diamond) {
    const cap = width - (diamond ? 25 : 16);
    if (ctx.measureText(value).width <= cap) {
      ctx.fillText(value, x, y);
      return;
    }
    const limit = width - (diamond ? 38 : 16);
    const remaining = value.split(/\s+/);
    let first = remaining.shift();
    while (remaining.length && ctx.measureText(first + ' ' + remaining[0]).width <= limit) {
      first += ' ' + remaining.shift();
    }
    ctx.fillText(compact(ctx, first, limit), x, y - (remaining.length ? 7 : 0));
    if (remaining.length) ctx.fillText(compact(ctx, remaining.join(' '), limit), x, y + 7);
  }

  function vertex(ctx, p, node, chosen, reachable) {
    const { x, y, w, h } = p;
    ctx.beginPath();
    if (node.kind === 'choice') {
      ctx.moveTo(x, y + h / 2);
      ctx.lineTo(x + w / 2, y);
      ctx.lineTo(x + w, y + h / 2);
      ctx.lineTo(x + w / 2, y + h);
      ctx.closePath();
    } else {
      ctx.roundRect(x, y, w, h, node.kind === 'step' ? 6 : 23);
    }
    ctx.fillStyle = chosen ? '#b7e7cb' : reachable ? '#fffdf7' : '#eaece4';
    ctx.strokeStyle = chosen ? '#14694d' : '#3e6765';
    ctx.setLineDash(reachable ? [] : [5, 4]);
    ctx.lineWidth = node.kind === 'end' || chosen ? 2.4 : 1.5;
    ctx.fill();
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.font = '640 12px system-ui, sans-serif';
    ctx.fillStyle = '#19363f';
    ctx.textBaseline = 'middle';
    ctx.textAlign = 'center';
    nodeLabel(ctx, node.title, x + w / 2, y + h / 2, w, node.kind === 'choice');
  }

  function paint(canvas, snapshot, issue) {
    const { project, layout, report } = snapshot;
    const { positions, width, height } = layout;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    canvas.width = width;
    canvas.height = height;
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, width, height);
    const active = new Set(issue ? issue.path.concat(issue.nodes) : []);
    project.edges.forEach((edge, index) => edgePath(ctx, positions[edge.source], positions[edge.target], edge, index,
      active.has(edge.source) && active.has(edge.target)));
    project.nodes.forEach(node => vertex(ctx, positions[node.id], node, active.has(node.id),
      !report.startUnique || Object.hasOwn(report.levels, node.id)));
  }

  function hit(canvas, snapshot, event) {
    const rect = canvas.getBoundingClientRect();
    const x = (event.clientX - rect.left) * canvas.width / rect.width;
    const y = (event.clientY - rect.top) * canvas.height / rect.height;
    return snapshot.project.nodes.find(node => {
      const p = snapshot.layout.positions[node.id];
      return x >= p.x && x <= p.x + p.w && y >= p.y && y <= p.y + p.h;
    });
  }

  return Object.freeze({ paint, hit });
})();

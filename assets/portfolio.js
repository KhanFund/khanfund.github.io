/* khan.fund portfolio page.
   Reads data/portfolio.json (written by scripts/update_portfolio.py) and fills in
   the headline figures, the positions table and the idea introductions.
   All arithmetic is done in the script; this file only formats and displays. */
(function () {
  var SYM = { USD: '$', EUR: '€', GBP: '£' };
  var MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  var LABEL = 'font-size: 11px; letter-spacing: 0.14em; text-transform: uppercase; color: #605D5D';
  var BIG = "margin-top: 8px; font-family: 'Cormorant Garamond', Georgia, serif; font-weight: 600; font-size: 34px; line-height: 1.1; white-space: nowrap";
  var TD = 'padding: 18px 12px 18px 0; border-bottom: 1px solid #D9D4C8; font-size: 15px';
  var RED = '#6A1E26', GREEN = '#2E6B3E';

  function esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); }
  function commas(n) { return String(Math.round(Math.abs(n))).replace(/\B(?=(\d{3})+(?!\d))/g, ','); }
  function money(n, cur) { return (SYM[cur] || '') + commas(n); }
  function signedMoney(n, cur) { return (n < 0 ? '−' : '+') + money(n, cur); }
  function price(n, cur) { return (SYM[cur] || '') + Number(n).toFixed(2); }
  function pct(n) { return (n < 0 ? '−' : '+') + Math.abs(n).toFixed(1) + '%'; }
  function plain(n) { return (Math.round(n * 10) / 10).toString().replace(/\.0$/, '') + '%'; }
  function day(iso) { var p = iso.slice(0, 10).split('-'); return Number(p[2]) + ' ' + MON[Number(p[1]) - 1] + ' ' + p[0]; }
  function ukTime(iso) {
    var d = new Date(iso);
    var f = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false }).formatToParts(d);
    var g = {}; f.forEach(function (x) { g[x.type] = x.value; });
    return { date: g.day + ' ' + g.month.replace('Sept', 'Sep') + ' ' + g.year, short: g.day + ' ' + g.month.replace('Sept', 'Sep'), time: g.hour + ':' + g.minute };
  }
  function divNote(p) {
    if (!p.dividends) return '';
    var amount = (SYM[p.currency] || '') + Number(p.dividends).toFixed(2);
    return '<span style="display: block; margin-top: 4px; font-size: 12px; font-weight: 400; white-space: nowrap; color: #605D5D">' + (p.view === 'Short' ? 'less ' + amount + ' dividends' : 'incl. ' + amount + ' dividends') + '</span>';
  }
  function moveColour(n) { return n > 0 ? GREEN : (n < 0 ? RED : '#605D5D'); }
  function move(n) { return '<span style="display: block; margin-top: 4px; font-size: 13px; font-weight: 700; color: ' + moveColour(n) + '">' + pct(n) + '</span>'; }
  function tone(n) { return n < 0 ? '; color: ' + RED : ''; }
  function viewStyle(v) { return 'font-weight: 700; color: ' + (v === 'Short' ? RED : '#201F1D'); }

  function render(d) {
    var cur = d.currency, n = d.positions.length;
    var roi = d.invested_return_pct != null ? d.invested_return_pct : (d.invested ? d.pnl / d.invested * 100 : 0);  // return on invested capital
    var bench = (d.benchmarks || []).filter(function (b) { return d.positions.every(function (p) { return p.versus && p.versus[b.key]; }); });
    var tile = function (label, big, small) {
      return '<div class="pft" style="flex: 1 1 220px; padding: 28px 24px 26px">\n' +
        '<div style="' + LABEL + '">' + label + '</div>\n' +
        '<div style="' + BIG + '">' + big + '</div>\n' +
        '<div style="margin-top: 6px; font-size: 13px; line-height: 1.45; color: #605D5D">' + small + '</div>\n</div>';
    };
    var counts = d.longs + ' long · ' + d.shorts + ' short';
    var tileList = [
      tile('Portfolio value', money(d.value, cur), 'from ' + money(d.start_capital, cur) + ' of paper capital'),
      tile('Profit and loss', '<span style="' + tone(d.pnl).replace('; ', '') + '">' + signedMoney(d.pnl, cur) + '</span>',
        '<strong style="color: ' + moveColour(roi) + '">' + pct(roi) + '</strong> on invested capital · ' + d.ahead + ' of ' + n + ' positions ahead'),
      tile('Positions', counts, 'Gross ' + plain(d.gross_pct) + ' · net ' + pct(d.net_pct).replace('.0%', '%') + ' · cash ' + plain(d.cash_pct))
    ];
    if (d.year_return_pct != null && d.benchmark_year_average_pct != null && d.benchmarks && d.benchmarks.length) {
      tileList.push(tile(d.year + ' return', '<span style="color: ' + moveColour(d.year_return_pct) + '">' + pct(d.year_return_pct) + '</span>',
        'v ' + pct(d.benchmark_year_average_pct) + ' for the indices on average<br>' +
        d.benchmarks.map(function (b) { return esc(b.name) + ' ' + pct(b.year_pct); }).join(' · ')));
    }
    var tiles = tileList.join('\n');

    var u = ukTime(d.updated);
    var asof = 'Prices as at ' + u.date + ', ' + u.time + ' UK time. Delayed market prices, refreshed every 15 minutes on trading days. Paper portfolio: no real money is invested.';

    var TH = 'border-bottom: 1px solid #9B9797; font-size: 11px; font-weight: 400; letter-spacing: 0.14em; text-transform: uppercase; color: #605D5D';
    var th = function (label, align, last) { return '<th scope="col" style="padding: 14px ' + (last ? '0' : '12px') + ' 10px 0; ' + TH + '; text-align: ' + align + '; white-space: nowrap">' + label + '</th>'; };
    var head = '<tr>\n' + [th('Position', 'left'), th('Entry date', 'left'), th('Entry price', 'right'), th('Price now', 'right'), th('Return', 'right')]
      .concat(bench.map(function (b) { return th('v ' + esc(b.name), 'right'); }))
      .concat([th('Capital', 'right'), th('P&amp;L', 'right', true)]).join('\n') + '\n</tr>';

    var SUB = 'display: block; margin-top: 4px; font-size: 12px; font-weight: 400; white-space: nowrap; color: #605D5D';
    var rows = d.positions.map(function (p) {
      var t = ukTime(p.price_time);
      return '<tr>\n' +
        '<th scope="row" style="padding: 18px 12px 18px 0; border-bottom: 1px solid #D9D4C8; text-align: left; font-weight: 400"><span style="display: block; font-size: 17px; font-weight: 700; color: #201F1D">' + esc(p.name) + '</span><span style="display: block; margin-top: 4px; white-space: nowrap; ' + LABEL + '">' + esc(p.ticker) + ' · <span style="' + viewStyle(p.view) + '">' + p.view + '</span></span></th>\n' +
        '<td style="' + TD + '; color: #444141; white-space: nowrap">' + day(p.entry_date) + '<span style="' + SUB + '">' + commas(p.days_held) + ' days held</span></td>\n' +
        '<td style="' + TD + '; text-align: right; color: #444141">' + price(p.entry_price, p.currency) + '</td>\n' +
        '<td style="' + TD + '; text-align: right; color: #444141">' + price(p.price, p.currency) + '<span style="' + SUB + '">' + t.short + ', ' + t.time + '</span></td>\n' +
        '<td style="' + TD + '; text-align: right; font-weight: 700' + tone(p.return_pct) + '">' + pct(p.return_pct) + divNote(p) + '</td>\n' +
        bench.map(function (b) {
          var v = p.versus[b.key];
          return '<td style="' + TD + '; text-align: right; font-weight: 700; white-space: nowrap; color: ' + moveColour(v.difference_pts) + '">' + pct(v.difference_pts).replace('%', ' pts') + '<span style="' + SUB + '">index ' + pct(v.index_pct) + '</span></td>\n';
        }).join('') +
        '<td style="' + TD + '; text-align: right; color: #444141">' + money(p.capital, cur) + '<span style="' + SUB + '">' + plain(p.weight_pct) + ' of capital</span></td>\n' +
        '<td style="padding: 18px 0 18px 0; border-bottom: 1px solid #D9D4C8; font-size: 15px; text-align: right; font-weight: 700' + tone(p.pnl) + '">' + signedMoney(p.pnl, cur) + move(p.return_pct) + '</td>\n</tr>';
    }).join('\n');

    var blank = '<td style="padding: 16px 12px 16px 0"><br></td>\n';
    var foot = '<tr>\n<th scope="row" style="padding: 16px 12px 16px 0; text-align: left; font-weight: 400; ' + LABEL + '">Total</th>\n' +
      blank + blank + blank +
      '<td style="padding: 16px 12px 16px 0; text-align: right; font-size: 15px; font-weight: 700' + tone(roi) + '">' + pct(roi) + '</td>\n' +
      bench.map(function (b) {
        var weighted = function (pick) { var c = 0, s = 0; d.positions.forEach(function (p) { c += p.capital; s += p.capital * pick(p); }); return c ? s / c : 0; };
        var v = (d.total_versus && d.total_versus[b.key]) || (function () { var i = weighted(function (p) { return p.versus[b.key].index_pct; }); return { index_pct: i, difference_pts: roi - i }; })();
        return '<td style="padding: 16px 12px 16px 0; text-align: right; font-size: 15px; font-weight: 700; white-space: nowrap; color: ' + moveColour(v.difference_pts) + '">' + pct(v.difference_pts).replace('%', ' pts') + '<span style="' + SUB + '">index ' + pct(v.index_pct) + '</span></td>\n';
      }).join('') +
      '<td style="padding: 16px 12px 16px 0; text-align: right; font-size: 15px; font-weight: 700">' + money(d.invested, cur) + '</td>\n' +
      '<td style="padding: 16px 0 16px 0; text-align: right; font-size: 15px; font-weight: 700' + tone(d.pnl) + '">' + signedMoney(d.pnl, cur) + move(roi) + '</td>\n</tr>';

    var note = 'Return is the change in the share price since entry plus dividends, in the share\'s own currency. A short gains when the price falls and pays any dividends. Profit and loss is the capital in the position multiplied by that return, shown with the percentage beneath it. The total\'s percentage is the return on invested capital: total profit and loss divided by the capital in positions.' +
      (bench.length ? ' The index columns show the gap, in percentage points, between each position\'s return and the ' + bench.map(function (b) { return esc(b.name); }).join(' and the ') + ' over the same dates, with the index\'s own return beneath; index returns include dividends.' : '') +
      (d.year_return_pct != null && d.benchmark_year_average_pct != null ? ' The ' + d.year + ' return is this year\'s profit and loss divided by the capital in positions, set against the average of the two indices since the last close of ' + (d.year - 1) + '.' : '') +
      ' No costs or currency moves are included.';

    var intros = d.positions.map(function (p) {
      var link = p.writeup ? '<a href="' + esc(p.writeup) + '">Read the write-up →</a>' : 'Write-up in progress';
      return '<div style="padding: 20px 0; border-bottom: 1px solid #D9D4C8">\n' +
        '<div style="display: flex; flex-wrap: wrap; align-items: baseline; gap: 6px 14px"><span style="font-size: 18px; font-weight: 700">' + esc(p.name) + '</span><span style="' + LABEL + '">' + esc(p.ticker) + '</span><span style="font-size: 11px; letter-spacing: 0.14em; text-transform: uppercase; ' + viewStyle(p.view) + '">' + p.view + '</span></div>\n' +
        (p.intro ? '<p style="margin: 8px 0 0; font-size: 15px; line-height: 1.65; color: #444141">' + esc(p.intro) + '</p>\n' : '') +
        '<p style="margin: 8px 0 0; font-size: 13px; line-height: 1.5; color: #605D5D">Entered ' + day(p.entry_date) + ' at ' + price(p.entry_price, p.currency) + ' · ' + money(p.capital, cur) + ' · ' + link + '</p>\n</div>';
    }).join('\n');

    var stat = function (label, value, note) {
      return '<div style="flex: 1 1 auto">\n<div style="' + LABEL + '; white-space: nowrap">' + label + '</div>\n' +
        '<div style="margin-top: 6px; font-family: \'Cormorant Garamond\', Georgia, serif; font-weight: 600; font-size: 28px; line-height: 1.1; color: #201F1D">' + value + '</div>\n' +
        (note ? '<div style="margin-top: 4px; font-size: 12px; color: #605D5D">' + note + '</div>\n' : '') + '</div>';
    };
    var summary = '<div style="display: flex; flex-wrap: wrap; gap: 22px 28px; padding: 22px 0 20px; border-bottom: 1px solid #D9D4C8">\n' + [
      stat('Positions', n),
      stat('Invested capital', money(d.invested, cur), plain(d.gross_pct) + ' of pot'),
      stat('Return', '<span style="color: ' + moveColour(roi) + '">' + pct(roi) + '</span>', 'on invested capital'),
      stat('Longs', d.longs),
      stat('Shorts', d.shorts)
    ].join('\n') + '\n</div>\n' +
      d.positions.map(function (p) {
        return '<div style="display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; gap: 4px 20px; padding: 14px 0; border-bottom: 1px solid #D9D4C8">\n' +
          '<span><span style="font-size: 16px; font-weight: 700; color: #201F1D">' + esc(p.name) + '</span> <span style="margin-left: 8px; font-size: 11px; letter-spacing: 0.14em; text-transform: uppercase; ' + viewStyle(p.view) + '">' + p.view + '</span> <span style="margin-left: 8px; font-size: 12px; color: #605D5D">since ' + day(p.entry_date) + '</span></span>\n' +
          '<span style="font-size: 15px; font-variant-numeric: tabular-nums lining-nums"><span style="font-weight: 700; color: ' + moveColour(p.return_pct) + '">' + pct(p.return_pct) + '</span> <span style="margin-left: 10px; color: #444141">' + signedMoney(p.pnl, cur) + '</span></span>\n</div>\n';
      }).join('') +
      '<p style="margin: 12px 0 0; font-size: 12px; line-height: 1.5; color: #605D5D">Live paper portfolio of ' + money(d.start_capital, cur) + '. Prices as at ' + u.date + ', ' + u.time + ' UK time.</p>';

    return { tiles: tiles, asof: asof, head: head, rows: rows, foot: foot, note: note, intros: intros, summary: summary };
  }

  if (typeof module !== 'undefined' && module.exports) { module.exports = { render: render }; return; }

  fetch('data/portfolio.json?t=' + Date.now(), { cache: 'no-store' })
    .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(function (d) {
      var html = render(d);
      Object.keys(html).forEach(function (k) { var el = document.getElementById('pf-' + k); if (el) el.innerHTML = html[k]; });
    })
    .catch(function () { /* keep the figures already on the page */ });
})();

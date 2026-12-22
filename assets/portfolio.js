/* khan.fund portfolio page.
   Reads data/portfolio.json (written by scripts/update_portfolio.py) and fills in
   the headline figures, the positions table and the idea introductions.
   All arithmetic is done in the script; this file only formats and displays. */
(function () {
  var SYM = { USD: '$', EUR: '€', GBP: '£' };
  var MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  var LABEL = 'font-size: 11px; letter-spacing: 0.14em; text-transform: uppercase; color: #605D5D';
  var BIG = "margin-top: 8px; font-family: 'Cormorant Garamond', Georgia, serif; font-weight: 600; font-size: 38px; line-height: 1.1";
  var TD = 'padding: 18px 12px 18px 0; border-bottom: 1px solid #D9D4C8; font-size: 15px';
  var RED = '#6A1E26';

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
  function tone(n) { return n < 0 ? '; color: ' + RED : ''; }
  function viewStyle(v) { return 'font-weight: 700; color: ' + (v === 'Short' ? RED : '#201F1D'); }

  function render(d) {
    var cur = d.currency, n = d.positions.length;
    var tile = function (pad, border, label, big, small) {
      return '<div class="pft" style="flex: 1 1 240px; padding: ' + pad + (border ? '; border-left: 1px solid #D9D4C8' : '') + '">\n' +
        '<div style="' + LABEL + '">' + label + '</div>\n' +
        '<div style="' + BIG + '">' + big + '</div>\n' +
        '<div style="margin-top: 6px; font-size: 13px; color: #605D5D">' + small + '</div>\n</div>';
    };
    var counts = d.longs + ' long · ' + d.shorts + ' short';
    var tiles = [
      tile('28px 24px 26px 0', false, 'Portfolio value', money(d.value, cur), 'from ' + money(d.start_capital, cur) + ' of paper capital'),
      tile('28px 24px 26px', true, 'Profit and loss', '<span style="' + tone(d.pnl).replace('; ', '') + '">' + signedMoney(d.pnl, cur) + '</span>',
        pct(d.pnl_pct) + ' on starting capital · ' + d.ahead + ' of ' + n + ' positions ahead'),
      tile('28px 0 26px 24px', true, 'Positions', counts, 'Gross ' + plain(d.gross_pct) + ' · net ' + pct(d.net_pct).replace('.0%', '%') + ' · cash ' + plain(d.cash_pct))
    ].join('\n');

    var u = ukTime(d.updated);
    var asof = 'Prices as at ' + u.date + ', ' + u.time + ' UK time. Delayed market prices, refreshed every 15 minutes on trading days. Paper portfolio: no real money is invested.';

    var rows = d.positions.map(function (p) {
      var t = ukTime(p.price_time);
      return '<tr>\n' +
        '<th scope="row" style="padding: 18px 12px 18px 0; border-bottom: 1px solid #D9D4C8; text-align: left; font-weight: 400"><span style="display: block; font-size: 17px; font-weight: 700; color: #201F1D">' + esc(p.name) + '</span><span style="display: block; margin-top: 4px; ' + LABEL + '">' + esc(p.ticker) + '</span></th>\n' +
        '<td style="' + TD + '; ' + viewStyle(p.view) + '">' + p.view + '</td>\n' +
        '<td style="' + TD + '; color: #444141">' + day(p.entry_date) + '<span style="display: block; margin-top: 4px; font-size: 12px; color: #605D5D">' + commas(p.days_held) + ' days held</span></td>\n' +
        '<td style="' + TD + '; text-align: right; color: #444141">' + price(p.entry_price, p.currency) + '</td>\n' +
        '<td style="' + TD + '; text-align: right; color: #444141">' + price(p.price, p.currency) + '<span style="display: block; margin-top: 4px; font-size: 12px; color: #605D5D">' + t.short + ', ' + t.time + '</span></td>\n' +
        '<td style="' + TD + '; text-align: right; font-weight: 700' + tone(p.return_pct) + '">' + pct(p.return_pct) + divNote(p) + '</td>\n' +
        '<td style="' + TD + '; text-align: right; color: #444141">' + money(p.capital, cur) + '<span style="display: block; margin-top: 4px; font-size: 12px; color: #605D5D">' + plain(p.weight_pct) + ' of capital</span></td>\n' +
        '<td style="padding: 18px 0 18px 0; border-bottom: 1px solid #D9D4C8; font-size: 15px; text-align: right; font-weight: 700' + tone(p.pnl) + '">' + signedMoney(p.pnl, cur) + '</td>\n</tr>';
    }).join('\n');

    var blank = '<td style="padding: 16px 12px 16px 0"><br></td>\n';
    var foot = '<tr>\n<th scope="row" style="padding: 16px 12px 16px 0; text-align: left; font-weight: 400; ' + LABEL + '">Total</th>\n' +
      blank + blank + blank + blank + blank +
      '<td style="padding: 16px 12px 16px 0; text-align: right; font-size: 15px; font-weight: 700">' + money(d.invested, cur) + '</td>\n' +
      '<td style="padding: 16px 0 16px 0; text-align: right; font-size: 15px; font-weight: 700' + tone(d.pnl) + '">' + signedMoney(d.pnl, cur) + '</td>\n</tr>';

    var intros = d.positions.map(function (p) {
      var link = p.writeup ? '<a href="' + esc(p.writeup) + '">Read the write-up →</a>' : 'Write-up in progress';
      return '<div style="padding: 20px 0; border-bottom: 1px solid #D9D4C8">\n' +
        '<div style="display: flex; flex-wrap: wrap; align-items: baseline; gap: 6px 14px"><span style="font-size: 18px; font-weight: 700">' + esc(p.name) + '</span><span style="' + LABEL + '">' + esc(p.ticker) + '</span><span style="font-size: 11px; letter-spacing: 0.14em; text-transform: uppercase; ' + viewStyle(p.view) + '">' + p.view + '</span></div>\n' +
        (p.intro ? '<p style="margin: 8px 0 0; font-size: 15px; line-height: 1.65; color: #444141">' + esc(p.intro) + '</p>\n' : '') +
        '<p style="margin: 8px 0 0; font-size: 13px; line-height: 1.5; color: #605D5D">Entered ' + day(p.entry_date) + ' at ' + price(p.entry_price, p.currency) + ' · ' + money(p.capital, cur) + ' · ' + link + '</p>\n</div>';
    }).join('\n');

    return { tiles: tiles, asof: asof, rows: rows, foot: foot, intros: intros };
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

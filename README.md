# khan.fund

Source for Hassan Khan's personal site. Plain HTML and CSS, served by GitHub Pages.

- `index.html` (About me, where the site opens), `ideas.html`, `portfolio.html`, `reading.html`: the four pages
- `about.html`: sends old links to the front page
- `404.html`: shown for any address that does not exist
- `assets/`: shared styles, logo, favicon and the script that draws the portfolio page

## Portfolio page

- `data/positions.csv`: the only file edited by hand. One row per position: name, ticker, Yahoo Finance symbol, Long or Short, entry date, entry price, currency, capital and a short introduction.
- `scripts/update_portfolio.py`: looks up the latest prices and dividends and writes `data/portfolio.json`.
- `.github/workflows/update-portfolio.yml`: runs that script every 15 minutes on weekdays, and whenever `positions.csv` changes.
- `assets/portfolio.js`: reads `data/portfolio.json` and fills in the page.

To add a position, add a row to `data/positions.csv` and commit. To close one, tell Claude or move it by hand: closed positions are not automated yet.

## Recent tweets

- `data/tweets.json`: the three most recent tweets from @FinBusTweets, newest first. The front page reads this file and draws the "Recent tweets" rows from it. Claude refreshes it on a schedule; to change a tweet by hand, edit the file and commit.

To change the rest of the site, edit a file here and commit. The live site updates about a minute later.

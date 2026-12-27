// Draws the covers of the memorization (hifz) and review feeds: one per show and one per hizb.
// The two sets differ in colour and carry the show's word, so they can be told apart in the mini player.
//
// usage: node quran/covers.js <key> <fonts dir>
//   <fonts dir> holds amiri-arabic-{400,700}-normal.woff2 and reem-kufi-arabic-700-normal.woff2
//   (npm packages @fontsource/amiri and @fontsource/reem-kufi). Needs playwright.
const fs = require('fs'), path = require('path');
const { chromium } = require('playwright');

const [key, fontsDir] = process.argv.slice(2);
const MODES = {
  hifz: { word: 'الحفظ', from: 1, sub: 'من الحزب ١ إلى ٦٠',
          bg: 'radial-gradient(circle at 50% 42%, #0f4a38, #04211a)', line: '#c9a245', ink: '#f7ecd0', num: '#e8c469',
          band: '#e8c469', bandInk: '#04211a' },
  review: { word: 'المراجعة', from: 41, sub: 'من الحزب ٤١ إلى ٦٠',
            bg: 'radial-gradient(circle at 50% 42%, #fdf3dc, #f0d6a0)', line: '#a8481f', ink: '#4a1d0c', num: '#a8481f',
            band: '#a8481f', bandInk: '#fff6e2' },
};
const font = f => 'data:font/woff2;base64,' + fs.readFileSync(path.join(fontsDir, f)).toString('base64');
const digits = s => String(s).replace(/\d/g, d => '٠١٢٣٤٥٦٧٨٩'[d]);
const plain = s => digits(s.replace(/ٱ/g, 'ا').replace(/[\u064B-\u065F\u0670\u06D6-\u06ED]/g, '').replace('سبإ', 'سبأ'));

const xml = fs.readFileSync(path.join(__dirname, `${key}.xml`), 'utf8');
const name = xml.match(/<itunes:author>([^<]+)</)[1];
const hizbs = [...xml.matchAll(/<item><title>[^<]*?(\d+): ([^<]+) إلى ([^<]+)<\/title>/g)]
  .map(m => ({ n: +m[1], from: plain(m[2]), to: plain(m[3]) }));
if (hizbs.length !== 60) throw new Error(`expected 60 hizbs, found ${hizbs.length}`);

const page_html = (m, h) => `<meta charset="utf-8"><style>
@font-face{font-family:Amiri;font-weight:400;src:url(${font('amiri-arabic-400-normal.woff2')})}
@font-face{font-family:Amiri;font-weight:700;src:url(${font('amiri-arabic-700-normal.woff2')})}
@font-face{font-family:Kufi;font-weight:700;src:url(${font('reem-kufi-arabic-700-normal.woff2')})}
*{box-sizing:border-box;margin:0}
body{width:1400px;height:1400px;direction:rtl;text-align:center;background:${m.bg};color:${m.ink};font-family:Amiri;position:relative}
div{position:absolute;left:0;right:0}
.band{top:0;height:430px;background:${m.band};color:${m.bandInk};font:700 290px/400px Kufi}
.num{top:440px;font:700 480px/530px Kufi;color:${m.num}}
.main{top:560px;font:700 190px/300px Kufi;color:${m.num}}
.sub{top:880px;font-size:100px;line-height:150px}
.range{top:965px;font-size:84px;line-height:125px;white-space:nowrap}
.name{top:1238px;font-weight:700;font-size:76px;line-height:120px}
.rule{top:1226px;left:260px;right:260px;height:3px;background:${m.line}}
</style><div class="band">${m.word}</div>` +
  (h ? `<div class="num">${digits(h.n)}</div><div class="range">من ${h.from}<br>إلى ${h.to}</div>`
     : `<div class="main">القرآن الكريم</div><div class="sub">${m.sub}</div>`) +
  `<div class="rule"></div><div class="name">${name}</div>`;

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1400, height: 1400 } });
  for (const [mode, m] of Object.entries(MODES))
    for (const h of [null, ...hizbs.filter(h => h.n >= m.from)]) {
      await page.setContent(page_html(m, h));
      await page.evaluate(() => document.fonts.ready);
      const file = `${key}-${mode}${h ? '-' + String(h.n).padStart(2, '0') : ''}.jpg`;
      await page.screenshot({ path: path.join(__dirname, 'covers', file), type: 'jpeg', quality: 88 });
    }
  await browser.close();
})();

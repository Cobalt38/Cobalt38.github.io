"""Makes the two PDFs behind the "Save as PDF" button: one continuous page per language, no page breaks.
GitHub runs it at every push (.github/workflows/site.yml); to try it here:  python tools/make-pdf.py
Needs a Chromium browser (Edge or Chrome); set BROWSER to its path if it is not found."""
import glob, os, pathlib, shutil, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
BROWSERS = [os.environ.get('BROWSER', ''), shutil.which('google-chrome') or ''] + [p for pattern in (
    'C:/Program Files*/Google/Chrome/Application/chrome.exe',
    'C:/Program Files*/Microsoft/Edge/Application/msedge.exe',
    'C:/Program Files*/Microsoft/EdgeCore/*/msedge.exe') for p in glob.glob(pattern)]

CSS = '''
* { -webkit-print-color-adjust:exact !important; print-color-adjust:exact !important; }
html { font-size:15px; }
html, body { margin:0; background:var(--card); }
.lang-bar { display:none; }
.cv-wrap { width:1000px; max-width:none; margin:0; padding:0; grid-template-columns:320px 680px; animation:none; }
.sidebar, .main-col { border-radius:0; }
.sidebar { padding:2.6rem 2rem 2rem; }
.main-col { border-left:none; box-shadow:none; padding:2.6rem 2.6rem 2rem; }
.photo-ring { width:190px; height:190px; padding:4px; }
.profile-text, .project-desc { max-width:none; }
.section { margin-top:2.1rem; }
.exp-entry { row-gap:0; margin-bottom:1.1rem; padding-bottom:1.1rem; }
.exp-entry .exp-company { margin-bottom:0; }
/* education and interests move to the sidebar, so the two columns end together */
.sidebar .edu-entry { display:block; margin-bottom:0.8rem; }
.sidebar .edu-dot { display:none; }
.sidebar .edu-title { color:var(--sb-strong); font-size:0.82rem; }
.sidebar .edu-title span { display:block; color:var(--sb-text-3) !important; font-family:'DM Sans',sans-serif; font-size:0.8rem; }
.qr-tile { margin:0 auto; }
.sidebar .edu-sub { color:var(--sb-text-3); font-size:0.76rem; line-height:1.45; }
.sidebar .interests-row { gap:0.35rem; margin:0; }
.sidebar .int-chip { font-size:0.72rem; padding:0.2rem 0.7rem; background:var(--sb-tag-bg); color:var(--sb-tag-ink); border:1px solid var(--sb-tag-line); }
'''

JS = r'''
document.documentElement.setAttribute('data-theme', 'light');
applyLang('%s');
(function () {
  var side = document.querySelector('.sidebar'), blocks = side.querySelectorAll('.sidebar-section');
  function move(selector, before) {
    var from = document.querySelector(selector), box = document.createElement('div'), label = document.createElement('div');
    box.className = 'sidebar-section'; label.className = 'sidebar-label';
    label.innerHTML = from.querySelector('.section-title').innerHTML;
    from.querySelector('.section-title').remove();
    box.append(label); while (from.firstChild) box.append(from.firstChild);
    from.remove(); side.insertBefore(box, before);
  }
  // university on its own line: the dash before it goes
  document.querySelectorAll('.edu-title').forEach(function (t) { t.firstChild.textContent = t.firstChild.textContent.replace(/\s*\u2014\s*$/, ''); });
  move('.s-edu', blocks[1]); move('.s-int', null);
  document.querySelectorAll('.hidden').forEach(function (el) { el.remove(); });
  // the sheet is exactly as tall as the content
  document.fonts.ready.then(function () {
    var h = Math.ceil(document.querySelector('.cv-wrap').getBoundingClientRect().height), s = document.createElement('style');
    s.textContent = '@page { size:1000px ' + (h + 1) + 'px; margin:0 } .cv-wrap { height:' + h + 'px; }';
    document.head.append(s);
  });
})();
'''


def start(browser, lang, tmp):
    site = tmp / lang
    site.mkdir()
    for name in ('qr.js', 'foto-profilo-2026.jpg', 'favicon.webp', 'cv.js'):
        shutil.copy(ROOT / name, site)
    # the PDF uses the screen look: paper rules off, screen rules always on
    css = (ROOT / 'cv.css').read_text(encoding='utf-8').replace('@media print', '@media not all').replace('@media screen and', '@media')
    (site / 'cv.css').write_text(css + CSS, encoding='utf-8')
    (site / 'make.js').write_text(JS % lang, encoding='utf-8')
    html = (ROOT / 'index.html').read_text(encoding='utf-8')
    (site / 'index.html').write_text(html.replace('</head>', '<script src="make.js" defer></script></head>'), encoding='utf-8')
    out = tmp / f'{lang}.pdf'
    return out, subprocess.Popen([browser, '--headless=new', '--disable-gpu', '--no-first-run', f'--user-data-dir={tmp / ("profile-" + lang)}',
        '--no-pdf-header-footer', '--virtual-time-budget=8000', f'--print-to-pdf={out}', (site / 'index.html').as_uri()],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


browser = next((b for b in BROWSERS if b and os.path.isfile(b)), None)
if not browser:
    sys.exit('No Edge or Chrome found: set BROWSER to its path')
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    jobs = {lang: start(browser, lang, pathlib.Path(d)) for lang in ('en', 'it')}
    for lang, (out, job) in jobs.items():
        try:
            job.wait(45)
        except subprocess.TimeoutExpired:
            job.kill()
        if not out.is_file():
            sys.exit(f'{lang}: the browser made no PDF')
        # without the web fonts the layout is wrong: better no PDF than an ugly one
        for font in (b'Syne', b'DMSans'):
            if font not in out.read_bytes():
                sys.exit(f'{lang}: font {font.decode()} not loaded')
        pages = out.read_bytes().count(b'/Type /Page\n')
        if pages != 1:
            sys.exit(f'{lang}: expected 1 page, got {pages}')
        shutil.copy(out, ROOT / f'Mario-Bonanno-CV-{lang}.pdf')
        print(f'Mario-Bonanno-CV-{lang}.pdf', out.stat().st_size // 1024, 'KB')

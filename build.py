"""Build index.html (the whole app, one self-contained file) from src/app.src.html + the open fonts in fonts/.
Usage: python3 build.py            (writes index.html at the repo root, ready for GitHub Pages)
Branding and the repo link can be changed with environment variables: CVT_BRAND_NAME, CVT_BRAND_URL, CVT_REPO_URL.
Accounts (optional): CVT_BACKEND_URL (the Apps Script web app /exec URL) and CVT_GOOGLE_CLIENT_ID. Without them the app runs in local mode (no login, data in the browser)."""
import base64, json, os
from pathlib import Path
R = Path(__file__).resolve().parent
# site.env (optional) holds the public deployment settings for the hosted site: CVT_BACKEND_URL, CVT_GOOGLE_CLIENT_ID
if (R / 'site.env').exists() and not os.environ.get('CVT_LOCAL'):
    for ln in (R / 'site.env').read_text().splitlines():
        if '=' in ln and not ln.startswith('#'): k, v = ln.split('=', 1); os.environ.setdefault(k.strip(), v.strip())
fonts = {f.name: base64.b64encode(f.read_bytes()).decode() for f in sorted((R / 'fonts').glob('*.ttf'))}
assert len(fonts) == 8, 'expected the 8 TTFs in fonts/'
s = (R / 'src' / 'app.src.html').read_text()
for k, v in {'__FONTS__': json.dumps(fonts),
             '__WS_LOGO_SVG__': json.dumps((R / 'assets' / 'weschool-logo.svg').read_text()).replace('</', '<\\/'),
             '__BACKEND_URL__': os.environ.get('CVT_BACKEND_URL', ''),
             '__GOOGLE_CLIENT_ID__': os.environ.get('CVT_GOOGLE_CLIENT_ID', ''),
             '__BRAND_NAME__': os.environ.get('CVT_BRAND_NAME', 'Tanmay Narnaware'),
             '__BRAND_URL__': os.environ.get('CVT_BRAND_URL', 'https://tanmayportfolio.me'),
             '__REPO_URL__': os.environ.get('CVT_REPO_URL', 'https://github.com/tanmay7264/cv-tailor')}.items():
    assert k in s, k
    s = s.replace(k, v)
out = Path(os.environ.get('CVT_OUT', R / 'index.html'))
out.write_text(s)
print('built', out.name, len(s))

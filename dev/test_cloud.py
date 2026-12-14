"""Accounts mode end to end: Google sign-in (mocked GIS) -> Apps Script backend (real Code.gs on an in-memory Sheet) ->
first-time setup saved to the Sheet -> plan -> approve -> CV saved to the Sheet -> second user can't see it -> shared key cap -> delete my data.
Run: python3 dev/test_cloud.py"""
import base64, json, os, subprocess, sys, time, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
_src=(Path(__file__).parent/'test_e2e.py').read_text(); _ns={'__file__':str(Path(__file__).parent/'test_e2e.py')}
exec(_src[:_src.index('def route(page):')], _ns); MOCK, MAP, V = _ns['MOCK'], _ns['MAP'], _ns['V']  # reuse the AI mock and CDN map
R = Path(__file__).resolve().parent; ROOT = R.parent; PORT = 8765
BACKEND = 'https://script.google.com/macros/s/TESTDEPLOY/exec'; CID = 'test-client.apps.googleusercontent.com'
env = dict(os.environ, CVT_BACKEND_URL=BACKEND, CVT_GOOGLE_CLIENT_ID=CID)
subprocess.run(['python3', 'build.py'], cwd=ROOT, env=dict(env, CVT_LOCAL='1', CVT_OUT=str(R / 'index_cloud.html')), check=True, capture_output=True)
srv = subprocess.Popen(['node', str(R / 'gas_mock_server.js'), str(PORT)], stdout=subprocess.PIPE); time.sleep(1.2)
def jwt(email, name):
    p = base64.urlsafe_b64encode(json.dumps({'aud': CID, 'email': email, 'name': name, 'exp': int(time.time()) + 3600}).encode()).decode().rstrip('=')
    return 'eyJhbGciOiJSUzI1NiJ9.' + p + '.valid-signature'
GIS = lambda tok: """window.google={accounts:{id:{initialize(o){window.__gcb=o.callback;},prompt(){},disableAutoSelect(){},
 renderButton(el){ const b=document.createElement('button'); b.id='gsiBtn'; b.textContent='Sign in with Google'; b.onclick=()=>window.__gcb({credential:%s}); el.innerHTML=''; el.appendChild(b);}}}};""" % json.dumps(tok)
ok = True
def check(c, m):
    global ok; print(('PASS ' if c else 'FAIL ') + m); ok = ok and c
def dump(): return json.loads(urllib.request.urlopen(f'http://127.0.0.1:{PORT}/__dump').read())
def page_for(b, email, name, ai_mock=True):
    pg = b.new_page(viewport={'width': 1400, 'height': 1000}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    def cdn(r): u = r.request.url.split('cdn.jsdelivr.net/npm/')[1]; r.fulfill(path=str(V / MAP[u]), content_type='application/javascript')
    pg.route('https://cdn.jsdelivr.net/npm/**', cdn)
    pg.route('https://accounts.google.com/gsi/client', lambda r: r.fulfill(body=GIS(jwt(email, name)), content_type='application/javascript'))
    def be(r):
        req = urllib.request.Request(f'http://127.0.0.1:{PORT}/', data=(r.request.post_data or '').encode(), method=r.request.method)
        r.fulfill(body=urllib.request.urlopen(req).read(), content_type='application/json', headers={'access-control-allow-origin': '*'})
    pg.route(BACKEND, be)
    if ai_mock: pg.add_init_script(MOCK)
    pg.goto((R / 'index_cloud.html').as_uri()); return pg, errs
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        # 1) student signs in, sets up the profile, builds a CV (AI via the in-browser mock = "own key" path)
        pg, errs = page_for(b, 'student1@college.edu', 'Student One')
        pg.wait_for_selector('#login:not([hidden])'); check(pg.is_visible('#gsiBtn'), 'login screen with Google button')
        check(pg.is_hidden('#app'), 'app hidden until signed in')
        pg.click('#gsiBtn'); pg.wait_for_selector('#setup:not([hidden])', timeout=15000)
        check('student1@college.edu' in pg.inner_text('#setupBody'), 'first-time setup after first sign-in, account shown')
        pg.click('#suDemo'); pg.click('#setupSave'); pg.wait_for_selector('#app:not([hidden])', timeout=15000)
        d = dump(); prof = d['book']['Profiles']
        check(len(prof) == 2 and prof[1][0] == 'student1@college.edu' and 'Alex Morgan' in ''.join(map(str, prof[1][7:])), 'profile saved to the Sheet')
        check(d['book']['Users'][1][0] == 'student1@college.edu', 'user row created right under the header (even with checkbox rows below)')
        pg.check('input[name="tpl"][value="standard"]'); pg.click('#exampleJd'); pg.click('#go')
        pg.wait_for_selector('#evBox:not([hidden])', timeout=30000); pg.click('#evSkip')
        pg.wait_for_selector('#planBox:not([hidden])', timeout=60000)
        pg.wait_for_function('!document.querySelector("#proc")||document.querySelector("#proc").hidden||getComputedStyle(document.querySelector("#proc")).display==="none"', timeout=60000)
        pg.click('#approve'); pg.wait_for_selector('#finalBox:not([hidden])', timeout=90000)
        pg.wait_for_function('LASTINFO&&LASTINFO.pages', timeout=90000); pg.wait_for_timeout(1500)
        pg.click('#svSave'); pg.wait_for_function('SVROWS.length>=1', timeout=15000)
        d = dump(); cvs = d['book']['CVs']
        check(len(cvs) == 2 and cvs[1][1] == 'student1@college.edu' and cvs[1][5] == 'Acme Fintech' and cvs[1][6] == 'Associate Product Manager', 'CV saved to the Sheet with company and role')
        rec = json.loads(''.join(map(str, cvs[1][9:])))
        check(rec.get('jd', '').startswith('Job Title') and rec['cv']['name'] == 'Alex Morgan' and rec.get('plan'), 'Sheet row holds JD, final CV and plan')
        check(pg.evaluate('LASTINFO.pages') == 1, 'PDF is one page')
        pg.click('#dl'); pg.wait_for_timeout(800); check(any(s.endswith('.pdf') for s in pg.evaluate('window.__saved||[]')), 'PDF downloads locally')
        # reopen from the Sheet after reload (session persists in this tab)
        pg.reload(); pg.wait_for_selector('#app:not([hidden])', timeout=15000); pg.wait_for_function('SVROWS.length>=1', timeout=15000)
        pg.click('#svList button[data-sv="open"]'); pg.wait_for_selector('#finalBox:not([hidden])', timeout=30000)
        check(pg.evaluate('CV&&CV.name') == 'Alex Morgan', 'saved CV reopens from the Sheet after reload')
        check(not errs, 'no page errors (student 1) ' + str(errs[:2]))
        pg.close()
        # 2) a second student sees nothing of student 1, and has no shared key
        pg2, errs2 = page_for(b, 'student2@college.edu', 'Student Two', ai_mock=False)
        pg2.wait_for_selector('#login:not([hidden])'); pg2.click('#gsiBtn'); pg2.wait_for_selector('#setup:not([hidden])', timeout=15000)
        check(pg2.evaluate('SVROWS.length') == 0, 'student 2 sees no CVs of student 1')
        r = pg2.evaluate("api('getCV',{id:%s}).then(x=>'leak:'+JSON.stringify(x)).catch(e=>e.code)" % json.dumps(cvs[1][0]))
        check(r == 'forbidden', 'student 2 cannot read student 1\'s CV by id (' + str(r)[:40] + ')')
        r = pg2.evaluate("api('ai',{prompt:'hi'}).then(()=>'ran').catch(e=>e.code)")
        check(r == 'owner_key_off', 'shared key is off by default')
        pg2.close()
        # 3) admin (owner) gets the shared key with a daily cap of 3
        pg3, _ = page_for(b, 'owner@example.com', 'Owner', ai_mock=False)
        pg3.wait_for_selector('#login:not([hidden])'); pg3.click('#gsiBtn'); pg3.wait_for_selector('#setup:not([hidden])', timeout=15000)
        check(pg3.evaluate('ME.ownerKey') is True, 'admin has the shared key')
        res = [pg3.evaluate("cloudSample.json('x').then(j=>j.echo).catch(e=>e.code)") for _ in range(4)]
        check(res[:3] == ['owner-key-ok'] * 3 and res[3] == 'daily_cap', 'shared key works, then stops at the daily cap ' + str(res))
        check('owner-secret' not in pg3.content(), 'owner key never reaches the browser')
        pg3.close()
        # 4) forged token is refused
        pg4, _ = page_for(b, 'x@y.z', 'X'); pg4.wait_for_selector('#login:not([hidden])')
        r = pg4.evaluate("(IDT='a.%s.forged', api('me').then(()=>'in').catch(e=>e.code))" % base64.urlsafe_b64encode(json.dumps({'aud': CID, 'email': 'x@y.z', 'exp': int(time.time()) + 999}).encode()).decode().rstrip('='))
        check(r == 'bad_token', 'forged ID token refused')
        pg4.close()
        # 5) student 1 deletes all data
        pg5, _ = page_for(b, 'student1@college.edu', 'Student One'); pg5.wait_for_selector('#login:not([hidden])'); pg5.click('#gsiBtn')
        pg5.wait_for_selector('#app:not([hidden])', timeout=15000); pg5.click('#openSetup'); pg5.wait_for_selector('#suDelAcct')
        pg5.click('#suDelAcct'); pg5.click('#suDelAcct'); pg5.wait_for_selector('#login:not([hidden])', timeout=15000)
        d = dump()
        check(not any('student1@college.edu' in json.dumps(v) for k, v in d['book'].items() if k != 'Log'), 'delete my data removes the user, profile and CVs')
        check(len(d['book']['Log']) > 1 and all(r and r[0] != '' for r in d['book']['Log'][1:]), 'log rows are contiguous')
        pg5.screenshot(path=str(R / 'shot_login.png'))
        b.close()
finally:
    srv.terminate()
print('ALL OK' if ok else 'SOME FAILED'); sys.exit(0 if ok else 1)

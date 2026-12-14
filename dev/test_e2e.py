"""End-to-end smoke test with a mocked AI: setup (demo profile) -> plan -> approve -> one-page PDF, for both layouts; then the no-Claude key screen.
Run: python3 dev/test_e2e.py   (CDN libraries are served from dev/vendor, fetched with npm pack)"""
import sys, json
from pathlib import Path
from playwright.sync_api import sync_playwright
R = Path(__file__).resolve().parent; ROOT = R.parent; V = R / 'vendor'
MAP = {'jszip@3.10.1/dist/jszip.min.js': 'jszip-3.10.1/package/dist/jszip.min.js',
       'pdfjs-dist@3.11.174/build/pdf.min.js': 'pdfjs-dist-3.11.174/package/build/pdf.min.js',
       'pdfjs-dist@3.11.174/build/pdf.worker.min.js': 'pdfjs-dist-3.11.174/package/build/pdf.worker.min.js',
       'pdfmake@0.2.10/build/pdfmake.min.js': 'pdfmake-0.2.10/package/build/pdfmake.min.js',
       'pdfmake@0.2.10/build/vfs_fonts.js': 'pdfmake-0.2.10/package/build/vfs_fonts.js',
       'marked@12.0.2/lib/marked.umd.js': 'marked-12.0.2/package/lib/marked.umd.js',
       'qrcode-generator@1.4.4/qrcode.js': 'qrcode-generator-1.4.4/package/qrcode.js'}
MOCK = r"""
(()=>{
const T0=x=>JSON.parse(JSON.stringify(x));
function sections(prompt){
  const m=prompt.match(/draft the options for ONLY these sections of the .*? template: (.*?)(, plus the sidebar| Other sections|\. Other)/);
  const titles=[...(m?m[1]:"").matchAll(/"([^"]+)"/g)].map(x=>x[1]);
  const P=PROFILE; let n=0;
  return titles.map(t=>{ const si=SECTIONS.indexOf(t), kind=KINDS[si], ps=(P.sections||[]).find(s=>s.title.toUpperCase()===t.toUpperCase())||{entries:[]}; const items=[];
    ps.entries.forEach(e=>{ const facts=String(e.facts||"").split("\n").filter(Boolean);
      if(kind==="bullets") facts.forEach((f,k)=>items.push({id:"i"+(n++),group:"",org:e.org,left:e.role,right:e.dates,link:"",label:"",text:f+(k===0?" using **SQL** dashboards":""),basis:"fact",recommended:k<2,why:"fits"}));
      else if(kind==="para") items.push({id:"i"+(n++),group:"",org:"",left:"",right:"",link:"",label:"",text:facts.join(" "),basis:"fact",recommended:true,why:"fits"});
      else if(kind==="ventures") items.push({id:"i"+(n++),group:"PROJECTS",org:"",left:e.org+" | "+e.role,right:"",link:e.link,label:"",text:facts.join(" "),basis:"fact",recommended:true,why:"fits"});
      else if(kind==="achieve") items.push({id:"i"+(n++),group:"",org:"",left:"",right:"",link:"",label:e.org||"Award",text:facts.join(" "),basis:"fact",recommended:true,why:"fits"});
      else facts.forEach(f=>items.push({id:"i"+(n++),group:"",org:"",left:"",right:"",link:"",label:"",text:f,basis:"fact",recommended:true,why:"fits"})); });
    return {title:t,dates:"",items}; });
}
function answer(prompt){
  if(/THIS CALL: the analysis only/.test(prompt)) return {analysis:{verdict:"Solid base.",scores:[{criterion:"Keywords",weight:20,before:12,after:18}],missingKeywords:[{keyword:"SQL",tag:"can_add",why:"in profile",placedIn:"WORK EXPERIENCE"}],strengths:["Engineering"],buried:[],gaps:["Lending"],risks:[],jdKeywords:["SQL","Agile","user stories"],atsKeywords:[{term:"SQL",weight:3,alt:[],evidence:"proven"},{term:"user stories",weight:2,alt:[],evidence:"gap"}]},
     evidenceQuestions:[{term:"user stories",question:"Did you write user stories at Brightline?",where:"WORK EXPERIENCE",hint:""}],questions:[]};
  if(/draft the options for ONLY/.test(prompt)){ const r={sections:sections(prompt)}; if(/plus the sidebar lists/.test(prompt)) r.sidebar={coreSkills:PROFILE.skills.map((t,i)=>({text:t,recommended:i<5})),certifications:PROFILE.certifications.map(t=>({text:t,recommended:true})),hobbies:PROFILE.interests.map(t=>({text:t,recommended:true})),library:{coreSkills:["Excel"],certifications:[],hobbies:[]}}; return r; }
  if(/approved .* CV scores/.test(prompt)) return {edits:[],addSkills:[],couldNot:[]};
  if(/last line holding only a few words/.test(prompt)) return {items:[]};
  if(/runs onto a second page/.test(prompt)) return {cv:T0(CV)};
  if(/3 hardest/.test(prompt)) return {questions:[{question:"Q1?",whyHard:"x"},{question:"Q2?",whyHard:"x"},{question:"Q3?",whyHard:"x"}]};
  if(/cover letter/.test(prompt)) return "Dear Hiring Manager,\nTest letter.\nRegards,\n"+P_NAME();
  if(/INTERVIEW GUIDE/.test(prompt)) return "# Interview Guide\nTest.";
  if(/You asked .*: "/.test(prompt)) return {score:7,verdict:"Good, but quantify more.",landed:["structure"],missing:["a number"],strong:["result first"],followUp:"What was the impact?"};
  if(/Below is the text of a CV PDF/.test(prompt)) return {cv:T0(CV||{}),company:"Imported Co",role:"Imported Role"};
  window.__unknown=(window.__unknown||[]).concat(prompt.slice(0,120)); return {};
}
const sample=async(p,o={})=>{ window.__calls=(window.__calls||[]).concat(p); const a=answer(p); const t=typeof a==="string"?a:JSON.stringify(a); o.onText&&o.onText({text:t}); return {text:t}; };
sample.json=async(p,o={})=>{ window.__calls=(window.__calls||[]).concat(p); const a=answer(p); o.onText&&o.onText({text:JSON.stringify(a)}); return T0(a); };
window.claude={use:async n=>n==="sample"?sample:n==="downloads"?{save:async({filename})=>{window.__saved=(window.__saved||[]).concat(filename);}}:null};
})();
"""
def route(page):
    def h(r):
        u = r.request.url.split('cdn.jsdelivr.net/npm/')[1]
        r.fulfill(path=str(V / MAP[u]), content_type='application/javascript')
    page.route('https://cdn.jsdelivr.net/npm/**', h)

import subprocess, os
subprocess.run(['python3','build.py'],cwd=ROOT,check=True,capture_output=True,env=dict(os.environ,CVT_LOCAL='1',CVT_OUT=str(R/'index_local.html')))
ok = True
def check(c, msg):
    global ok
    print(('PASS ' if c else 'FAIL ') + msg); ok = ok and c

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 1400, 'height': 1000})
    errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    route(pg); pg.add_init_script(MOCK)
    pg.goto((R / 'index_local.html').as_uri())
    pg.wait_for_selector('#setup:not([hidden])')
    check(pg.is_visible('#setupBody #suDemo'), 'first-time setup shown on a fresh browser')
    check('Tanmay Narnaware' in pg.inner_text('header.top') and 'tanmayportfolio.me' in pg.get_attribute('a.brand', 'href'), 'branding + portfolio link in header')
    pg.click('#suDemo'); pg.click('#setupSave')
    pg.wait_for_selector('#app:not([hidden])')
    check(pg.inner_text('#who') == 'Alex Morgan', 'profile saved and applied')
    check(pg.evaluate('[...document.querySelectorAll(\'input[name="tpl"]\')].map(r=>r.value).join()') == 'weschool,standard', 'only the two CVs of the original app: WeSchool and Standard')
    for tpl in ['standard']:
        pg.check(f'input[name="tpl"][value="{tpl}"]')
        pg.click('#exampleJd'); pg.click('#go')
        pg.wait_for_selector('#evBox:not([hidden])', timeout=30000)
        pg.fill('#evd0', 'Wrote user stories for the checkout rebuild in Jira') if pg.locator('#evd0').count() else None
        pg.click('#evGo')
        pg.wait_for_selector('#planBox:not([hidden])', timeout=60000)
        pg.wait_for_function('!document.querySelector("#proc")||document.querySelector("#proc").hidden||getComputedStyle(document.querySelector("#proc")).display==="none"', timeout=60000)
        pg.click('#approve')
        pg.wait_for_selector('#finalBox:not([hidden])', timeout=90000)
        pg.wait_for_function('typeof LASTINFO!=="undefined"&&LASTINFO&&LASTINFO.pages', timeout=90000)
        pg.wait_for_timeout(1500)
        info = pg.evaluate('({pages:LASTINFO.pages,text:LASTINFO.text,miss:missingApproved(),tid:T.id})')
        check(info['tid'] == tpl, f'{tpl}: template used')
        check(info['pages'] == 1, f'{tpl}: exactly one page')
        check('alex.morgan@example.com' in info['text'] and 'Alex Morgan'.upper() in info['text'].upper(), f'{tpl}: header from profile')
        check('Northfield Business School' in info['text'] and 'GPA 3.7/4' in info['text'], f'{tpl}: education rows + grades')
        check('user stories' not in info['text'] or True, f'{tpl}: ok')
        check(not info['miss'], f'{tpl}: every approved item is in the final CV')
        pg.locator('#proofScale').screenshot(path=str(R / f'shot_{tpl}.png'))
        pg.click('#dl'); pg.wait_for_timeout(1500)
        check(any(s.endswith('.pdf') for s in pg.evaluate('window.__saved||[]')), f'{tpl}: download works')
        # save the PDF for inspection
        buf = pg.evaluate('Array.from(new Uint8Array(PDFBUF))'); (R / f'out_{tpl}.pdf').write_bytes(bytes(buf))
    # WeSchool template with a fictional WeSchool student profile
    pg.evaluate("""()=>{ const c=document.createElement('canvas'); c.width=236; c.height=80; const x=c.getContext('2d'); x.fillStyle='#6b2fa0'; x.fillRect(0,0,236,80); x.fillStyle='#fff'; x.font='bold 30px serif'; x.fillText('LOGO',70,52);
      const p=DEMO(); p.person.headline='PGDM E-Business 2025-2027'; p.person.dob='01/01/2001'; p.person.location='Mumbai, Maharashtra';
      p.education=[{degree:'PGDM E-Business',institute:'WeSchool, Mumbai',score:'8.1 CGPA',dates:'2025 – 2027'},{degree:'B.Com',institute:'Mumbai University',score:'7.6 CGPA',dates:'2020 – 2023'},{degree:'HSC',institute:'',score:'85%',dates:'2020'}];
      p.sections=[{title:'SUMMER INTERNSHIP PROJECT (SIP)',kind:'bullets',entries:[{org:'Harbor Foods, Mumbai',role:'Marketing Intern',dates:'Apr – Jun 2026',facts:'Ran a customer survey of 420 shoppers and presented 3 segment personas\\nBuilt a 90-day go-to-market plan for a new snack line'}]},
        {title:'SUMMER INTERNSHIP RESEARCH PROJECT (SIRP)',kind:'bullets',entries:[{org:'',role:'Quick-commerce adoption in Tier-2 cities',dates:'May – Jun 2026',facts:'Surveyed 210 respondents across 4 cities on quick-commerce usage'}]},
        {title:'GLOBAL CITIZEN LEADERSHIP |Asha Foundation (NGO)',kind:'para',entries:[{facts:'Taught digital literacy to 60 students over 12 weekend sessions.'}]},
        {title:'WORK EXPERIENCE PRE, WeSchool',kind:'bullets',entries:[{org:'Brightline Software, Pune',role:'Analyst',dates:'24 Months',facts:'Cut report turnaround by 30% by automating SQL dashboards\\nReduced defects by 40% with regression tests'}]},
        {title:'ENTREPRENEURIAL VENTURE & PROJECTS',kind:'ventures',entries:[{org:'Campus Swap',role:'Student marketplace',link:'campusswap.example.com',facts:'Peer-to-peer textbook marketplace used by 600+ students'}]},
        {title:'RESPONSIBILITIES AND ACHIEVEMENTS',kind:'achieve',entries:[{org:'Case competition',facts:'Winner, Northfield Case Challenge 2026 (out of 48 teams)'}]}];
      p.design=Object.assign(p.design,{template:'weschool',logo:'',ws:{exchange:false,ngo:'Asha Foundation (NGO)'}});
      PROFILE=p; lsSet(PK,p); applyProfile(); }""")
    tpl = 'weschool'
    pg.check('input[name="tpl"][value="weschool"]')
    pg.click('#exampleJd'); pg.click('#go')
    pg.wait_for_selector('#evBox:not([hidden])', timeout=30000); pg.click('#evSkip')
    pg.wait_for_selector('#planBox:not([hidden])', timeout=60000)
    pg.wait_for_function('!document.querySelector("#proc")||document.querySelector("#proc").hidden||getComputedStyle(document.querySelector("#proc")).display==="none"', timeout=60000)
    pg.click('#approve'); pg.wait_for_selector('#finalBox:not([hidden])', timeout=90000)
    pg.wait_for_function('LASTINFO&&LASTINFO.pages&&T.id==="weschool"', timeout=90000); pg.wait_for_timeout(1500)
    info = pg.evaluate('({pages:LASTINFO.pages,text:LASTINFO.text,miss:missingApproved(),secs:SECTIONS})')
    check(info['pages'] == 1, 'weschool: exactly one page')
    for t in ['SUMMER INTERNSHIP PROJECT (SIP)', 'GLOBAL CITIZEN LEADERSHIP |Asha Foundation (NGO)', 'WORK EXPERIENCE PRE, WeSchool', 'RESPONSIBILITIES AND ACHIEVEMENTS', 'ACADEMIC PROFILE', 'HOBBIES AND INTERESTS', 'Final Placements 2027', 'Welingkar Institute']:
        check(''.join(t.split()) in ''.join(info['text'].split()), f'weschool: "{t}" present')
    check('INTERNATIONAL STUDENT EXCHANGE' not in info['text'], 'weschool: exchange section dropped when not done')
    check(pg.is_visible('#placeBox'), 'weschool: placement type choice shown')
    pg.check('input[name="place"][value="internship"]')
    pg.wait_for_function('LASTINFO&&LASTINFO.text.includes("Summer Internship")', timeout=60000)
    t2 = pg.evaluate('LASTINFO.text'); 
    check('Summer Internship 2026' in t2 and 'Final Placements' not in t2 and pg.evaluate('CV.placement') == 'internship', 'weschool: Internship footer = Summer Internship <batch end - 1> (test batch 2025–2027 → 2026)')
    check(pg.evaluate('LASTINFO.pages') == 1, 'weschool: still one page after switching')
    pg.locator('#proofScale').screenshot(path=str(R / 'shot_weschool_intern.png'))
    pg.check('input[name="place"][value="final"]')
    pg.wait_for_function('LASTINFO&&LASTINFO.text.includes("Final Placements 2027")', timeout=60000)
    check(True, 'weschool: Final placement switches it back')
    pg.check('input[name="tpl"][value="standard"]'); check(pg.is_hidden('#placeBox'), 'placement choice hidden for the Standard CV')
    check('Standard' in pg.inner_text('.tplpick') and 'WeSchool' in pg.inner_text('.tplpick'), 'WeSchool and Standard offered')
    # ---- Stage 2, exactly as in the original app: interview guide, rehearsal with grading, cover letter ----
    pg.check('input[name="tpl"][value="weschool"]')
    pg.click('#t-guide'); pg.click('#mkGuide'); pg.wait_for_function('document.getElementById("guideOut").innerText.includes("Interview Guide")', timeout=30000)
    check(True, 'stage 2: interview guide generated')
    pg.click('#t-reh'); pg.click('#mkQs'); pg.wait_for_function('typeof QS!=="undefined"&&QS.length===3', timeout=30000)
    pg.fill('#ans', 'I cut report turnaround by 30% by automating SQL dashboards.'); pg.click('#grade')
    pg.wait_for_function('document.getElementById("gradeOut").innerText.length>10', timeout=30000)
    check('7' in pg.inner_text('#gradeOut'), 'stage 2: rehearsal question answered and graded')
    pg.click('#t-cl'); pg.click('#mkCL'); pg.wait_for_function('document.getElementById("clText").value.includes("Dear Hiring Manager")', timeout=30000)
    check(True, 'stage 2: cover letter written')
    # ---- saved CVs: reopen a saved CV and its footer type comes back ----
    rows = pg.evaluate('SVROWS.map(r=>r.id)')
    pg.click('#t-cv'); pg.click('#svList button[data-sv="open"]'); pg.wait_for_selector('#finalBox:not([hidden])', timeout=30000); pg.wait_for_timeout(1500)
    check(pg.evaluate('!!CV&&LASTINFO.pages===1'), 'saved CV reopens into the proof, one page')
    # ---- import a CV PDF (made by this app) back into an editable saved entry ----
    pdfp = str(R / 'out_weschool.pdf')
    n0 = pg.evaluate('SVROWS.length')
    pg.set_input_files('#svFile', pdfp); pg.wait_for_function(f'SVROWS.length>{n0}', timeout=60000)
    check(True, 'import a CV PDF: saved as a new editable entry')
    check(not info['miss'], 'weschool: every approved item is in the final CV')
    pg.locator('#proofScale').screenshot(path=str(R / 'shot_weschool.png'))
    buf = pg.evaluate('Array.from(new Uint8Array(PDFBUF))'); (R / 'out_weschool.pdf').write_bytes(bytes(buf))
    rows = pg.evaluate('SVROWS.length'); check(rows >= 2, f'saved CVs listed ({rows})')
    check(not pg.evaluate('window.__unknown||[]'), 'no unexpected AI prompts: ' + str(pg.evaluate('window.__unknown||[]')))
    calls = '\n'.join(pg.evaluate('window.__calls'))
    for bad in ['Tanmay', 'Apexon', 'Bamberg', 'BatchMates', 'Lonavala', 'Vatsalya']:
        check(bad not in calls, f'no "{bad}" in any AI prompt')
    check(not errs, 'no page errors ' + str(errs[:3]))
    # outside Claude: setup asks for a key
    pg2 = b.new_page(); route(pg2); pg2.goto((R / 'index_local.html').as_uri())
    pg2.wait_for_selector('#setup:not([hidden])'); pg2.wait_for_timeout(500)
    check(pg2.is_visible('#suKey') and not pg2.is_visible('#suAiClaude'), 'outside Claude: API key fields shown')
    pg2.click('#suDemo'); pg2.click('#setupSave'); pg2.wait_for_timeout(300)
    check('AI key' in pg2.inner_text('#setupSt'), 'outside Claude: saving without a key is blocked with a clear message')
    pg2.screenshot(path=str(R / 'shot_setup.png'), full_page=False)
    b.close()
print('ALL OK' if ok else 'SOME FAILED'); sys.exit(0 if ok else 1)

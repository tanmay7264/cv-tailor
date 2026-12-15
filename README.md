# CV Tailor

**A truthful, one-page, ATS-checked CV for every job description, built from your own facts.**

Free and open source (MIT). Built by [Tanmay Narnaware](https://tanmayportfolio.me).

CV Tailor is one HTML file that runs in your browser. You fill in your profile once. After that, for each job you paste the JD and the tool:

1. **Scores your fit** out of 100, the way a recruiter would. It lists the 5 missing keywords that cost you the most, each tagged *Can add*, *Stretch* or *Real gap*.
2. **Asks evidence questions.** For each JD term your profile doesn't prove, it asks one specific question ("Did you write user stories at Brightline?"). If you answer yes, that becomes a fact it can use. If you answer no, the term stays a gap and never appears on your CV.
3. **Plans every section with options.** You get 3–4 final-wording bullets per role, in the XYZ form ("did X, measured by Y, by doing Z"). Some are facts, some are labelled reframes, and each comes with the ATS points it earns. A live preview shows the real PDF while you pick.
4. **Builds the PDF.** It fits exactly one page: the largest text size that fits, then line spacing down to the bottom. It aims for an ATS score of 95 and never accepts less than 90 while there are terms you can still prove. It never invents a number, title, employer or date, and it checks that every figure on the CV traces back to your profile.
5. **Prepares you for the interview.** You get a line-by-line interview guide, a rehearsal of the 3 hardest questions with grading, and a cover letter under 300 words.

Every final CV is saved. You can reopen it, edit it in place, download it again, rename it or delete it. You can also import an older CV PDF.

---

## Try it

**Option A: GitHub Pages (no install).** Open the hosted page (see the repo's *About* link), complete the first-time setup, add your API key, and start.

**Option B: run it locally.** Download `index.html` and open it in Chrome, Edge or Firefox. That's it. There's no server and no build step.

**Option C: inside Claude (no API key).** Upload `index.html` to a Claude chat and ask Claude to publish it as an artifact, or open it where Claude runs artifacts. Claude then does the AI work on your Claude plan, and your saved CVs go to your Claude account.

## First-time setup

The first time you open the page, a setup screen asks for:

| Part | What to enter |
|---|---|
| **Start fast** | Upload your current CV (PDF or DOCX) and the AI fills everything in for you to check. You can also import a profile file you exported earlier, or load the demo. |
| **AI access** | Pick a provider, a model and your API key (not needed inside Claude). |
| **About you** | Name, headline, email, phone, LinkedIn, portfolio (used for the QR code), GitHub and city. Date of birth is optional. |
| **Education** | Degree, institute, grade and dates, newest first. These rows are copied onto every CV exactly. |
| **CV sections** | Your own sections, in your own order. Each one has a layout: bullets per role, paragraph, projects/ventures, "Label: text" achievements, or a plain list. Write facts one per line, with real numbers. |
| **Skills and more** | Skills, certifications, languages and interests. There's also a box for any other true facts, and one for rules the AI must always follow. |
| **Design** | *WeSchool CV* (the fixed WeSchool placement format, see below), *Standard CV* (one column, the most ATS-friendly, for off-campus applications) or *Sidebar CV* (two columns), font (Garamond or Times New Roman), accent colour, A4 or US Letter, QR code, logo, footer text and where education goes. |

You can change all of this later under **Profile & settings**.

### WeSchool template

For WeSchool (Welingkar) PGDM students, the WeSchool layout reproduces the final-placements CV exactly. Its layout never changes:

- **Look:** lavender section bars, Times New Roman throughout, one A4 page, and the institute footer. For each CV the student picks **Final placement** (footer "Final Placements <batch end year>") or **Summer internship** for juniors (footer "Summer Internship 2027" for the 2026–2028 batch); years come from the batch end year in their profile. Sections with nothing in them, like SIP on a first-year internship CV, are left off.
- **Sidebar:** DOB, Mobile, Email, LinkedIn and ADDRESS, then a QR code to your portfolio, the ACADEMIC PROFILE timeline, CORE SKILLS, CERTIFICATIONS, LANGUAGES and HOBBIES AND INTERESTS.
- **Main sections, always in this order:** SUMMER INTERNSHIP PROJECT (SIP) · SUMMER INTERNSHIP RESEARCH PROJECT (SIRP) · INTERNATIONAL STUDENT EXCHANGE, <COUNTRY> (only if you did one) · GLOBAL CITIZEN LEADERSHIP |<NGO> · WORK EXPERIENCE PRE, WeSchool · ENTREPRENEURIAL VENTURE & PROJECTS · RESPONSIBILITIES AND ACHIEVEMENTS.

In setup you only enter your exchange country, your GCL NGO and your placements year. The WeSchool logo is built in (top right). The AI then maps your profile facts into these fixed sections.

## Accounts mode: Google sign-in with data in your Google Sheet

Running CV Tailor for a class or a whole college? Deploy the small Google Apps Script backend in `backend/`. You get:

- **Sign in with Google** for every student; signup is open.
- **Saved data in your Google Sheet:** every profile and every CV, with student, company, role, JD, ATS score, plan and final CV. Students can reopen their CVs on any device.
- **Downloads stay local:** PDFs download to the student's device.
- **Keys:** students bring their own AI key, which stays in their browser. You can also switch on **your** key for chosen students, with a daily cap, by ticking a box in the Sheet. Your key never reaches the browser.
- **Delete my account and all my data**, one click for each student.

The step-by-step setup (Sheet, Apps Script, OAuth client ID, deploy, build) is in [`backend/README.md`](backend/README.md). Without a backend, the app runs in local mode: no login, and everything is saved in the browser.

## AI providers

| Provider | Default model | Get a key |
|---|---|---|
| **Groq (free key, the default)** | `openai/gpt-oss-120b` | console.groq.com/keys — free; per-minute limits apply, the tool waits and retries when Groq asks |
| Anthropic (Claude) | `claude-sonnet-5-5` | console.anthropic.com |
| OpenAI | `gpt-6.2-sol` | platform.openai.com |
| Google Gemini | `gemini-flash-latest` | aistudio.google.com |
| OpenAI-compatible (OpenRouter, Groq, xAI, Together, a local LM Studio/Ollama server, …) | any | set the base URL |

You can type any model id your key can use. Stronger models write better plans. The tool asks for long, structured answers, so very small models may fail the format checks.

## Privacy

- **Your profile, saved CVs and API key stay in your browser** (localStorage), or in your Claude account when you run the tool inside Claude. There's no backend, no analytics and no tracking.
- Prompts go **only to the AI provider you pick**, directly from your browser.
- **Export profile** gives you a JSON backup. The API key is never included in it.
- Clearing site data in your browser deletes everything.

## How it stays truthful

- The AI may only reword and choose from your facts: your profile, the facts you add for a run, and your answers to the evidence questions.
- *Reframes* describe work your real role plausibly involved, in the JD's words, and are labelled so you decide. They never add numbers.
- After the build, a check lists every figure on the CV that isn't in your facts.
- Real gaps are never added. If they cap your score, the tool reports the honest ceiling.

## For developers

```
src/app.src.html   the whole app (HTML, CSS, JS)
fonts/             Liberation Serif + EB Garamond (SIL OFL 1.1), embedded in the PDF
build.py           embeds the fonts and branding and writes index.html
index.html         the built app (what GitHub Pages serves)
dev/test_e2e.py    Playwright end-to-end test with a mocked AI (local mode)
dev/test_cloud.py  accounts mode: real Code.gs on an in-memory Sheet, mocked Google sign-in
backend/Code.gs    the Apps Script backend
```

```bash
python3 build.py                 # rebuild index.html after editing src/app.src.html
python3 dev/test_e2e.py          # needs: pip install playwright && playwright install chromium
python3 dev/test_cloud.py        # also needs node
```

The libraries load from jsDelivr: pdfmake 0.2.10, pdf.js 3.11.174, JSZip 3.10.1, marked 12.0.2 and qrcode-generator 1.4.4. To run the test offline, put those npm packages in `dev/vendor/` (see the paths in the test).

**Host your own copy:** fork the repo, then go to *Settings → Pages → Deploy from branch → `main` / root*. If you redistribute it, please keep the "Built by" credit (MIT asks you to keep the copyright notice).

## Credits and licence

Built by **Tanmay Narnaware**: [tanmayportfolio.me](https://tanmayportfolio.me) · [LinkedIn](https://www.linkedin.com/in/ktanmayn).

Code: MIT, see `LICENSE`. The WeSchool logo (`assets/weschool-logo.svg`) belongs to S P Mandali's Prin. L. N. Welingkar Institute of Management Development and Research. It's included only so students can make the institute's placement CV format, and it isn't covered by the MIT licence. Fonts: SIL Open Font License 1.1, see `fonts/OFL.txt`.

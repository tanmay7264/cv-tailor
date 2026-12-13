# CV Tailor backend: Google sign-in + Google Sheet

This optional backend turns CV Tailor into a multi-user app:

- **Sign-in:** students sign in with Google. There are no passwords to store.
- **Saved data:** every profile and every CV is saved to **your** Google Sheet. That includes the user, company, role, JD, ATS score, the plan and the final CV.
- **PDFs:** they still download to the student's own device.
- **AI keys:**
  - Students bring their own key, which stays in their browser.
  - You can also switch on **your** key for chosen accounts, with a daily cap. Your key lives in Script Properties and never reaches the browser.

Everything runs on a free Google account.

## Setup (about 15 minutes)

### 1. The Sheet and the script
1. Create a Google Sheet, for example "CV Tailor – Data".
2. Open **Extensions → Apps Script**, delete the sample code and paste the contents of `Code.gs`. Save.
3. Choose `setup` in the function menu and click **Run**. Approve the permissions; the script only uses this spreadsheet and outbound fetches. This creates the tabs **Users, Profiles, CVs, Usage** and **Log**.

### 2. A Google sign-in client ID
1. Go to [console.cloud.google.com](https://console.cloud.google.com) and create a project, or reuse one.
2. **Google Auth Platform → Branding:** enter the app name, your support email and your developer email. Under **Audience**, choose External and **Publish** the app. The scopes are only `openid`, `email` and `profile`, which need no Google review.
3. **Clients → Create client → Web application.**
   - Under **Authorized JavaScript origins**, add `https://<your-github-username>.github.io`.
   - For local testing, also add `http://localhost:8000`.
4. Copy the **Client ID** (it ends in `.apps.googleusercontent.com`).

### 3. Script Properties
In Apps Script, open **Project Settings → Script Properties** and add these:

| Property | Value |
|---|---|
| `GOOGLE_CLIENT_ID` | the client ID from step 2 (required) |
| `ADMIN_EMAILS` | your email; admins always get the shared key |
| `AI_PROVIDER` | `anthropic`, `openai` or `gemini` (only if you share your key) |
| `AI_MODEL` | for example `claude-sonnet-5-5`, `gpt-6.2-sol` or `gemini-flash-latest` |
| `AI_KEY` | your API key (only if you share it) |
| `DAILY_CAP` | shared-key AI calls per user per day; the default is 40, and one CV takes about 5–8 |

### 4. Deploy
1. Click **Deploy → New deployment → Web app**.
2. Set **Execute as** to **Me** and **Who has access** to **Anyone**. "Anyone" is right here: every call still needs a valid Google sign-in.
3. Copy the **Web app URL**, which ends in `/exec`.
4. After you change `Code.gs`, use **Deploy → Manage deployments → Edit → New version**. The URL stays the same.

### 5. Build the site with your backend
Put the two values in `site.env` (it is read by `build.py`), or pass them as environment variables:
```bash
CVT_BACKEND_URL="https://script.google.com/macros/s/…/exec" \
CVT_GOOGLE_CLIENT_ID="….apps.googleusercontent.com" \
python3 build.py
```
Commit `index.html` and push. GitHub Pages serves it.

The client ID and the `/exec` URL are public by design. Your API key is the only secret, and it stays in Script Properties.

## Running it (the Sheet is your admin panel)
- **Users:** one row per student.
  - Tick **ownerKey** to give a student your shared key.
  - Set **dailyCap** to override the cap for that student.
  - Set **status** to `blocked` to lock an account.
- **Profiles:** each student's latest profile. Name, headline, phone and template have their own columns; the full profile is stored as JSON across the columns from H onward.
- **CVs:** one row per saved CV, with student, created and updated times, title, company, role, template and ATS score. The full record (JD, analysis, plan and final CV) is stored as JSON from column J onward.
- **Usage:** shared-key AI calls per student per day.
- **Log:** sign-ups, CVs created, deletions and errors.

## Limits and responsibilities
- **Apps Script quotas** on a free account: about 20,000 outside calls a day, 30 runs at once and 6 minutes per call. That's plenty for a few hundred students. A Google Workspace account has higher limits.
- **Shared-key AI** isn't streamed: the student sees the result when it's complete. Students using their own key get live streaming.
- **Personal data:** you hold students' personal data, so India's DPDP Act applies to you.
  - The sign-in screen tells students what is stored.
  - **Profile & settings → Delete my account and all my data** erases a student's rows.
  - Keep the Sheet private: share it only with people who need it.

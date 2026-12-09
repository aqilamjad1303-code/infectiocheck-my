# Put InfectioCheck MY online so the judges can open it (Streamlit Community Cloud, free)

## A. Deploy (about 15 minutes)
1. Create a free account at github.com, then click **New repository**. Name it `infectiocheck-my`.
   Choose **Public** (easiest for judges) or Private (then invite judges by email, see C).
2. Click **uploading an existing file** and drag in EVERYTHING inside this folder
   (app.py, pages/, engine/, database/, assets/, requirements.txt ...). Click **Commit changes**.
   `app.py` must be at the top level of the repository, not inside another folder.
3. Go to share.streamlit.io and sign in with GitHub.
4. Click **Create app** and choose the repository, branch `main`, and main file `app.py`. Click **Deploy**.
5. After a few minutes you get a link like `https://your-name-infectiocheck-my.streamlit.app`.

## B. Make sure judges can open it
- Public app: just give them the link.
- Open the link in a private/incognito window yourself to test it, without being logged in.

## C. If you keep the app private
- Open the app, click **Share** (top right), enter each judge's email, click **Invite**.
  Judges receive the link by email. Only one private app is allowed on the free plan.

## D. Before the judging period
- A free app goes to sleep after 12 hours without visitors. A sleeping app shows a
  "Zzzz" page with a **Yes, get this app back up!** button; waking takes about a minute.
  Open the link yourself shortly before judging, and write in your abstract:
  "If the page shows 'Zzzz', click the wake-up button and wait about one minute."
- Saved assessments on the free host are temporary. The demo data and scenarios still work.
- Use synthetic data only.

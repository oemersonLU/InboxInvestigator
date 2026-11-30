# Putting Inbox Investigator online (Render)

These files go into your **InboxInvestigator** GitHub repository. Keep the same folders.

| File | Where it goes | Why |
|---|---|---|
| `inbox_investigator/ii_access.py` | `inbox_investigator` folder (new file) | Lets in only store subscribers and demo users |
| `inbox_investigator/app.py` | replaces the existing one | 2 added lines that switch the lock on |
| `requirements.txt` | top level, replaces existing | adds `gunicorn` (Render's web server) and pins scikit-learn to the version the model was trained with |
| `.gitignore` | top level, replaces existing | allows the trained model to be uploaded |
| `.python-version` | top level (new) | tells Render to use Python 3.13.5 |
| `models/current.json` + `models/logreg-tfidf-….joblib` | `models` folder | the trained model, about 2.4 MB |

The model can't be trained on Render: training needs about 1.7 GB of memory and the free plan has 512 MB. The finished model only needs about 200 MB to run. It was trained on the CSVs in your `data/raw` folder (validation F1 0.991).

`run.bat` on your own PC still works exactly as before. The lock only turns on when `II_STORE_URL` is set, which happens only on Render.

## Upload to GitHub
1. Open the **InboxInvestigator** repository on GitHub.
2. Click **Add file → Upload files**. Drag in the contents of this folder (`inbox_investigator`, `models`, `requirements.txt`, `.gitignore`, `.python-version`). Folders keep their place, and matching files are replaced.
3. Click **Commit changes**.

## Create the Render service
1. Go to render.com, sign up with GitHub, then click **New → Web Service** and pick **InboxInvestigator**. If it isn't listed, click "Configure GitHub" and give Render access to that repository.
2. Fill in:
   - **Language:** Python 3
   - **Branch:** main
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn "inbox_investigator.app:create_app()" --workers 1 --threads 4 --timeout 120`
   - **Instance Type:** Free
3. **Environment Variables**, then **Add**:

   | Key | Value |
   |---|---|
   | `II_STORE_URL` | your store link, e.g. `https://oemersonlu.github.io/YOUR-STORE-REPO-NAME/` |
   | `II_HANDOFF_SECRET` | a long made-up phrase. Must match `appHandoffSecret` in the store's `js/config.js` |
   | `FLASK_SECRET_KEY` | any other long random text |
   | `PYTHON_VERSION` | `3.13.5` (backup in case the `.python-version` file didn't upload) |

4. Click **Deploy Web Service**. The first build takes a few minutes. When it says **Live**, copy the link at the top, e.g. `https://inboxinvestigator.onrender.com`.

## Connect the store
In the **store** repository, edit `js/config.js`:
```js
appUrl: "https://inboxinvestigator.onrender.com/",
appHandoffSecret: "the same phrase as II_HANDOFF_SECRET",
```
Commit. Done: paying or starting the demo now opens the real program.

## Good to know
- **Spin-down:** free Render services go to sleep after 15 minutes without visitors, and the next visit takes about a minute to wake them. Open the link a few minutes before presenting.
- **History resets:** Render's free disk is wiped on restart and spin-down, so the History and Review pages start empty again. Checking emails isn't affected.
- **Shared pages:** the app was built for one person on one PC, so online, everyone shares the same History and Review queue. That's fine for a class demo. Say so if asked, and use sample emails, not personal ones.
- **Model metrics page:** this is empty online, because metrics come from `train.bat` on your PC. Use `results/results_table.md` for your paper.

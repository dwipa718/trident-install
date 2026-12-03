# my-flask-app

    pip install -r requirements.txt
    python app.py        # http://localhost:3000

Add `pages/pricing.html` and it is served at `/pricing` immediately in debug mode (no restart needed). Dynamic segments like `pages/blog/[slug].html` map to `/blog/<slug>` and pass `slug` to the template. Files or folders starting with `_` (such as `pages/_drafts/`) are ignored. Reusable pieces are Jinja macros in `components/`; shared shells are in `layouts/`.

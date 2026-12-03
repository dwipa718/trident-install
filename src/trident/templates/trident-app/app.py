"""app.py: file-based routing for Flask, in the spirit of Next.js.

Every .html file under pages/ becomes a route automatically:
    pages/index.html        ->  /
    pages/about.html        ->  /about
    pages/blog/index.html   ->  /blog
    pages/blog/[slug].html  ->  /blog/<slug>  (passes `slug` to template)
Files or folders starting with "_" and 404.html are not routed.
"""
import platform
import re
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, abort, jsonify, render_template
from jinja2 import FileSystemLoader

APP_NAME = "My App"
BASE = Path(__file__).parent
PAGES = BASE / "pages"
DYNAMIC_SEGMENT_RE = re.compile(r"^\[([A-Za-z_][A-Za-z0-9_]*)\]$")

app = Flask(__name__)
# Templates are addressed from the project root: "pages/...", "layouts/...", "components/..."
app.jinja_loader = FileSystemLoader(str(BASE))

_route_cache = None


def discover_pages():
    """Return a list of route dicts for every routable page under pages/."""
    routes = []
    for f in sorted(PAGES.rglob("*.html")):
        rel = f.relative_to(PAGES).with_suffix("")
        if any(part.startswith("_") for part in rel.parts) or rel.name == "404":
            continue

        parts = list(rel.parts)
        if parts[-1] == "index":
            parts.pop()

        segments = []
        is_dynamic = False
        for part in parts:
            match = DYNAMIC_SEGMENT_RE.match(part)
            if match:
                is_dynamic = True
                segments.append(("param", match.group(1)))
            else:
                segments.append(("static", part))

        url = "/" + "/".join(
            f"<{val}>" if kind == "param" else val for kind, val in segments
        )
        label = parts[-1].replace("-", " ").title() if parts else "Home"
        routes.append(
            {
                "url": url,
                "template": f.relative_to(BASE).as_posix(),
                "label": label,
                "segments": segments,
                "is_dynamic": is_dynamic,
            }
        )

    # Static routes match before dynamic routes; deeper static specificity wins.
    routes.sort(key=lambda r: (r["is_dynamic"], len(r["segments"]), r["url"]))
    return routes


def get_routes():
    """Return cached routes in production; rescan pages/ automatically in debug mode."""
    global _route_cache
    if app.debug or _route_cache is None:
        _route_cache = discover_pages()
    return _route_cache


def match_page(req_path: str):
    """Match a request path against discovered pages, returning (template, params)."""
    req_parts = [p for p in req_path.strip("/").split("/") if p]
    for route in get_routes():
        segments = route["segments"]
        if len(segments) != len(req_parts):
            continue
        params = {}
        matched = True
        for (kind, val), req_part in zip(segments, req_parts):
            if kind == "static":
                if val != req_part:
                    matched = False
                    break
            else:
                params[val] = req_part
        if matched:
            return route["template"], params
    return None, {}


@app.context_processor
def inject_globals():
    top_level = [
        {"url": r["url"], "label": r["label"]}
        for r in get_routes()
        if not r["is_dynamic"] and r["url"].count("/") <= 1
    ]
    return {"nav_links": top_level, "app_name": APP_NAME}


@app.get("/api/hello")
def hello():
    return jsonify(
        message="Hello from Flask",
        python=platform.python_version(),
        time=datetime.now(timezone.utc).strftime("%H:%M:%S UTC"),
    )


@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_page(path):
    template, params = match_page(path)
    if template is None:
        abort(404)
    return render_template(template, **params)


@app.errorhandler(404)
def not_found(_):
    return render_template("pages/404.html"), 404


if __name__ == "__main__":
    app.run(debug=True, port=3000)

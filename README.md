# Security Signal: a free static blog

Write posts as Markdown files; a short Python script builds the whole site
(home, posts, topic pages, archive, RSS, sitemap and a daily-refreshed
"Exploited vulnerabilities" page from the public CISA KEV catalogue).

## 1. Try it on your computer
    pip install markdown
    python build_site.py
Open `docs/index.html` in a browser. Use `--offline` to skip the CISA download.

## 2. Make it yours
Edit the settings at the top of `build_site.py`: site name, tagline, author,
topics, `SITE_URL` (needed for RSS and sitemap) and `BASE_PATH`.

## 3. Add a post
Create `content/posts/my-post.md`:

    ---
    title: My post title
    date: 2026-12-01
    topic: Vulnerabilities
    summary: One-sentence summary shown on cards and in search results.
    ---
    Your Markdown here.

Add `draft: true` to hide a post. Put images or a logo in `static/`; they are
copied to the site root (reference them as `/logo.png`, or with your BASE_PATH).

## 4. Publish for free on GitHub Pages (automatic)
1. Create a GitHub repository and upload this folder (including `.github`).
2. Settings > Pages > Source: **GitHub Actions**.
3. Set `SITE_URL` to your Pages address, and `BASE_PATH` to `"/repo-name"`
   if the site lives at `username.github.io/repo-name`.
4. Push. The workflow builds and deploys on every push and once a day.

Netlify or Cloudflare Pages also work: build command `python build_site.py`,
publish directory `docs`, and `pip install markdown` as the install step.

## Content rules
Publish your own writing, or content you hold the rights to. The vulnerability
page uses public CISA data. Do not copy articles, images or branding from other sites.

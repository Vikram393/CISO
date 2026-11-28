---
title: Welcome: how this site is built
date: 2026-11-27
topic: SOC and Operations
summary: A static site generated from Markdown files, hosted free, with a daily-refreshed feed of exploited vulnerabilities.
Every post is a Markdown file in `content/posts/`. A short build script turns them into plain HTML pages, topic pages, an archive and an RSS feed.
The Exploited vulnerabilities page is rebuilt each day from the public CISA Known Exploited Vulnerabilities Catalog, so it stays current without any manual work.
To add a post, create a new `.md` file with a small header (title, date, topic, summary) and push it to the repository.

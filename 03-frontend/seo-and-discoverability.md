---
id: frontend.seo-and-discoverability
status: draft
owner: Frontend Engineering
last_reviewed: 2026-12-10
next_review: 2027-06-10
---
# SEO and discoverability

## Objective

Make public pages that should be found reachable, understandable and indexable by search engines and link previews, and keep pages that should not be found out of results, through correct HTTP status codes, crawlable links, server-rendered content, canonical URLs, sitemaps, localized-page annotations and structured data, without tricks that search engines treat as spam.

## Scope

Covers technical search engine optimization for public web pages: rendering and crawlability, HTTP status codes and redirects, titles and descriptions, canonical URLs and duplicates, `robots.txt` and robots directives, sitemaps, localized and multi-regional pages (`hreflang`), structured data, link previews (Open Graph), URL design, images, and keeping private and staging content out of results. It does not cover content strategy, keyword research or advertising. Page speed and Core Web Vitals are in [rendering and performance](rendering-and-performance.md); localization itself is in [internationalization and localization](internationalization-and-localization.md); headings, landmarks and alternative text, which also help search engines, are in [accessibility](accessibility-and-semantic-html.md). Applications behind sign-in usually need only the "keep out of results" rules.

## Current context (checked 2026-12-10)

- Google processes JavaScript pages in three phases (crawling, rendering, indexing) and queues pages for rendering, so content that exists only after client-side JavaScript runs may be indexed later or not at all. Google's guidance still recommends server-side rendering or pre-rendering, because not every crawler or link-preview bot runs JavaScript.
- Google's JavaScript guidance for single-page applications: an error route must not answer `200 OK`; either redirect to a URL that returns `404`, or add `noindex` to the error page. A JavaScript-injected canonical URL must match the one in the original HTML.
- `x-default` in `hreflang` marks the page for languages and regions not otherwise listed, such as a language selector.
- The sitemap protocol limits one sitemap file to 50,000 URLs and 50 MB uncompressed; larger sites use a sitemap index.

## Engineering principles

- **Serve the content in the HTML.** What a crawler must index is in the server response, not only in data fetched after hydration.
- **One URL per piece of content.** Duplicates are consolidated with redirects and canonical URLs, not left for the search engine to guess.
- **Status codes tell the truth.** A missing page is a `404` or `410`; a moved page is a permanent redirect; a temporary outage is a `503`.
- **Control indexing with the right tool.** `robots.txt` controls crawling; `noindex` controls indexing; authentication controls access. They are not interchangeable.
- **Describe pages for people first.** Titles, descriptions and structured data must match what the visible page says.

## Requirements

### Rendering and crawlability

1. Pages meant to be found MUST deliver their primary content, title, description, canonical link and structured data in the server response, through server rendering, static generation or pre-rendering. Client-only rendering is acceptable for signed-in application screens, not for public landing, product, article or documentation pages.
2. Navigation MUST use real links (`<a href="/pricing">`) with resolvable URLs. Crawlers do not click buttons or run `onClick` handlers, and do not follow fragment-only (`#/route`) URLs as separate pages.
3. Do not block CSS, JavaScript or image files that are needed to render the page in `robots.txt`.

### Status codes and redirects

4. Return `404` (or `410` for content deliberately removed) for missing pages, including routes a single-page application does not recognize. A "not found" view served with `200` is a soft 404 and MUST be fixed by a real status or `noindex`.
5. Use permanent redirects (`301` or `308`) when a URL moves, redirect each old URL to its closest equivalent rather than to the home page, and avoid redirect chains. Use `503` with `Retry-After` for planned downtime, not `200` with a maintenance page.

### Titles, descriptions and canonical URLs

6. Every indexable page MUST have a unique, descriptive `<title>` and a `<meta name="description">` written for people, generated from the page's content rather than one site-wide value.
7. Every indexable page MUST declare its canonical URL with an absolute `<link rel="canonical">` that points to itself or to the preferred duplicate, uses the production host and scheme, and agrees with redirects, sitemaps and internal links. Normalize tracking parameters, trailing slashes, letter case and `http`/`www` variants to one form.

### Controlling indexing

8. Use `noindex` (`<meta name="robots" content="noindex">` or the `X-Robots-Tag` header) for pages that may be crawled but must not appear in results, such as internal search results and thin filtered views. A page blocked in `robots.txt` cannot be crawled, so its `noindex` is never seen and the URL can still be listed from links elsewhere.
9. Private content MUST be protected by authentication, not by `robots.txt` or `noindex`. `robots.txt` is public and lists the paths it hides.
10. Staging, preview and review environments MUST NOT be indexable: put them behind authentication, and also send `X-Robots-Tag: noindex` so an exposed one stays out of results. Make sure the production build does not ship the staging directive.

### Sitemaps, localized pages and structured data

11. Publish an XML sitemap of canonical, indexable URLs (no redirects, errors or `noindex` pages), reference it from `robots.txt`, regenerate it when content changes, and split it with a sitemap index beyond 50,000 URLs or 50 MB uncompressed. Set `lastmod` only to the real date of meaningful change.
12. For pages available in several languages or regions, give each version its own URL (path or subdomain, not a cookie or `Accept-Language` switch on one URL), and annotate all versions with `hreflang` using BCP 47 codes. Annotations MUST be reciprocal and include a self-reference; add `x-default` for the fallback or selector page. Do not automatically redirect people or crawlers to a version based on IP or language.
13. Add structured data (JSON-LD with schema.org types) only for content visible on the page and only for types the target search engines support; validate it in CI or with the search engine's test tool. Marking up content that is not shown is a spam policy violation.
14. Provide Open Graph (`og:title`, `og:description`, `og:image`, `og:url`) on pages people share; link-preview bots generally do not run JavaScript, so these tags must be in the server response.

### URLs and media

15. Use readable, stable, lowercase URLs with hyphens, and avoid session IDs and unbounded parameter combinations in crawlable links. Faceted navigation that creates many parameter combinations must limit which combinations are linked and indexable.
16. Images that carry content need descriptive alternative text and real `<img>` elements (not CSS backgrounds) with width and height, as also required for accessibility and layout stability.

## Recommended practices

- Verify the site in the search engines' webmaster tools (Google Search Console, Bing Webmaster Tools), submit sitemaps there, and watch coverage, soft-404 and Core Web Vitals reports after releases.
- Keep a redirect map in version control for every URL change and test it in CI.
- Generate titles, descriptions, canonical links, `hreflang` and JSON-LD from one per-page metadata object so they cannot disagree.
- Use breadcrumbs with `BreadcrumbList` structured data on deep hierarchies.
- After a migration (domain, URL structure, framework), crawl the old URL list and confirm every one redirects once to a `200` page.

## Implementation examples

Head of an indexable, localized page (served in the HTML, not injected later):

```html
<html lang="es-PA">
<head>
  <title>Planes y precios | Ejemplo</title>
  <meta name="description" content="Compare los planes Básico, Equipo y Empresa, con precios en USD e ITBMS incluido.">
  <link rel="canonical" href="https://www.example.com/es-pa/precios">
  <link rel="alternate" hreflang="es-PA" href="https://www.example.com/es-pa/precios">
  <link rel="alternate" hreflang="en-US" href="https://www.example.com/en-us/pricing">
  <link rel="alternate" hreflang="x-default" href="https://www.example.com/pricing">
  <meta property="og:title" content="Planes y precios">
  <meta property="og:url" content="https://www.example.com/es-pa/precios">
  <meta property="og:image" content="https://www.example.com/og/precios.png">
  <script type="application/ld+json">
  {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
    {"@type": "ListItem", "position": 1, "name": "Inicio", "item": "https://www.example.com/es-pa/"},
    {"@type": "ListItem", "position": 2, "name": "Precios"}
  ]}
  </script>
</head>
```

A staging server that cannot be indexed even if its authentication is misconfigured (nginx):

```nginx
add_header X-Robots-Tag "noindex, nofollow" always;
```

A single-page application's unknown route answered with a real status (Express-style server fallback):

```javascript
app.get("*", (req, res) => {
  const route = matchRoute(req.path);
  res.status(route ? 200 : 404).send(renderShell(route));
});
```

Checking what a crawler receives, without JavaScript:

```bash
curl -sS -o /dev/null -w "%{http_code} %{redirect_url}\n" https://www.example.com/old-pricing
curl -sS https://www.example.com/es-pa/precios | grep -E '<title>|rel="canonical"|hreflang'
```

## Anti-patterns

- A public marketing site rendered only on the client, with an empty `<div id="root">` in the HTML.
- `200 OK` for "page not found"; every removed URL redirected to the home page.
- `Disallow:` in `robots.txt` to hide private pages, or to remove a page that already has `noindex`.
- One title and description for the whole site; canonical links pointing at the staging host or at `http://`.
- Language chosen by IP with an automatic redirect and no alternate URLs.
- Structured data that describes reviews, prices or FAQs not shown on the page.
- A staging site indexed because its `noindex` was removed for launch and never restored, or launch shipping the staging `noindex`.
- Sitemaps listing redirected, `404` or `noindex` URLs.

## Security considerations

Search engines index whatever they can reach; anything sensitive must require authentication. Do not put tokens, email addresses or other personal data in URLs, because URLs are logged, shared and indexed. `robots.txt` and sitemaps are public: do not list unreleased or administrative paths in them. Pre-rendering and link-preview services that fetch pages on request can become server-side request forgery paths if they accept arbitrary URLs; restrict them as in the [coding standard](../02-development/coding-standard.md). User-generated links should carry `rel="ugc"` or `rel="nofollow"` to discourage link spam.

## Performance considerations

Search engines use page experience signals, including Core Web Vitals; meet the budgets in [rendering and performance](rendering-and-performance.md). Server rendering improves both indexing and first contentful paint, but hydrating a large page can hurt Interaction to Next Paint; prefer static generation or partial hydration for content pages. Keep sitemaps and redirect maps cheap to serve, and do not run expensive rendering for every crawler request without caching.

## Testing requirements

- Automated tests or CI checks assert, from the raw server response, that each public template has a title, description, self-referencing canonical, the expected `hreflang` set and valid JSON-LD.
- A test requests an unknown route and asserts a `404` status; the redirect map is tested for single-hop permanent redirects.
- The production build is checked for an absent `noindex`, and staging for a present one.
- Sitemaps are validated against the protocol and contain only `200`, canonical, indexable URLs.
- After significant releases, review search console coverage and soft-404 reports.

## AI agent instructions

For public pages, keep content, title, description, canonical, `hreflang` and structured data in the server-rendered HTML, and use `<a href>` for navigation. Return real status codes for missing and moved pages. Never use `robots.txt` or `noindex` to protect private data. Do not add structured data for content that is not visible. When changing URLs, add redirects and update canonical links and sitemaps in the same change. Verify with the raw HTML response, not only the rendered page.

## Verification checklist

- [ ] Public pages deliver their content and metadata in the server response; links are real `<a href>` elements.
- [ ] Missing routes return `404` or `410`; moved URLs redirect once with `301` or `308`.
- [ ] Each indexable page has a unique title and description and a correct absolute canonical URL.
- [ ] `noindex` used for crawlable-but-hidden pages; private content requires authentication; staging is not indexable.
- [ ] Sitemap lists only canonical indexable URLs, is referenced from `robots.txt` and respects size limits.
- [ ] Localized versions have their own URLs and reciprocal `hreflang` with `x-default`.
- [ ] Structured data matches visible content and validates; Open Graph tags are server-rendered.

## References

- [Google Search Central: Understand the JavaScript SEO basics](https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics); checked 2026-12-10.
- [Google Search Central: Tell Google about localized versions of your page](https://developers.google.com/search/docs/specialty/international/localized-versions) and [How x-default can help you (May 2023)](https://developers.google.com/search/blog/2023/05/x-default).
- [Google Search Central: Manage your sitemaps with a sitemap index file](https://developers.google.com/search/docs/crawling-indexing/sitemaps/large-sitemaps) and [sitemaps.org protocol](https://www.sitemaps.org/protocol.html).
- [Google Search Central: Introduction to robots.txt](https://developers.google.com/search/docs/crawling-indexing/robots/intro) and [Block search indexing with noindex](https://developers.google.com/search/docs/crawling-indexing/block-indexing).
- [IETF RFC 9309, Robots Exclusion Protocol](https://www.rfc-editor.org/rfc/rfc9309.html).
- [Google Search Central: Consolidate duplicate URLs](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls) and [Redirects and Google Search](https://developers.google.com/search/docs/crawling-indexing/301-redirects).
- [Google Search Central: Introduction to structured data](https://developers.google.com/search/docs/appearance/structured-data/intro-structured-data) and [spam policies](https://developers.google.com/search/docs/essentials/spam-policies); [schema.org](https://schema.org/).
- [The Open Graph protocol](https://ogp.me/).

## Last reviewed

2026-12-10

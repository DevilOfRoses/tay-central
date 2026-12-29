# Tay Central

`python3 build.py` makes `dist/` (the website) and `preview.html` (private preview).
`python3 build.py check` lists every article's state and anything missing.
`python3 test.py` runs all checks on temporary copies (needs Playwright).

## Add an article
Create one file, `content/en/my-article.html`. Nothing else needs editing.

    <!--
    {
     "title": "My article",
     "description": "One sentence for Google and the guide list.",
     "topic": "living",
     "short": "The short answer.",
     "status": "draft",
     "sources": [["https://www.mom.gov.sg/...", "MOM: page name"]]
    }
    -->
    <h2>First heading</h2>
    <p>Text. Link to another guide with <a href="@bring-family">this</a>.</p>

Topics: `daily`, `working`, `living`, `family`, `pr`.
Optional: `read_next` ({"guide", "why"}), `related` (list), `whatsapp` (opening message), `order`, `featured` (1 to 5 for the homepage), `keywords`. Without them, the site picks guides from the same topic and writes a message using the title.

## Article states
| State | Needs | Where it shows |
|---|---|---|
| draft | title, description, topic, short | Private preview only |
| reviewed | sources, `reviewed` date, `reviewed_by`, and a `checks` list | Preview and staging build |
| published | all of that, plus a publish date | The only state on the live site |

Each check is `{"claim", "result", "source", "note"}`. Result is `confirmed`, `market data` or `estimate`. Anything else stops the build. `VERIFICATION.md` is made from these.

After you have read a reviewed article yourself:
`python3 build.py publish my-article` or `python3 build.py publish all`

## Settings
- **config.json**: domain, WhatsApp, email, form service, analytics, photo, languages.
- **content/topics.json**: section names, menu labels, search descriptions and the question at the end of each guide.
- **content/common-claims.json**: the three claims on the homepage.
- **budget.json**: every budget figure and tax rate. The homepage, article table and calculator all use it.
- **Photo**: put a JPG, PNG or WebP in `images/` and set `"photo"`. `"photo_small"` is an optional close-up square for the box at the end of each guide.
- **Contact form**: with `form_endpoint` empty, it prepares an email in the visitor's own app. With an address, it posts there and confirms only if the service accepts it.
- **Chinese**: set `"languages": ["en", "zh"]`, add `content/zh/<same file name>.html` and `i18n/zh.json`. Only translated articles are built, at `/zh/guides/`. Menus and main pages stay in English for now.

## Go live
Set `base_url`. Read the privacy notice and set `privacy_reviewed` to true. Publish at least one article, then set `"live": true`. The build refuses until those are done. Before that, every page is hidden from search engines. Upload the contents of `dist/` to any static host.

## Design
Colours are at the top of `site.css`: 60% white and warm neutral, 30% sign green, 10% yellow for the main button in each section. Red is only for warnings and shortfalls. The logo and topic signs use the `plate` class.

In an article, `<table class="bars">` adds a bar under the last S$ figure in each row.

## Hosting
`dist/_headers` sets security and cache rules on Cloudflare Pages and Netlify. Other hosts ignore it.

Mistakes in the settings, topics, budget or articles stop the build with a message that says what to fix.

## Automatic updates
This folder lives in a public GitHub repository, so never save private files, client details or passwords here. Netlify is linked to it and serves `dist/` as it is (see `netlify.toml`), so every save to the `main` branch goes online. Always run `python3 build.py` and `python3 test.py` before saving, and include the new `dist/`.

## Design notes

- Fonts: Fira Sans (headings, tables, buttons) and Gelasio (reading text), served from `fonts/`. Both use the SIL Open Font License; the licence texts are in the same folder.
- Colours, spacing and motion times are the variables at the top of `site.css`.
- Label a block in an article: `<div data-k="rule" data-l="MOM rule"><p>...</p></div>`. Label a table: `<table data-k="example" data-c="Caption">`. Kinds are `rule`, `mine`, `example` and `care`. Any other word stops the build with a message.
- A table with four or more columns scrolls sideways on phones and says so.
- All motion stops when a visitor's device asks for reduced motion.

## Food guides

- Stall details live in `content/stalls.json`. Put `{{stall:its-key}}` in an article to show one. Every field is required; write "I couldn't find ..." rather than guessing. After 120 days the build reminds you to check a stall again.
- Never write that Marcus visited or tasted something unless he has said so.
- Food guides use an `action` (a link to a useful next page) instead of the WhatsApp button.

## Buttons, search and visitor statistics

- `cta`, `ask_heading` and `ask_prompt` in an article change its WhatsApp button and the words above it.
- Visitor statistics and Search Console: see `MEASUREMENT.md`.
- `python3 seo_check.py` checks the finished pages for search problems. Run it after every build.
- `updated` in an article's details is the date you last added or changed something real in it. Leave it out for wording fixes. It sets the "Updated" date on the page and in the sitemap.
- `netlify_host` sends the spare netlify.app address to the real domain.

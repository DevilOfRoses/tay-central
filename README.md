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

Topics: `pr`, `daily`, `food`, `living`, `family`, `working`. Also add the file name to a stage in `content/journeys.json`; the tests fail if a guide belongs to no journey.
Optional: `read_next` ({"guide", "why"}), `related` (list), `question` (the editable line in the WhatsApp message), `scope` (who the guide is for), `cta`, `order`, `featured` (1 is the homepage's green panel, 2 the large link, 3 and 4 the list), `keywords`. Without them, the site picks guides from the same topic and writes a message using the title.

## Article states
| State | Needs | Where it shows |
|---|---|---|
| draft | title, description, topic, short | Private preview only |
| draft, held | `hold`: open questions that affect the guide's advice. It cannot move on until they are settled and removed | Private preview only, with the questions shown |
| draft, ready | `checks`, a `reviewed` date and no `hold`. `decide` lists what only the owner can judge | Private preview only, with those points shown |
| reviewed | sources, `reviewed` date, `reviewed_by`, and a `checks` list | Preview and staging build |
| published | all of that, plus a publish date | The only state on the live site |

Each check is `{"claim", "result", "source", "note"}`. Result is `confirmed`, `market data` or `estimate`. Anything else stops the build. `VERIFICATION.md` is made from these.

`python3 build.py check` shows which drafts are held and which are ready.

After you have read a ready or reviewed article yourself:
`python3 build.py publish my-article --approved-by "Your Name"`, or `publish all --approved-by "Your Name"` for every reviewed one. Drafts are always published by name. Use only the name of the person who read it.

## Settings
- **config.json**: domain, WhatsApp, email, form service, analytics, photo, languages.
- **content/journeys.json**: the three journeys: menu label, stages and contact wording. `home`, `line` and `image` are for the homepage.
- **Homepage sections**: `"home_features": ["pr", "live", "food"]` in config.json. Each one shows its first three published guides from `home` (in journeys.json, or topics.json for Local Finds). Drafts are skipped, and a section with nothing published doesn't appear.
- **content/topics.json**: topic names, which journey each belongs to, search descriptions, and what its guides offer. `"contact": "service"` gives WhatsApp buttons and needs `ask_heading`, `ask_prompt`, `cta` and `question`. `"contact": "browse"` gives a link to another page (`browse`) and, with `"pr_line": true`, one quiet line about PR. Use `service` only for something you offer today. A single guide can override its topic with its own `"contact"`.
- **content/common-claims.json**: the three claims on the About page.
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
- Guides outside PR use an `action` (a link to a useful next page) instead of the WhatsApp button. Without one they use the topic's `browse` link.
- `"review_due": "2027-01-29"` in a guide makes the build remind you when that day comes. It changes no date on the site.
- `python3 build.py check` lists every guide with its next check date and marks the late ones OVERDUE. Nothing is checked for you: read the sources, then change `reviewed` and `review_due` yourself.
- `"update_note": "One line on what changed"` puts a guide in "Recently updated" on the All guides page. It needs a real `updated` date later than `published`. Use it only when the words changed, not for a new button, a new design or a release.
- Optional stall details: `why` (dated evidence), `mrt`, `spend` and `trade`. In `known`, say plainly whether a stall is new, gaining attention or long established.
- Closing dates live in `content/centres.json`. `{{closures:toa-payoh-west}}` shows the ones still to come. Past ones drop off by themselves.
- Photos: see "Photos, drawings and video" below.
- See `NEIGHBOURHOOD-GUIDE.md` before starting a new area.

## Buttons, search and visitor statistics

- `cta`, `ask_heading`, `ask_prompt` and `question` in an article change its WhatsApp button, the words above it and the message. The message names the guide and asks the question. It never includes calculator numbers, and checklist answers go in only if the visitor ticks a box.
- Solid green is the main action, an outline is another way on, and yellow always means WhatsApp.
- Visitor statistics and Search Console: see `MEASUREMENT.md`.
- `python3 seo_check.py` checks the finished pages for search problems. Run it after every build.
- `updated` in an article's details is the date you last added or changed something real in it. Leave it out for wording fixes. It sets the "Updated" date on the page and in the sitemap.
- `netlify_host` sends the spare netlify.app address to the real domain.

## Photos, drawings and video

**Photos.** Put one good JPG in `images/photos/`, fill in its entry in `content/photos.json`, then run `python3 make_photos.py` and `python3 build.py`.
- Required: `file`, `alt`, `by`, `taken`, `licence` and `"permission": true`. For someone else's photo, also `source` and `licence_url`. The build stops if any is missing, or if the licence isn't on its list.
- Your own photos: `"licence": "Own photo"`. Ask people's permission first if they can be recognised.
- Dates: `published`, `updated` and `reviewed` are records of what happened. Never change them because the site is being released. Change `updated` only when the content of a guide changes, not its layout or pictures.
- **Swap in your own dish photo:** save it as `images/photos/<stall key>-dish.jpg` (for example `chey-sua-dish.jpg`). In `content/photos.json`, fill in the entry with the same name: `file`, `alt`, `caption`, `taken`, and `"permission": true`. Run `python3 make_photos.py` and `python3 build.py`. The general photo and its "not from this stall" label go away by themselves.
- `"illustrative": true` marks a general photo of a dish and adds the label. Never set it on a photo of the real plate.
- **Original files:** `python3 get_originals.py` downloads the photographers' full-size files, checks each licence again and remakes the web sizes. `"copy"` in `content/photos.json` says which kind each one is.
- `{{photo:key}}` shows one with its caption and credit. `{{photo-first:key}}` is for a photo at the very top of a page. An entry with no `file` shows a "Photo needed" box in the preview and nothing on the website.
- `"image": "key"` in a guide's details adds a thumbnail in lists. `image` in `content/journeys.json` sets the homepage photos. `dish_photo` in `content/stalls.json` names the general photo beside a stall.
- The Photo credits page is made from the same file.

**Drawings and charts.** All are HTML or SVG, so the words can be read aloud, translated and searched.
- `<ol class="line">`: steps on a line. `class="big"` marks a key stop and `class="wait"` a dashed wait.
- `{{budget_bars}}`: the example budgets with bars, from `budget.json`. `{{cups}}`: the coffee guide.
- `{{towns:queenstown,woodlands}}`: two towns with rents read from the neighbourhood guide.
- `{{ticklist:key}}`: a tick list from `content/checklists.json`.

**Video.** `{{video:key}}` with an entry in `content/videos.json`: `title`, `file` (MP4), `poster`, `captions` (VTT), `transcript` (a list of paragraphs), `length`, `width`, `height`. All are required. Nothing loads until the visitor presses play. Keep files under about 15 MB.

## Text that expires
- `{{until:2027-01-03}} text {{end}}` in a guide shows the text up to and including that day. The next build drops it, and the browser hides it if nobody has rebuilt since.
- A guide whose `review_due` date has arrived can't be published. Check its sources again, then update `reviewed` and `review_due`.
- `latest` in `content/stalls.json` is the date of the newest report found about a stall. Leave it empty for an established stall.

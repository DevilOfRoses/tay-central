# Search and visitor statistics

Everything here is off until you add your own details to `config.json`. No account or code has been made up.

## Turn on visitor statistics (Plausible)

1. Create an account at plausible.io and add the site as `taycentral.com`. No https, no www.
2. In Plausible, open the site's settings, then General, then Site installation, then Review. Your snippet contains an address like `https://plausible.io/js/pa-XXXXX.js`. Copy only that address.
3. In `config.json` set `"plausible_domain": "taycentral.com"` and `"plausible_script"` to that address. Do not paste the snippet into any page: the site's security policy blocks code written inside pages, and `site.js` already does that job.
4. Run `python3 build.py`, `python3 seo_check.py` and `python3 test.py`. The build updates the security policy and the privacy notice by itself. Read the privacy notice before going live.
5. In Plausible, go to Goals, Add goal, Custom event. Add these names exactly: `whatsapp_click`, `tool_used`, `enquiry_prepared`. Events stay hidden until their goal exists.
6. After going live, open the site on your phone and tap a WhatsApp button. Check that the visit and the goal appear in Plausible.

The `page`, `landing`, `article`, `place`, `tool` and `topic` details below are "custom properties". Plausible lists these as a Business plan feature. On a smaller plan you still get visits, sources and the number of each event. Check the plan before you pay.

To turn it off, empty both settings and rebuild.

## Turn on Search Console

It may already be verified another way, such as through your domain settings. Check at search.google.com/search-console first.

- **Best: whole domain.** Add a Domain property for `taycentral.com`. Google gives you a TXT record. Add it at GoDaddy with name `@`. This needs no change to the site.
- **Or: one address.** Add a URL-prefix property for `https://taycentral.com/`, choose HTML tag, and put only the code inside `content="..."` in `search_console`. Leave it there, because Google checks again.

Then submit `https://taycentral.com/sitemap.xml` under Sitemaps. A sitemap does not prove that pages are indexed. Use the Pages report or URL Inspection for that.

## What is recorded

| Event | When | What it does not mean |
| --- | --- | --- |
| `whatsapp_click` | A WhatsApp button is tapped | That a message was sent |
| `tool_used` | First use of the salary box, calculator or finished checklist, once per page | That they are a client |
| `enquiry_prepared` | The contact form filled in an email | That the email was sent |
| `enquiry_accepted` | Only if a form service is added later and accepts the enquiry | That you have read it |

| Detail | Meaning |
| --- | --- |
| `page` | Where it happened |
| `landing` | The first page opened in that browser tab |
| `article` | The guide being read, or the last one read in that tab, or `none` |
| `place` | `homepage top`, `homepage about`, `journey page`, `topic page`, `end of guide`, `phone button`, `help page`, `help page end`, `about page`, `contact page`, `PR checklist` or `contact form` |
| `tool` | Which tool |
| `topic` | The choice made in the contact form's list |

Never recorded: names, contact details, messages, search words typed on the site, salary, budget or checklist answers. Previews, copies on other addresses and the "Page not found" page load nothing.

## The first 30 days, day by day

| When | Do this |
|---|---|
| Day 1 | Note the release date. Open the homepage, one PR guide, Toa Payoh and the calculator on your phone. Send yourself one WhatsApp from each |
| Day 2 | In Search Console, submit the sitemap and ask for the homepage and the two new journey pages to be indexed |
| Day 7 | Pages indexed, crawl errors, first searches. Compare WhatsApp taps with real messages in your tracker |
| Day 14 | Which journey gets the most visits? Do people reach a guide from it? |
| Day 21 | Read ten real messages. Do they match the question the button wrote for them? |
| Day 30 | Make the three decisions at the end of this page |

Google's Core Web Vitals report needs enough real visitors before it shows anything. Until then only lab tests exist, and they are not the same thing.

## Baseline: first four weeks

Start counting on the day statistics go live. Don't compare with earlier days: there is no earlier data. Don't set targets until week 4.

| Each week, note | From |
| --- | --- |
| Pages indexed, and any reasons given for the rest | Search Console, Pages |
| Impressions, clicks and the top 10 searches | Search Console, Performance |
| Visitors, and how many came from Google | Plausible |
| Top 5 landing pages | Plausible |
| `whatsapp_click`, by guide and button place | Plausible |
| Messages received, appointments and sign-ups, by source | Your enquiry tracker |

Then work out two numbers, with the counts beside them: WhatsApp clicks per 100 visitors, and messages received per WhatsApp click. With fewer than about 100 visitors, percentages jump around, so read the counts.

At week 4 decide three things: which guide gets impressions but few clicks (improve its title), which gets visitors but no clicks (improve its next step), and which topic people search for that has no guide yet.

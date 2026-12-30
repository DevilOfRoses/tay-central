# Search and visitor statistics

Everything here is off until you add your own details to `config.json`. No account or code has been made up.

## Turn on visitor statistics (Plausible)

1. Create an account at plausible.io and add the site as `taycentral.com`. No https, no www.
2. In Plausible, open the site's settings, then General, then Site installation, then Review. Your snippet contains an address like `https://plausible.io/js/pa-XXXXX.js`. Copy only that address.
3. In `config.json` set `"plausible_domain": "taycentral.com"` and `"plausible_script"` to that address. Do not paste the snippet into any page: the site's security policy blocks code written inside pages, and `site.js` already does that job.
4. Run `python3 build.py`, `python3 seo_check.py` and `python3 test.py`. The build updates the security policy and the privacy notice by itself. Read the privacy notice before going live.
5. In Plausible, go to Goals, Add goal, Custom event. Add these names exactly: `whatsapp_click`, `consultation_click`, `checklist_completed`, `checklist_whatsapp_click`, `service_page_click`, `tool_used`, `enquiry_prepared`. Events stay hidden until their goal exists.
6. After going live, open the site on your phone and tap a WhatsApp button. Check that the visit and the goal appear in Plausible.

The `page`, `landing`, `article`, `place`, `subject`, `tool` and `topic` details below are "custom properties". Plausible lists these as a Business plan feature. On a smaller plan you still get visits, sources and the number of each event. Check the plan before you pay.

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
| `consultation_click` | An "Arrange a free consultation" button is tapped. The same tap is also in `whatsapp_click`, so don't add the two | That a consultation was agreed |
| `service_page_click` | Someone opens How I can help from another page. `page` says which guide, `place` says which part of it | That they will enquire |
| `checklist_completed` | All the checklist questions are answered, once per page | That they qualify, or will apply |
| `checklist_whatsapp_click` | The button in the checklist result is tapped. Also in `whatsapp_click` | That a message was sent |
| `tool_used` | First use of the salary box or calculator, once per page | That they are a client |
| `enquiry_prepared` | The contact form filled in an email | That the email was sent |
| `enquiry_accepted` | Only if a form service is added later and accepts the enquiry | That you have read it |

| Detail | Meaning |
| --- | --- |
| `page` | Where it happened |
| `landing` | The first page opened in that browser tab |
| `article` | The guide being read, or the last one read in that tab, or `none` |
| `place` | `homepage top`, `homepage about`, `topic page`, `topic page top`, `topic page citizenship`, `PR line`, `opening answer`, `decision point`, `beside guide`, `end of guide`, `phone button`, `service page top`, `service page side`, `service page situations`, `help page end`, `about page`, `contact page`, `PR checklist` or `contact form` |
| `subject` | `PR or citizenship` on PR pages, the checklist and the quiet PR line on other guides, or `open` for buttons on the homepage, service, About and Contact pages. It describes the button, not the person |
| `tool` | Which tool |
| `topic` | The choice made in the contact form's list |

Never recorded: names, contact details, messages, search words typed on the site, salary, budget or checklist answers. Previews, copies on other addresses and the "Page not found" page load nothing.

## From a visit to a client: count five separate things

| Step | Where the number comes from | Don't confuse it with |
|---|---|---|
| 1. Visit to a guide or the service page | Plausible | Interest in PR |
| 2. WhatsApp tap | `whatsapp_click` in Plausible | A message. People tap and close it |
| 3. Message received | Your WhatsApp, written in your tracker | A possible client |
| 4. Qualified PR or citizenship enquiry | Your judgement, in your tracker | A signed client |
| 5. Consultation held, then agreement signed | Your tracker | - |

Plausible can't see steps 3 to 5, and the site never tries to link a tap to a person.

**Sort each message you receive into one of three kinds**

| Kind | Example | Counts towards PR results? |
|---|---|---|
| Everyday | Rent, food, schools, a job offer. The site no longer invites these, so expect fewer | No. Keep it separate |
| PR or citizenship, just asking | "How long does it take?" | Not yet |
| PR or citizenship, qualified | A real situation of their own, and they want to talk about it | Yes |

Suggested meaning of "qualified", for you to change: the person wrote about their own or their family's PR or citizenship plans, holds a pass or status that ICA has a category for, and agreed to a conversation. It doesn't mean they'd be approved.

**You can sort messages without any statistics account.** The opening message names the guide, such as `I was reading "PR rejected before?"`. Messages from the homepage, service, About and Contact pages say `I found Tay Central`. The quiet PR line on other guides names that guide too, so a message can mention a housing guide and still be about PR. People can change or delete that line, so ask how they found you when it's missing.

Keep NRIC, FIN, passport numbers and documents out of the tracker.

## This version's guesses, and how to test them

These changes are based on reasoning, not visitor data. There is no "before" figure, because statistics were off. Treat the first four weeks as the baseline.

| Guess | Look at | Keep it if | Change it if |
|---|---|---|---|
| A line under the opening answer catches people who are ready to ask | Taps with place `opening answer`, against `end of guide` | It brings taps that become real messages | Few taps after 200 visits to PR guides, or people stop reading |
| The contact box works better before Sources and Read next | Taps at `end of guide` per 100 guide visits | It brings steady taps | Visits to a second guide are low |
| The side box helps on computers | `beside guide` taps | Any steady use | None after 200 visits |
| The phone button helps on the long service page | `phone button` taps on `/how-marcus-can-help/` | It brings taps the page buttons miss | It only replaces them |
| A one-line request brings more messages | Messages received per tap | It rises over time, with useful messages | You get many "Hi" messages with no question |
| The new service page brings better enquiries | Qualified enquiries among people who came from it | More are qualified | More taps, but no more qualified enquiries |

Change one thing at a time. With small numbers, read the messages themselves before trusting a percentage.

## Accounts still to set up

- **Plausible.** Create the account, then follow the steps at the top of this file. The site counts nothing until then.
- **Seven goals in Plausible:** the names in step 5 above.
- **A Plausible plan with custom properties,** if you want taps split by `place` and `subject`. Without it you see only the total.
- **Google Search Console.** Verify the domain and submit the sitemap.
- **Your tracker.** Add the message kind and the step reached, if it doesn't have them.

## From tap to client: keep four counts apart

| Count | Where it comes from |
| --- | --- |
| 1. WhatsApp taps | Plausible, `whatsapp_click` |
| 2. Messages received | Your WhatsApp and enquiry tracker |
| 3. Consultations held | Your enquiry tracker |
| 4. Agreements signed with SRP | Your enquiry tracker |

A tap is never an enquiry, and an enquiry is never a client. The site can only count the first line. The prefilled messages no longer name the page. Which page and button a tap came from is in Plausible only (`page`, `place`), so it's known only once statistics are switched on.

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
| `whatsapp_click`, by guide, button place and subject | Plausible |
| Messages received, by kind: everyday, PR just asking, PR qualified | Your enquiry tracker |
| Consultations held and agreements signed, by source | Your enquiry tracker |

Then work out three numbers, with the counts beside them: WhatsApp clicks per 100 visitors, messages received per WhatsApp click, and qualified PR enquiries per message received. With fewer than about 100 visitors, percentages jump around, so read the counts.

At week 4 decide three things: which guide gets impressions but few clicks (improve its title), which gets visitors but no clicks (improve its next step), and which topic people search for that has no guide yet.

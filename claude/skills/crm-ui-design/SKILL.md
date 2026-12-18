---
name: crm-ui-design
description: How to build a CRM, admin panel or back-office screen that looks like real working software (Pipedrive, Kommo, Close, Attio, Altegio/YCLIENTS) and not like a generic AI-generated template. Rules with numbers (background, menu, rows, statuses, kanban, a lead with its chat, an appointment book, phone layout), the signs of an "AI look" to remove, and a measured check before showing it to anyone. Use when building or restyling a CRM, dashboard, admin, table or kanban, when preparing screenshots of an interface, and when the user says it "looks like AI", "looks like a template" or "look at real software".
---

# A CRM interface that doesn't look AI-generated

Last updated: **2026-12-18**

Built from 37 real screenshots of working screens taken from the help centres and app-store pages of Pipedrive,
Kommo, Close, Attio, HubSpot, Salesforce, Freshsales, Bitrix24, RetailCRM, Altegio/YCLIENTS, Fresha and DIKIDI,
after a CRM design was rejected twice as "looks like AI". Before laying out a screen, collect 3–5 references of that
exact screen type (method below) and keep them open.

Use your brand's palette: one accent colour, a dark text colour, a secondary grey, a 1px border colour and a very light
grey backdrop. One UI font (Inter or the system font).

## The essentials in 12 lines

1. **White background.** The light grey only under kanban columns, in table headers and section headers.
2. **Radius 4–6px, 1px lines, no shadows.** Shadows only on popovers. No cards inside cards.
3. **Rows hold data, not sentences.** Not "visit at 12:00 — mark whether they came" or "Next: …". Verbs only on buttons.
4. **Table row 36–40px, row with a preview 56–64px.** On a 1440×900 first screen, 14–20 rows are visible.
5. **Status = an 8px dot with a word**, a 2–3px bar or an icon. Pills only for tags.
6. **One accent colour.** At most 4 status colours, covering at most 3 % of the screen. Red only for overdue items and
   the "waiting for reply" badge.
7. **At most 4 font sizes:** 12 / 13 / 14 / 18–20px. Grey text at most 30 %. Numbers in `tabular-nums`.
8. **Menu: white, 224–232px**, the active item on a pale accent background with accent text, weight 600. Or a dark icon
   rail of 56–64px. No wide dark menu with a big logo.
9. **Kanban:** columns 248–264px on the light grey, a 2px stage bar; cards of 3 lines, at most 80px, with one
   indicator on the right.
10. **Lead / deal card:** a 520–560px drawer on the right with ↑↓ and ✕; stages as one 32px segmented control; fields
    as "12px label above a 14px value"; one primary action.
11. **Chat:** customer on the left (light grey), you and the bot on the right (pale accent). Events as one centred line:
    "19:25 · Bot booked: Haircut, Sat 10:00 · Open".
12. **Salon / clinic: an appointment book** with staff as columns and time as rows. **Phone: no branded header**;
    a 52–56px bar, the first row within 160px of the top, actions within thumb reach (targets ≥ 44px).

References by screen:

| Screen | Look at |
|---|---|
| "Today" / inbox | Close Inbox + Pipedrive Activities + the Pipedrive drawer |
| Board | Pipedrive Pipeline, Kommo Pipeline |
| List | Attio Table, Salesforce List view |
| Lead with chat | Kommo lead with chat, Pipedrive Deal, Altegio visit window, Fresha events |
| Appointments | Altegio / YCLIENTS journal |
| Phone | Close, Pipedrive and Altegio mobile apps |

## Why the references look hand-made

Reproduce these signs:
- **Real data, including ugly data:** IDs, zeros ("0 leads: $0"), "—", full phone numbers, exact times. Long values
  are cut with "…" on one line, never wrapped.
- **Uneven blocks:** columns of different widths, sections of different heights, some fields empty. A grid of
  identical cards is the mark of a template.
- **System controls:** checkboxes, dropdowns with ▾, segmented controls, dotted filter links, 28–36px buttons with a
  grey border.
- **Icons only where they carry meaning:** activity type, channel, ⚠. No icons in front of section titles.
- **Tables look like tables:** vertical lines, a 12px header, a sort arrow, a checkbox on the left.
- **Counters instead of explanations:** "Tasks 3", "47 leads", "Emails 12".
- **Small page titles**, 16–20px, no greetings, no hero blocks.

## Signs of the "AI look" (remove them)

- 10–16px radii everywhere, shadows on cards, cards inside cards.
- Pastel 11–12px status pills; pastel circles with initials.
- An icon before every section title; ALL CAPS with a coloured dot in column headers.
- Instruction sentences in rows; the same buttons on every row (WhatsApp and "Call" × 16).
- Red in 10+ places; 7–8 font sizes; small grey text over half the screen.
- A 200px+ branded header on the phone; KPI tiles on the home screen; a huge H1 and "Good afternoon, …".
- An even grid of identical blocks with identical spacing; not a single empty value.

## The check before showing it

Screenshots in a headless browser only, never in the user's own browser window.

1. **Take screenshots** of every screen at 1440×900 and 390×844 (Playwright or Puppeteer).
2. **Measure on the page** (`page.evaluate`):

```js
() => {
  const vis = e => { const r = e.getBoundingClientRect(); return r.width && r.height && r.top < innerHeight && r.bottom > 0; };
  const els = [...document.querySelectorAll('body *')].filter(vis);
  const cs = e => getComputedStyle(e);
  const text = e => e.childNodes[0]?.nodeType === 3 ? e.textContent.trim() : '';
  const red = els.filter(e => { const m = cs(e).color.match(/\d+/g); return m && +m[0] > 180 && +m[1] < 90 && +m[2] < 90 && text(e); }).length;
  const bigRadius = els.filter(e => parseFloat(cs(e).borderTopLeftRadius) >= 10 && e.getBoundingClientRect().width > 40).length;
  const shadows = els.filter(e => cs(e).boxShadow !== 'none').length;
  const fontSizes = new Set(els.filter(text).map(e => cs(e).fontSize)).size;
  const rows = [...document.querySelectorAll('tbody tr,[data-row]')].filter(vis).length;
  return { red, bigRadius, shadows, fontSizes, rows };
}
```

   Thresholds: `red` ≤ 3 on desktop, ≤ 2 on the phone; `bigRadius` 0; `shadows` 0 (except popovers); `fontSizes` ≤ 4;
   data rows on the first desktop screen ≥ 14 for lists and queues. Also count instruction sentences in rows (0) and
   tap targets under 44px on the phone (none). Record the numbers before the redesign: after it they must drop to the
   thresholds.
3. **Put it next to the reference.** Glue your screenshot and the reference of the same screen at one height
   (`convert ours.png ref.png -resize x900 +append side-by-side.png`). Same text scale? Same density? Your screen should
   look like it could be pasted into Pipedrive's or Altegio's help pages without standing out. If it stands out, find
   why in the lists above.
4. **Awkward data test.** A very long name, an empty assignee, a zero amount, 40 leads, 8 staff columns. Nothing wraps
   to three lines, columns don't drift, empty values show "—" or an "Assign" link.
5. **Three-second test.** Open the screenshot and, within three seconds, say who is waiting for a reply and who is next
   in the schedule. On the phone, without scrolling.
6. **Report:** before / after next to the reference, and 3–5 lines on what was taken from which product. Show the
   comparison instead of saying "made it nice".

## Getting references for a new screen type

- **Help centres show the real interface:** support.pipedrive.com, support.kommo.com, help.close.com, attio.com/help,
  knowledge.hubspot.com, trailhead.salesforce.com, helpdesk.bitrix24.com, alteg.io knowledge base (this is the
  YCLIENTS interface), fresha.com help centre, docs.retailcrm.ru.
- **Mobile screens via the iTunes API:** `https://itunes.apple.com/search?term=<name>&entity=software` gives the
  `trackId`; `https://itunes.apple.com/lookup?id=<trackId>` gives `screenshotUrls`. Replace `392x696bb.png` at the end
  with `1242x2208bb.png` for full size. Skip promo frames with floating cards; take only plain screens.
- **Didn't work:** Capterra, G2, GetApp and support.yclients.com (403), help.zoho.com (rendered by script), amoCRM help
  (images loaded by script; use Kommo instead).
- Download only images, into their own folder, check `file --mime-type`, run nothing. Keep them for reference; they are
  other companies' screenshots, don't republish them.

## What not to copy

- Bitrix24: wallpapers, chevrons, an icon on every card.
- Attio: an icon before every field, pastel tags.
- HubSpot: framed cards with gear icons.
- Altegio / YCLIENTS: fully filled journal blocks, the yellow menu.
- Kommo: the dark teal card header, the Copilot panels.
- Salesforce: big chevrons, 28px amounts.
- App-store promo frames: they are ads, not the interface.

## Dark system theme

If the user's desktop prefers dark, a CRM that follows `prefers-color-scheme` will show a dark theme and the user
"won't see the changes". Decide the default theme explicitly, and run the headless check in both `colorScheme: 'light'`
and `'dark'`.

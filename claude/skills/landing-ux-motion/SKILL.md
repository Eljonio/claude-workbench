---
name: landing-ux-motion
description: UX/UI and animation for a landing or promo page by the rules of a designer and an animator — hierarchy and emphasis (at most 3 sizes, one main element, the squint test), the first screen and the offer, pricing cards, an older audience (60+), animation durations and easing curves in numbers, Disney's 12 principles translated to the web, "one action at a time" staging, scroll scenes without scroll-jacking, performance and reduced motion, the "3D render + live HTML on top via an affine matrix" technique, and what research says about lead forms. Built from 14 articles and 5 videos (NN/g, Laws of UX, Emil Kowalski, Val Head, IxDF, The Pudding, web.dev, Unbounce, Obys). Use before building or editing a landing page, promo page, first screen, pricing block or animated scene, and when the user says "add emphasis", "too fast / too dense", "unclear", "boring".
---

# Landing pages: design and animation by the rules

Last updated: **2026-12-18**

Read: NN/g (animation duration, the purpose of animation, visual hierarchy, scroll-jacking, attention and scrolling,
seniors), Laws of UX, Emil Kowalski (great animations, 7 practical tips), IxDF (Disney's 12 principles in UI), The
Pudding (scrollytelling), web.dev, Unbounce (anatomy of a landing page); videos: Val Head, Alan Becker "12 Principles",
Obys "Storytelling in Web Design", Olivier Larose "Top 5 web animation techniques", Alex Grigg "Spacing". Numbers below
come from the sources; where there is no number, it says "rule".

## 1. Hierarchy and emphasis (designer)

- **At most 3 font sizes** on a screen (small 14–16, medium 18–22, large up to ~32 for the heading; a hero number may be
  bigger, but **at most 2** such elements). If everything is large, nothing is.
- **One main element**: the largest, with the most space around it and the strongest contrast. "If everything has
  contrast, nothing stands out."
- Palette: 2 main + 2 secondary colours, no more than 3 contrast steps. Bright warm red only for errors.
- **Emphasis = one element that differs within its group (the von Restorff effect).** Few of them, or they compete and
  look like ads. Not only by colour (shape, weight, an icon). With motion, carefully.
- Build hierarchy with **weight and colour, not size**; mute secondary things instead of shrinking them to unreadable.
- Group by proximity and a shared background; a label sits right next to its number; borders come last.
- **Squint test**: blur the screenshot by 5–10 px and look at what remains. What should remain: what this is, the main
  number or offer, the button.
- Before layout, write the order down: 1) what is read first, 2) second, 3) the action.

## 2. The first screen and the page structure

- Above the fold gets 57 % of viewing time, the first two screens 74 %. Offer and main button at the top.
- Structure (Unbounce): a headline that says what the person gets → short support → **the product in use** → benefits
  before features → proof (real only) → **one goal and one main button** with specific text → a short form → the offer
  repeated mid-page → the offer and the button again at the end.
- **No false bottom**: the edge of the next block must peek into the first screen.
- Storytelling (Obys): hook → set-up → chapters with "breaks" (something unexpected so people don't get bored) →
  resolution. Content matters more than effects; animation goes where it belongs (the first screen as an "opening",
  reveal on scroll as a "play button", the breaks).
- The ending is remembered (peak-end rule), so the last block is strong. First and last items in a row are remembered
  best (serial position effect).

## 3. Pricing and choice

- Hick's law and choice overload: more options, slower decisions. The usual norm is about 3 plans; with more, chunk
  them and show one group at a time.
- **Highlight exactly one recommended plan** ("most chosen") with a badge, background or size. The most reliable trick
  (sources are blogs, not experiments).
- Each plan says **who it is for**, not a feature table. One price, large. A button on every card; stacked on the phone.
- A progress indicator like "2 of 6" helps people finish (goal-gradient effect).

## 4. An older audience (60+)

- Older users are 43 % slower, twice as likely to give up, blame themselves 90 % of the time; 45 % dislike trying new
  things.
- Body text from 16 px (12 pt), high contrast, no grey on light blue.
- Large, well-spaced buttons; nothing that needs precise aim or a drag gesture.
- Icons always with a label. Messages don't disappear on their own. **The person sets the pace**: nothing advances
  faster than it can be read.
- One idea per screen. Input forgives typos and formats (house numbers, street abbreviations).

## 5. Animation: why and how much (animator)

- Good animation has **both a purpose and a style** (Val Head). Purposes: feedback, state change, orientation, a gesture
  hint, attention, storytelling. Decoration is fine as brand tone (a mascot) but must not compete with the useful parts.
- Motion at the edge of vision can't be ignored, and "living" motion pulls attention hardest → **several animations at
  once cancel each other out**.
- **Interface durations:** 100–500 ms; feedback ~100; a large change 200–300; from 500 ms it "drags". Enter slightly
  longer than exit (300 / 200–250). Keep everything seen often under 300 ms. "If you spent a long time on an
  animation, it's too slow: cut it in half."
- **A story scene seen once** is different: it must be readable. Steps of 350–500 ms, and a **pause** between meaningful
  pieces ("let one action finish before the next starts"; text on screen needs reading time). When a client says
  "slower, one thing at a time", this is what they mean.
- **Curves:** enter with ease-out (fast start, soft stop); exit with ease-in; moving across the screen with ease-in-out;
  linear only for endless rotation or progress. Custom cubic-beziers beat keywords: a soft exit
  `cubic-bezier(.16,1,.3,1)`, with overshoot (energy, "ta-da") `cubic-bezier(.3,1.45,.5,1)`. A complex curve
  (overshoot, bounce) needs slightly more time, or it looks broken.
- Don't grow from `scale(0)`: start at 0.9–0.95 plus opacity. Press: `scale(.97)`. Grow from where the element "came
  from" (`transform-origin`).
- The more often an animation is seen, the shorter and quieter it is. Endless loops only small and "alive" (a blinking
  lamp, a gentle sway), never at the centre of attention.

## 6. Disney's 12 principles on the web

| Principle | On the page |
|---|---|
| Squash and stretch | a button or badge springs slightly on appearing and on press; keep the volume |
| Anticipation | a small opposite move before the main action (the lamp twitches → the genie flies out) |
| **Staging** | one focus at a time; the main thing in the centre or on a third; everything else holds still |
| Pose to pose | component states are key poses, with transitions between them |
| Follow-through and overlap | details don't arrive together: image → heading → caption; overshoot and settle |
| Slow in, slow out | no linear |
| Arcs | flying things fly along an arc, not a straight diagonal |
| Secondary action | supports the main one without interrupting (sparks by the price, a blinking light) |
| Timing | speed = weight and character; heavy things move slower |
| Exaggeration | exactly as much as the brand's character allows |
| Solid drawing | one light, one perspective, one kind of shadow across all images |
| Appeal | a character (mascot) builds a connection, but doesn't get in the way of the task |

## 7. Scrolling

- **Don't hijack the scroll**: native speed and direction, vertical. In NN/g tests people got lost, thought the page was
  broken, and left.
- If a scene is tied to scrolling: short, below the first screen, important text not inside it, a sticky navigation as
  an exit, a simplified or normal version on the phone.
- The most reliable pattern: **"entered the viewport → plays once"** (IntersectionObserver). "Almost all award-winning
  sites" do this (Larose).
- Pin with `position: sticky`. Compute step heights in px from `innerHeight`, not `vh` (mobile browser bars break it).
  No hover on the phone.
- CSS scroll-driven animations (`animation-timeline: view()`): Chrome/Edge 115+, Safari 26+, Firefox behind a flag
  (late 2026; check MDN). Only under `@supports`, and everything must be visible without them.

## 8. Technique

- Animate only `transform` and `opacity`; never `top/left/margin/width`. `will-change` sparingly and after measuring.
  Target 60 fps.
- `@media (prefers-reduced-motion: reduce)`: replace movement with a fade or remove it; nothing blinks; parallax and
  auto-carousels cause motion sickness.
- Frame strips (sprites) with `steps(N)`; load heavy scene images when the block is near the viewport.

## 9. Technique: a 3D render with live HTML on top

With an **orthographic** camera, a flat rectangle in the model (a TV screen, a calendar page, a floor) is a
parallelogram in the image, and an HTML block lands on it exactly with one CSS matrix
`transform: matrix(a,b,c,d,e,f)` and `transform-origin: 0 0`.

Take three corners of the rectangle in image coordinates: P0 (top left), P1 (top right), P3 (bottom left); for a block
of W×H: `a=(P1x−P0x)/W, b=(P1y−P0y)/W, c=(P3x−P0x)/H, d=(P3y−P0y)/H, e=P0x, f=P0y` (in fractions of the image width,
with the block inside a wrapper of the same aspect ratio). Let the render script write the corners to a JSON next to
the PNG. Why: one light render, while the TV screen, calendar days or Wi-Fi zones stay sharp, alive and editable as text.

Pitfalls found in practice:
- **A CSS image mask (`mask: url(…)`) doesn't work when the page is opened from disk** (file://: the browser blocks it
  and the block just disappears). Clip with `clip-path: polygon()` from the anchors in the JSON; it works everywhere.
- A fill on the floor plane lies like a film over the furniture. Show signal or light per room as a glow in the screen
  plane (`radial-gradient` + `mix-blend-mode: multiply`, `isolation: isolate` on the wrapper), clipped to the room's
  openings; on the floor only thin rings.
- Sizes inside the overlaid block in `cqw` (the wrapper has `container-type: inline-size`): they scale with the image.
- **Before adding classes to an old page, check the names are free** (`grep`): a clash with existing short class names
  once hid the pricing badges. Check in Chromium, Firefox and WebKit; the overlay should match to the pixel.

## 10. Checklist before showing it

1. Squint: on every screen one main element and the button are visible.
2. At most 3 font sizes, at most 2 large elements, one emphasis per group.
3. One thing moves at a time (plus a quiet background). There is a pause between meaningful steps.
4. Everything seen often is ≤ 300 ms; a story scene can be read on the first pass.
5. No linear, no growing from zero, overshoot only for the "gifts" (price, badge).
6. The page reads without animation and with `prefers-reduced-motion`.
7. Phone at 390 px and laptop at 1440–1920 px: no empty holes, no overlaps, buttons ≥ 44 px.
8. One recommended plan. Each card: who it is for, the price, a button.

## Lead forms: what research says

Few independent controlled studies; most data comes from vendors. Treat it as direction and decide by your own data
(the rule "changes made to move a metric" in `rules/problem-solving.md`).

- **Fewer fields usually means more submissions, but not always.** CXL: cutting 9 → 6 fields lowered conversion; fixing
  the labels gave +19 %. MarketingExperiments: a form 5 fields longer converted the same with better leads. NP Digital
  (404 landing pages, correlation): 1–2 fields > 13 %, after 3–4 fields < 10 %. The real choice is **quantity against
  quality**.
- **Sensitive fields (national ID, SSN) early are the biggest drop-off** (Code for America: high abandonment on the SSN
  page; ask later, make it optional, or offer an alternative).
- **Ordering from harmless to personal, step by step, increases disclosure** (foot-in-the-door: Ilany-Tzur & Fink,
  ICIS 2020; the classic Freedman & Fraser 1966: 52.8 % against 22.2 %).
- **Save the contact on the first step** ("email first"): someone who leaves later is still a lead. The cost is partial
  records that someone has to work.
- **Say why a field is needed** (Baymard): people give a phone number when told why; 58 % of shops don't explain; 14 %
  of buyers will never give a phone number.
- **A messenger (e.g. WhatsApp) instead of a form:** vendors claim "3–5× more enquiries" with no independent
  comparisons; Meta reports +8 % from adding WhatsApp to lead forms. Check which messenger dominates in your market.
- Form metric: (started − submitted) / started; per field, where people leave after interacting. Zuko's benchmark:
  about two thirds of starters submit.

## Sources

- NN/g: nngroup.com/articles/animation-duration · animation-purpose-ux · visual-hierarchy-ux-definition ·
  scrolljacking-101 · scrolling-and-attention · usability-seniors-improvements
- Laws of UX: lawsofux.com · lawsofux.com/von-restorff-effect
- Emil Kowalski: emilkowal.ski/ui/great-animations · emilkowal.ski/ui/7-practical-animation-tips
- IxDF: ixdf.org/literature/article/ui-animation-how-to-apply-disney-s-12-principles-of-animation-to-ui-design
- The Pudding: pudding.cool/process/responsive-scrollytelling · web.dev/articles/animations-guide
- Unbounce: unbounce.com/landing-page-articles/the-anatomy-of-a-landing-page ·
  developer.chrome.com/docs/css-ui/scroll-driven-animations
- Videos (YouTube id): Val Head `aoU4gPsn8PE` · Alan Becker `uDqjIdI4bF4` · Obys `UdbhTiX6h4k` · Olivier Larose
  `9eHEOAn2FOA` · Alex Grigg `F4_wbj2Sw2Y`
- Forms: cxl.com/blog/reduce-form-fields · neilpatel.com/marketing-stats/conversion-rate-by-form-fields ·
  codeforamerica.org/news/creating-government-forms-that-build-trust · aisel.aisnet.org/icis2020/user_behaviors/user_behaviors/5 ·
  baymard.com/blog/explain-phone-number-field · woobox.com/articles/multi-step-form-design

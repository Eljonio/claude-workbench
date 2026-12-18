---
name: instagram-algorithm
description: How Instagram actually distributes reach in 2026 — the "audition" of new posts with non-followers, signal weights (watch time, sends per reach), benchmarks in numbers, reel length, hashtags, Instagram SEO, the platform's stance on AI-generated content (fact vs blog interpretation), Trial Reels, organic vs ads for local B2B, posting time and frequency, a pre-publishing checklist. Use when planning any Instagram content and when you need an honest estimate of whether anyone will see a reel. For TikTok, see tiktok-algorithm.
---

# How Instagram distributes reach

Last updated: **2026-12-18**

Sources: statements by Adam Mosseri (head of Instagram: the 2025 year-end memo and a 20-slide carousel), Socialinsider
(140,000 reels, Jan–Jun 2026), breakdowns by Later, Buffer, SocialPilot, Metricool on Trial Reels.

## 1. Mechanics: reach isn't given, it's earned in a test

- A post goes into TWO streams at once: (1) a sample of your followers, usually 5–15 % of them; (2) **a test pool of
  strangers** (the "audition", formalized in Q1 2026) in the Reels feed and Explore.
- Strong early signals → the pool widens in waves. Weak ones → distribution stalls. Not a "ban": just no second wave.
- **Good news for a new account:** about 55 % of reel views come from non-followers, and audience size barely affects
  the start; predicted watch time decides. An account with 400 followers can beat one with 80,000.
- The flip side: if the content doesn't hold people, no "warm-up", posting time or hashtags will save it.

## 2. Signal weights

1. **Watch time + replay rate**: the main one. Total watch time is ranked, not the percentage. A 15-second reel watched
   three times beats a 60-second one watched once.
2. **Sends per reach** (shares to DMs): the strongest signal for NON-followers, weighing roughly **3–5× a like**. The
   question for the script: "who will send this to a friend, and why?"
3. **Saves**: close to sends (people save what is useful).
4. **Likes per reach**: matters more for showing to your own followers than for reaching strangers.
5. Comments: a signal, weaker than sends.

Feed, Reels, Stories and Explore have **four different rankers**: the same reel lives differently in each.

## 3. Numbers (Socialinsider, 140K reels, 2026)

| Account size | Reel reach rate |
|---|---|
| 1–5K | 9.78 % |
| 5–10K | 7.55 % |
| 10–50K | 7.10 % |
| 50–100K | 5.60 % |

- **Skip rate in the first 3 seconds: 65.5 %** for 1–5K accounts. Two thirds leave before second 3: the hook decides.
- Length vs reach: <30 s 5.2 %, **30–60 s 5.6 % (max)**, 60–90 s 5.3 %, 90–120 s 4.3 %, >120 s 3.5 %. Reels shorter
  than ~7 s and longer than 90 s are cut in distribution. **Aim for 30–60 s.** (TikTok's best zone is different; see
  tiktok-algorithm.)
- Frequency for small accounts: ~8 reels a month (2 a week) is normal, not "too few".
- Reels are the best format for reach below 50K followers; above 50K carousels catch up.

## 4. How Instagram knows what a reel is about (Instagram SEO)

- It reads the **caption, on-screen text, recognized speech**, alt text and the account name. When all of them say the
  same thing, the signal is strong and the reel reaches the right audience.
- **Hashtags: 3–5, no more** (official recommendation from @creators; 30 tags is a dead practice). Roughly 70 % weight
  on keywords in the caption, 30 % on hashtags.
- Keywords in the body of the caption in natural language, not as a list at the end.
- A location tag helps reach people physically nearby: always for a local business.
- The language of the content effectively sets the audience.

## 5. AI-generated content: fact vs blog interpretation

**Fact (primary source, Mosseri):** Instagram will label AI content but admits it can't label everything; the bet is
on "fingerprinting the real" (cryptographic signatures of real footage) and on surfacing original creators. Mosseri
also admitted that AI slop has in effect won. The 2026 "raw, real" course is a statement of values.

**NOT a fact:** "undisclosed AI gets throttled". That is SEO-blog wording with no measured confirmation; don't present
it as Meta's position.

**What really gets cut (confirmed):** reposting OTHER people's content. Since April 2026 such accounts lose
eligibility for recommendations. Your own generated content is original and doesn't fall under it.

**Where the risk really is: trust, not the algorithm.** In B2B the buyer checks whether the company is alive. Keep a mix
in the profile: generated content carries the idea and emotion; proof (a real screen of the product, a real dashboard,
the founder's face) is filmed. That's a sales question, not a distribution one.

## 6. Trial Reels: a free testing ground

- The reel is shown ONLY to non-followers; it doesn't appear in the profile or to followers.
- After 24 h, metrics (views, likes, comments, shares); after 72 h Instagram may roll it out to followers if it passed
  an internal threshold.
- Use it to test formats and hooks on strangers without cluttering the profile. In the app and through the API
  (`trial_params.graduation_strategy` = `MANUAL` | `SS_PERFORMANCE`, content-publishing docs). Available from 200
  followers on a professional account.

## 7. Organic vs ads for local B2B

- An organic lead, counting the time spent, costs something like $200–400; a paid one $5–15. For local B2B, organic
  alone is an unreliable source of leads in 2026.
- Division of labour: **organic = the shop window and trust** (someone who saw an ad goes to look at the profile),
  **ads = leads** (e.g. click-to-messenger ads that drop the lead straight into a bot).
- So don't judge posts only by leads: their job is to keep the profile from looking dead.

## 8. B2B content strategy

- **A post from the founder gets 5–10× the engagement** of the same text from the company account; for B2B SaaS it is
  called the best-ROI strategy. A "founder" rubric is a must.
- Rubric proportions, a guide: **40 / 30 / 20 / 10** (education and pain / entertainment / proof / offer). The 80/20
  "value/promo" dogma doesn't work for rare expensive leads; during a launch raise the offer share to 25–35 %.
- Case studies work as bare client numbers ("rating from 2.9 to 4.4", "95 % of requests → deals"), no adjectives.
- Vendor statistics from another market ("62 % of calls to small businesses are missed") don't transfer to yours; use
  only numbers you measured.

## 9. Posting time and frequency

- Studies (Sprout, Buffer, Hootsuite) count in the account's local time: transfer them 1:1 to your time zone.
- One measured example for a B2B niche (7 accounts, 780 posts): reels posted 16:00–19:00 got ×1.27 views (p = 0.003),
  19:00–20:30 ×0.73–0.88. Measure your own niche the same way: competitors' posts through the Graph API
  `business_discovery` (GET only), views by posting hour.
- A working rhythm: 2 reels + 2 posts (carousels are better) a week; stories: a repost of every publication + one live
  story on weekdays.
- Day of week didn't affect reel views, but did affect followers' likes. Time is a correction of tens of percent; the
  hook is a multiple.
- Instagram publishes no official time or frequency numbers ("Mosseri recommends 3–5 posts" is a blog retelling).
  Official: top signals are watch time, likes per reach, sends per reach (2025-01-22); ≤ 5 hashtags (2025-12-19);
  engagement bait is not recommended.
- Account thresholds: `online_followers` and demographics from 100 followers; Trial Reels from 200.

## 10. Checklist before publishing a reel

- [ ] A hook in the first 2 seconds: movement, emotion or conflict in frame + a short on-screen line (65 % skip).
- [ ] 30–60 s (not 10 s, not 2 min).
- [ ] A reason to send it to a friend **inside the reel itself** (use, a recognizable pain). In the caption, NO
      "send / share / tag / comment below": that's engagement bait, and by Instagram's recommendation rules such a
      post isn't recommended to strangers.
- [ ] Keywords in natural language in the caption; the same words spoken and on screen.
- [ ] 3–5 hashtags, a city location tag.
- [ ] Vertical 1080×1920, text in the upper third (the UI covers the bottom).
- [ ] After 24 h, pull `views/reach/saved/shares` through the Graph API and log them.

## Typical first-test mistakes

A 10-second reel (shorter than the 30–60 s optimum), 10 hashtags instead of 3–5, not one keyword spoken in the audio
(Instagram can't tell what it's about), no location tag, no reason to send it to a friend. The way it was produced
(generated or filmed) is not on that list; see section 5.

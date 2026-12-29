# Launch plan: from new repo to a credible Codex for Open Source application

## The honest starting point

OpenAI's Codex for Open Source program looks for primary/core maintainers
of **widely used** public projects or projects that play an important role
in their ecosystem, with evidence of active maintenance (issue triage, PR
review, releases). There is no published star cutoff, but usage and
maintenance evidence are the criteria.

**A brand-new repo will not be selected today.** clipcheck at v0.1.0 has
zero users, zero stars and one day of history. The plan below is about
earning real usage and a real maintenance record over months, then
applying with evidence. No fake stars, no bought downloads, no sockpuppet
issues — ever. Apart from being dishonest, manufactured signals are easy
to spot in review and would poison an otherwise legitimate application.

## Why clipcheck has a chance at all

- It solves a real, recurring problem for a large group (short-video
  creators publishing to Douyin/Xiaohongshu/Bilibili/TikTok/Shorts/Reels).
- First-class Chinese platforms + CJK-aware subtitle reading-speed checks
  are a genuine differentiator; most video-QC tooling is English-first.
- It pairs with shortvideo-pack (pack → verify), so each tool can
  legitimately point users to the other.
- It is usable in CI (exit codes, JSON, GitHub Action), which is how
  developer adoption and "ecosystem importance" evidence accumulate.

## Milestones

### Phase 0 — publish (needs maintainer confirmation)

- [ ] Create the public GitHub repo `biluo123456biluo-dot/clipcheck`,
      push `main`, tag `v0.1.0`, create a GitHub Release with wheel+sdist.
- [ ] Publish to PyPI (`pip install clipcheck`) so installation is one line.
- [ ] Repo furniture: description, topics (ffmpeg, douyin, tiktok,
      youtube-shorts, xiaohongshu, bilibili, subtitles, loudness, ci),
      homepage link, pin the repo on the profile, write a profile bio.
- [ ] Submit the GitHub Action to the Marketplace.

### Phase 1 — first real users (weeks 1–4)

- [ ] Post a demo on Douyin (the maintainer already publishes there):
      run clipcheck on a deliberately broken clip, show the FAIL list,
      fix it, show 100/100. Link the repo in the profile/comments.
- [ ] Post the same demo on X and Bilibili; write one short post on a
      developer community (e.g. V2EX / 掘金 / dev.to) explaining the
      CJK reading-speed check.
- [ ] Use clipcheck on every real video before publishing; file issues
      for every false positive found in real use and fix them in public.
- [ ] Ship v0.1.x patch releases as real bugs are found. Respond to every
      issue within a few days, even if the answer is "won't fix, because…".

### Phase 2 — sustained maintenance (months 2–6)

- [ ] Roughly weekly-to-monthly releases driven by real feedback:
      safe-zone checks, frozen-frame detection, batch mode, `--fix`
      command suggestions (see README roadmap).
- [ ] Keep CI green; add macOS/Windows to the matrix once runners allow.
- [ ] Label good first issues; review and merge external PRs promptly and
      credit contributors in the changelog.
- [ ] Cross-link from shortvideo-pack's README and vice versa.
- [ ] Track evidence monthly (see below) in a private note; do not
      publish vanity metrics in the README.

### Phase 3 — apply

Apply when there is a defensible story, roughly: months of releases,
external users filing issues/PRs, measurable installs/downloads or Action
usage, and the maintainer visibly triaging. If the numbers are still tiny,
keep building instead of applying early — a rejected thin application
helps nobody, and the program reviews on a rolling basis.

## Evidence to accumulate

- GitHub stars/forks/watchers from real users (never bought or traded).
- PyPI download counts; GitHub Release download counts.
- External issues and PRs, and maintainer response times.
- GitHub Action usage (Marketplace installs / repos using it).
- Mentions: blog posts, videos, "awesome" list inclusions earned by
  actually being useful.
- Release cadence and changelog quality over time.

## Draft application explanation (≤500 characters, use later)

Only use this once the usage claims in it are true; update the numbers to
match reality at application time:

> I am the primary maintainer of clipcheck, an MIT-licensed pre-publish
> preflight checker for short videos (Douyin, Xiaohongshu, Bilibili,
> TikTok, Shorts, Reels), including CJK-aware subtitle reading-speed
> checks. It ships on PyPI and as a GitHub Action used in creator CI
> pipelines, with regular releases and public issue triage. I would use
> Codex for issue triage, PR review, tests and release automation.

(≈430 characters. Fill in real download/star/user numbers before sending
if the form allows a longer text.)

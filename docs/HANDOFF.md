# Session handoff — project state & hard-won knowledge

Read this before making changes. `CLAUDE.md` has the binding engineering
rules; this file is the context behind them. Last updated: **2026-12-09**.
Sections are appended in date order, so **the newest are at the very
bottom: read those FIRST if you are new to this handoff.** The last code
change is '"Clipping bot" pages for Google (2026-12-09)', the last section.
The 2026-12-04 to 12-08 sections sit above "The ad series" section, not
below it, so read from "Dashboard: Campaigns and Promote" down as well.

**Prod release flags as last read, 2026-09-22 — an old reading; later sections changed what is released (YouTube, TikTok, Instagram: see 2026-11-18/19), so run the grep below before relying on any of it:**
`UPLOADS_ENABLED=true`, `CLIP_IMPORT_ENABLED=true`, `CAPTIONS_ENABLED=true`
(flipped on 2026-09-22 — see "Formula-path captions" below; it was unset
from 2026-08-02 until then). So the Clip Editor is live for Pro users,
clip import is live for everyone, and the Whisper caption pipeline is now
reachable — but a real Autopilot post only gets captions if the account's
own `autopilot.captions` toggle is ALSO on (default off; see "The
auto-edit is a PLAN" below). Do not restate any of this from memory —
`grep -E "ENABLED" /opt/highlightz/.env` is the only authority, and
getting it wrong once already meant telling the owner a live feature was
switched off. **(2026-09-23: this line conflicts with the 2026-09-21
section "/compare and /llms.txt stopped claiming what is held back", which
says `UPLOADS_ENABLED` was down, and nobody has re-read prod since. Run the
grep before relying on either. Every public page — /compare, /llms.txt,
/blog — reads the flag itself, so their copy follows prod whichever it is.)**

## Production environment (facts, hardware re-verified 2026-11-13)

- Prod runs at `/opt/highlightz` on a DigitalOcean droplet, IP
  137.184.24.121. Operator is **root** — never use sudo in commands.
- **4 vCPU / 15.6 GiB RAM / NO SWAP since the 2026-11-13 resize**, read from
  the box that day (the owner pasted `scripts/stream_cost.py`): 4 cores,
  15.62 GB total, 14.54 GB available, no swap, load 0.01 / 0.06 / 0.07 with
  38 channels listed and 2 live. Derived ceilings 24 live / 96 listed;
  **`MAX_CONCURRENT_STREAMS=36` is being pinned in `.env`** (144 listed),
  see "The limits follow the 16 GB resize" at the end. DISK SIZE NOT YET
  READ BACK (the resize may or may not have grown it from 77 GB). The
  bullets below are the PRE-resize box, kept for the history they explain.
- **2 vCPU / 3.8 GiB RAM / NO SWAP**, measured on the box 2026-09-21
  (`nproc`, `free -h`). This block said 1vCPU/2GB until then, which was the
  pre-resize size and had been wrong since Aug 2026 — the droplet's
  HOSTNAME is still `ubuntu-s-1vcpu-2gb-nyc1` because DigitalOcean keeps the
  original name through a resize, so the hostname is not evidence of the
  size. Run `nproc && free -h` before believing any number here.
  - At idle with zero channels live: 846 MiB used, **3.0 GiB available**.
    That is the BEST case — each live channel spawns streamlink plus an
    ffmpeg audio meter, and Whisper loads lazily on the first caption job.
  - **Swap is 0.** Nothing degrades gracefully here: an allocation that
    exceeds available RAM does not get slow, it gets the OOM killer, which
    picks the biggest process — the Python server running the whole product.
  - The LIVE ceiling is derived from the core count (cores x 6 = 12), so
    anything else that eats those cores makes that ceiling a lie.
- Deploy: `cd /opt/highlightz && git fetch origin && git reset --hard origin/claude/handoff-context-n4badl && systemctl restart highlightz`
  - **Deploys never run `pip install`** — adding a dependency to
    requirements.txt requires a manual `venv/bin/pip install -r
    requirements.txt` on the droplet, or prod crash-loops on ImportError.
- Working branch: `claude/handoff-context-n4badl` (push here, never
  elsewhere). This line said `claude/magical-feynman-7Sp19` until
  2026-09-21; deploying that branch would have reset prod to stale code.
- Prod Python: `/opt/highlightz/venv/bin/python`.
- **Service runs as the unprivileged `highlightz` user** under the hardened
  unit (`deploy/highlightz.service`: ProtectSystem=strict, NoNewPrivileges,
  PrivateTmp, only `clips/` writable). **`.env` must stay
  `640 root:highlightz`** — systemd reads EnvironmentFile as root, but
  pydantic-settings ALSO opens `.env` from the process; a 600 root:root file
  crash-loops the service (bit us live on 2026-07-10; runbook is in the
  unit-file comments).
- **Firewall**: ufw active, default-deny incoming, only 22/80/443 allowed.
  Uvicorn additionally binds `127.0.0.1:8000` (DASHBOARD_HOST setting,
  default 127.0.0.1; the Dockerfile overrides to 0.0.0.0 for port mappings).
- **TLS**: certbot cert for highlightz.app; auto-renewal timer verified
  active (fires twice daily).
- **Backups**: nightly cron `10 4 * * *` → `src.maintenance.backup`
  (installed + first archive verified 2026-07-10). **No off-site copy yet**
  — set BACKUP_S3_BUCKET/BACKUP_S3_ENDPOINT + AWS keys (DO Space) in .env.
- **Token encryption**: TOKEN_ENCRYPTION_KEY is set on prod; all 28 stored
  OAuth token fields were rotated onto it with
  `src.maintenance.rotate_token_key --apply` (2026-07-10). Session key and
  token key are now independent — DASHBOARD_SECRET_KEY may be rotated
  freely. Delete `clips/users.json.pre-rotation` (old-key snapshot) once
  clipping is confirmed healthy for a few users.
- ADMIN_TWITCH_ID intentionally unset — the owner declined setting it.
  Admin is granted via `python -m src.auth.grant_admin <username>`.
- DNS is on **DigitalOcean** (Namecheap is registrar only). Google Search
  Console: domain property verified via DO TXT record; sitemap.xml submitted
  and accepted. Do not remove the TXT record or robots/sitemap endpoints.

## Non-negotiable product constraints

- **We record live broadcasts now. THIS CHANGED 2026-09-08, on the owner's
  decision.** For most of the product's life the constraint here was "no video
  recording, ever", and it was the compliance moat — rejected repeatedly for
  both 60s clips and Kick. The owner decided to hold video so a clip can be a
  FILE the user downloads, edits and schedules without leaving the site.
  What that means in practice:
  - `src/ingestion/clip_recorder.py` runs its own streamlink per monitored
    channel and keeps a rolling ~3 min buffer of MPEG-TS segments, stream-copy
    only (never transcodes — clip detection owns the core). Bounded by
    `clip_capture_max_total_mb`; wiped when monitoring stops.
  - On a trigger, `stream_worker._cut_local_file` cuts an MP4 named by the
    `clip_id` and `src/clips/files.py` holds it. Retention
    `clip_file_max_age_days` (30), swept in `main.sweep_dead_clips_task`.
  - **Off by default.** `clip_capture_enabled=False`. Turning it on is a
    deliberate act, not a deploy.
  - Opt-out is checked BEFORE the recorder starts, and that ordering is pinned
    by a test — an opted-out broadcaster is never recorded.
  - The five user-facing places the old note said must be rewritten first HAVE
    been rewritten (2026-09-08): landing FAQ, llms.txt, llms-full.txt, ToS
    §1 and §5, Privacy §1 and §6a, the compare page and the tutorial FAQ.
    `tests/test_video_disclosure.py` now fails if a retired denial comes back
    or if the promised retention drifts from `clip_file_max_age_days` (both
    legal pages render it from the setting via a `<!--CLIPDAYS-->` placeholder,
    so do NOT type the number).
  - **Unchanged, and still the narrower claim worth defending:** the clip
    itself is still a real Twitch clip made through Helix on the user's own
    token, and Twitch still hosts it.
- **We now DO fetch clip video from Twitch — as a fallback. THIS CHANGED
  2026-09-15, on the owner's decision, with the risk stated to them.** From
  2026-07-31 the line here was "we never download from Twitch ourselves",
  and it held through the capture change. The owner reversed it because
  capture alone leaves every clip the recorder missed, and every clip from
  before capture existed, permanently un-downloadable — and a clip that
  cannot be downloaded, edited or scheduled is a clip the product cannot
  finish. Their words: "Even if this means we are no longer Twitch compliant
  I will take the risk for a better product." Do not relitigate it, and do
  not quietly widen it either. What it means in practice:
  - `src/clips/fetch.py` retrieves a clip's MP4 via **streamlink** (already
    on the box as the capture engine), which uses Twitch's playback-token
    GQL call — the path every clip tool alive uses. Deliberately not a
    hand-rolled call: there is no undocumented URL in our code for Twitch
    to change out from under us, and streamlink is maintained against that.
    The thumbnail→MP4 rewrite is still dead (probe, July) and still banned.
  - **Capture stays primary.** It is free, better quality (source 720p60),
    and never touches Twitch. The fetch runs only when capture produced
    nothing: `api._fetch_when_capture_misses` waits out the capture window
    after `notify_clip_ready`, then fetches. Historical clips fetch **on
    demand** (`POST /clips/{id}/fetch`, or Edit, which fetches inline) —
    never eagerly, so the grey path is used for clips a human asked for.
  - **Off by default.** `clip_fetch_enabled=False`; `CLIP_FETCH_ENABLED=true`
    in `.env` is the deliberate act. One download at a time, per-clip
    dedupe, `.part`-then-rename, timeout, size ceiling, same disk cap/trim
    as every other file.
  - **Honours the opt-out.** `fetchable()` refuses an opted-out broadcaster;
    the Privacy Policy now says an opted-out channel's clips are never
    retrieved, and a test pins it.
  - The six public statements that said "never downloads video from Twitch"
    (tutorial FAQ, landing FAQ, llms.txt, llms-full.txt, ToS, Privacy) were
    rewritten the same day; `tests/test_video_disclosure.py` now fails if
    any of them comes back. `tests/test_no_video_ingest.py` allowlists
    exactly TWO video-pulling modules.
  - **The risk, restated so nobody rediscovers it.** This is squarely what
    Twitch's Developer Agreement prohibits; the realistic downside is the
    app's API access being suspended, which would stop clip CREATION for
    every user, not just downloads. It scales with visibility. Fetching only
    what capture missed and only on request is what keeps the footprint
    small; eager bulk fetching would not be a small delta, it would be a
    different risk profile, and needs its own decision.
  - **Unverified from the dev container:** streamlink's clip download was
    exercised against a real Twitch clip on prod at deploy time, not here
    (egress proxy). If Twitch changes the clip flow, `pip install -U
    streamlink` on the box is the fix, not a code change.
- **The risk this trades into, stated plainly so nobody rediscovers it.**
  Twitch's Developer Agreement / DSA terms prohibit storing Twitch Content and
  cap caching at 24h; our buffer is short but the cut files are kept for days.
  The realistic downside is app suspension rather than litigation, and it
  scales WITH success. The owner was walked through this before deciding and
  chose to proceed. Do not relitigate it — but do not let the copy drift back
  into denying it either, which is what the disclosure tests are for.
- Twitch clips are ~30s, hard API limit (no duration param on Create Clip).
  Captured buffer ~90s; creators can extend to 60s only in Twitch's browser
  editor (edit_url currently discarded — storing it + an "Extend to 60s"
  button was designed but not built).
- Twitch's embedded player gates mature channels for logged-out viewers
  (shows "clip is no longer available" though the clip is fine). Dashboard
  keeps the inline embed + "Watch on Twitch" fallback bar; landing showcase
  uses thumbnails + lightbox with a Twitch escape hatch; mobile links out
  (embeds break in many mobile browsers — Error #4000).
- Broadcasters/mods delete clips. The 6-hour dead-clip sweep
  (sweep_dead_clips_task) removes Twitch-deleted clips and prunes the
  showcase. Fail-safe: a failed lookup deletes NOTHING; `first=100` is
  explicit so pagination can't read as deletion.
- **Kick: LIVE since 2026-09-15** (owner: "get kick integrated as best as we
  can right now using the same thing we have with twitch … we cannot do
  highlight clips with them yet"). Still no public clip-creation API
  (re-verified September 2026), so the shape is:
  - **A Kick clip is a FILE.** `_process_kick` returns a pending record with
    `platform_url=https://kick.com/<slug>` and no Twitch fields; the video is
    the stream worker's live-capture cut, addressed by the same clip id and
    announced by the same `clip_file_ready`. **`CLIP_CAPTURE_ENABLED` is a
    precondition**: `POST /streams` answers 503 for Kick without it, the
    processor refuses, `_force_clip` says why. The modal plays
    `/clips/{id}/file` when there is no embed; cards and the modal link
    "Open on Kick" (the channel page).
  - **Liveness** (`src/ingestion/platform/kick.py`): Kick's public API
    (`api.kick.com/public/v1/channels?slug=`) with an APP token minted by
    client credentials from `KICK_CLIENT_ID`/`KICK_CLIENT_SECRET` (a Kick
    developer app; no user login). Without those it falls back to the site
    endpoint `kick.com/api/v2/channels/<slug>` (browser headers; behind
    Cloudflare, may 403 from a datacenter IP). `ChannelOffline` is not
    retried; a near-miss slug is refused.
  - **Chat**: since 2026-10-14, Kick's official event WEBHOOKS
    (`src/chat/platform/kick_events.py`, endpoint `POST /kick/webhook`) —
    Kick retired the Pusher key the old websocket used; see "Kick chat: Pusher
    is dead, webhooks instead" at the end of this file. Subscribed per channel
    by the broadcaster's user id (public API `broadcaster_user_id`, site
    `user_id` as fallback); without it the channel STILL runs on audio +
    viewer count and logs `kick_chat_unavailable`. No sub/raid events. The
    Pusher chatroom id is still cached (`clips/kick_chatrooms.json`) but unused.
  - **Video/audio**: the site endpoint's `playback_url` (the channel's IVS
    HLS playlist, token included) is handed to streamlink as
    `hls://<playback_url>`, which forces the generic HLS reader — NOT the
    Kick plugin. Verified on prod 2026-09-15: `kick.com/api/v2/channels/xqc`
    answered the droplet HTTP 200 with a playback_url while
    `streamlink https://kick.com/xqc` said "No playable streams" (the plugin
    wants a headless browser for Cloudflare's challenge). The page URL is the
    fallback only when the site endpoint could not be read. The URL is
    fetched fresh on every session start, so a token that expires is
    replaced by the worker's normal reconnect. The audio meter and recorder
    are platform-agnostic.
  - **Verified on prod 2026-09-15**: a 43 s Kick clip captured and playing
    in the dashboard (owner's screenshot). First Kick bug from it: the
    "Age-restricted on Twitch … plays on Twitch" banner showed over it,
    because Kick's `is_mature` lands in the same `age_restricted` flag. The
    banner now only renders when the flag actually stops playback (`gated
    && !fileSrc`) and names the clip's platform; the card badge's tooltip
    says the Kick file plays here.
  - **Suggestions** (owner: "make it so it suggests kick streamers like on
    twitch"): `/streams/suggest?platform=kick` — search via the site's
    `kick.com/api/search` (falls back to an exact-slug lookup on the public
    API, which has no name search), popular via the public API's
    `/livestreams?sort=viewer_count` (app token) or the site's
    `kick.com/stream/livestreams/en` without one; its own popular cache;
    "recently monitored" is filtered by the profile file's `platform`. Same
    row shapes as the Twitch dropdown; the panel refetches per platform and
    clears the list on switch. The two site endpoints are unverified on
    prod (the channels one is verified) — an empty "Popular" on Kick means
    check `journalctl` for `kick_site_livestreams_unusable` / `kick_search_failed`.
  - **Not on Kick**: Highlight clips / viewer-clip learning
    (`_record_viewer_clips` returns for non-Twitch — it would look up a
    Twitch user of the same name), auto-preset (Twitch category lookup),
    the landing showcase (Twitch clips only), Twitch-refusal notices. (The
    opt-out page takes Kick too since 2026-10-20 — see "Kick opt-out" at the
    end.) Kick stays **unmarketed** (nobody asked).
  - **Same-name collision**: stream keys, profiles and recorders are keyed
    by channel name without platform, so `xqc` on Twitch and `xqc` on Kick
    are one channel to the store. Known, not fixed.
  - Legal: ToS §1 and the Privacy Policy now describe Kick monitoring and
    file-only clips, still with "no Kick credentials are requested or
    stored" (the phrase `test_legal_pages_match_the_code` pins while there is
    no `/auth/kick` route). **OPEN TO EVERYONE since 2026-09-16** (owner:
    "open kick to all users"; it was an admin-only beta for one day, after
    "Kick dashboard is closed I need it open for admins"): `const kickOpen
    = true` in the app, and `POST /streams` no longer checks admin for Kick
    (the only Kick refusal left is `CLIP_CAPTURE_ENABLED` off). To close
    Kick again: `kickOpen = !!(me && me.is_admin)` and put the 503 back in
    `add_stream`; `KICK_BLOCKED` still lists the tabs that would close. A
    deploy does not reload an open tab's JS — hard-refresh to see a new
    gate. The mechanism stays
    (`test_kick_blocked_nav_buttons_are_actually_disabled_not_just_dimmed`)
    for the next screen that has to close on Kick, and **Kick must never be
    a trap** (`test_kick_never_traps_the_user`). 14 tests in
    `tests/test_kick_live.py`.

## Billing (Stripe) — current design (TWO TIERS since 2026-07-11)

> **2026-12-26: FREE IS CLOSING.** Once `scripts/free_to_basic.py` has run on
> production the tiers are Basic ($5) / Pro / Studio, new accounts have no free
> plan, and the accounts that had Free keep it for 14 days. Read "The price
> switch, part 2" near the bottom of this file before trusting anything below
> that says an account "lands on free".
>
> **2026-11-03: now Free / Pro / Studio ($250).** Starter is no longer sold but
> existing Starter subscribers keep it. Read "Studio ($250/month); Starter no
> longer sold" near the bottom of this file before trusting the tier list
> below.

- **Two plans** (Pro is $15 since 2026-12-08, see "Pro is $15 a month for good"): Starter $10/mo (3 monitored streams, 50 pending clips, no
  VOD scanner) and Pro $25/mo (10 streams, 200 pending, VOD scanner).
  Plumbing: `src/billing/plans.py` (PLAN_LIMITS + get_plan), price ids in
  settings (STRIPE_PRICE_ID_STARTER / STRIPE_PRICE_ID_PRO; legacy
  STRIPE_PRICE_ID = the $15 era, mapped to 'pro' — **existing subscribers
  are grandfathered as Pro**). The admin MRR counts each payer at **what
  Stripe charges them** (`plans.billed_monthly`, from `monthly_price`, which
  the webhook and the hourly sweep record; see "MRR counts what Stripe
  charges", 2026-10-28). Only with nothing recorded yet does it fall back to
  the tier's list price, or `plans.LEGACY_PRICE` ($15) with no stored tier.
  `mrr_unknown` in `/admin/overview` means "how many are on the legacy rate"
  (the old price id, or no stored tier). The webhook reads the subscription's price id
  (extract_price_id → plan_for_price) and stores `plan` on the user, so
  portal upgrades/downgrades take effect automatically. Enforcement is
  backend-side: add_stream limit, pending-clip eviction cap, 403 on
  /vod/analyze; /me exposes plan + limits and the dashboard mirrors them
  (VOD screen shows an upgrade card for Starter — gate placed AFTER hooks,
  React hook-order). Admins and admin-granted trials get Pro features.
  Checkout: /billing/checkout?plan=starter|pro; plan SWITCHING for active
  subscribers goes through the Stripe portal. Paywall + landing show both
  tiers. The portal is **self-configuring**: if the Stripe account has no
  saved Customer Portal configuration (sessions.create fails account-wide
  until one exists — this is why "Manage billing" used to 500),
  create_portal_url builds one via the API (cancel at period end, card
  update, invoice history, Starter↔Pro switching when both price ids are
  set) and retries once, caching the config id. If Stripe still fails,
  /billing/portal renders a branded "temporarily unavailable" page with a
  back link — never a raw 500. No dashboard portal setup is required
  anymore; a manually saved config, if one exists, is used untouched.
- **THERE IS A FREE TIER (added 2026-08-03).** `free` = 1 monitored stream,
  15 pending clips, no VOD scanner, no Clip Editor. It exists because the
  growth plan needs 1,000 signups in a month and nobody hands over $10 to find
  out whether the detector works on their channel.
  - **AuthMiddleware no longer paywalls anyone.** It used to redirect every
    non-subscriber to `/billing/paywall`, so a signup without a card saw no
    product at all. Access control now lives with the individual limits
    (add-stream cap, pending cap, VOD gate, Clip Editor gate), each asking
    `limits_for()`. The paywall page still exists and is still linked from
    upgrade prompts; it is just not a wall.
  - **The websocket does NOT check subscription either.** Realtime is how the
    dashboard works at all — closing the socket on a free user leaves a screen
    that silently stops updating, which reads as broken rather than as a limit.
  - **`get_plan` ordering is load-bearing.** No active subscription → free,
    even if a `plan` field is stored (a lapsed subscriber must not keep Pro
    forever). An active subscription with NO stored plan is a legacy $15-era
    customer, grandfathered to Pro — the only case where a missing plan means
    paid, which is why it is checked last. Anything unrecognised falls to free:
    failing open on billing is the expensive direction.
  - **Lapsing trims, it does not shut down.** `_enforce_stream_limit` stops
    only the streams beyond the new allowance, newest first, because a free
    user is still entitled to one. `_stop_user_streams_now` remains for admin
    revoke, where stopping everything IS the intent.
  - **Free is 1 stream because a stream is the scarce resource** — each one
    runs a streamlink+ffmpeg audio meter on the single shared vCPU. Raising it
    is a capacity decision, not a config tweak, and `max_concurrent_streams`
    is still the global ceiling.
  - **TWO CEILINGS, and they count different things.**
    `max_concurrent_streams` bounds LIVE streams and is the hardware guard,
    enforced at go-live by `api.acquire_live_slot()`. `max_registered_streams`
    bounds how many channels may be ADDED and is what
    `_check_server_capacity()` refuses on; it derives as live x 4 and is
    deliberately loose. Conflating them was a real bug: the CPU ceiling used to
    cap registrations, so users were refused for queueing channels that cost
    nothing. An offline channel polls `is_live` every 30s and spawns no
    subprocesses, and offline is the normal state — prod measured 8 channels
    registered against a load average of 0.00. A channel that goes live with no
    slot free reports status `queued` and retries, rendering as "waiting for a
    slot"; it must never report `offline`, which would be a visible lie.
  - **The LIVE ceiling is DERIVED FROM THE MACHINE, not hardcoded.**
    `config/settings.py` computes it as usable cores x 6 (see
    `default_max_concurrent_streams`), clamped to 6..400, overridable with
    `MAX_CONCURRENT_STREAMS` in `.env`. Six per core is the measurement with
    headroom put back: on the original 1-vCPU droplet, EIGHT live streams sat
    at 93.4% of a single core, so 8 is saturation rather than capacity. The old
    hardcoded 20 was a promise that box could not keep. A droplet resize now
    changes the ceiling on restart with no code change; confirm the resolved
    number with `scripts/capacity.py`, which prints it, and re-measure the
    per-core cost with `scripts/stream_cost.py` after any audio-meter change.
    Confirmed on the 2-vCPU/4GB droplet (Aug 2026): derives 12 live, 48
    registered, with no `.env` pin.
- **REVERSED AGAIN (2026-08-26): THE SELF-SERVE TRIAL IS RETIRED AND FREE IS
  THE FRONT DOOR.** Read this block before the two below it, which describe the
  arrangements it replaces. `TRIAL_DAYS` is GONE from `plans.py` and
  `_checkout_trial_days` returns 0 unconditionally, so a checkout is now
  unambiguously "start paying".
  - **Free**: 1 monitored stream, 20 pending clips, 3 crowd suggestions, no VOD
    scanner, no Clip Editor. No card, no expiry.
  - **`get_plan` now sends EVERY non-active account to free** — never
    subscribed, cancelled, lapsed and finished-trial alike. The `grandfathered`
    flag no longer changes any access decision (funnel_stage still reads it so
    legacy users are not chased as "lapsed"); `locked` is reachable only from
    `not user`, i.e. a deleted account holding a live session.
  - **Trials already running were deliberately not touched.** `trialing` still
    resolves to pro, so anyone Stripe was mid-trial for finished on the terms
    they signed up under. Retiring an offer must not reach backwards into the
    accounts that took it.
  - **WHY.** Card-up-front fixed the old free week's conversion problem and
    created a worse one: the card was the wall, so the top of the funnel was
    what got optimised away. This is the third arrangement — free tier, then
    trial, now free tier again — so treat the NUMBERS as the changeable part
    and the derivation as the durable one: every public page reads its figures
    from `PLAN_LIMITS`, pinned by `tests/test_free_tier_offer_copy.py` (renamed
    from `test_no_free_tier_claim.py`, whose whole premise inverted).
  - **Crowd suggestions have their own budget** (`max_suggested`: free 3,
    starter 15, pro 50) and NO LONGER draw on `max_pending`. This replaced the
    50% pending-queue reserve in `stream_worker.py`: a separate pool makes
    "a suggestion can never take a slot a triggered clip wanted" structural
    rather than arithmetic, and it is what lets free mean 20 of our clips PLUS
    3 of the crowd's. `api.suggestion_room()` is the counter; `notify_clip_ready`
    picks the cap by `clip["suggested"]` and both halves are mutation-tested.
  - **Copy that must never come back**: "7 days free", "cancel before day 7",
    and any affirmative "card required". The banned-claims list is a set of
    REGEXES, not substrings, because "card required" is a substring of the new
    copy's own "no card required".

- **SUPERSEDED 2026-08-26 — see the block above. This block was stale and was
  itself a reversal. There WAS a self-serve free trial.** It used to read "Billed immediately, there is NO self-serve free
  trial", describing a state that a later cutover undid. `TRIAL_DAYS = 7` in
  `src/billing/plans.py` is the single source of truth: new signups get 7 days
  of the full product with no card, `get_plan` resolves `trialing` to `pro`,
  and when it lapses the account goes to `locked` (zero streams, zero queue) —
  not to free, which is legacy-only now. Every public page states it in one
  fixed wording, "7 days free, no credit card required", pinned by
  tests/test_no_free_tier_claim.py. Do not strip that copy on the strength of
  an old note; check plans.py.
- **CARD REQUIRED AT SIGNUP (cutover 2026-08-24).** Signing up grants
  NOTHING: `subscription_status="none"` -> get_plan `locked`. The 7 free days
  are now STRIPE'S trial, claimed at checkout —
  `create_checkout_url(..., trial_days=7)` sets `trial_period_days` and pins
  `payment_method_collection="always"` (Stripe's default for a trialing
  Checkout is `if_required`, which would create the trial with NO card and
  silently undo the whole change). Access then arrives as a Stripe
  `trialing` subscription.
  - `sync_subscription_event` no longer folds `trialing` into `active` —
    "we hold their card, first charge on day 7" is a different fact from
    "we have charged them", and the dashboard says so to the user.
  - **THE TRAP**: the auth-middleware gate reads
    `status == "trialing" and trial_ends_at > 0 and time.time() >= trial_ends_at`.
    The `> 0` is load-bearing. Without it a Stripe trial (no app-managed end
    date) hits `time.time() >= 0`, which is always true — the customer is
    expired, streams stopped, "your trial has ended" toast, at the instant
    they pay. Do not "simplify" it.
  - `/billing/success` SELF-HEALS off the checkout session id rather than
    trusting the webhook. Access used to come from the app, so a missed
    webhook cost billing state but not access; now it would mean paid-and-
    locked. Webhook is still primary.
  - **WHO GETS FREE DAYS** (`_checkout_trial_days`): 0 for `pre_card_cutover`
    accounts, 0 for anyone in the trial ledger, else TRIAL_DAYS. The free week
    is burned in the webhook when Stripe actually starts a trial — not at
    signup (a look-around must not cost it) and not at checkout creation (an
    abandoned session costs nothing).
  - **GRANDFATHERING**: `mark_pre_card_cutover_accounts()` runs once at boot
    beside `grandfather_existing_accounts()`, marks every account missing the
    key, new accounts carry it explicitly False. Frozen in BOTH directions —
    they keep their access AND a subscription they start bills immediately, as
    it does today. It does not read subscription_status or trial_ends_at, so
    an in-flight no-card trial runs to its own date untouched. Explicit mark,
    never a date comparison (created_at cannot separate the groups once the
    boundary has passed).
  - Copy: every public page says "card required" AND "cancel before day 7";
    `test_no_free_tier_claim.py` bans the old "no credit card" family outright.
- **Admin comps are unchanged**: still app-managed, still no card, still no
  Stripe. `/me` exposes `trial_converts` so the dashboard can tell the two
  kinds of trial apart — a card-up-front trial gets "Manage billing", a comp
  gets "Subscribe". Getting that backwards sends a payer into a 2nd checkout.
- **Free access exists only as an admin-granted timed trial**: /admin panel
  → "Trial…" dropdown per user (3d/1w/2w/1m/3m) → POST
  `/admin/users/{id}/grant-trial {days:1..365}`. Sets app-managed
  `subscription_status="trialing"` + `trial_ends_at`; **no Stripe
  involvement**. Expiry rides the existing enforcement (auth middleware +
  idle reaper): flips to 'expired', stops streams, broadcasts
  subscription_expired live. Re-granting extends/replaces the window from
  now. The grant broadcasts subscription_active so an open paywall tab
  unlocks without refresh. Endpoint rejects admins and active subscribers.
- Users on an admin trial CAN reach checkout to subscribe early — the
  checkout guard hard-blocks only status "active"; the live-Stripe check
  still prevents double subscriptions.
- Paywall copy variants (`_paywall_copy`): new ("Get Highlightz Pro") /
  returning ("Restart your subscription") / trial_ended ("Your free trial
  has ended"). None promise free days — locked by tests.
- Webhook: signature-verified, idempotent (TTL + lock), and
  apply_subscription_event resolves the ACTUAL affected user on customer
  mismatch. Checkout always reuses the stored Stripe customer.
- Promo codes: allow_promotion_codes on; 50%-off-first-month coupon exists.
  Planned streamer partnership: per-streamer code + $5/paid signup (manual
  payout, Stripe redemption count is source of truth).

## Trigger formula — state and history (RETUNED 2026-07-10, evidence-based)

**First data-driven retune**, from `src.maintenance.analyze_training_log`
run against prod's 806 labeled outcomes (17 approved / 724 rejected /
65 expired; July was firing ~60 clips/day at 0.6% approval):

- KEYWORD weight 12 → 4 (keyword-led clips went 0/91 approved, AUC 0.51).
  VOD threshold scale retuned 0.50 → 0.42 to compensate (shared
  CHAT_WEIGHTS shrink VOD's chat-only ceiling ~57.6 → ~48).
- VIEWER_SPIKE weight 7 → 15 (best separator: AUC 0.73; viewer-led clips
  approved at 10%, 4-5× base rate). Total weight pool stays 105 → score
  scale and learned thresholds preserved.
- Dry-spell floor 52 → 60 and adaptive-threshold floor 30 → 50 (no approved
  clip has EVER scored below 60; keepers average 90.8; floor 60 would have
  cut 82 junk clips with zero keeper loss).
- Known-but-deferred (round 2, wants a month of post-retune data): audio &
  velocity signals are SATURATED (junk-class means 0.86/0.84 — pinned near
  max for everything that fires, AUC only 0.58/0.60). Real fix is widening
  measurement ranges (e.g. audio 15 → ~20 dB), but that rescales every
  learned threshold — bigger blast radius. EMOTE_HOMOGENEITY never fires in
  practice (mean 0.001 — ramp may start too high); SILENCE_BURST near-inert.
  Weight-learning proper still gated on positives (17 << 60 per class).
- Rerun the analyzer anytime: `venv/bin/python -m
  src.maintenance.analyze_training_log [--days N] [--channel X]`. Caveats:
  dataset only contains FIRED moments (can't see misses), and labels are
  the owner curating test channels (approve bar = showcase-worthy).

**Learning redesign (2026-07-11, owner-directed — "it adjusts too hard")**:
the old approve/reject mechanics had two proven failure modes. DEAD: each
reject raised the threshold +2 AND cut every fired signal's weight (floor
0.3); once max-achievable-score fell below the threshold nothing could ever
fire again — weights only recovered via approvals, which need fires. STALE:
approvals grew weights toward 2.5x, locking the profile onto the shape of
past keepers. New mechanics: weight bounds [0.75, 1.5] (at the floor,
max raw ≈ 82 > threshold ceiling 80 → death-by-weights impossible; the cap
bounds archetype lock-in), hourly mean-reversion of weights toward 1.0
(profile.decay_weights, called next to the threshold decay — history fades
in ~days without new reviews), asymmetric steps (reject +0.75 was +2 —
~27 consecutive rejects to reach the ceiling; approve stays −2; weight
nudges 0.06 approve / 0.02 reject, was 0.08 both). from_dict clamps legacy
out-of-range weights on load, so historically crushed profiles revive on
next use. Locked by tests/test_learning_stability.py.

**Volume pass 2 (2026-07-11, owner-directed — "clip a tad more, even if not
amazing")**: the real choke was preset COOLDOWNS, not thresholds — variety
allowed one clip per 10 min, default one per 4 min, regardless of stream
quality. Cooldowns halved across presets (default 240→120s, variety
600→300, small 360→180, irl 900→480, fps 210→120, moba 300→180, chess
240→150, casino 180→120, sports 600→300; channel overrides already at 90s
untouched). Preset seed thresholds trimmed ~4-6 pts (default 68→63, fps
65→61, moba 66→62, variety 64→60, sports 62→58, chess 58→56, casino
56→54) — the hourly decay pulls existing channels toward the new seeds
gradually. Calibration gate 100→60 samples (~3 min) so a session's FIRST
clip lands sooner (stored profiles keep their persisted target; only new
profiles get 60). Floors (60 dry-spell / 50 learn) unchanged.

**Volume rebalance (2026-07-11, owner-directed)**: the retune over-quieted
things and audio dominance meant quiet moments (chat erupting over silent
gameplay) structurally couldn't fire. Owner wants more clip volume WITHOUT
lowering thresholds. Changes: CHAT_VELOCITY 22→36 (baseline-relative, works
for quiet and loud channels alike), AUDIO_SPIKE 38→24 (was saturated at
~0.86 on junk, AUC 0.58 — loudness now supports, never gates),
SILENCE_BURST 12→14, EMOTE_HOMOGENEITY 9→12, multi-signal bonus 1.2→1.25.
Total pool 105→110. VOD scale re-anchored 0.42→0.62 (rule: 0.50 × new chat
ceiling / 57.6). Net effect: loud chat-hype fires slightly more (78 vs 75),
quiet chat-hype goes from never-fires (43) to fires-with-support (57-66),
loud-but-chat-dead drops further (25). Clip titles reworked at the same
time: dominance rule (a signal is named only when clearly leading; near-ties
say "Everything Pops Off At Once"; weak activity says "Hype Moment") with
accurate labels ("Chat Erupts", "Silence, Then Chaos", "Viewers Flood In").

- Clip at the TOP of the trigger (3s settle to catch the crest). The
  decay-wait/double-peak dwell (8–45s) produced flat aftermath clips and was
  reverted. Do not reintroduce waiting-for-decay.
- Spike-aware baseline (profile.update_velocity): readings ≥2× mean barely
  move the baseline (ratio gate, variance frozen during spikes). A z-score
  gate was tried and rejected (feedback trap).
- Threshold bounds: approve −2 / reject +2, clamped [50, 80]; 80 stays below
  the 85 emergency override. Dry-spell recalibration: −2 per 15 min, floor
  60 (history: −3/10min floor-40 caused the "clipping poorly" incident;
  floors raised 30→50 / 52→60 in the July 2026 data-driven retune).
- Feedback loop uses pm.load() (a cache-only get() silently dropped most
  approvals for months — thresholds ratcheted up-only). reset_feedback has
  --raise-floor mode.
- Training log (clips/training_log.jsonl): every clip outcome with its
  signal vector. Weight-learning ("#4") is deliberately NOT built — needs
  ~150 labeled examples with 60+ of each class. Don't fit weights on
  esports-paper priors.
- VOD scanner: profile-aware (learned threshold ×0.5, learned spike
  multiplier) + top-K (~3 moments/hour, max 12), one-moment-per-run dedup,
  90s cooldown.

## Training Studio (blind human scoring — added 2026-07-17)

Team-only side of the dashboard for calibrating the formula against human
judgment. A `is_labeler` role (granted from the admin panel, "Make Trainer";
NOT admin; labelers bypass the billing gate — they're the owner's team) shows
a Training nav item. The screen serves the labeler's own clips BLIND —
`/training/queue` strips trigger_score, signals, virality, review status and
even the generated clip_title (titles name the bot's dominant signal). The
human rates 1-10 sliders on the dimensions a viewer can actually judge:
sentiment, audio, and virality. (Chat-velocity and keyword sliders were
REMOVED 2026-07-23 at the owner's request — humans can't honestly rate
message-rate spikes from a 30s clip, so those scores were dataset noise.
Historical records keep the old keys; the analyzer reads whichever keys a
record has.) `/training/score` joins the bot's hidden signal
vector + scores SERVER-SIDE at save time into `clips/human_scores.jsonl`
(append-only, one score per clip per labeler, auto-included in backups).
Analysis: `venv/bin/python -m src.maintenance.analyze_human_scores` —
per-dimension Spearman correlation human-vs-bot, biggest disagreements,
per-labeler counts. The eventual goal: fit signal weights on this paired
data once there's volume (the same ~60+/class bar as the training log).
Caveat: blindness relies on labelers not cross-checking the same clip in the
normal Clip Review screen, which still shows scores.

## Frontend / pages

**How the inside looks and the rules that keep it that way: "The facelift (2026-12-31)" at the end
of this file.** Older entries that mention glass or blur describe what it replaced.

- Dashboard = one Babel-standalone React string in `aurora_html.py` —
  no bundler. A JSX error white-screens everything → ALWAYS extract the
  babel block and compile with @babel/preset-react before pushing.
- **Extract from the PARSED Python string, never the raw file.** The React app
  lives inside a triple-quoted string, so Python consumes escapes before the
  browser sees them: `split('\n')` typed with ONE backslash becomes a real
  newline, terminates the JS string and white-screens the app — while a checker
  that reads the file still sees an intact escape and passes. Bit us on
  2026-07-31 (ClipEditor caption). `scratchpad/extract_jsx.py` now imports
  DASHBOARD_HTML, and `test_no_python_escape_is_left_for_python_to_eat_in_the_js`
  fails on any single backslash the interpreter would eat. **Any backslash
  meant for JavaScript must be doubled.**
- **Compiling is NOT enough — a new tab must be added to THREE tables.**
  `NAV` (the sidebar), `HEAD` (route → [title, subtitle]) and the
  `route==='x'` dispatch chain. Miss `HEAD` and `HEAD[route][0]` throws inside
  RdApp's render, React unmounts the whole tree, and the user gets a **white
  screen, not a broken tab** — this happened adding Clip Upload (2026-07-31).
  Babel compiles it fine; only running it catches it.
  `tests/test_dashboard_contract.py` now enforces all three.
- Driving the dashboard in headless Chromium needs an **HTTP origin, not
  `file://`** — the app is fetch-driven and on a file:// page every relative
  fetch resolves to `file:///clips` etc., which Chromium blocks by CORS before
  Playwright's router sees it. `scratchpad/build_dash.py` rewrites the three
  unpkg CDN tags to vendored copies; serve the dir over a throwaway
  `http.createServer` and stub the API with `p.route`. Dismiss the first-run
  welcome modal (button "Start clipping") before asserting on any screen.
- Landing = LANDING_HTML string in `api.py` (plain string, no f-string
  braces; the string in api.py is canonical).
- **Typography (settled 2026-07-30)**: **Lobster (400) for TITLES ONLY**
  (`.hero-copy h1`, `h2.sec-title`, `.formula h2`, `.final h2`); everything
  else — wordmark, stat numbers, price, demo score, all body copy — is **Sora**.
  Self-hosted woff2, preloaded, no Google Fonts request.
  - **Lobster is a SCRIPT.** Two hard rules, both locked by
    `test_lobster_is_titles_only_and_never_uppercased`:
    1. **Never `text-transform:uppercase`** — its letters are drawn to connect
       in lowercase; uppercasing turns it into disconnected slanted capitals.
       All four title rules deliberately have no text-transform.
    2. **Weight 400 only** — it ships one weight; asking for bold makes the
       browser synthesise it by smearing glyphs.
    Also no letter-spacing on titles: the forms are drawn to sit tight.
  - The heavy 3D extrusion was dropped for titles — a multi-layer slab on thin
    script strokes reads as mud. Titles use a soft shadow + purple glow only.
  - **Three display faces were tried and rejected before this**, in order:
    Anton (owner: "pixelated" — it is condensed/industrial AND the extrusion
    stacked hard shadows at 2px GAPS, which banded), Nunito Black (rounded,
    clean — rejected on look), Michroma (angular/esports per a reference image;
    rejected as too thin/technical). Their font files were removed. If a future
    display face is picked, check first whether it ships real weights and
    whether it survives uppercasing.
  - Extrusion lesson worth keeping: hard-shadow 3D stacks need **contiguous
    1px steps**. Gaps between copies are what read as "pixelated".
  - Fixed along the way: `.demo-wrap::before` bled -30px sideways and pushed
    body.scrollWidth past the viewport near 1024px; now `inset:-36px 0`. Page
    overflow is 0 at 1440/1024/390/360. 320px keeps a pre-existing 13px,
    unrelated and masked by overflow-x:hidden.
  - **OPEN: og-card.png is still rendered in Anton**, so the share card matches
    no current face. Regenerate it in Lobster. `Anton-Regular.ttf` is that
    card's source font — **keep it** until the card is redone.
- **Legal audit, second pass (2026-09-02, evening).** Owner: "go through the
  tos … and double check them", then "fix what is necessary". Seven findings
  fixed, pinned in `test_legal_pages_match_the_code.py` under "the 2026-09-02
  audit": (1) the viewer-clip learning log (`viewer_clips.jsonl`) wrote each
  clipper's Twitch NAME and ID — non-users — while the Privacy Policy said the
  opt-out list was the only non-user record; it now writes `clipper`, a
  16-hex sha256 of the id (stable for distinct-clipper counts, not
  reversible), and the policy discloses "Public clip records"; (2) the Terms
  never covered Highlight clips — §1 and §5 now say they are other Twitch
  users' clips, hosted by Twitch, approving keeps a link, no mechanism
  described (test bans "audience interest"/"spike"/"viewers clipped" in the
  Terms and the mechanism sentence in the Privacy Policy); (3) the Privacy
  Policy's Highlight bullet no longer says how they are found — "the two
  numbers used to rank it, an audience-interest count and a view count";
  (4) the Cookie Policy claimed an "encrypted session identifier" — Starlette's
  cookie is SIGNED and carries user_id/username/avatar/plan status, and now
  says so; (5) opting out only blocked ADDING a channel while running
  monitors kept clipping — `optout_confirm_submit` now calls
  `_stop_monitors_for_channel(login)`, which runs `stop_stream_internal` for
  every user (tabs drop the row live), and §5 says "any monitoring of it
  already running is stopped"; (6) the public showcase ignored opt-outs —
  `_load_showcase()` filters by `is_opted_out` at read time and
  `admin_toggle_showcase` refuses to feature one; (7) the Privacy Policy now
  lists `last_login_at`, `checkout_started_at` and the referral `ref`. Also:
  refunds "except at our discretion", price-notice "where we hold an email,
  otherwise in the dashboard", all three effective dates → September 2, 2026.
  **Left for the owner** (prod facts the dev box cannot see): the "logs kept
  up to 90 days" line has no rotation config in the repo; if uploads or the
  backup job point at S3/GCS in prod, the provider needs naming under
  sharing and backups need a retention line.
- **Clip Editor RELEASED TO PRO (2026-09-15).** Owner: "open up the editor
  to pro users now as well." The `uploads` NAV entry lost `adminOnly`,
  `adminOnlyTabs` is now `['schedule']` only, and the card's Edit button
  (`editorOn`) follows `plan_limits.uploads` instead of the admin flag. It is
  gated the way the VOD scanner is: the tab shows for everyone, the screen is
  the paywall below Pro, `_require_upload_access` refuses independently.
  `uploads_enabled` defaults True now and is the kill switch
  (`UPLOADS_ENABLED=false` takes it away from everyone but admins in one
  restart). The Scheduler stayed admin-only for a few hours and was then
  released and made to POST the same day — see "Publishing — the Scheduler
  POSTS" below; `schedulerOn` on `ClipEditor` now follows the plan, the
  same gate as the tab. **Marketed the same day** (owner: "market the editor on
  the landing page now"): a block on the landing page inside the pricing
  section, under the plans and hairlined off them the way the FAQ is
  (`_editor_section()`, rendered into `<!--EDITOR-->` at import so the
  captions card appears only when `CAPTIONS_ENABLED` is on). It is a `div`,
  not a ninth `<section>`: `test_landing_not_a_template.py` pins the page to
  exactly eight sections in a fixed dark/light rhythm, a budget of three em
  dashes and one "no X, no Y" construction, and the copy was written to
  those rules rather than the rules loosened. Also a Clip Editor
  row in the pricing tables and the paywall, the FAQ entry, the Terms' plan
  sentence and both LLM briefs. **The Scheduler followed the same evening**
  (owner: "market the scheduler and only open it to pro"): a second block
  inside the same `_editor_section()` div (`id="post"`, "Then post it.",
  three cards: Connect once / Pick a time / One caption, checked), a
  Scheduler row in the pricing facts, the paywall subline and Pro card, the
  FAQ entry (now "What are the VOD Scanner, the Clip Editor and the
  Scheduler?", which also carries the honest TikTok-private-until-audit
  line), the Terms' plan sentence, both LLM briefs, and a "Connected posting
  accounts" item in the Privacy Policy's data list with the Google API
  Services User Data Policy sentence Google's verification asks for. Pro
  only is the existing entitlement (`PLAN_LIMITS[*]["uploads"]`, true only
  on Pro), and `test_the_scheduler_is_marketed_on_the_landing_page_and_
  sold_as_pro_only` pins both the copy and that the pricing table says Yes
  on exactly the Pro column. `test_the_clip_editor_is_marketed_on_the_
  landing_page` still pins the editor copy.
- **Clip Editor and Scheduler: unmarketed and gated (2026-09-02, late).**
  Owner: "not ready to push that out yet — remove the clip editor and auto
  post stuff on the landing page and make sure it is gatekept". Removed from
  every public surface: the pricing "Clip Editor and uploads" row, the
  landing FAQ (now "What is the VOD Scanner?"), the Terms' plan sentence,
  both LLM briefs and the full file's plans table, and the in-app "Want
  more?" upgrade prompt. The legal DISCLOSURES about uploaded video stay
  (an admin can still upload). Gating already existed — NAV `adminOnly`,
  `_require_upload_access` (503 while `UPLOADS_ENABLED` is off, 403 below
  Pro) — but six routes lacked it: GET /uploads/{id}/file, GET
  /publish/platforms, GET/PUT/DELETE /publish/schedule…, GET
  /uploads/{id}/captions; all gated now, and
  `test_every_editor_and_scheduler_endpoint_is_behind_the_release_gate`
  walks every /uploads and /publish route. `test_the_unreleased_features_are_not_marketed_anywhere_public`
  sweeps the public surfaces (the compare page may still name the
  COMPETITORS' schedulers and auto-posting). PLAN_LIMITS `uploads` is
  untouched, so flipping `UPLOADS_ENABLED` later releases it to Pro without
  a plan change — re-add the pricing row and FAQ answer then.
- **Shelf carousel: loops with any number of clips (2026-09-02, late).**
  Owner: "the carousel of clips does not work on the landing page". Cause:
  `sizeLoop()` only engaged the loop when one set was WIDER than the shelf,
  so a three-clip showcase on a 1440 screen stood still — the exact
  complaint the carousel was built to fix. Now the real set is cloned as
  many times as the shelf needs (`copies = max(2, 2*ceil(shelf/set))`, even
  so `translate(-50%)` lands on a seam), rebuilt from the real set on every
  rail filter, and the loop runs whenever more than one card is visible.
  `--shelf-t` is the half-track width at ~55px/s. Under reduced motion it
  is still a plain scroll row (`prefers-reduced-motion` block) — an iPhone
  with Reduce Motion on shows a static row by design. Verified in Chromium
  with a 3-clip and a 6-clip showcase (`scratchpad/v4/loopcheck.js`).
- **Legal pages restyled + the LLM/SEO pass (2026-09-02, late).** /tos,
  /privacy, /cookies share `_LEGAL_STYLE` / `_LEGAL_NAV` / `_LEGAL_FOOT`
  (defined just above `TOS_HTML`): the landing's fixed bar, paper ground,
  display h1, mono meta, hairline-ruled h2s, the one-row footer; the "Back to
  Highlightz → /login" link is gone (the logo goes home). The opt-out pages'
  `_OPTOUT_BASE_STYLE` is the same system on black (Twitch button keeps
  Twitch purple; confirm is the orange). For machines: `/llms.txt` was
  reworded — it used to say Highlight clips come from "unusual spikes in
  audience clipping activity", the plainest mechanism leak on the site; it
  now says quality + green label only (test bans the tells), names the seven
  signals from `_SIGNAL_TITLES`, the 30s recheck / 8h idle stop, per-plan
  Highlight budgets, the Clip Editor, the immediate opt-out, the credits
  point. New **`/llms-full.txt`** (llmstxt.org's full file, in `_OPEN_PATHS`,
  linked from llms.txt and robots.txt): the whole public copy as markdown,
  generated from `LANDING_HTML`'s FAQ markup, `tutorial_content` and
  `compare_content` (plans table, FAQ, walkthrough, comparison, credits,
  legal links) — so a model fetching one file gets everything the pages say
  and nothing they do not. Tests: `test_the_legal_pages_wear_the_site_s_bar_and_footer`,
  `test_the_llm_brief_does_not_describe_the_highlight_mechanism`,
  `test_the_full_brief_is_public_and_carries_the_faq_and_the_comparison`.
  Already in place and verified this pass: robots allows every AI crawler,
  sitemap lists all seven public pages with real lastmods, every public page
  has canonical + description + OG card + rel=alternate → llms.txt,
  structured data on all three marketing pages (SoftwareApplication +
  Organization/WebSite + FAQPage, HowTo, ItemList), and the landing's
  crawlable-text floor.
- **Admin page restyled, nothing hidden on a phone (2026-09-08).** `ADMIN_HTML`
  wears the site's system now: black ground, the display voice for the one
  heading and the rail figures, mono labels, the ember as the only action
  colour (current tab, selected filter, the mint button, Pro), hairline
  tables, Sora/Plex only. The old sheet referenced `--dur-fast`, `--dur-slow`,
  `--ease` and `--fg-2` without declaring them, so every transition was
  instant; they are declared in `:root` now and a test forbids undeclared
  vars. Phone (≤700): the users table used to HIDE every column past
  Membership. Now every table (users, refusals, invites, referrals, promo,
  clip record incl. the per-stream drill, reviews) stacks into cards; each
  cell shows its column name via `td::before{content:attr(data-l)}`, copied
  from the header by a `MutationObserver` (`labelCells`) after every render
  so the renderers know nothing about it. The clip record's header becomes a
  row of sort chips so sorting still works stacked. Tabs are a 2×2 grid,
  filters wrap, the drawer is full-width. Markup/JS otherwise untouched (all
  pinned substrings, zero backslashes, delegated handlers). Verified in
  Chromium at 1440/390 with stubbed `/admin/*` JSON
  (`scratchpad/v4/adminshot.js`): overflow 0, no clipped cells, no console
  errors, drawer + drill + sort exercised. The feedback and opt-out sub-pages
  followed the same day: both are built from `_ADMIN_SUB_STYLE` (tokens,
  bar, buttons, fields, chips, toast) plus `_admin_nav(current)` for the
  shared top bar with the current screen marked, defined just above
  `_ADMIN_FEEDBACK_HTML`. Feedback: composer as a hairline panel, ember
  chips, threads with an ember left rule when unread, our replies on an
  ember rule and theirs on a hairline; opt-out: the admin table, stacking
  into labelled cards on a phone. Their JS is untouched apart from class
  names (`scratchpad/v4/subshot.js` renders both with stubs).
- **Landing v4 — the cinematic page (2026-09-02, later the same day).** The
  owner's second full brief: delete every section below the cover and rebuild
  imagery-first (a Squarespace/Apple register: full-bleed frame, huge plain
  headline, product screens fanned in the foreground, hard dark→light cuts).
  **The cover (`#cover`: mark, wordmark, stat strip, glow, cue) is
  byte-identical** to v3 — markup, `.cover*` CSS, `.stats` CSS, the live
  counter script and the count-up/cover/slide script were diffed. Everything
  after it is new. Order (and the mandatory tonal rhythm): `#proof` dark →
  `#numbers` dark → `#catches` light → `#score` light → `#watch` dark →
  `#pricing` light → `#start` dark → footer. `.light` re-declares the ink
  tokens on the paper ground (`--paper:#F4F4F2`).
  - **Frames are real clip previews from the curated showcase, baked in per
    request** (`_frames("hero")` for the proof/close/scrub frames,
    `_frames("gallery")` for the shelf; `render_landing` fills FRAME_HERO /
    FRAME_END / SCRUB_FRAMES / SHELF / BIGNUMS). `_frame_tag` asks Twitch for
    the 1280x720 preview and steps down once to the stored URL via
    `onerror`. **With nothing curated, the product's own screens
    (`static/landing/tour-*.webp`) stand in**, pushed back (`img.ui`). The dev
    box cannot reach Twitch's CDN (proxy 403), so no clip frame could be baked
    into the repo — curate the showcase on prod and the page fills itself.
  - **The shelf is a looping carousel** (owner's follow-up: "moving in a
    circle"). The script clones `.shelf-set` once (aria-hidden, tabindex -1),
    marks the shelf `.is-loop`, and `@keyframes shelf-roll` slides the track
    by -50%; each set carries the gap as its own right padding so the join
    is seamless. Duration is derived from the set's width (~55px/s,
    `--shelf-t`). Pauses on hover / focus-within / off screen; reduced
    motion and no-JS get a still, scrollable single set. The rail filter
    hides cards in both copies and restarts the animation.
  - **Frames ask for the 1080p preview first** (owner: "the thumbnails
    need to be the 1080p version as well"). `_preview_ladder` builds
    `-preview-1920x1080` → `-preview-1280x720` → the stored URL, and
    `_frame_tag` puts the rest in `data-next`; the inline `onerror` steps
    down one rung per miss and stops (no loop). Twitch keeps different sizes
    for different clips and the big ones are not guaranteed, which is why
    it is a ladder and not a swap. **Prod's clips are in Twitch's newer
    layout** (`static-cdn.jtvnw.net/twitch-video-assets/…/landscape/thumb/
    thumb-0000000000-480x272.jpg`); probed 2026-09-02, it serves 1920x1080,
    1280x720, 1080x608, 960x540 and 640x360 for the same clip, so
    `_RE_PREVIEW` swaps the trailing `-WxH` in either layout. A URL with no
    size suffix is used as stored. Verify with a real URL from
    `_load_showcase()` on prod rather than assuming.
  - **The clip player is the whole screen and goes full screen on click**
    (owner: "all of them played in 1080p"). Twitch's clip embed picks its
    rendition from the player's size when it boots and has no quality
    parameter; the direct MP4 route is closed (see "Why the file itself is
    out of reach"). So `.exl-card` is 100vw×100vh, `openLb` calls
    `lb.requestFullscreen()` from the click gesture BEFORE assigning
    `ifr.src`, and `.exl:fullscreen .exl-meta` is hidden so the iframe is
    exactly the display (measured in Chromium: the embed boots at 1920×1080
    on a 1080p viewport). Leaving full screen closes the player. A clip can
    only be as sharp as the stream it came from.
  - **The rail is the engine's own `_SIGNAL_TITLES`** ("Chat Erupts", "Loud
    Reaction", …), read from `src/trigger/engine.py` at import; a showcase
    entry now records `signal` (the SignalType that led the clip) so a card
    files under the right tab; older entries are spread across tabs.
  - **Every wall tile is a real channel** (owner's call): the backfill
    `names` list in the wall script is sixteen well-known Twitch channels
    with the category each is known for (`{n,g}`), used after the showcase's
    own channels; dedup keys drop trailing underscores so `caseoh`/`caseoh_`
    are one channel. Nothing on the wall claims a channel is live or a
    customer — the tiles are the demo of the scoring, labelled with real
    names.
  - **The wall is `#watch` now, ten tiles (`var N=10`)**: `visibleCount()`
    returns 10 / 6 (≤1000px) / 4 (≤700px) and the CSS hides the same tiles
    (`.watch .wall .tile:nth-child(n+7)` / `(n+5)`). It fires in the ORANGE
    (every `--flare`/`--glow` in the tile rules became `--ember`/`--ink`) and
    a `.tile-pull` chip ("clip saved") rises out of the firing tile. The
    near-miss arithmetic and the 4-name backfill logic are unchanged.
  - **`#score` is scroll-scrubbed**: a 260vh track with a sticky scene; the
    score curve holds over the line from p≈.6 (`ramp`), the seven signals
    light at their `data-at`, the frame swaps in thirds. Reduced motion: the
    track collapses (`height:auto`) and `paint(1)` draws the finished frame.
  - **No FAQ on the page any more**, so `_faq_schema` returns "" when it
    finds no questions and the landing publishes no FAQPage.
    `_free_plan_answer` went with it. Pricing is `_pricing()`: a free lead
    line + two `.plan` columns (Starter, Pro) of `<span>fact</span><b>value</b>`
    rows, all from PLAN_LIMITS.
  - 77 tests that described the deleted sections were dropped or repointed
    (`scratchpad/v4/retests.py` is the record); the crawlable-text floor in
    test_seo_head went 4000 → 2000 because the brief cut prose on purpose.
  - **Phone pass** (owner: "the mobile ui … is bugged out on some pages").
    Rendered at 390×844 and 360×740 in Chromium (`isMobile`, DPR 2), four
    things were broken and are fixed + pinned in `test_landing.py`
    (`test_the_phone_layout_of_the_pages_that_broke`): (1) the proof
    section's outer two product screens were never hidden — `.fan img`
    outranked `.fan-l{display:none}`, the rule is `.fan .fan-l` now; (2) the
    stuck `#score` scene was taller than a phone viewport, headline under the
    fixed bar and the signals clipped — the script moves `.score-head` into
    `#score-lead` above the track under 900px (and back when wider) and the
    scene pads its top by `--nav-h`; (3) the cover's five-column stat band
    ran a five-digit count off the right edge — two columns under 700px, rows
    divided by the hairline (desktop band untouched); (4) half-width watch
    tiles cut the game and the signal labels to two letters — the game drops
    to its own line and labels size to their text. Harness:
    `scratchpad/v4/mobile.js` (note its `/landing/` stub must not swallow
    `/static/landing/*.webp` — that bug hid the fan for a while).
  - **The cover's mark is the room's light now** (owner: "a nice big blurred
    logo in the background on the hero"). The small sharp mark above the
    wordmark is gone; `.cover-bg` (absolute, z-index 0, under `.cover-in`)
    holds the same `logo-mark.png` at 104vh, `filter:blur(14–22px)`,
    opacity .5 (phone: 96vh, 12px, .45). The blur radius is deliberately
    modest — at 64px the H dissolved into a plain purple glow and stopped
    being the logo; the test pins ≤24px. The floor glow (`.cover::after`)
    still paints over it. `test_the_cover_mark_is_the_room_s_light_not_an_object_in_it`
    replaced `test_the_cover_mark_is_painted_flat`.
  - **The FAQ is back, as `#faq`** (owner: "I need a FAQ tab also … talk about
    Highlight clips and what they are because people wont know about
    those"). A nav tab after Pricing; a paper section between the plans and
    the close (tonal rhythm is now D D L L D L L D — the FAQ shares the
    paper with pricing, cut by a hairline). `_faq()` builds three groups
    (Using it / Highlight clips / Plans and the fine print, 17 questions) as
    native `<details>`, every number from PLAN_LIMITS; `_faq_schema` derives
    the FAQPage from that markup again, so the landing publishes FAQPage
    once more (`test_seo_layer`, `test_no_faq_page_is_published_without_questions`
    repointed). Copy rules that bit: `test_the_no_x_construction_appears_at_most_once`
    (no "no X, no Y" sentences — only the score section's "no black box"
    survives) and the clipper-credit ban ("viewers made" is a banned phrase).
    Kick stays out of the FAQ on purpose (scrubbed from marketing).
    **The Highlight answers do not say how Highlight clips are found** —
    owner: "this is our secret sauce that makes our clips better than the
    rest". Public copy says only that they are usually the higher-quality
    clips, that a green label (the `rd-clippedbadge`) marks the ones that
    stood out even more, that they carry no trigger score, and that they
    never take more than half the queue. The test bans the tells (viewer,
    audience, crowd, clipped, views, settle, cluster…) in that group. Keep
    it that way on the tutorial and in card titles too.
  - **The walkthrough (/tutorial) wears the landing's system now** (owner:
    "match the vibe and theme going on with the landing page"). `tutorial_html._CSS`
    was rewritten: the fixed bar with the landing's links (What it catches /
    How it scores / Channels / Pricing / FAQ / Tutorial / Compare), a black
    hero with the display sans and the overview screen hanging off its
    bottom edge, the paper ground for the reading (sticky mono rail, `01`
    step numerals in the orange, hairline rows, orange-rule tips, the
    landing's FAQ rows and buttons), a black close and the landing's one-row
    footer. No Lobster, no purple below the bar. `BASE_CSS` is that same
    sheet, and **/compare was restyled on it in the next commit** (owner: "do
    the compare page too"): black hero, the three products as the pricing
    page's columns (ours told apart by an orange top rule only), the
    price-argument as a black band, the matrix on hairline rows with the
    mono for answers (stacks to labelled cards under 900px, unchanged), the
    landing's FAQ rows, a black close, the one-row footer. Lobster is gone
    from the site entirely; `test_compare` pins the display voice and the
    shared bar/footer instead. `compare_content` now says "Highlight clips"
    (was "crowd suggestions" — a mechanism tell) and derives the closer's
    free-plan note from PLAN_LIMITS. **The credits section (`#credits`,
    `CREDITS` in compare_content)** was the owner's next ask ("they also
    charge for credits"): five rows (what is metered, what the plan
    includes, when it runs out, unused allowance, paid extras) × three
    columns, dated `CREDITS_CHECKED_ON` and linked to the companies' own
    help pages. Researched 2026-09-02 via search — the official pricing
    pages and help centres are egress-blocked from the dev container, so
    the figures come from the help-page snippets and three 2026 write-ups
    that agree; the owner should eyeball the linked pages once from a
    normal browser. Facts recorded: Opus — 1 credit = 1 minute of upload,
    60/150/300 a month, no standalone credit purchase (re-buy the plan or
    add a 300-credit + 2-seat pack), no rollover, monthly credits expire
    after 60 days / annual after 12 months, free cannot buy; Eklipse — YT
    Credits in minutes (30 free, 600 on Premium), next pack $39.98/mo for
    1,200 or $299.98/yr for 14,400, beyond that via support, free cannot
    buy, Pro Edits $18.99 / 3 for $49.99 / 7 for $99.99, VIP Pass per game
    unless annual, $27.99 in the mobile apps. Content updates in `tutorial_content.py`:
    Highlight clips say quality + green label only (no mechanism), the two
    "your trial includes it" leftovers are gone, the Account body and the
    stream-limit answer derive their numbers from PLAN_LIMITS, the Kick
    question is gone (scrubbed from marketing), and three questions were
    added (green label, clips kept per week, cancelling). The design-token
    tests run on the tutorial too: spacing on the scale, integer font sizes.
- **Landing v3 (2026-09-02).** A full "spec sheet" rebuild (hairline grids,
  mono labels, no Lobster, orange-only accent) shipped as `df56cbf` and was
  **rejected by the owner within the hour** ("you made it worse … poor and
  rushed"; reference shown: Squarespace's landing — big product imagery,
  personality). It was reverted wholesale (`716f411`) rather than patched.
  What the owner asked for instead, and what is live now:
  - **The nav is FIXED over the top of the page**, over the cover, with no
    lines (`.nav{position:fixed;top:0}`; still the hero band's #09070C tone,
    no border/backdrop). It is the first element in `<body>`. The hero is
    `min-height:100svh` with `padding-top:calc(var(--nav-h) + var(--s-3))`
    to clear it; `slideTo(coverEl.offsetHeight)` still lands slide 2 exactly.
  - **The tour** (`#tour`, right after the hero): Lobster title, a row of
    mono tabs, and a Squarespace-style row of six big cards that run off the
    right edge — each a REAL dashboard screen. Images are
    `static/landing/tour-*.webp` (23–40KB each), cropped from the tutorial
    captures with the sidebar removed (`crop (104,0,1440,835)` → 1200×750,
    q82; regenerate with PIL if the captures change). Cards carry the page's
    215deg rim light and the product's 14px radius; the active card gets the
    flare rim. Tabs ↔ row are linked by IntersectionObserver (root = the row)
    and `scrollTo` on click; a native scroll container, so it works with JS
    off. `test_the_tour_shows_the_real_screens_as_images_not_lifted_dom`
    pins: shipped WebP, width/height, lazy, real alt, tabs == cards.
  - Everything else below the hero is the page as the owner had shaped it
    over the previous sessions (stagger How-it-works + formula, grouped
    features with gold titles, pricing ladder, 16-question FAQ list, Lobster
    titles). **Do not "redesign" those again without a screenshot-level
    brief from the owner.**
- CSS traps: `.wrap` (class) beats `section` (type) on the padding
  shorthand — sections use longhand padding. Grid `1fr` means
  minmax(auto,1fr): mobile relies on minmax(0,1fr) + min-width:0 chains.
- **Showcase curation (admin)**: the dashboard has an admin-only **Landing
  Page** tab (NAV `adminOnly`, `LandingScreen` in aurora_html.py) listing
  what's live on the marketing page with Remove / ↑ / ↓ plus an "approved
  clips you can add" list filtered by streamer. Backed by
  POST /admin/showcase/{id} (toggle) and /admin/showcase/{id}/move?dir=.
  Cap is `_SHOWCASE_MAX` (8) and adding past it **409s** rather than
  silently evicting the oldest. Both endpoints broadcast
  `showcase_updated`; the ws handler re-pulls /landing/showcase so every
  admin tab (and the clip modal's Feature button) stays in sync. The
  per-clip Feature button in ClipModal still works — same endpoint.
  Showcase grid on the landing page is centered flex (partial rows centre).
- Landing features: animated capture demo, live clips counter
  (/landing/stats, monotonic clip_counter.json), admin-curated showcase
  (/landing/showcase + lightbox), FAQ (10 items — "How does billing work?"
  replaced the trial question), $15 pricing with promo hint, og/twitter
  cards, JSON-LD (SoftwareApplication + FAQPage), robots.txt + sitemap.xml;
  login/paywall are noindex.

## Formula — July 2026 human-calibration retune (n=1001)

Training Studio data (1001 blind human scores, 26 channels, 4 trainers) said
something blunter than "reweight": **the signals barely track human judgment.**
trigger_score vs human virality was +0.081; the bot's top-10% clips scored
3.91/10 from humans vs 3.11 for its bottom 10%. Audio and sentiment did not
even correlate with the matching human slider (-0.035 / +0.020), i.e. what we
measure as an "audio spike" is not what a person hears as one.

Applied a DELIBERATELY SMALL lean (owner's call: volume must not fall, clip
count is the felt value of the product):

    CHAT_VELOCITY 36 -> 38   (RAISED to protect volume — see below)
    AUDIO_SPIKE   24 -> 22   (noise in both datasets)
    VIEWER_SPIKE  15 -> 19   (ONLY signal both datasets back: AUC 0.73 +0.070)
    SILENCE_BURST 14 -> 11   (only significantly INVERTED signal, -0.102)
    EMOTE_HOMOG.  12 -> 10   (noise, token trim)
    KEYWORD        4 ->  5   (best new correlate +0.171 BUT 0/91 approved in
                              the outcome study and its human slider runs
                              inverted -0.276 — hedge, not a bet)
    SENTIMENT      5 ->  5   (noise but too small to matter)

**An equal pool does NOT by itself guarantee equal volume.** The first attempt
(VIEWER 20 / SILENCE 10 / CHAT 36) held the pool at 110 and still lost 6.6% of
clip volume on real data — and the ENTIRE loss landed on one channel
(yaboyyywill -16; every other channel flat, jynxzi +1). Reason: that channel's
clips lean on the signals being cut, and VIEWER_SPIKE is too rare there to give
the points back. Fix was raising CHAT_VELOCITY 36 -> 38: it is present in
nearly every clip, so it restores points broadly. Final measured impact -1.8%
(4 clips of 227 across all history), concentrated entirely on the same channel.
ALWAYS run simulate_weights before deploying a weight change; never reason
about volume from the pool total alone.

**The pool stays at exactly 110** — that is the volume guarantee, pinned by
`test_weight_pool_is_preserved_at_110`. Volume tracks pool SIZE against
unchanged thresholds; redistribution changes which clips rank high, not how
many clear the bar. Never shrink the pool to "raise quality".

REJECTED: the analyzer's own proposal wanted KEYWORD 4 -> 44 (the single
largest weight). That is the least-bad number in a field of noise taking the
whole budget, and it contradicts the 806-label outcome study. Do not apply
proposals unexamined.

Before deploying any weight change run the what-if on prod:
`venv/bin/python -m src.maintenance.simulate_weights` — replays every stored
clip's real signal vector through old vs new weights and prints the volume
delta, per-channel breakdown, and which moments would newly fail to fire.

Open threads from this dataset: zero clips were scored by 2+ trainers, so
inter-rater agreement is unmeasured (add an overlap mode before fitting
weights properly); 43% of records are jynxzi; and 10 clips scored 99-100/100
by the bot were rated 1/10 by humans — score saturation (`raw` caps at 100
BEFORE the multi-signal bonus) is the next thing worth investigating.

## VOD scanner — zero-results bug (fixed 2026-07-28)

A 56-minute VOD with **28,886 chat messages returned zero highlights**. Log:
`threshold: 49.6, peak_score: 37.8, moments: 0`. Not a fetch failure — the
scan worked, nothing could reach the bar.

Cause: the VOD bar is `profile.trigger_threshold x 0.62`, and the profile
threshold is the LIVE learned value, which climbs to the 80 ceiling on
heavily-rejected channels (lacy, marlon, stableronaldo, caseoh_, drsunscreen,
ishowspeed, joe_bartolozzi, flats all sit at 80). 80 x 0.62 = 49.6, while real
VOD scores peak near 38. The 0.62 scale was anchored to a *theoretical*
chat-only ceiling (~72) that never actually occurs.

Two fixes:
1. `_VOD_MAX_BASE = 65` caps the inherited threshold — a rejection-inflated
   live gate ("should I clip right now?") must not gate a VOD *search*
   ("show me this stream's best moments"). Bar drops 49.6 -> 40.3.
2. **Ranked fallback**: when the threshold pass finds NOTHING, surface the
   top-scoring seconds from `score_timeline` (already recorded during the
   scan — no rescan), spaced by COOLDOWN, flagged `below_threshold: True`.
   Only fires on a completely empty scan; padding a scan that found a real
   highlight with mediocre runners-up would make good scans worse.

**The cap alone is NOT sufficient** and the regression test says so — 40.3 is
still above the 37.8 peak that VOD reached. The guarantee comes from the
fallback, which is robust to any score distribution.

### Quality pass (2026-07-28, second round)

Root cause of mediocre results: **VOD scanning is chat-only** — it scores from
4 signals worth 58 points, while live uses 7 worth 110. It judges highlights
with 53% of the formula, which is why real peaks top out near 38.

Two additions:

1. **Viewer clips as ground truth** (`twitch_clips.get_clips_for_vod`). Clips
   real viewers made from the SAME VOD are merged as first-class moments,
   ranked by view_count, deduped against detected ones by COOLDOWN, badged
   "N clipped it" in the UI. A human already decided those moments mattered —
   no inference needed. **`vod_offset` is the clip's END position**, so start =
   `vod_offset - duration`; it is null for clips made during a live broadcast
   and those are skipped. Helix has no video_id filter, so it pages the
   broadcaster's clips (5 pages max) and matches client-side. Fails soft.
2. **Percentile selection** (`_VOD_PCTL = 0.97`). Selection now also runs
   against THIS VOD's own score distribution; effective bar is
   `min(absolute, p97)`, so it can only ADD candidates and `_top_moments`
   still ranks/caps. Self-normalising: identical behaviour on a 200-viewer
   channel and on xQc, and it cannot be mis-anchored the way the absolute bar
   was. Skipped below `_VOD_PCTL_MIN_N` (120) scored seconds — too thin for a
   percentile to mean anything.

Still open: real VOD peaks (~38) sit right on the DEFAULT bar (60 x 0.62 =
37.2), so a healthy channel yields roughly one moment per hour-long VOD from
detection alone. The percentile pass papers over this; the 0.62 scale itself is
probably anchored too high, but recalibrating needs peak scores from several
scans, not one. **Idea 3 (peak prominence) and idea 4 (VOD audio) remain
unbuilt** — note that audio should NOT be ported until the audio signal itself
is fixed (it correlates -0.03 with human virality).

## Dead-channel bug — decay only ran while watching (fixed 2026-07-29)

Eight prod channels sat pinned at the 80 threshold ceiling (lacy, marlon,
stableronaldo, caseoh_, drsunscreen, ishowspeed, joe_bartolozzi, flats). lacy
had 225 stored clips and ZERO that would fire.

Nobody set 80 — the bot learned it. Reject = +0.75, approve = -2.0, ceiling 80.
With 724 rejections against 17 approvals, several channels walked to the cap.

Threshold decay DID exist (10%/hour toward the preset seed) but lived inside
`_profile_update_loop`, which runs `while self._running`. So it ticked **only
while a channel was actively monitored, and only after an hour of continuous
uptime**. A channel that hit the ceiling and then went unwatched — stream
ended, idle reaper, user removed it — froze there permanently. Self-
reinforcing: nothing fires at 80, so nothing is approved, so nothing pulls it
down. Streams monitored in bursts under an hour never decayed at all.

Fix: `StreamerProfile.decay_elapsed(seed, now)` applies decay as a function of
**elapsed wall-clock time**, and `ProfileManager.load` calls it, so a profile
heals whether or not anyone was watching. `last_decay_ts` persists on the
profile (round-trip covered by a test — without it every load restarts the
clock and decay silently never accumulates, the same class of no-op as the
original bug). The worker's hourly tick now calls the same function, so there
is one implementation rather than two that can drift. Catch-up is capped at
720 hours. Signal weights ride the same clock (5%/hour vs the threshold's 10%
— a learned preference is worth more than a drifted threshold).

Recovery from the ceiling toward a 60 seed: 6h -> 70.6, 24h -> 61.6, 72h -> 60.
Active rejection still holds the bar (one reject is +0.75 against ~10% of the
gap per hour), so this rescues neglect, not genuine strictness.

Preview before deploying: `venv/bin/python -m src.maintenance.show_stuck_profiles`
(read-only; lists every profile, its seed, and what happens on next load).

## Verification workflow (what "done" means here)

1. `python -m pytest tests/` — ~90 tests, all green.
2. JSX: extract babel block → babel.transformSync with preset-react.
3. Render in headless Chromium (Playwright, executablePath:
   '/opt/pw-browsers/chromium'). unpkg/jsdelivr are BLOCKED by the sandbox
   proxy — vendor React/ReactDOM/Babel locally. Stub API routes with fixture
   JSON; register catch-all Playwright routes BEFORE specific ones (matching
   is newest-first). Dismiss the first-run welcome modal before interacting.
4. Real screenshots at 1440px and 360–390px, eyeballed, before any deploy
   command is given. Known cosmetic: +6px scrollWidth at 360px from the hero
   demo glow — pre-existing, clipped by body overflow-x:hidden.

## Maintenance commands (server)

- Backup now: `venv/bin/python -m src.maintenance.backup`
  (nightly cron installed: `10 4 * * *`, logs to backups/backup.log).
- Token key rotation (already applied; keep for future rotations):
  `venv/bin/python -m src.maintenance.rotate_token_key [--apply]` —
  dry-run default, snapshots users.json, idempotent.
- Threshold maintenance: `venv/bin/python -m src.profiles.reset_feedback`
  (dry-run default) / `--raise-floor` (surgical) / `--apply`.
- Data lives in `clips/` (users.json, clips.json, profiles/,
  training_log.jsonl, clip_counter.json, showcase.json) — untouched by
  git reset deploys; owned by the `highlightz` user.

## July 2026 audit — remaining open items

- **Off-site backup** (HIGH): local tar only today; set BACKUP_S3_* to a DO
  Space — zero code changes needed.
- Redis pub/sub listener has no reconnect: a Redis blip kills the listener
  task → whole process exits → systemd restarts (~10s blip, sockets drop,
  streams restore on boot). Clip processor retries connection errors with
  no backoff (tight error-log loop during outages).
- requirements.txt is fully unpinned; no CI runs the test suite.
- Delete `clips/users.json.pre-rotation` once rotation is confirmed good.
- Paywall feature list says "Per-channel AI learning baseline" — contradicts
  the "not AI" branding (one-line fix).
- Smaller leftovers: /auth/kick 503s before redirect when unconfigured;
  orphaned blank Kick account in prod users.json; backup tar not written
  atomically; counter seed double-counts reviewed clips; VodScreen reconnect
  duplicate moment (cosmetic); 
  PROCESSING_KEY dead constant in job_queue.py; end-to-end test-mode Stripe
  checkout never confirmed on prod.

## Clip Upload — the social-publishing foundation (started 2026-07-31)

**TWO INDEPENDENT HALVES, two flags.** They are held back separately because
the reason for holding one back does not apply to the other:

| Flag | What it gates | Why |
|---|---|---|
| `CLIP_IMPORT_ENABLED` | "Your Twitch clips" — browse every clip on your channel | **Complete on its own.** Ready to launch whenever you want. |
| `UPLOADS_ENABLED` | drag-and-drop upload + library + the editor | **Released to Pro 2026-09-15; defaults True.** Now the kill switch, not the release gate. |

The tab renders if EITHER is on (`clipTabOn`), so import can ship alone.

### Clip import (`GET /twitch/clips`)

Lists a user's own clips through documented Helix — metadata only, and it can
never be a route to the video file (that question is CLOSED, see below). Fetched
live and cached 120s rather than stored: a local mirror of Twitch's data goes
stale the moment a clip is retitled or deleted, and there is no reason to own
that problem.

Three things not to regress (`tests/test_clip_import.py`):
1. **The broadcaster comes from the SESSION, never the request.** Honour a
   client-supplied channel and this stops being "your clips" and becomes a
   general-purpose endpoint for enumerating anyone's clips, on our app token
   and our Helix budget.
2. **One page per request, plus a per-user rate limit** (12/min). Helix is 800
   points/min shared across every user AND with live clipping; a helper that
   paged to exhaustion would let one import starve the clip workers.
3. **A Twitch outage is a 502, not an empty list.** An empty list renders as
   "you have no clips" — a lie the user would act on.

Helix sorts clips by **view count, not recency** (documented quirk that has
bitten this codebase before). The payload says `sorted_by: view_count` and the
UI offers its own Most-viewed / Newest toggle rather than claiming an order it
does not have.

### Why the file itself is out of reach (settled 2026-07-31)

`src/maintenance/probe_clip_media.py` run against prod: clips now return
`static-cdn.jtvnw.net/twitch-video-assets/…/landscape/thumb/thumb-…jpg`. The
widely-documented trick (`clips-media-assets2…-preview-480x272.jpg` → strip
suffix, append `.mp4`) assumed the thumbnail sat beside the video; in this
newer asset layout it is under a separate `/thumb/` directory, so **no suffix
swap yields the file**. Do not go fishing for a replacement pattern — that is
guessing at undocumented URLs, and the probe exists so this can be re-checked
with evidence instead. Two earlier attempts produced convincing-looking 403s
that meant nothing (the media path is NOT the clip slug; and every record in
our own `clips.json` carries a VOD thumbnail, so it cannot answer this either).

### Uploads specifically

**HELD BACK — `UPLOADS_ENABLED=false` (the default).** Built and tested, but
not released: shipping "upload a file, then nothing" is worse than not
shipping. Users get an under-construction screen; **the API also returns 503**,
because a UI-only gate still lets a direct POST write to the shared 50 GB disk.
Admins bypass the flag so the owner can exercise it on prod, and their
dashboard shows an orange "Admin preview — your users see an under-construction
screen" banner, so a hidden feature can't be mistaken for a launched one.
**To launch:** set `UPLOADS_ENABLED=true` in prod `.env` and restart. The Pro
plan gate is independent and still applies (`test_the_plan_gate_still_applies_
once_the_feature_is_switched_on`).

**Why it exists.** TikTok's Content Posting API and Instagram's publishing API
both take either raw bytes or a URL on a domain you have *verified you own*.
Neither accepts a twitch.tv link. So posting a clip anywhere — and any editing
— requires possessing the file. That is the whole reason this feature holds
video when nothing else in the product does.

**v1 source is the user's own upload**, deliberately: broadcasters can already
download their own clips from the Twitch Creator Dashboard, so this asks for a
file they are entitled to and keeps us clear of Twitch entirely. The important
architectural point: **the video source is one function, and everything
valuable is downstream of it.** The editor, vertical reframe, captions and
publishing do not care where the MP4 came from — so build those against the
safe source, and swapping in server-side fetching later (if that call is ever
made, with revenue data rather than speculatively) is a small delta.

**Where things are:**
- `src/uploads/library.py` — storage, quota, container sniffing. All caps in
  `config/settings.py`: `upload_max_file_mb` 300, `upload_max_user_mb` 2048,
  `upload_max_total_mb` 25600.
- API: `GET/POST /uploads`, `GET /uploads/{id}/file`, `DELETE /uploads/{id}`.
  Pro-only (`PLAN_LIMITS[...]["uploads"]`), same gate shape as the VOD scanner.
- Frontend: `UploadScreen` in `aurora_html.py`, nav id `uploads`.
- Files land in `clips/uploads/<user_id>/<uuid>.<ext>` — under the gitignored
  `clips/`, so prod data never reaches the repo.

**The three things that must not regress** (all in `tests/test_uploads.py`):
1. **The global cap is the real safety net.** The droplet has ONE 50 GB disk;
   a full disk stops clipping, billing writes and the dashboard, not just
   uploads. Size is checked *during* the copy, not after — checking afterwards
   means the bytes already landed, which is not a cap.
2. **Client input never becomes a path.** Stored paths are a server UUID plus a
   whitelisted extension. The filename is display text only. If that ever
   regresses to joining the client name onto a directory, `../../etc/cron.d/x`
   is a remote write.
3. **Content-Type proves nothing.** A browser labels anything `video/mp4`.
   Containers are sniffed from magic bytes (ISO `ftyp` / EBML) and nothing else.

Also: uploads are deleted with the account (`delete_all_for_user`), one user's
id is a 404 to another, and playback serves HTTP Range (206) so seeking works
without re-downloading a 300 MB file.

**Deploy note:** `deploy/nginx.conf` already carries `client_max_body_size
500M` (a pre-pivot leftover HANDOFF used to list as unnecessary — it is now
load-bearing). No nginx change needed. **Do not lower it below
`upload_max_file_mb`** or uploads fail at the proxy with an opaque 413.

**Next, in order:** ~~vertical reframe + captions~~ (both done — see below),
then TikTok/IG OAuth + publishing.

### Clip Editor + auto-captions (2026-08-01)

The tab is named **Clip Editor** (`uploads`). Adding streamers moved to the
**Live Streams** tab; **Clip Review** is now only clip reviews.

**Editing and export run in the BROWSER, not on the droplet.** Trim, shape
(9:16 / 1:1 / 16:9), zoom, position, title text and burned-in captions all
draw through one function — `paintFrame(ctx, video, o)` in `aurora_html.py` —
and export re-renders that same path into a `MediaRecorder`. This is the single
most important cost decision in the feature: server-side ffmpeg encoding on a
1 vCPU box would contend directly with the audio meters, and the earlier plan
in this file ("expect to need a dedicated encode droplet") is what browser
encoding avoids entirely. **Do not move export server-side** without a very
concrete reason.

Traps already paid for, do not re-learn them:
- **The paint loop changes no state, so React does not re-render while a clip
  plays.** Anything positioned from `videoRef.current.currentTime` *during
  render* is frozen wherever the last state change left it — that is exactly
  how the trim playhead shipped stuck at 0%. The playhead and the clock are
  written imperatively from inside the rAF loop (`headRef` / `clockRef`).
  Calling `setState` every frame instead would re-render the whole editor 60x
  a second; don't.
- **Whisper segments are sentences, not captions.** Straight from the model, a
  clip of continuous speech is often ONE segment spanning the whole thing — a
  correct transcript that renders as a single caption that never changes. Cues
  are rebuilt from word timings; see `_cues_from_words`.
- **MediaRecorder WebM carries no duration header** — `video.duration` is
  `Infinity` until you seek to a huge time (`1e101`). Exported clips would not
  play/scrub without that.
- **Export races its own recorder**: needs a settle delay before start, a
  wall-clock floor, a `requestData()` before stop, and a guard against the
  canvas being resized mid-export.
- **Python eats backslashes before the browser sees them.** `split('\n')` in
  the JSX string became a real newline and white-screened the app. Use
  `String.fromCharCode(10)`. The JSX checker must extract from the **parsed**
  `DASHBOARD_HTML`, not the raw source file, or it validates text the browser
  never receives.

**Auto-captions — Whisper on THIS droplet (owner's call, 2026-08-01).** The
recommendation was a paid transcription API (~$0.006/min, no CPU cost); the
owner chose the free path, so it is built to be safe rather than fast:

- `src/captions/transcribe.py`. `faster-whisper`, `tiny.en`, `compute_type=
  "int8"`, `beam_size=1`, `word_timestamps=True`, VAD off.
- **VAD is OFF (`captions_vad`, default false) and the numbers say so.** The
  voice-activity filter discards audio before transcription, so anything it
  misjudges is gone with no downstream stage able to recover it. A/B on prod
  via `src/maintenance/caption_vad_test.py` — same clip, same build, only the
  flag different:

  | vad_filter | cues | words | coverage | took |
  |---|---|---|---|---|
  | True  | 6 | 17 | 8.37s of 30.01s = **28%** | 4.0s |
  | False | 8 | 19 | 23.66s of 30.01s = **79%** | 2.8s |

  It was also **faster** with VAD off — on a clip this short the VAD pass costs
  more than the audio it skips, which kills the CPU argument that was the only
  reason to have it. Short-form clips are its weak case anyway: game audio and
  music sitting under the voice. `CAPTIONS_VAD=true` puts it back, but re-run
  the A/B before believing it.
- **`word_timestamps=True` is load-bearing, not a nicety.** Without it there
  are no word timings, `_cues_from_words` takes its keep-the-whole-segment
  fallback for everything, and captions collapse back to one static blob with
  all the cue-shaping code still present and silently doing nothing. Guarded by
  `test_word_timestamps_are_requested_from_whisper`. Cue bounds live in the
  `_MAX_CUE_*` constants — raise them and captions read like subtitles instead
  of short-form captions.
- **Four CPU guards, all mutation-tested in `tests/test_captions.py`** (each
  guard was removed and the test confirmed to fail): `_slot =
  asyncio.Semaphore(1)` is **process-wide, not per user** — one transcription
  at a time, ever; `cpu_threads=1` (CTranslate2 otherwise grabs every core it
  sees, which here is the only one); a hard `captions_timeout_s` so a
  pathological file cannot pin the core; and the temp WAV is removed in a
  `finally`.
- The model is **loaded lazily and once**, so a user who never asks for
  captions never pays the load, and a droplet without `faster-whisper`
  installed still boots and clips normally.
- Rationale for all of it: clip detection is the product, captioning is a
  convenience. If they ever compete, detection wins.
- Flags: `CAPTIONS_ENABLED` (default false), `CAPTIONS_MODEL` (`tiny.en` —
  `base.en` is ~2x the cost for a modest gain; only move up if the box is
  visibly idle), `CAPTIONS_TIMEOUT_S`.
- API: `GET/POST /uploads/{id}/captions`, one running job per user (429 on a
  second). Broadcasts `captions_progress` / `captions_ready` /
  `captions_failed`, all handled in `ws.onmessage`. Captions are stored beside
  the video (`<video>.captions.json`) so deleting the upload takes them too.

**UNVERIFIED FROM DEV, AND WHY:** the dev container's egress proxy blocks the
weights host (`httpx.ProxyError: 403`), so `_run_whisper` has **never actually
executed here**. Everything around it — queueing, the semaphore, storage, the
API, the UI, failure rendering — is verified in tests and in headless Chromium.
That one function is deliberately isolated so the unverified surface is as
small as possible. Confirm it on prod:

```bash
venv/bin/pip install faster-whisper                       # deploys never pip install
venv/bin/python -m src.captions.transcribe --selftest      # downloads + runs the model
```

Browser-side note: **enabling captions must not tempt anyone into COOP/COEP.**
`SharedArrayBuffer` is off, which rules out in-browser Whisper (wasm), and
turning it on would break the cross-origin Twitch embeds the dashboard depends
on. That is why transcription is server-side at all.

Encoding is a genuinely different resource profile from the current box — if
export ever *does* move server-side, expect to need a dedicated encode droplet.

### Clip Editor rebuilt for smoothness (2026-09-08)

Same features (trim, shape, crop/blur fill, zoom + position, title text,
auto-captions, export to the Scheduler), rebuilt so they are fast to use.
What changed and why, in `ClipEditor` / `EdTimeline` / `buildThumbs` /
`outputSize` in `aurora_html.py`:

- **Timeline is a filmstrip with draggable cut points.** 16 thumbnails from a
  second muted video element (`buildThumbs`, batched in as they are made),
  the cut lit and the rest dimmed, in/out handles and a playhead all driven
  by one pointer model with pointer capture (a drag survives the finger
  leaving the strip). Dragging a handle seeks the preview to that frame.
  Keyboard: Space/K play, ←/→ one frame (Shift = 1s), I/O set start/end at
  the playhead, Home/End, Esc closes. Preview loops inside the cut.
- **The stage is the framing control.** Drag pans, wheel and pinch zoom
  (wheel is a hand-wired non-passive listener; React's is passive and the
  page would scroll). Sliders remain for precision.
- **Paint on demand.** One rAF loop registered once, reading everything
  through `latest` (a ref refreshed by render). A paused editor paints only
  when `dirtyRef` is set (any draw state change, `seeked`, `loadeddata`);
  playing or exporting paints every tick. Measured in Chromium: 0 paints/s
  paused, 60 playing. `seeked` marking dirty is what makes a scrub show the
  frame under the finger rather than the previous one.
- **Export cannot hang any more.** The old editor hung at 0% if you pressed
  Export while the preview was playing (reproduced in the harness: 90s and
  never finished). `runExport` pauses the preview first; every wait in
  `exportRecorder` is time-boxed (`AudioContext.resume` 1s, the in-point
  seek 3s, a stall guard of real time + 6s on the recording loop, `onstop`
  4s). Verified: export-while-playing of a 5.4s cut finishes in ~6s and the
  file decodes at 720x1280.
- **Output size follows the shape** (`outputSize`): 9:16 → 720x1280 or
  1080x1920, 1:1 → 720/1080 square, 16:9 → 1280x720 or 1920x1080, HD only
  when the source's short side is ≥1080. 16:9 used to render 2276x1280.
- **Side panel is tabbed** (Trim / Frame / Text / Captions, the last only
  when `captionsOn`) with the export button pinned in a footer; on a phone
  the editor is the whole screen and the footer is sticky.
- **Two rendering traps, both pinned by tests:** (1) a canvas as a grid
  item with `max-width/max-height` did NOT scale in Chromium — it sat at
  native size cropped to the stage top, so captions and the bottom of every
  frame were off screen; the canvas is now `position:absolute;inset:0;
  object-fit:contain` inside a `display:block` stage with a definite
  height. (2) the late `@supports .glass` gradient made `.ed` near
  transparent and the library page bled through on a phone; `.ed.glass` is
  solid `--rd-bg-2`.

**Blur fill and captions, quality pass (2026-09-08, same day).**
- *Blur backdrop* (`blurBackdrop`): two offscreen downscales (1/4 → 1/16 of
  the output) and one smoothed upscale; the single `ctx.filter` pass runs on
  the 1/16 canvas (a few thousand pixels) and only where filters exist. It no
  longer needs `ctx.filter` at all — the old version fell back to a plain
  crop without it (Safari < 18, some Firefox), and on browsers that had it
  ran a full-frame 28px blur on every tick during playback AND export.
  Measured in software-rendered Chromium: 22 fps → 50 fps in blur mode. A
  soft shadow rect under the contained picture separates it from a backdrop
  made of the same colours. The two offscreen canvases are module-level and
  reused (`_BG`).
- *Captions* (`drawCaption`): Inter (the dashboard's self-hosted face —
  the old code asked for Sora, which the dashboard never loads, and drew
  the fallback), preloaded with `document.fonts.load` before the first paint
  so an export never starts in a fallback font. Styles: **Outline** (thick
  dark stroke + soft shadow) or **Boxed** (rounded plate per line), optional
  **ALL CAPS**, and **Word pop**: the word being spoken lit in `#F7A745`.
  Word pop needs per-word timings, which cues now carry —
  `transcribe.Segment.words = [[start, end, word], …]`, filled by
  `_cues_from_words` (empty when a segment had no word timings, so nothing
  is invented; the editor then draws the line unlit). Captions produced
  before this change have no `words` and simply render without the pop;
  regenerating adds it. Word-by-word layout is measured, so the line is
  centred as a whole and wraps at 86% of the frame, max three lines.
- Verified by exporting in blur mode with captions and decoding a frame out
  of the file (`shots/*-file-frame-*.png`): backdrop, plate/outline and the
  lit word are all in the bytes, not just the preview.

**Export sharpness (2026-09-08, same day).** Owner: "after editing, some
clips get blurry". Measured with `scratchpad/ed/sharp.js` (variance of the
Laplacian on a decoded frame of the export vs the source frame drawn the
same way) and `bitrate.js` (does the recorder honour `videoBitsPerSecond`?
Yes, proportionally: 6 Mbps asked → 3.4 achieved, 16 → 7.8 on detailed
content; the flat test clip is content-limited so it cannot show the gain).
Three fixes, all pinned in `test_dashboard_contract.py`:
1. `paintFrame` sets `imageSmoothingQuality='high'` — every crop is an
   upscale (16:9 → 9:16 is 1.78x) and the default resampler is bilinear.
2. Bitrate budget 16 Mbps HD / 10 Mbps SD (was 9 / 6): a 1080p Twitch clip
   arrives at 6-8 Mbps and the old export landed at 1.8 Mbps.
3. `REC_TYPES` lists High (`avc1.640028`) and Main (`avc1.4D401F`) before
   Baseline — same bitrate, more detail (CABAC, B-frames).
Plus `outputSize` now ships the 1080 class (1080x1920 / 1080x1080 /
1920x1080) for any source of 720p and up, reversing the earlier
"never upscale" rule on purpose: the platforms re-encode every upload to
1080x1920 with their own scaler, and a 720x1280 file comes out of that
softer than the same picture delivered at 1080x1920. Export of a 5.4s cut
at 1080x1920 still runs in real time (6.6s) in software-rendered Chromium,
blur layout included. What cannot be fixed here: a 9:16 crop of a 1080p
source is a 607px-wide region; every tool upscales it, and Punch In zooms
it further. If the owner still sees softness on prod, check the SOURCE
(a 720p download from Twitch is the usual culprit) before the pipeline.

**Templates (2026-09-08, same day).** Five one-click starting points in a
row above the side-panel tabs (`TEMPLATES` in `aurora_html.py`), copied from
the formats streamer clips ship in on TikTok / Shorts / Reels (researched
2026-09-08: facecam-top/gameplay-bottom at ~40/60 is the standard; full
frame with word-level captions; blurred fill keeping the 16:9; punch-in
reaction zooms; a hook line at the top). Each is a complete set of the
editor's own knobs (shape, layout, fill, zoom, position, caption
position/style/caps/word-pop/size, and for the hook the title position and
size), applied through `applyTemplate` → `SETTERS`, landing on the tab that
most wants a human look. Nothing is locked afterwards.

| id | name | what it sets |
|---|---|---|
| `camgame` | Cam + Game | **new `layout:'split'`**: top 40% is a window cut from the source around the camera (`zoom` = tightness, `offX/offY` = where), bottom keeps the whole frame at full width, blurred fill behind both, boxed ALL-CAPS captions `low` (under the gameplay) |
| `full` | Full Frame | 9:16 crop, zoom 1, outlined captions bottom, word pop |
| `blur` | Blur Bars | blur fill, boxed ALL-CAPS captions `low` |
| `punch` | Punch In | crop, zoom 1.35, big (0.07) boxed ALL-CAPS captions |
| `hook` | Hook Title | crop, title at top at 0.09, focuses the text box |

Layout note from the same pass: the export footer (`.ed-foot`) is no longer
inside the side panel. `.ed` is a grid (header across the top; main | side;
footer as its own row under the side column, `.ed-body{display:contents}`
on desktop) so on a phone the footer is a row under the scroller rather
than a sticky element inside it — sticky covered whatever control had
been scrolled to the bottom edge, which the harness hit on every run.

The split layout is also a manual control (Frame tab → Layout). In split
mode a stage drag moves the camera window (sign inverted and scaled by
1/zoom so the picture follows the finger) and zoom goes to 4. `SPLIT_TOP`
is the one constant. Tests: `test_there_are_five_templates…`,
`test_the_split_layout_draws_a_camera_window…`,
`test_the_template_row_is_in_the_panel…`.

Harness: `scratchpad/ed/` — `mkclip.js` records a 12s test clip in
Chromium itself (no ffmpeg on the box), `harness.js` serves the real
`DASHBOARD_HTML` with vendored React and stubbed `/me`, `/uploads`,
`/publish/*`, and `edrun.js` drives open → scrub → drag handle → I/O →
wheel/pan → shapes → blur → play → export-while-playing → catches the
download and decodes it. This Chromium has no H.264, so its MP4 is VP9 in
fMP4; real Chrome picks `avc1/mp4a` from `REC_TYPES` as before.

### Editor quality pass — export, preview, captions (2026-09-15)

Owner: "still not the highest quality … make everything clean and smoothly
working. Captions are still crappy and the fonts look pixelated." Everything
below was measured before it was changed; the harnesses are in the session
scratchpad (`ed/preview_sharp.js`, `ed/export_fps.js`, `ed/export_fa.js`).

**The export was the smoothness problem, and it was structural.** MediaRecorder
records the canvas in REAL TIME: it keeps whatever frames the encoder finishes
before the next one lands and drops the rest, and spends bitrate on its own
schedule. On the real paint path (blur fill + caption) in software-rendered
Chromium: `captureStream(30)` → **10.8 fps in the file**, `captureStream(60)`
→ 11.6, at **1.5 Mbps against 16 asked for**. A laptop GPU does better, but
smoothness depends on the machine and 60 fps is never guaranteed.

**Frame-accurate export (WebCodecs), now the default where the browser can:**
`exportFrameAccurate` in `aurora_html.py`. `requestVideoFrameCallback` hands
over every presented frame; the canvas is painted for exactly that media
time; the frame goes to a `VideoEncoder`. Three things make it lossless:
encoder backpressure PAUSES playback until the queue drains (never drops);
an element skip (`presentedFrames` jumps) halves `playbackRate` AND seeks
back to the last encoded frame so the skipped ones are presented again; and
re-presented frames are deduplicated by media-time timestamp. Audio is
decoded OFFLINE from the source (`decodeAudioData` → `OfflineAudioContext` at
48 kHz → `AudioEncoder`), so it cannot drift or stall. Container by vendored
muxers in `src/dashboard/static/vendor/` (mp4-muxer 5.2.2 / webm-muxer
5.1.4, MIT, unmodified IIFE builds — the raw encoder output is an elementary
stream nobody can open, which is why this was never wired before): MP4
(H.264 + AAC) where those encoders exist, else WebM (VP9 + Opus).
`frameAccurateSupport(w, h, fps)` probes with the REAL output — H.264 level
4.0 is only rated to 1080p30, so 1080x1920@60 asks for 4.2 first.
MediaRecorder stays as the fallback (now `captureStream(60)` for HD) and
`runExport` sizes the canvas to the output synchronously before either path.
**Measured (`export_fa.js`, VP9 branch, this container):** 60 fps source →
**62 fps file, 154 frames, every presented frame kept** (161 callbacks, 7
re-presented dupes correctly skipped); 30 fps → 30.4 fps, 76 frames, done in
half real time. A decoded frame of the output carries the blur, the title
and the lit caption word. **Unverified here, on purpose stated:** the MP4
branch (H.264/AAC) — this Chromium has only the free codecs; the code path is
identical with a different muxer and runs on any user's Chrome/Edge/Safari.
If an export ever comes out wrong on prod, the first check is
`frameAccurateSupport` in the console: `null` means the recorder ran.

**"Fonts look pixelated" — not reproducible, and the bitmap is sharp.**
`preview_sharp.js` renders the same frame two ways at 2x: the shipped
1080x1920 canvas CSS-scaled into a 236px stage, and a canvas painted at the
stage's own device-pixel size. **Laplacian variance 1374 vs 1376 — identical
on screen**, and the export bitmap at 1:1 is clean Inter 800 with a crisp
stroke (`shots/export-bitmap-caption-1to1.png`). The font is a real variable
face (400–800), so 800 is not synthesized. Whatever the owner saw is either
their display path or the old low-fps/low-bitrate export smearing text —
the export fix is the likeliest cure. Ask for a screenshot before touching
`drawCaption` again.

**Preview is painted at display size anyway** (`stageSizeRef` fed by a
`ResizeObserver`; the paint loop sizes the backing store to stage × DPR,
capped at the output). Same picture, about a fifth of the pixels per tick —
that fifth was the stutter on a laptop GPU or a phone. The export resizes to
the real output before it starts and `busy` holds it there.

**Captions: the defaults were the problem.** `tiny.en` / greedy / no prompt —
the cheapest settings Whisper has — and the prod A/B (`caption_model_test`)
showed tiny.en mis-hearing and greedy decoding TRUNCATING the tail of what was
said. Defaults are now **`base.en`, beam 5**, and a generic register prompt
("Live Twitch stream. A streamer reacts and commentates over gameplay, with
chat.") — generic on purpose: a prompt that names a word tempts a small model
to insert it. Cost is a slower caption job, never a slower clip (serialised,
timeboxed, detection wins the core). `CAPTIONS_MODEL=tiny.en` puts it back.
The cue shaping (`_MAX_CUE_*`) and the word-pop rendering were already the
short-form standard and are unchanged.

**Transitions and sound effects in the templates (2026-09-15, same day).**
Owner: "our editing preset models add sound effects and small transitions."
- *Transitions* are pure functions of media time inside `paintFrame` /
  `drawCaption`, keyed off `o.inPt`/`o.outPt` (Infinity when there is no
  cut, which disables them with no special case): a zoom punch (1.12x → 1x
  over `TRANS_DUR` 0.45s, a transform around the whole video block so every
  layout gets it), fade in / fade out painted LAST over captions and title,
  the title rising into place over 0.35s (`textAnim`), and a caption
  word-pop (1.14x → 1x over 90ms, scaled about the word's centre; needs the
  word's start time, which timed cues now carry as `st`). One draw path
  still — the preview and both exporters get the identical frame.
- *Sound effects are SYNTHESIZED* (`SFX` in `aurora_html.py`: whoosh, hit,
  pop, riser, ding), not sample files: no asset to licence, nothing the
  dashboard's script rules would have to allow, and the same function
  schedules the same nodes on a live `AudioContext` (preview and the
  recorder export, through a new `sfx` bus on `audioGraph` that feeds both
  `monitor` and `dest`) and on the `OfflineAudioContext` the frame-accurate
  export renders through — so the file carries exactly what the preview
  played. Noise is seeded, so two renders of one clip are byte-identical.
  `sfxPlanFor(span, in, out, gain)` is the plan: one sound at the cut's
  start, one landing 0.35s before its end. A silent source with effects
  still gets an audio track.
- *Verified* (`export_fa.js`): a silent source exported with a whoosh at 0
  and a ding at 2.1s decodes to RMS 0.015 / 0.000 / 0.111 in the whoosh,
  quiet and ding windows; luminance 0 at t=0.02 (fade in), 12 at the tail,
  44 mid-clip; still 153 frames at 61 fps. The whoosh and riser gains are
  ~4x the others' because a bandpass on noise sheds most of its energy —
  measured at 0.9 the whoosh peaked at 0.10 against the hit's 0.60.
- The five templates each carry `transIn / transOut / textAnim / sfxIn /
  sfxOut`; the **Effects** tab exposes them plus a volume. Pinned in
  `test_dashboard_contract.py`.

### Live trigger-score chart redesigned (2026-09-16, same day)

Owner: "make the graph as a whole look nicer, it looks too generic." The
chart now shows what the number means. `RdScoreChart({data, threshold,
marks})`: the channel's **bar** (learned threshold × the Settings dial,
computed in `StreamsScreen` exactly as `trigger/engine.py` does) is a
dashed amber rule with a "bar N" pill at its left end; the part of the
line **above the bar** is redrawn hot (amber, glow, tinted fill) through a
clipPath; the **live head** is a glowing dot with a 1.8 s pulse ring
(ambient loop, off under reduced motion); a **time axis** ticks every 10
samples (−30s … now) with 25/50/75 labels; and a **"clip" marker** stands
where a clip fired — the App keeps `clipMarks[channel]` (ms timestamps
from `clip_ready`) and the chart maps them to slots by wall-clock seconds,
one sample per second. The line is the brand gradient (#7c6bff →
#c489e4 → #f943ff). The card head gains a state line ("Quiet / Building /
Close to the bar / Over the bar · bar 68"; "Learning this channel" until
a threshold exists). Height 150 → 180. `chart_shot.js` feeds the trace at
one sample per second so the marker lands where it would in production.

**Prod regression, same day ("You broke it"):** the chart card collapsed
to a ~35px sliver with the number clipped. Cause: `.rd-chart-card` got
`overflow:hidden` (to clip the pulse ring), and `.rd-detail` is a flex
COLUMN with a fixed height — a flex item with non-visible overflow loses
its automatic `min-height`, so once the column was over-full the card was
squeezed by `flex-shrink`. The harness had too little content under the
chart to over-fill the column. Fix: `flex-shrink:0` on `.rd-chart-card`.
`chart_shot.js` now measures the card at a 620px-tall window: 269px
fixed, 34px with the bug re-injected. Rule for this column: any card that
sets `overflow` must also set `flex-shrink:0`.

### Live trigger-score chart smoothed (2026-09-16)

Owner: "can we make this graph smoother." `RdScoreChart` now: (1) draws at
the SVG's real pixel width via ResizeObserver — the old 600×150 viewBox
stretched to ~1400px flattened every Catmull-Rom control point and put
visible kinks in the line; (2) plots a fixed 40-slot window, right-aligned
(padded with the first sample while the history fills), smoothed by a
1-2-3-2-1 kernel; (3) eases each plotted value toward its target on
requestAnimationFrame (0.22 per frame), so a new sample glides the line
left instead of snapping; (4) uses a monotone cubic (`rdMonotonePath`,
Fritsch–Carlson) that never overshoots. `rdSmoothPath` stays for anything
else that uses it. Harness: `scratchpad/ed/chart_shot.js` feeds 40
`score_update` events through the mocked socket and screenshots the card.

### VOD Scanner sized up (2026-09-16)

Owner: "make this bigger too so its easier to read and use." `VodScreen`
wraps in `.rd-settings.rd-vod`; the `.rd-vod` rules widen the column to
1100px and raise the card padding to 32px, the title to 24px, card heads
to 17px, the URL input to 16px with 16px padding, the preset select to
48px tall, the Scan button to 16×24 padding, and all copy (how-it-works,
job title 16px, meta/moments/messages 14px, empty state 24/16) up a
step. Score badges are 44px. Spacing stays on the scale (a 44px margin
tripped the token test; it is 48). Checked in the harness
(`scratchpad/ed/vod_shot.js`: empty, a done job with moments, phone).

## Approving a clip made its video MORE likely to be deleted (2026-09-21)

Found while trying to run `scripts/edit_preview.py` on prod, which stopped
with "No approved clips with a file". Measured there:

    clips.json          2,461 records      files on disk   674
    approved              140              WITH a file       0
    pending             2,324              WITH a file     581
    store            12,198 MB of 15,360 MB cap
    age ceiling          30 days
    REAL horizon         21.5 HOURS

**The 30-day setting is fiction.** `files.oldest_mtime()`'s docstring already
warned about this — "what actually decides how long a file survives is the
size cap and how fast clips arrive" — but nobody had put a number on it. At
21 hours, and with a review queue of 2,324 unreviewed clips crowding the same
15 GB, approved clips had no chance: approving does not rewrite the file, so
an approved clip keeps the mtime it was CUT at and ages like everything else,
while `trim_to_cap` sorted by `mtime` alone and took the oldest.

So the strongest signal a user gives — "I want this one" — made their video
more likely to be deleted, and the clip they kept had no Download button by
the time they came back for it. 0 of 140 is not a tail case.

**THE FIX: unreviewed first, approved last.** `trim_to_cap(keep_ids=...)`
sorts on `(stem in keep, mtime)`. Approved files are **not exempt** — if
freeing every evictable pending file still leaves the store over target they
go too, because a cap that cannot be enforced stops the product making clips
at all, which is the wall this trim was written to remove in the first place.
Evicting one logs `clip_file_swept_approved` at WARNING, because it means the
store is so full that protecting it failed.

Two things in that change are load-bearing and easy to undo by accident:

* **`(stem in keep, mtime)`, never `not in`.** False sorts first, so an
  unprotected file has to evaluate False. I wrote it backwards on the first
  attempt and it evicted approved clips FIRST — the exact bug, restored. The
  test caught it on the first run.
* **The age guard is a `continue`, not a `break`.** Entries are no longer
  sorted by age alone, so a too-young file says nothing about what follows
  it; breaking there stopped the trim at the first recent pending clip and
  left the store over cap with plenty it was allowed to free.

`protected_ids()` looks the set up itself (lazy import, empty set on any
failure) so the two CUT-PATH callers — `fetch.py` and `stream_worker.py`,
which is where most eviction happens — get the protection without passing
anything. `main.py`'s sweep passes it explicitly since it already holds the
records. Nine tests in `test_clip_download_offer.py`.

**STILL OPEN, and worth a decision.** The ToS says a saved file "lives under
your account only, for up to 30 days". "Up to" makes that technically true at
21 hours, but a reader takes it to mean days. Either the cap/disk goes up or
that sentence should say what actually happens. And the real fix for the
horizon is upstream: 2,324 unreviewed clips is the queue nobody is clearing,
not a storage problem.

## /compare and /llms.txt stopped claiming what is held back (2026-09-21)

The Clip Editor and the Scheduler are built and behind `UPLOADS_ENABLED`,
which is down. The landing page honoured that (`_released()` → No / Soon /
Yes) and the dashboard hid them — **/compare and /llms.txt did not**. Both
described them in the present tense as things a reader could go and use, and
`/llms-full.txt`'s plan table printed **Yes** for Pro because it read
`PLAN_LIMITS["uploads"]` rather than the release flag.

That is the worst pair of surfaces to be wrong on. A comparison page sells
the feature to somebody who then signs up to get it; `/llms.txt` is read by
models that repeat the claim to people who never visit the site.

Owner: "I dont want it released yet but I want the talks about it" — so
**nothing was deleted**. `compare_content._shipped()` reads the flag,
`_SOON` renders as `"Soon"` in the matrix (compare_html's `_cell` already
prints a string verbatim), and the notes and the "use it alongside them" FAQ
switch between a future-tense and a present-tense version. `/llms.txt`'s
pitch and Pro line do the same, and the `/llms-full.txt` table now uses the
existing `_released()` helper. Every one of them flips back on the deploy
that sets `UPLOADS_ENABLED=true`.

Copy is computed at IMPORT time, like the landing page, so the flag needs a
restart — not a reload — to take effect. `tests/test_compare.py` renders both
states in a subprocess for that reason, and asserts both directions: Soon
while held back, a tick once shipped, and the rows still present either way
so the pitch is not lost with the overclaim.

## Onboarding: two questions, once, after Twitch (2026-09-21)

Owner: "during the onboarding after a user attaches their twitch I want them
to ask what they want to use the site for be it for clipping or promoting
their own channel… I want them to also ask what they want in their clips just
for my own knowledge."

**Only one of the two answers changes anything.** `use_case` (clipper /
streamer) sets the Autopilot `mode`, and `plan.limits_for` then fills a
clipper's post to sixty seconds from up to four clips where a streamer's is
one clip from their own stream. `goals` is a fixed six-word vocabulary that
**nothing in the product branches on** — it exists to be counted, and the
only place it is read is the WHAT THEY SAY THEY ARE HERE FOR section of
`scripts/growth_report.py` (aggregate only, like the rest of that report).

Stored in `prefs` (`use_case`, `goals`, `onboarded_at`), so it rides the
existing `/prefs` plumbing and the `prefs_changed` broadcast. `POST
/onboarding` writes both the prefs and the Autopilot config and broadcasts
**both** events, because it changes two things a tab can see.

**THE GUARDRAIL:** "I still want the highlight clips to come through though
for Twitch for every user." Nothing in the clip path reads any of these
fields, and `tests/test_onboarding.py` asserts that by reading the trigger,
queue, plans and ingestion modules and failing if the strings appear. An
account that never answers keeps working: `limits_for("")` is a clipper, and
the modal can be ignored forever.

**It is NOT the welcome overlay coming back.** That was deleted on purpose —
~250 words and five numbered steps blocking the product behind a document —
and `test_the_welcome_modal_is_gone_entirely` still guards it. The new one
asks rather than explains, and a second test pins its prose at 70 words so it
cannot drift back into the thing that was removed.

**IT CANNOT BE SKIPPED** (owner, 2026-09-21: "make it so that users cannot
skip it"). Every way out is closed and each one is pinned by a test: no close
button, no Escape handler, a backdrop with no click handler, Continue
disabled until a use_case is chosen, **the Skip on the goals step removed**
and Finish disabled until at least one goal is picked, and a **focus trap**,
because the backdrop stops a mouse but a keyboard tabs straight through to
the app behind it. The trap is off in the admin preview — trapping the owner
inside a preview would be a bug.

THE COST, recorded rather than discovered later: somebody who does not want
to answer now picks a goal at random to get through, so the goal counts carry
noise they did not when Skip existed. That was a deliberate trade for
coverage. The SERVER stays permissive — it still accepts an empty `goals`
list — because a server that required one would lock out any stale tab that
posted without it, and the requirement is a UX one, not a security one.

**IT TELLS THE USER WHAT THE ANSWER DID** (owner: "make a notification that
these answers will help the bot with providing accurate expectations"). Two
touches, both on `use_case`: the expectation appears on the card the moment
a card is picked ("Posts will run a full 60 seconds"), and finishing raises a
toast saying what the bot will now do. The questions are compulsory, so
somebody made to answer two of them should see the product change rather
than only the modal disappear.

**Both messages are about `use_case` ONLY, and that is deliberate.**
`use_case` really does steer the edit — `limits_for` reads the Autopilot mode
and a clipper's post is stitched to sixty seconds where a streamer's is one
clip. **`goals` steer nothing.** The easy way to make a compulsory question
feel worth answering is to imply it tunes something it does not touch, so
`test_no_copy_claims_the_goals_change_what_the_bot_does` fails if the goals
step's prose ever says "the bot", and a second test fails if the promised
sixty seconds stops being what the builder produces. If goals are ever wired
into the builder, delete that test rather than working around it.

**Tracked in the admin portal**: an Onboarding tab (`GET /admin/onboarding`,
`_require_admin`) with the clipper/streamer split, the goal counts, and a row
per account showing what they answered and the Autopilot mode it produced.

**ASKED AND ANSWERED ARE SEPARATE NUMBERS, deliberately.** `asked` counts
accounts that have connected Twitch — nobody else has ever seen the modal —
and completion is measured against that. A rate over every account would
mostly be reporting how many people connected Twitch, which is a different
problem with a different fix. Goal counts sum to more than `answered`
because it is multi-select; the panel says so on screen.

**`GET /onboarding` is the admin preview** (owner: "so I can test it out and
see how it looks… go through it and tinker"). The real modal appears exactly
once per account, which makes it the kind of screen nobody can look at twice
without editing the database. The route is `_require_admin` and serves the
SAME dashboard page — the app notices the path and opens the modal whatever
the account has already answered. It is the real component, not a copy; a
mock-up would drift from the real screen within a week.

**Nothing is saved from the preview.** `save()` short-circuits before the
fetch, Finish shows the JSON it would have posted plus what that use_case
means for the edit, and Start over goes round again — so the flow can be
walked repeatedly without moving the admin's own Autopilot mode each lap.
Verified in the harness: zero POSTs across a full walk. The POST on the same
path is the real save and is untouched.

**Checked in the browser, not just in tests**
(`scratchpad/ed/onb_shot.js`): both steps, a selection, and phone width. The
first render found a real bug — a 1px border swap and a 12% tint made the
chosen card nearly indistinguishable from the other one, on the single most
important choice in the flow. It now takes a ring and an accent title.

## The auto-edit is a PLAN, and the model is one of two builders (2026-09-19/21)

Owner (2026-09-19): "I really just want to build out the auto editing part…
we might have to add an llm to be the brains of the operation", and the brief
was specific — 60 seconds, sound effects and transitions throughout, framing
that moves, good enough that "you can call it your content now and monetize
off of the crp on TikTok". Then (2026-09-21): "I want to get the LLM added to
the site to help with the auto pilot workflow."

**The shape, and why it is two pieces.** `render.py` took a template name and
did one fixed thing to one clip — a static crop, a title, fades. That is not
an edit. It is now split:

    a BUILDER decides what the video should be   ->  EditPlan
    the RENDERER turns that into one ffmpeg run

- `src/autopilot/plan.py` — the `EditPlan` contract (`Segment`, `Sfx`,
  transition, title, captions, `source`), `valid()`, and the **deterministic
  builder**. Highlights first, then virality; keeps the TAIL of a clip
  because the presets put more pre-roll than post-roll, so the moment sits
  55–65% in.
- `src/autopilot/graph.py` — the whole ffmpeg command. Knows nothing about
  where a plan came from.
- `src/autopilot/sfx.py` — the five effects the browser editor synthesizes,
  generated once into WAVs and mixed in. The server reproduced none of them
  before, so every automatic edit went out silent.
- `src/autopilot/llm_plan.py` — the **model builder** (added 2026-09-21).

**The arithmetic that is not a preference.** `xfade` OVERLAPS, so joins
SUBTRACT: `total = sum(lengths) - joins × trans_dur`. Three 22s segments at
0.5s is 65s, not 66. Everything goes through `plan_duration()` so the builder
and the renderer cannot disagree, `_offsets()` computes each join once for
video, audio and sound alike, and the system prompt states the rule outright
("two 30s segments make 59.5s") because a model told to "add up to 60"
returns a plan half a second short every time.

**What the model can actually see**, which is the design constraint: it
cannot watch the video. It gets the channel, stream title, game, duration,
whether the moment was flagged as a highlight, the virality score, and — when
`CAPTIONS_ENABLED=true` — the Whisper transcript with timestamps. The
transcript is the only thing on that list that says what HAPPENS, so the trim
is markedly better with captions on and a positional guess without them.

**What it is not allowed to decide.** It never sees or returns a file path —
it returns a clip id and `llm_plan` resolves the path from `sources`. A model
that could name a path could name `/etc/passwd` and ffmpeg would read it.
Every number comes back clamped to the real duration of the real file:
out-points past the end are pulled back, inside-out windows are opened,
over-long cuts are trimmed to the 60s target, invented zooms/transitions/sfx
fall back to real ones, cues outside the video are dropped, gain is capped at
0.9 so an effect cannot bury the speech, and an answer with no cues at all
gets the formula's.

**Every failure lands on the formula.** No key, no package, a timeout, an API
error, a refusal, unreadable JSON, or a plan that fails `valid()` → the
deterministic plan, with a reason in `meta["reason"]`. A post is never missed
because a model was busy. That is asserted once per failure mode in
`tests/test_llm_plan.py` (36 tests, none of which call the API).

**Call shape** (`claude-opus-5`): adaptive thinking — `budget_tokens` is a
400 on this model — structured output via `output_config.format` with a
json_schema whose enums are generated from `plan.py`'s own tuples, so the
schema cannot offer a transition the renderer does not have. No assistant
prefill. `max_tokens=8000`, effort `medium`, 90s timeout.

**Privacy.** This sends clip metadata and transcripts to a third party, so
the Privacy Policy Section 3 now names **Anthropic** alongside Twitch and
Stripe, and says what is sent (details + transcript) and what is not (the
video, the email, the account). That line went in with the feature, not
after it. The brief carries no path and no account identifier — asserted.

**TWO PROVIDERS, one switch** (`LLM_PROVIDER` in `.env`, added 2026-09-21
when the owner asked for Ollama — "I want to use that llm since it is free
and good"). `src/autopilot/builder.py` dispatches; nothing downstream knows
which ran:

    LLM_PROVIDER=none        the formula. The default, and always safe.
    LLM_PROVIDER=ollama      a model you host. Free per clip; you own the box.
    LLM_PROVIDER=anthropic   Claude. Costs per clip; nothing to host.

`llm_common.py` holds everything provider-neutral — the brief, the schema,
the clamps, the fallback — so a provider is just an HTTP call returning a
dict, and there is one place that remembers an out-point must be clamped to
the real file. `builder.status()` reports what is configured without ever
printing a key.

    Anthropic:  venv/bin/pip install anthropic   # deploys do NOT run pip install
                ANTHROPIC_API_KEY=sk-…  LLM_PROVIDER=anthropic
    Ollama:     OLLAMA_BASE_URL=http://<the-machine>:11434
                OLLAMA_MODEL=llama3.1:8b  LLM_PROVIDER=ollama

Ollama needs no key and NO new package — it goes over httpx, which is
already installed. `configured()` on the Anthropic side also checks the
package imports, because a box can easily have the key and not the package.

**OLLAMA MUST NOT RUN ON THE DROPLET, and the code says so rather than
trusting anyone to remember.** Prod is 2 vCPU / 3.8 GiB / **no swap**, 3.0
GiB available at idle and less once channels go live. A 3B model at 4-bit is
~2 GB of weights before its KV cache; with no swap an over-allocation is not
a slowdown, it is the OOM killer taking the biggest process — the server
running the whole product. The LIVE ceiling is derived from the core count
too, so inference on those cores makes `cores x 6 = 12` a lie.
`ollama_plan.warn_if_local()` fires whenever `OLLAMA_BASE_URL` resolves to
localhost, `builder.status()` carries that warning, and:

    venv/bin/python scripts/ollama_check.py          # add --ask to time a real call

reads `/proc/meminfo` on whatever box it runs on, asks Ollama what models it
has, and does the subtraction out loud — including the case that "fits right
now" at idle and dies when a stream goes live. Run it ON PROD; run it in the
dev container and it truthfully reports the dev container's 15.7 GiB, which
is not the number that matters.

Two Ollama gotchas that cost an afternoon if you meet them cold: it binds to
127.0.0.1 by default, so a desktop serving the droplet needs
`OLLAMA_HOST=0.0.0.0 ollama serve`; and it has no auth of its own, so it
belongs behind a tunnel or a firewall rule, never open to the internet.

**WHAT THE MODEL DECIDES** (owner, 2026-09-21: "pick out the right templates
for each video, provide auto captions, transitions, sound effects, it also
needs a thumbnail and a caption for the video"):

| the ask | where it lives |
|---|---|
| the face cam | `Segment.layout` + `Segment.facecam` |
| clipper = just over a minute (62s), streamer = whatever | `plan.limits_for(mode)`, `plan.TARGET_S` |
| templates | `Segment.framing` — `fill` or `blur`, per shot |
| auto captions | `EditPlan.captions`, written from the transcript |
| transitions | `EditPlan.transition`, one xfade name |
| sound effects | `EditPlan.sfx`, cues on the finished timeline |
| thumbnail | `thumb_at` / `thumb_text`, a frame of the finished video |
| caption for the post | `meta["copy"]` — caption + hashtags, not burnt in |

`render.py` had four templates; only two were ever different framings.
`punch` is now the per-segment zoom and `hook` only changed how the title was
drawn, so the real choice left is **fill** (crop to fill, biggest picture,
the sides are gone) vs **blur** (whole frame over a blurred blow-up, nothing
lost, picture smaller). Blur is the right answer when what matters is at the
edge of a 16:9 shot — a killfeed, a scoreboard, a second player.

**BLUR IS NOW THE FORMULA'S DEFAULT ON EVERY SEGMENT (2026-09-22).** Owner,
having watched the first real render with `fill`: "I only see half of the
clip… I would rather just have it the entire clip with the blurr on the top
and the bottom." `plan.build()` now hardcodes `framing="blur"`; `fill` is
still a real, tested value a model (or `--fill` on the preview script) can
choose, it just is not what the deterministic builder picks any more. This
is a product decision made having watched a real render, not a bug — do not
"fix" it back to fill without the same conversation.

**FORMULA-PATH CAPTIONS AND A FOURTH SOUND (2026-09-22).** Two more gaps
closed, same day as the blur decision, owner: "can we add captions to this
as well and add other sounds":
- `llm_common.captions_for_plan(plan, transcripts)` is the deterministic
  counterpart to what the model path already did — same timeline conversion
  (`_place_captions`, factored out of what was `_captions_onto_timeline`),
  fed Whisper's own cues instead of a model's. `scripts/edit_preview.py`
  grows `--captions` (opt-in: an uncached clip gets transcribed on the spot,
  which briefly uses the box's one CPU core, so it is not automatic).
- ~~`plan._sfx_for()` now adds a `ding` a beat before the last frame~~ —
  gone the next day with the rest of the sound design; see "ONE MOVE, ONE
  SOUND" below.
- **This is the first time captions actually rendered on real prod content**,
  because `CAPTIONS_ENABLED` had been unset since 2026-08-02. Turning it on
  is what surfaced the drawtext escaping bugs — read "drawtext escaping:
  ffmpeg parses a filtergraph TWICE" near the bottom before touching `_esc()`.

**~~JUST OVER A MINUTE, NOT 60~~ — SUPERSEDED the same day by "ONE CLIP,
AND THE HOOK" at the bottom of this file. The builder no longer stitches, so
nothing below about reaching 62s applies to it.** (2026-09-23) TikTok's Creator Rewards pays
only for videos LONGER than one minute, and the formula made exactly 60.00s
— every one of them a second short of being paid. `TARGET_S` is now 62
(owner: fix it "but do not make clips too long either"), and the builder no
longer stops at 59.5s when two whole clips fall 2.5s short of the target:
if the video would be under `SAFELY_OVER_S` (61 — how TikTok rounds 60.4s
is not something to learn on a user's account) and another clip exists, one
more minimum-length shot goes on, landing at 61.5–66.5s. When the footage
simply cannot reach a minute (two 30s clips; a single short clip; a
streamer's one moment), the builder leaves it short rather than stretching
anything. Onboarding copy says "just over a minute" and never mentions
Creator Rewards: length is necessary for it, not sufficient — originality is
judged per video, and 5+ ineligible videos in 30 days can cost the account.

**ONE MOVE, ONE SOUND (2026-09-23) — the owner's decision, having heard
the alternatives.** A version with a different transition on every cut
(flash, slide-up, circle…), a sound matched to each, and punch-in zooms with
a pop every six seconds was built and pushed (2ae5f25) and rejected: "all of
the continuous transitions and sounds are not going to work." It was
reverted. What the owner asked for instead, and what the formula now does:

    the open    the video slides into frame from the right   + whoosh
    each cut    the clip slides out left as the next slides in + whoosh
    the close   the video slides out to the left              + whoosh

and NO other sound — no riser, hits, pops or ding. `EditPlan.slide_in` /
`slide_out` switch the open and close; the renderer does each as an xfade
`slideleft` (a push) against half a second of black, applied after the
captions so the words ride with the picture, and neither changes the length.
Every shot is now forced to 30fps, because xfade refuses mismatched frame
rates and captures are often 60 — that also fixes a latent failure joining a
30fps clip to a 60fps one. The model builder gets the same open and close
(`coerce` sets both flags) and its prompt now says not to add a riser or a
ding, so switching a model on does not bring back what was turned down. **Do
not reintroduce rotating transitions, punch-ins or accent sounds without the
owner.**

**`scripts/edit_preview.py` now has real flags**, all opt-in and composable:
`--no-motion` (skip zoompan, the OOM suspect), `--fill` (crop instead of the
formula's blur, for comparison), `--stack --cam OFFX,OFFY,ZOOM` (facecam
layout without a stored position), `--captions` (transcribe/burn in),
`--llm` (the model builder instead of the formula), `--any-status`, `--user
<prefix>`, `--dry-run` (prints the plan and the ffmpeg command, runs
neither — paste this back if a render fails rather than guessing at the
graph blind).

**THE CAMERA (2026-09-21).** Owner: "Putting the face cam in the right spot"
— named as the most important part, and the thing that separates an edited
clip from a cropped one. A 16:9 source has the camera in a corner, and a
9:16 centre crop throws it away entirely.

`Segment.layout` is `none`, `stack` (camera across the top, gameplay under
it — what the browser editor calls "Cam + game") or `corner` (gameplay full
frame, camera blown up over it). `Segment.facecam` is WHERE the camera is,
as `Facecam(off_x, off_y, zoom)` — **not a box, and deliberately the same
three numbers `aurora_html.py` already uses**, so a position a user drags in
the editor can be stored once per channel and replayed by the server with
no conversion to get wrong. `SPLIT_TOP` is 0.4 in both, imported from
plan.py so it cannot drift.

The crop is written in `iw`/`ih` expressions rather than pixels, so the
graph never probes a file and a 720p clip renders the same as a 1080p one.
The browser's `if (rh > vh)` clamp collapses into a `min()` — same branch,
without a branch.

**THE RULE THAT PROTECTS A STRANGER'S FACE:** `valid()` refuses any camera
layout on a segment with no `facecam`, and `coerce()` drops the layout (not
the plan) when the model asks for one on a channel that has no recorded
position. Without that, the crop lands wherever the default offset points —
a patch of gameplay — and the finished video presents it to viewers as the
streamer's face, on every clip from that channel, with no error anywhere.
The model is told only `has_camera: true/false` per candidate; the position
itself is never sent, because it is a fact about the channel rather than a
judgement.

**STILL TO DO for the camera: storage and a UI.** `build()` and `coerce()`
take `facecams={channel: Facecam}` and the caller owns it — there is no
per-channel store yet, so today every channel is `has_camera: false` and
every layout is `none`. The editor already has the drag-to-place control;
what is missing is saving that position against the channel and passing the
map in. That is the next piece of work on this feature.

**CLIPPER vs STREAMER** is one question — do you stitch? `plan.limits_for()`
gives a clipper 60s from up to four clips and a streamer one clip at
whatever length it is (still capped at 60). The mode is on the Autopilot
config (`mode`, default `clipper`) and is carried through every fallback,
because a streamer whose model call timed out must not get three of
somebody's clips welded together.

**CAPTION TIMING IS THE TRAP, and it is why `plan.segment_starts` exists.**
The renderer shows a caption with `enable=between(t,…)`, where `t` is the
FINISHED video's clock. The transcript the model reads is in the source
clip's clock. Those differ by one transition per join, because xfade
overlaps — so a cue left unconverted is right on the first shot and one more
transition wrong on every shot after it: words over the wrong moment, no
error anywhere, and worse the further into the video you watch. The model
therefore returns captions and the thumbnail in SOURCE time against a
`clip_id`, exactly as it does segments, and `llm_common._captions_onto_timeline`
converts them through `plan.timeline_time`. `graph._offsets` is now
`segment_starts()[1:]` rather than its own copy of the arithmetic — one
implementation, used by the joins, the captions and the cover alike.

A caption whose line was trimmed out is dropped; one that merely runs past
the cut is clamped (the line IS on screen — dropping it whole loses a caption
the viewer needed); and a clip used as two segments matches on the WINDOW as
well as the id, or every cue would land on whichever copy came first.

The cover frame is grabbed from the RENDER'S OWN OUTPUT, not from a source
clip, so it shows the framing, the zoom and the burnt-in title the viewer
will actually see. A plan that names no moment gets one a little way in —
frame zero is mid-fade-from-black, and a black rectangle is worse than no
cover.

**A small model fails differently.** Ollama constrains the decoder with the
schema, so the SHAPE comes back right — but semantic constraints (segment
length, the join arithmetic, not inventing events) are followed far worse
than by a large model. Every violation is clamped, not rejected, and every
clamp is appended to `meta["notes"]`. Long notes on every clip is the signal
that the model is not good enough for this job; that is the number to watch,
not the vibe of one output.

**STILL NOT WIRED INTO AUTOPILOT, deliberately — still true as of 2026-09-22,
after blur/captions/sfx all landed above.** `runner.py` still calls the old
`render.py` for every real post. Nothing a real user's Autopilot renders
today uses `plan.py`/`graph.py` at all — blur framing, the stacked facecam
layout, the sound palette and formula captions are all proven out in
`scripts/edit_preview.py` and NONE of it is live. **This is the single
easiest thing to get wrong about this codebase right now**: reading the
sections above and assuming a real post already looks like the preview is
exactly backwards. The blocker is evidence, not code: ffmpeg is not
installed in the dev container, so `graph.py` is written blind and asserted
as a string. Run this on PROD first and paste the output back:

    cd /opt/highlightz && venv/bin/python scripts/edit_preview.py --any-status --no-motion --captions --user <prefix>

It builds a plan from real clips (approved-only unless `--any-status`),
transcribes/generates the sound effects, runs the real command and reports
the duration, size and streams — touching nothing a user can see and
posting nothing. `--dry-run` prints the plan and the ffmpeg command instead
of running either, which is what to paste back if a render fails rather
than guessing at the graph blind. Only after a clean render does the wiring
into `runner.py` follow, and the owner's choice was to **keep human
approval** before anything posts.

## Settings tab does things (2026-09-16)

Owner: "This settings tab basically does nothing." It was a read-only grid
of preset descriptions. Now (`SettingsScreen`, fed `streams, profiles, me,
activePlatform` from the App so it follows the socket and `refetchAll`):

- **Your channels** (active platform): one row per monitored channel with a
  **preset** select and a **sensitivity dial** (−3…+3). `PATCH
  /streams/{channel}` `{preset?, sensitivity?}`: sensitivity is written to
  the channel's profile (`StreamerProfile.sensitivity`, new field, default
  0, older files load as 0) and broadcast as `profile_updated`; a preset
  change rewrites the stream record + `profile.preset`, broadcasts
  `stream_updated`, and restarts the worker (`_publish_remove_stream` then
  `_publish_new_stream`) so the new rules apply now. **Trigger code:**
  `trigger/engine.py` reads the dial at fire time and multiplies the
  threshold by `1 − 0.08·s` (+3 → 76%, −3 → 124%); at 0 the multiplier is
  skipped, so a healthy stream is untouched (`test_settings_tab.py`). The
  learned `trigger_threshold` itself is never modified by the dial. This is
  the "sensitivity dial" the landing FAQ has promised since July.
- **Defaults** (`users.prefs_for / set_prefs / normalize_prefs`,
  `PREF_DEFAULTS`, `GET/PUT /prefs`, `prefs` on `/me`, `prefs_changed`
  broadcast): `default_preset` (the add-channel box starts on it until the
  user picks one), `auto_editor` (the approval → editor copy; default on;
  `library_copy_if_approved` returns early when off), `reduce_motion`
  (skips the platform sweep and the wake animation via `prefsRef` /
  `reduceMotion` prop), `notify_clips`.
- **Notifications:** `notify_clips` + `Notification.permission` — the
  `clip_ready` socket handler posts a desktop notification only when the
  tab is hidden; clicking it focuses the tab on Clip Review. The Settings
  toggle asks for permission on click and reports blocked/unsupported.
- The preset descriptions stay as a collapsed reference card.
  Subtitle: "Tune each channel, set your defaults, turn on notifications".

### In-app Tutorial sized up (2026-09-16)

Owner: "make the tutorial bigger on this page in the dashboard." CSS only,
in the `.rd-tut` / `.tut-*` block: the grid is 1320px wide (was 1060) with
a 208px contents rail and 48px gutter; title 30px (24), section heads 24px
(16), lead/body/steps/tips/table/FAQ 16px (14), notes/captions 14px (12),
TOC links 14px with more padding; the screenshots are `width:100%` so they
grow with the column (~1030px at 1440 wide, was ~840). Every size is on
the type scale, so `test_design_tokens` passes untouched. Checked in the
harness (`scratchpad/ed/tut_shot.js`, which needs a signed session cookie
to fetch `/tutorial/content`).

## Idle PAUSES channels, it does not delete them (2026-09-18)

**The most expensive bug this codebase has had.** `_streams` is both the
worker registry and the user's saved channel list. The idle reaper freed
the core by calling `_stop_user_streams_now`, which pops records out of
it, so stopping a worker also threw away the configuration. Anyone who
closed the tab for 8 hours came back to an empty Live Streams tab and had
to add every channel again, while the FAQ promised "close the tab, shut
the laptop". `scripts/growth_report.py` on prod, 2026-09-18: **60
accounts, 2 channels registered between them**, while 22 accounts had
produced clips from 45 channels historically and 712 clips sat unreviewed.
Retention, not acquisition, was the business problem, and this was it.

Now:
- `_pause_user_streams(uid)` sets `status="paused"` + `paused_at`, calls
  `release_live_slot`, stops the worker via `_publish_remove_stream`, and
  broadcasts `stream_updated` per channel. The record stays. Returns the
  count; already-paused users pause nothing and get no second toast.
- `_resume_user_streams(uid)` flips paused back to `starting` and respawns
  with the stored platform and preset. It does **not** take a live slot:
  `stream_worker` still asks `acquire_live_slot` at go-live, so a wave of
  returning users queues instead of overrunning the box.
- `_paused_users: set[str]` makes the per-request check a set lookup, and
  is rebuilt from `_streams` at import so a restart cannot strand anyone.
- `AuthMiddleware` resumes on the next authenticated request from that
  user. `discard()` before `create_task` is the lock: only the request
  that removes the uid starts the resume, so a page load firing a dozen
  requests cannot start a dozen resumes.
- `_stop_user_streams_now` is unchanged and still DELETES. It is for
  access ending: trial expiry, admin revoke, account deletion. Idle is not
  that. Do not merge the two again.
- Copy: the toast says the channels restart by themselves; both status
  labels read "paused · resumes when you return".

Pinned by `tests/test_idle_pause.py` (10 tests), including that the reaper
never mentions `_stop_user_streams_now` and that access loss still does.

## Calibration is visible, and the card stopped lying about it (2026-09-19)

Owner: "When the clip bot first starts watching a stream it has to calibrate
the averages first I want an animation for that so the user know it is
happening."

**What calibration actually is:** `TriggerEngine` suppresses *every* trigger
while `not profile.is_calibrated`, i.e. until `velocity_samples >=
calibration_target` (60). `_profile_update_loop` ticks every 3s during
calibration (`PROFILE_UPDATE_INTERVAL_FAST`) and 30s after, so it is about
**three minutes**, on a timer, regardless of how busy chat is.

**The bug found on the way.** The card already had a "learning" row — and it
printed `Calibrated · N samples` at **ten** samples. That is not the engine's
gate. For the first fifty samples the card told the user the channel was
ready while the trigger was holding back every clip, which is the worst
possible version of this screen: it makes a working system look broken.

The card now reads `is_calibrated`, `calibration_pct` and
`calibration_target` straight off the profile — the same fields the gate
uses, so the two cannot disagree. No profile yet counts as calibrating.

- A `calibrating` chip in the status row, beside `live`.
- **A banner directly under the header, above the trigger score** (owner:
  "make this go to the top I need users to see this"). It started as a
  footnote under the stats grid, which is the wrong place: while a channel
  calibrates the score is pinned at 0 and the card is a wall of figures that
  have not settled, and this is the one thing on it that explains the other
  twelve. The finished state stays a quiet line at the bottom — "Calibrated"
  is not news.
- A pulsing dot, `Calibrating · 38% 23/60`, and a progress bar.
- A sweep travelling across the bar. The fill only steps once every three
  seconds, which reads as frozen; the sweep is what says "working" between
  steps.
- A line saying **why**: nothing is clipped until it knows, so the first
  few minutes are quiet on purpose. That is the actual question a user has.
- Both animations are `transform`/`opacity` only —
  `test_nothing_transitions_a_layout_property` caught a `transition:width`
  on the fill and was right to. Under `prefers-reduced-motion` the two loops
  stop but the bar still fills.

No new data plumbing: `profile_updated` already carries the whole profile
and already fires every 3s during calibration, so the bar moves live.

**Kick works the same**, and was checked rather than assumed:
`_profile_update_loop` is started in `_run_session` for every worker with no
platform branch in it. The *styling* was not — the chip's border was a
hardcoded Twitch purple, which on `.kick-theme` (where `--acc` becomes
green) left green text in a purple outline. Every colour in this state now
comes from a token, and a test fails on a literal.

Pinned by four tests in `test_publish_posting.py`, including one that fails
if the card ever invents its own gate again.

## Meta's two required callbacks (2026-09-19)

Prerequisite for the Instagram app, found before the console work rather
than halfway through it: **"Instagram API with Instagram Login" will not let
an app be configured without a Deauthorize callback and a Data Deletion
Request URL**, and neither existed.

    POST /instagram/deauthorize             they removed the app
    POST /instagram/data-deletion           they asked for their data gone
    GET  /instagram/data-deletion/status    the receipt Meta shows them

- **The signature is the whole security model.** Each arrives as a
  `signed_request`: `<base64url sig>.<base64url json>`, the sig being
  HMAC-SHA256 of the *encoded* payload under the app secret. Without that
  check, an open endpoint that disconnects an account by its Instagram id
  would let anyone disconnect any connected account — Instagram ids are
  public. An unverifiable request touches nothing and returns 400.
- **Not under `/publish`.** `test_public_exposure` asserts nothing in
  `_OPEN_PATHS` may start with `/publish`, `/clips`, `/me`, `/admin`… — those
  prefixes are a signed-in user's own data, and an allowlisted path on one
  is a hole the handler's own auth check would hide. The guard caught this
  and it was right; the routes moved rather than the boundary.
- **They are in `_OPEN_PATHS`.** Meta calls with no session, and a redirect
  to `/login` reads to a machine as an endpoint that does not work — the same
  lesson as TikTok's domain-verification file.
- `connections.find_by_account(platform, account_id)` is new: every other
  lookup starts from our own user id, and these callbacks know only
  Instagram's.
- Deleting is synchronous, so the status page has no progress to report. The
  confirmation code is derived from the Instagram id, so asking twice gives
  the same answer.

**A bug worth remembering:** a bare `except Exception` in the verifier hid a
missing `import base64` — every signature came back invalid, indistinguishable
from a wrong app secret, and it would have been a long hunt against a live
Meta app. It now catches `(ValueError, TypeError)` only, which covers every
malformed input while letting a coding error through as a loud 500.

Pinned by `tests/test_instagram_callbacks.py` (19 tests).

**Still owner-side for Instagram:** register the Meta app, set the four URLs
(redirect, deauthorize, data deletion, and the site), request
`instagram_business_basic` + `instagram_business_content_publish`, and put
`INSTAGRAM_APP_ID` / `INSTAGRAM_APP_SECRET` in `.env`. The connecting
account must be a **Professional** (Business or Creator) account — the
provider refuses a personal one with that sentence.

## Any clip can be posted, editor or not (2026-09-19)

Owner: "In the scheduler I need the user to be able to upload any clip
regardless of it has been through the editor."

`POST /publish/schedule` took an `upload_id` and nothing else, and the only
thing that turned clips into uploads was the editor's Edit button. That made
**the editor a toll gate on posting**: a clip you were already happy with
had to be opened and exported unchanged before it could be scheduled, for no
reason except where the code lived.

- The Edit endpoint's body — fetch the video if the clip has none, reuse an
  existing copy rather than spending the upload quota twice, apply the disk
  caps — moved into **`_clip_into_library(clip_id, uid)`**. `send_clip_to_editor`
  is now a one-liner over it.
- `POST /publish/schedule` accepts **`clip_id`** as an alternative to
  `upload_id` and calls the same helper, so the two doors cannot drift on
  the quota, the Twitch fetch, or the idempotency.
- **Add a clip** in the Scheduler opens `AddClipPicker`. Eligible = the clip
  has a file (`file_state === 'ready'`) **or** we can still fetch it
  (`fetchable`); an `expired` clip with no fetch is not offered, because it
  cannot come back. A clip already in the queue is excluded, or adding it
  would copy the same bytes twice and leave two indistinguishable cards.
- The button sits **above** `InboxTray`, which returns null when empty — an
  empty queue is exactly when somebody needs it.
- The picker is **not** filtered by the Twitch/Kick switch, unlike Clip
  Review: the queue below it already shows both platforms, so hiding half
  the clips in a picker above it would be the odd one out.

Verified in the Playwright harness with four fixture clips: 3 offered
(two `ready`, one `fetchable`), the `expired` one correctly absent, and the
Kick clip listed beside the Twitch ones.

Pinned by `tests/test_clip_auto_library.py` (17 tests) — the eligibility
rule, the already-queued exclusion, the button's position, and that every
route from a clip to an upload still ends at `_copy_clip_into_library`.

## Clear and cull stay on one side of the switch (2026-09-19)

Owner: "I need the clip clear to only clear clips on that specific platform
(Kick or Twitch)."

It was a real mismatch, not a preference. Clip Review only ever shows the
active platform — `platformClips` filters the queue before the screen sees
it — and the Clear queue button counts **that filtered set** for its own
label. The endpoint did not: it removed every pending clip on the account.
So a button reading "Clear 12 clips" deleted those twelve *and* a Kick queue
the user could not see from the screen they pressed it on. An undo entry
existed, which is not the point: a destructive action whose count disagrees
with what it destroys should not need one.

- `POST /clips/clear-pending?platform=twitch|kick`, and `platform` on
  `BulkCullBody`. **Absent means every platform**, which is what account
  deletion and any non-UI caller want; the dashboard always sends it.
- `_clip_platform(clip)` reads a missing `platform` key as **twitch**. Clips
  written before Kick existed have no such key, and everywhere else in the
  file defaults the same way — reading it as `""` would make those clips
  invisible to a Twitch clear and immortal in the queue.
- `_clip_platform_filter` **refuses** an unknown platform with a 400. A typo
  quietly matching nothing is indistinguishable from an empty queue, and the
  user would just press it again.
- `activePlatform` is threaded into `ReviewScreen` → `ClearQueueButton` and
  `CullPanel`.

**Cull was fixed alongside it, deliberately.** Same screen, same defect,
same one-line shape. Shipping the clear fix and leaving its twin would have
left a button on the same row that still crosses the switch.

Pinned by `tests/test_clear_by_platform.py` (12 tests), including the
missing-`platform` legacy clip, that approved clips and other users' clips
are still untouchable, and that crowd suggestions still survive a cull.

## Every download is logged, and only downloads (2026-09-19)

Owner: "make it so that we can see every clip that is downloaded."

`src/stats/downloads.py` is an append-only JSONL, one line per download —
deliberately an event log, not a tally like `clip_refusals` next door. "Show
me every clip that was downloaded" is not answered by a count of 400.

**The distinction that had to be right.** `GET /clips/{id}/file` serves the
same file two ways: inline for the player behind every clip card, and as an
attachment for the Download button. Only `?download=1` is logged. Logging
both would put a row in the panel every time anybody pressed play and bury
the thing being asked for. The editor's library copy never touches this
endpoint at all — that is a server-side copy and no file leaves the box.

**The privacy line does not move.** The log records THAT a download
happened: account, channel, clip title, size, time. No IP, no user agent, no
path, no token. `_require_admin` guards the view and the file endpoint still
checks ownership, so an admin gains nothing they could use to open somebody
else's video — the Privacy Policy's promise stands. Account deletion calls
`delete_all_for_user`, because an erasure that left a per-account trail of
what somebody took and when would not be one.

Bounded at `_MAX_LINES` (50k, ~6 MB), pruned newest-first on read. A log
nobody trims is a disk-full incident with a date on it.

**Admin → Downloads tab.** Newest first, with a filter, and a summary that
separates events from DISTINCT clips: the same clip pulled three times is
one clip somebody wanted, and conflating them reads a single user
re-downloading as demand.

**No broadcast, on purpose.** The admin console is its own page with no
WebSocket, so an event would have no handler anywhere — the same as not
sending it, except it looks like realtime wiring to the next reader. The
panel re-reads on every tab open and on window focus instead.

Pinned by `tests/test_download_log.py` (16 tests), including that the inline
player is not logged, that telemetry can never fail the download, that
pruning keeps the newest, and that no dead event is emitted. The admin page
is plain JS in a Python string with no bundler, so it was syntax-checked
with `node --check` the way `aurora_html` is checked with Babel.

## Editor and Scheduler held back, and the page says so (2026-09-19)

Owner: "close off the editor and schedule for now and say coming soon on the
landing page."

**Closing them is `.env`, not code.** `UPLOADS_ENABLED=false` +
`systemctl restart highlightz`. `_require_upload_access` then answers 503
for everyone but admins, and both tabs disappear from the dashboard
(`uploadsOn` in `aurora_html.py`). That switch already existed.

**The landing page was the work**, and every piece of it reads the same
flag, so flipping `UPLOADS_ENABLED` back restores the marketing in one
restart:

- `_released(key, limits)` gives plan rows three states instead of two: No
  (plan excludes it), **Soon** (plan includes it, flag down), Yes. Free
  stays No either way — the flag says *when*, the plan says *who*.
- `_editor_section()` tags both blocks "Coming soon", switches the
  sub-heads to what they *will* do, and changes the button from "Open the
  editor" to "Start free" with "Clipping works today on every plan".
- The FAQ answer opens by separating the three: VOD Scanner live today,
  editor and Scheduler in testing.
- **The head**, which mattered most: `og:description`,
  `twitter:description`, `<meta name=description>` and the WebSite JSON-LD
  all said "auto-posting built in". A share card is the first thing most
  people read and often the only thing, so those are rewritten at import
  (with a `landing_soon_copy_missed` warning if the phrase ever moves).

The feature cards stay. Held back is not deleted — the cards are what make
somebody want it; only the claim that they can have it *today* had to go.

Pinned by `tests/test_coming_soon.py` (9 tests), which builds the page with
the flag **both** ways: a page that stays coy after launch is the same bug
pointing the other direction.

**Still describing both as live:** `compare_content.py`, `llms.txt` /
`llms-full.txt`, and `plans.py`'s docstring. Out of scope for "the landing
page" and not wired to the flag yet — sweep them if the hold lasts.

## The clip's tail is not the API's tail (2026-09-19)

Owner: "why is twitch still being clipped for only 30 seconds and why is
kick only 20-30 seconds". Two different questions, and only the second is
ours.

**Twitch's 30s is Twitch's.** A Twitch clip comes from Create Clip
(`POST /helix/clips`), which takes a broadcaster and no length. Twitch
decides, returns `duration`, and that is what clips.twitch.tv plays. There
is no knob. Production, 730 clips: min 4.9s, median 30.0s, max 60.0s.

**Kick's short clips were our bug.** `post_roll` meant two unrelated things:

- how long to WAIT before calling Create Clip. It must stay small
  (`TAIL_SECS`, 4s) because Twitch captures the window ENDING at the call;
  waiting longer pushes the moment off the front of what Twitch keeps.
- how much of the AFTERMATH our own cut keeps. The presets ask 22-32s.

`engine.py` passed `TAIL_SECS` as both, so every captured clip — Kick, and
the downloadable file behind a Twitch clip — ended four seconds after the
moment. Production, 104 Kick clips: median 24s, min 14.0s, max 70.0s. The
arithmetic matches on the nose: `variety` 10+4 = 14, `small`/`irl` 20+4 =
24, the manual force-clip path 60+10 = 70.

`clip_post_roll` now carries the cut's tail on `TriggerEvent` and `ClipJob`,
while `post_roll` keeps timing the Twitch call. **0 means "fall back to
post_roll"**, which is what the manual force-clip path in `main.py` still
does. Clips go from pre+4 to the preset's full 35-66s.

**The trap avoided on the way.** The first version made `_process_kick`
sleep out the real tail before announcing, as it already did for 4s. But
`run_clip_processor` handles jobs SERIALLY and drops any that reach 90s old,
so a 32s sleep would age every queued moment behind it — three Kick clips in
a row and the third is reported to the user as a missed moment. The sleep is
gone entirely: Kick has no API call to time, and a record with no file yet
is a state the product already has (`clip_file_ready` fills it, same as a
Twitch clip waiting on its fetch).

`scripts/clip_lengths.py` is the read-only probe that found it: preset
table, capture settings, what each record claims, and ffprobe on the real
files. Pinned by `tests/test_clip_tail.py` (18 tests), including that the
Twitch call keeps its small wait, that the longest preset window still fits
the 180s buffer, and that `_process_kick` never sleeps again.

## The Scheduler is a week of half hours (2026-09-19)

Owner: "The scheduler layout is terrible. I need a simpler week calendar on
the screen with time stamps almost like a teams calendar. I want 30 min
intervals on each day and I want to be able to click in each 30 min time
stamp and schedule a video to post."

`MonthCalendar` + `DayList` are gone, replaced by `WeekCalendar` and
`SlotPicker`. What was wrong with the month: a cell had room for three chips
and no times, so "when today does this go out" needed a second card to
answer, and scheduling meant opening a clip and typing into a datetime
field. **The empty half-hour cell is the control now.**

- 7 day columns, 48 rows of 30 minutes, times down a 64px gutter. Hour rows
  carry a normal hairline, half-hour rows a fainter one and a dimmed label —
  that contrast is what makes it readable instead of 48 identical stripes.
- Click an empty cell → `SlotPicker` asks which exported clip goes there.
  Only clips with no time yet are offered: one already on the calendar is
  moved by dragging, and offering it here would silently take it off its
  day. A cell that already holds a clip opens the clip instead.
- Drag lands on the half hour it was dropped on. `SC_DEFAULT_HOUR` (the old
  "a clip dropped on a day posts at 6 PM" guess) is deleted — every cell has
  a real time under it, so there is nothing left to guess.
- `slotTime(day, slot)` builds the instant from LOCAL calendar fields and
  `slotOf(due_at)` inverts it. If those two ever disagree a clip renders in a
  different slot from the one that posts it, so both are pinned by test.
- `WK_SLOT_PX = 28` must match `.wk-cell{height:28px}`: the body is scrolled
  to a slot by arithmetic rather than by measuring. The week opens on the
  earliest thing scheduled, else 08:00, with an hour of padding above.
- Cells are keyed `day#slot` into one map. 336 cells each running a filter
  would re-render the whole grid every time one item moved.

Two things the screenshot caught that the parse could not:
`toLocaleDateString` with a partial options object does **not** drop the
fields you leave out — asking for `{day, year}` printed "2026 (day: 19)", so
the range is composed by hand. And three copy lines still said "drag onto a
day".

Pinned by three tests in `test_publish_posting.py`, including that
`MonthCalendar`/`DayList`/`SC_DEFAULT_HOUR` do not come back.

## A restart used to strand a post forever (2026-09-18)

Owner: "I am in the scheduler and it just starts to flash almost as if it is
buffering." It was a card stuck in `posting`, and the state was
unrecoverable by any path in the product.

`posting` is a claim about a coroutine in THIS process. A deploy kills every
one of them; the status is on disk and survives. After that:

- `due_for_posting` returns only `pending` and `failed`, so the worker never
  looked at the item again;
- `/publish/schedule/{id}/post` — the Retry button — refused anything whose
  status was `posting` with 409 "Already posting";
- `.sc-chip.posting i {animation: scPulse 1s infinite}` blinked at 1 Hz
  forever, which is what "flashing / buffering" was.

Nothing short of editing `schedule.json` on the server could clear it. The
deploy that triggered it landed inside TikTok's three-minute publish poll.

- `sched.reclaim_posting_orphans()` runs once at the top of
  `schedule_due_task`, **before** the first pass. At startup no post can be
  in flight, so every `posting` row is orphaned by definition and there is
  nothing to race. Each is marked failed and **retryable** — the bytes may
  have reached the platform, so it says "we lost track", not "it failed" —
  and a row that already reached `posted` is left alone, or the retry would
  post the clip to that platform twice.
- The retry endpoint now refuses only when `item.id in poster._inflight`,
  the live truth, instead of trusting a stored claim that outlives the task.
- No broadcast: there are no sockets at startup. Reconnecting tabs pick it
  up via `refetchAll()`, which is exactly what that path exists for.

Pinned by `tests/test_posting_orphans.py` (9 tests), including that the
reclaim happens before `while True:` and that a half-posted item keeps its
successful platform.

## TikTok: what creator_info offers is not what the app may ask for (2026-09-18)

Setting the TikTok app up end to end found three bugs in our own provider,
all on the same API response. Sandbox client key, real account, production
server: OAuth completed, the Scheduler picked the item up, and `video/init`
refused the post with "Please review our integration guidelines" — TikTok's
generic message, naming nothing.

`scripts/tiktok_probe.py` (read-only; creator_info is a query) got the
answer in one call:

    privacy_level_options : ['FOLLOWER_OF_CREATOR', 'MUTUAL_FOLLOW_FRIENDS', 'SELF_ONLY']
    duet_disabled: True   stitch_disabled: True   comment_disabled: False
    the provider would ask for : MUTUAL_FOLLOW_FRIENDS

1. **The offer is not permission.** The provider took the most public level
   in `privacy_level_options`, on the assumption that an unaudited app would
   only ever be *offered* `SELF_ONLY`. It is not — that list describes the
   ACCOUNT's settings. Asking for a level the unaudited APP may not use
   kills the whole post. New setting `TIKTOK_AUDITED` (default **false**)
   decides: off → the least public level on offer, which is `SELF_ONLY`; on
   → the most public the creator allows. Set it the day the audit passes.
   The file's docstring had always *claimed* posts were forced private; now
   the code does it.
2. **The creator's switches are not ours.** `post_info` hardcoded
   `disable_duet: False` / `disable_stitch: False`, i.e. asked TikTok to
   turn duets and stitches back ON for an account that had disabled both.
   Now all three follow `creator_info`. Missing keys read as False, so a
   sparse response cannot silently disable comments on every post.
3. **`_PRIVACY_ORDER` had two levels backwards.** `MUTUAL_FOLLOW_FRIENDS`
   sat above `FOLLOWER_OF_CREATOR`, but a creator's followers are a superset
   of the followers who follow back. Both ends of that ordering are now
   load-bearing — audited takes the front, unaudited walks it backwards — so
   it under-shared when audited and would have over-shared when not.

Pinned by `tests/test_tiktok_privacy.py` (11 tests, built on the exact
production response). `test_tiktok_picks_public_when_the_audit_allows_it` in
`test_publish_posting.py` was named for a condition the old code could not
know; it now sets `TIKTOK_AUDITED` and means what it says.

**Console setup that worked** (for when Instagram's turn comes, and for
re-registration): app type **Other**; category Photo & Video; platform Web;
domain verified by **DNS TXT at DigitalOcean** (Networking → Domains →
highlightz.app, hostname `@`), which covers /tos, /privacy and the callback
at once. Products: Login Kit + Content Posting API with **Direct Post** on.
Scopes exactly `user.info.basic` and `video.publish` — add nothing from the
"Add scopes" dialog, since every scope must be demonstrated in the demo
video. Skip Content Posting API's "Verify domains" block: that is for
`pull_by_url` and this provider sends `FILE_UPLOAD`.

**The deadlock, and the way out.** The production app cannot be saved
without a demo video, and the video cannot be recorded until the app works.
A **sandbox** is the documented escape: it needs no review, holds its own
config, and — the part that cost an hour — **its own client key**, prefixed
`sb`. The production key is inert until the audit passes and fails with a
bare `client_key` error that looks like a typo. Add your own handle under
Sandbox → Target users first, or OAuth fails whatever the keys say.

## Reading the conversion question (2026-09-18)

Owner: "why are the free accounts not converting". `scripts/growth_report.py`
gained a **WHY THE FREE ACCOUNTS ARE NOT CONVERTING** section rather than an
answer being asserted, because "they don't convert" is three problems wearing
one label and the fix for each contradicts the others:

- **never opened checkout** — never given a reason. Not a price problem.
- **opened checkout and stopped** — wanted it; price, card form or trust.
- **ever had a subscription** — churn, which is not a conversion problem at all.

The split is readable because `users.mark_checkout_started` stamps
`checkout_started_at` on first touch (`src/dashboard/api.py:2499`), and
`stripe_customer_id` is only ever written by the Stripe webhook, so its
presence means a subscription really existed. The section also counts, among
never-paid accounts, how many ever got a clip and how many ever hit a full
review queue (`missed` events in `stream_stats.jsonl`) — the queue ceiling is
the product's only built-in upgrade trigger, so "worked for them and never
even opened checkout" is the number that says the product never asks.

`stream_stats.jsonl` is now read once at the top of the script into a global
counter plus a per-user one; the keep rate still comes from it for the reason
already documented (rejection deletes the clip record).

**Verified but not yet acted on:** the $10 Starter tier is effectively
invisible inside the product. `aurora_html.py` mentions it twice (a next-plan
message and a descriptive line in Account); every paywall gate says "Upgrade
to Pro — $25/month". A free user who hits a ceiling is shown one price, and it
is the highest one. Left as a finding, not a change, per the audit rule.

## Sign in with Kick, either-or with Twitch (2026-09-16)

Owner: "make people able to sign up with kick now too, give them the option
to do either or." The Kick OAuth flow removed on 2026-08-27 is back in a
different shape: **identity only**.

- `src/auth/kick_oauth.py`: OAuth 2.1 with PKCE (S256) against
  `id.kick.com/oauth/authorize` + `/oauth/token`, scope `user:read`, then
  `GET api.kick.com/public/v1/users` for the caller. `configured()` =
  `KICK_CLIENT_ID` + `KICK_CLIENT_SECRET` (the same app the monitoring app
  token uses); redirect = `KICK_REDIRECT_URI` or
  `<PUBLIC_BASE_URL>/auth/kick/callback` — register that on the Kick app.
- Routes: `GET /auth/kick` (state + PKCE verifier in the session; redirects
  to `/login?error=kick_signin_disabled` when unconfigured) and
  `GET /auth/kick/callback`. The callback exchanges the code, asks who it
  is, then `del tokens`: **no Kick token is ever stored**
  (`users.upsert_kick_user` writes kick_id / kick_slug / kick_username /
  avatar only; `test_nothing_in_the_user_store_writes_a_kick_token`).
- Sign-in page: "Continue with Kick" (Kick green) under the Twitch button,
  only when configured, so an unconfigured server never shows a button that
  fails.
- **Twitch clips need a Twitch identity** (they are made under the user's
  own token). `POST /streams` for `platform=twitch` answers 403 with
  "Connect your Twitch account (Account tab)…" for a KICK-ONLY account
  (`kick_id` and no `twitch_id`; admins exempt). Password-only and older
  records without either identity behave as before — the first cut gated
  on "no twitch_id" alone and broke `test_admin_stop_streams`, whose user
  has neither. The Live Streams add box shows the same
  notice with a Connect link; the Account tab's Twitch and Kick rows offer
  Connect. Linking: `/auth/twitch?intent=link` and `/auth/kick?intent=link`
  from a signed-in account attach the identity to THAT account
  (`users.link_twitch_identity` — stores the Twitch tokens — and
  `link_kick_identity`); an identity that already has its own account is
  refused (`/?link_error=twitch_taken|kick_taken`). Success lands on
  `/?linked=<platform>` and broadcasts `identity_linked` (scoped), which the
  app answers by refetching `/me`.
- `/me` carries `platforms: {twitch, kick}` and `kick_signin`. A Kick-only
  account with no stored platform choice starts on Kick.
- Legal: the "no Kick credentials are requested or stored" denials are
  gone from ToS §1/§3 and Privacy §1/Kick (the test in
  `test_legal_pages_match_the_code` forbids them while `/auth/kick`
  exists); they now say identity is kept and the token is not. FAQ and
  llms.txt say you can sign in with either.
- Tests: `tests/test_kick_login.py` (replaces `test_kick_login_removed.py`;
  the purge-script test moved with it). Unverified on prod: the real Kick
  consent screen — the app needs the redirect URL registered first.

### Editor side panel: Style, Title, Captions, More options (2026-09-16)

Owner, after the audit: "still a little too confusing, make it even
simpler." The side column of `ClipEditor` is now, top to bottom: **Style**
(the five cards, no step numbers), a **Title** box (the one textarea,
`textRef`; top/middle/bottom chips appear once there is text), a
**Captions** box (`Add captions` → progress → `Captions on · N lines` /
off toggle and a re-listen button; only when `captionsOn`), then one
**More options** button (`showMore`, closed by default) that reveals the
accordion: Shape & length, Framing, Title style (size + rise), Effects,
Caption style. The Text and Captions accordion sections lost their
inputs/buttons and keep only styling; `TABS` labels changed. The column
scrolls as a whole (`.ed-side{overflow-y:auto}`; `.ed-panel` no longer
flex:1). `applyTemplate` still calls `setTab(t.tab)`, so expanding More
lands on the section the template cares about, and the hook template
still focuses the Title box. Pinned by
`test_the_editor_side_panel_is_style_title_captions_then_more_options`;
the harness (`editor_audit.js`) re-ran clean on every style, ratio, fill
and an export.

### Editor audit: black stage and white dropdowns (2026-09-16)

Owner: "A ton of the features in the editor are bugged out. The formats are
just making the screen black with some clips. The drop downs are white and
you cant read the words. Check for all the problems." Audited in the
browser harness (`scratchpad/ed/editor_audit.js`: opens a landscape and a
portrait WebM, clicks every style, ratio and fill, plays, types a title,
exports, and measures the preview canvas's mean luma so "black" is a
number). Findings, both reproduced then fixed:

1. **Black stage = the fade-in at the in-point.** Full Frame and Blur Bars
   carry `transIn: 'fade'`; a paused editor sits at t = inPt, where the
   fade is 100% black (luma 0 on both clips) and the title's rise has it
   below the frame. Nothing was wrong with the picture. Fix: the preview
   loop passes `settled: !live` and `paintFrame` treats `settled` as "no
   cut here" (`tin`/`tout` = Infinity), so a paused frame shows the
   picture as it will look once the transition is over. Playback and
   export (`live`) still paint every transition. After: luma 83 / 71 on
   Full Frame / Blur Bars. Pinned by
   `test_the_paused_preview_is_drawn_settled_so_a_fade_in_is_not_a_black_stage`.
2. **White dropdowns = the OS popup on a light-scheme page.** `select.ed-in`
   (sound in/out, Autopilot spacing) had light text and options with a
   transparent background, so Windows/Chrome drew a white list with
   near-white words. Fix: `select.ed-in, select.rd-select {color-scheme:
   dark}` and `option {background:#15151c; color:var(--fg)}`.

Checked clean in the same run: all five styles, 9:16 / 1:1 / 16:9, blur
and crop fills, playback, the title, and an export that renders (WebCodecs
in headless Chromium). No page errors. Not checkable here: captions (server
Whisper) and sound effects (AudioContext output).

### Editor library screen facelift (2026-09-16)

Owner: "still way too cluttered. I dont want the tut on the top I want it
to be a button… a complete facelift… less going on in general." The screen
that opens on the Clip Editor tab (`UploadScreen`) is now three things:

- **Header row:** title + count, then two buttons on the right. `How it
  works` toggles the three-step strip (same `rd-how` markup, inside
  `.rd-howbox` with a close X, state `showHow`, off by default). `Add a
  clip` (gradient) opens the file picker.
- **Drop strip:** `.rd-drop` big when the library is empty, `.rd-drop.slim`
  (one line) once there are clips. The "Add clips" / "Your clips" cards,
  their descriptions and the "Or edit one you've already uploaded" chip row
  are gone; the grid (`.rd-lib-grid`) is the only list and each card's
  gradient **Edit** button is the way into the editor. Autopilot renders
  show "· Autopilot" under the name.
- **Footer:** one quiet quota line (`.rd-lib-foot`), only when there are
  clips. The admin preview banner stays (admins only, `.rd-lib-admin`); the
  Twitch import card (`TwitchImport`, behind `CLIP_IMPORT_ENABLED`) now
  sits BELOW the library instead of above the drop zone.

Tests repointed: `test_already_uploaded_clips_are_one_click_from_the_editor`
now checks the grid's Edit button and forbids `rd-picks`;
`test_the_walkthrough_is_a_button_not_a_banner` pins the toggle. Verified
in the Playwright harness (`scratchpad/ed/lib_shot.js`: desktop, phone,
empty, walkthrough open).

### Approved clips populate the editor on their own (2026-09-16)

Owner: "make it so auto accepted clips populate in the editor." Approving a
clip now copies its file into the Clip Editor library without the Edit
click. `api.library_copy_if_approved(clip_id)` runs detached from
`approve_clip` (via `runner.kick`, so the click returns at once) and is
awaited first thing in `on_clip_file_ready`, which covers a clip approved
before its capture or Twitch fetch landed. The copy code is shared with the
Edit button (`_copy_clip_into_library`): `save_stream` with
`source="clip"`, the `editor_upload_id` link-back under `_data_lock`, and
the `upload_added` + `clip_updated` broadcasts, so the library card appears
live and the card's Edit reuses the copy.

Quiet, never raises, on: plan without the editor or `UPLOADS_ENABLED` off
(`_can_use_editor`), clip not approved, no file yet, already linked to a
living upload, library cap (`UploadError` → `clip_auto_library_skipped`
log). Nothing fetches from Twitch just for this: the existing
`_fetch_when_capture_misses` policy brings the file and re-enters the hook.
Autopilot's render still lands as a second, `source="render"` card. Tests:
`tests/test_clip_auto_library.py`.

### Platform-switch sweep (2026-09-16)

Owner: "the transition between kick and twitch … right now the only thing
that changes is the color." `switchPlatform` in the app now runs a sweep:
`platFx = {to, n}` renders `.plat-wipe` (fixed, z-index 900, pointer-events
none), whose `.plat-wipe-band` is a skewed full-bleed band in the target
platform's gradient (Twitch `#9146ff→#7c6bff`, Kick `#53fc18→#39b515`)
that crosses left-to-right in `PLAT_SWEEP_MS = 800` with "Switching to
Kick/Twitch" on it. Keyframes hold the band fully across from 36% to 64%
(288–512 ms); `setActivePlatform` fires at 50% (400 ms), so the theme and
screen swap while covered, and `platFx` clears at 800 ms. `.rd-screen`
gets `plat-in` once `platFx.to === activePlatform` (a `--dur-slow` fade
and 8 px rise). Reduced motion: no sweep, immediate swap. Clicking the
same platform, or the target of a sweep already running, is a no-op;
timers are cleared on unmount. The animations use `ease-in-out` by
keyword (`var(--ease)` made the entrance a flash: the band was fully
across by 120 ms), and 800 ms is a literal because the transition-token
test only governs `transition:` and `--dur-event` is reserved for the
score wall. Pinned by `test_switching_platform_is_a_sweep_not_a_repaint`.
Frames were checked by pausing `document.getAnimations()` and scrubbing
`currentTime` (`scratchpad/ed/switch_frames.js`), because screenshot
latency made real-time captures land ~200 ms late.

## Announcements — one message in front of every user (2026-09-15)

Owner: "a way to send out notifications for all users ... pop up in front
of the screen." `src/dashboard/announcements.py` (title, body, sent, expires;
`clips/announcements.json`), admin tab **Announce** on `/admin` (compose,
show-for 7/14/30/90 days, list with a read receipt = who pressed Got it,
Retire), dashboard modal `AnnouncementModal` at **z-index 300** — above the
editor (200) and everything else, because the one job of this surface is to
be impossible to miss. Plain text, line breaks kept, React-escaped.

**Two delivery paths, on purpose.** `POST /admin/announcements` broadcasts
`announcement` with `user_id=None` — the one genuinely global broadcast —
so every open tab gets the modal at once. `GET /announcements` (active
minus what this account dismissed) is pulled on mount and in `refetchAll`,
so everyone who was offline sees it on their next open. A message only the
people online at that second saw would miss most of the accounts it was
written for. Dismissal (`POST /announcements/{id}/seen`) is persisted on the
user record (`announcements_seen`, bounded to 50) and broadcast to that
user's other tabs; `DELETE /admin/announcements/{id}` retires it and
broadcasts `announcement_retired` so it leaves an open modal too. Several
waiting show one at a time, oldest first. Every announcement expires
(default 14 days, max 90) and the store prunes expired rows on every write.
20 tests in `tests/test_announcements.py`, including both halves of the
realtime contract.

## Publishing — the Scheduler POSTS (2026-09-15, reversing 2026-08-02)

**Owner: "I need the scheduler to be working and integrated now" — real
auto-posting, all three platforms, open to Pro now.** Until this day the
Scheduler was a reminder queue by design (the paragraph below, kept because
its costs are still the costs). The owner chose to pay them.

**The August reasoning, still true:** posting through TikTok's Content
Posting API, Instagram's Content Publishing API or YouTube's Data API each
require the app to pass platform review — weeks of calendar time — and
YouTube's default 10,000 units/day against 1,600 per `videos.insert` caps the
ENTIRE app at six uploads a day until Google raises it. Instagram will not
accept bytes; it fetches from a public URL, i.e. we serve user video publicly
for a few minutes. Each of those is now handled rather than avoided:

- **YouTube** (`src/publish/providers/youtube.py`): Google OAuth
  (`youtube.upload` + `youtube.readonly`, `access_type=offline&prompt=consent`
  so a refresh token always comes back), resumable upload streamed from disk
  in 1 MB blocks. Title = first line of the caption (100 chars), description
  = the caption, category Gaming, public. A `quotaExceeded` is a RETRYABLE
  failure worded as ours ("YouTube's daily upload quota for Highlightz is
  used up"), never the user's. **Ask Google for a quota increase as soon as
  there are users** — six posts a day across the whole app is the default.
- **TikTok** (`tiktok.py`): Login Kit with PKCE, Content Posting API direct
  post. `creator_info` says which privacy levels the account may post at;
  until TikTok audits the app that is `SELF_ONLY` only, so the post lands
  PRIVATE and the card says so (`note` on the result) — the user flips it
  public in the app. Chunked by TikTok's rules (`chunk_plan`): one chunk up
  to 64 MB, else 32 MB chunks with the remainder folded into the last.
- **Instagram** (`instagram.py`): "Instagram API with Instagram Login" (no
  Facebook Page). Account must be Professional (Business/Creator) — a
  personal one is refused at connect with the reason. Reels via a container
  built from `video_url`, polled to FINISHED, then `media_publish`. The
  `video_url` is **`/media/<signed token>`** (`src/publish/media_link.py`):
  HMAC over upload id + expiry, one hour, the ONLY video route with no
  session (`_OPEN_PREFIXES` in api.py). WebM is refused before any network
  call. The 1-hour short token is swapped for the 60-day one at connect and
  refreshed whenever under a week remains (`refreshes_without_refresh_token`).

**Posting: platform setup (owner, 2026-09-17: "we need to get youtube,
tiktok and instagram all connected and working"). The code is complete
and audited against the current APIs (YouTube Data v3 resumable upload
with `access_type=offline&prompt=consent`; TikTok Content Posting v2
creator_info → init → status; Instagram API with Instagram Login on
graph.instagram.com v21 with the `instagram_business_*` scopes). What is
missing is three app registrations, which only the operator can do. A
blank id = the chip says "soon" to users; admins see a **Set up posting**
card on the Scheduler with the exact callback URL and .env keys per
platform (`/publish/connections` rows carry `redirect_uri` + `env_keys`).**

0a. **Domain ownership** (2026-09-17). TikTok refuses a web redirect URI
   until the domain is verified under *URL properties*; Meta asks on some
   review paths. Three methods, any one is enough, and all three work:
   - **file** — drop the console's file in `src/dashboard/static/verify/`
     (on prod: `/opt/highlightz/src/dashboard/static/verify/`). It is served
     at `https://highlightz.app/<filename>`. The listing refreshes once a
     minute, so no restart. `AuthMiddleware` lets a listed filename through
     unauthenticated — **this is the part that did not exist before**: a
     signed-out request for a root path is bounced to `/login`, and a
     verifier reads that 302 as "not your domain".
   - **meta** — `SITE_VERIFICATION_TAGS="name=content,name2=content2"` in
     `.env`, restart; rendered into the landing `<head>` by
     `_verification_tags()` (escaped; a malformed pair is skipped, never
     fatal).
   - **DNS** — a TXT record at the registrar; nothing in this repo.
   Keep the proof in place afterwards: both consoles re-check.
   Tests: `tests/test_domain_verification.py`, including the traversal
   attempts and that an unknown root path still behaves as before.

0. `PUBLIC_BASE_URL=https://highlightz.app` must be right first: every
   callback below derives from it. Callbacks:
   `https://highlightz.app/publish/connect/youtube/callback`,
   `.../tiktok/callback`, `.../instagram/callback` — register the exact
   strings, https, no trailing slash.
1. **YouTube** — console.cloud.google.com → a project → *APIs & Services →
   Library* → enable **YouTube Data API v3** → *OAuth consent screen*:
   External, app name/support email/logo, scopes
   `youtube.upload` + `youtube.readonly` → *Credentials → Create → OAuth
   client ID → Web application*, authorised redirect URI = the youtube
   callback → `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET`.
   **Publishing status matters:** in *Testing*, only listed test users
   (≤100) can connect AND their refresh tokens die after 7 days (the card
   would show "connection was revoked, connect again" weekly). Switch to
   *In production* as soon as it works; `youtube.upload` is a sensitive
   scope so Google shows an "unverified app" screen until verification
   (submit it; the app still works meanwhile, users click Advanced →
   continue). Quota: 10,000 units/day = 6 uploads/day across ALL users;
   request the increase (*Quotas* page) once real users post.
2. **TikTok** — developers.tiktok.com → *Manage apps → Connect an app*:
   name, category, icon, ToS/Privacy URLs (`/tos`, `/privacy`) → add
   products **Login Kit** and **Content Posting API** (Direct Post) →
   Login Kit redirect URI = the tiktok callback → scopes `user.info.basic`,
   `video.publish` → `TIKTOK_CLIENT_KEY` / `TIKTOK_CLIENT_SECRET`.
   Unaudited apps: only the app's listed test accounts can connect, and
   every post is forced **SELF_ONLY** (private on the user's profile);
   the schedule card says so. Submit for audit (they want a demo video of
   the flow); after approval posts go out at the user's chosen privacy.
   Also needs the domain verified under *URL properties* for the callback.
3. **Instagram** — developers.facebook.com → *Create app → Other →
   Business* → add product **Instagram** → *API setup with Instagram
   business login* (NOT "with Facebook login") → *Business login settings*:
   OAuth redirect URI = the instagram callback, scopes
   `instagram_business_basic`, `instagram_business_content_publish` →
   App ID / secret from *App settings → Basic* → `INSTAGRAM_APP_ID` /
   `INSTAGRAM_APP_SECRET`. The connecting Instagram account must be
   **Professional** (Business or Creator; the provider refuses a personal
   one with a message). In *Development* mode only accounts added as
   **Instagram Testers** (App roles; they accept the invite in Instagram →
   Settings → Website permissions) can connect. Go *Live* + pass App
   Review for `instagram_business_content_publish` to open it to everyone.
   Instagram fetches the render from `/media/<signed token>`, so the site
   must be reachable from Meta's crawlers (it is; nginx serves it public).
4. Add the six keys to `/opt/highlightz/.env`, `systemctl restart
   highlightz`, hard-refresh, and the "soon" chips become **Connect**.
   Verify: `curl -s -b 'session=…' https://highlightz.app/publish/connections`
   shows `"configured": true`; connect each account from the Scheduler
   tab; schedule one export for a minute ahead (or "Post now") and watch
   `journalctl -u highlightz -f | grep -i publish` for `publish_posted` or
   the provider's error text. YouTube's first post costs 1,600 of the
   10,000 daily units.

**What exists now:**
- `src/publish/connections.py` — one connection per user per platform,
  tokens Fernet-encrypted with the same key as Twitch's (`users._encrypt`),
  written through `atomic_write_json` (0600). `public()` never carries a
  token; the API payload and every broadcast are built from it.
  `last_error` marks a dead grant; `connected_platforms()` excludes those,
  and the card shows the error with "Connect again". Account deletion
  removes them.
- `src/publish/poster.py` — the worker. `post_due()` runs inside
  `schedule_due_task` every 30 s: due + pending (or FAILED with only
  retryable failures, after a 15-min backoff, inside the 24 h grace) + a
  connected platform → `post_item()`. Serial on purpose (1 vCPU; uploads
  are network-bound). Each platform's outcome is written to
  `Item.results[platform]` and broadcast as `schedule_updated` BEFORE the
  next platform is tried, so the card shows "Uploading… / Posted · View /
  error" live and a restart loses at most the platform in flight. **A
  platform whose result is `posted` is never tried again** — by the worker,
  by Retry, by a second Post now (`_inflight` guards the double click).
  `reauth` errors also set `last_error` and broadcast
  `publish_connections_changed`.
- `schedule.py` — statuses `pending → posting → posted | failed` (+ the old
  `skipped`), derived in `mark_result` from the rows so summary and rows
  cannot disagree; `reset_for_retry` drops failures, keeps successes;
  `due_for_posting` includes FAILED so retryable ones get another go.
  `newly_due` still nudges — but only for platforms the user has NOT
  connected (a "time to post" toast beside "Posting to YouTube…" reads as a
  contradiction).
- Routes (all behind `_require_upload_access`): `GET /publish/connections`,
  `GET /publish/connect/{p}` (state + PKCE verifier in the session),
  `GET /publish/connect/{p}/callback` (→ `/?connected=p` or
  `/?connect_error=…`, which the dashboard turns into a toast and the
  Scheduler tab), `DELETE /publish/connections/{p}` (best-effort revoke),
  `POST /publish/schedule/{id}/post` (Post now / Retry, 202, background).
  Plus the sessionless `GET /media/{token}`.
- Dashboard: Scheduler released to Pro (`adminOnlyTabs = []`, paywall card
  below Pro). **Rebuilt as a calendar the same evening** (owner: "a little
  too confusing … simpler … sleek … a real calendar"): `AccountChips` (one
  row: Connected as … ×, reconnect, Connect, soon), `InboxTray` (exports
  with no time yet, draggable), `MonthCalendar` (7×5/6 grid, a chip per
  clip colored by state, drag between days — a drop keeps the clip's time
  of day or gives it `SC_DEFAULT_HOUR` 18:00, resolved from LOCAL fields to
  an instant), `DayList` (the selected day; on a phone the cells only show
  dots so this is where the names are), and `ScheduleDrawer` (video,
  caption, platform chips with the **Auto** tag, "Posts at" vs "Remind at"
  `datetime-local`, results with the link and TikTok's private note, Post
  now / Retry; Share / Mark posted only when some chosen platform is
  manual). The drawer is DERIVED from the queue (`items.find(...openId)`),
  so a result over the socket updates it in place. The 1-2-3 strip only
  renders on an empty queue. Two things that bit: calendar state classes
  are `is-*` because a bare `.today` is the TodayHeader's global rule, and
  the grid tracks are `minmax(0,1fr)` or a long filename widens the cell.
  Realtime: `connections` in `refetchAll`, `publish_connections_changed`
  refetches, `schedule_updated` carries the results.
  `test_the_queue_says_exactly_when_it_posts_and_when_it_only_reminds` pins
  the wording both ways; `test_the_scheduler_is_a_calendar` pins the shape.
  Rendered and eyeballed in headless Chromium at 1280 and 400 wide
  (scratchpad harness, not checked in).
- 38 tests in `tests/test_publish_posting.py`: encryption at rest, scoping,
  signed link forge/expiry, status derivation, never-twice, dead-token
  handling, backoff, each provider against canned HTTP (resumable upload,
  TikTok chunking + forced-private note, Instagram public URL + polling),
  the routes and the UI strings.

**Not done, deliberately:** scheduling per platform at different times
(one time per item); YouTube
Shorts-specific metadata beyond vertical + ≤60 s (YouTube decides Shorts
from the file); the `ORG_PROFILES` still empty.

**Tabs:** Clip Editor is for CUTTING; **Scheduler** is for POSTING. Every
export uploads the render back to the server (`POST /uploads?source=render`)
and drops it in the Scheduler. That round-trip is not bookkeeping — it is
what the poster uploads from, and a blob in one tab's memory is unreachable
from the phone that has the TikTok app on it for the manual path.
`source="render"` keeps exports out of the editor's source-clip picker; they
are output, not input.

**What existed before (still there, for platforms not connected):**
- `src/publish/platforms.py` — the single source of the per-platform limits
  (ideal vs hard duration, caption cap, preferred ratio, upload URL). Carries a
  checked-on date; these move, and a stale limit is worse than none because it
  is confidently wrong.
- Editor "Post it" panel: keeps the exported blob, offers `navigator.share`
  with the file (the OS share sheet — TikTok/IG/YouTube, one tap, on a phone),
  a caption box, and a per-platform FIT CHECK.
- `src/publish/schedule.py` + `/publish/schedule` — the queue itself.

**Editor side panel (simplified 2026-09-15).** Owner: "still looks very
cluttered … big, easy and professional … not too big." Two numbered steps:
**1 Pick a style** — the five TEMPLATES as large cards (`.ed-tpl-row`, two
per row, diagram beside the name); **2 Adjust** — the old five tabs are
collapsible sections (`.ed-sec`), one open at a time (`tab` is the open
key; a template still opens its own section), each header carrying a
one-line summary of its current setting so the whole state reads closed.
Help text is one line per control. "Title rises in" lives in Text, not
Effects. Nothing in paintFrame/export changed. Rendered and eyeballed at
1380 and 400 wide with a browser-generated clip (the scratchpad harness
makes a WebM with canvas + MediaRecorder; there is no ffmpeg in the dev
container).

**Editor draw options** (all through `paintFrame`, so preview and export can
never disagree): `fill` crop|blur, `capSize`, `capPos` top|middle|bottom|low,
`capHighlight`. Blur fill CONTAINS the video and puts an over-scaled blurred
copy behind — if the foreground ever goes back to cover, blur becomes
decoration over the same crop and the feature is pointless. It degrades to a
plain crop when `ctx.filter` is unsupported, because drawing the background
unblurred puts a giant duplicate of the video behind itself.

**Three things not to regress:**
1. **Container format is a fit rule, not a footnote.** MediaRecorder falls
   back to WebM wherever there is no H.264 encoder (Firefox, always), and
   TikTok/Instagram refuse WebM outright — YouTube accepts it. Before this
   existed the Scheduler said "Fits" and the user found out at the upload page.
   `fmt` is stored on the queue item at export.
2. **The fit check distinguishes "will be rejected" from "loses Shorts
   format".** Over YouTube's Shorts cutoff the video is still accepted, just no
   longer a Short. Calling that a rejection sends people trimming clips that
   were fine.
3. **The share button is a CAPABILITY check (`navigator.canShare({files})`),
   never a user-agent sniff** — it is genuinely absent on most desktop
   browsers, and the desktop path (download + copy caption + open the upload
   page) is a real path, not an apology. `AbortError` is the user cancelling
   the sheet and must not render as a failure.
4. **The card says which platforms are posted FOR the user and which they
   post themselves** (`test_the_queue_says_exactly_when_it_posts_and_when_
   it_only_reminds`). Before 2026-09-15 the rule was "the queue reminds; it
   cannot post" for the same reason in the other direction: a queue that
   misdescribes what will happen costs someone a posting slot or posts
   something they did not expect.

Queue design: `due_at = 0` means "exported, no time picked yet" — most clips
arrive that way, and demanding a time at export would make the Scheduler a
chore instead of an inbox. Undated items sort AFTER scheduled ones (0 sorts
first numerically, which would pin them all to the top) and never fire a
reminder. Changing the time clears `notified` so a rescheduled post nudges
again; changing the caption does not, so fixing a typo doesn't re-notify.
`duration_s`/`ratio` are stored at export so the Scheduler can fit-check every
card without downloading every render. Times are epoch seconds UTC, converted in the browser (the only
place that knows the zone); `due`/`missed` are DERIVED from the clock on every
read and never stored, so a restart or clock step cannot make the list lie; the
`schedule_due` broadcast is only a nudge, so a missed event cannot lose a
reminder. Deleting a clip drops anything queued for it, and account deletion
takes the whole queue.

**Not built, on purpose:** email and browser-push reminders. In-app only for
now — the owner's call. Email needs a sender that does not exist yet.

## Autopilot — approve → render → post, with nobody in the loop (2026-09-15)

Owner: "an autopilot thing for people with pro that can auto grab accepted
clips, edit them and post." Pro only, per user, OFF by default, switched on
from the Scheduler tab (`AutopilotCard`, above the calendar).

**The chain, and what writes what:**
1. `POST /clips/{id}/approve` → `runner.kick(maybe_run(clip))` (detached;
   the approve click returns at once). A clip whose file lands AFTER the
   approval is caught by `api.on_clip_file_ready(clip_id)`, which every
   file-producing path calls (capture cut in stream_worker, both Twitch
   fetch paths).
2. `runner.process_clip`: `clip["autopilot"] = {status}` at every step —
   `waiting_file` (no file yet; still eligible), `rendering`, `scheduled`
   (`item_id`, `due_at`, `platforms`), `failed` (`error`). Each write is
   `_save_clips()` + a `clip_updated` broadcast, so the card badge
   (`.rd-apbadge`) follows live. `_inflight` stops a double run.
3. `src/autopilot/render.py`: ONE ffmpeg pass, `libx264 veryfast crf 20`,
   1080×1920, templates `full` (centre crop), `punch` (1.25× zoom), `blur`
   (16:9 over a blurred fill), `hook` (full + boxed title). Title and
   captions are `drawtext` (escaping in `_esc`; `enable=between(t,s,e)` per
   cue, ≤120 cues); fades in/out 0.4 s video+audio. **No Cam + Game**
   (needs a human to point at the camera) and **no SFX** (browser-only).
   `_slot` = one render at a time — 1 vCPU that is also scoring streams.
   Font: `AUTOPILOT_FONT` (DejaVu Sans Bold by default); missing font =
   no text, logged `autopilot_font_missing`, never a failed render. The
   card shows a warning when `/autopilot` reports `font_ok: false`.
   Captions come from the same Whisper pass the editor uses
   (`transcribe.load` cache beside the file, else `transcribe`), only when
   `CAPTIONS_ENABLED` and the user ticked it; any failure = no captions.
4. The render is copied into the uploads library (`source="render"`, so
   it is in the editor's library too, never in its source picker), then a
   schedule item with `source="autopilot"` — a NEW `Item` field, "" for
   everything else — on `cfg.platforms ∩ connected`. Nothing connected =
   a reminder on the calendar, which the card says out loud.
5. The poster posts it like any other item.

**Timing (`autopilot.next_due`, pure, tested on fixed clocks):** `now` =
+60 s; `spaced` = `spacing_h` after the LAST autopilot item's due
(`schedule.last_due_from(uid, "autopilot")`), so an evening of approvals
becomes a run of posts; `daily` = next `daily_at` in the USER's zone
(`tz_offset_min`, sent by the browser on every save), one per day.
Caption from `caption_text` with `{title} {channel} {game} {platform}`
(unknown keys blank, never an error).

**Config** lives on the user record (`users.autopilot_for` /
`set_autopilot`, normalised by `autopilot.normalize`: unknown keys dropped,
ranges clamped). Routes, all `_require_upload_access`: `GET/PUT
/autopilot`, `POST /autopilot/run` (the bulk button: approved this week,
has a file, not rendering/scheduled — failed ones get another go, ≤10).
`autopilot_changed` broadcast; `/autopilot` in `refetchAll`.

**Verified on prod (2026-09-16):** the droplet's ffmpeg has `drawtext` and
`/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf` exists. The render
itself is the same ffmpeg the capture cut uses. 18 tests in
`tests/test_autopilot.py` build the command rather than run it (no ffmpeg
in the dev container). An end-to-end render on prod is still untested.

## Public copy matches the product again (2026-09-16)

Owner: "Online it still picks up that we create native twitch clips we
need to change that to be accurate to how everything is working now."
Every public surface used to describe the 2026-07 model — "a native Twitch
clip, nothing re-uploaded, nothing re-encoded, no video file" — which
stopped being true once uploads, the editor, the Scheduler and Autopilot
shipped. What the copy says now, and where:

- **Twitch:** a real Twitch clip under your account through the official
  API, AND the video file, which the editor, Scheduler and Autopilot use.
  Files live on the storage timer (`RETENTION_DAYS`), same as before.
- **Kick:** the file IS the clip (no clip API); open to everyone since
  2026-09-16 (see the Kick section above). The landing page's own sections
  still lead with Twitch; the title, meta and llms copy say Twitch and
  Kick. `platform_url` is the clip's link.
- **Vertical reframe + captions, auto-posting:** the compare page rows
  (`compare_content.py`) flipped to True for Highlightz; a watermark note
  says exports carry none.
- **Legal:** ToS §1/§5 and the data sentence, Privacy uses + 6a, the
  opt-out page, `llms.txt` / `llms-full`, landing hero line and alt texts,
  FAQ "What does Highlightz actually do?" / "Do you record or store my
  stream?", compare FAQ "Do you re-upload or re-host my video?", tutorial
  "Are clips actually posted to my Twitch?" / "Do you record my stream?".
- **Still secret:** HOW a highlight is found is not on any of these pages
  (`test_public_exposure.py`); the tutorial page must not name the
  Scheduler / editor (`test_tutorial.py`), so it says "the posting queue".
- **"It still says we are only Twitch" (owner, later the same day):** an
  AI summary of the site cited the page `<title>` ("Automatic Twitch
  Clipper"). The title, meta description, og/twitter descriptions, both
  JSON-LD descriptions (SoftwareApplication in `LANDING_HTML`, WebSite in
  `_org_schema`), the llms-full lead and the llms.txt "Monitors…" bullet
  now say "Twitch and Kick" and mention the vertical editor and
  auto-posting. Kick opened to everyone the same day; llms.txt's Notes
  say "open on every plan". Sign-in copy stays Twitch (it is).
- **Kick on the landing page (owner, same day: "market kick on the landing
  page"):** the proof note reads "one channel, Twitch or Kick"; the watch
  section's sub says "Twitch and Kick, in the same dashboard" and gains a
  two-tile `.plats` row (`#platforms`: Twitch = real clip via the official
  Twitch API plus the file, Highlight clips too; Kick = no clip API, the
  file is cut from the live broadcast, same signals/queue/editor). Tiles,
  not a section, so the page keeps its eight. Twitch's rule is white:
  `test_the_purple_stays_in_the_logo_and_the_cover` bans `#9146ff` below
  the cover; Kick's is `#53fc18`. FAQ: "Can I clip channels I don't own?"
  now says Twitch or Kick, and a new "Does it work on Kick?" answer. The
  no-JS claims guard needs the literal "official Twitch API" in body text,
  which the Twitch tile carries. Verified in the harness
  (`scratchpad/ed/landing_shot.js`).

## Queue-full policy: REFUSE THE NEW CLIP (changed 2026-08-03)

**A full pending queue now drops the new moment. It no longer evicts an old
clip.** Until this change `notify_clip_ready` deleted the OLDEST UNREVIEWED clip
to make room, so a busy stream silently destroyed work the user already had.

**The check runs in `run_clip_processor` BEFORE `processor.process(job)`,** and
that ordering is load-bearing: the Twitch clip is created inside `process()`, so
checking afterwards would leave an orphan clip on the user's Twitch account that
never appears in Highlightz — which the user could find, contradicting the "we
didn't clip this" notice — and would spend a Helix call from a budget shared
with every other user. `pending_room(uid)` is the helper.

The in-`notify_clip_ready` check stays as the race guard (the queue can fill
between the pre-check and arrival) and is what keeps the queue from going over
cap. It sets a flag inside `_data_lock` and broadcasts AFTER releasing it —
awaiting a socket write under that lock stalls every clip in the pipeline.

**`MISSED` is its own ledger event**, never folded into caught or rejected: a
clip that was never made cannot be one the user kept or threw away, and either
substitution corrupts the keep rate shown to streamers. `stream_stats` reports
it as a separate `missed` count per channel and session.

## Queue-full notice / upgrade prompt (2026-08-03)

The pending cap is the conversion lever. Since the policy change above the cap
genuinely does refuse the moment, so "N highlights were not clipped" is
accurate — and because nothing is created on Twitch either, there is no orphan
clip for the user to find and contradict it with.
`test_the_notice_says_the_highlight_was_not_clipped` holds the wording, and
also fails if it drifts back to claiming something was deleted.

- `clip_evicted` broadcast on eviction (live nudge) + `clips_lost_24h` and
  `next_plan` on `/me` (state, so the notice survives a reload and a reconnect).
  **Both paths need the next-tier fields** — the reload path is how most people
  will actually see this, and without them it fell back to "review some to free
  up space" and never mentioned upgrading at all. Found in the browser drive,
  not by reading the code.
- Counted from the `stream_stats` ledger (cap evictions already log as
  `EXPIRED`), so no new storage and it survives a restart — the cap fires while
  the user is away, and an in-memory counter would read zero by the time they
  open the tab.
- **Pro gets the notice but no upgrade button.** There is no tier above it; the
  copy switches to "review or approve some to free up space". An upgrade button
  that leads nowhere is worse than no button.
- `clips_lost_24h == 0` clears the banner, so a true warning cannot become a
  permanent nag once they free up space.

### Dismissing the notice

It felt permanent for three separate reasons, all fixed together:
1. **No dismiss control existed at all.**
2. `setLostClips(p=>p||...)` kept the FIRST value, so no later `/me` could
   lower the count or clear it — once shown it stayed for the life of the tab.
   It replaces now, and there is an `else setLostClips(null)`.
3. The count used a flat 24h window, so even a working dismissal would have
   been undone by the next page load. `_clips_lost_24h` counts from
   `max(now-24h, miss_notice_dismissed_at)`.

Dismissal is persisted on the USER (`POST /me/dismiss-miss-notice`), not in the
tab, and broadcasts `miss_notice_dismissed` so the user's other tabs close it
too. A new miss after dismissing brings it back — dismissing is not permanent
silence.

**`stream_stats` timestamps are no longer rounded.** At 1dp a row written at
t=1000.06 stored 1000.1 — 0.04s in its own future — so a "since this moment"
comparison could count an event that happened before it. That is exactly the
comparison the dismissal window makes, and it showed up as a flaky test rather
than as a bug report.

## Clip trading between admins (2026-08-03)

**Landing Page tab → Grab.** Copies a featured clip into your own Clip Library
so the team can trade — one person's bot catches something and everyone can
post it. Admin-only; `POST /admin/showcase/{clip_id}/grab`.

**Nothing is re-hosted.** The copy is a record pointing at the same Twitch URL,
exactly like every other clip in the product, so this does not touch the
no-re-hosting line at all.

**`_is_grabbed(clip)` is the important part, and every telemetry path checks
it.** A grabbed clip was NOT produced by our formula for the person holding it,
so counting it would:
- inflate the per-channel clip record with a "kept" that has no matching
  "caught" — and that record is what gets shown to streamers,
- teach that channel's profile from a decision the formula never made, drifting
  its threshold on borrowed evidence,
- put a mislabelled row in the training set.

Grabbed clips therefore carry NO `trigger_score` and NO `trigger_signals` —
copying the original's score would fabricate a detection that never happened.
They arrive `approved` (grabbing is the approval) and dedupe on the Twitch URL
rather than the clip id, since the id is per-record.

All five guards mutation-tested (`tests/test_clip_grab.py`): removing the stats
guard, the profile guard, the dedupe, the admin gate, or copying the score
across each fails a test. One test deliberately checks a NORMAL clip still
records and teaches — a guard that swallowed ordinary clips would silently stop
all learning, which is the expensive way to be wrong.

## The landing clip counter is SERVER-RENDERED (2026-08-03)

It used to be fetched by JS after load, and the tile shipped as
`style="display:none"` containing a literal `0`. Crawlers, link unfurlers and
AI readers overwhelmingly parse the raw response and never execute JS, so they
did not merely miss the number — **they saw zero**, which invites "Highlightz
has captured 0 clips".

`render_landing()` bakes the real count into the response: the visible span,
the tile's visibility, AND the JSON-LD `interactionStatistic`
(`InteractionCounter`), which is where a machine actually looks for a count.
`GET /` must call it — serving `LANDING_HTML` directly puts the bug straight
back, and there is a test for exactly that.

Three things not to break:
1. **JSON-LD carries the RAW integer**, never the comma-formatted string. A
   `"1,234,567"` is not a valid schema.org count and consumers drop it.
2. **Zero clips leaves the tile hidden.** Advertising a real zero is worse than
   saying nothing.
3. **The client animation starts FROM the rendered value**, not from 0.
   Counting up from zero would wipe the server-rendered number for a second and
   put a literal `0` back in the DOM — the exact state a crawler might sample.
   (2026-10-26: the cover's tile is gone. The count is the first big figure,
   `#bn-clips`, which carries no `data-count`, so the page's count-up never
   ramps it from 0; it stays at the rendered number.)

Verified with JavaScript disabled in a real browser, which is the only way to
see what a scraper gets.

## Referrals + free-plan landing (2026-08-03, growth plan items 2 & 5)

**`src/auth/referrals.py`** — signup attribution INDEPENDENT of Stripe. The
existing promo attribution fires from the Stripe webhook at checkout, so it
records nothing for a free signup, and the growth plan is free signups.

Three rules, all mutation-tested (`tests/test_referrals.py`):
1. **First touch wins, permanently** (`users.set_ref_once` refuses to
   overwrite). Someone who arrives via Tommy's link, returns via Ian's and then
   subscribes still counts as Tommy's — otherwise whoever posted most recently
   harvests everyone else's work and the weekly table stops meaning anything.
2. **A link and a typed code are the same thing.** `?ref=tommy` and a typed
   `TOMMY` resolve identically; splitting them undercounts every lane that uses
   both, which is all of them.
3. **Unknown codes are dropped, never stored** — a stored typo becomes a row in
   the report attributed to nobody, reading as a real lane that produced users.

**The ordering trap:** the ref rides the SESSION COOKIE out to twitch.tv and
back, and `twitch_callback` calls `request.session.clear()` for session
fixation three lines from the attribution. It must be read BEFORE that; reading
after silently attributes nobody and every signup shows as Direct.
`test_the_callback_reads_the_ref_before_clearing_the_session` guards it.
Captured on `/`, `/login` AND `/auth/twitch` — a bio link may point at any.

**Short links:** `highlightz.app/ian` and `highlightz.app/r/ian` both work
alongside `?ref=ian`. A bio field displays whatever URL you type, so the
attribution cannot be hidden outright — a bare path just reads as a page
instead of as tracking.

`GET /{slug}` is registered LAST in api.py and refuses anything not in
REFERRERS, so it cannot shadow a future `/pricing` or `/settings`; an unknown
slug behaves exactly as if the route did not exist. Two tests hold that: one
asserts the route is last in `app.routes` and every real path precedes it, the
other checks real pages still resolve. Referral paths are also in the open-path
check — without that the auth middleware bounces a signed-out visitor to
`/login` and the ref is gone before any handler runs. 302 not 301: a cached
permanent redirect would keep sending that person to the landing page after
they signed in.

Add a person by adding a key to `REFERRERS`; their link, short link and typed
code all start working.

**Admin → Referrals** shows the weekly table from the plan: signups /
connected a channel / still active wk2 / paid. Users younger than 7 days are
excluded from the retention column entirely rather than counted as churned.

**Landing page now leads with free** — a Free card (first of three), hero note,
meta descriptions, the FAQ billing answer, and the JSON-LD `AggregateOffer`
(`lowPrice` 0.00, `offerCount` 3). The price grid was widened from 840px to
1120px; at `minmax(300px,1fr)` it only ever fitted two cards and wrapped the
third. A price in schema.org that disagrees with the page is what
structured-data penalties are for, so those two move together.

## Streamer outreach shortlist (`src/maintenance/find_streamers.py`)

For the streamer-partnership idea below. **Two things Helix does not have, and
the tool is built around both:**

1. **No country field. Anywhere.** Not on streams, users, or channels.
   "US-based" is not queryable. The proxies are `language` (necessary, far from
   sufficient — `en` is also UK/CA/AU/IE) and WHEN someone is live. The report
   prints a `US?` column = the share of that channel's live samples falling in
   22:00-07:00 UTC. It is only meaningful if you sample around the clock, so
   the report checks the hours you actually covered and prints `n/a` instead of
   a fake number when every pass was inside that window.
2. **No average-viewers endpoint.** `GET /streams` is viewers *right now*. A
   single snapshot of a 100-500 band is mostly people having an unusual night.
   Hence `--sample` (collect, on a cron) and `--report` (aggregate), with a
   warning when fewer than 3 passes exist.

`--floor` (60) sits deliberately BELOW `--min` (100): collecting only at the
band's floor would record targets' good nights and miss their quiet ones,
biasing every average upward.

Helix budget is shared with live clip creation (800 pts/min). One pass is
~20-40 requests, paced by `--delay`, hard-capped by `--max-pages`, and a 429
ends the pass rather than retrying. Do not cron it more than a few times a day.

## Per-channel clip record (`src/stats/stream_stats.py`, 2026-08-03)

"We caught 40 moments on your stream and I kept 12" — built to be shown to a
streamer. **ADMIN ONLY** (`/admin` → Clip Record), by request: it is an
operator view spanning every user, so `/admin/stream-stats` must never lose
its `_require_admin` — without it any signed-in user could read everyone
else's monitored streamers and how the product performs on them.

Sortable on every column (numeric columns compare as numbers — sorting
"caught" as text puts 9 above 40), filterable by channel or user, and each
row expands to its per-stream breakdown. `_summarise` is shared by
`for_user` and `all_rows` so a per-user view, if one is ever added back,
cannot disagree with the admin table.

**It is a dedicated append-only ledger, and it has to be.** Neither existing
source can answer the question:
- `_clips` cannot: rejecting DELETES the clip, and so does cap-eviction. A
  channel where 40 were caught and 30 rejected would read as "10 caught" —
  the exact opposite of the point being made.
- `training_log.jsonl` cannot: it deliberately skips clips with no signal
  vector (VOD moments, legacy), so it is a training set, not a census.

Four hooks, one per outcome: caught (at creation), approved, rejected, expired
(cap eviction). `test_every_clip_outcome_has_a_hook` guards the wiring — a
missing reject hook would show a 100% keep rate, which is worse than no number
at all when the number is being used as evidence.

**Sessions are INFERRED from gaps** (`SESSION_GAP_S` = 4h), because the app
never persisted broadcast boundaries. Labelled by date, never given a broadcast
id we do not have. Events are grouped by the clip's `created_at`, not by when
it was reviewed — approving on Friday must not create a Friday session for a
Tuesday clip.

Two rates, deliberately: `kept_pct` is over everything caught, and
`kept_of_reviewed_pct` is over what the user actually looked at. Counting
un-reviewed clips as rejections understates a channel whose queue is unworked.

Counting starts from deploy — there is no backfill, and reconstructing one from
the sources above would be exactly the undercount this exists to avoid.

## Reviews / social proof (started 2026-08-03)

**Why not Google Business Profile:** it requires serving customers in person or
at a verified address. A pure web app does not qualify, and a listing on a home
address gets suspended, taking the reviews with it. **Why not self-marked-up
testimonials:** Google has ignored self-serving review markup since 2019.
The one legitimate route for us is `SoftwareApplication` + `aggregateRating`,
which the landing JSON-LD already half-declares — the entity is a software
product, not a business.

**Built:** `src/feedback/reviews.py` + a prompt after **25 approved clips**
(`MILESTONES = (25, 150, 500)`).

**Four rules, all mutation-tested (`tests/test_reviews.py`):**
1. **The trigger is a CLIP COUNT and never sentiment.** Showing this only to
   users with a high approval rate is *review gating* — prohibited by Google
   and Trustpilot, and Trustpilot removes profiles for it. There is a test that
   greps `should_prompt` for rate/ratio/sentiment/score words.
2. **Dismissal is real.** "Not now" snoozes a month AND records the milestone;
   "don't ask again" is permanent; a submitted review is never followed by
   another ask. The prompt reaches users two ways — the live broadcast and the
   flag on `/me` — and only one marked it shown, so the *dismissal* records the
   milestone rather than trusting the caller.
3. **Publishing needs consent AND admin approval**, and the display name is
   discarded outright without consent. `public()` never emits the user id or
   username. Deleting an account deletes its reviews.
4. **`aggregate()` covers published reviews only.** That number would feed
   schema.org; averaging private ones describes something no visitor can read,
   which is what structured-data penalties are for.

**Where to see them:** the `/admin` panel, "Reviews" section — rating, comment,
who wrote it, the name it would show as, and Publish/Unpublish/Delete. The
publish button only exists for reviews the user consented to; consent is not
overridable from the panel.

**That block contains no backslashes and no inline `onclick`, on purpose.**
ADMIN_HTML is a Python triple-quoted string, so a JS escape is eaten by Python
first: `onclick="rvApprove(\'ID\')"` reached the browser as `rvApprove('')`, a
SyntaxError that killed the entire script and left the section on "Loading..."
with nothing in the suite noticing. Buttons carry `data-` attributes and one
delegated listener reads them. `test_the_admin_reviews_script_actually_parses`
runs `node --check` on the extracted block — do the same for any new admin JS.

**Not built yet:** the landing-page testimonial section and the
`aggregateRating` JSON-LD that consumes `reviews.aggregate()`. Do not add the
markup before real approved reviews exist.

**Still the highest-leverage item and not a code task:** free profiles on
Trustpilot, G2, Capterra and Product Hunt. Those are what actually rank in
Google for SaaS; our own page never will.

## Crowd suggestions — clips the score never saw (2026-08-26)

**Why.** Clips went viral off channels we were watching and the bot missed
them. Every other path into the review queue runs through a score, and the
n=1001 calibration says the score is close to blind on virality (within-labeler
r = -0.060, within-account AUC 0.547). A path that never consults it is the
only way a missed moment can reach the user at all.

**The one substitution, and it is not negotiable by argument.** The obvious
build is "see viewers clipping, create our own clip of that moment". It cannot
work, and that was settled with data in Phase 0: Twitch takes a **median 167s
(p90 369s)** to make a viewer's clip visible in Helix, and Create Clip reaches
back only ~60-90s. The <45s bar for acting on this was written down BEFORE that
measurement precisely so it could not be rationalised afterwards, and it failed
by a factor of four. **So we create nothing — we surface the viewer's own
clip**, which is already a real Twitch clip with a slug, an embed URL and a
thumbnail. That is strictly better: it is the right 30 seconds because a human
framed it, latency stops mattering, it spends no Create Clip budget, and it
stays inside the compliance model (Twitch hosts it; we store metadata and an
embed URL, exactly as for our own clips). It is also what the VOD scanner
already does — `get_clips_for_vod` merges viewer clips as first-class moments
and badges them "N clipped it". This is that, running live.

**Cost: zero extra Helix calls.** `viewer_clips.poll_and_record` has polled
`/clips` every 90s per channel since Phase 0 for the learning log. The suggester
is a sink on that existing call (`on_rows`), and it deliberately receives EVERY
row rather than only new ones — the poll window (420s) is much wider than the
interval, so a clip returns on several polls and each return carries a fresher
view count for free.

**Shape** (`src/trigger/suggested_clips.py`): candidates ripen for
`SETTLE_SECS` (180) from first sighting, which is the "delay" the feature was
asked for — it buys corroboration (other viewers landing on the same moment)
and view counts. Clips within `CLUSTER_SECS` (45) are one moment by
single-linkage; the most-viewed member represents it, ties to the earliest.
Capped at `MAX_PER_HOUR` (6) per channel. Emitted moments are remembered **by
time, not just by slug** — otherwise a fourth viewer clipping the same play
three minutes later forms a fresh cluster and suggests it again.

**Two things that must not regress** (`tests/test_suggested_clips.py`, 42 tests,
16/16 mutants killed):

1. **The queue reserve.** Suggestions share the plan-capped pending queue with
   real clips and a full queue drops the NEWEST arrival, so unreserved they
   could be the reason a paid-for clip did not land.
   `_SUGGESTION_QUEUE_RESERVE = 0.5` in `stream_worker.py` keeps half the queue
   untouchable. A dropped suggestion also does NOT fire the "you missed a clip"
   upgrade prompt — nothing the user pays for was lost.

2. **They are inert to learning and telemetry.** `_is_grabbed` was renamed
   `_excluded_from_learning` and widened to cover them. The sharp edge is that
   the damage runs BACKWARDS: rejecting a suggestion would call
   `record_clip(approved=False)` and add +0.75 to the channel's trigger
   threshold — punishing the detector for a moment it never claimed, making it
   fire LESS on exactly the channel where the crowd is finding what it missed.
   They are also excluded from CAUGHT and from the public clip counter, because
   the keep rate published beside it already excludes them and counting at one
   end of a ratio only is worse than either. (The public keep rate was removed
   from the landing page on 2026-10-22; the exclusions stand.)

**UI.** Gold glow + "Suggested" badge, and the trigger badge is SUPPRESSED — a
suggestion carries `trigger_score` 0, so the unconditional badge rendered
"0% trigger", which reads as "the detector rated this worthless" on the one card
type that exists to carry moments it missed. The modal's "Why it fired" panel
likewise becomes "Why it is here" (sigKeys is a fixed list of four and would
otherwise draw four bars at 0%). The card credits the viewer by name: the clip
belongs to their Twitch account, not the streamer's.

**Not built, deliberately:** no per-user toggle (not asked for; the reserve and
the per-hour cap are the safety), and no plan gate — worth a decision if
suggestions turn out to be a Pro-shaped feature.

## Queued nice-to-haves

Discord webhook notifications on clip_ready (top retention idea), edit_url
"Extend to 60s" button, per-promo-code signup tracking in admin,
~~first-run onboarding flow~~ (shipped 2026-09-21, see "Onboarding: two
questions" above), "trial ending soon" notice for admin-granted trials,
streamer partnership (clips-first DM, free Pro + custom code + $5/paid
signup; target a 300–1,000 viewer streamer). Audio normalisation (no
`loudnorm`, no ducking under speech) is still open on the server renderer.

**Caption styling — done 2026-09-23** (owner: "bland black and white").
`graph.caption_filters()` is the one caption look, used by BOTH renderers
(`graph.py` and the live `render.py`): uppercase DejaVu Sans Bold at 88–100px,
black outline + drop shadow instead of a plate, every other cue in the
editor's amber (`CAP_ACCENT`, pinned equal by a test), wrapped onto up to
three centred lines rather than shrunk. drawtext does not wrap and does not
complain when a line runs off the frame, so sizes come from a per-character
width table measured from the real font; `tests/test_edit_graph.py` measures
every line of a real transcript with Pillow to prove they fit — an earlier
"average width" version failed that test on "WOW WOW WOW WOW". Still not
possible with drawtext: the editor's active-WORD highlight (one drawtext is
one colour). That needs the `ass` filter (libass) — check the box has it
with `ffmpeg -hide_banner -filters | grep -w ass` before building on it.

## drawtext escaping: ffmpeg parses a filtergraph TWICE (2026-09-22/23)

**Two live render failures in two days, both on a caption with an
apostrophe, both from escaping for only one of ffmpeg's two parse passes.**
The entry that stood here on 2026-09-22 described the first fix as correct
and claimed escaping `:` and `,` had never been needed. Both claims were
wrong; this replaces it.

A filtergraph is read twice, and each pass consumes one layer of quotes and
backslashes (`ffmpeg-filters(1)`, "Notes on filtergraph escaping"):

  1. the graph parser cuts out each filter's options — up to an unescaped
     `[ ] , ;`
  2. the filter's option parser cuts those into key=value pairs — up to an
     unescaped `:`

Both use `av_get_token`: outside quotes a backslash takes the next character
literally; `'...'` takes everything literally up to the next quote
(backslash included) and the quotes are dropped.

- **2026-09-22**, original code, `text='It\'s …'`: inside pass 1's quotes the
  backslash is literal, the quote closed early, the rest of the graph was
  garbage — "Filter not found". (Its `\:` and `\,` escapes WERE right: they
  pass through pass 1's quotes and are consumed by pass 2.)
- **2026-09-23**, the first fix, `text='I'\''M GONNA'` (close, escape,
  reopen): fine for pass 1, but it handed pass 2 a bare `'`, which opened a
  quote that swallowed every option after it — and a `:` in any caption hit
  pass 2 unescaped: "No option name near …", ffmpeg's EINVAL. The same prod
  run ALSO had the input-index bug below (`[34:a]` is in its graph), and its
  "Invalid argument" may have been either one — the script cut off the line
  that said which. Both were real; both are fixed.

**The fix** (`graph._esc`, now the only copy — `render.py` imports it): no
quotes around the text; escape for pass 2 (`\ ' :`), then escape that for
pass 1 (`\ ' [ ] , ;`). It reproduces the docs' worked example character for
character. `%` and `\` in speech are drawtext's own expansion layer and are
switched off with `expansion=none` rather than escaped.

**How it is tested now, and why that matters.** Both wrong fixes shipped with
a passing test, because each test pinned the exact string the fix produced —
which only proves the code does what its author believed. `tests/ffparse.py`
is a line-for-line port of both parsers (`av_get_token`, `get_key`); it reads
the docs' example exactly as the docs say, and reproduces BOTH prod failures
from the old code. Every drawtext the renderers build (captions, title,
cover, in `graph.py` and `render.py`) is run through it with a list of hostile
strings — apostrophes, colons, commas, brackets, `%`, backslashes — and must
come out as the original text with every option intact. **If you touch
drawtext, assert through `ffparse`, never against a literal string.**

**The sound effects read input 34 of a six-input command (2026-09-23).**
With escaping fixed, the next prod render failed with "Invalid file index 34
in filtergraph description". The caption loop added for the new caption look
reused the name `n` as its counter, and `n` was already the segment count the
sound effects are addressed by (`[n + j:a]`) — so after 34 captions they
pointed past the end of the inputs. No test combined captions WITH sound
effects. `test_every_input_the_graph_reads_is_one_the_command_opens` now
builds the command with 0, 1 and 34 captions plus effects and checks every
`[k:a]`/`[k:v]` against the actual number of `-i` inputs.

`scripts/edit_preview.py` also used to print the raw tail of ffmpeg's stderr,
which is mostly ffmpeg echoing the whole graph back — the line naming the
cause had scrolled off. It now prints the last 40 lines, each cut to 300
characters.

## Prod went down from an external change, recovered by the standard revert (2026-09-22)

A colleague connected their own Claude session to this GitHub repo and
made a change that broke the live site. What the change was does not
matter for this entry — the owner's instruction was "the change does not
matter I just need the site reverted back to its normal functionality" —
what matters is the recovery, because it is the standing answer to this
exact situation happening again:

    cd /opt/highlightz && git fetch origin && git reset --hard origin/claude/handoff-context-n4badl && systemctl restart highlightz

This is **safe to run any time something on prod looks broken and you
cannot yet explain why**, without further diagnosis first, because
`.gitignore` keeps `.env`, `/clips/` (all user data — clips, `users.json`,
profiles, everything `local_storage_path` owns) and `venv/` out of git
entirely. A hard reset can only ever touch tracked source code; it cannot
lose a secret, a user's video, or the database-of-JSON-files this product
runs on. It moves prod's working tree to exactly the tip of
`claude/handoff-context-n4badl` on GitHub — the same branch this whole
handoff assumes prod always deploys from — discarding any other change to
a tracked file, wherever that change came from. Confirmed recovered by a
clean `systemctl status` (no crash loop, no traceback) and the worker log
resuming normal per-channel activity (`profile_loaded`, `stream_found`,
`trigger_score`, `audio_meter_receiving_audio`) within seconds of the
restart.

**If a reset to this branch does NOT fix it**, the damage is outside
git's reach — a bad `.env` edit, a broken venv/dependency, a corrupted
data file, or the box/service itself in a bad state — and needs `systemctl
status --no-pager -l` plus `journalctl -u highlightz -n 100 --no-pager`
read for an actual traceback rather than another blind reset.

**For anyone else touching this repo, including another Claude session**:
this project has exactly one branch prod ever deploys from —
`claude/handoff-context-n4badl` — and the deploy command above is the only
sanctioned way code reaches prod. There is no PR-and-merge step in the
loop; a change lands by being pushed to that branch after the full test
suite is green, the same way every entry in this file describes. A tool
that defaults to opening a PR against `main`, or that has its own idea of
where to push, will not reach prod the way it expects to, and — as today
showed — a change made without reading this file first can reach prod in
a way nobody here intended. `main` is stale (two commits, from before this
project's real history) and is not what anything reads.


## /blog — making money clipping (2026-09-23)

Owner: "make a new tab on the landing page that is called blog … cover
everything related to making money while clipping … Take the top 5
clipping platforms … how highlightz can benefit the users … professional,
accurate and follows all the themes on the landing page … add pictures
and the logos … add in the different requirements for each … I need it to
be transparent for the user."

**Where it lives.** `src/dashboard/blog_content.py` holds every claim
(the /compare split); `blog_html.py` only lays it out, on
`tutorial_html.BASE_CSS`. Routes `/blog` and `/blog/{slug}` sit above the
`/{slug}` catch-all. `blog_content.paths()` is the one list the router
allowlist (`_OPEN_PATHS`), `_PAGE_SOURCE`, the sitemap and the tests read,
so adding an article is adding an `Article` — nothing else. An unknown slug
is a 404, not an empty page. "Blog" is on every copy of the bar and the
footer (landing, legal shell, /tutorial, /compare, /blog) and in /llms.txt.

**Pages.** Index + five articles: how clippers make money (overview and
a pay-per-1,000 chart), the five platforms, TikTok Creator Rewards,
YouTube/Shorts, finding streamer campaigns. The five platforms are Whop
Content Rewards (fit Strong), Vyro (Limited), Vues (Limited), Ssemble Clip
Rewards (Good), Clipify (Strong). "Fit" is how much Highlightz helps —
Limited where campaigns are mostly pre-recorded videos or brand briefs,
because Highlightz watches live streams.

**The transparency rules, all enforced in `tests/test_blog.py`:** every
platform answers the same eight `REQ_FIELDS` in the same order; an answer
no reachable source states is `NOT_PUBLISHED` and renders as a visible
"Not published" tag, never guessed; every profile and article shows its
sources and the date checked (`CHECKED_ON`); outbound links are
`rel="nofollow noopener"` and none are affiliate links; plan channel counts
come from `PLAN_LIMITS`; the editor/scheduler line follows
`compare_content._shipped()`; nothing describes how Highlight clips are
found.

**Sources.** The dev proxy blocks nearly every platform's site, so the
figures were gathered through search on 2026-09-23 — platforms' own pages
where their text was retrievable, independent guides otherwise. Several
2026 "best clipping platforms" guides are written by a competitor ranking
itself first; no figure rests on one of those alone. **Re-check the
rates and terms before any big push**; bump `CHECKED_ON` when you do.

**Logos — OPEN, needs the owner.** The dev box could not download any
brand's logo, and hand-drawing a company's mark is how a page ends up
showing a wrong one. Each platform shows a lettered tile until its official
file (from the brand's press kit) is put at
`src/dashboard/static/blog/logos/<slug>.svg|.png|.webp` — slugs `whop`,
`vyro`, `vues`, `ssemble`, `clipify`. The renderer picks it up on the next
restart; no code change. Pictures are real product screens already on the
landing page (`static/landing/tour-*.webp`) plus the HTML range chart.

**The bar got a tab wider.** With "Blog" the landing bar needs ~990px, so
its collapse point moved 940 → 1000 on the landing page, the legal shell
and `tutorial_html` (which /compare and /blog inherit);
`test_audit_fixes` holds the two copies equal. The pre-existing band where
the links wrap to two lines just above the collapse point is unchanged in
size (now ~1000–1120px, was ~940–1065px); the page's `--nav-h` measurement
absorbs it, as before.

Static page, no user state: nothing to broadcast, nothing for
`refetchAll()`. Pages are rendered per request, but the plan counts and the
release flag are read from settings, so deploy with the usual restart.

**Bar size on wide screens (2026-09-23, owner: "I want all of this to be
bigger … and the fonts bigger as well").** At `min-width:1360px` every
copy of the bar (landing, legal shell, `tutorial_html` → /compare, /blog)
switches to a larger size: 28px logo, 16px wordmark, 15px links (were
12px), 16px button with 12/24 padding. At that size it needs ~1320px, so
below 1360 it keeps the old size. Measured on all five page types at 1359,
1360, 1440, 1892: one line, no overflow. `test_audit_fixes` holds the
three copies identical.

**The pay chart's gridlines** were drawn per row with row padding between,
so each line was four broken pieces (owner: "the lines are wonky"). The
rows now carry no vertical padding and the track stretches to the row, so
the lines are continuous; on a phone the chart drops gridlines (labels sit
above each bar there) and keeps axis ticks.


## ONE CLIP, AND THE HOOK (2026-09-23) — owner's decision

Owner: "We keep the same concept we have with the general format but the one
thing we change is we add one manual step. We basically make the user pick
out a 5-10 second part of the clip that is either a hype moment or a
controversial part of the clip that we roll in the beginning of the clip as
a bait… duplicate that 5-10 second part, put it at the beginning, roll the
original clip from the start again. Make the same swoosh slide in transition
for this part as well and instead of combining clips just keep it only to
one clip."

**What the formula makes now** (`plan.build`):

    with a hook:   [slide in] HOOK 5-10s [slide + whoosh] WHOLE CLIP from 0 [slide out]
    without:       [slide in] WHOLE CLIP from 0 [slide out]

- **One clip, every mode.** `limits_for()` returns 1 for clipper and streamer.
  Stitching up to four clips to reach 62s is gone, and so is `_window` (the
  "keep the tail" trimmer): the clip plays whole, capped only at `MAX_MAIN_S`
  (170s, under Shorts' three minutes). `TARGET_S` still exists but no longer
  trims anything.
- **The hook is stored on the clip** as `clip["hook"] = {"start", "end"}` in
  the clip's own seconds. `plan.hook_window()` reads it and returns None for
  anything unusable (outside 5-10s, off the end, garbled); the clip still
  gets its edit without the opener.
- **`EditPlan.hook`** marks segment 0 as the hook. `valid()` holds the shape
  to exactly [hook, clip], same file, hook inside what the clip shows, 5-10s.
  The hook is the one segment allowed under `MIN_SEGMENT_S`.
- **Captions land on every copy of a line** (`llm_common._segments_showing`):
  a line inside the hook is captioned when the hook plays AND when the clip
  reaches it. Matching only the first copy — the old `_segment_for` — would
  have left the words off at the payoff. Cues are placed by overlap and
  clamped, so a hook picked mid-sentence still shows that line; a sliver
  under 0.3s at a cut is not flashed up.
- **A hook beats the model.** `builder.build` sends a hooked clip to the
  formula (`meta.reason = "the user picked a hook"`) without calling any
  provider: the user watched the clip, the model cannot. The model path is
  told "ONE segment, from ONE clip" and `coerce` walks to its first USABLE
  segment rather than slicing, so one bad entry cannot empty the plan.
- **Onboarding copy** no longer promises "just over a minute, stitched from
  your best clips" — both cards now say one clip per post, and nothing says
  the clipper/streamer answer changes the cut, because it no longer does.

**Try it on prod** (touches nothing a user sees):

    venv/bin/python scripts/edit_preview.py --list
    venv/bin/python scripts/edit_preview.py --clip <id> --hook 18-26 --captions

**NOT BUILT YET — the manual step itself.** There is no UI for a user to
pick a hook and no endpoint that stores one; today a hook exists only via
`--hook` on the preview script. And real Autopilot posts still go through
the old `render.py` (see "STILL NOT WIRED INTO AUTOPILOT" above), so none of
this reaches a user's post until `runner.py` calls the builder. Both are
waiting on the owner: where the picker lives, and whether Autopilot waits
for a hook or posts without one.

**Two facts the owner was told, once, when this shipped:** one clip plus a
hook is usually under a minute (a 30s clip with an 8s hook is 37.5s), so
most of these videos are not eligible for TikTok Creator Rewards, which pays
only for videos longer than one minute; and a replayed segment of the same
clip is not what TikTok's originality rule means by "adds new ideas" — it
will not by itself make a clip count as original.

**NO ZOOM (2026-09-23, same day, after the first hook render on prod).**
Owner: "there's a green line at the beginning and also it looks like it is
zoomed in for some reason you cant see the whole screen and the quality
dropped." Traced to `zoompan`, all three:
- the hook change had given the clip `drift`, which zooms to 1.2x across
  the whole clip — on a blur frame that crops the sides blur exists to keep;
- a 1.2x zoom is a 20% upscale, i.e. softer;
- zoompan crops at odd offsets while moving, which on 4:2:0 video leaves a
  green line at the frame edge — the hook's `punch` did that for 0.8s.
Every formula shot is now `zoom="none"`, and `coerce` forces "none" on a
model's shots too (prompt says so; a request for one is noted). zoompan is
out of the graph entirely for these plans, which also removes the filter
suspected in the OOM kill (exit -9) on the same render. The zoom machinery
in graph.py is still there and tested; nothing picks it. If a green line is
still there after this, it is NOT zoompan — the next suspect is the fast
seek (`-ss` before `-i`) landing mid-GOP in a capture file, since the hook
is now the first thing played and it starts mid-clip.

**THE GREEN LINE WAS AN FFMPEG BUG, NOT THE ZOOM (2026-09-23).** Removing
zoompan did not fix it; `scripts/edge_check.py` showed the source (1280x720,
Main, yuv420p) and the picture band's right edge clean, and the owner's
screenshot put the line at the LEFT edge of the very first frame (0:00,
otherwise black). Cause, confirmed in vf_xfade.c for 4.4, 6.1 (prod:
6.1.1-3ubuntu5) and 7.1: the slide transitions compute
`z = -progress * width; zz = zx % width + width * (zx < 0)`, and on a
transition's first frame progress is exactly 1 when the offset lands on a
frame, so z == -width and column 0 reads `xf0[width]` — one past the row,
into padding, which is green on YUV. It hit the first frame of every slide
(0s, the hook's join, the slide-out). Fix: every xfade offset starts HALF A
FRAME early (`graph.XFADE_LEAD`), so the first transition frame is already
1/60s in; the incoming stream is still placed on the same frame, so the
length, captions and sound do not move. `test_no_slide_ever_reads_past_the_
end_of_a_row` replays xfade's own frame arithmetic on every offset in the
graph. Do not "tidy" the offsets back to round numbers.

**IN THE APP FOR ADMINS (2026-09-23).** Owner: "I like the changes I want
this to be implemented to the admins right now so we can test it out.
Remember that we need that option to add the intro hook bait thing also."
- **Clip window → "Auto-edit · admin test" panel** (`AutoEditPanel` in
  aurora_html.py; admins only, clips with a file only). Its own small
  player of the clip file: play to the moment, "Hook starts here", pick
  5-10s, Preview, Save hook (or Remove hook). "Make auto-edit" renders into
  the LIBRARY and posts nothing; the finished 9:16 plays in the panel with
  a Download link.
- **Endpoints** (api.py, both admin-only AND owner-only — rendering a clip
  reads its file, and the Privacy Policy keeps that to the owning account):
  `POST /clips/{id}/hook` {start,end} | {clear:true}, validated 5-10s and
  inside the clip; `POST /clips/{id}/auto-edit` → 202, then
  `clip.auto_edit.status` rendering → ready {upload_id, seconds, hook,
  captions} | failed {error}. Every step broadcasts `clip_updated` (already
  handled for cards and the open window) plus `upload_added` on success.
  One render per clip (`_auto_edit_running`); a render cut off by a
  restart is marked failed at load (`_load_clips`), never left "rendering".
- **`src/autopilot/auto_edit.py`** is the preview script's pipeline as a
  function: ffprobe the real length → `builder.build` (hook honoured) →
  captions → `graph.build_command` → ffmpeg under render.py's shared
  one-render `_slot`. Timeout scales with the video (10x real time; 228s
  was measured for a 42.5s edit, so the flat 300s would kill a 70s one).
  Exit -9 is reported as out of memory.
- **Admins' Autopilot now renders this edit** (`runner.process_clip`,
  `auto_edit.uses_new_edit`); a hook saved before approving is used.
  Everyone else still gets `render.py`, untouched. To release it to Pro,
  widen `uses_new_edit` and the two `_own_clip_for_admin` gates — and put
  the realtime/panel copy through the same review as any public surface.
- Not verified with real ffmpeg in this container; the first in-app render
  on prod is the check. Watch `journalctl -u highlightz | grep auto_edit`.

**AUTO EDIT IS A STYLE IN THE CLIP EDITOR (2026-09-24).** Owner: "I want
there to be a selection here when I go to edit something called auto edit
and I want it to be what we were working on with the auto editor this whole
time. All i want the user to have to do is pick whether he wants the hook at
the beggining or not and then select what part of the clip he wants to put
there. Otherwise lets use the auto edit template I created."
- A sixth tile, **Auto Edit** (`TEMPLATES` entry `auto`, `server: true`),
  shown to ADMINS only (`autoEditOn` from UploadScreen; the tile list is
  `TEMPLATES.filter(t => !t.server || autoEditOn)`). Its `set` only makes the
  canvas PREVIEW look like the result (blurred 9:16, no browser effects).
- Choosing it replaces Title / Captions / More options with one decision
  (`AutoEditSide`): **No hook** or **Open on a hook** → "Hook starts here" at
  the playhead, 5-10s slider, Preview. Trim, title and browser effects are
  ignored: the template uses the whole video.
- Export becomes **Make auto-edit · 9:16 · Ns**: `POST /uploads/{id}/auto-edit`
  {hook|null, captions:true} renders the upload's file through
  `auto_edit.make_from` (same pipeline as the clip panel and admins'
  Autopilot) and saves `<name>-auto-edit-9x16.mp4` as a NEW upload; nothing
  is posted. The job is in memory (`_upload_edits`); the editor reads
  `GET /uploads/{id}/auto-edit` on open and on every reconnect (hz_refetch),
  and follows `upload_auto_edit` live (forwarded to hz_ws in ws.onmessage).
  A job lost to a restart shows "the server restarted. Make it again."
- To release it to Pro: drop the `_require_admin` calls in the two
  `/uploads/{id}/auto-edit` routes and pass `autoEditOn` for Pro in
  UploadScreen.

**THE EDITOR'S FILMSTRIP IS CUT ON THE SERVER (2026-09-24).** Owner: "The
bottom bar on the clip editor is just a black screen. Nothing renders I need
this fixed." The strip was drawn in the browser from a hidden `<video>`
(`buildThumbs`). Reproduced in Chromium with a real 58s 1280x720 MP4 (VP9 —
this Chromium has no H.264) it rendered correctly with and without range
requests and on a throttled link, so the black is not the network: the
uploads are H.264, a user's Chrome decodes that in hardware, and a
hardware-decoded frame from a video that is not in the document can reach
drawImage as black. The old code also filled black first and drew after a
1.5s timeout whether or not a frame had decoded.
- `GET /uploads/{id}/thumbs` (owner-scoped) → 16 data: URLs from
  `src/uploads/thumbs.py`: one ffmpeg run per frame, SEQUENTIAL (sixteen
  inputs in one process would be sixteen 1080p decoders on a 2 GB box),
  `-ss` before `-i`, cover-cropped to 128x72, cached as
  `<file>.thumbs.json` and deleted with the upload (`_drop_sidecars`).
- The editor asks the server first and falls back to `buildThumbs`, which
  now puts its video ON the page (invisible) and skips any tile whose frame
  has not decoded (`readyState < 2`) instead of painting it black.
- Not run with real ffmpeg here; the first editor open on prod is the check.

**PICKING THE HOOK IS DONE ON THE TIMELINE (2026-09-24).** Owner: "I need it
easier for the person to pick out the hook it is way too confusing right
now." The side-panel form (toggle, play to the moment, "Hook starts here",
length slider) is gone. Now:
- Choosing **Auto Edit** resets the trim to the whole video (the template
  ignores trim; Set start/Set end and the trim handles are hidden) and puts a
  pink **HOOK** box on the filmstrip, pre-placed around 60% in
  (`hookDefault`) — where a caught moment usually sits — so leaving it alone
  is already a sensible hook.
- Drag the box onto the moment (the preview follows its first frame); drag
  its right edge for the length (clamped 5-10s); letting go PLAYS the hook
  (`playHook`, stopped by `hookStop` in the draw loop).
- The side panel is two choices — **Start with a hook** / **Just the clip**
  — two numbered steps, a Play hook button and 5s / 8s / 10s.
Tested in Chromium on a real 58s MP4: placed at 30.8s, dragged to 13.6s
(played on release), stretched to 10s, 5s button, Just the clip removes it.

**WATCH, THEN PICK (2026-09-24).** Owner: "I need the user to be able to play
the video while selecting the hook so they can see where to place it."
Playback worked, but every touch on the strip paused it and left it paused.
Now the Auto Edit panel has **Play video / Pause** and **Hook here** side by
side: Hook here drops the pink box at the playhead, one second early (people
press a beat after the moment), WITHOUT pausing. In Auto Edit a click or
scrub on the strip resumes playback when the finger lifts
(`resumeAfterDrag`; other styles still pause, unchanged). Dragging the box
still plays the hook on release. Driven in Chromium: Hook here at 0:04.0 →
hook 0:03.1-0:11.0 while playing; clicking the strip at 85% kept playing.

## Connected posting accounts: admin list and the user's own (2026-09-28)

Owner: "a way to see what tiktok account is connected for all users inside
the admin page as well as instagrams … I also want the user to be able to see
all their stored accounts inside their settings."

- **Admin → Accounts tab** (`GET /admin/connections`, admin only). One row per
  user per platform: user (resolved to a name), platform, connected-as handle,
  since, and Working / Needs reconnect. A header line counts each platform,
  built from the provider registry, so Instagram (and anything added later)
  appears with no change here. Built from `Connection.public()`, which has no
  token field; `test_connected_accounts` pins that no token string reaches the
  response. The admin page has no WebSocket, so the panel re-reads on open, on
  window focus, and every 20s while it is the panel on screen.
- **Account → Profile & Platforms card** (moved here from Settings the same day;
  owner: "I want the tiktok to be here instead. This is the account overview"):
  TikTok, Instagram and YouTube rows under Twitch and Kick, same row shape —
  brand tile, name, @handle, ✓ Connected — with Disconnect, and Reconnect when
  the platform refused the login. It reads the App's `connections` state, which
  `publish_connections_changed` and `refetchAll` already keep current (connect,
  disconnect, poster finding a dead token, socket reconnect). Shown only where
  the Scheduler is (`uploadsOn`) — /publish/connections is 503 for everyone but
  admins while UPLOADS_ENABLED is false. Settings no longer has this card
  (pinned by `test_connected_accounts`).
- Not built: an admin "disconnect this user" button. Admins can see accounts,
  not act on them; add it only if a real need shows up.

**TikTok showed as "@TikTok" (2026-09-28).** The connection worked but stored its
own placeholder as the account name: `_user` asked for `username`, a
user.info.profile field, and the app only requests user.info.basic, so TikTok
returned an error and no user. Now the lookup asks for basic-scope fields only
and falls back to creator_info (`creator_nickname` / `creator_username`, which
the video.publish scope returns). This is inferred from TikTok's documented
scopes and the symptom, not yet confirmed against a live response — the
production check is the one in the message below. **A connection made before the
fix keeps the placeholder name until the user disconnects and connects again.**
The Account screen shows the name as stored (no invented "@").

## Post now: one step, from the Scheduler and the Clip Library (2026-09-28)

Owner: "I have no post now button make that a thing in the scheduler and also
make it a thing in the clip library. Make sure there is the option to have it
post to tiktok or instagram."

Why there was none: the only Post now was inside a queued item's drawer, and it
was hidden until an account was picked AND connected on that card. A clip that
had never been queued had no way to be posted.

- `POST /publish/post-now {clip_id | upload_id, platforms, caption}` does the
  whole path: `_clip_into_library` (same function as Edit and the Scheduler),
  make or reuse the queue item, start posting in the background. Pro/admin gate
  like the rest of /publish.
- **Posts only to the platforms named.** Nothing is pre-ticked in the dialog,
  and a platform that is not connected (or has a dead login) is refused by name
  with a 400 rather than skipped. A queue card that is scheduled for some OTHER
  platform is not reused (the poster posts every connected platform on a card,
  so reusing it would post there too); the clip gets its own card. A platform
  that already took the clip is never posted to twice (409 if all of them did).
- Frontend: `PostNowDialog` (TikTok, Instagram, YouTube chips; connected ones
  tick, the rest say Connect / Reconnect / Not set up; caption; fit warnings;
  result follows the App's live `queue` over `schedule_added/updated`, no poll).
  Entry points: a **Post** button on Clip Library cards, **Post now** in the clip
  popup, **Post a clip now** on the Scheduler (opens the clip picker first), and
  the queue drawer's **Post now** is now always shown (disabled, with the reason,
  when nothing is ticked/connected).
- Posts the clip as caught: 1280x720, so the card warns that TikTok/Reels expect
  9:16. Vertical means Edit first. Instagram shows "Not set up" until
  INSTAGRAM_APP_ID / INSTAGRAM_APP_SECRET are on the server.

## Autopilot gets its own tab; Auto Edit gets settings; the hook picker is gone (2026-09-28)

Owner: "Autopilot has no spot that it sits in … where people can activate it
and it will pull the clips that you already have accepted and start going
through them, auto editing and adding them to the scheduler. Also I need the
auto edit to have its own settings spot … choose what template … or just use
the suggested one. Also remove the hook part from the current suggested auto
editor tab because I want it to be fully auto after a user accepts a clip."

- **Autopilot nav tab** (`AutopilotScreen`, replaces the `AutopilotCard` that sat
  inside the Scheduler; the Scheduler keeps a one-line "Autopilot is on/off ·
  Open Autopilot"). Two sections behind a segmented control: **Autopilot** (the
  switch, four live counts — accepted/waiting, editing now, in the Scheduler,
  need attention — a progress bar, Post to / When / Caption, and a "what it is
  doing" list) and **Auto Edit settings**.
- **Switching it ON goes through the accepted clips.** `PUT /autopilot` kicks
  `runner.run_now(uid, force=False)` on the off→on edge only (saving a setting
  while on does not restart it). It renders one clip at a time; each step reaches
  the tab as that clip's own `clip_updated`, and the counts are read off the
  App's `clips` state — nothing to refresh. `force=False` re-reads the setting
  before every clip, so switching it OFF mid-pass stops it after the clip in
  hand; a per-user guard (`_backlogs`) stops two passes overlapping. The window
  is now 30 days (was 7) and the cap 25 (was 10). The "Go through my accepted
  clips now" button is the same pass with force=True.
- **Auto Edit template** (`autopilot.edit_template`: `suggested` | `fill` |
  `clean`, default `suggested`), applied by `auto_edit.apply_template` using only
  the renderer's own knobs: `fill` sets framing to fill (crop to the vertical
  frame); `clean` drops the slides and the whoosh; `suggested` changes nothing.
  Title-on-video and auto-captions are set here too and now reach the render
  (the title was ignored on the plan-based path before). The template also drives
  the Clip Editor's Auto Edit button and the clip popup's "Make auto-edit".
- **Admin only, as decided:** the plan-based edit (and so the template choice)
  is still admin-only while testing. Non-admin Pro accounts see the old four
  styles under Auto Edit settings and keep the legacy renderer.
- **The hook picker is removed** from the Clip Editor's Auto Edit (no pink box,
  no Hook here / Play hook, no "how should it start"; the side panel asks for
  nothing) and from the clip popup's panel. `auto_edit.make` also ignores any
  hook saved on a clip earlier. The backend still ACCEPTS a hook
  (`POST /clips/{id}/hook`, and `hook` on `/uploads/{id}/auto-edit`) so the
  capability is not lost, but nothing in the app sends one.
- While UPLOADS_ENABLED is off a regular user sees "Autopilot is coming soon"
  instead of an endless loading state (`/autopilot` is 503 for them).

**Layout pass (2026-09-28, same day; owner: "make this look prettier. This setup is clunky and confusing").**
Same behaviour, new arrangement: one status card (name + On/Off/Working pill, one
plain sentence, the switch, and a three-step flow Accepted → Being edited → In the
Scheduler with a progress bar), then a numbered Setup card (1 where, 2 when as
three described options, 3 caption with insert chips and a "how it will read"
preview) beside an Activity card. Content is centred at 1080px and stacks on a
phone. The caption preview is done in the browser from the newest accepted clip
using `[{]title[}]`-style patterns (the page is a Python string: no backslashes).

## The TikTok posting screen for the audit (2026-09-29)

TikTok's Direct Post rules (checked against their content-sharing guidelines via
search, 2026-09-29 — the developer site itself is blocked from the dev box)
require the posting screen to show the creator, a preview, a visibility choice
with NO default drawn from `creator_info.privacy_level_options`, comment/duet/
stitch OFF until ticked (greyed out when the creator switched them off in
TikTok), a commercial-content switch that starts OFF with "Your brand" /
"Branded content" (post disabled if on with neither; "Only me" disabled for
branded content), and the music-usage declaration above Post.

- **Where:** the Post now dialog. Ticking TikTok opens a TikTok section: "Posting
  as <name> (@handle)", a preview of the clip, Who can view this video (Select…),
  Allow people to (Comment / Duet / Stitch), Disclose commercial content, the
  declaration (Music Usage Confirmation, plus the Branded Content Policy when
  Branded content is ticked), and Post now stays disabled with the reason until
  the choices are made. After posting it says TikTok can take a few minutes.
- **Backend:** `GET /publish/tiktok/creator` (name, @handle, avatar, offered
  visibilities, disabled interactions, max duration, and `audited`);
  `POST /publish/post-now` takes `options.tiktok` and REFUSES a TikTok post
  without the person's choices and consent. The choices are stored per platform
  on the queue item (`Item.options`) and the provider follows them
  (`_post_info`: an interaction is on only if ticked AND not disabled by the
  creator; `brand_organic_toggle` / `brand_content_toggle` when declared).
- **Still private until the audit:** unaudited, the provider forces SELF_ONLY
  whatever was picked, and the screen says so. Branded content is refused
  until audited (it cannot be private), rather than failing at TikTok.
- **NOT changed: Autopilot.** It sends no options, so it keeps the earlier
  behaviour (the creator's own switches decide; privacy per `choose_privacy`).
  TikTok expects the person to review and agree to each post, so fully
  automatic TikTok posting is unlikely to pass the audit. The owner has not yet
  decided whether Autopilot's TikTok posts should wait for a one-click
  confirmation ("Ready to post"). That decision is still open.
- Unverified until run against TikTok: the field names `brand_organic_toggle` /
  `brand_content_toggle` are from TikTok's Direct Post reference as I recall it,
  not seen live. Sandbox posts never set them (unaudited, and only when the
  person declares commercial content).

## Autopilot captions: no silent "no words", and the preset (2026-09-29)

Owner: "The auto captions are being held up and it is stuck. No words are coming
out. Also make the auto pilot format that I want as the preset have the auto
captions on the bottom of the screen and not the top."

**What the code shows (not yet confirmed on prod):**
- Captions are drawn at 78% of the frame height (`graph.CAPTION_Y`), i.e. the
  BOTTOM; the clip TITLE is drawn at 12%, the top. Since 2026-09-28 the title was
  passed into the plan-based edit and the legacy `title` switch defaults ON, so
  every Autopilot video got the title at the top. The words at the top were
  probably that, not captions. The plan-based edit now has its own switches:
  `edit_captions` (default ON) and `edit_title` (default OFF); the legacy
  `captions`/`title` are untouched and only drive the old renderer.
- `settings.captions_enabled` defaults to False. With it off, an Autopilot edit
  had no captions and nothing said so ("no words"). The wait for the ONE
  process-wide transcription slot also had no limit of its own.
- **Now:** `auto_edit._transcript` returns the reason when there are no captions
  (server flag off / failed / timed out / no speech) and the caption step has its
  own ceiling (`captions_timeout_s` + 90s) after which the edit carries on
  without captions and says so. The runner marks each stage on the clip
  (`autopilot.stage` = captions | render) so the Activity list reads "Writing
  captions…" / "Rendering…", and the reason lands on the finished clip as
  `autopilot.note` (also on the manual Auto Edit results). The Auto Edit
  settings show a warning when the server has captions off.

**To confirm on prod:** `grep -E "^CAPTIONS_" /opt/highlightz/.env`, then
`venv/bin/python -m src.captions.transcribe --selftest`, then
`journalctl -u highlightz --since "1 hour ago" | grep -i -E "caption|whisper"`.

**Clips left on "Editing…" after a restart (2026-09-29).** `_load_clips` reset a
stuck `auto_edit` render after a restart but not a stuck `autopilot` one, and a
pass skipped anything on "rendering", so a clip Autopilot was editing when the
process stopped (deploy, crash, OOM kill) stayed on "Editing…" forever and the
counts never drained. On load it is now `failed` ("Interrupted by a server
restart…"), and a pass also retakes a "rendering" clip older than
`STALE_RENDER_S` (45 min). A pass does NOT resume by itself after a restart on
purpose: a render that gets the service OOM-killed would loop. After a deploy,
press "Go through my accepted clips now". The cause of the overnight hang itself
is not established — see the prod checks given to the owner.

**Prod findings, 2026-09-29 (owner ran Autopilot overnight).** Server healthy
(load 0.03, 3.2 GB free, no OOM, no busy process). The service had restarted
~9h40m earlier (a deploy); one clip sat on `rendering` for 617 minutes (started
03:01, the restart came before it finished) and 54 approved clips had no
autopilot record: the pass runs in memory, so the restart ended it. Not a hung
renderer. Fixed: the load-time reset above, and `run_now` now works in batches
of 25 until nothing is left (max 10 batches; failed clips are retried only in the
first batch and no clip is taken twice in a pass). Two `Exception Group
Traceback` lines at 06:33 and 13:08 in the journal are not explained yet.

**"Response content shorter than Content-Length" (2026-09-29).** Two
`Exception in ASGI application` tracebacks in the prod journal (06:33:41 and
13:08:25), each ending `RuntimeError: Response content shorter than
Content-Length` in uvicorn's `send`, with no route in either. That error means a
file being served (FileResponse measures it first) got SHORTER before it was
sent — a clip or upload re-written, or the admin preview file replaced. One
request each time, no other effect. Not yet attributed to a route:
`RequestFailureLogMiddleware` (outermost ASGI wrapper) now logs
`request_failed method path error` and re-raises, with a signed /media path
redacted, so the next occurrence names the file route. Look for it with
`journalctl -u highlightz | grep request_failed`. Possibly related to the earlier
"Kick clip stays black" report (a capture file still being written).

## Clear Autopilot and X clips out (2026-09-29)

Owner: "a way to basically clear the autopilot so a user can x out clips they
changed their mind about and clear the queue fully."

- **Autopilot → Activity** now lists what it has touched AND every accepted clip
  still waiting its turn, each with an **✕** (removed clips show **Add back**), and
  the hero has **Clear queue** with a confirmation that says how many clips it will
  clear. "Show all" expands the list (up to 80).
- **`autopilot.status = "skipped"`** is the removal record; a pass, an approval
  and "Go through my accepted clips now" all leave it alone.
- `POST /autopilot/clips/{id}/remove` | `/restore` | `POST /autopilot/clear`
  (owner-only, Pro gate). Removing a clip: waiting → marked skipped; being edited →
  the render in hand runs to its end and its result is thrown away, never saved or
  scheduled (`runner._cancelled`, only when it is really in flight in this
  process); already in the Scheduler → the queued post AND the rendered file
  (which holds upload quota) are deleted. **A clip that has posted, or is posting,
  is never touched** (409 on the single remove; `kept_posted` in the clear count).
- **Clear queue** takes everything unfinished: waiting clips a pass would have taken
  (in the 30-day window with a file), the one being edited, failures, and every
  queued Autopilot post that has not gone out. It stops a pass that is mid-way
  (`runner._stops`) and leaves Autopilot on or off as it was.
- Realtime: each change is that clip's own `clip_updated`, plus `schedule_removed`
  / `upload_removed`; the screen reads the App's `clips` and `queue` state, so the
  posted/posting state follows the poster with no refresh.

## Clip Editor page, restyled like Autopilot (2026-09-29)

Owner: "make the clip editor look better like we did with the auto pilot page"
(both the page and the editing window; the page first). Same behaviour and class
names (so the contract tests still hold): a centred 1080px column; a toolbar card
(clip count + How it works + Add a clip) instead of a second "Clip Editor"
heading; a real drop target; clip cards with a hover, larger titles and a small
tag ("Edited" for an Autopilot/auto-edit render, "From a clip" for a caught clip);
storage as its own labelled strip. Scoped under `.edp` so nothing else moves.

**Editing window, restyled (2026-09-29).** Same controls and behaviour; look and
spacing only, appended as one CSS block after `.ed-note` and one JSX wrapper. A
calmer shell (24px radius, faint brand gradient), a header with a gradient icon
tile and a real title block, the transport + filmstrip + readout grouped in one
`.ed-strip` card, a wider side panel (380px) whose headings and cards all start
at the same edge (Style used to sit 16px left of Title and Captions), larger
style tiles, and the phone layout (the original 860px block, which still wins
where it must) unchanged. Not screenshot-checked: the sections inside "More
options" (Trim/Frame/Text/Effects/Captions) — they share the restyled classes but
were not opened in the browser check.

## TikTok is never automatic (2026-09-30) — decision made for the audit submission

**Superseded in part 2026-12-31:** a clip can be SCHEDULED to TikTok once its owner has
made TikTok's choices on it; see "TikTok can be scheduled" at the end. Autopilot still never
posts there, and nothing goes there without those choices.

TikTok's Direct Post rules put the choices (who can view, interactions, the
commercial-content disclosure, the music-usage agreement) on the person for each
post, and the submission says nothing is posted until they press Post. That was
untrue while Autopilot and the Scheduler could post to TikTok on their own, so:

- `poster.auto_platforms` skips TikTok unless the item carries the person's own
  choices (`options["tiktok"]`, set only by `POST /publish/post-now`). This is the
  single choke point for the due-time worker, retries, Post now on a queue card
  and Autopilot.
- `autopilot.AUTO_PLATFORMS = ("youtube", "instagram")`; `normalize` cleans old
  configs; the Autopilot screen shows no TikTok chip, with a hint pointing to the
  clip's Post button. The Scheduler drawer never tags TikTok "Auto".
- A TikTok card in the Scheduler still gets the "time to post" nudge (it counts as
  a manual platform); the person posts it from the clip's Post button.
- The owner was asked twice whether Autopilot's TikTok posts should wait for one
  confirmation click and never answered; the conservative option was chosen. A
  later "Ready to post" one-click flow is the way to bring it back if wanted.
- Submission answers: `docs/tiktok-submission.md`.

Blast radius: only TikTok; YouTube/Instagram paths untouched. Verified: full suite,
JSX parse.

## Autopilot keeps itself going: sweeper, fetch, resume, early stop (2026-09-30)

Owner: "I just need the auto pilot to work." Prod probe: the owner's account had
Autopilot ON with 21 accepted clips and no Autopilot record (25 of the 70
such clips box-wide had files; the rest had none). Autopilot only ran on events
(approval, file arriving, switch on, button), so anything missed (a deploy
restart mid-pass, a clip approved before its file existed) sat forever.

- `runner.sweep_task` (started in `src/main.py`) runs `sweep_once` every 120 s:
  for every account with Autopilot on and the uploads entitlement, it starts
  `run_now(force=False, retry_failed=False)` if there is work and no pass is
  running. Failed clips are not retried by it (the button still does).
- Accepted clips with no file get `api._start_fetch` (3 per sweep, once an hour
  per clip); a fetched file lands via `on_clip_file_ready` → `maybe_run`.
- A clip mid-edit at restart is resumed (record cleared) up to twice
  (`autopilot_resumes`), then failed with the reason, so an OOM clip can't loop.
- A clip removed mid-edit stops at the next stage instead of rendering.
- Journal: `autopilot_pass_started` / `autopilot_pass_done` /
  `autopilot_fetching_files` / `autopilot_removed_mid_edit`.

Blast radius: Autopilot only; realtime unchanged (process_clip still
broadcasts clip_updated at each step). Verified: full suite, JSX parse.

**Post now stuck on "Starting…" (2026-09-30).** `on_clip_file_ready` AWAITED
`maybe_run_by_id`, so any caller that had to fetch a clip's video (Post now,
Edit, Schedule via `_clip_into_library`, and the capture worker) waited for
Autopilot's entire edit of that clip, queued behind the sweeper's backlog for the
one render slot. Now kicked in the background (`runner.kick`, which holds the task
and logs a crash). Test proves the hook returns within 1 s with a stuck edit (it
fails on the old code).

## Personal discount offers (2026-09-30)

Owner: offer one heavy free user code CLIPPER (25% off the first month), claimable
on their next visit, straight into checkout.

- Admin: Users > Details > **Discount offer**: Stripe code + the words shown
  ("25% off your first month") + plan. `POST/DELETE /admin/users/{id}/offer`.
- Stored on the user as `offer` {code, plan, headline, created_at, claimed_at,
  dismissed_at}. `users.offer_for` hides it once dismissed or when they already
  pay (a paying account must not be sent into a second checkout).
- User: `/me.offer` → `OfferModal` (after announcements/onboarding). **Claim it**
  → `/billing/checkout?plan=…&offer=1`, which pre-applies the code ONLY when it
  is that account's own offer; **Not now** → `POST /offer/dismiss`.
- Stripe: `create_checkout_url(promo_code=)` looks up the active Promotion Code
  by name and sends `discounts` (dropping `allow_promotion_codes`, which Stripe
  refuses alongside it). Not found → the ordinary code box, never a dead end.
  **The code must exist in Stripe**: Coupon 25% off, Duration "Once", with a
  Promotion Code named CLIPPER. Not verified against live Stripe from here.
- Realtime: `offer_changed` (set, remove, dismiss) → the user's tabs re-read /me;
  /me is in refetchAll.

## Auto Edit: no whoosh, no slide in/out, no end fades (2026-09-30)

Owner: "get rid of the swoosh sound affect and the transition in at the
beginning and end of the auto pilot editor format preset." `auto_edit.apply_template`
now clears `slide_in`, `slide_out`, `sfx` and the new `EditPlan.edge_fades` on
EVERY plan (any builder), so the video starts on its first frame and ends on its
last. Templates are Suggested (blur) and Fill; "clean" existed only to drop the
slides and whoosh, so it is gone and a saved "clean" normalises to "suggested".
`plan.build` still sets the slides (the flags are cleared after), and other
callers of the graph keep their fades via `edge_fades=True` by default.
Verified: filter-graph tests (no slideleft/fade/whoosh), full suite, JSX. Not
render-checked here (no ffmpeg in the dev container).

**Render break from the above, fixed the same day.** With no whoosh, a one-clip
plan's audio label stayed `0:a` and `build_command` mapped `[0:a]`, which ffmpeg
reads as a filter output ("Output with label '0:a' does not exist"). Every
Autopilot render failed. `build_filtergraph` now ends the audio on `[aout]` via
`anull` when it is still a raw input. Test fails on the old code. Clips that
failed in between are retried by "Go through my accepted clips now" (the sweeper
does not retry failures).

## Retry for failed Autopilot edits (2026-09-30)

Owner: "add retry button for failed auto pilot edits". Each failed row in the
Autopilot tab's activity list has **Retry** (`POST /autopilot/clips/{id}/retry`,
409 unless it failed; runs even with Autopilot off, in the background), and the
failure banner has **Retry all** (`POST /autopilot/retry-failed`: clears this
user's failures and starts a pass). Progress is the usual clip_updated. Also:
"Add back" (`restore_clip`) no longer awaits the edit inside the request.

**Captions a bit smaller (2026-09-30).** Owner: "make the auto captions a tiny bit
smaller". `graph.CAPTION_MAX_PX` 100 → 88 and `CAPTION_SPLIT_BELOW` 88 → 77 (same
ratio, so wrapping behaves as before, just ~12% smaller). Auto Edit / Autopilot
renders only; the browser editor's own caption size is unchanged.

## Capture restarts back off; playback tokens never logged (2026-09-30)

From the audit of the prod journal: a Kick channel (`gymskin`) whose playback URL
answered 403 had its clip recorder AND audio meter restarted every ~20s forever
(15s delay + 5s monitor tick, no backoff), each launch a fresh streamlink +
ffmpeg on the 1-vCPU box, and each failure logging the signed playback URL with
its `token=`.

- `src/ingestion/restart.py`: `Backoff` — a pipeline that ran ≥60s and then
  died restarts after 15s every time (a live stream's blip recovers exactly as
  before); one that dies within 60s of launch doubles its wait each time,
  15 → 30 → 60 → 120 → 240 → 300s cap. `redact()` replaces token/sig/auth-style
  query values in logged lines, keeping host and path.
- Both `clip_recorder` and `audio_meter` use it; restarts log
  `*_restarting` with `delay` and `failures_in_a_row`.

Blast radius: only pipelines that keep dying within a minute of starting wait
longer. The worker runs these only while it thinks the channel is live and its
60s liveness check still ends the session when the broadcast ends; a flaky
stream that never stays up 60s now retries up to every 5 min instead of 3×/min.
Not verified on prod: WHY gymskin's stream is refused (reported live by one
Kick endpoint, "not live" by the viewer poll). Verified: new tests, full suite.

## Upgrade prompts offer Starter where Starter is the answer (2026-09-30)

Owner: "fix the starter upgrade prompts". Re-audited first: the stream-limit
refusal, the queue-full banner (`next_plan`) and the Account "Want more?" row
already named Starter, and the four "Upgrade to Pro — $25/month" cards guard
Pro-ONLY features (VOD, Clip Editor, Scheduler, Autopilot), where Pro is right.
Fixed what was still Pro-only or vague:
- the weekly keep-limit refusal now names the next plan (`_library_upgrade_hint`,
  numbers from PLAN_LIMITS): free → Starter 100/wk and Pro unlimited; Starter → Pro;
- at the weekly wall the Clip Review toolbar shows **See plans** → /billing/paywall;
- the comped-trial banner's **Subscribe** goes to /billing/paywall (both plans)
  instead of straight to Pro checkout.

**Settings: the Clip Editor switch only for accounts that have it (2026-09-30).**
"Send approved clips to the Clip Editor" is shown only when `canEditor` (the
client copy of `_require_upload_access`: plan_limits.uploads AND (features.uploads
OR is_admin)). Browser-checked with UPLOADS_ENABLED=false: hidden for free and
Pro, shown for admin. The server already skipped the copy for these accounts;
this only stops showing them a switch that did nothing.

**No posting requests from accounts that cannot post (2026-09-30).** refetchAll
used to fetch /publish/platforms, /publish/schedule, /publish/connections and
/autopilot for every tab; all four refuse (503/403) unless the account can use
posting, so each non-admin load and reconnect made four failing requests. Now
`refetchPublishing()` loads them, called from refetchAll's /me reply only when
`canPublishFor(me)` (one shared helper, the client copy of
`_require_upload_access`; Settings uses it too), plus an effect for access that
arrives mid-session. Realtime contract kept: an account that can post re-syncs
all four on every reconnect. Browser-checked (UPLOADS_ENABLED=false): free and
Pro make zero failing requests; admin loads the four once each, all 200.

**Autopilot "coming soon" uses the shared page (2026-09-30).** The held-back
Autopilot tab was a small card whose icon sat left of centred text; it is now
`UnderConstruction` (theme violet, new `icon` prop = zap), matching the Clip
Editor's. Browser-checked at 1366 and 390 px, no overflow, no errors. Noted, not
changed: the Scheduler has no coming-soon page; Pro users see the full calendar
with a "Clip Editor is switched off" warning.

**Scheduler "coming soon" page (2026-09-30).** While UPLOADS_ENABLED is off the
Scheduler tab is now the shared `UnderConstruction` page (clock icon), before the
Pro gate as the Clip Editor's and Autopilot's are — Pro users used to get the full
calendar, a warning bar and an "Add a clip" that could only fail. The now
unreachable "Clip Editor is switched off" warning was removed. Admins still get
the real Scheduler. Browser-checked: pro (desktop + phone) and free see the page,
admin sees the calendar, no overflow, no errors.

## Public wording: posting tense and TikTok (2026-09-30)

Owner: "fix the tutorial and landing page wording". Two kinds of fix:
- **Tense while posting is held back** (UPLOADS_ENABLED off): the landing
  "Pick a time" card says "will post"; the tutorial FAQ no longer points at a
  posting queue or Autopilot (download and post it yourself); the Kick FAQ ends
  at "plays in the Clip Library, ready to download". Each renders the live copy
  once the flag is on.
- **TikTok is never automatic**, so no page may say the Scheduler posts to
  "YouTube, TikTok and Instagram": landing cards/sub/FAQ, the compare row (now
  "Auto-posts to Shorts and Reels", note says TikTok is one press), compare's
  "We stop at the clip" (kept only while held back; a TikTok-specific point once
  shipped), and the in-app Scheduler Pro card. Guard: tests/test_tiktok_claims.py
  renders the public pages with the flag off AND on.
Not changed (legal text, owner's call): the Privacy Policy says posting tokens
"upload clips you schedule", which for TikTok is "clips you post".

**Privacy Policy: connected posting accounts (2026-09-30).** Was "tokens that
authorize the Service to upload clips you schedule" (and "connect … in the
Scheduler"). Now: connected from the Account page; uploads happen only when you
post, or for YouTube/Instagram when you schedule or switch on Autopilot; a TikTok
post only when you press Post with the settings you choose; TikTok profile picture
and posting options are read when the posting screen opens and the picture is not
stored (Connection has no avatar field). All three legal documents are dated
together (tests/test_legal_pages_match_the_code.py), so Terms, Privacy and Cookies
now all read September 30, 2026.

## Housekeeping: pinned dependencies and CI (2026-09-30)

Closes two items from "July 2026 audit — remaining open items".
- `requirements.txt`: every package pinned (`==`) to the version the full suite
  passes on. `requirements.lock`: the whole installed closure (109 packages),
  verified to equal what `pip install -r requirements.lock` resolves in a clean
  install (dry-run report). `anthropic==1.10.0` was installed in dev for this and
  the suite passes with it present.
- `.github/workflows/tests.yml`: on every push and PR, Python 3.11, installs the
  lock, `npm ci` (Playwright browser download skipped), `node scripts/check_jsx.js`,
  `python -m pytest -q`. It deploys nothing. The suite passes in a clean env
  (`env -i`), so CI needs no secrets.
- Guard: tests/test_dependencies_pinned.py.
- Not verified: the droplet's installed versions. Deploys don't run pip, so prod
  keeps what it has until someone runs `venv/bin/pip install -r requirements.lock`.

**Correction, same day: the pins are PRODUCTION's, not the dev box's.** The first
lock (0ca27a0) was the dev container's installed set on Python 3.11; a dry-run on
the droplet (Python 3.12.3) showed it would change ~70 packages, several of them
downgrades of Debian-shipped versions. It was never installed there. Now:
- `requirements.lock` = the droplet's `pip freeze` (122 lines, incl. a few unused
  leftovers like aioredis/rq/twitchAPI, kept so a reinstall reproduces prod).
- `requirements.txt` pinned to those versions; `requirements-test.txt` holds
  test-only Pillow==12.3.0 (prod has no PIL).
- CI runs Python 3.12 and installs lock + test file. Verified: a clean 3.12
  resolution of those two files is exactly the freeze plus Pillow; the full suite
  (3501) passes on that exact set under 3.12 and on the dev 3.11 set.
- Nothing needs installing on the droplet: the lock IS what it runs.

## Campaigns: the clipping marketplace, admin-only for now (2026-09-30)

Owner: "make an admin only section and start to work on the marketplace … see
all the campaigns that are going to be ran … the dates, the rules, the streamers
… prize pool and how we are distributing the money (how many winners and how we
are grading it) … connected to posting … post straight to instagram or tiktok and
already have it using the correct rules (like hashtags needed or certain caption)
… inside the admin page we can create new campaigns … add a picture and insert all
the rules".

- **Store** `src/campaigns/__init__.py`: campaigns.json + one picture each in
  campaign_images/ (PNG/JPEG/WebP sniffed from bytes, ≤5 MB). Fields: title,
  summary, rules (plain text, line breaks kept), start/end, streamers
  (Twitch/Kick name → URL), prize_pool + payouts (one per winner; may not exceed
  the pool), judging (top_clip_views / best_n_views / best_n_engagement / custom +
  N + note), platforms, hashtags, mentions, caption_template ({title},
  {streamer}), published. Status (upcoming/live/ended) is derived from the clock.
- **Visibility**: `CAMPAIGNS_ENABLED` (default false). Admins always see the
  Campaigns tab, drafts included (marked). With the flag on, everyone signed in
  sees published campaigns only. `/me.features.campaigns`; client `canCampaignsFor`.
- **Admin**: Admin page → Campaigns tab: list (status, dates, prize, winners,
  entries), full create/edit form incl. picture upload, entries view per
  campaign. `/admin/campaigns` CRUD, `/admin/campaigns/{id}/image`,
  `/admin/campaigns/{id}/entries`. Polls while open (no socket on that page).
- **Marketplace** (dashboard, `CampaignsScreen`): grid filtered Live & upcoming /
  Live / Upcoming / Ended; campaign page with picture, dates, streamers, rules,
  prize split, judging, "Post it here" (platforms, required tags, suggested
  caption) and **Post a clip for this campaign** (live only, needs posting access).
- **Posting for a campaign**: the button sets `postFor` and opens the Clip
  Library with a banner; the Post dialog has a campaign picker that fills the
  caption from the template + required tags, limits platforms to the campaign's,
  shows each tag ✓/✗ and blocks Post while one is missing. The SERVER enforces the
  same (`/publish/post-now` with `campaign_id`: live, platforms, `caption_problems`)
  and records `Item.campaign_id`; entries = `schedule.for_campaign(id)`.
- **Realtime**: every admin write broadcasts `campaigns_changed` (global, no
  payload); tabs that can see the marketplace re-read `/campaigns`; refetchAll
  reads it on every reconnect.
- **Not built yet** (owner agreed order): joining, leaderboards, automatic view
  counts (TikTok needs `video.list` + another audit; Instagram needs insights),
  winners, payouts, third-party brands posting campaigns.
- Verified: tests/test_campaigns.py (23), full suite, JSX + admin JS parse,
  browser (admin create/edit with picture, grid + page at 1366/390, library
  banner, dialog prefill, missing-tag block; no overflow, no errors).

## Early access per account, and password accounts for app reviewers (2026-10-01)

Meta's App Review needs a reviewer to sign in, connect Instagram and post,
while `UPLOADS_ENABLED` is still off for everyone. Twitch login does not work
for that (Twitch emails a new-device code the reviewer cannot read), and admin
would hand a stranger the portal. Owner chose a per-account switch.

- `users.early_access` (bool), set by `POST /admin/users/{id}/early-access?on=`
  (admin only; broadcasts `roles_updated` to that user, whose existing handler
  refetches `/me`, so their tab swaps "coming soon" for the real screens live).
- `_require_upload_access` lets it through the release-flag 503 **only**; the
  plan check still applies, so the account needs Pro (grant it in the drawer).
- `/me.features.uploads = UPLOADS_ENABLED or early_access`, so every screen
  that already reads that flag (Clip Editor, Scheduler, Autopilot, account
  connections, Post now) follows without per-screen changes. `/me.early_access`
  is exposed too.
- `auto_edit.uses_new_edit` includes it, so the account's Autopilot renders the
  same edit admins get. The Clip Editor's "Auto Edit" template stays admin-only
  (its endpoint is `_require_admin`).
- Admin page: "Give/Remove early access" in the user drawer, an "Early access"
  tag in the table, and "+ Password account" next to the sort menu
  (`POST /admin/users` now takes `early_access`). Password accounts sign in via
  "Admin sign-in" on /login; the login is password-only, so each one needs a
  unique password of 12+ characters.

Tests: `tests/test_early_access.py`.

## A discount offer for everyone not paying (2026-10-05)

Owner: "notify all users that are not on a paid plan and offer them 50% off
first month … code CLIPPER". Reuses the personal offer (same popup, same
`?offer=1` checkout with the code pre-applied), sent in bulk.

- Admin page → Announce → "Discount for everyone not paying": code, what it is
  (the popup title, e.g. "50% off your first month" → "… on Pro"), plan.
  "Send" dry-runs first to show the count in the confirm.
- `POST /admin/offers/bulk` (`dry_run` counts only); `DELETE
  /admin/offers/bulk?code=` takes it back. Each recipient gets `offer_changed`
  (scoped), so the popup appears live in open tabs.
- Audience (`_offer_audience`): not admin/trainer, status not `active`,
  `past_due` or `incomplete`. Active covers paying AND comped accounts;
  past_due/incomplete already have a Stripe subscription, and a second
  Checkout would double-bill. Trial accounts get it stored but `offer_for`
  hides it until the trial ends.
- Re-sending replaces each person's offer and clears "Not now".
- The discount itself lives in Stripe. A Stripe coupon's percentage cannot be
  edited, so moving CLIPPER from 25% to 50% means: archive the old CLIPPER
  promotion code, create a 50%-off "Once" coupon, and give it the promotion
  code CLIPPER. Checkout looks up the ACTIVE code by name.

Tests: `tests/test_bulk_offer.py`.

## Audit fixes: password accounts, deleted accounts, VOD cancel (2026-10-05)

From the 2026-10-05 audit; owner: "fix 1-3".

1. **Password accounts must have their own password.** `POST /login` is
   password-only and signs in the first account the password verifies
   against, so a shared password would sign the second person in as the
   first. `POST /admin/users` now 409s on a password already in use
   (`users.password_in_use`). The sign-in field says "Password", not "Admin
   password" (reviewers and testers use it). The "Admin sign-in" link text is
   unchanged on purpose: the Meta reviewer instructions name it.
2. **Deleted accounts leave live.** Both deletes (admin and self) broadcast
   `account_deleted` to that user before the record goes; the dashboard sends
   the tab to `/login?error=account_removed` ("This account has been
   deleted."). Underneath that, the auth middleware now signs out a cookie
   whose account no longer exists (it used to keep working against a missing
   user), the socket refuses it, and `refetchAll` treats a 401 from /me as
   signed out, which covers a tab that slept through the delete. Three older
   tests signed in as user ids that were never in the store; they now stub one.
3. **VOD cancel is live in other tabs.** `DELETE /vod/jobs/{id}` broadcasts
   `vod_cancelled`, forwarded to the VOD screen, which drops the job exactly
   as the cancelling tab does.

Tests: `tests/test_audit_fixes_oct.py`.

## RELEASED to Pro with TikTok only (2026-10-05)

> **CORRECTED 2026-11-19: the Oct 5 approval was TikTok's APP REVIEW, not the
> Direct Post audit.** Setting `TIKTOK_AUDITED=true` below was a mistake made
> from the "Your app is approved!" email. See "TikTok: approved app, unaudited
> posting" (2026-11-19) further down before touching TikTok.

Owner: "we have been approved for TikTok lets get this rolled out ASAP".
Chose "Release to Pro" and "keep youtube and instagram to coming soon".

- **Production switches:** `UPLOADS_ENABLED=true` (Clip Editor, Scheduler,
  Autopilot open to Pro), `TIKTOK_AUDITED=true` (posts go out at the chosen
  privacy instead of forced private), and the TikTok **production** client
  key/secret in `TIKTOK_CLIENT_KEY` / `TIKTOK_CLIENT_SECRET` (the sandbox
  ones only work for test accounts). Connections made with the sandbox key
  must be reconnected.
- **`PUBLIC_PLATFORMS`** (new, default `tiktok`; `src/publish/release.py`):
  the platforms an ordinary account may connect. YouTube/Instagram read as
  "soon" (`configured: false, held: true` in /publish/connections), their
  OAuth start answers 403 "Posting to X is coming soon.", and Post now refuses
  them by name. Admins and early-access accounts see every configured
  platform (testing, Meta's reviewer). Add `instagram` when Meta approves,
  `youtube` when Google verifies; one restart moves the dashboard and every
  public page.
- **Public copy follows it.** With only TikTok open nothing may say
  "auto-posting" or promise YouTube/Instagram: paywall, llms.txt,
  llms-full.txt, landing Scheduler block and FAQ, structured data, social
  cards, /compare row and its "choose them if" line. Each says what is open
  and that YouTube and Instagram are coming soon; all of it returns to the
  full wording when every platform is public. The paywall used to promise
  all three regardless of any flag; it now follows too. The FAQ's "TikTok may
  land a post as private until reviewed" goes away with `TIKTOK_AUDITED`.
- **In-app:** the Autopilot "Where should it post?" hint and the Scheduler
  drawer no longer send an ordinary account to YouTube/Instagram; the
  Scheduler's "posted to for you" lines now name YouTube and Instagram, since
  TikTok was never automatic.
- **Not changed:** a connection that already exists keeps posting if early
  access is later removed (nobody but testers has one).
- Older tests that meant "fully released" now set `PUBLIC_PLATFORMS` to all
  three; the TikTok-only state is `tests/test_tiktok_rollout.py`.
- **Landing page names Autopilot** (owner: "make sure the landing page has
  the up to date things too"). It had never been mentioned there. Pricing
  gets an Autopilot row (same `_released("uploads")` entitlement: Soon/Yes/No
  with the editor and Scheduler), the Scheduler block's sub-heading and the
  "What are the VOD Scanner…" FAQ answer describe it in the TikTok-only state.
  Checked the rest under the release settings: meta/og/twitter descriptions,
  /compare, /tutorial, /blog, llms.txt all say TikTok + YouTube/Instagram
  coming soon; nothing still says the editor or Scheduler is "in testing".

## Account tab merged into Settings (2026-10-05)

Owner: "can we combine the settings and account tabs and just call it
settings". One nav item, **Settings**: channel tuning and defaults first,
then the former Account content (subscription, profile & platforms with the
posting connections, legal, delete account last). Both screens take an
`embedded` prop that drops their own `rd-scroll`, so the combined page has
one scroller. The `account` route is gone; `openAccount()` opens Settings
scrolled to `#settings-account`, used by the header chip and the Twitch/Kick
link returns. Every "Account tab/page" in the app, API errors, public pages,
legal pages and tutorial now says Settings. Tests:
`tests/test_settings_merge.py` (including a sweep for any remaining "Account
tab/page" copy).

## Stripe webhook was crashing on every delivery; sweep could not read plans (2026-10-13)

Found from a support ticket (luclips: "bought Pro, Live Streams shows 22 clips,
Clip Review shows 0"). That ticket itself was NOT a bug — see below — but the
account had no `plan` stored despite paying, which led here.

**Verified on prod before fixing:** `pip show stripe` → 15.2.0; journal, 7 days:
zero `stripe_*` events, ten `request_failed path=/billing/webhook error=
"AttributeError: get"`; 2 of 4 active paying users with `plan` = None.

- **Cause.** In stripe-python 15.2.0 a `StripeObject` is not a dict (checked:
  `issubclass(StripeObject, dict)` is False; `Event` has no `.get`).
  `handle_webhook_event` returned `construct_event`'s Event to code written for
  dicts → every webhook 500'd. Separately `authoritative_subscription` (the
  hourly sweep and "Sync with Stripe") read `items.data[0].price` as "dict or
  str" — a `Price` object is neither → `plan=None` forever.
- **Effect while broken:** no plan stored for new subscribers (a Starter buyer
  resolves to Pro via the legacy fallback), portal plan changes never applied,
  double-billing sweep / duplicate-email refund / promo attribution never ran.
  Status still converged via the hourly sweep and `/billing/success` self-heal.
- **Fix:** `handle_webhook_event` still calls `construct_event` (signature +
  timestamp check, raises on failure) and then returns `json.loads(payload)` —
  plain dicts, immune to the SDK's object model. The sweep takes `price` as a
  string id or anything with an `id` (`_g(price, "id")`).
- **Tests:** `tests/test_stripe_sdk_objects.py` uses the REAL library: a signed
  payload through `POST /billing/webhook` (plan stored for pro and starter,
  tampered body → 400) and real `Subscription`/`ListObject` objects through the
  sweep. On the old code 5 of 7 fail with exactly prod's `AttributeError: get`.
  Every older billing test fed hand-built dicts, which is why this shipped.
- **Not fixed, noted:** `refund_and_cancel_subscription` reads
  `invoice.payment_intent`/`charge`, which newer Stripe API versions moved off
  the Invoice; on a duplicate-email signup it will log
  `duplicate_refund_no_payment_ref` and keep access (the safe direction).
- **After deploy:** check the endpoint is still enabled in Stripe → Developers →
  Webhooks (Stripe disables endpoints that keep failing); "Sync with Stripe" on
  the plan-less accounts, or let the hourly sweep fill them.

**The ticket itself (luclips, Westcol on Kick):** on Free (20-clip queue) the
queue filled and every Westcol moment from Oct 10 21:01 to Oct 12 22:28 was
skipped as queue-full (177; logs `pending=20 cap=20 plan=free`). They then
rejected 22 / approved 1 — the Live Streams "Total clips" box counts approve +
reject decisions (per channel name, Twitch and Kick together), which is the
"22". Pro landed via the checkout self-heal at Oct 13 01:08. Follow-ups worth
doing: rename that box ("Reviewed"); stop cutting a video file for a moment
the queue-full gate is about to skip (27 orphan files from Westcol in one day);
`viewer_poll_failed` x67 on a Kick channel.

## No video file for a moment that never becomes a clip; "Reviewed" label (2026-10-13)

Owner: "do 1 and 2" (the two follow-ups from the luclips ticket above).

1. **Discarded moments keep no file.** The stream worker cuts a moment's video
   ~30s after the trigger, independently of the clip processor, which decides
   far sooner whether the moment becomes a clip. Every moment it did NOT keep
   (queue full, stale backlog, automod/classification/auth refusal, an error, a
   duplicate or a queue-full race at storage) still got a file with no record
   pointing at it — invisible, undownloadable, held until the cap evicted it,
   which pushed out files people CAN download (27 from Westcol in one day).
   - `files.discard(clip_id)` / `files.discarded(clip_id)`: an in-memory,
     15-minute registry (processor and workers share one process —
     src/main.py). `discard` deletes the file if it is already there.
   - `run_clip_processor` gains a `finally`: any job that did not end in a KEPT
     clip is discarded. `notify_clip_ready` now returns True/False (kept or
     not), so duplicates and the storage-time queue-full race count too.
   - `_cut_local_file` checks BEFORE the headroom trim (so nobody's downloadable
     file is evicted to make room for a dropped moment) and again after the
     cut (a drop that landed mid-cut). Both log `clip_file_skipped
     why=not_kept` at info — expected, not a fault (why_no_download explains it).
2. **"Total clips" → "Reviewed"** on the Live Streams channel panel. It is
   `profile.total_clips`, which only counts approve + reject decisions; an
   empty queue next to "22" read as 22 clips missing. Tooltip says so. The
   Channel performance card's "Total clips" (from /stats: clips you have) is
   accurate and unchanged.

Tests: `tests/test_skipped_moment_files.py` (the real processor loop for each
drop path, the real `_cut_local_file` before/during/after, notify's return
value, the label). With only the registry kept and the behaviour reverted, 10
of 14 fail.

## Kick chat: Pusher is dead, webhooks instead (2026-10-14)

From luclips' second ticket: "Highlightz Pro is still not generating clips from
the Kick livestreams I'm monitoring" (La Cobra). Owner: "we need to get this
fixed".

**Verified on prod before changing anything:**
- `kick_chat_reconnecting` x459 on lacobraaa in one day, every one
  `pusher:error 4001 "App key 32cbd69e4b950bf97679 not in this cluster"`; the
  channel's profile had avg_velocity 0.0 after calibrating — no chat message
  had ever reached its engine.
- A probe from the droplet: both known Kick Pusher app keys refused on all 9
  Pusher clusters (18 of 18, 4001). Not our IP, not one channel: Kick retired
  the key, and EVERY Kick channel had been scoring on audio + viewers only.
  The customer's account was configured correctly; moments were not failing
  to save, the threshold was rarely reached without chat.

**Fix: Kick's sanctioned route, the public API's event subscriptions.**
- `KickChatMonitor` (same `run`/`stop`/`on_message` shape) connects to
  nothing. It listens on a per-channel queue in `kick_events` and calls
  `ensure_subscribed(broadcaster_id, slug)` when the session starts.
- `ensure_subscribed`: `POST /public/v1/events/subscriptions` with the APP
  token, body `{broadcaster_user_id, events:[chat.message.sent v1], method:
  "webhook"}` ("App access tokens allow you to subscribe to events from any
  channel given you supply the user ID of that channel" — Kick's docs). The id
  is recorded in `clips/kick_event_subscriptions.json`, and that record is the
  truth: Kick's own listing can omit live subscriptions (KickDevDocs #419).
  One subscription per channel however many users monitor it.
- `POST /kick/webhook` (in `_OPEN_PATHS`, POST only, 64 KB cap). Signature:
  RSA PKCS#1 v1.5 + SHA-256 over `<msg id>.<timestamp>.<RAW body>`, base64 in
  `Kick-Event-Signature`, against Kick's key from `/public/v1/public-key`
  (fetched and cached; re-fetched at most once a minute when a signature fails;
  that response's schema is undocumented, so the parser takes any shape).
  Answers: 400 without the headers, 401 bad signature, 503 no key yet, and
  **200 for everything signed** — Kick unsubscribes a webhook that keeps
  failing for over a day. Deduped by the chat `message_id` (retries, renewal
  overlap). Emote tags `[emote:<id>:<NAME>]` become `NAME`, so Kick chat
  scores the way Twitch chat does (hype-emote weight, crowdspeak).
- A live channel with no chat for 3 minutes is renewed (create, then delete
  the old one; if Kick refuses the create as a duplicate, delete then create),
  at most every 10 minutes — Kick deliveries can stall (#300).
- `prune_task` (src/main.py), every 30 minutes: deletes the subscription of a
  channel no user lists any more. Listed-but-offline channels keep theirs.
- Fixed on the way: the old monitor RETURNED when it had no id, and the worker
  ends a session on its first finished task — so such a channel restarted its
  whole session (meter, recorder, in-flight cuts) every ~30 s. It waits now.

**Owner setup, once** (kick.com → Settings → Developer → the app whose
KICK_CLIENT_ID is in `/opt/highlightz/.env`): Webhook URL
`https://highlightz.app/kick/webhook`, webhooks toggled **On**; tick
`events:subscribe` if the app lists scopes. KICK_CLIENT_ID / KICK_CLIENT_SECRET
must be in `.env` (no app token, no subscription).

**Logs (journalctl -u highlightz).** Healthy: `kick_events_subscribed` (once
per channel), `kick_public_key_loaded`, `kick_chat_flowing` (first message of
a session), `kick_chat_stats messages=N` every 10 min per live session,
`kick_webhook_stats` every 10 min (received / rejected / duplicate /
delivered / unclaimed). Faults: `kick_events_subscribe_failed` (carries Kick's
answer), `kick_webhook_rejected why=…`, `kick_public_key_unavailable`, and
`kick_events_renewed` repeating every 10 min on a busy channel = deliveries are
not arriving (webhook URL or toggle).

**Unverified from the dev box (api.kick.com is not reachable from it):** the
public-key response shape (parser is tolerant), whether Kick accepts a second
subscription for the same channel (both outcomes handled), and DELETE's query
parameter `id` (a failure logs `kick_events_unsubscribe_failed` and is retried
every pass). Confirm from the first prod logs.

**Load:** one HTTPS POST per chat message per subscribed channel — a big
channel is dozens a second through nginx and the app. Each is cheap (one RSA
verify, one JSON parse), but watch CPU on the shared vCPU and the nginx access
log; `access_log off;` in a `location = /kick/webhook` block is the relief if
either bites.

Tests: `tests/test_kick_chat_webhooks.py` (35) with a generated RSA key — the
real endpoint signed-out, raw-body verification (re-serialised JSON refused),
tampered/foreign/missing signatures, key rotation and the re-fetch rate limit,
dedupe, emotes, subscribe/record/restart/renew/replace/refusal/401, prune, the
prune task surviving errors, the monitor end to end, and the broadcaster id
from both endpoints. Mutation-checked: 15 deliberate breakages, all caught.

## The notifications bell (2026-10-14)

Owner: "make a little notification tab for users that is in like the top of
the screen somewhere that displays all announcements, discount code offers,
updates and things of that sort so users can see those things again if they
want".

- **Where:** a bell in the dashboard header, left of the account chip
  (`InboxBell` / `InboxItem` in aurora_html.py). Opens a panel listing, newest
  first: every announcement still showing (dismissed or not), labelled
  Announcement or **Update**, and the account's discount offer with its code
  and a **Claim it** button. Escape, an outside click/tap, the ×, or the bell
  closes it. The popups themselves are unchanged.
- **Server:** `GET /inbox` → `{items, unread}`; `POST /inbox/read` stamps
  `inbox_read_at` on the user and broadcasts `inbox_changed` (scoped). An item
  is read once acknowledged anywhere: Got it / Not now / Claim on its popup,
  or the bell opened after it arrived. A re-sent offer is new again (its id
  carries its send time). Retired/expired announcements leave the bell;
  announcements keep their 14–90 day lifetime, nothing is archived.
- **Offers after "Not now":** `users.claimable_offer` (exists; not paying,
  trialing or staff) is now separate from `users.offer_for` (claimable AND not
  dismissed — the popup, unchanged). `/billing/checkout?offer=1` uses
  `claimable_offer`, so Claim it from the bell still pre-applies the code after
  Not now. Still only the account's own offer.
- **Updates:** announcements gained `kind` (`announcement` | `update`;
  `announcements.kind_of`, legacy rows read as announcements). Admin → Announce
  has the picker; the popup and the bell label it.
- **Realtime:** `/inbox` is in `refetchAll` (`refetchInbox()`); re-read on
  `announcement`, `announcement_retired`, `announcement_seen`, `offer_changed`,
  and the new `inbox_changed`. Plan changes already call refetchAll.
- **Phone header:** the bell made the header row one button too long — at
  360–390px it wrapped and left the avatar alone on a second row (58px →
  106px). Under 700px the row no longer wraps: 4px gaps, slightly narrower
  Twitch/Kick buttons, 34px bell, and the page title ellipsizes if it must.
  Measured 58px, no sideways scroll, 320–700px. The panel is OPAQUE
  (`#100e16`): at .97 the screen read through it on a phone.
- **Verified in a real browser** (Chromium, the real server on seeded data;
  React/Babel served from npm with matching SRI): badge, open → read → badge
  clears and the POST fires, New tag, Escape returns focus, the Update popup,
  desktop and 360/390px phone layouts.

Tests: `tests/test_inbox.py` (26). Mutation-checked: 12 deliberate breakages
(checkout ignoring the bell, dismissed items dropped, read logic, global
broadcast, refetchAll, offer_changed, header placement, kind, offer to paying
accounts, popup returning after Not now), all caught.

## luclips, third look: Kick webhooks were off; idle pause ran backwards (2026-10-15)

Owner: "It still looks like this luclips guy is not getting clips. It also says
he has 1 accepted and I cannot see it." Diagnosed on prod first
(`scratchpad/westcol/luclips2.py`, pasted output):

- **Kick chat:** the webhook code was live, but every subscription was refused
  — `kick_events_subscribe_failed` x733 in a day, Kick answering HTTP 400
  `"webhook not enabled for app"`; no `POST /kick/webhook` in nginx. The Kick
  developer app's **Enable webhooks** toggle was off with no URL. Owner turned
  it on with `https://highlightz.app/kick/webhook`; within minutes
  `kick_events_subscribed`, `kick_chat_flowing` and 253 deliveries, none
  rejected. Live channels picked it up with no restart (the quiet-chat retry).
  This also confirmed on prod what the 2026-10-14 entry listed as unverified:
  the public-key fetch and parse (`kick_public_key_loaded`) and the create
  body (Kick's 400 was about the toggle, not the request).
- **"1 accepted":** the admin drawer's "Clip decisions (all time)" reads the
  ledger, so it keeps counting a clip after it is deleted. His one approval
  (f61eca33, Oct 13 03:15, a Kick clip whose video was never cut) was deleted
  BY HIM 15 seconds later — nginx: `DELETE /clips/f61eca33… 204` at 03:15:15
  (only the clip's owner can call that route). Nothing lost, nothing to fix.
- **His channels were `paused`:** the 8-hour idle pause. Reading the reaper
  showed it ran BACKWARDS since the free tier (2026-08-03): the lapsed-account
  branch ended in `continue`, a leftover from when lapsing stopped everything,
  so free accounts never reached the idle check and never paused, while
  paying ones always did — mid-stream too.

**Owner decision (asked):** paid plans keep watching; only Free pauses.
- `PLAN_LIMITS[...]["pauses_when_idle"]` (`plans._IDLE_PAUSE`): True for
  locked/free, False for starter/pro; `plans.pauses_when_idle(user)` goes
  through `limits_for`, so trials, grace statuses and staff (all resolving to
  a paid plan) keep watching and an ENDED trial pauses.
- `idle_stream_reaper`: the stray `continue` is gone (free accounts are trimmed
  to the allowance and then idle-checked); a paid account skips the idle check
  and, if an earlier pause left it paused, is resumed on the tick
  (`idle_pause_lifted_paid_plan`; `_resume_user_streams` broadcasts
  `stream_updated`). So luclips' channels came back within 5 minutes of the
  deploy without him visiting.
- **Visible change for Free:** idle free accounts now pause after 8 hours and
  resume on the next visit — what the FAQ always said. Copy now says it: the
  FAQ ("On Starter and Pro it keeps watching… On Free, monitoring pauses after
  8 hours…"), llms.txt, and the pause toast ("Starter and Pro keep watching
  while you are away.").

Tests: `tests/test_idle_pause_paid.py` (one real reaper tick per scene).
Mutation-checked: 6 deliberate breakages, all caught.

## Kick thumbnails: a frame of our own video (2026-10-15)

Owner: "Fix the thumbnails for Kick I need those to not be the ugly brown
images".

- **Why brown:** Kick has no clip API, so a Kick clip has no `thumbnail_url`
  (the clip IS the MP4 we cut from the live capture). Every Kick card fell
  back to `thumbFor(channel)`: a gradient hashed from the channel name over
  the whole colour wheel at 22% lightness, and a big share of hues come out
  dark brown at that lightness.
- **Now a frame of the clip:** `src/clips/thumbs.py`, using the editor
  filmstrip's ffmpeg recipe: keyframe seek, one thread, one frame, 640 px
  wide, MJPEG, about 25 KB. It takes the frame from the middle of the clip,
  or the first frame if that fails. The file is `clipfiles/<id>.jpg`, beside
  the MP4.
  - `on_clip_file_ready` (a cut or a Twitch fetch just finished) starts one
    in the background when the clip has no platform thumbnail.
  - `GET /clips/{id}/thumb` (owner only, `private, max-age=86400`) serves it.
    It makes one on first view for clips whose video predates this.
  - At most 2 ffmpeg runs at once, and one per clip (the eager call and the
    browser's request share it).
  - If ffmpeg fails, the card keeps the placeholder. Nothing else is touched:
    no trigger, scoring or cutting code changed.
- **Outlives the video, not the retention:**
  - The size cap evicts MP4s (prod horizon ~21 h) but leaves the JPEG, so a
    clip reviewed the next day still shows the moment.
  - But a frame is "a file saved from" the broadcast, and the Terms and the
    Privacy Policy promise deletion within `clip_file_max_age_days`. So
    `_make` stamps the JPEG with its MP4's mtime, and `files.sweep` ages JPEGs
    on that clock, as it does videos (also when it has no record list).
  - Clip delete, reject, expiry and account deletion all go through
    `clip_files.delete`, which removes the picture. The sweep's orphan half
    catches the rest.
  - `_clip_out` reports `has_thumb`; for listings it comes from the cached
    store scan (`thumb_ids()`), so there is no stat per card.
- **Frontend:**
  - `clipPic(c)` returns `/clips/<id>/thumb` when the clip has a video
    (`has_file`) or a saved picture (`has_thumb`). RdClip and ClipModal use it
    when `thumbnail_url` is empty, and the modal's `<video>` uses it as its
    `poster`.
  - Realtime: the existing `clip_file_ready` handler already sets `has_file`,
    so a card swaps its placeholder for the frame live, with no refresh.
  - A Twitch clip whose preview 404s now tries our frame (`data-local` in
    `thumbFallback`) before the gradient.
  - The placeholder that remains (a clip that never had a video, or lost it
    before this shipped) is now held to hue 235–349 (violet to magenta) at
    26% lightness, so it is never brown.
- **Verified:**
  - Real ffmpeg 6.1 produced a 640×360 JPEG from an H.264 clip.
  - Chromium against the real server on seeded data:
    - a Kick card showed the frame (`/thumb` 200, 640 wide);
    - a Kick card with no video showed the violet placeholder;
    - a Twitch card with a dead preview fell back to our frame.
  - It runs `settings.ffmpeg_path`, the binary the capture is configured
    with, so it works on prod wherever clips are being cut.
  - Old Kick clips whose MP4 was already evicted have nothing to take a frame
    from, so they show the violet placeholder; they cannot be recovered.

Tests: `tests/test_clip_thumbs.py` (18). Mutation-checked: 14 deliberate
breakages, all caught. These include the retention clock (no mtime stamp, no
age check on pictures, no age check without a record list) and a bare
`ffmpeg` in place of the configured path.

## Full audit (2026-10-20); fixed: sign-in freeze, upgrade on a link

Owner: "can we run a full audit on the site", then "yes fix those two". The
audit was read-only (all 193 routes, billing, data safety, dependencies,
tests, every screen in Chromium at 1440/375 px as admin-Pro and Free). The
owner was given a read-only server diagnostic; **its output has not come back
yet**, so the server-dependent items below are unverified.

**Fixed in this commit:**

1. **Password sign-in froze the site.** `POST /login` ran PBKDF2 (~0.12 s)
   against every password account, on the event loop. Measured on a copy: 10
   wrong guesses (inside the per-IP limit) froze every page, socket and live
   channel for 5.4 s.
   - Each password account now carries `pw_lookup`, an HMAC of its password
     under a key derived from TOKEN_ENCRYPTION_KEY (or the session secret),
     and `pw_lookup_kid` naming that key. Both are in `_SECRET_FIELDS`.
     `users.password_candidates` finds the one account a password can be
     without the slow hash; PBKDF2 then runs once and still decides. A wrong
     guess runs no slow hash once every account is fingerprinted.
   - An account without a current fingerprint (made before this, or after
     a key rotation) is checked the old way and fingerprinted when it signs
     in. Those checks run on a worker thread, one at a time (`_pw_semaphore`),
     capped at `_PW_SLOW_PER_MIN` = 60 hashes a minute across all IPs, with at
     most `_PW_MAX_WAITING` = 4 queued. Past either cap the person gets
     `/login?error=too_many_attempts`, as does the per-IP limit, which used
     to answer raw JSON. A correct password for a fingerprinted account is
     never refused for load.
   - The form is unchanged: one password field, "Admin sign-in" (Meta's
     reviewer instructions name it). `password_in_use` runs off the loop.
   - Measured after: 10 wrong guesses, /health stayed at ~2 ms, with 5
     fingerprinted accounts and with 5 unfingerprinted ones. With the
     unfingerprinted ones, 4 attempts ran in turn and the rest were told to
     wait.
   - **On prod right after the deploy, every existing password account is
     unfingerprinted** until it signs in once. Hashing is already off the loop
     and capped then; the slow path disappears as each one signs in.
   - Trade-off, stated: with BOTH users.json and .env, the fingerprint lets
     an attacker test password guesses fast. With .env alone they can already
     forge an admin session, so only password reuse elsewhere is exposed.
2. **A plain link changed a paying customer's plan.** GET
   `/billing/checkout?plan=pro` changed an active subscriber's price in place,
   and Stripe bills the prorated difference immediately (`always_invoice`).
   So the paywall's own "Choose Pro", or any link, charged a Starter customer
   with no confirmation; `?plan=starter` downgraded a Pro one.
   - The link now redirects to `GET /billing/change?plan=`: Now/After plans
     and prices from PLAN_LIMITS, what happens (an upgrade charges the
     difference today, a downgrade becomes credit), Confirm and "Not now".
     `no-store`, `noindex`.
   - Only `POST /billing/change` changes anything. It carries a one-time
     token from that page (session `plan_change`; single use, tied to the
     plan, 15 minutes). Every redirect after the POST is a 303.
   - On success it broadcasts the same `subscription_active` (scoped) as
     before, and the same portal fallback applies when Stripe refuses.
   - Not subscribed → Checkout; same plan → `/?plan=unchanged`.

Tests: `tests/test_signin_load.py` (14), `tests/test_plan_change_confirm.py`
(16), and `tests/test_no_double_billing.py`, which now walks link, page,
Confirm on an https client (the page re-sets the Secure session cookie).
Mutation-checked: 17 deliberate breakages, all caught.

**Still OPEN from the audit (owner has the list):**

- **Off-site backups** (July item): unverified whether `BACKUP_S3_BUCKET` is
  set. The diagnostic prints it.
- ~~Every user lookup re-reads users.json~~ and ~~/me reads the whole
  stream_stats.jsonl~~ — fixed 2026-10-20, see "Lookup speed" below.
- ~~Logs carry no level, nothing alerts~~ — fixed 2026-10-20, see "Email
  alerts" below. Live on prod since 2026-10-20: sent through Resend to
  business@highlightz.app.
- ~~Kick broadcasters cannot opt out~~ — fixed 2026-10-20, see "Kick
  opt-out" below.
- ~~The Scheduler's Pro card promises YouTube/Instagram posting~~ — fixed
  2026-10-20: `/me.features.posting` (= `release.live_platforms()`) feeds
  `schedulerPitch()`. With TikTok only, it reads "…post it to TikTok with
  one press. YouTube and Instagram are coming soon."
- **Dependency advisories:** aiohttp 3.13.5 (client-side use only),
  cryptography 48.0.0 (bundled OpenSSL; fixed in 48.0.1), python-multipart
  0.0.28, pydantic-settings 2.14.1 (secrets_dir unused). ~~The python-multipart
  form DoS was tested and is blocked by Starlette's 1,000-field limit.~~
  **Corrected 2026-10-22:** that limit was only applied to multipart
  bodies. A urlencoded POST to /login got past it (reproduced: 1,000,000
  fields, 6.8 s, +102 MB). This list also missed every transitive package,
  Starlette among them, because only requirements.txt was audited. All of
  it was fixed on 2026-10-22: see "Security: dependency advisories, and
  PHP2Shell". Deploys do not `pip install`.
- **Lower:**
  - Uploads are spooled whole before the plan check (a Free 300 MB upload
    left a 295 MB temp file, then 403; nginx's limit is unverified).
  - Scheduled posts go out after Pro lapses; Autopilot re-checks, the
    Scheduler does not.
  - ~~Campaigns pans 87 px sideways at 360 px, Tutorial 6 px~~ — fixed
    2026-10-20. Under 700 px `.apx-tabs` scrolls inside its own pill, and
    `.tut-main` has `overflow-wrap:anywhere` for the long example VOD URL.
    Re-measured: no screen pans at 320/360/390 px, admin or Free.
    Tests: `tests/test_scheduler_pitch.py` (8, the pitch run in node);
    6 deliberate breakages, all caught.
  - Signed-out unknown URLs redirect to /login, not the 404 page.
  - The admin page's `esc()` does not escape quotes. No exploitable
    attribute use found.
  - A Redis blip ends the process (July item).
  - The duplicate-email refund misses on the newer Stripe API (Oct 13 note).
  - "Search a streamer on the left" is wrong on phones.
  - `/billing/portal` answers raw 401 JSON when signed out (linked from the
    paywall).

## Kick opt-out: verify with Kick (2026-10-20)

Owner: "kick opt-out option a". ToS §5 says "Any broadcaster can remove their
channel" at /opt-out, and the Privacy Policy puts Kick under "the same
opt-out terms", but /opt-out only took a Twitch sign-in.

- **Flow:** /opt-out shows "Verify with Kick" next to Twitch, only while
  Kick OAuth is configured (`/auth/kick?intent=optout` bounces back to
  /opt-out otherwise).
  - The Kick callback with `kick_optout_intent` stores `optout_platform=kick`,
    `optout_kick_id`, `optout_kick_slug`, the display name and the avatar in
    the session, then goes to /opt-out/confirm. It signs nobody in and keeps
    no token. A failed Kick verification goes back to /opt-out.
  - The confirm page is shared: `{handle}` is `@login` or `kick.com/slug`.
- **Store** (`src/auth/optout.py`):
  - Kick entries are `{platform: "kick", kick_id, kick_slugs, display_name,
    opted_out_at}`. An entry with no `platform` is Twitch, so old data reads
    unchanged.
  - `is_opted_out(name, platform=None)`. With a platform it matches only that
    platform. Without one it matches EITHER: the recorder knows only a name,
    so it may refuse a same-named channel on the other platform, never record
    one that said no.
  - `kick_user_opted_out(id)`, `opt_out_kick`, `remove_opt_out(id, platform)`.
    The old check read `e["twitch_login"]` on every entry and would have
    raised on a Kick one.
- **Two slugs:** the one derived from the username at sign-in
  (`kick_oauth.slug_for`) and the one Kick's API reports for that user id.
  The latter comes from `kick.channel_slug_for_user`, i.e.
  `channels?broadcaster_user_id=`, the same endpoint and app token as the
  slug lookup verified on prod 2026-09-15.
  - **The by-id form is unverified against live Kick.** On failure it returns
    "" and the sign-in slug alone is blocked.
- **Enforcement:**
  - `add_stream` checks the requested platform; it was Twitch-only.
  - Confirm stops every Kick monitor of each slug through
    `_stop_monitors_for_channel(slug, platform="kick")`, which broadcasts per
    user. A same-named Twitch monitor is left alone.
  - `clip_recorder.ensure` refuses by name, and for Kick also by owner id
    (the worker now passes `platform` and `broadcaster_id`).
  - Showcase and featuring pass "twitch".
- **Admin opt-out list:**
  - Shows "Twitch · id" or "Kick · id".
  - `DELETE /admin/optout/{id}?platform=`.
  - Its Remove button had never worked: JSON.stringify output inside a
    double-quoted onclick closed the attribute. It now uses data- attributes
    and one click handler, and this page's `esc()` escapes quotes.
- **Copy:**
  - Opt-out landing and meta: Twitch or Kick, with the wrong "Enter the
    channel name" removed.
  - Confirm warning: monitoring "stops now", which is what happens.
  - Privacy Policy: "their Twitch or Kick user id, channel name and display
    name".
- **Verified in Chromium:** both buttons at 1280/360, no sideways scroll; the
  Kick confirm page; admin Remove on a Kick row → DELETE 200 and the row
  goes.

Tests: `tests/test_kick_optout.py` (15); `test_admin_panel` now expects the
"Platform" column label. Mutation-checked: 9 deliberate breakages, all caught.

## Email alerts, and every log line has a level (2026-10-20)

Owner: "alerts to email". A week of Stripe webhook 500s (Oct 13) and 733
refused Kick subscriptions a day (Oct 15) were in the journal and noticed
only through customer tickets. The log lines had no level either.

- **Log format** (`main.main`): structlog now runs `add_log_level` (every JSON
  line has `"level"`) and `format_exc_info` (`log.exception` keeps its
  traceback; until now it logged `"exc_info": true` and nothing else).
- **`src/alerts`:**
  - `processor` (in the structlog chain) notes every warning and error.
  - `_Tap` handlers note stdlib ERRORs: on the root logger for asyncio's lost
    task exceptions, and on `uvicorn.error`, attached after `uvicorn.Config`
    because building it re-applies uvicorn's logging config. On the root
    logger the tap also echoes to stderr, because adding any root handler
    silences Python's last-resort output.
  - `run()`, in main's gather, checks each minute and never raises.
- **What alerts:**
  - any error;
  - `request_failed` (unhandled exceptions in requests);
  - a warning repeated `ALERT_WARNING_BURST` (20) times in an hour.
  Never: `alert_*` events, or names in `ALERT_IGNORE` (comma-separated).
- **Limits:** one email per check naming everything due; each event once per
  `ALERT_COOLDOWN_MINUTES` (360); at most `ALERT_MAX_PER_DAY` (12); 10 min of
  back-off after a failed send.
- **Email contents:** each event with its count, first and last time, and up
  to 12 fields cut to 200 characters (a traceback is reduced to its last
  line). Fields whose names look secret (token, secret, password, cookie,
  email, signature, key, code…) are dropped. It ends with the journalctl line
  to read more.
- **Sending:** `RESEND_API_KEY` → Resend's HTTPS API. DigitalOcean blocks
  outgoing SMTP on most droplets, so this is the recommended route. Else
  `SMTP_HOST`/`SMTP_PORT` (587 STARTTLS, 465 TLS)/`SMTP_USER`/`SMTP_PASSWORD`
  via smtplib on a thread, with `ssl.create_default_context()`. smtplib's own
  default context does NOT verify the server's certificate, and this
  connection carries the mail account's password. The owner's own Gmail
  works this way (smtp.gmail.com, 587, a Google App Password), if the
  droplet can reach port 587. `ALERT_EMAIL_FROM` defaults to Resend's
  `onboarding@resend.dev`, which Resend only delivers to the address the
  Resend account was made with. Unconfigured, it logs
  `alert_email_unconfigured` once and sends nothing.
- **Where they go:** `business@highlightz.app` by default (owner, 2026-10-20:
  "make it send to business@highlightz.app"). An `ALERT_EMAIL_TO=` line in
  `.env` overrides it; an empty one turns alerts off. Checked with real
  `.env` files: no line → business@, empty → off, an address → that address.
- **Prod setup (done 2026-10-20, verified):**
  - A free Resend account made with business@highlightz.app itself.
    Resend's default sender (`onboarding@resend.dev`) only delivers to the
    account's own address, so sending anywhere else would first need a
    domain verified in Resend.
  - A "Sending access" API key (all domains) is in `/opt/highlightz/.env`
    as `RESEND_API_KEY`. No `ALERT_EMAIL_TO` line.
  - Deployed at `63430c4`. `venv/bin/python -m src.alerts` sent the test
    email; the owner confirmed: "it is working now". Run it again any time
    to re-check; it prints why if it could not send.
  - No pip install was needed: httpx and smtplib were already there.

Tests: `tests/test_alerts.py` (22). Mutation-checked: 15 deliberate breakages,
all caught.

## Lookup speed: users.json and the stats log (2026-10-20)

From the audit: both reads grew with the business and ran on the event loop
that scores live channels.

- **`users._snapshot()`:** the parsed users, kept with the exact bytes they
  came from, an id index, and a pickle of the list.
  - Every call reads the file (page cache, ~0.3 ms at 1,000 users) and
    compares bytes. It re-parses only when they differ. Bytes rather than
    mtimes, because a same-size rewrite inside one timestamp tick would look
    unchanged.
  - `_load()` returns `pickle.loads` of the snapshot (fresh objects, ~2.5x
    faster than json). `get_by_id` returns a deep copy of one record. Nothing
    cached is ever handed out, so callers mutate as before.
  - A snapshot is never changed after it is built; a new one is swapped in
    whole, so threads (`to_thread(password_in_use)`) are safe.
  - A missing or unusable file (bad JSON, or JSON that is not a list) goes
    through `_load_uncached`: the old code, with its backup fallback and
    logging.
  - Measured: GET /me with 1,000 users, 57.3 ms → 5.9 ms.
- **`stream_stats._read_since`** (used by `missed_since`, i.e. /me's
  `clips_lost_24h`, and by `evictions_since`):
  - Reads the log backwards in 256 KB blocks and stops at the first row older
    than the window minus one hour (margin for a clock that stepped back).
  - It takes `ts` straight off the line (record() writes it first) and fully
    parses only lines carrying this user id, then re-checks `user_id`.
  - The admin and per-user readers still scan the whole file; they are on
    demand.
- **Tests:** `test_autopilot_sweeper` now stubs `get_by_id` as the other 14
  `_load`-stubbing tests do (get_by_id no longer goes through `_load`).

Tests: `tests/test_lookup_speed.py` (16). Mutation-checked: 9 deliberate
breakages, all caught (three tests were added after the first pass missed
them).

## The first alert emails: HEAD requests, unclosed sessions (2026-10-20)

The day alerts went live, the owner got two. Both were old bugs that only the
journal had seen. Both were reproduced here before fixing, and the fixes were
re-run against the same reproductions.

- **"Response content shorter than Content-Length"** (HEAD
  /blog/clipping-platforms, logged as GET).
  - Cause: `HeadRequestMiddleware` (a BaseHTTPMiddleware) set
    `request.scope["method"] = "GET"`. That is the same dict uvicorn keeps for
    the connection, and uvicorn's httptools protocol reads it to decide
    whether a response has a body. It saw a GET promising Content-Length
    bytes and sending none, raised, logged "Exception in ASGI application"
    and dropped the connection. That happened on EVERY HEAD request: crawlers,
    link checkers, uptime monitors.
  - Why nobody noticed: the client still got the right answer, and the test
    client and raw ASGI calls never run uvicorn's bookkeeping.
  - It also explains, most likely, the two identical tracebacks on 2026-09-29.
    `RequestFailureLogMiddleware`'s docstring had guessed "a file shrank
    while being sent"; it now says so.
  - Fix: a plain ASGI middleware. The routes get a COPY of the scope that
    says GET, the server keeps HEAD, and the body is dropped. Auth and
    everything outside it now see HEAD too (it sits inside AuthMiddleware;
    the old comment claimed the opposite order).
  - Tests (`tests/test_head_requests.py`):
    - one runs the real app under uvicorn + httptools in a thread, sending
      HEAD then GET on one keep-alive connection per page, and asserts no
      uvicorn error and equal Content-Length;
    - one asserts the server's scope still says HEAD.
    - The raw-ASGI helper's fake `receive` now behaves like a server
      (request once, then disconnect). That is what made the favicon/icon
      HEAD tests fail only in the dev container; they pass now.
- **"Unclosed client session" x15** (asyncio, via the stdlib tap).
  - Cause: a worker's platform opens its aiohttp session on the first
    `get_stream_info`. The only close was in `_cleanup`, after a LIVE
    session. A worker stopped while its channel was offline or queued
    (removed, idle-paused, plan lapsed, shutdown) dropped the session for
    the garbage collector, which reports each one. Several get collected
    together, hence 15 at once.
  - Fix: `StreamWorker.start()` closes the platform in a `finally`
    (`_close_platform`, shared with `_cleanup`, idempotent). The diff is
    mostly re-indentation (`git diff -w`). The loop stayed inside `start()`
    because tests read its source.
  - Tests: `tests/test_worker_closes_its_session.py` (3), using the real
    worker and a Kick platform that opens its session and answers offline:
    stopped the way `stop_worker` does it, ended on its own, and nothing
    logged after `gc.collect()`.
- **Blast radius.**
  - HEAD handling: GET and every other method take the `!= "HEAD"` branch
    unchanged.
  - Worker shutdown: closing a session that is already closed, or never
    opened, does nothing.
  - Neither touches triggers, scoring or clips.
- **Verified.**
  - Mutation-checked, 6 deliberate breakages, all caught; the original
    middleware fails 2 of the new tests.
  - Full suite 3793 passed, with no container-only failures left.
  - After deploy, prod should stop logging both. Check with
    `journalctl -u highlightz --since "1 day ago" -o cat | grep -c "Unclosed client session\|shorter than Content-Length"`.

**Why 15 at once: every deploy un-paused the paused channels** (fixed the same
day; owner: "add it and I will deploy again").
- What happened: `main.py` started a worker for EVERY saved channel at boot,
  paused ones included. The worker overwrote the record's "paused" with
  "offline" or "live", which the user's open tab showed, and a live one took
  a live slot and spawned its capture. The reaper's first pass, 5 minutes
  after boot, then found them unpaused and paused them all again at once.
  With the leak above, that batch of stops was the 15 sessions. The alert
  came a few minutes after a deploy.
- Fix: the boot loop is now `main.restore_streams()`, which skips status
  "paused". Nothing else changes:
  - `_paused_users` is rebuilt from the same records, so the user's next
    visit resumes them;
  - the reaper's first pass resumes a paid account's paused channels, as
    before.
- Test: `test_a_restart_leaves_paused_channels_paused` in
  `tests/test_idle_pause.py`. Paused records stay paused and unspawned, the
  others spawn with their platform and preset, and a return resumes both.
  Removing the skip fails it.
- Blast radius: boot only, and only records whose status is "paused".
  Full suite 3794 passed.
- Not verified on prod. The journal from before the fix would show it:
  `journalctl -u highlightz --since "2026-10-20 13:55 UTC" --until "2026-10-20 14:12 UTC" -o short-iso | grep -E 'superclipbot_started|streams_paused_idle'`
  should print a start, then a batch of pauses about 5 minutes later.

**A clip Twitch never finished is a warning, not an error** (2026-10-20, from
the third alert email: `clip_processor_error ... Twitch clip '...' for
'jynxzi' never finished processing`).
- Measured on prod first (owner ran it, 7 days): 107 `twitch_clip_not_ready`
  against 3,969 `twitch_clip_ready_after`. That is ~2.6% of clips, about 15
  a day.
- The successful clips' ready times end at 42.5s. The tail: 30s x3, 32.5 x2,
  35 x2, 40 x1, 42.5 x1, and nothing at 45 or 47.5 before the ~50s cutoff.
  So waiting longer would recover about none of them; the 50s poll stays.
- Change:
  - `_process_twitch` raises `twitch_clips.ClipNotReadyError` (a
    RuntimeError, deliberately none of the three refusal types, which back
    a channel off or stop it).
  - `run_clip_processor` skips the `clip_processor_error` ERROR for it.
    get_clip's `twitch_clip_not_ready` warning, which now carries `channel`,
    is the log of it. One no longer emails; 20+ in an hour still does.
  - The user's `clip_failed` toast and the file discard are unchanged.
  - `maintenance.why_no_clips` now gets the channel for `not_ready` (new
    lines only).
- Tests: `tests/test_clip_not_ready.py` (5). It runs the real processor loop
  and checks that any other failure is still an ERROR. 6 deliberate
  breakages, all caught. Full suite 3799 passed.
- Open, not done: whether the 107 cluster on a few channels (VODs off would
  fail every clip, and deserves the automod-style back-off and message). It
  is answerable from the logs once `channel` has been on the warning for a
  few days:
  `journalctl -u highlightz --since "3 days ago" --no-pager | venv/bin/python -m src.maintenance.why_no_clips`

## Per-account language: captions and hook titles (2026-10-21)

From luclips' fourth ticket (black screen on iPhone, English subtitles on
Spanish audio, titles not as expected). Owner: "Do the language to
per-account setting. Change the hooks to match the account language setting."

**Verified on prod first** (owner ran `scratchpad/westcol/luclips3.py`, read-only):
- Luc: Pro, `admin=False early_access=False`, so the LEGACY Autopilot edit.
  Saved: `template=hook, title=true, captions=true`. The early-access
  theory (toggles shown ≠ toggles read) was WRONG for him. It is still true
  that `AutopilotScreen`'s `isAdmin` ignores `early_access` while
  `auto_edit.uses_new_edit` honours it; that bites a non-admin early-access
  account, of which there may be none.
- `CAPTIONS_MODEL` unset, so `base.en`. Both of his caption files are
  `lang=en model=base.en`, with English text for Spanish audio.
- `LLM_PROVIDER` unset, so no AI-written titles. The title on his videos is
  `clip_title`: the detector's ENGLISH label ("westcol — Hype Moment").
- **0 clips** for him in clips.json (6,672 clips, read fine): HE removed
  them, and nothing of ours did. Checked on prod 2026-10-21:
  - nginx from his IP shows ~25 `POST /clips/{id}/reject` (reject deletes
    by design), 7 `DELETE /clips/{id}` and 2 `POST /clips/clear-pending`.
  - The journal's `clips_cleared` for his uid: 111, 52, 7, 54 and 200 clips
    in 3 days, the last at 10-21 11:13Z.
  - Each sampled clip id matches one of his requests.
  - His Clip Editor library still holds 7 `clip` copies and 5 Autopilot
    renders; those copies outlive the clip records.
  - Side note: one reject was sent 4x in the same second (200, then 404 x3).
    The Reject button did not lock while its request was in flight, so a
    phone double-tap repeated it. Harmless; locked since (next section).
- iPhone (CriOS 155 on iOS 26.6.2): 35 page loads in the window, nearly all
  right after opening a video in the editor or player. So the page reloads
  after a video is opened, by the phone itself: no code path reloads the
  page (only /login and download redirects). That fits iOS killing the tab
  for memory, or him refreshing a black screen. His one browser export
  POST `/uploads?source=render` got **400** (reason not logged). The
  `render` uploads at 23:32-23:37 are Autopilot's, not exports. Fixes in
  the next section.

**What changed**
- **The setting:** `prefs.language` (src/language.py): `en` (default, so
  every existing account is unchanged), `es`, `pt`, `fr`, `de`, `it`
  (Whisper codes). It rides the existing `PUT /prefs` → `prefs_changed`
  broadcast → `/me` (in refetchAll), so the realtime contract needed no new
  event. `/me.languages` lists `[code, name]` for the pickers.
- **Captions** (src/captions/transcribe.py):
  - `transcribe(video, language=)` and `_run_whisper(language=)`. English
    makes the exact call it always made (base.en, the English prompt, no
    `language` kw).
  - Any other language uses `settings.captions_model_multilingual`
    (`CAPTIONS_MODEL_MULTILINGUAL`, default `base`) with the language FORCED,
    not detected, and no default prompt: that prompt is an English sentence
    and pulls a transcript to English.
  - The two models are cached separately (`_model`, `_ml_model`); the
    multilingual one loads only when an account needs it, which costs a few
    hundred MB of RAM.
  - `load_for(video, language)`: a cached caption in another language is not
    reused. Autopilot (both paths) and Auto Edit re-transcribe it; the
    editor shows it with "These captions are in English. Press ↻ to make
    them in Español." A file with no language recorded counts as English.
  - `--selftest --language es` loads (and first downloads) the multilingual
    model on prod.
- **Hook titles:**
  - `language.localize_title` translates only the detector's own shapes
    (`{channel} — {label}`, `Clip from {channel}`; the channel must match).
    VOD timestamp titles, Twitch titles, typed and already-translated titles
    pass through.
  - Applied when a clip is caught (`StreamWorker._on_trigger`, from the
    account's language), and again where a title leaves the product
    (`autopilot.title_for` / `caption_for`, both editors' auto-edit). So
    clips caught in English before the switch come out translated too.
  - Labels for every language are in `_LABELS`. A new English label without
    translations fails `test_every_detector_label_exists_in_every_language`,
    and every translation is run through `tests/ffparse.py` (French has an
    apostrophe).
- **The AI editor** (only if `LLM_PROVIDER` is set): `brief()` carries
  `"language": "Spanish"`, and SYSTEM tells the model to write the title,
  text, caption and hashtags in it. `builder.build(language=)` passes it to
  both providers.
- **UI:** `LanguagePicker` in the editor's Captions panel (where Luc looked
  for it), in the Auto Edit tab ("Captions and titles in"), and a Language
  card in Settings. All save the one pref. The editor now receives `me`.

**Verified here**
- `tests/test_account_language.py` (16): the real `_run_whisper` with a fake
  model, the real `process_clip` legacy path for a Spanish account (Spanish
  title, captions requested in `es`, Spanish post caption), the real stream
  worker, PUT /prefs plus the broadcast plus /me, and the drawtext parse.
  Three test doubles gained the new `language` argument.
- 17 deliberate breakages, all caught. Full suite 3815 passed; JSX parses.
- In Chromium on seeded data: all three pickers show `Español`. Picking
  Português in one tab updated a second open tab's Settings within a second.
  The editor shows the English-captions note, and nothing overflows at 390 px.
- **Not verified:** the multilingual model on prod (weights download and
  speed), and how well `base` hears Spanish. If it is weak,
  `CAPTIONS_MODEL_MULTILINGUAL=small` hears better for ~2.5x the CPU. Kick
  stream titles are stored through `kick._ascii()`, which strips accents
  ("Campeón" → "Campen"); not touched, because the title on his videos is
  `clip_title` first.

## iPhone: real downloads, Save video, light export, crash screen (2026-10-21)

Owner: "Yes make the fixes" (the iPhone plan from luclips' black-screen
ticket, plus the Reject double-tap lock). What was known: Chrome on iOS
26.6.2 loaded the dashboard 35 times, nearly always right after a video was
opened, and one export's save got a 400 with no reason logged. Two
mechanisms fit: iOS killing the tab for memory, and the tab being sent to a
bare video file. Both are addressed below. Neither is proven on his phone.

**What changed**
- **Real downloads.** `GET /uploads/{id}/file?download=1` sends
  `Content-Disposition: attachment` with the stored display name, plus the
  sniffed container's extension when the name lacks it. Without the
  parameter it is inline, as before. The three upload Download links use
  it: the Scheduler drawer, Auto Edit in the editor, and Auto Edit on a
  clip. Served inline, a tap on Download on an iPhone can open the bare
  video in the tab instead, and going back reloads the dashboard. Clip
  downloads already had this.
- **Save video (iPhone only, `IS_IOS`).** The export is no longer handed to
  a script-clicked blob download. The render still uploads to the server.
  Then "Save video" opens the share sheet from the tap, with nothing awaited
  first; Save Video there puts it in Photos. If the browser cannot share a
  file, the button downloads the server copy as an attachment, and the blob
  download is the last resort. Desktop is unchanged: it still downloads and
  shows "Download again". `IS_IOS` also catches iPadOS, which reports a Mac,
  by its touch points.
- **Light export on phones (`LIGHT_EXPORT`: iOS, plus Android phones).**
  `outputSize(..., light)` gives the 720 class and `hd=false`, so 30 fps and
  10 Mbps on both export paths. That is under half the pixels and half the
  frames of 1080p60, and the muxer holds the whole file in memory. Desktop
  stays at 1080x1920.
- **The section survives a reload.** `savedRoute()` reads sessionStorage
  `hz_route` and accepts only a key of `HEAD` (own property, so `__proto__`
  is refused); blocked storage falls back to Clip Review. An open editor is
  deliberately not reopened: if it is what ran the phone out of memory,
  reopening it would reload again. OAuth returns still override it.
- **Crash screen and reports.**
  - `ErrorBoundary` wraps the screen, keyed by `view`, so the nav keeps
    working and changing section starts fresh. It also wraps the whole app at
    the root render. It shows "Try again" and "Go to Clip Review"; no reload.
  - `window.hzReport` is a plain `<script>` ahead of React and Babel, so even
    a page that never starts reports. It posts to `POST /client-error` with
    `keepalive` and sends at most 8 reports a page, each message once. It
    drops noise: dropped networks and non-JSON replies, which every deploy
    causes under every open tab, plus "Script error." and the ResizeObserver
    warning.
  - The endpoint is signed-in only. It caps the body at 16 KB (counted as
    read, not trusted from the header) and cuts each field short. It accepts
    10 reports per account per 10 minutes and drops the rest with a quiet
    204.
  - Each report is logged as the `client_error` warning. One person's crash
    is only in the journal; 20+ in an hour (a deploy that broke a screen)
    emails.
- **Refused uploads are logged** as the `upload_rejected` warning. It records
  user, status, the reason the user saw, the parse failure's cause, source,
  declared size and UA.
  - This lives in a `StarletteHTTPException` handler that delegates to
    FastAPI's own, so every response is unchanged, and it logs only POST
    /uploads.
  - The handler is needed because one path never reaches `create_upload`:
    FastAPI parses the multipart body first.
  - **Reproduced here:** a phone dropping an upload halfway gets exactly a
    400, "There was an error parsing the body", caused by `ClientDisconnect`.
    Luc's 400 fits that, but it is not proven.
  - A request with no file part is FastAPI's 422 and is not logged.
- **Approve and Reject lock per clip** while their request is in flight
  (`clipBusy`, shared). This is what sent the 4x reject.
- `playsInline` on the three `<video>` elements that lacked it: the Scheduler
  drawer, the Clip Editor library and the Tutorial. Without it, iOS opens its
  own full-screen black player.

**Blast radius.** No change to clip capture, scoring, triggers or posting.
- The new exception handler applies app-wide but calls FastAPI's default
  handler. A test pins an unrelated 403 and the 404 JSON body.
- Desktop export output, downloads and buttons are unchanged, verified in
  Chromium.
- No new WebSocket event and no user-visible server state, so the realtime
  contract is untouched. The crash screen's "Try again" remounts the screen,
  which refetches through its own mount effects.

**Verified here**
- New tests:
  - `tests/test_iphone_black_screen.py` (42) runs the real reporter,
    `savedRoute`, the phone detection, `outputSize` and `saveToPhone` in node.
  - `tests/test_client_errors.py` (8).
  - `tests/test_uploads.py` (+7). These include a raw-ASGI dropped upload,
    which logs `cause=ClientDisconnect`.
- 40 deliberate breakages, all caught. Full suite 3872 passed. JSX parses,
  and the plain script passes `node --check`.
- Chromium with an iPhone profile (Chrome-on-iOS UA, 390x844, touch), on the
  real server: 25 checks passed (`scratchpad/visual/iphone/check.js`).
  - A reload returned to Clip Editor with the editor closed.
  - The export was 720×1280, with no blob download, saved 201, and "Save
    video" shown.
  - Save video handed the file to a stubbed share sheet, and with no sheet
    it downloaded `?download=1`.
  - A forced crash on Feedback showed the card. It was reported with
    `where=feedback` and a stack naming `FeedbackScreen`, and "Go to Clip
    Review" recovered.
  - A double-tap on Reject sent one request.
  - On desktop, the export was still 1080×1920 and still downloaded.
- **Not verified:** a real iPhone. Still unknown:
  - whether WebKit's share sheet takes the file in Chrome on iOS (the
    fallback covers it if not);
  - whether 720p30 is enough to stop the memory reloads;
  - what Luc's 400 was. The next one is logged.

**Reading it on prod**
`journalctl -u highlightz -o cat | grep -E '"event": "(client_error|upload_rejected)"'`

## Security: dependency advisories, and PHP2Shell (2026-10-22)

Owner: "look into the php problem that occurred today and make adjustments
for the vulnerabilities I need my site to be secure", then "I am talking
about the exploits that were recently discovered in the news".

**PHP2Shell does not apply to the app.**
- What it is: CVE-2026-109618 and CVE-2026-109619, unauthenticated remote
  code execution in the PHP engine itself, PHP 5.4 through 8.5.11. Fixed in
  8.2.35, 8.3.36, 8.4.27 and 8.5.12, released 2026-10-21, with exploitation
  attempts reported.
- It is reachable only where PHP serves web requests: Apache mod_php (the
  worst case) or PHP-FPM behind nginx.
- Highlightz has no PHP anywhere in the repo. `deploy/setup.sh` installs
  none, and nginx proxies every request to the Python app.
- Replayed against the app: about 80 scanner probes (WordPress/xmlrpc,
  PHPUnit eval-stdin, ThinkPHP, PHP-CGI `%AD`, `.env`, `.git`, traversal,
  null bytes, odd methods). Every one got 302/404/405/400. No 500, no leak,
  nothing alerting.
- **Checked on the droplet, 2026-10-22** (owner ran
  `dpkg -l | grep -i php; grep -Rn "fastcgi_pass\|php" /etc/nginx/`):
  - No PHP package is installed.
  - The only nginx matches are stock files: `snippets/fastcgi-php.conf`,
    and commented-out lines in `sites-available/default` and `nginx.conf`.
  - Nothing passes requests to PHP. PHP2Shell cannot reach this server.

**The real exposure was in the app's own libraries.**
- The 10-20 audit ran pip-audit on `requirements.txt`. That resolves each
  dependency to the newest version, so it never saw the versions
  production actually pins underneath.
- Auditing the whole lock found 80 advisories in 14 packages:
  `pip-audit -r requirements.lock --no-deps --disable-pip`.
- Two of them, in Starlette 1.0.0 (the framework under FastAPI), were
  reproduced against production's exact set on Python 3.12:
  1. **CVE-2026-48710.** `request.url` was rebuilt from an unchecked Host
     header, and `AuthMiddleware` decided on `request.url.path`. So
     `Host: x/login?` on a signed-out `GET /me` read as /login at the gate,
     while the router ran /me.
     - 9 of 84 GET routes opened: /me, /openapi.json, /docs, /redoc,
       /docs/oauth2-redirect, /demo, /portal, /tutorial/content and
       /feedback/unread-count.
     - Nothing private: every data endpoint checks the session itself, and
       /me returned an empty guest profile.
     - nginx should refuse a Host containing "/". That is unverified on the
       droplet (check below).
  2. **CVE-2026-54283.** `request.form()`'s 1,000-field and 1 MB-per-field
     limits were skipped for urlencoded bodies. One 4 MB POST to the public
     /login (1,000,000 fields) took 6.8 s of the one event loop the site
     and every stream worker share, and +102 MB. nginx allows large bodies,
     so a bigger one can exhaust memory.

**What changed**
- `AuthMiddleware` decides on `request.scope["path"]`, the path the router
  runs. On Starlette 1.0.0 with only this change, the forged Host opened 0
  routes. The upload_rejected log uses the same.
- The lock moves 12 packages to patched releases:
  - starlette 1.0.0 → 1.3.1 (now pinned directly in requirements.txt, not
    left to fastapi's open `>=0.46` range);
  - aiohttp 3.13.5 → 3.14.4, with yarl 1.23.0 → 1.25.1, which it requires;
  - cryptography 48.0.0 → 50.0.0;
  - python-multipart 0.0.28 → 0.0.31;
  - pydantic-settings 2.14.1 → 2.14.2;
  - certifi 2026.4.22 → 2026.10.19 (compromised emSign intermediates);
  - ~~urllib3 2.7.0 → 2.8.0;~~ **reverted the same day:** it broke
    streamlink and with it every recorder (see "Incident: urllib3 2.8.0
    broke streamlink");
  - anyio 4.13.0 → 4.14.2;
  - multidict 6.7.1 → 6.9.1;
  - httplib2 0.31.2 → 0.32.0;
  - pyasn1 0.6.3 → 0.6.4.

  Everything else in the lock is unchanged.
- Left alone, deliberately:
  - python-jose 3.5.0 and ecdsa 0.19.2: no fix exists, nothing requires or
    imports them, so they are leftovers that can't be reached.
  - oauthlib 3.3.1: the advisory is PKCE verification on an OAuth server;
    this app is only a client, and 4.0.0 is a major version.
- Audit of the new set: 5 advisories, exactly those three packages.

**DEPLOY NEEDS A PIP INSTALL THIS TIME.** The usual deploy only resets the code:
```
cd /opt/highlightz && git fetch origin && git reset --hard origin/claude/handoff-context-n4badl && venv/bin/pip install -r requirements.lock && systemctl restart highlightz
```
Rollback (the previous code and its exact packages):
`git reset --hard 99eeada && venv/bin/pip install -r requirements.lock && systemctl restart highlightz`.
The login-gate fix works even if the pip step is skipped; the form-flood
fix needs the new Starlette.

**Deployed 2026-10-22, verified on the droplet:**
- `git log` shows 6b373df.
- `venv/bin/pip show starlette` shows 1.3.1.
- A 2,000-field urlencoded POST to `http://127.0.0.1:8000/login` returns
  400. Before the fix, the old Starlette parsed every field and returned 422.

The droplet now runs `requirements.lock` as committed. A future deploy only
needs the pip step again if the lock changes.

**Verified here**
- After the fix: forged Host 0 of 84 routes. The 1,000,000-field POST
  gets 400 "Too many fields" in 0.01 s with no memory growth. A 5 MB
  field gets 400. A normal sign-in is unchanged (302).
- `tests/test_dependency_advisories.py` (22) covers:
  - the gate on the routed path, with `request.url` patched to lie;
  - the forged Host request itself;
  - field-flood and huge-field refusals;
  - version floors for the 11 packages with applicable fixes;
  - Starlette pinned directly.
- 7 deliberate breakages, all caught. One of them was production's old
  Starlette put back under the form tests.
- The lock installs cleanly from scratch (122 packages resolve), and
  `pip check` is clean. Full suite 3894 passed on Python 3.12 with the new
  lock. JSX parses.
- In Chromium on the new packages, the iPhone check passes 25/25:
  sessions, websockets, uploads, export, downloads and the crash screen.
  The scanner probes give no 500 and no leak.

**Checked on the droplet, 2026-10-22:** nginx refuses the forged Host:
`curl -s -o /dev/null -w "%{http_code}\n" -H "Host: x/login?" http://127.0.0.1/me`
printed `400`. So the CVE-2026-48710 gate bypass was never reachable from
the internet, and the code fix is a second layer. The form flood
(CVE-2026-54283) is NOT stopped by nginx; that one needs the pip install.
Still unverified: nginx's `client_max_body_size` outside /uploads.

## Landing page: keep rate removed (2026-10-22)

Owner: "lets remove the keep rate statistic from the landing page".

**What was removed.** The share of judged clips that streamers kept, all
users together, published once 50 clips had been judged. Every place it
reached a visitor is gone:
- It was the second of the three big figures (`_bignums_html`). "7 live
  signals in every score" takes the slot, as it always did whenever the
  rate was withheld. The figures are now clips captured, channels on Pro
  and live signals.
- The hidden `#stat-kept` tile in the stats band, the server-side reveal in
  `render_landing`, and the page script that refreshed it.
- `kept_pct` and `kept_sample` from the public `GET /landing/stats`, which now
  returns `{"clips_total": N}` only. A public endpoint still serving the
  number would still be publishing it.
- `public_keep_rate()` with its cache and 50-clip floor, and
  `stream_stats.overall_totals()`, which nothing else used. They are in git
  history before this commit if the number is ever wanted back.

**Kept:** the per-user and per-channel keep rates in the admin console
(`totals_by_user`, the Users table and the channel breakdown). They were
never public. The ledger records exactly what it did. The landing page no
longer reads the stats ledger at all, so a render is a little cheaper.

**Verified**
- `tests/test_landing_keep_rate.py` was rewritten to pin the removal (5
  tests). It seeds a ledger the old code would have published (67%) and
  checks:
  - no figure, tile or `data-kept` on the page;
  - the three captions in order;
  - `/landing/stats` is exactly `{"clips_total": N}`;
  - the script no longer reads `kept_pct`;
  - the admin rate is still 67%.
- 3 deliberate breakages caught: the figure back, the endpoint field back,
  the tile back.
- The two tests that pinned the old markup were updated
  (`test_landing_hero`, `test_public_exposure`).
- In Chromium at 1440 and 390 px: the stats band shows four tiles, the big
  numbers show 48,213 / 10 / 7, no "kept" text anywhere on the page, no
  sideways scroll and no script errors. The landing scripts pass
  `node --check`.

## Incident: urllib3 2.8.0 broke streamlink (2026-10-22)

**The alert:** `clip_recorder_streamlink_stderr` and
`clip_recorder_process_died`, 20 each between 14:33 and 14:37 UTC, on
korekore_ch:

`error: Unable to open URL: https://….playback.live-video.net/….m3u8
(type object 'Urllib3UtilUrlPercentReOverride' has no attribute 'sub')`

The exit codes were streamlink_rc 1 and ffmpeg_rc 183. 183 is ffmpeg's
AVERROR_INVALIDDATA: its input was empty.

**Cause: the security upgrade above.** It moved urllib3 2.7.0 → 2.8.0.
- streamlink 8.4.0 (`streamlink/session/http.py`) replaces urllib3's
  private `_PERCENT_RE` with a class that implements only `subn`, the one
  method urllib3 2.0–2.7 called on it. 2.8.0 also calls `_PERCENT_RE.sub`
  in `_idna_encode` while normalizing any host name. So inside streamlink,
  every URL with a host name failed to parse.
- Every process that runs streamlink failed on every channel, not just
  korekore_ch:
  - clip recorder: no video files; Kick clips depend on it entirely;
  - audio meter: the detector ran on chat without its audio signal;
  - clip fetch (Download/fetch);
  - VOD Scanner audio.
- Twitch clip creation kept working; it calls the API through aiohttp.
- Window: from the 6b373df deploy with its pip install until this fix is
  deployed.

**Why nothing caught it:** no test ran streamlink against a host name.
- The suite only checks the recorder's own logic.
- The browser pass does not run live capture.
- The security check added before the upgrade was a vulnerability scan; it
  never checks compatibility.

**Proven both ways, on production's package set:**
- `parse_url` of the alert's URL under streamlink's patch: AttributeError on
  2.8.0, fine on 2.7.0.
- The real CLI (`streamlink --stdout hls://http://localhost/…m3u8 best`)
  against a local HLS stream:
  - 2.8.0: exit 1, 0 bytes, the alert's exact line;
  - 2.7.0: exit 0, the whole 79,524-byte segment.

**Fix:** urllib3 back to 2.7.0 in the lock, which is what recorded fine
until that morning. Its three advisories are accepted for now: they concern
malicious servers answering a streaming or proxied client, and here it
talks to Twitch's and Kick's CDNs, AWS and Google. The floor test no longer
covers urllib3, with the reason in a comment.
- `tests/test_streamlink_urllib3.py` (2) checks two things through
  streamlink's own patched session:
  - the alert's exact URL shape parses;
  - a playlist fetched by host name from a local server comes back.
- Both fail on 2.8.0 with the production error and pass on 2.7.0.
- Full suite 3877 passed. The test env equals the lock.

**Deploy with the pip step:**
```
cd /opt/highlightz && git fetch origin && git reset --hard origin/claude/handoff-context-n4badl && venv/bin/pip install -r requirements.lock && systemctl restart highlightz
```
Then `venv/bin/pip show urllib3 | grep Version` should print 2.7.0. Each
live channel logs `clip_recorder_pipeline_up`, and
`clip_recorder_streamlink_stderr` stops.

**The follow-on alert** was `clip_file_skipped why=buffer_miss`, 20 times on
korekore_ch between 14:34 and 14:46 UTC. It is the same outage: each caught
moment's video is cut from the recorder's rolling buffer
(`StreamWorker._cut_clip_file`), and a dead recorder leaves nothing to cut.
Recovery is per platform:
- **Twitch:** the clips exist (made through the API), and their video can be
  fetched from Twitch after the fix (`src/clips/fetch.py`, also streamlink).
  Autopilot's sweep (`_fetch_missing`) does it for approved clips; for any
  other clip, Download does it.
- **Kick:** there is no clip API, so the buffer is the only source and
  those moments have no video. korekore_ch's stream is on
  `*.playback.live-video.net` (Amazon IVS, which is Kick's).

A few `buffer_miss` right after any restart are normal, because the buffer
starts empty. They should stop within a clip length, and `clip_file_ready`
should follow.

**Way forward:** streamlink 8.6.2 reworked the override, and `parse_url`
works there with urllib3 2.8.0. Moving both together is the route back to
the urllib3 fixes. But 8.6 also changes the Twitch and Kick plugins, so try
it against a live stream before it goes in the lock. The new test file
guards the pair either way.

## Open: "way too many clips rejected recently" (2026-10-22)

Owner: "we are getting way too many clips rejected recently". Still an
audit: nothing in detection has changed, and nothing will until data says
what to change.

**What changed recently that touches which moments become clips:**
- No change to the scoring formula, weights or thresholds in the last 21
  days (`git log -- src/trigger src/ingestion …`).
- Kick chat moved to signed webhooks on 2026-10-14 (67ca770), so Kick's chat
  rate now comes from a different source.
- On 2026-10-22, the streamlink outage (previous section) killed the audio
  meter. A dead meter scores audio 0 (`engine._build_signals`), so on its
  own it means fewer triggers, not worse ones. It does leave Kick moments
  with no video, which a user can only reject.
- Users' own clear-outs: luclips rejected about 25 and cleared about 420 in
  three days (the 2026-10-21 notes).

**The tool:** `venv/bin/python -m src.maintenance.rejection_report
[--days 7] [--before 14]`. Read-only; it reads `stream_stats.jsonl`,
`training_log.jsonl` and the account names. For the last N days against
the M before, it reports:
- per-day caught, kept, rejected, cleared, aged out and keep rate;
- the channels with the most rejections, each with its keep rate before and
  after and the median time from capture to reject (seconds is a clear-out,
  hours is a verdict);
- keep rate by platform;
- trigger score, leading signal and "no audio" share, for kept against
  rejected clips.

Then `analyze_training_log --days 7` gives per-signal separation.
`tests/test_rejection_report.py` (6) covers it on a made-up ledger,
including a window across New Year.

**Result (owner ran both, 2026-10-22; last 7 days vs the 14 before):**
- **The rate did not change.** 8% of judged clips were kept (20 of 255),
  against 9% (6 of 68) before; July was 0.6%. What changed is the number of
  verdicts.
- **One account.** luclips made 219 of the 235 rejections, on three large
  Spanish-language Kick channels: davooxeneize 152 (7% kept), lacobraaa 37
  (5%), westcol 30 (17%, up from 4%). These are verdicts, not clear-outs:
  the median capture-to-reject time is 11–67 h. The rest is hamdisn (14 on
  Twitch) and gg323288 (2).
- **Chat-led clips are the junk.** Clips led by CHAT_VELOCITY were kept
  5.7% of the time (12 of 209), AUDIO_SPIKE-led 20.8% (5 of 24). AUC:
  SENTIMENT 0.64, AUDIO 0.60, trigger_score 0.60, virality 0.66,
  CHAT_VELOCITY 0.40 and KEYWORD 0.41 (both inverted). Chat velocity
  averages about 0.96 on kept and rejected clips alike, the July
  "saturated for everything that fires" finding again. That is selection,
  not proof that chat is always pinned.
- **Score does not separate them** (median 80.7 kept vs 79.2 rejected), so a
  higher bar cuts keepers as fast as junk: at T=80, 11 of 20 keepers are
  left and 127 of 235 rejects cut. The per-channel sensitivity dial (−3..+3,
  ±8% per step) therefore buys fewer clips, not better ones.
- **Most output is never judged.** About 11,600 caught in 7 days, 3,425
  cleared with Clear queue, 255 reviewed.
- 9% of the rejected clips had a zero audio signal (the outage window, or
  silence).

**Open decision (owner's):** July's "volume must not fall" is the reason
CHAT_VELOCITY carries 38 of the 110 points. The options are:
1. Leave the formula and turn sensitivity down on luclips' three channels
   (fewer clips, the same ratio).
2. A pool-preserving shift from chat toward audio, sentiment and viewers.
   It costs volume on chat-driven channels. It needs 60+ keepers first: run
   `analyze_training_log --days 30` and with no `--days`, then
   `simulate_weights` with a candidate added to its CANDIDATES table.
3. Make per-channel learning lean off the signal its owner keeps rejecting.
   This was softened in July ("it adjusts too hard").

Recommended: 1 now, and the data step of 2, to see whether the pattern holds
beyond one account's three channels.

## iPhone exports had no sound: WebKit's AAC config (2026-10-22)

Found while chasing luclips' support email, forwarded by the owner: "The
clips have audio when I preview them inside Highlightz. After downloading
them, the video files have no sound … This happens with all my Kick clips."
**The prod check then ruled it out as his cause** (see "Prod result" at the
end). The bug is real for anyone exporting from the Clip Editor on an iPhone
or in Safari, and the fix stands on its own.

**Where a download could lose its sound**
- The preview plays the clip's own file (`/clips/{id}/file`). The card's
  Download serves the same bytes with `?download=1`, so a clip downloaded
  from its card cannot lack sound its preview has.
- Autopilot's render maps `[0:a]` and encodes AAC with ffmpeg. With no audio
  in the source it fails instead of going silent.
- The Clip Editor's export is encoded in the browser. On an iPhone (every
  iPhone browser is WebKit), `frameAccurateSupport` picks MP4: VideoEncoder
  for H.264, AudioEncoder for AAC, and the vendored mp4-muxer.

**The mechanism**
- mp4-muxer builds a correct AAC config itself, then `Object.assign`s the
  encoder's `decoderConfig` over it. It writes the encoder's `description`
  verbatim as the track's AudioSpecificConfig (the DecoderSpecificInfo in
  `esds`).
- Chrome's description is that 2-byte config: `11 90` means AAC-LC, 48 kHz,
  stereo.
- WebKit's is the whole CoreAudio magic cookie, an MPEG-4 ES_Descriptor (tag
  `03`) wrapped around it. That is WebKit bug 302253, filed 2025-11. It was
  fixed in WebKit main on 2026-10-22 (PR 77282,
  `extractAudioSpecificConfigFromESDescriptor`) and is in no shipping iOS.
- Read as an AudioSpecificConfig, `03 …` is audio object type 0. ffmpeg says
  "Audio object type 0 is not implemented"; the track reads 22050 Hz, 0
  channels, and nothing decodes it. So every MP4 that WebKit encoded (iPhone,
  or Safari on a Mac) has a sound track nothing can open: silent in Photos,
  editors and every upload pipeline.
- **Why it was never seen here:** this container's Chromium has no AAC
  encoder, so every export test ran the WebM branch (VP9 + Opus). The MP4
  branch was "unverified here, on purpose stated" since 2026-09-15.

**The fix (`aurora_html.py`)**
- `aacAudioSpecificConfig(desc)`:
  - a description that is an AudioSpecificConfig passes untouched;
  - an ES_Descriptor, DecoderConfigDescriptor or bare DecoderSpecificInfo is
    unwrapped, the way WebKit's fix does it;
  - anything else returns null.
- `aacExportMeta(meta)` applies that to each audio chunk's metadata on the
  MP4 branch only. With no usable description it removes the key, so
  mp4-muxer keeps its own AAC-LC config. Setting `undefined` instead would
  overwrite that config with nothing.
- `_reportExportAudio`: a failed decode or encode of the export's audio used
  to be swallowed, and the export went out without sound and said nothing.
  It now also sends `client_error kind=export_audio` through `hzReport`. The
  output is the same as before; only the journal line is new.

**Blast radius.**
- Changed: only the frame-accurate export's MP4 branch, and only its audio
  config.
- Chrome's description passes through, and its MP4 is byte-identical with or
  without the fix (tested).
- Unchanged: the WebM branch, the MediaRecorder path, server renders, clip
  files, capture and scoring.
- No server state and no WebSocket event.

**Verified here**
- Reproduced at the file level: real AAC-LC frames from ffmpeg, muxed by the
  vendored mp4-muxer.
  - With WebKit's description, ffmpeg cannot open the track.
  - With Chrome's, it decodes, with the tone at −21 dB.
  - With WebKit's passed through the shipped `aacExportMeta`, the file is
    byte-identical to Chrome's (creation times pinned).
- `tests/test_export_audio_config.py` (6) runs the real JS cut out of
  `aurora_html.py`. It covers:
  - every descriptor shape the spec allows, and the refusals;
  - the metadata key handling and the wiring;
  - the end-to-end mux.
- Three deliberate breakages, each caught: no unwrap, not wired, and
  `undefined` instead of removing the key.
- `tests/test_export_audio_check.py` (5) covers the prod check on real files
  of each kind, and that it writes nothing.
- Full suite 3894 passed. JSX parses.

**Not verified:** a real iPhone.
- That iOS 26.6.2 hands over the descriptor comes from WebKit's bug and fix;
  it was not run here.
- WebKit's Opus description was not examined. The WebM branch only runs
  where AAC encoding is missing.

**The check** (read-only):
`cd /opt/highlightz && venv/bin/python -m src.maintenance.export_audio_check <username>`
- It lists the edited videos in his library, each marked as a browser export
  or a server render by the ffmpeg tag. It also lists the clip files he
  downloaded.
- For each file it gives the AAC config and the result of decoding 20 seconds
  under `nice`. `BROKEN (WebKit)` is this bug.
- A browser export showing `no audio track` or `silent` is a different
  mechanism. Then run `journalctl -u highlightz -o cat | grep export_audio`
  after his next export.
- **Existing files stay broken; re-export them.** The source clips are fine.
  A broken file flagged in the Scheduler would post silent.

**Prod result (owner ran the check for luclips, 2026-10-22): not his.**
- No edited videos in his library in 14 days: no Clip Editor export of his
  reached the server, and no Autopilot render is left either.
- His downloads were the clip files themselves (the Download button), 5 in
  14 days, all Kick. Four were evicted since.
- The one still on disk (westcol, 10-22 16:55 UTC) is AAC-LC 48 kHz stereo,
  mean −17 dB, peak 0 dB. The sound is in the file, and it is the same file
  the clip modal's preview plays (a plain `<video src=/clips/{id}/file>`,
  no Web Audio).
- **Open: where it goes silent.** Leading guess, unverified: the iPhone's
  silent mode.
  - A `<video>` element plays through the ringer switch. WebKit bug 237322
    records the split: media elements audible, Web Audio muted.
  - The Photos app starts videos muted when the phone is silenced.
  - The owner is asking luclips which device and app play it silent, and
    whether TikTok gets it silent too. nginx's user agent on the 16:55
    download says which device made it.

## A burst of `twitch_clip_not_ready` on jynxzi, and the poll moved off the queue (2026-10-23)

Alert email: `twitch_clip_not_ready` x21, 11:07–12:23 UTC, 20 in one hour.
The example is jynxzi, slug `NaiveSpikySageShazBotstix-GTL59poWclA1cZpE`,
waited 50 s. The baseline (measured 2026-10-20) is about 15 a day, 2.6% of
clips, and the 10-20 alert was jynxzi too.

**What the warning means.** Create Clip answered 202, and Get Clips never
showed a playable clip (url, thumbnail and a duration) in ~50 s. The job
fails with `ClipNotReadyError`: the user gets a `clip_failed` toast and the
moment's file is discarded. Since 10-20 this is a warning, so only 20+ in an
hour emails.

**Nothing on our side has been shown to change.**
- The poll and the cutoff are as they were on 10-20.
- The 10-22 deploys touched the Python packages (aiohttp 3.14.4 among them).
  A broken Get Clips call would fail every channel from that deploy on, and
  the first email came about 21 hours later.

**The tool:** `src.maintenance.clip_not_ready_report` (read-only).
`cd /opt/highlightz && venv/bin/python -m src.maintenance.clip_not_ready_report --hours 6`
- It reads the journal for the window and joins each Twitch request to its
  job, account and outcome.
- It asks Get Clips what became of the lost slugs: finished late, ghost, or
  never made.
- Since its second version, it also measures the queue (see below) and
  splits requests by account.
- `tests/test_clip_not_ready_report.py` (8) covers it. Each version's three
  deliberate breakages are caught.

**First run (owner, 2026-10-23, 6 h, 10:00–16:00 UTC).**
- Twitch requests: 27, 56, 69, 75, 74, 72 and 15 per hour.
- Not ready: 0, 8, **31**, 2, 4, 0 and 0. That is 44 on jynxzi (377
  requests, 2 accounts) and 1 on phantasm__ (11 requests).
- **Never made, not slow.** Get Clips has 44 of the 45 as never made and 1
  as finished late.
- Ready times were median 5 s, 90th 7.5 s, slowest 27.5 s. Twitch's own
  docs say to treat a clip missing after 15 s as failed.
- The lost requests run back to back exactly 56 s apart (12:41:39, 12:42:35,
  12:43:31, 12:44:27). That is one failed job after another.
- **"Crowding" is ruled out, and its metric was an artifact.** The first
  version split each channel's rate into requests within 10 s of another
  (0% of 241 failed) and lone ones (32% of 136).
  - `run_clip_processor` is ONE loop over one queue for every account,
    channel and platform, and `get_clip` polls inside it.
  - So two of our Create Clip calls are never in flight at once.
  - A success puts the next request ~10 s later, and a failure puts it ~56 s
    later, so failures look "alone" by construction.
  - The metric is gone.

**What a lost clip costs everyone else.** Each one holds the single
processor for ~56 s: post-roll, Create Clip, then 20 polls 2.5 s apart. Every
job behind it waits, Kick ones included. A job older than
`MAX_CLIP_JOB_AGE_SECS` (90 s) is dropped as stale, and the user is told
"missed: backlog". Jobs that do get through create their Twitch clip late,
and Twitch captures the last ~30 s at call time. In the 12:00 hour, 31
losses held the queue for about 29 minutes. The second version prints, per
hour:
- minutes the queue was held by lost clips;
- every job's wait to start (median, 90th, max);
- stale drops (by channel) and queue-full skips;
- and a requested/not-ready grid per account. Both accounts failing in the
  same hours points at the channel or Twitch; one account failing while the
  other succeeds points at that account.

**Second run (owner, 2026-10-23, 10 h, 06:00–16:00 UTC): verdict.**
- **Twitch, on jynxzi's stream, about 11:00–12:45, with stragglers to
  14:04.** Nothing failed 06:00–10:59 or after 14:04.
- The two accounts on jynxzi failed in the same hours and in the same
  proportion:
  - lamborghiniandy 25/4, 34/15, 38/1, 37/2;
  - Bloodworthhh 25/3, 35/16, 37/1, 37/2.
  So it is not one account.
- It is not our request volume either: 13:00–15:00 carried more requests
  (72–75 an hour) with 0–4 failures.
- The one other failure was hamdisn on phantasm__ in the same 11:00 hour.
- **The queue cost, measured.**
  - Lost clips held the queue 7.4, 28.8, 1.9 and 3.7 minutes in the four bad
    hours.
  - Job waits (median 0 s, 90th 10 s on a normal hour) rose to a median of
    10 s, a 90th of 56 s and a max of 86–90 s.
  - **9 moments were dropped as stale**: 7 at 12:00 and 1 each at 13:00 and
    14:00 (jynxzi 5, gaules 2, phantasm__ 2).
  - A Twitch clip whose job waited more than ~25 s was also made of the
    wrong 30 s: Twitch publishes the last 30 s at the call, and post-roll
    is ≤5 s. These count as ready, so the report cannot see them.
- **Volume, for context:** 521 Twitch requests on jynxzi in 10 h from two
  accounts, about one per account every 2.3 minutes, all day. That is why
  one channel's bad hour fills the queue.
- **Unrelated, but large:** 180 `clip_skipped_queue_full` in the 10 h. Those
  are moments skipped because an account's review queue was at its plan
  cap. That is working as designed, and the report does not say whose.

**DONE (owner: "yes make the background-check change"): the poll runs off
the queue.** Create Clip is the time-critical step, since Twitch captures at
the call; the poll is not.

- **The processor (`src/processor/clip_processor.py`):**
  - `start(job)` does what must happen in the queue's order. On Kick that is
    the whole job. On Twitch it is the token, broadcaster id, post-roll and
    Create Clip, and it returns a `PendingTwitchClip`.
  - `PendingTwitchClip.finish()` is the old poll plus filling in the record.
    It raises `ClipNotReadyError` as before, and it stamps `requested_at`.
  - `process(job)` is start + finish in one piece, for direct callers and
    tests.
- **The queue (`src/main.py`):** `run_clip_processor` hands a
  `PendingTwitchClip` to `_finish_twitch_clip` as a tracked task (`_finishing`)
  and starts the next job at once.
  - What the queue did after its poll now lives in helpers both paths call:
    `_clip_succeeded` (refusals cleared and announced, `notify_clip_ready`),
    `_log_clip_error` (no ERROR for not-ready), `_tell_clip_failed` (the toast)
    and `_discard_clip_file`.
  - The loop's `finally` skips handed-off jobs; the finish owns their file.
- **Three things the one-at-a-time order used to guarantee, kept on purpose:**
  - **The review-queue cap stays exact.** `_twitch_in_flight` counts clips
    created and not yet stored or lost per account. The pre-check adds them
    to `pending_room`, so a full queue still never leaves an orphan clip on
    the user's Twitch account.
  - **Get Clips load is bounded.** At most `_POLL_SLOTS` (6) checks run at
    once, at most ~144 Helix calls a minute. Beyond that a check waits for a
    slot; the queue does not.
  - **A success cannot erase a newer refusal.**
    `clip_refusals.clear(channel, older_than=requested_at)` keeps a refusal
    recorded after Twitch accepted the clip. Without the bound, a success
    landing a minute late could take a current automod or classification
    banner off the user's screen.
- `_FINISH_TIMEOUT_S` = 120 s is a net; get_clip gives up after ~50 s by
  itself. The poll length is unchanged: it no longer holds anyone, and on
  10-20 a few clips took 30–42.5 s.
- `clip_not_ready_report`'s per-hour column is now "waited on not-ready".
  That time held the whole queue before this change and holds only the lost
  clip after it.
- **Blast radius:**
  - Changed: Twitch clip jobs after Create Clip, i.e. when they are stored,
    from where, and what the queue waits on.
  - Unchanged: what is stored, the events (`clip_ready`, `clip_failed`,
    `refusals_changed`) and their scope, the toasts, the log lines, the
    files, Kick, scoring and triggers.
  - New: Twitch clips can land out of trigger order. The dashboard sorts by
    `created_at`, and `notify_clip_ready`'s dedup is order-blind.
  - A restart mid-check cancels it and discards the file, as a restart
    mid-poll always did.
- **Verified here:**
  - `tests/test_clip_finish_off_queue.py` (7) runs the real loop:
    - the next job starts while a check is still running;
    - a finished clip is stored with its Twitch fields and keeps its file;
    - a lost clip is toasted, discarded and no longer counted;
    - an in-flight clip fills the 20th slot, so the next moment is skipped
      as full while another account's job goes on;
    - with 2 slots, 4 jobs all start and only 2 checks run at once;
    - Kick is still finished in line;
    - a refusal newer than the 202 survives.
  - `test_clip_not_ready.py` now drives a real `PendingTwitchClip` through
    the hand-off.
  - Source-order tests now point at `processor.start(job)` and
    `_clip_succeeded`. The fake processors use `start`: with `process` they
    were passing on an AttributeError.
  - Six deliberate breakages, each caught: polling inline again, the cap
    ignoring in-flight clips, no slot limit, the loop discarding handed-off
    files, a success clearing newer refusals, and in-flight counts never
    dropping.
  - Full suite 3909 passed.
- **On prod after the deploy:** in a bad hour, `processing_clip_job` lines
  keep coming seconds apart while `twitch_clip_not_ready` lands ~50 s after
  each request. `clip_not_ready_report` should show the queue's waits near 0
  and no stale drops from it.
- **Still open, the owner's call:**
  - a per-channel pause after a run of failures (fewer wasted Create Clip
    calls and toasts in a bad hour);
  - keeping our own captured file when Twitch never makes the clip (as on
    Kick; a product decision).

## Campaign requests: streamers fund campaigns (2026-10-23)

Owner: "lets start creating the other side of the marketplace where streamers
can come and submit campaigns for users to go and clip. I basically would
charge a streamer a flat fee ... and we would take a small percent like 2-5%
added on ... explained on a new tab in the landing page ... let the streamers
be able to request a campaign ... after they sign up with an account (which
they can do for free) ... they can also choose the amount of money they want
to put into the campaign."

**The flow.** `submitted → approved → (paid) → published`, with
`changes_requested` (admin; the streamer edits and resubmits), `declined`
(admin, note required) and `cancelled` (the streamer withdraws, any time
before payment). Payment comes AFTER approval, so a declined request never
needs a refund. Paying is what publishes: the request becomes an ordinary
published campaign (`src/campaigns`, `request_id` on it), so the existing
marketplace, posting rules and entries all apply unchanged. An admin can
also publish without payment ("comped": partners, tests).

**The money.** The budget IS the prize pool, 100% to winners. The fee is on
top: `CAMPAIGN_FLAT_FEE_USD` + `CAMPAIGN_FEE_PCT` of the budget. The quote is
computed in whole cents (percentage rounded half up), fixed at submit and
re-quoted only when the streamer edits. A Stripe payment publishes only if
the request is `approved` AND `amount_total` equals the quote's `total_cents`;
anything else logs an error (which emails the owner) and publishes nothing.

**Settings:** `CAMPAIGN_REQUESTS_ENABLED=false` (admins always see
everything; off means no Promote screen, /promote 404, no Campaigns tab on
the public bars, not in the sitemap), `CAMPAIGN_FLAT_FEE_USD=0`,
`CAMPAIGN_FEE_PCT=5`, `CAMPAIGN_MIN_BUDGET_USD=100`,
`CAMPAIGN_MAX_BUDGET_USD=50000`. **The fee is the owner's decision: 5% of the
budget and no flat fee** ("make the fee for the campaigns be 5% not 25$ +
5%", 2026-10-23; it shipped first as a $25 placeholder + 5%). With no flat
part, no "Campaign fee" row is shown anywhere and Stripe gets two lines
(prize pool, 5% fee); setting a flat fee later brings the row back. The
budget range is still a placeholder. The public page, the form, the
checkout and the tests all read these; nothing types a price.

**Code.**
- Store and rules: `src/campaigns/requests.py` (campaign_requests.json +
  campaign_request_images/). Limits: 5 open requests per account and 10
  sent a day (each emails the owner, so send-and-withdraw cannot flood
  the inbox), 5 channels, 20 prize places of at least $1 that must add up to the budget
  exactly, 1–60 days, start within 180 days.
- API (`src/dashboard/api.py`, "Campaign requests" section):
  `GET/POST /campaign-requests`, `PUT /campaign-requests/{id}`,
  `POST …/withdraw`, `POST|GET …/image`, `POST …/checkout`,
  `GET …/paid?session_id=` (Stripe's return), and admin
  `GET /admin/campaign-requests`, `POST /admin/campaign-requests/{id}/`
  `approve|changes|decline|comp|check-payment`.
- Stripe (`src/billing/stripe_billing.py`): `create_campaign_checkout`
  (mode=payment; three line items: prize pool, flat fee, % fee; metadata
  `kind=campaign_request`, request id, user id on the session AND the
  PaymentIntent), `campaign_checkout_session`, `expire_checkout`. Calls run
  in a worker thread.
- **Paying is safe against the usual races.** Opening a new checkout expires
  the previous one; if the previous one was already paid (webhook not here
  yet) it publishes instead of charging again. Withdrawing, asking for
  changes, declining or comping expires any open checkout. A second
  successful payment for a published request logs `campaign_paid_twice`
  (refund by hand). The redirect back (`…/paid`) only acts on a session
  whose metadata names this request AND this account.
- **Webhook:** `_process_stripe_event` handles `checkout.session.completed`
  and `checkout.session.async_payment_succeeded` with
  `metadata.kind == "campaign_request"`. **The Stripe webhook endpoint must
  have `checkout.session.completed` enabled** (Dashboard → Developers →
  Webhooks). Without it, the redirect back still publishes, and the admin
  queue's "Check payment with Stripe" covers a payer who never came back.
- Realtime: `campaign_request_updated` (scoped to the owner, carries the
  status and a sentence the dashboard toasts) on every change;
  `campaigns_changed` when one is published. The admin page polls with the
  campaigns list (30 s), but not while a note is being typed.
- The owner is emailed (ALERT_EMAIL_TO, via `alerts.send`) on every new
  request and every payment. **Streamers are not emailed**: the alert sender
  is Resend's sandbox address, which can only reach the account owner. They
  hear back in the dashboard, live, and on reconnect.

**Public page: /promote** (`src/dashboard/promote_html.py`, "Campaigns" tab).
Hero with an example campaign card and its real quote, five steps, a fee
calculator (the same cents arithmetic as `quote()`, pinned by a test), what
the streamer controls, why Highlightz, an 11-question FAQ, JSON-LD
(Service + FAQPage). "Request a campaign" → `/login?next=promote` →
sign-in (Twitch, Kick or password) → `/?view=promote&new=1`, which opens the
form. `next` is a key in `_AFTER_SIGN_IN`, never a URL.
- The tab is on every copy of the public bar and footer (landing, legal
  shell, /tutorial, /compare, /blog, /promote) through two markers each,
  filled per request by `src/dashboard/site_nav.campaigns_tab`.
- **The bar was re-measured with nine tabs:** 1216 px at the small size and
  1457 px at the large one. Links now never wrap (`white-space:nowrap`),
  collapse at ≤1240 px (was 1000; links had already been folding onto two
  lines on laptops) and switch to the large size at ≥1480 px (was 1360).
  Swept 1024–1920 px on all six pages: no wrap, Get started always on
  screen. Phones still have no menu for the bar's links (as before); the
  footer carries the Campaigns link.

**Dashboard: Promote** (`PromoteScreen` in aurora_html.py; nav item for
`canPromoteFor(me)`). The request list with a Sent → Approved → Paid → Live
track, the admin's note, Pay / Edit / Withdraw / Details, and a seven-part
form (channels, the campaign, budget and prize split with presets, where and
when, required tags, judging, contact + terms) beside a live bill. A
streamer on Promote, or with any request, never gets the first-run "Add a
channel" screen; first-run shows a plain link to Promote.

**Admin: Campaigns tab → "Requests from streamers"** above the campaigns
list: filters (needs review / waiting on the streamer / published / closed),
the full request, the account, the quote, payment state and history, and
Approve / Ask for changes / Decline / Check payment / Publish without
payment, with a note the streamer sees. It warns when CAMPAIGN_REQUESTS,
CAMPAIGNS_ENABLED or Stripe is off.

**Legal (drafted here; the owner should review before launch).** Terms
§4A "Campaigns" (review, price, budget = prize pool, judging, unwon prizes
refunded, refund in full before the start and none after, licence to clip,
no promised results, prize eligibility). Privacy §1 "Campaign requests" and
§4 retention. All three documents re-dated October 23, 2026 (they must
match; `test_tiktok_claims` updated). Account deletion, by the user or by
an admin, now deletes unpaid requests (and expires their checkouts) and
keeps paid ones, as the Privacy Policy says.

**Not built (the clipper half is unchanged):** entries for clips posted
outside Highlightz, view counts, leaderboards, winner selection and payouts
are all still manual, as are refunds (Stripe dashboard). A paid campaign is
a promise to judge and pay; `CAMPAIGNS_ENABLED` must be on or no clipper
sees it (the admin queue warns).

**Verified:**
- `tests/test_campaign_requests.py` (60): pricing and rounding, every form
  rule, the daily cap, the state machine, publishing (exact amount, idempotent, picture
  copied), privacy of requests, admin-only until switched on, checkout
  (expire-on-reopen, paid-not-charged-again, no Stripe → 503), the redirect
  back (unpaid, wrong account, wrong amount), the webhook (once, retries),
  double payment flagged, comp and check-payment, sign-in `next`, the
  public page and its prices, the tab on every bar, the legal text, account
  deletion, and the dashboard/admin wiring.
- `test_design_tokens` now also holds /promote to the spacing and palette
  rules; the first-run test reads the gate by prefix (a second prop).
- Browser (Chromium, a throwaway server with the flags on): a free account
  went /promote → form → submit; an admin in another browser asked for
  changes, then approved, then published; the streamer's tab, never
  reloaded, followed each step live and found the campaign in the
  marketplace. No console errors; no sideways overflow at 1440 or 390.
  /promote at 1440, 1180, 1024, 768, 390 and 360: no overflow; the
  calculator matches `quote()` to the cent ($1,234.56 → $1,321.29 at the
  first $25 + 5%; → $1,296.29 at 5% alone, re-checked after the change).
- JSX parse, admin script parse, realtime contract, full suite.

**To launch (owner):**
1. Confirm the budget range ($100–$50,000). The fee is decided (5%, no
   flat fee): if `CAMPAIGN_FLAT_FEE_USD=25` was ever added to
   `/opt/highlightz/.env`, delete that line or set it to 0.
2. Review Terms §4A and the Privacy additions.
3. Enable `checkout.session.completed` on the Stripe webhook endpoint.
4. Make sure `CAMPAIGNS_ENABLED=true` (clippers must see the marketplace).
5. Set `CAMPAIGN_REQUESTS_ENABLED=true` and restart. Before that, an admin
   can try everything: /promote and the Promote screen work for admins.

### Stripe set-up for campaign payments (2026-10-23)

Owner: "i need to set it up with stripe now". Nothing new in `.env`: campaign
payments use the subscriptions' `STRIPE_SECRET_KEY` and
`STRIPE_WEBHOOK_SECRET`. What Stripe needs is two more events on the SAME
webhook endpoint (`https://highlightz.app/billing/webhook`):
`checkout.session.completed` and `checkout.session.async_payment_succeeded`.
**Never a second endpoint for campaigns**: it signs with its own secret and
this server verifies one.

- **The check:** `venv/bin/python -m src.maintenance.stripe_campaign_check`
  (read-only, never prints a key). It reports the key mode, whether the
  account can take cards and pay out, its statement descriptor, the
  endpoint and its events, the campaign switches, the fee, and whether the
  owner's emails are configured. `--add-events` adds the two events to the
  existing endpoint, keeping every event it has. Exit 0 = ready.
  `tests/test_stripe_campaign_check.py` (13).
- Turning `checkout.session.completed` on also sends it for every
  subscription checkout. That event is answered 200 and touches nothing
  (pinned by a test): the campaign branch needs `metadata.kind ==
  "campaign_request"`, and `sync_subscription_event` ignores it.
- Checkout changes: the campaign calls use `client.v1.checkout.sessions`
  (the un-deprecated path in stripe 15.2.0); Stripe emails the streamer a
  receipt (`payment_intent_data.receipt_email` = the request's contact
  email, sent whatever the account's email settings); and a saved
  `stripe_customer_id` Stripe no longer has is dropped for that checkout
  (`campaign_checkout_customer_dropped`, a warning) instead of blocking it.
- **A live test costs $1.05:** temporarily `CAMPAIGN_MIN_BUDGET_USD=1` →
  as an admin, request a $1 campaign (one $1 prize), approve it, pay with a
  real card → it should come back Live, the webhook's delivery log in
  Stripe should show `checkout.session.completed` 200, and a receipt
  arrives. Then refund it in Stripe, delete the test campaign in Admin →
  Campaigns, and remove the `CAMPAIGN_MIN_BUDGET_USD` line.
- Worth confirming with Stripe before volume grows: collecting a prize pool
  and paying it out to winners is a platform pattern Stripe normally runs
  through Connect. Winners are paid by hand today.

## Campaign results: leaderboard, winners and payouts (2026-10-23)

Owner asked "How can I make tracking easier within the campaigns"; of the four
ideas offered (1 entry links + automatic checks, 2 view counts from the
platforms, 3 a live leaderboard, 4 winner and payout tools) the answer was
"lets add 3 and 4". `src/campaigns/results.py`; store `campaign_results.json`.

**What each person sees.**
- *Clippers* (Campaigns → a campaign): the leaderboard (rank, name, score,
  clips, "N not counted yet"), their own row highlighted (appended under the
  top 10 if lower), then once winners stand the Winners list with Paid marks.
  A winner gets a "Your prize" box asking where to send it (PayPal / Venmo /
  Cash App / Bank transfer / Other + an address or handle, never card or bank
  numbers), then "We will send it by …", then "Sent by … on …". An unanswered
  prize is also a banner at the top of the Campaigns grid (an ended campaign
  sits under the Ended filter, where nobody looks). On a phone the prize box
  is first on the campaign page.
- *The streamer who paid* (Promote card, once live): entries, clippers, views
  counted, the top 5 clips with links, the winners with paid / being paid,
  and the unwon prizes and their refund.
- *Admins* (Admin → Campaigns → **Results** on any campaign): every entry with
  its link, inputs for views / likes / comments, disqualify + reason, Save
  counts; the standings; once ended, one select per prize place (the
  standings' order, any place changeable or left unfilled) and Confirm
  winners; then per winner where to send it, Mark paid (method + reference)
  / Undo, the unwon amount with Mark refunded (Stripe refund id) / Undo,
  Reopen winners, and a CSV of everything. The list shows "N to count",
  "pick winners", "prizes to pay", "refund due".

**Where the numbers come from (until ideas 1 and 2).** An admin types the
counts from the post itself. Only clips posted for the campaign through
Highlightz are entries. A clipper sees "0 views" until an entry is counted.

**Rules.** An entry counts if posted, inside the dates, to a platform the
campaign names, and not disqualified (tags were already enforced at post
time). Scores: `top_clip_views` best clip; `best_n_views` best N added;
`best_n_engagement` views + likes + comments of the best N; `custom` total
views as a guide, winners by hand. Ties go to whoever posted first. Winners
only after the end (to close early, move the end to now). Confirming freezes
the counts; reopening is refused once a prize or the refund is marked as
sent. An admin-picked place can differ from the standings (the admin's call,
per Terms 4A "Our decision on the winners is final"). A campaign with
confirmed winners cannot be deleted (it is the record of its prizes; untick
Published to hide it); deleting one without takes its results with it.
**Unwon prizes are owed back only when the streamer paid by card** (Terms
4A); an admin-made or comped campaign records the unwon amount and owes
nobody. Refunds are made in Stripe by hand, then marked here.

**An entry stays an entry.** The poster records each post that lands for a
campaign into the results store (`record_entry`), and stamps the campaign on
the platform's result row (`schedule.mark_result`). Before this, entries
were read from the posting queue only, so a clipper who tidied the queue
(it caps at 200) or deleted the clip fell off the board, and re-posting the
same clip for another campaign moved its old post too. Posts still on their
way, and any that landed before this change, are still read from the queue.
A recording failure never fails the post (it would be posted again); it
logs `campaign_entry_not_recorded` (an error, so it emails).

**Privacy.** Boards carry names and scores only: never another clipper's id,
links or payout details (pinned by a test). Payout details are seen by the
winner and admins; the owner's email about them leaves the address out.
Account deletion takes the account's entries, counts and payout details;
confirmed winners stay. Terms 4A "Taking part" and Privacy §1 "Campaign
entries and prizes" say so.

**Realtime.** Every change sends `campaigns_changed` (the boards ride in the
`/campaigns` listing, the streamer's results in `/campaign-requests`, both
already in `refetchAll`): counts saved, winners confirmed or reopened, a
prize or refund marked, a winner's details saved (theirs only), an entry
landing (the poster), a campaign deleted, an account with entries deleted.
A winner also gets `campaign_notice` (a toast) when they win and when their
prize is sent; the streamer gets `campaign_request_updated` when winners are
picked and when the refund is made. Reopening tells nobody. The admin page
still polls (30 s), and skips a re-read while anything in Results is typed
and unsaved.

**Verified:**
- `tests/test_campaign_results.py` (31): eligibility, each scoring rule,
  ties, count parsing, one bad row saving nothing, entries surviving queue
  tidying / clip deletion / a reload, a re-tagged clip, deleted accounts
  (theirs go, the win stays, boards told), the poster recording and
  broadcasting (and a store failure not failing the post), confirm rules,
  reopen, payouts, refunds owed only when paid, delete refused with winners,
  board privacy, the streamer's summary, the CSV, the whole API flow with
  scoped broadcasts, and the dashboard/admin wiring. `test_campaigns` now
  reads entries from Results (the old Entries endpoint is gone).
- Browser (Chromium, throwaway server, two clippers, a paying streamer, an
  admin): counts typed in Admin (a typo refused, naming the row) reached
  both clippers' boards and the streamer's card with no reload; the
  campaign was ended, the proposal matched the standings, Confirm told both
  winners at once (toast + prize box + grid banner on the phone), the
  streamer heard about $100 unwon; a winner saved PayPal details, the admin
  saw them, marked the prize paid → the winner's box said "Sent by PayPal";
  Mark refunded → the streamer's card said so. No console errors, no other
  failed requests, no sideways overflow at 390.
- JSX parse, admin script parse (no backslashes), realtime contract, design
  tokens, full suite.

**Open:**
- Ideas 1 (entry links, so clips posted outside Highlightz can enter) and 2
  (view counts read from YouTube with an API key; TikTok needs `video.list`,
  Instagram views the insights permission, both app reviews) are not built.
- Found, not changed: the admin's account delete (`DELETE
  /admin/users/{id}`) leaves the account's posting queue, uploads, publish
  tokens, reviews and stats (the self-service delete takes them all). Boards
  hide entries from accounts that are gone, so this does not show there, but
  the files stay on disk.

## Quick audit (2026-10-24); fixed: admin-page quote escaping, leaderboard cost

Owner: "Do a quick audit ignore the back up thing for now too" (off-site
backups left out). Read-only first: everything since the 2026-10-20 audit.
Then the owner ran the two read-only prod checks below, and #1 was fixed.

**Prod facts (owner's output, 2026-10-24):** the Stripe check now says
"Ready": the webhook sends both checkout events (5 events). Both switches
are OFF (`CAMPAIGN_REQUESTS_ENABLED`, `CAMPAIGNS_ENABLED`). No campaign's
title or summary contains a `"`.

**1. FIXED (high, was gated by the switch): a streamer's text could add
attributes on the admin page.** The admin page's `esc()` escaped `& < >`
but not quotes, and Admin -> Campaigns -> Edit puts the title and summary in
`value="..."`. Since campaign requests (2026-10-23) those are written by any
account once `CAMPAIGN_REQUESTS_ENABLED` is on. Reproduced in Chromium on a
throwaway server: a title/summary with a `"` added `autofocus onfocus=...`
and `onmouseover=...` to the inputs, and the hover handler ran in the
admin's session. The CSP allows inline handlers and unpkg.com scripts, so a
real payload could have acted as the admin. The 10-20 audit had noted the
missing quote escaping with "no exploitable attribute use found"; requests
made one.
- `esc()` (= `rvEsc`) on the admin page and `esc()` on the feedback page now
  escape both quotes as well, as plain string replacements (no backslash,
  no DOM). Every attribute on both pages is covered at once; the results
  view's own `cpAttr` is gone.
- Re-run in Chromium after the fix: the inputs carry only their own
  attributes, the value shows the whole title, hovering runs nothing. The
  campaign results flow and every admin tab: no script errors.
- Also (#4, low): a campaign's and a request's title and summary are one
  line (`campaigns.one_line`: line breaks, tabs, control characters -> a
  space); brief and rules keep their lines. `alerts.send` makes the subject
  one line: a line break had made the SMTP path raise outside its `try`.
- `tests/test_admin_escaping.py` (5): both helpers run in node against
  quote payloads; the editor's fields go through `esc`; one-line titles;
  one-line alert subjects.

**2. FIXED (medium, owner: "fix 2"): leaderboards scale.** Every count save
and every campaign post sends `campaigns_changed` to everyone, and each open
marketplace tab then rebuilt every board synchronously on the event loop,
with a read of users.json for every clipper on every board (`get_by_id`
re-reads the file to check it; the audit's 24 ms figure had that stubbed out).
- `results._computed`: a campaign's entries and standings are kept, keyed
  on this store's change counter, the queue's (`schedule.generation()`), the
  users file's (`users.version()`, a number per parsed snapshot) and the
  campaign's own dates, platforms and judging. Any change to any of those
  is a new key, so nothing is served stale; the first read after a change
  rebuilds and every other viewer reuses it. What is kept is shared and
  read-only.
- Names for a whole board in one read of users.json
  (`users.display_names`); an id it does not return is an account that is
  gone.
- `schedule.for_campaign` reads an index by campaign, rebuilt once per
  queue change instead of scanning the queue per campaign per call. Every
  queue change goes through `_save()`, which bumps the counter.
- Measured on a real users file (2,000 accounts, 20,000 queued posts, 3,000
  entries over 10 campaigns), one count saved and then 100 viewers loading
  the marketplace: **before** 107 ms per viewer, 10.6 s in all; **after**
  39 ms for the first viewer (the rebuild), 0.8 ms for each other one,
  0.11 s in all.
- Tests (in `tests/test_campaign_results.py`): one build shared by 90 board
  reads plus the summary and admin view, and a rebuild after each kind of
  change; counts, a new queued post, a renamed and a deleted account, the
  campaign's dates and a disqualification all show at once; the queue
  index follows add, re-tag, remove, clip deletion, account deletion and a
  reload; the real `display_names` and `version` on a users file. Campaign
  tests stub `display_names` beside `get_by_id`. Browser: the whole
  campaign flow again, every step live.

**3. Low: new advisories since 10-22.** filelock 3.32.2 (3; fix 4.2.1) and
setuptools 83.0.0 (1; fix 84.1.0). Not reachable: two filelock ones and
setuptools are Windows-only, the third is the SQLite read/write lock, which
nothing here uses (filelock comes in through huggingface_hub for captions).
Bump with the next lock change. urllib3, oauthlib, ecdsa and python-jose
are the ones accepted on 10-22.

**Checked and fine:** the 23 routes added since 10-20 (admin-only or
signed-in owner; /promote public by design); all 57 socket events have
handlers; campaign payments publish only when Stripe says paid, the amount
equals the quote, the request is approved and it is the payer's own; the
sign-in `next` is a one-entry allowlist; SameSite=Lax session cookie and
CORS limited to highlightz.app; the results CSV cannot carry a formula
(clipper names are Twitch/Kick logins or admin-made usernames; the payout
cell starts with the method); the dashboard escapes campaign text (its only
raw HTML is the static tutorial FAQ); /client-error is signed-in, 16 KB,
10 per 10 minutes.

**Still open from 10-20 (not re-checked):** uploads spooled before the plan
check; scheduled posts after Pro lapses; a Redis blip ends the process; the
duplicate-email refund on the newer Stripe API; `/billing/portal` raw 401;
signed-out unknown URLs go to /login; the admin delete leaving files.

## Campaigns on the landing page (2026-10-25)

Owner: "I need to open up the campaign page" (the switches: given the deploy
and `.env` steps), then "make it so that its advertised on the landing page
now as well".

- **The cover:** one line under the name, `New Campaigns: get your stream
  clipped ->`, in the cover's mono voice, jumping to the block below. Under
  520 px the word "Campaigns" drops so it stays one line (measured at 320,
  360, 390, 768 and 1440 px). **Moved above the proof headline when the
  cover was removed (2026-10-26)** — see "Landing page: the cover is gone".
- **The block** (`_campaigns_block`): inside Pricing, under the editor and
  Scheduler, the same shape as theirs (tag, heading, one line, cards, a
  button). "Get your stream clipped." Three cards for streamers (budget and
  rules, a person reviews it and you pay once approved, watch the entries
  come in), one for clippers, then **Start a campaign** (/promote) and
  "Clipping instead? Browse the campaigns" (`/login?next=campaigns`).
- **Same switch as the nav tab:** both are rendered per request in
  `render_landing` and only while `CAMPAIGN_REQUESTS_ENABLED` is on; the
  clippers' card and link only while `CAMPAIGNS_ENABLED` is on. The fee and
  the budget range are read from the campaign settings through the /promote
  helpers, so the two pages cannot disagree.
- **The page keeps its shape:** a div, not a section, so it stays eight
  sections in the same order on the same grounds; `#campaigns` has the
  sticky-nav scroll margin the sections have (without it the jump landed
  the heading under the bar, caught in the browser).
- **Honest about entering:** an entry is a clip posted from Highlightz, and
  posting is on Pro, so the clippers' card says so. The dashboard's
  campaign page used to tell anyone who could not post "post your clip
  yourself with the tags above"; the leaderboard counts only posts made
  here, so those would never have counted. It now says "Entries are posted
  from Highlightz, which comes with Pro" with See plans (/billing/paywall),
  or "Posting opens soon" while posting is held back.
- **"Browse the campaigns":** `_AFTER_SIGN_IN["campaigns"]` sends a signed-in
  (or just signed-in) clipper to `/?view=campaigns`, which opens the
  Campaigns tab (the route falls back to the review queue if the marketplace
  is closed to them) and skips the first-run "Add a channel" screen there.
- `tests/test_landing_campaigns.py` (9): nothing while the switch is off;
  the cover line leads to the block in Pricing; the page's sections,
  grounds and anchors unchanged with it on; no em dashes, "no X, no Y" or AI
  claims in the copy; fee and range from settings; the clippers' half
  follows its switch; sign-in lands on Campaigns; nobody is told to post an
  entry themselves. Browser: both widths, the jump clear of the nav, a
  visitor to sign-in, a signed-in clipper to Campaigns, a free account sees
  the Pro line. Full suite 4043.
- **Open (owner's call):** free clippers cannot enter at all. Entry links
  (idea #1 from 2026-10-23: a clipper submits the link to a post they made
  themselves, an admin checks it) would open campaigns to every account.

## Campaigns on the blog (2026-10-25)

Owner: "Make sure our blog page talks about our internal campaigns now too".

- **A new guide**, `/blog/highlightz-campaigns` ("Highlightz Campaigns: prize
  pools for clipping streams", kicker "New on Highlightz"), first in the
  list: how a campaign works, what counts as an entry (a post made from
  Highlightz, on Pro; a clip posted elsewhere is not an entry), the four ways
  winners are picked, ties, withheld prizes, the leaderboard and payouts,
  and, for streamers, the budget range, review, the fee and refunds of
  unwon prizes, then "We do not promise any number of entries or views".
  Sources: Terms 4A and /promote. Dated 25 October 2026 (`Article.checked`
  and `.published` are per article now; the others keep 23 September).
- **The two guides about paid campaigns** mention it: "Where to find
  clipping campaigns for streamers" lists "1. Highlightz Campaigns" first
  (owner: "make highlightz listed first"; the other four keep their order,
  renumbered 2 to 5; lead "Five places to look"; the description names it
  first too), and "How clippers actually make money" a line in
  route 1 (prizes instead of a rate per view). Every "Where Highlightz fits"
  gains "Campaigns with prize pools", with a link (that block now renders
  the content module's `[label](/path)` links like the rest).
- **Switches**, as on the landing page: all of it only while
  `CAMPAIGNS_ENABLED` is on (`blog_content.articles()` is the five as they
  were otherwise); the streamers' part only while
  `CAMPAIGN_REQUESTS_ENABLED` is. Fee and range come from the campaign
  settings through the /promote helpers; "on Pro" becomes "once posting
  opens on Pro" while posting is held back.
- **Routing:** the auth allowlist is built at startup, so it lists the
  article always (`blog_content.all_paths()`) and the route answers 404
  while campaigns are off, as /promote does. The sitemap reads the live
  `paths()`, so the article is in it only while it exists.
- `tests/test_blog_campaigns.py` (7); `test_seo_head` lists the article
  beside /promote as a page that exists behind a switch. Browser: /blog and
  the article at 1440 and 390 px, no sideways scroll. Full suite 4050.

## Grace periods, the campaign clock, and platforms not open yet (2026-10-25)

Owner: "I am going live with the duxxion campaign Friday ... a 500$ pool with
the top 3 users with the most viral single video ... last 7 days with a 3 day
grace period so clips posted on the last day still have a chance to get views
... first place to win 250, 2nd to win 150, and 3rd to win 100$", then
"actually allow tiktok and instagram".

**The duxxion campaign as handed to the owner** (made in Admin -> Campaigns ->
+ New campaign; nothing about it is in code): starts Fri 30 Oct, posting
closes Fri 6 Nov, views count until Mon 9 Nov (same time of day each);
$500 pool, $250 / $150 / $100; "Most views on a single clip"; TikTok and
Instagram ticked; streamer duxxion on Twitch (the landing clip wall already
lists the channel as Twitch, Rocket League); #duxxion required. Admin-made,
so no Stripe charge and nothing owed back if a place goes unwon.

**Grace period** (`views_until` on a campaign, optional, 0 = none).
- Posting still closes at `end_at`; `views_until` must be after it and at most
  30 days after (`GRACE_MAX_DAYS`). Campaigns made before this have none and
  behave as before; requests publish with none (an admin can add one later).
- Status is now upcoming -> live -> **counting** (only while a grace period
  runs) -> ended. Counting: post-now refuses ("Posting for this campaign has
  closed"), an entry posted after the end does not count (unchanged rule),
  counts can still be typed in, and `results.confirm` refuses until it is
  over (it says to clear the field to pick now). `camp.judged_from(c)` is when
  winners can be picked.
- Dashboard: "Counting views" badge (`CAMP_STATUS`), "Posting closes in" /
  "Final view count in", a third date box "Views count until ... Then the
  winners are picked.", a line in "How winners are picked" naming the grace
  period, the counting message in the side box. A counting campaign stays in
  the default "Live & upcoming" grid (entrants are still watching it); only
  ended ones move under Ended. The streamer's Promote card works it out from
  the clock like the other states ("Counting views").
- Admin: "Ends (posting closes)", a "Views count until" field with a "3 days
  after the end" button (same time of day, calendar days), "(views until ...)"
  in the list, a `counting` pill, and the Results box explains the wait
  instead of offering Confirm.
- Terms 4A already says "After a campaign ends we judge its entries" and an
  entry counts if "posted while the campaign ran": unchanged. The blog guide's
  leaderboard paragraph now says some campaigns keep counting views for a few
  days after posting closes.

**The campaign clock** (`api.campaign_clock_task`, started in `src/main.py`,
every 30 s). Before this, nothing sent an event when a campaign went live,
closed or finished counting, so an open marketplace said Upcoming after the
start, or Live with a Post button after the end, until something else made it
re-read (a CLAUDE.md realtime bug that predates the grace period). Each pass
compares every campaign's status with the last (`camp.statuses()`) and sends
one `campaigns_changed` if any moved; the first pass after a restart only
records (tabs re-read on reconnect). When a published campaign with prizes
reaches **ended**, the owner is emailed "Pick the winners: <title>" with its
entry and not-yet-counted numbers (told once; not for drafts or campaigns with
winners already confirmed). An admin closing one early by editing the dates is
told the same way.

**Platforms not open yet.** An entry is a post made from Highlightz, and
Instagram (and YouTube) posting is still held for ordinary accounts
(`PUBLIC_PLATFORMS`, default `tiktok`) until Meta (Google) approves the app.
`/campaigns` now carries `held` per viewer (`release.open_for`), and the
campaign page shows those chips as "soon", says "Posting to Instagram from
Highlightz opens soon. Until then, post your entries to TikTok.", and hides
the Post button if nothing is open. Admins and early-access accounts see
nothing held. The day Meta approves, adding `instagram` to `PUBLIC_PLATFORMS`
opens it everywhere at once, campaigns included.
- **Not built (owner's call): entry links.** Clips posted outside Highlightz,
  including Instagram reels posted by hand, still cannot enter. Offered on
  2026-10-23 (idea #1) and again here; it needs a way to prove a linked post
  is the entrant's own (for example a short code in the caption).

**Verified:**
- `tests/test_campaign_grace.py` (15): the field's rules and an old campaign
  without it, the status sequence and listing order, late posts not counting
  while counts can still be saved, confirm refused then allowed, post-now
  refused while counting, the clock (first pass silent, one event per move,
  the owner told once and only for published campaigns with prizes), `held`
  per viewer and following `PUBLIC_PLATFORMS`, the streamer's card, and the
  dashboard/admin/blog wiring. Full suite 4065; JSX parse; admin script
  parse (no backslashes).
- Browser (Chromium, a throwaway server running the dashboard and the clock
  in one loop as `main.py` does): a Pro clipper's tab, never reloaded, saw
  "Starts soon cup" go Upcoming -> Live and "Quick cup" go Live -> Counting
  views about 20 s after each boundary, then Quick cup move under Ended; the
  admin's Results said why it was waiting and an early confirm answered 400;
  the owner email fired once. The duxxion page at 1440 and 390 px (no
  sideways scroll), a free account's "comes with Pro" line, the streamer's
  card, the admin form (the 3-day button gives 2026-11-09T12:00 from
  2026-11-06T12:00; an edit keeps the date). No console errors, no failed
  requests.

## Join a campaign to see its full details (2026-10-25)

Owner: "can we make it so people click "join" in the campaign page and then
they can see the full details". (Same day, the owner's screenshot of Admin ->
Campaigns -> New campaign had no "Views count until" field: prod was not yet
on e146b91. Deploy brings both.)

- **Before joining** an upcoming or live campaign: the overview. Picture,
  status and countdown, title, summary, dates (with the grace period), the
  streamers, the prize pool and split, how winners are picked (judging note
  included), and the platforms. A "Join to see the full details" panel under
  the dates with **Join campaign** ("Posting entries comes with Pro" for an
  account that cannot post).
- **After joining:** everything as before: the rules, the hashtags, mentions
  and suggested caption, the leaderboard, the Post button, and a "Joined" chip
  on the page and the card.
- **Not sent, not just hidden.** `/campaigns` and `/campaigns/{id}` blank
  `camp.JOIN_TO_SEE` (rules, hashtags, mentions, caption_template) and send
  `board: null` while `locked` (not joined, upcoming or live). Rows carry
  `joined` and `locked`. Once posting has closed (counting, ended) there is
  nothing to join and the whole page is open to everyone. **Admins see what
  clippers see** (they join to see it on the dashboard; the admin page has it
  all), so the owner can try it as a clipper.
- **Anyone with an entry counts as joined** (`results.entrant_ids`, kept in
  the leaderboard cache): nobody who posted before joining existed loses
  their page or their prize box.
- **Posting needs a join:** post-now refuses "Join this campaign first" (after
  the live check); the Post dialog's campaign picker and the Clip Library
  banner list joined campaigns only.
- `POST /campaigns/{id}/join`: anyone who can see the marketplace, upcoming
  or live only, idempotent. Realtime: `campaigns_changed` to that account
  only, so its other tabs open up (nobody else's view changes; no count of
  who joined is shown to clippers, so there is no reason to tell everyone).
- Store `src/campaigns/joins.py`, `campaign_joins.json` {campaign: {user:
  joined at}}: kept apart from the admin-written campaigns and from the
  results (a join must not throw away the leaderboard cache). Goes with the
  account (both delete paths) and with the campaign.
- Admin list: "N joined" per campaign (`joined_count`; the page polls).
- Copy: the blog guide says clippers join, which opens the rules, tags and
  leaderboard; the landing card says "Join a campaign". Terms and Privacy
  unchanged: joining is an opt-in recorded with the account and deleted
  with it, like entries.
- Verified: `tests/test_campaign_join.py` (14): the store, who can join and
  when, the scoped broadcast, nothing of the details in the response before
  joining, all of it after, admins locked too, an entrant counts as joined,
  closed campaigns open to all, deletes, the admin count, the page and Post
  dialog wiring, the copy. The posting tests in `test_campaigns` now join
  first, plus one for a post without a join. Full suite 4079; JSX; admin
  script. Browser (throwaway server): a Pro clipper with the campaign open in
  two tabs joined in one and the other, never reloaded, opened up; the grid
  card said Joined; a free clipper on a phone saw the Pro line, joined, and
  got the rules with "comes with Pro"; the admin list said "2 joined"; no
  console errors, no failed requests, no sideways scroll at 390.

### How many joined, shown to everyone (2026-10-25)

Owner: "let us see the amount of people join and let the clippers see that as
well".

- Every `/campaigns` row (joined or not) and the admin list carry
  `joined_count`: everyone who pressed Join plus anyone with an entry who
  never had to (`api._joined_count`, the same rule as `_joined`).
- Shown on the card ("2 clippers joined", and "You joined" for the viewer's
  own, which used to read just "Joined"), in the campaign page's header, and
  in the Join panel ("1 clipper joined so far." / "Be the first to join.").
  Hidden at 0 except in the Join panel. Admin list: "N joined".
- **Live without a refetch storm.** A join sends `campaign_join_count`
  `{campaign_id, joined_count}` to every socket, which the dashboard patches
  into the list in place (no re-read of `/campaigns`). At most one per
  campaign every `_JOIN_COUNT_EVERY` (2 s), sent from a background task (not
  on the joiner's request) and reading the count when it goes, so a launch
  burst of joins is one small event, not one listing re-read per tab per
  join. Not sent for drafts. The joiner's own tabs still get
  `campaigns_changed` at once. An account deletion that removes joins sends
  `campaigns_changed` to everyone (both delete paths), so the counts drop.
- Verified: `tests/test_campaign_join.py` (+4: the count for everyone with
  an entrant counted once, one event per burst with the latest count and
  none for a draft, the endpoint sends it only for a new join, deletes lower
  counts) and the realtime contract test (the new event has its handler).
  Full suite 4083; JSX. Browser: a free clipper's phone tab, never reloaded,
  went from "Be the first to join." to "1 clipper joined so far." about 2 s
  after a Pro clipper joined on desktop, with zero re-reads of the listing;
  the reverse took the same; grid "2 clippers joined · You joined"; admin
  "2 joined"; no console errors.

### Admins are not counted (2026-10-25)

Owner: "make it so when it admin joins it does not count to the user count
but they still have to hit the join button".

- `_joined_count` leaves admins out (`users.admin_ids()`, the admin ids of
  the users-file snapshot, computed once per snapshot): the cards, the
  campaign page, the Join panel and the admin list's "N joined" count
  clippers only. An admin's entries are left out of the count too.
- Admins still see the overview until they press Join (unchanged).
- An admin's join sends no `campaign_join_count` (nothing changed for
  anyone); their own tabs still open up via `campaigns_changed`.
- Granting or revoking admin (`POST /admin/users/{id}/admin`) sends
  `campaigns_changed` to everyone if that account joined or entered any
  campaign, since its counts move.
- Verified: `tests/test_campaign_join.py` (+3: an admin locked until joining
  and not counted anywhere, no count event for an admin's join; a role change
  moving everyone's count and telling them only when it matters;
  `admin_ids` from a real users file). Full suite 4086.

### A live counter on the page after joining (2026-10-25)

Owner: "put a counter that tells people the current amount of people that
joined inside the page after they hit join I want users to know how many
people are joined".

- `CampaignJoinedCount`: once someone has joined an upcoming or live
  campaign, the panel under the dates where Join was becomes a counter: the
  number big (44px, accent), "Clippers joined", "You're in. This number
  updates live as more clippers join." `aria-live="polite"`.
- Live: it reads `joined_count`, which `campaign_join_count` patches in place;
  the number is keyed on its value, so it bumps (scale + colour, `--dur-slow`)
  each time it changes; none under `prefers-reduced-motion`.
- One place for the count at a time on the page: the Join panel before
  joining, the counter after, the header once posting has closed (the header
  count used to show beside the panels too). Cards keep theirs.
- Verified: a test for the component, its placement and the bump/motion
  rules; full suite 4087; JSX. Browser: a Pro clipper joined on desktop and
  saw "1 CLIPPER JOINED"; a second clipper joined on a phone and the first
  page, never reloaded, read 2 about 2 s later; no sideways scroll at 390,
  no console errors.

## Announcements can open a campaign (2026-10-25)

Owner: "now I want a mass announcement sent out to all users about the
clipping campaign". The announcement itself is sent by the owner from Admin ->
Announce (prod; the copy was handed over in chat). Email to everyone is not
possible yet: alerts go through Resend's sandbox sender, which only reaches the
owner. What was missing was a way from the popup to the campaign, so:

- An announcement can carry `campaign_id` (Admin -> Announce, the "Button"
  select: published campaigns that are upcoming or live). Its popup then has
  **See the campaign** (dismisses it and opens that campaign's page) beside
  Got it, and its row in the bell has the same button (closes the bell).
  Accounts that cannot see the marketplace get the plain popup.
- `POST /admin/announcements` refuses the button (400, nothing sent) for a
  campaign that is not published, has closed, or while `CAMPAIGNS_ENABLED` is
  off ("Set CAMPAIGNS_ENABLED=true and restart first"). With a campaign it
  expires when posting for it closes (`announcements.create(until=)`), or at
  the chosen days if sooner, so nobody is sent to join a closed campaign.
- `campaign_id` rides in the `announcement` event, `/announcements` and
  `/inbox` (no new event). App: `openCampaign(id)` sets the route and
  `campOpen`; `CampaignsScreen` opens `openRequest` (waits for the list if it
  has not arrived). The admin list says "Button: See the campaign (title)".
- Tests: `tests/test_announcements.py` (+5: the button reaches the event, the
  next open and the bell, and the expiry follows the campaign; refused for a
  draft, a closed campaign, an unknown id and the marketplace switched off;
  unchanged without one; the popup, bell and route wiring; the admin picker).
  Two pinned strings updated (`test_announcements`, `test_inbox`). Full suite
  4092; JSX; admin script. Browser: the admin sent it with the button; an
  open tab (never reloaded) got the popup and See the campaign opened the
  duxxion page on its Join panel; an account that was offline got it on the
  next open, pressed Got it, and the bell's button opened the page; no
  console errors; desktop and phone.

### Who joined, in the admin portal (2026-10-25)

Owner: "make it so admins can see who is in the cmapaign in the admin portal".

- Admin -> Campaigns: a **Who joined** button on every campaign row opens a
  list under the campaigns: "N clippers + M admins", then one row per person,
  newest first: name, plan (Free / Starter / Pro, with "cannot post entries"
  when they could not post an entry right now), when they joined ("by posting
  an entry" for someone with an entry who never pressed Join), and entries
  (with how many do not count). Admins are listed and tagged "admin, not
  counted". Close takes it away; it is re-read with the page's 30 s poll while
  open, and cleared if that campaign is deleted.
- `GET /admin/campaigns/{id}/members` (admin only): joins (`joins.members`)
  plus entrants, the accounts read once (`get_all`, which drops secret
  fields), names from `display_names`; an account that is gone is left out.
  No emails or payout details in it.
- Verified: `tests/test_campaign_join.py` (+2: the list's rows, order,
  plans, posting, entries and admin tags, admin-only, nothing private; the
  admin page wiring and its re-read). Full suite 4094; admin script. Browser:
  two joins and an admin's, the list at 1440 and 390 px (cards on the phone),
  a third join showing on the re-read, Close; no console errors, no sideways
  scroll.

## Entry links: a post made anywhere can enter (2026-10-25)

Owner, after asking why free accounts could not enter (posting is Pro, and an
entry was a post made from Highlightz): "yea let them post their entry links
if they want. Lets do that so it makes it easier to grade and score people and
find the winners when it comes to that. But dont make it forced". This is idea
#1 from 2026-10-23, and it reverses "a clip posted outside Highlightz is not
an entry".

- **Two ways in, neither forced:** post from Highlightz (Pro; unchanged, it
  enters by itself) or post anywhere and paste the link under **Your
  entries** on the campaign page (any account that joined, free included).
  Instagram, still "soon" for posting from Highlightz, can now enter by link.
- `src/campaigns/links.py` reads a link: TikTok (`/@user/video/ID`, `/t/`,
  vm./vt. short links), Instagram (`/reel(s)/`, `/p/`, `/tv/`, with or
  without the username), YouTube (`/shorts/`, `watch?v=`, youtu.be). One key
  per post however it was copied (www, m., tracking query, Short vs watch),
  and a clean link with the tracking stripped. Anything else is refused with
  a reason. A TikTok short link and the long form of the same video are
  different keys (resolving one would mean asking TikTok); an admin sees both.
- `results.add_link_entry` / `remove_link_entry`: kept under `link:<id>`
  beside the posts from Highlightz, `source: "link"`, dated when added. Only a
  platform the campaign names, never a post already entered (by link or from
  Highlightz), at most `LINK_MAX` (20) per clipper per campaign, none once
  winners stand. A clipper takes back only their own links, until winners
  stand; its count goes with it. Counted, scored, disqualified and confirmed
  exactly like other entries.
- API: `POST /campaigns/{id}/entries` {url} (joined, while live) and
  `DELETE /campaigns/{id}/entries/{key}`. Realtime: `campaigns_changed` to
  that account at once (their list), and to everyone through
  `_campaigns_changed_soon` (at most one every 2 s, for a burst), since a new
  entry puts its clipper on the board.
- **What each person sees.** The board carries `mine`: the viewer's own
  entries with their links, source, count, whether they count (a
  disqualification shows without its reason, which stays admin-only) and
  whether they can be removed. Nobody else's links (privacy test updated: it
  now checks other clippers' links are absent rather than any link). Admin ->
  Results tags link entries `link` with "added <date>", and its intro says to
  check each is the clipper's own, has the tags and was posted in the dates.
  Who joined says "enters by link (cannot post from Highlightz)" for accounts
  without posting.
- Copy: the campaign page side box ("Post your clip yourself and add its link
  under Your entries, or post it straight from Highlightz with Pro"), the
  held-platform line, the Join panel (its "comes with Pro" line is gone), the
  landing card, and the blog guide (the "is not an entry" paragraph and the
  "Posted from" row). Terms 4A and the Privacy Policy already fit (entries
  count by rules, not by where they were posted; the streamer sees entries
  and their links). Worth adding to a campaign's own rules: "only your own
  posts".
- Verified: `tests/test_campaign_links.py` (34: link parsing both ways, the
  rules, the API, a burst coalesced, privacy, the page and admin wiring);
  updated pinned copy in `test_blog_campaigns`, `test_landing_campaigns`,
  `test_campaign_join`, `test_campaign_results`. Full suite 4128; JSX; admin
  script. Browser: a free clipper on a phone joined, a bad link was refused
  with its reason, a TikTok and an Instagram link went in; a Pro clipper's
  open page showed him on the board ~1.7 s later with no reload; the admin
  saw both tagged `link`, typed 12,000 views and saved: the clipper's list and
  the board followed at once; the clipper removed one. No console errors, no
  sideways scroll at 390 (the link is one line with an ellipsis).

## Landing page: the cover is gone (2026-10-26)

Owner: "I am thinking of removing the black screen with the logo when you
first land on the landing page. It seems like a useless page so lets get rid
of it".

- **What went:** `#cover` (the big blurred logo, the HIGHLIGHTZ wordmark, the
  stat band, the "scroll" cue, the floor glow), its CSS (`.cover*`,
  `.stats`/`.stat`, `@keyframes cue`), the cover reveal (fade, lift,
  `past-cover`), the two-slides controller (`slideTo`, the wheel / key /
  touch hijack and the rest-snap backstop), and the cover's live counter
  script (`#stat-clips` / `#lp-count`, refreshed from `/landing/stats`).
- **The page opens on `#proof`.** Its headline, "Every big moment, already a
  clip.", is the page's one h1 now (it was an h2; `.disp` and `.proof-h` set
  font, size and margin, so it renders the same). The fixed bar sits over the
  proof section's black top; `.proof-in`'s top padding (112px floor) clears it.
- **The campaigns line moved, not removed:** `_proof_campaigns()` fills
  `<!--PROOF_CAMPAIGNS-->` with a `.proof-new` pill above the headline. Same
  switch (`CAMPAIGN_REQUESTS_ENABLED`), same copy, a translucent dark fill so
  it reads over a bright clip frame, one line down to 360px.
- **The count:** the figures under the proof section (`_bignums_html`) carry
  the live clip count and "10 channels watched at once on Pro".
  `render_landing` reads `get_clip_counter()` ONCE and feeds both
  `_bignums_html(total)` and the JSON-LD, so the two cannot disagree. The
  clip figure has no `data-count`, so the count-up never ramps it from 0 (rule
  3 of "The landing clip counter is SERVER-RENDERED"); the other two figures
  still count up. Not repeated near the top any more: the cover's "1s, every
  second is scored" and "3 on Starter" (Starter's 3 is in Pricing).
- `/landing/stats` stays public (tested; `scripts/capture_tutorial_media.mjs`
  stubs it). Nothing on the landing page calls it now.
- No realtime work: the landing page is signed-out and has no socket.
- Tests: the cover and two-slides tests in `test_landing_hero.py` were
  replaced by `test_the_site_opens_on_the_proof_section_with_only_the_bar_over_it`,
  `test_the_cover_stays_gone` and `test_the_first_scroll_gesture_is_the_reader_s`
  (nothing may listen to `wheel`/`touchmove` or pass `passive: false`); the h1,
  logo-shape (footer now), channel-count (big figures) and palette tests were
  repointed; `test_landing_clip_counter.py` reads `#bn-clips`;
  `test_landing_campaigns.py` follows the line into the proof section.
- Verified: full suite 4115 (16 cover tests deleted, 3 added); every landing
  script `node --check`ed. Browser at 1440x900, 1366x768, 390x844 and
  360x740: no cover, the first section starts at y=0, the campaigns line
  (top 162 at 1440) and the h1 clear the bar (bottom 68), "Start clipping
  free" is on the first screen, one wheel notch scrolls 120px (it used to
  jump a whole screen), the figures read 13,464 / 10 / 7 and the clip figure
  never shows another value while it scrolls in, the campaigns line lands its
  block 12px under the bar, no console errors, no sideways scroll. With
  JavaScript off the h1, the figures and the campaigns line are all in the
  page. Reduced motion renders the same page.

## "Where did you find us?": the first question a new account answers (2026-10-26)

Owner: "When new users sign up with a free account lets make them take a quick
like 1 or 2 question quiz asking them where they found us before they can
continue in the process".

- **Who is asked:** accounts created from now on. The Twitch and Kick
  callbacks call `users.ask_found_via(uid)` in their sign-up branch (`_was_new`,
  not staff), which stamps `found_via_asked_at`. Older accounts were never
  marked and never see it; staff are never marked. `/me.found_via_due` is
  "asked and not answered".
- **The question:** "Where did you hear about Highlightz?" with eleven answers
  (`users.FOUND_VIA`: tiktok, youtube, instagram, twitter, reddit, discord,
  twitch, google, ai, friend, other), then an optional line in their own words
  whose label follows the answer ("Which subreddit?", "Who sent you?"). Only
  "Somewhere else" requires the line (2+ characters). The line is collapsed to
  one line, control characters dropped, 120 characters max.
- **Stored on the user record**, not in prefs, so `PUT /prefs` cannot clear the
  due flag: `found_via`, `found_via_detail`, `found_via_at`,
  `found_via_asked_at`. FIRST ANSWER ONLY, like the referral. An answer stamps
  `found_via_asked_at` too, so asked >= answered always.
- **`POST /onboarding/source`** `{source, detail}`: 400 with a reason for an
  answer outside the list or "other" with no where; signed out, the auth gate
  redirects to /login like POST /onboarding. Broadcasts `found_via_saved` to
  that account only; `ws.onmessage` clears `me.found_via_due`, so a second tab
  closes the quiz with no refresh. `/me` (in `refetchAll`) re-derives it after
  a reconnect.
- **It comes first and cannot be skipped.** `FoundUsModal` (aurora_html) shares
  the onboarding modal's look and rules: no close, no Escape, a backdrop with
  no click handler, Continue disabled until there is an answer, focus trapped.
  It renders over the first-run screen AND over the app, and the announcement,
  the offer and the onboarding questions all wait for it (`!needsFoundUs`).
  `GET /onboarding` (admin preview) walks it first, shows what it would send,
  saves nothing, then hands over to the onboarding preview.
- **Admin:** Onboarding tab, a "Where they found us" block above the
  onboarding one: answered of asked, a count per answer, and a row per answer
  with "In their words" (escaped). `/admin/onboarding` carries it as
  `found_us`. `scripts/growth_report.py` has a WHERE THEY FOUND US section,
  counts only (their words can name a person).
- **Nothing in the product branches on it**, and a test fails if anything
  outside users.py, the callbacks, `/me`, the endpoint and the admin numbers
  reads `found_via`. The Privacy Policy's account bullet now lists the answer
  next to the referral code (not re-dated: an additive, low-risk disclosure).
- Tests: `tests/test_found_us.py` (28). Three pinned slices moved from
  `return <FirstRun` to `<FirstRun onAdd` (design tokens, campaign requests,
  landing campaigns): the first-run screen is returned together with the quiz.
- Verified: full suite 4143; JSX; admin script. Browser: a new account's first
  screen is the quiz; Escape, a backdrop click and 20 Tabs never get past it;
  Continue waits for an answer; a second tab of the same account (phone)
  closed live when the first answered (no reload); a reload does not bring it
  back; "Somewhere else" stays disabled at "a" and opens at "a podcast"; the
  dialog fits a 390x844 phone (159..685px) with no sideways scroll; a Twitch
  account with onboarding due got the quiz first, then the announcement and
  the onboarding questions; an older account was never asked; admin showed 3
  of 3 with the rows and their words, labelled cards on a phone; the preview
  sent nothing.
- **Found while testing:** the "Add a channel" first-run screen had never
  appeared (its gate read `me.id`; `/me` only has `user_id`). Fixed the same
  day on the owner's say-so: see "The welcome screen is on".

## The welcome ("Add a channel") screen is on (2026-10-26)

Owner: "yes fix the welcome screen too". `FirstRun` (Design phase 4,
2026-08-28) never appeared for anybody: the gate read `me.id`, and `/me` has
only ever returned `user_id`. Every new account landed in the full app on an
empty Clip Review instead.

Switching it on was not the one word it looked like. The screen replaces the
whole app and adds a Twitch channel and nothing else, and four things in the
product had grown up since it was written. The gate is now
`me.user_id && listsLoaded && me.platforms.twitch && no channels && no clips
&& !seenBefore && !promoting`:

- **`listsLoaded`** (set once the first `/clips` + `/streams` fetch lands):
  `/me` is its own request and can land first, and empty lists before then
  mean "not loaded", not "nothing here". Without it the screen would flash at
  every returning account whose `/me` won the race.
- **Twitch accounts only.** A Kick-only account or a password account (an app
  reviewer's login, for one) cannot add a Twitch channel, so for them the
  screen would be a wall with no way through. They land in the app as before.
- **A way out to Campaigns** for a clipper who signed up to enter one and may
  never add a channel (entries can be links): "Here to clip for a prize? See
  the campaigns" (`/?view=campaigns`), under the streamers' existing link to
  Promote, only while the marketplace is open to them. Links, not buttons, so
  the screen still does one thing.
- **Refusals are visible.** `addStream` reports errors through `flash()`, and
  the toast lived only in the app shell, so a refused channel failed in
  silence here. The branch renders `<RdToast>` now.
- **The onboarding questions wait for the wake** (`!wake`): adding the first
  channel plays the wake, and the questions are due at that moment for a new
  Twitch account; covering it would hide the one thing that just happened.

The new account's order is now: "Where did you hear about Highlightz?" (over
the welcome screen), the welcome screen, a channel added, the wake, "What are
you here for?", the app.

Tests: `test_design_tokens.py` (the gate anchor moved, plus six: the field
`/me` really has, the lists wait, Twitch only, the campaigns link, the
refusal toast, the questions after the wake). Browser (`scratchpad/welcome`):
a new Twitch account got the question over the welcome screen, then the
screen with both links; a forced 400 showed "Error: That channel has opted
out of Highlightz." on it; an add opened the app with the wake alone, the
questions 2.5 s later; a returning account with /clips and /streams held back
1.5 s never saw the screen (MutationObserver); Kick-only and password accounts
went straight to the app; on a phone "See the campaigns" opened Campaigns; no
console errors, no sideways scroll. Full suite 4149.

## Sign-up answers on every account in the admin page, kept current (2026-10-26)

Owner: "make sure the information goes back to the admin page so I can see it
all". The answers were already counted in Admin -> Onboarding; this puts them
where you look at a person, and keeps both places current without a reload.

- **Users tab, every row:** a line under the name with what they told us:
  "found us via Reddit: r/passive_income · here to clip" (their words cut to
  60 characters, the whole line on hover; escaped). "has not said where they
  found us yet" for an account that was asked and has not answered; nothing
  for an account from before the question existed. `signupLine(u)`.
- **Details drawer:** a "Sign-up answers" section after Membership: Found us
  via (answer, their words, date), Here for, Wants. Says "not asked" rather
  than a blank when the account predates the question or has no Twitch
  (the onboarding questions are only asked once Twitch is attached).
  `signupBlock(u)`.
- **Search:** the Users search matches where they found us and their words,
  so "reddit" lists everyone who came from Reddit (placeholder updated).
- **No server change was needed for the per-account view:** `/admin/users`
  already sends every user record minus secrets, which carries `found_via*`
  and `prefs`.
- **Kept current (this page has no socket):** the Onboarding tab re-reads on
  coming back to the window and every 20 s while open (`onboardingOpen()`,
  the Accounts/Campaigns pattern), and its tab count is read at boot so new
  answers show on the tab without opening it. The Users list re-reads on
  focus (`refresh()`, which also updates the header figures) and every 60 s
  while on screen (`usersOpen()`), never while a control in the table has
  focus, because a re-render would close an open Grant or Trial picker.
- Tests: five more in `tests/test_found_us.py` (the payload carries the
  answers; the row line; the drawer section; search; the re-reads and the
  boot count). Browser (`scratchpad/adminview`): the Onboarding tab read "2"
  without being opened; rows showed each account's answers; "reddit" found
  only the Reddit account; Details showed the section for an answered, a
  half-answered and an old account; an account answering while the admin
  had Onboarding open appeared there (3 of 3, its words) and on the Users
  list after returning to the window, no reload; the drawer fits a 390px
  phone. Full suite 4154.

## What AI answers about the site are built from (2026-10-27)

Owner pasted an AI summary of highlightz.app ("Searched the web, read a
page") and said: "some things are not accurate ... make sure everything lines
up so when people search up stuff like this they get the correct answers".
Checked claim by claim against the code: pricing, channels, the Clips API,
the Kick file, the review queue, the Pro features, TikTok-only posting and
the 5% campaign fee were all right. The summary was the landing page in a
model's words, and where it was wrong or thin the copy had let it be:

- **"Sudden silence".** The landing FAQ "What does Highlightz actually do?"
  listed the signals as "... audio, viewer movement and silence" and opened
  "It watches a live Twitch channel". It now names each signal the way
  `_CATCH_LINES` describes it ("a quiet moment that breaks into chaos", etc.)
  and says Twitch or Kick. The same answer feeds the FAQPage JSON-LD and
  llms-full. `/llms.txt` and `/llms-full.txt` list every signal WITH its
  `_CATCH_LINES` line, not the bare title. (The Highlight-mechanism bans in
  `test_seo_head.py` / `test_landing.py` still hold: no "spike" in llms.txt.)
- **Campaigns only from the streamer's side.** Neither llms file mentioned
  campaigns at all. `_llms_campaigns()` adds a "Highlightz Campaigns" section
  to `/llms.txt`: for clippers (free on any plan, join in the Campaigns tab,
  enter by link or from Highlightz on Pro, how winners are picked, how prizes
  are paid) while `CAMPAIGNS_ENABLED`; for streamers (budget range, fee,
  review, refunds of unwon prizes, nothing promised) only while
  `CAMPAIGN_REQUESTS_ENABLED`, fee and range from `promote_html._fee_text()`
  / `_range_text()`. Also a line in the top summary, "Who it is for", and the
  guide and /promote in Pages, each under its own switch (the guide 404s
  while campaigns are off, /promote while requests are). `/llms-full.txt`
  carries the blog guide itself (`campaigns_article()`, links made absolute).
  Landing clipper card now opens "Free on any plan."; the guide's meta
  description (the search snippet) said clippers post "from Highlightz",
  which is Pro: it now says they join free on any plan. The guide's
  Caption row says the tags are filled in "when you post from Highlightz"
  (a link entry is not). `CAMPAIGNS_CHECKED` -> 27 October 2026.
- **Opt-out was "any Twitch broadcaster".** Now "Twitch or Kick" wherever
  `kick_oauth.configured()` (the opt-out page shows its Kick button on the
  same test), both lines.
- **BUG, live since 2026-09-21 (`f5a01a9`): `/llms-full.txt` opened
  mid-sentence on prod.** The lead was `"> Automatic ..." "..." if not
  uploads else "from Twitch, ..." + ...`; adjacent literals bind tighter than
  `if`, so with `UPLOADS_ENABLED=true` the opening sentences were the branch
  not taken and the file began "from Twitch, is private to the account ...";
  with it off, the Kick and operator sentences went missing instead. Now one
  shared opening plus a `released` middle. An AST scan of the public-copy
  modules for the same shape (`scratchpad/ifexp_scan.py`: a conditional whose
  branches start one like a sentence and one mid-sentence) found no other.
- Not changed, deliberately: "Not AI" (clip detection is the formula;
  `LLM_PROVIDER` is unset on prod), the meta/og/JSON-LD descriptions (already
  follow the release flags via `_SOCIAL_SWAPS`).
- AI tools and search engines pick this up when they next crawl, after the
  deploy; nothing here can make them re-read sooner.
- Tests: `tests/test_ai_brief.py` (12; every one fails on the previous code):
  the clippers' and streamers' halves and their switches, the price read from
  settings, entering with uploads on and off, the guide in llms-full with
  absolute links, the snippet, the landing card, every signal described in
  both files, the FAQ wording (and in the JSON-LD), the Kick opt-out both
  ways, and the llms-full opening with uploads on and off.
- **Who funds the pool (owner, same day: "this first pool is being run for
  duxxion through highlightz money").** "A streamer puts up a prize pool"
  was the copy's description of every campaign, and the first one is
  Highlightz's own money. Clipper-facing and model-facing copy now says the
  pool comes from the streamer or from Highlightz itself (the guide and the
  llms.txt section add "Highlightz funds some campaigns, its first one
  included"): the llms.txt summary and section, the llms-full opening, the
  guide's first paragraph and search snippet, the find-campaigns guide's
  Highlightz entry, every guide's "Where Highlightz fits" point (which also
  still said an entry had to be posted from Highlightz, and now says joining
  is free and a link entry counts), and the landing clipper card. The
  streamer-facing pitch ("Put up a prize pool" on the landing block,
  /promote, the Promote screen) is addressed to a streamer asking for one
  and is unchanged. Campaign records have no "funded by" field (only
  `request_id` for request-made ones), so nothing names a funder per
  campaign. Test: `test_no_page_says_only_a_streamer_funds_the_pool`.

## Getting the site indexed: IndexNow, trailing slashes, previews (2026-10-27)

Owner: "Do everything you need to make my site properly indexed to help things
show up in broader searches". A web search for `site:highlightz.app` (this
session's search tool) returned nothing from the site, and a search for the
product returned only Eklipse. **Prod is unreachable from the dev container**
(the network policy answers 403 to highlightz.app), so nothing below was read
off the live site; the code was audited by rendering every public page.

**Already right (rendered, not assumed):** every public page has one canonical
(https://highlightz.app/...), a description, OG/Twitter cards, one h1,
lang=en and structured data (SoftwareApplication + Organization + WebSite +
FAQPage on /, HowTo, ItemList, Blog, BlogPosting); /login, the paywall and the
opt-out mid-flow pages are noindex; robots.txt names the sitemap and keeps the
app out; the sitemap lists every public page with a file-mtime lastmod (kept
deliberately: article "checked" dates miss copy edits like today's); the
landing is 155 KB, no external scripts, fonts preloaded, images lazy with alt.

**Changed:**
- **Trailing slashes:** `/blog/`, `/tutorial/`, `/blog/<slug>/` etc. used to
  302 to /login (only exact paths are open), so a link written that way was
  lost. `AuthMiddleware` now answers GET/HEAD for any `_OPEN_PATHS` path plus
  slashes with a **301 to the slashless path**, query kept. It cannot be an
  open redirect: the target is always the same path, and only when that path
  is in `_OPEN_PATHS`.
- **IndexNow** (`src/dashboard/indexnow.py`, task in `src/main.py`): one POST
  to api.indexnow.org reaches Bing, Yandex, Seznam, Naver and Yep (Bing's
  index also feeds Copilot, Yahoo and DuckDuckGo, and is one of ChatGPT
  search's sources). A key is made once and kept in
  `LOCAL_STORAGE_PATH/indexnow.json` (with what was last sent); `/<key>.txt`
  serves it signed out (middleware + the `/{slug}` route). 2 min after each
  start, then daily: pages whose sitemap lastmod moved, new ones and removed
  ones are sent; nothing is sent when nothing changed. **Self-checking:** it
  first GETs `https://highlightz.app/<key>.txt` and sends only if the body is
  its own key, so a dev copy never submits. 200/202 → recorded; 429 → wait a
  day; anything else → retry in an hour, nothing recorded. Logs:
  `indexnow_submitted` (info), `indexnow_skipped` (info),
  `indexnow_rejected` / `indexnow_failed` / `indexnow_rate_limited`
  (warning, at most hourly, under the alert burst threshold).
  `INDEXNOW_ENABLED=false` turns it off, key file included. Google does not
  use IndexNow (and retired its sitemap ping in 2023): Google = Search
  Console + the sitemap.
- `<meta name="robots" content="max-image-preview:large">` on every public
  page (landing, `_social_head`, blog, tutorial, compare, promote): allows a
  large image preview in results and Discover; changes nothing about what is
  indexed. The noindex pages are untouched.
- `/apple-touch-icon.png` and `-precomposed.png` serve the site icon (were a
  /login hop for iPhones and crawlers). Added to `_OPEN_PATHS` and to the
  public-surface test's list.

**Verified:** `tests/test_indexing.py` (45; the behaviour ones fail on the
previous code); full suite 4212. A real server run
(`scratchpad/seo/serve_idx.py`: dashboard + the IndexNow task, the API
swapped for a local receiver, the self-check pointed at the local server):
the key was made, served over HTTP through the middleware, the self-check
passed, one POST carried all 15 public URLs, `indexnow.json` recorded them;
`/blog/` → 301, `/tutorial/?utm_source=reddit` → 301 with the query,
`/apple-touch-icon.png` 200, a wrong key → /login, `/admin/` → /login.

**After deploy, on the droplet:**
`journalctl -u highlightz --since "15 min ago" --no-pager | grep -i indexnow`
should show `indexnow_submitted ... urls=15 status=200` (or 202) about two
minutes after the restart. `indexnow_skipped` there means the public site did
not serve the key: check `curl -s https://highlightz.app/$(python3 -c "import
json;print(json.load(open('/opt/highlightz/clips/indexnow.json'))['key'])").txt`
(the store is `LOCAL_STORAGE_PATH`; clips/ on prod — confirm in `.env`).
Unverified, needs the owner: `curl -sI http://highlightz.app/` and
`curl -sI https://www.highlightz.app/` should both 301 to
`https://highlightz.app/` (nginx/certbot config lives only on the droplet).

**Owner-only, not code:** Google Search Console (Domain property by DNS TXT,
or URL-prefix with `SITE_VERIFICATION_TAGS="google-site-verification=..."`),
submit `https://highlightz.app/sitemap.xml`, URL-inspect + Request indexing
for /, /blog and /blog/highlightz-campaigns. Bing Webmaster Tools: "Import
from Google Search Console" (or `msvalidate.01=...` in the same setting).
`ORG_PROFILES` (api.py) holds the official profile URLs for schema.org
sameAs, and only genuinely ours (Product Hunt since 2026-12-21; see the end).

## The Campaigns promo video: `promo/` (2026-10-27)

Owner asked for a 30 s promo announcing Campaigns (16:9 + 9:16 + 12 s teaser +
thumbnail), with **real UI, real data and real clips only**, and "if a
required piece of data or access is missing, tell me what you need instead of
faking it". `promo/` is a standalone Remotion project (not part of the app;
nothing in `src/` imports it, nothing in CI builds it). `promo/README.md` has
the shot list, timings and every step.

- **Real or a labelled placeholder.** Every number comes from
  `promo/src/data/promo-data.json`, written only by `capture/fetch-data.mjs`
  (live /promote budget range, /landing/stats, /landing/showcase clips via
  streamlink, /campaigns as a demo account that joined) and
  `capture/capture.mjs` (the UI shots). A shot with no source renders as a
  "REAL CAPTURE GOES HERE" card plus a "PREVIEW, NOT FOR RELEASE" mark;
  `npm run render:all` refuses until `src/missing.js` is empty.
- **Capture rig:** Playwright on https://highlightz.app (refuses any other
  host unless `--test`, which never writes the data file), virtual time
  (`capture/vt.js`) so 60 fps is exact, 2x/3x screenshots piped to ffmpeg.
  Live Streams and Clip Review replay a real recording of the dashboard
  socket (`record-live.mjs`: score_updates up to a real clip_ready). Admin
  UI hidden; leaderboard names masked (`mask_entrant_names`).
- **Audio** is synthesized (`audio/make_audio.py`, seeded): no licence. 128
  BPM, `src/timeline.json` drives cuts and sounds. -14 LUFS, <= -1 dBTP.
  `--music` takes a licensed WAV instead.
- **Status (2026-10-27, night): every shot real, final cuts rendered.**
  Network access allows highlightz.app, the Twitch hosts and
  `d1ndex63qxojbr.cloudfront.net` (Twitch's clip files); `unpkg.com` is not
  allowed, so the rig serves the dashboard's React/Babel from the npm
  packages (same versions). The demo login is the environment variable
  `HZ_DEMO_PASSWORD` (the owner's admin account "admin", Pro; never in
  chat, a file or a commit). What the cuts show, by the owner's calls:
  - Landing: the live site, desktop and phone.
  - Bot scene: Live Streams replaying a real recording of **deenthegreat
    (Kick)** at real speed, the 4.7 s where his score climbs from 37.8 to
    his threshold of 60 (the dashboard's own "Over the bar"); Kick colours
    for that shot, since Live Streams lists one platform at a time. No
    staged crossing, no review/editor/post shots (owner: "live scores +
    featured clips only"). Then the jynxzi and duxxion featured clips,
    "Clipped by Highlightz" (`capture/clip-picks.json`).
  - Campaign: Duxxion's Campaign as **opening** (upcoming until Oct 30):
    $500 from Highlightz, $250/$150/$100, #duxhighlightz, TikTok and
    Instagram, 3 clippers joined, opens Oct 30. The demo admin pressed Join
    (owner OK'd; admins are not counted, the public count stayed 3).
  - Why no Twitch crossing: the account has no Twitch connected
    (`twitch_login` null; it is linked to Kick), so the bot's first Twitch
    clip fails and the server stops the channel (TwitchAuthExpired path,
    by design). Seen twice on jynxzi. Connect Twitch in Settings to record
    one. The 368 old adinross clips all had `file_state: missed` (the owner
    has since cleared them); a new Kick clip (deenthegreat, 20:18 UTC) has
    its file, so Kick capture works now.
  - Re-making the footage (not in git): `cd promo && npm ci && pip install
    numpy scipy streamlink && npm run audio && npm run capture -- --shots
    landing && npm run fetch-data -- --funded-by Highlightz && npm run
    capture -- --shots live,campaign` (live needs
    `capture/recordings/live.json`, also not in git: `npm run record-live
    -- --channel <kick login> --platform kick --seconds 180`).
- Do not commit footage or the socket recording (`.gitignore` covers
  `public/captures/*.mp4`, `public/audio/`, `capture/recordings/`).

## MRR counts what Stripe charges (2026-10-28)

Owner: "The MRR tracker is inaccurate ... unkn0wnballer was grandfathered into
a 15$ pro subscription". Checked on production (read-only, admin API):
`/admin/overview` read **MRR $100 = 4 paying x $25**, legacy 0, and
unkn0wnballer's record was `plan: "pro"`, `plan_source: "stripe"`, priced $25.

**Cause.** `plan_for_price` maps the legacy $15 price id to `'pro'` (so a
grandfathered subscriber keeps every Pro feature) and the webhook stores it.
The MRR priced each payer at their STORED TIER's list price and only used
`LEGACY_PRICE` when no tier was stored, so a $15 subscriber became a $25 one
at their first subscription event after the tiers launched. Entitlement and
price are different questions.

**Fix.**
- `stripe_billing.monthly_amount(sub)`: price x quantity brought to a month,
  less a discount that is still running and is not `once` (the 50%-off first
  month is not the run rate). Works on stripe-python objects and dicts.
  None when it cannot read a price (the caller keeps what it had).
- Recorded on the user as `stripe_price_id` + `monthly_price`
  (`users.set_billing`) by the webhook (every `customer.subscription.*`
  event) and by `reconcile_one_user` (the hourly sweep and the admin "Sync
  from Stripe" button). Not access drift: nothing the user sees changes, so it
  is not broadcast or logged as a correction.
- `plans.billed_monthly(user)` is the MRR price: the recorded charge, else the
  tier's list price, else `LEGACY_PRICE`. The admin users table's `plan_price`
  uses it for payers, so the row and the MRR agree. `paying_by_tier.legacy` /
  `mrr_unknown` count the old price id or no stored tier.
- Unchanged: who counts as paying (active + Stripe customer + not granted),
  every access decision (`get_plan`), and the admin page refresh (focus).

**After deploy.** Existing records have no `monthly_price` until Stripe is
asked: the hourly sweep fills every active subscriber within the hour, or
press **Sync from Stripe** on a row to do it now. If unkn0wnballer then shows
$25, Stripe itself is charging $25 and the fix is in Stripe, not here.
kipcrap is also `grandfathered` with `plan: "pro"`; that flag only means the
account predates the tiers, so their real price will come from Stripe too.

Verified: `tests/test_mrr_billed_price.py` (12, incl. the production shape:
on the previous code MRR reads 60 where 50 is right) and a signed legacy-price
webhook through the real endpoint in `tests/test_stripe_sdk_objects.py`; full
suite 4225 passed. Not deployed from here.


## Reel v10: voice-over and phonk, all free (2026-10-28)

Owner sent their own 20 s reel (`highlightz-reel-v1-stop-clipping-for-free`,
720x1280 HEVC at ~2 Mbps, an Apple Core Media export; cuts every 8 beats at
128 BPM) and asked for a voice-over, its music swapped for something trendy and
kept quiet under the voice, natural-sounding lines, and **quality first**.
Duxxion is said DUCKS-ee-on. **The owner will not pay for a voice service.**

- History: v2 ElevenLabs free plan (no commercial use: never post it); v3
  Kokoro am_fenrir; v4 af_bella with the rewritten lines; v5 back to Fenrir
  ("the guy"), keeping v4's lines, everything at the highest quality available;
  v6 makes the $250 unmistakably a prize (owner: viewers must know they clip
  to win $250, not pay $250): "Clip for two-fifty" sounded like a price.
  v7 (owner: "the highest quality we can"): Real-ESRGAN upload copy; v8
  (owner: the beginning must flow, "stop clipping for free, instead come clip
  for $250 in prizes"): one sentence. Not "$250 in prizes": line 2 says the
  pool is $500, so $250 is "a prize". v9 (owner: say "a $250 prize", add
  "dollar", make everything flow): "two-fifty dollar prize"; the voice no
  longer fits each line inside its scene but flows (see placement below).
  v10 (owner: "two hundred and fifty dollar prize, not 250 dollar prize; stop
  being so literal and make it make sense"): amounts said the way a person
  says them, and the lines around line 1 rewritten so the whole thing fits and
  reads naturally, not just the one phrase swapped in.
- `promo/reel/make_reel_audio.py`: Kokoro-82M (Apache-2.0, local, free for
  commercial use), voice am_fenrir, **fp32 model** (onnx-community model.onnx,
  sha256 8fbea51e…), every line at speed 1.00, never sped up. Placement
  flows: a line starts 0.08 s after its scene's cut or 0.15 s after the line
  before, whichever is later (max 1.5 s behind its cut; must end before the
  closing fade). Line 1 crosses the first cut; line 2 trails its cut by 1.41 s
  (still inside scene 2), lines 3-6 by 0.50-0.69 s, landing as each scene's
  text appears; the voice ends at 19.26 s. SFX duck 6 dB
  under the voice. Hugging Face and GitHub releases
  are blocked from the sandbox, so the model comes from npm
  (kokoro-fp32{a,b,c}-shards, 19 shards; same publisher as kokoro-q8-shards,
  whose join matched its published hash) and the voices from kokoro-js 1.2.1,
  all pinned by sha256. Provenance check: the fp32 join predicts the same line
  timings as the q8 model to 0.03 s on every line, i.e. the same network.
- The script: "Stop clipping for free. Come clip for a two hundred and fifty
  dollar prize instead." (4.9 s: crosses the first cut on purpose, the amount
  landing as scene 2's "1ST $250" chip appears) / "Five hundred's up for grabs,
  and the most views wins." / "Join
  for free, clip Duxxion's stream, and post from Highlightz." / "Want an edge?
  Pro unlocks the Clip Editor and one-press posting." / "Start free, upgrade
  anytime." / "Go clip and win at highlightz dot app." ("Clip to win at…"
  came out run together, transcribed "Clip2Win"; "Clip for the prize" was
  heard as "price": both rejected by a speech-to-text check.) Say "win" for the
  prize, never "clip for $X". The reel's own end card still reads "Clip for
  $250." on screen: that text is in the owner's edit, not ours to change.
- Phonk synthesized from `promo/audio/make_audio.py` parts (original, nothing
  to license); about 18 LU under the voice, ducked 5 dB while it speaks;
  master -14.2 LUFS, -1.4 dBTP; AAC 320k.
- Picture: the main file stream-copies the source (md5-identical video
  packets). The 1080x1920 upload copy (v7): `promo/reel/upscale_reel.py` runs
  realesr-animevideov3 x2 (Real-ESRGAN, BSD-3; realesrgan-ncnn-py with bundled
  models, CPU, needs apt libomp5) over all 611 frames, one worker per core
  (its CPU path is single-threaded: ~15 s/frame/core, ~40 min on 4 cores);
  the 1440x2560 frames come down to 1080x1920, x264 CRF 10 veryslow (~18 Mbps).
  Text, HUD and labels visibly crisper than Lanczos, compression blocking gone;
  gameplay slightly smoothed. Checked against the source frame by frame (by
  index, not timestamp): SSIM 0.993 avg, 0.983 worst (the glitch at 3.7 s,
  look preserved); colour shift under 1.4/255; per-pixel frame-to-frame change
  distribution matches the source (no shimmer). **The ceiling is still the
  720p source.** A 1080x1920+ export of the reel would beat this, and its end
  card could then read "Clip to win $250." instead of "Clip for $250."
- Verified: a speech-to-text pass over the final mix reads every line, each
  starting on its scene.
- Media (`reel/*.mov`), the model (`reel/kokoro/`) and `out/` are gitignored.

## /compare: everything lines up, not just the numbers (2026-10-28)

Owner: "make sure everything, not just the numbers, lines up" on the compare
page. Only the prices were aligned (right-aligned mono inside each card).
Measured in a browser and fixed in `src/dashboard/compare_html.py` (CSS and
one inline `--rows` on `.cards`):

- **Price cards, side by side:** each card's tiers drifted to different heights
  (Eklipse's Premium/Add-ons sat 21 px above Starter/Pro, the source lines
  ended at different heights; `align-items:start` also defeated the comment
  that pinned the source line to the bottom). Now the three cards share one
  set of grid rows (`grid-template-rows:subgrid`, `--rows` = name + tagline +
  tier and note per plan of the longest card + source), so every tier, note
  and source line is level across the products. Under 900 px they stack as
  before. Without subgrid support the old stacked-per-card layout applies.
- **Feature matrix on phones:** the three answers were inline chips that wrapped
  differently per row ("14-90 days" pushed Eklipse to its own line). Now each
  row is a 3-column grid, the product named above each answer, so the answers
  sit in the same columns on every row.
- **Feature matrix everywhere:** phrased answers ("3-10", "Soon", "VOD only")
  were 13 px against 15 px for Yes / dash; one size now, and the answer cells
  share the feature title's line-height so they sit on its first baseline.

Verified in Chromium at 1440 / 900 / 390 / 320 px: card tier tops identical
across cards (762/869/976 at 1440), source lines and taglines level; phone
answer columns at one x each across all rows; one answer font size; no
horizontal overflow at any width. `tests/test_compare.py::
test_everything_lines_up_not_just_the_numbers` pins the rules (fails on the
old page). Static public page: no realtime path involved.

## The 2026-10-29 freeze: Kick webhooks used up the open-file limit (2026-10-30)

Owner: "my site went down yesterday out of nowhere ... between 9:00 and 12:00"
(evening, Eastern). Diagnosed from production, read-only, with the owner
running the commands:

- **What the server saw.** Boot -1 ran Oct 15 -> Oct 30 03:26 UTC. The reboot
  at 03:25:44 was the owner's own (root login from their usual address at
  03:24:53, `last -x`): the fix, not the cause. Last deploy Oct 28 18:26 UTC.
  No OOM kill, disk 44%, no app error lines until the freeze.
- **The traffic.** Over 99% of all requests are `POST /kick/webhook` from four
  Kick addresses (`Go-http-client/1.1`): one request per chat message of every
  Kick channel anyone lists, 13 at the time (adinross, n3on, westcol, gaules,
  starladder ... see `clips/kick_event_subscriptions.json`). 6k per 10 min at
  20:00 UTC, 20-30k from 00:00, 44.5k in the 03:10 bucket.
- **The freeze.** 03:10-03:25 UTC: 55k requests ended 499 (caller gave up),
  and the journal holds ~13,000 `OSError: [Errno 24] Too many open files` from
  `socket.accept()`: the requests in flight had piled up past the process's
  soft limit of **1024** (hard 524288), so the server could accept nothing.
  The process never exited, so `Restart=always` never fired.
- **Not a leak.** 10 h after the reboot the process held 46 descriptors (21
  sockets, 10 pipes, 13 pidfds). It was the pile-up.
- **Wasted chat.** `kick_webhook_stats`: before 23:27 UTC about 95% of the
  chat was `unclaimed` (channel listed by someone, nobody watching it live);
  after, a big channel was being watched and most of it was used.

**Fixed (owner chose 1-3 of 4):**
1. `src/main.py` raises the soft RLIMIT_NOFILE to 65536 at startup (up to the
   hard limit, never lowering; logs `open_file_limit`, or warns below 4096).
   No unit change needed on production. `deploy/highlightz.service` sets
   `LimitNOFILE=65536` too, for new installs.
2. `deploy/healthcheck.sh`, run each minute by `deploy/highlightz-health.cron`
   (**one-time install on the box**, below): asks `127.0.0.1:8000/health`
   directly; three misses in a row write `clips/health_restart.json` (time,
   misses, open descriptors) and `systemctl restart highlightz`. A stopped
   service is left alone, one miss (a deploy) is not enough, an answer resets
   the count. The next start logs `site_restarted_unresponsive` as an
   **error**, so the owner gets an alert email. Its notes:
   `journalctl -t highlightz-health`.
3. `api.KickWebhookFastPath`, the outermost ASGI layer, answers
   `POST /kick/webhook` itself with the route's contract (413 over MAX_BODY,
   declared or streamed; `kick_events.handle_delivery`'s status; 500 +
   `request_failed` on an unexpected error), skipping session, auth (a
   BaseHTTPMiddleware), security headers (another), CORS and routing. Measured
   in the dev container, signed deliveries straight into the ASGI app: 1.06 ms
   -> 0.054 ms each (0.030 of it the RSA check), all 3000 delivered both ways.
   Everything else, `/kick/webhook/` included, goes through the site as before.

**Not built (owner's call): only receiving chat someone is watching.** Today
a subscription lasts while anyone lists the channel, live or not (`prune`).
Subscribing only while a session listens would have cut ~95% of the evening's
volume, at the cost of a subscribe round-trip (and Kick's #419 quirks) when
watching starts.

Tests: `tests/test_freeze_guards.py` (16; 15 fail with the fixes reverted,
the 16th pins `/health` staying open). Full suite 4242 passed.

**Production steps (once):**
```
cd /opt/highlightz && git fetch origin && git reset --hard origin/claude/handoff-context-n4badl && systemctl restart highlightz
install -m 644 /opt/highlightz/deploy/highlightz-health.cron /etc/cron.d/highlightz-health
grep "open files" /proc/$(systemctl show -p MainPID --value highlightz)/limits   # soft 65536
bash /opt/highlightz/deploy/healthcheck.sh; cat /run/highlightz-health.fails    # 0
```

## Admin "Clean up": free up the server (2026-10-31)

Owner: "free up space on the server, go through users who have been inactive
for a week or more and clear out space, and also end streams for people who
have not accepted a clip in a week or more". Owner's choices: **free accounts
only**, **clip videos only**, **remove the channels**, **an admin button with a
preview first**. Nothing runs on its own; there is no schedule.

Admin page, tab **Clean up**: Preview (`GET /admin/cleanup`, changes nothing)
lists each account, how long ago it was active or last approved a clip, and the
videos/bytes and channels involved. A red button runs it after a `confirm()`,
sending the previewed account ids (`POST /admin/cleanup`); a preview older
than 10 minutes must be redone first. The server re-plans at run time and acts
only on accounts both confirmed and still qualifying, so someone who came back
in between is skipped (`skipped_accounts`) and nobody not shown is touched.

Rules (`src/dashboard/cleanup.py`, pure, so preview and run cannot disagree):
- **Free only**: `plans.get_plan(u) == "free"` and not admin. Paying, legacy
  $15, past_due, trialing, labeler and admin accounts are never in it.
- **Away a week** (latest of `_user_last_active`, `last_login_at`,
  `created_at` is 7+ days ago): the MP4 of each of their clips is unlinked
  (`files.clear_video`), the picture (.jpg) and the record stay, and the record
  gets `file_cleared_at`, so `_file_state` says `expired` and the card reads
  "This video was cleared". Twitch clips stay fetchable from the card (the
  existing fetch path; a landed fetch drops the mark in `on_clip_file_ready`);
  a Kick clip's video is gone for good. A file written in
  the last hour, or one being fetched, is never cleared. Uploads (the editor's
  files) are not touched.
- **No clip approved in a week** (latest approved clip's `approved_at`, else
  `created_at`; or none ever on an account 7+ days old): every channel on their
  list, paused or running, is removed with `stop_stream_internal` (the same path
  as the user pressing remove). Kick subscriptions for channels nobody lists
  any more are dropped by the next `prune_task` pass (30 min).
- Each account touched gets one note in its notifications bell
  (`users.add_notices`, kept on the record as `notices`, last 10;
  `_inbox_for` shows them as kind `notice`) saying what was done and how to
  undo it ("Add them back on Live Streams anytime").

Realtime: `clip_updated` per cleared clip, `stream_removed` per channel,
`inbox_changed` per account, all scoped to that account; all three already had
handlers. The admin page has no socket; it re-previews after a run.

Tests: `tests/test_cleanup.py` (30). Verified the tests bite: removing the
`file_cleared_at` state, the confirmed-account filter, or the new-account
grace fails 4 of them. Dashboard JSX parsed with Babel, the admin script with
`node --check` (and still has no backslash). **Not run against production
data**: what the preview shows there is the first real number; read it before
pressing the button.

## The Duxxion clip ad (2026-11-02)

Owner sent a 10.7 s clip (Duxxion scores in Rocket League, celebrates; 720x1280
HEVC 30 fps; facecam on top, gameplay below, his own burned-in caption "musty
catching strays", ending on a dimmed Instagram @DUXXION card) and asked for
"another short ad for the campaign ... professional and high quality but also
goofy and entertaining ... 20-30 seconds no voice over ... trendy music ...
talk about the campaign and joining it".

- Built in `promo/` (Remotion composition `DuxAd`, `promo/ad/`; how-to in
  `promo/ad/README.md`). Output `promo/out/highlightz-duxxion-ad.mp4`:
  1080x1920, 60 fps, 26.25 s, H.264 CRF 12, AAC 320k, -14 LUFS.
- **His speech swears throughout** (speech-to-text: "this kid f-ing sucks ...
  double tap for f-ing Musty ... I'm f-ing your dad ... f- you!"), so it is
  muted: only his laugh after the goal is heard, and the final yell is a
  censor bleep with "*BLEEP*" on screen. A speech-to-text pass over the final
  mix finds no words at all. Do not put the clip's own audio back in an ad.
- Story: hook (his celebration, "me when my Duxxion clip hits 1M views") ->
  record scratch, VHS rewind -> annotated replay (slow-mo "wait for it…",
  GOAL on the drop, "…then hits the report button") -> Duxxion's Campaign,
  live -> $500 pool -> podium $250/$150/$100 -> most views on one clip wins ->
  how to join (free; join on Highlightz, clip his stream, post on TikTok or
  Reels with #duxhighlightz and add the link; last day to post Thu, Nov 5) ->
  highlightz.app.
- Campaign facts on screen come from the live campaign as captured in
  `promo/src/data/promo-data.json`: hashtag **#duxhighlightz** (the
  "#duxxion required" in the 2026-10-25 setup note above is NOT the live
  hashtag; the first render said #duxxion and was corrected), and `end_at`
  = 12:00 AM ET Fri Nov 6, i.e. the last day to post is **Thursday Nov 5**
  (the first render said "Posting closes Fri, Nov 6", corrected). If the
  dates or prizes change, change `promo/src/ad/DuxAd.tsx` and re-render.
- Music: original, synthesized (`promo/ad/make_ad_audio.py --style`), 128
  BPM, following the edit (tape-stop, backwards rewind, slow-mo sweep, drop
  on the goal). The first version was Brazilian phonk; owner: "Different
  music but the clip is good", so two more on the same picture: `trap`
  (playful trap, marimba + pizzicato) and `jersey` (jersey club). Only the
  audio changes between them: the picture is muxed, not re-rendered. Footage: Real-ESRGAN 2x of the clip's
  first 197 frames (`reel/upscale_reel.py` gained `--work`/`--frames`).
- The clip, its frames and the renders are gitignored (`promo/.gitignore`).

## Studio ($250/month); Starter no longer sold; Pro "Most popular" (2026-11-03)

Owner: "lets remove the 10$ tier from the site. Lets add a new tier that is
250$ this needs to be better than the highest tier how can we do that. Also
make the 25$ highlighted as like 'best seller' or 'popular'". Asked which
perks: the owner took all four offered (**front of the line**, **more channels
and limits**, **clip videos kept 30 days**, **no campaign fee + direct
support**) and the name **Studio**. My default, stated to the owner: existing
Starter subscribers keep Starter at their price; it just stops being sold.

| | Free | Starter (not sold) | Pro | Studio |
|---|---|---|---|---|
| Price | $0 | $10 | $25, "Most popular" | $250 |
| Channels at once | 1 | 3 | 10 | 30 |
| Clips held for review | 20 | 50 | 200 | 1,000 |
| Highlight clips | 5 | 25 | 75 | 200 |
| Front of the line / videos kept / no campaign fee / direct support | no | no | no | yes |

All numbers live in `PLAN_LIMITS` (`src/billing/plans.py`); every page reads
them, never a literal.

**Entitled vs sold.** `PAID_PLANS` (starter, pro, studio) is what a subscriber
can be ON: `get_plan`, the webhook, `plan_for_price` and the admin all still
know Starter. `SELLABLE_PLANS` (pro, studio) is what is SOLD: checkout,
`/billing/change`, admin offers and the self-built Stripe portal config.
`/billing/checkout?plan=starter` sends people to the paywall. Upgrade prompts
go through `next_plan()`: free and starter to Pro, Pro to Studio, Studio to
nothing. `POPULAR_PLAN = "pro"` carries the one badge (landing and paywall).

**If the Studio price is not set** (`STRIPE_PRICE_ID_STUDIO` empty), checkout
and the plan-change confirm redirect to `/billing/paywall?unavailable=studio`,
which says "Studio is not open for checkout yet. Email support@highlightz.app
and we will set you up", and log `checkout_price_missing`. Never a 500. So the
deploy is safe before the Stripe price exists.

How each perk is built (flags on the plan: `priority`, `keep_files`,
`no_campaign_fee`, `direct_support`; `/me` `plan_limits` carries all four
plus `keep_days`. The first build left them out of `/me`, so a Studio
subscriber's Settings looked exactly like Pro's while every string test
passed; `test_a_studio_subscribers_screen_is_told_its_perks` now holds it):
- **Front of the line**, in three places, none of which preempts work already
  running:
  - Live slots: `acquire_live_slot` holds back up to `PRIORITY_RESERVED_SLOTS`
    (2) of the live ceiling for Studio channels, but **only as many as Studio
    channels are actually waiting** (`_priority_waiting()`: listed, not paused,
    not holding a slot) and never the whole ceiling (`cap - 1`). With no Studio
    channel waiting the reserve is 0 and nothing changes for anyone else.
  - Clip jobs: a second Redis list, `superclipbot:clip_jobs:priority`, which
    `BLPOP` drains first (`JobQueue(priority_of=uid_has_priority)`);
    `queue_length` counts both lists.
  - Renders: the one-at-a-time render slot is `render._PrioritySlot`. When it
    frees, a waiting Studio render goes next; FIFO within each class; a
    cancelled waiter passes its turn on. Used by Autopilot renders and the
    plan-based auto-edit.
- **Videos kept 30 days**: `files.kept_ids()` exempts a Studio account's clips
  from `trim_to_cap` (the size cap that clears the oldest files to make room).
  The age sweep still applies. (Admin "Clean up" only touches free accounts
  anyway.) The "N days" on every page reads `settings.clip_file_max_age_days`
  (30 by default) like the Privacy Policy does, so if prod's `.env` sets
  another number the pages say that number.
- **No campaign fee**: `creq.fee_waived(user)`; `pricing(user)` and
  `quote(budget, waived)` zero both the flat fee and the percentage, so a
  Studio streamer pays the budget only. The request screen shows "Waived on
  Studio".
- **Direct support**: a Settings row with a mail link to support@highlightz.app,
  subject "Studio support". There is no separate inbox: **the owner answers
  these**, so read that subject line first.

Who is NOT priority: admins and labelers resolve to `pro` as before, so they do
not jump the line. An admin-granted trial with plan `studio` does get Studio.

Surfaces changed: landing pricing (Free/Pro/Studio; Pro has `plan is-pop`, an
ember top rule and the "Most popular" tag), paywall, Settings (Go Studio row
for Pro, Starter's upgrade goes to Pro), queue-full and upgrade notices, admin
(Studio chip, Paying tile, offer selects are Pro/Studio), Terms ("Subscribers
on an earlier plan keep its terms until they change plans"), FAQ, llms.txt and
llms-full.txt, JSON-LD (`highPrice` 250.00), /compare, Tutorial, blog.
Opus Clip's own "Starter" plan on /compare is theirs and stays.

**Stripe side (owner did step 1 on 2026-11-02; the script does the rest).**
1. Done by the owner: product `prod_VYemn1IbgCQEkz`, named "Highlightz
   Clipping Tool", description "$250 Elite Tier", one default price of
   $250.00 USD per month. Buyers see that name and description on Checkout
   and receipts; renaming it to "Highlightz Studio" in Stripe is cosmetic and
   needs no code change.
2. `scripts/setup_studio_price.py` (run on the server, `--check` to only
   report) asks Stripe with the app's own key for that product's price,
   refuses unless it is active, monthly, USD and exactly
   `PLAN_LIMITS["studio"]["price"]` dollars, writes
   `STRIPE_PRICE_ID_STUDIO=price_...` into `/opt/highlightz/.env` (backup
   `.env.bak-studio-<time>` beside it, same permissions and owner), and
   updates every saved Customer Portal configuration that has plan switching
   ON so it offers exactly Pro and Studio (Starter dropped; proration setting
   kept). A configuration with switching off is left alone. Running it twice
   changes nothing the second time. Tests: `tests/test_setup_studio_price.py`.
   The owner's dashboard shows the price as `price_1UXXTAQKNGrpZIbHvVBxziWA`;
   that is what the run should print. Both ids were read off screenshots, where
   capital I and lowercase l look the same, so the script does not trust the
   typed product id: if Stripe has no such product it uses the account's one
   active $250/month USD price, and refuses if there are two. Never hand-type
   either id into `.env` from a screenshot.
3. Restart so the app reads the new price. The deploy paste given to the
   owner on 2026-11-03 did all three:
   `cd /opt/highlightz && git fetch origin && git reset --hard origin/claude/handoff-context-n4badl && venv/bin/python scripts/setup_studio_price.py; systemctl restart highlightz`
4. Check: `grep STRIPE_PRICE_ID_STUDIO /opt/highlightz/.env`; then as a Pro
   test account, Settings, "Go Studio": the confirm page shows $250. Do not
   complete it on a real card unless you mean to.

**OPEN: capacity for a 30-channel customer (not changed; owner's call).**
Recorded prod figures (2026-09-21, not re-read since): 2 vCPU, so a live
ceiling of 12 and a registration pool of 48 for the whole server. One Studio
account listing 30 channels is most of that pool, and `_check_server_capacity`
shares a nearly-full pool by refusing **the heaviest account first**, which
would be the $250 customer. And no more than 12 channels, across everyone, are
watched live at once; "30 channels at once" is how many can be listed, the same
meaning Pro's 10 has always had. Before the first real Studio sale: run
`python3 scripts/capacity.py` on prod, and plan a droplet resize (the ceilings
derive from the core count on restart) or set `MAX_CONCURRENT_STREAMS` /
`MAX_REGISTERED_STREAMS` in `.env` deliberately. Do not raise them without
measuring; read the capacity notes under Billing first.

Tests: `tests/test_studio_plan.py` (26) covers each perk, the sold/entitled
split, the missing-price page, the Pro to Studio confirm flow and every public
page. 21 older test files were updated to Free/Pro/Studio. Full suite 4296
passed. Dashboard JSX parsed with Babel; admin script passes `node --check`
with no backslash. Landing checked in a browser at desktop and phone width (one
badge, on Pro; no sideways scroll; no console errors). **Not done:** a real
Stripe checkout at $250, and the setup script against the live account (no key here).

## Paused channels no longer fill the server (2026-11-04)

A customer who had just upgraded to Pro could not add a channel. Prod, read
2026-11-04 02:56 UTC: **48 listed against a registration ceiling of 48**
(`max_registered_streams`, derived as live ceiling x 4 = 12 x 4), so
`_check_server_capacity` refused EVERY add with the 503 "The server is at
capacity right now", whatever the plan. Of the 48: 9 live, 9 offline, 1
starting, **29 paused**. Paused channels belong to idle free accounts (the
idle reaper); they run nothing (no worker, no poll, no slot; `restore_streams`
skips them), yet each counted as one of the 48.

Fix: `_counted_stream_keys()` (everything except `status == "paused"`) is what
the add check counts, for the total, the per-user count and the number of
users in the fair share. `scripts/capacity.py` uses the same helper and now
prints the paused count; its "live right now" reads the saved status (it used
`live_stream_count()`, which is the server's in-memory slot set and always 0
from a separate process). Unchanged: a user's own plan limit still counts their
paused channels (they are still theirs); resuming never asked this check and
still does not, so returning users get their channels back even past the
ceiling (offline polls only; going live is still rationed by
`acquire_live_slot`). Tests: 4 new in `tests/test_server_capacity.py`; the two
that matter fail with the old count.

Same read, the box itself: 2 cores, 3.8 GiB (2.2 GiB available), no swap, disk
31 of 77 GB, load average 0.54-0.72, CPU 63-90% idle over 20 s, steal 0-3%, 0
`live_slots_full` in 24 h, 0 OOM kills in 7 days, no ceiling overrides in
`.env`. **No resize is needed for current load.** Resize before selling Studio
(see the Studio section's capacity note): 4 vCPU / 8 GB doubles both ceilings.

**OPEN: adinross capture outlived its session (2026-11-03).** Kick channel
adinross went offline ~12:55 UTC; the worker logged `stream_ended` at
13:03:36 and then nothing: no `audio_meter_stopped`, no `clip_recorder_stopped`,
no `stream_not_live`, no error. Its audio meter and recorder kept retrying the
dead playlist (404) every 5 minutes (backoff working; `failures_in_a_row` 44 at
16:22). So `_cleanup` started and never reached `self._buffer.stop()`. Leading
theory, NOT verified: `stop_worker` (remove, `stop_stream_internal`, or idle
pause via `_publish_remove_stream`) cancelled the worker task while it was
inside `_cleanup`, cutting it off before the capture was stopped, and
`start()` then exits silently on CancelledError. The read-only check that
decides it (log window 13:01-13:07 UTC for pause/remove lines, nginx DELETEs,
adinross's saved status) was handed to the owner and not yet answered. The fix
either way: make the capture stop unconditionally (run cleanup so a cancel
cannot cut it off, and stop the capture before anything that can wait), with a
test that cancels mid-cleanup. The leftovers are cleared by any restart.

## Admin "Live now" tile: monitored/max (2026-11-04)

Owner: "add a counter ... next to streams monitored in the admin page that
shows me the max streams that can be monitored. Ex. 33/44 streams monitored".
The overview tile's sub-line (`ov-live-s`) was "N streams registered"; it is
now e.g. "19/48 streams monitored · 29 paused · up to 12 live at once", and
"48/48 ... · full, nobody can add a channel" in red (`.ov-full`) at the
ceiling. `/admin/overview` `streams` gained `monitored`
(`len(_counted_stream_keys())`, the exact count the add check uses, so the
tile reads full at the moment a customer gets the 503), `paused`, `max`
(`max_registered_streams`) and `live_max` (`max_concurrent_streams`);
`registered` is kept (every listed row). The big number is still live now.
The header figures now also refresh every 30 s while the page is visible
(before: only after an action or on refocus). Both ceilings derive from the
core count at startup, so after a resize the tile shows the new max on its own.
Checked in a browser against a prod-shaped store (9 live, 9 offline, 1
starting, 29 paused; ceilings 12/48), desktop and phone; tests in
`tests/test_admin_panel.py`.

## Clean up: channels go after 24 hours without an approved clip (2026-11-07)

Owner: "make it so that the clean up thing I added in the admin page gets rid
of all streams being monitored if you have not accepted a clip in 24 hours".
Only the CHANNEL rule changed (`cleanup.APPROVAL_S = 86400`, was `WEEK_S`):
a free account with no clip approved in the last 24 hours, or never on an
account at least 24 hours old, has every channel on its list removed, paused
or running. The new-account grace moved with it (24 hours, was a week), so a
free user who signed up this morning does not lose the channel they just
added. The video rule is untouched: clip videos are cleared only after a week
away. Still free accounts only, still preview-then-button, still a note in the
bell (now "in the last 24 hours"). Admin tab text and the empty-state line say
24 hours. Tests: `tests/test_cleanup.py` (the boundary at 23/25 hours, both
clocks pinned separately).

## A Kick clip with no file was sent to Kick (2026-11-10)

Bug reports from sexylexy____ (Pro) on r2m_world, a Kick channel: "it says
it's not available and to watch it on kick. Then you go on kick and it's not
there either"; later "all the files are unavailable. Even when it tries to
redirect you to kick."

**Read on prod first** (2026-11-10): her 19 r2m_world clips are ALL approved
and ALL have their file; all 19 carry `age_restricted` (the channel is flagged
mature on Kick). Store 11.6 of 15 GB, oldest surviving file 8.5 days, 51 trims
in 7 days, 0 approved files ever evicted. So the files were not missing and
the cap was not the cause.

**The mechanism.** A clip is stored and announced when it is caught
(`notify_clip_ready`); its video is cut afterwards by the stream worker and
arrives over `clip_file_ready`. In that window `has_file` is false. The modal
treated `age_restricted` the Twitch way: with no file, it showed "Age-
restricted on Kick. It cannot play here, but it plays on Kick. Watch on Kick"
and made the whole player a tap-through to `platform_url`, the Kick CHANNEL
page. A Kick clip is only the file we cut; it has never been on Kick. The
non-mature case was quieter but the same: a play ring over the thumbnail that
opened the channel page.

**Fix (ClipModal only).** `kick = clip.platform === 'kick'`: the gated banner
is `gated && !kick && !fileSrc`; `canLinkOut` is false on Kick; the play
rings render only when `canLinkOut`; a Kick clip without a file gets its own
line keyed on `file_state`: `pending` reads "Cutting the video now. It plays
here the moment it lands, usually within a minute or two. No need to
refresh." (clip_file_ready already flips the open modal via `setModalClip`),
anything else reads "No video for this clip. A Kick clip exists only as the
file Highlightz recorded, so it is not on Kick either." The expired download
note has a Kick branch that no longer says "the clip itself is unaffected".
Tests: `tests/test_kick_clip_without_a_file.py`; the gated-banner assertion
in `tests/test_age_restricted_clips.py` moved to the new condition.

**Still open: the second report** ("earlier available, now all unavailable").
Not explained by the window above. Candidates, unverified: the cut landing
hours after the clip (recorder wedged, cf. the adinross capture leak above;
check file mtime minus created_at on her clips), or `files._read_store`
returning an empty set on an OSError from scandir (an open-file exhaustion
would make EVERY clip read "no file" at once and is never cached). The
read-only check for both was handed to the owner.

## The clip store was turning unreviewed Kick clips into duds (2026-11-10)

The second half of the sexylexy____ reports (section above). Read on prod:
**111 of her 285 r2m_world videos were deleted to make room**, after 13 to
40 hours (typically 15.5). Site-wide: 938 over-cap deletions in 8 hours
against 891 new files; 3,165 unreviewed clips, 2,781 already without a video,
1,580 of them Kick; an unreviewed video lasted about 7 hours. Deletions went
from 137/day (Nov 3) to ~1,000/day from Nov 4, when the paused-channel fix
and the resize let more channels run. Store 11.6 of 15 GB; approved files were
never evicted (0 `clip_file_swept_approved`).

Why it hurt Kick users: a Twitch clip can be fetched from Twitch again after
its file goes; a Kick clip is ONLY our file. Oldest-first within pending
treated them alike.

**Change** (`files.eviction_ranks`, used by `trim_to_cap`): over the cap, the
order is now: no clip record (orphan) → pending before approved → free
accounts before paying (admins/trials resolve to a paid plan) → Twitch before
Kick → oldest first. `_TRIM_MIN_AGE_S` (1 h) and Studio's exemption are
unchanged. `clip_file_store_trimmed` now logs `kick=` and `paid=`: how many
Kick files and paying customers' files the trim had to take; both should sit
near zero while free-account Twitch files remain. Tests:
`tests/test_eviction_order.py`.

**Owner step, not in the repo:** raise the cap. Disk is 77 GB with 43 GB
free; `CLIP_FILE_MAX_TOTAL_MB=30720` (30 GB) in `/opt/highlightz/.env` roughly
doubles how long a file lasts. Neither change makes an unreviewed Kick clip
last a day at ~2,700 new files/day; what they do is spend the space on
paying customers' Kick clips first.

**OPEN, owner's call:** (1) the review queues are mostly duds (2,781 of 3,165
unreviewed clips have no video). A pending Kick clip whose file is gone can
never be reviewed with video; removing those from the queue (or hiding them
behind a "video gone" filter) would make the queue honest. Not done: it makes
clips disappear from a list, which is a product decision. (2) The r2m_world
recorder died and restarted 334 times in 4 days (and 953 audio-meter deaths
site-wide in 8 h); 33 r2m clips got no file at all. Kick HLS stability and the
2026-11-03 capture leak (adinross) are the suspects; not investigated here.

## Videoless Kick clips leave the review queue on their own (2026-11-10)

Owner, on the figures in the section above (2,781 of 3,165 unreviewed clips
with no video, 1,580 of them Kick): "Remove them. Investigate it after."

`api.sweep_videoless_kick_clips()` removes every clip that is **pending**,
**Kick**, has **no file** in the store, and is **older than 15 minutes**
(`_VIDEO_GONE_GRACE_S`; the cut lands ~30 s after the catch on prod and
`_file_state` calls a clip pending for 2 min, so 15 min is far outside both).
Twitch clips are never touched (theirs can be fetched again). Approved clips
are never touched. Same shape as `sweep_dead_twitch_clips`: pop under the
lock, one save, then announce. Each removal: `_delete_clip_file` (the picture),
ledger `VIDEO_GONE` (new in `stream_stats`; NOT `EXPIRED`, which
`evictions_since` counts for the queue-full notice, and NOT `REJECTED`, which
teaches the formula; counted in sessions, `_summarise`, `totals_by_user`),
`clip_removed` to the owner's tabs (existing handler), log
`videoless_kick_clip_removed`. One bell note per account per day
(`_video_gone_noticed`, in memory, so a restart may allow a second one),
plus `inbox_changed`. Runs every 10 minutes from a minute after start
(`sweep_videoless_kick_clips_task`, started in main.py), so the first pass
after this deploy clears the backlog; expect `videoless_kick_sweep_done
removed=~1500` once and a bell note on many accounts. Admin overview
`clips.video_gone` and the Keep-rate tile's line "N Kick removed, video gone"
show what it has taken. Tests: `tests/test_videoless_kick_clips.py` (with the
Kick-only condition removed, the Twitch test fails).

Still open, next: the recorder deaths (334 restarts in 4 days on r2m_world,
953 audio-meter deaths site-wide in 8 h) and the 2026-11-03 capture leak.

## Capture stops with its session; Kick restarts use a fresh link (2026-11-10)

Read on prod over 24 h (after the r2m_world reports above):
- streamlink failed **5,124 times with "403 Forbidden"** on Kick playback
  URLs (187 "404 Not Found", 7 "No playable streams"). Every r2m_world
  recorder restart (280) lived six seconds.
- **2,499 of 2,789 audio-meter deaths were on channels nobody listed any
  more** (r2m_world 508/day = two meters; seven other removed channels at
  ~281/day = one each), and r2m_world's recorder kept restarting too.
- Two channels that WERE live lost capture repeatedly (soymalegonzalez 185,
  mrstiventc 90).

**Cause 1, the dead link.** A Kick stream URL is the IVS playlist with a
signed `token=` that expires. AudioMeter and ClipRecorder kept the URL they
started with and retried it forever: a token expiring mid-stream cost every
clip's video for the rest of that stream; an ended stream retried a dead link
every 5 min. Twitch is unaffected (its URL is the channel page; streamlink
resolves a fresh token each launch).
**Fix:** `restart.kick_url_refresher(channel)` (own short-lived KickPlatform,
closed every call) and `restart.launch_url()`: before every RELAUNCH a Kick
pipeline asks for a fresh URL; `ChannelOffline` means do not launch, wait
(`*_waiting_channel_offline` logged once, backoff keeps growing, no
`*_process_died` spam while waiting); a failed lookup falls back to the old URL.
Wired in `StreamWorker._run_session` (meter) and `clip_recorder.ensure`
(recorder, `platform == "kick"` only).

**Cause 2, capture outliving its session** (also the 2026-11-03 adinross
open item, closed by this). Capture was stopped LAST in `_cleanup`, after
awaits that a cancel can cut short (`stop_worker` cancels the worker task;
remove, idle pause, admin Clean up all go through it); a skipped
`clip_recorder.release()` leaves the shared recorder's count above zero for
good. The exact await that was interrupted on prod was never pinned down; the
fix does not depend on it.
**Fix:** (a) `StreamWorker.stop()` halts the meter synchronously
(`AudioMeter.halt()`: `_running=False`, tasks cancelled, processes terminated,
no await) and schedules the awaitable half (`_finish_capture_stop`: reap
processes, release the recorder hold) as its own task; (b) `_cleanup` calls
`_stop_capture()` FIRST, which halts synchronously and awaits the rest under
`asyncio.shield`, so a cancel mid-cleanup cannot cut it off; references are
dropped first so nothing double-stops or double-releases; (c) backstop:
`src/ingestion/orphans.py` `reap_orphan_capture(workers)`, every 5 min from
main.py (`reap_orphan_capture_task`, first pass 2 min after start): any
running meter (`audio_meter.running()`) or recorder no live worker holds, by
identity, is halted, stopped and forgotten (`clip_recorder.reap`), logged
`capture_orphan_reaped`. On prod it should stay silent; if it logs, a leak
path still exists and the log names the channel.

Tests: `tests/test_capture_lifecycle.py` (14). Unshielding the capture stop
fails the cancelled-cleanup test; ignoring the refresher fails 4.

**To check after deploy** (read-only): 403s and deaths on unlisted channels
should fall to near zero within a day:
`journalctl -u highlightz --since "6 hours ago" -o cat | grep -cE 'Forbidden|capture_orphan_reaped'`

## Admin: Active users row (2026-11-11)

Owner: "a tracker in the admin tab that shows active users ... how many
people have been online in the last hour, couple hours, 24 hours, etc."

`/admin/overview` gained `active`: six rows, `{key, label, users, paying}`
for `now` ("Tab open now", accounts with an open socket in `_ws_clients`) and
1 h / 6 h / 24 h / 7 d / 30 d. "Online in a window" = the latest of
`_user_last_active` (stamped on every authenticated request and on opening a
socket, NOT on the 30 s keepalive, persisted to `user_activity.json` every 5
min so a deploy does not reset it) and `last_login_at`. Staff (`is_admin`)
are excluded, as in every other overview figure; `paying` uses the same
definition as the Paying tile (active, with a Stripe customer, not granted).
Rendered as a second `.rail` under the main tiles (`#act-rail`), refreshed
with them every 30 s while the page is visible.

Also fixed: on phones the 980px rule `.cell:nth-child(4){padding-left:0;
border-left:none}` (meant for the 3-column layout) beat the phone `.cell`
reset, so the 4th tile of every rail sat flush against the 3rd; the 700px
block now restores it.

Checked in a browser against a seeded store (23 accounts spread over two
months, 4 paying): every window's count matched the seed, desktop and phone,
no page errors. Tests in `tests/test_admin_panel.py` (windows, staff, open
tab, keepalive not counted, markup).

## Quick audit (2026-11-11); fixed: the videoless-Kick sweep deleting on a failed directory read

Scope: everything since the 2026-10-24 quick audit (62 commits; 43 app files,
+4,726/-872). Read-only except the one finding reproduced below.

**Clean.**
- Full suite 4,363 passed; dashboard JSX parses (Babel); admin script: one
  block, no backslash, `node --check` OK.
- Auth map: 230 routes. Every `/admin/*` route reaches `_require_admin`
  (directly or via `_admin_campaign` / `_admin_review` /
  `_own_clip_for_admin`), which checks the DB, not the session. Every
  state-changing route outside the open list resolves the session user
  (`_current_user_id`, `_campaign_viewer`, `_promote_viewer`) and checks
  ownership. Open paths are public pages, OAuth/billing prefixes and signed
  webhooks (Stripe: `construct_event`; Kick: RSA signature, 64 KB cap, also
  on the fast path in front of the middleware).
- Realtime contract: 59 events sent, 59 handled, none orphaned either way;
  `ws.onopen` → `refetchAll()` intact; no "refresh the page" copy.
- New user-supplied text: campaign entry links are parsed against a strict
  host/path allowlist and rebuilt from the matched groups, never fetched (no
  SSRF, no `javascript:` hrefs). Admin page: nothing user-typed is spliced
  into markup without `esc()` (the six unescaped splices are constant labels
  and numbers).
- Secrets: nothing in the diff; no `.env`, key or data file tracked.
- `deploy/healthcheck.sh`: 3 missed checks → one restart, counter reset, so it
  cannot restart in a loop.

**FIXED (reproduced first).** `sweep_videoless_kick_clips` (shipped
2026-11-10) nominated clips from `files.existing_ids()`, which reads as EMPTY
when the directory read fails (`_read_store` returns `frozenset()` on
OSError: open-file exhaustion as on 2026-10-29, a permission error). Repro:
with a video on disk and `os.scandir` raising EMFILE, the sweep removed the
clip. In production that is every pending Kick clip on the site, permanently,
in one 10-minute pass. Now `files.confirmed_missing(clip_id)` checks each
nominee's own file: only FileNotFoundError (with the store folder present) or
a zero-byte file counts as gone; any other error, a missing store folder or
an unsafe id means "cannot tell" and the clip stays; a pass that nominates
but confirms nothing logs `videoless_kick_sweep_unconfirmed`. `stat()` needs
no descriptor, so it still answers when scandir cannot. Tests: 3 new in
`tests/test_videoless_kick_clips.py` (fixture now uses real files); removing
the confirmation fails 2. **Rule for the future: `exists()` /
`existing_ids()` are for showing things; anything that DELETES on "no file"
must use `confirmed_missing`.**

**Open, not changed.**
1. *Dependencies.* `pip-audit -r requirements.txt`: clean. `pip-audit -r
   requirements.lock --no-deps --disable-pip` (the lock = the droplet's
   freeze): new advisories since the last patch round for urllib3 2.7.0
   (→2.8.0; streaming decompression of chunked responses, proxy TLS config),
   pyasn1 0.6.4 (→0.6.5; CPU cost decoding hostile ASN.1), oauthlib 3.3.1
   (→4.0.1; flaws in oauthlib's SERVER side, we only use the client via
   google-auth-oauthlib), python-jose 3.5.0 and ecdsa 0.19.2 (no fix; nothing
   in `src/` imports either), filelock 3.32.2 (→4.2.1; local-user symlink
   attacks, single-user box), setuptools 83.0.0 (Windows only). None is
   directly reachable in how the site uses them as far as the advisories
   read. Worth doing at the next maintenance window, as its own change with
   the suite run and `pip install -r requirements.lock` on prod: pyasn1
   (patch release) and urllib3. **urllib3 2.8.0 broke two streamlink tests in
   the dev container on 2026-11-03**, so that bump needs testing, not a blind
   pin. What prod has installed today is unverified from here.
2. *Campaign fee waiver timing.* The Studio waiver is fixed into the quote at
   submit/edit (`creq.quote(..., fee_waived(user))`); checkout charges the
   stored quote. A request quoted while on Studio keeps the waiver if the plan
   lapses before paying (and one quoted before upgrading keeps the fee until
   edited). Bounded: every request is approved by an admin first, flat fee is
   0, the percentage is 5%. Owner's call whether to re-quote at checkout.
3. *Temp files on prod.* Diagnostics handed over on 2026-11-10 wrote
   `/tmp/hz_r2m.log`, `/tmp/hz_rec.log`, `/tmp/hz_since.log` (journal
   excerpts, tokens already redacted). Harmless on a root-only box; delete.
4. *Still to confirm on prod:* the Kick 403 fix under live streams (since-
   restart count; see the capture section above).

## "Joined this week" is a calendar week, Sunday to Sunday (2026-11-12)

Owner: "make it so that it says how many people that joined this week starts
from Sunday and ends when the next Sunday starts so I have an accurate count".
The Users tile's "N joined this week" was `new_7d`, the last 7 x 24 hours.

`api._week_bounds(now, tz_name)` → (this week's start, last week's start,
zone used): Sunday 12:00 AM to the next Sunday 12:00 AM **in the viewer's time
zone**. The admin page sends the browser's IANA zone
(`/admin/overview?tz=America/New_York`); the server runs on UTC, where Sunday
starts on Saturday evening in the US, so a Saturday 9 PM Eastern sign-up would
land in the wrong week. zoneinfo handles daylight saving (the week of Nov 1,
2026 is 169 hours). A missing, malformed or unknown zone falls back to UTC and
is reported as `week_tz: "UTC"`. `/admin/overview` `users` gained
`new_this_week`, `new_last_week`, `week_start`, `week_tz`; `new_7d` and
`new_30d` are unchanged and no longer shown. The tile reads "5 joined this
week (since Sun, Nov 8) · 3 last week"; hovering says which zone. Staff are
excluded, as before. Last week is shown because a calendar-week count is
near zero every Sunday morning.

Checked in a browser with accounts created either side of Sunday midnight:
New York 5/3, a UTC browser 6/3, Los Angeles 3/4 on the same data. Tests in
`tests/test_admin_panel.py` (bounds incl. the clock-change week, the exact
turn-over second, bad zone names, the endpoint, the page).

## Admin: who is online, under the Active users tiles (2026-11-12)

Owner: "make it so I can see the online users on the new active thing".
The tiles gave counts only.

`GET /admin/active-users?window=now|1h|6h|24h|7d|30d` (admin only; 400 for
any other window) returns the accounts behind one tile: `name` (Twitch login,
Kick slug or username), `platform`, `plan` / `plan_label`, `trial`, `paying`,
`last_active`, `tabs` (open sockets), `channels` (listed), sorted tabs-open
first then most recently active, capped at `_ACTIVE_LIST_MAX` (300) with
`more`. It shares `_ACTIVE_WINDOWS`, `_last_seen()` and the staff exclusion
with the overview's counts, and `_counts_as_paying()` restates the Paying
tile's rule for one account; a test asserts the list's `count`/`paying` equal
the tile's for every window.

Admin page: the tiles are pickable (`data-win`, click or Enter/Space, the
picked one underlined); `#act-list` under them starts on "Tab open now" and
shows Account (green dot = tab open; the name opens the same account panel as
Details), Plan, Last active, Tab open, Channels. Re-read with the tiles every
30 s and at once on a pick; a stale answer for a tile no longer picked is
dropped. Empty states: "Nobody has the site open right now." / "Nobody used
the site in this window." Delegated listeners only; no inline handlers.

Also fixed: the phone labeller (`labelCells` via the MutationObserver) only
saw tables drawn inside an existing `.tw`; a render that writes
`<div class="tw"><table>` into a plain container was skipped, so the Clean up
tables and this list stacked into cards with no column names under 700px. The
observer now also labels `.tw` wrappers among the added nodes.

Browser run (throwaway server): two users' sockets open → both listed with
green dots within the same load; picking Last 24 hours switched the list;
a name opened that account; closing a tab removed it within 1 s server-side;
empty state; phone cards labelled. **Test-environment note:** the real
dashboard loads React/Babel from unpkg.com, which the dev sandbox blocks, so a
headless dashboard never boots or opens its socket here; the run opens
`/ws` from a same-origin page instead (scratchpad `online/flow.cjs`).

## Packages after the 2026-11-11 audit: pyasn1 updated, urllib3 stays (2026-11-13)

Owner, after resizing the droplet: "lets update everything now".

- **pyasn1 0.6.4 → 0.6.5** in `requirements.lock` (four advisories, all CPU
  exhaustion on hostile ASN.1; a patch release). The dev container has run
  0.6.5 for every suite run this week. Prod needs
  `venv/bin/pip install -r requirements.lock` once; the deploy command given
  to the owner on 2026-11-13 includes it.
- **urllib3 stays 2.7.0.** Re-checked today rather than assumed: with 2.8.0
  installed to the side, `tests/test_streamlink_urllib3.py` fails exactly as
  in the 2026-10-22 incident (streamlink 8.4.0's `_PERCENT_RE` stand-in has no
  `.sub`). Do NOT bump it alone. The route is still streamlink 8.6.x +
  urllib3 2.8.0 together, tried against a live Twitch AND a live Kick stream
  before the lock changes (8.6 changes both plugins). The dev container cannot
  reach Kick's IVS hosts, so that trial has to run on the droplet in a
  throwaway venv, not in the app's.
- **Left as they are, with the reason:** oauthlib 3.3.1 (the flaws are in its
  server side; we use the client through google-auth-oauthlib; 4.x is a major
  bump), filelock 3.32.2 (local-user symlink attacks; root-only box; 4.x is a
  major bump under huggingface_hub), python-jose 3.5.0 and ecdsa 0.19.2 (no fix
  published; nothing in `src/` imports either), setuptools 83.0.0 (Windows
  only).

**Droplet resize:** the owner reports it was done on 2026-11-13. NOT yet read
back from the box; until the check output says so, the "Production
environment" block at the top (2 vCPU / 3.8 GiB, ceilings 12 / 48) is the last
verified state. Expected after a move to 4 vCPU / 8 GB: live ceiling 24,
listed ceiling 96, both derived at startup.

## The limits follow the 16 GB resize (2026-11-13)

Owner: "update the sites benchmarks now so I can hold more streams ... I got a
16 gb server I should be able to hold much more". Nothing here was read from
the new box (the dev container is not production); every number below is
worked out by the app at startup from the machine it finds itself on.

**What already followed the resize, with no change:** the LIVE ceiling (usable
cores x 6) and the listed ceiling (live x 4). They are re-derived at every
start, and they follow CORES, not RAM: 16 GB with 8 vCPUs is 48 live / 192
listed, with 4 vCPUs 24 / 96, with 2 vCPUs still 12 / 48.

**What did not follow, and now does (`config/settings.py`):**
- `clip_capture_max_total_mb` was a fixed 4 GB for every live channel's rolling
  video buffer. It is a FUSE: past it `ClipRecorder._prune_loop` logs
  `clip_capture_over_global_cap` and stops the recorder, and a Kick clip is
  nothing but a cut from that buffer. A ring is the newest ~190 s of the
  channel's rendition, 80 to 200 MB; 48 live is up to 9.6 GB, so the bigger
  ceiling would have blown the fuse on a healthy box. Now:
  `max(4096, min(live ceiling x 200, 15% of the disk))`.
- `clip_file_max_total_mb` was a fixed 15 GB of cut clips, past which
  `files.trim_to_cap` deletes the oldest unreviewed videos (prod 2026-11-10:
  2,781 of 3,165 unreviewed clips had no video). Now `max(15360, 40% of the
  disk)`: 30.8 GB on the old 77 GB disk, 128 GB on a 320 GB one.
- **The old numbers are floors**, an unreadable disk keeps them, and a value in
  `.env` (`CLIP_CAPTURE_MAX_TOTAL_MB`, `CLIP_FILE_MAX_TOTAL_MB`) still wins, 0
  included (0 means "no cap" to the code that enforces them). "Was it set" is
  `model_fields_set`, not a sentinel, for that reason. The buffer budget uses
  the RESOLVED live ceiling, so pinning `MAX_CONCURRENT_STREAMS` moves it too.
- New startup log line `capacity_limits` (cores, disk_mb, live, listed,
  capture_mb, clip_store_mb, pinned). The older "derived ..." lines log through
  the stdlib at import, before logging is configured, and never reached the
  journal; this one does.

**`_STREAMS_PER_CPU` is still 6, on purpose.** It was measured on the 1-vCPU
box before video capture existed (a live channel now runs four processes, not
two), and `tests/test_server_capacity.py` holds it to 4..8. It moves only on a
reading from the new box at a busy hour.

**`scripts/stream_cost.py` was rewritten, because its answer was wrong in the
direction that matters.** It counted live channels as "streamlink processes
running"; since capture each live channel runs two, so it reported twice the
channels at half the cost each and a ceiling twice what the box could take. It
now tells processes apart by what they were started to do (meter streamlink /
meter ffmpeg / recorder streamlink / recorder ffmpeg / other ffmpeg / the app)
from `/proc/<pid>/cmdline`, never printing one (a playlist URL carries a signed
token). It also measures **the app's one loop**: the main thread of
`python -m src.main` (`/proc/<pid>/task/<pid>/stat`). Chat scoring, every Kick
webhook, every socket and the dashboard run on that one thread, which can use
one core however many the box has. **A resize does not move that limit**, so on
a bigger box it can bind before CPU or memory do; the script prints room by
memory, by CPU across all cores, and by the loop, and takes the smallest. Its
verdicts: NOT PRODUCTION, TOO THIN (under 5 live), RAISING IT LOOKS SUPPORTED,
THE LIMIT IS HIGHER THAN THIS SAMPLE SUPPORTS (pin `MAX_CONCURRENT_STREAMS`),
THE LIMIT FITS. `scripts/capacity.py` now says where each number comes from
and prints both disk budgets.

**OPEN, in this order:**
1. The owner pastes the check below from the new box. Then rewrite the
   "Production environment" block from it (cores, RAM, swap, disk, ceilings).
2. At a busy hour, `venv/bin/python scripts/stream_cost.py --sample=20`. If it
   says the limit is higher than the sample supports, pin
   `MAX_CONCURRENT_STREAMS` to its number in `.env`. If it says raising is
   supported and the loop is not what binds, `_STREAMS_PER_CPU` can move (the
   test's 4..8 window moves with it, with the reading recorded there).
3. Not changed, still sized for one core: one caption at a time with
   `cpu_threads=1` (`src/captions/transcribe.py`), one render at a time
   (`src/autopilot/render.py`), one clip fetch at a time (`src/clips/fetch.py`).
   Detection has to win over all three, so they wait for the reading too.

Check after deploy (read-only, prints no secrets):
`cd /opt/highlightz && nproc && free -h | sed -n 2p && df -h / | tail -1 && grep -E '^(MAX_CONCURRENT_STREAMS|MAX_REGISTERED_STREAMS|CLIP_CAPTURE_MAX_TOTAL_MB|CLIP_FILE_MAX_TOTAL_MB)=' .env; venv/bin/python scripts/capacity.py 2>/dev/null | sed -n 4,16p; venv/bin/python scripts/stream_cost.py --sample=20 2>/dev/null | sed -n '/WHAT IS RUNNING/,$p'`

Verified here: 30 tests in `tests/test_server_capacity.py` and
`tests/test_stream_cost.py` are new; each change was broken on purpose and a
test failed (the 4 GB fuse, the disk share, the store floor, both `.env` pins,
the double count, the loop scaled by cores, a thin sample recommending). The
script was run against a stand-in box in this container: the real app plus six
"live channels", each a pass-through named `streamlink` with the real arguments
feeding the real ffmpeg with the meter's and the recorder's arguments, writing
real 2 s segments. It reported 6 live (the old count: 12), the four process
kinds, 31 MB per ring, and refused a verdict as NOT PRODUCTION. Those costs are
a test pattern's, not a stream's: they say the script reads a box correctly,
nothing about what the droplet can carry.

### The first reading from the new box, and the pin (2026-11-13, same day)

The owner pasted `scripts/stream_cost.py` from prod and asked for the 24 live
to go higher. **It was the OLD script** (the deploy had not been run), so its
"RAISING IT LOOKS SUPPORTED. 24 -> 135" is the faulty verdict the rewrite
exists to stop: 4 streamlink processes are 2 live channels (it said 4), and
its too-thin guard looked at the 38 LISTED channels instead of the live ones.

What the paste does establish: 4 cores, 15.62 GB (14.54 GB available), no
swap, load 0.01 / 0.06 / 0.07. Streamlink + ffmpeg for the live channels:
442 MB RSS and 3.0% of one core, so about 221 MB and 1.5% per live channel if
two were live. Python (the app plus the script): 3.9% of one core.

The same numbers through the new script's arithmetic: by memory ~62, by CPU
~86, **by the app's one loop ~35** (2 live x 70% / 3.9%, charging the app's
whole CPU to the two live channels), verdict TOO THIN. The only non-thin
reading on record is 2026-11-04 on the old box: 9 live, 10-37% of 2 cores busy
all-in, so at worst 8.2% of a core per live channel, which is ~36 on 4 cores
at 75%. Two careful readings land on the same number.

**Decision: `MAX_CONCURRENT_STREAMS=36` in prod's `.env`** (listed derives to
144, the buffer budget to 7.2 GB). One step, +50%, not the computed maximum.
A pin and not `_STREAMS_PER_CPU`, because the per-core cost is a fact about a
CPU model and this is one reading on a new one: the 2026-08-22 figure (8 live
= 93.4% of the 1-vCPU box's core) has not been explained away, the meter is
unchanged since, and `tests/test_server_capacity.py` still holds the constant
to 4..8. The peak demand seen so far is about 20 at once (12 live plus 8
waiting, 2026-11-11), so 36 will not be reached before there is a busy reading.

**The pin does not follow a resize.** With the line in `.env` the ceiling is 36
on any core count; after another resize, change or remove it.

**To go past 36:** `venv/bin/python scripts/stream_cost.py --sample=20` (the
NEW script, after the deploy) with 10 or more channels live. Raise to what it
supports if the verdict is RAISING IT LOOKS SUPPORTED, in one step again. If
"the app's one loop" is what binds, more cores will not help and the work is
in the app (Kick webhooks are the first place to look: one HTTP request per
chat message of every listed Kick channel, on that loop).

Also fixed before it could mislead: a VOD scan starts a streamlink with the
meter's `audio_only,worst`, so the new script would have counted a scan as a
live channel. Processes are now `meter` / `recorder` only when unmistakable
(`--stdout`, and `--loglevel warning` for the audio one); a scan, a clip
fetch and anything unreadable are "other streamlink". A test holds the four
call sites in `src/` to the arguments the script reads, and fails if a fifth
place starts a streamlink.

## The GTA 6 breaking-news ad (2026-11-14)

Owner sent an 8.8 s clip (`Highlightz_GTA6_Breaking_News_Branded.mov`,
720x1280 HEVC 24 fps: an AI news anchor in a BREAKING NEWS studio whose wall
turns into a purple Highlightz one, saying "Breaking. GTA 6 is coming. Who's
clipping the biggest moments first?", then a Highlightz end card) and asked
for "another ad using this video as the hook". No length, voice or topic was
given, so the defaults are the earlier ads': 20-30 s, no added voice-over,
original trendy music, professional but goofy.

- Built in `promo/` (Remotion composition `GtaAd`, timing in
  `promo/src/ad/gta.json`, how-to in `promo/ad/README-gta.md`). Output
  `promo/out/highlightz-gta6-ad.mp4`: 1080x1920, 60 fps, 24.4 s, H.264 CRF
  12, AAC 320k, -14 LUFS.
- **It is a product ad, not a campaign ad** (Duxxion's campaign ended Nov 5).
  It answers the anchor's question: hook (his clip, untouched, 5.625 s = 3
  bars, a lower third showing each word as he says it) -> freeze "YOU ARE. …if
  Highlightz is watching" -> "GTA 6 drops. Everyone goes live." (30 live
  tiles) -> "You can't watch them all. Highlightz can." (30/30 at once) ->
  "Chat explodes…" (trigger score) -> "…it's already a clip." (Approve) ->
  "Make it vertical. Post in one press." (Pro) -> "Everyone else: still
  scrubbing the VOD." -> "It's free to start." -> end card, "Catch it live.
  Post it first.", highlightz.app. The newsroom stays throughout as an "HZ
  NEWS" bar.
- **Every claim is the site's own wording**, read from the landing page and
  `PLAN_LIMITS` that day: 30 channels on Studio / 10 Pro / 1 Free; "already a
  clip"; "Trigger score · live" against the channel's threshold; the signal
  "Chat Calls For The Clip"; "Cam + Game", 1080x1920 60 fps, one-press TikTok
  posting (Pro); Free = one channel, Twitch or Kick, no card, no time limit.
  No speed is promised; no release date is given for the game. If plans or
  features change, change `GtaAd.tsx` and re-render.
- **Not used:** any GTA logo, art or footage ("GTA 6" is plain text); any real
  channel, streamer or screenshot (tiles, clip and phone are drawn); the
  TikTok logo.
- **OPEN, told to the owner: the clip has a "KlingAI 4.0" watermark** (bottom
  right), the mark that tool puts on clips made without a paid plan. The ad
  leaves it visible and does not crop or cover it. Before the ad runs paid,
  the owner should confirm the plan allows commercial use or re-export from
  one that does; a clean file drops in as `promo/ad/gta-hook.mov`.
- Audio: his voice is the only speech (speech-to-text over the final mix reads
  his three sentences and nothing else). Music is the Duxxion ad's playful
  trap, synthesized, moved to F# minor because his clip has a steady 1480 Hz
  tone (an F#) under the voice.
- Footage: Real-ESRGAN 2x (realesr-animevideov3) of the first 145 frames with
  30% of the plain resize kept under it. The photographic model was tried: it
  is cleaner on a face but ~7 min a frame on this CPU.
- **Tooling that had gone stale, fixed:** the container's Playwright headless
  shell is now build 1243 with a different folder layout, so
  `promo/remotion.config.ts` and `promo/ad/stills.mjs` look it up instead of
  naming build 1194; `stills.mjs` takes the composition from `AD=`. `pip` on
  this image belongs to Python 3.13 while `python3` is 3.11: install with
  `python3 -m pip`. `libomp5` needs `apt-get update` first. Speech-to-text
  here: `faster-whisper` with a Whisper small model that npm carries in four
  parts (`@skillninja/shortmovie-telop-model-p0..p3`; Hugging Face is blocked);
  it is only used to read audio, never shipped.
- The clip, its frames and the renders are gitignored (`promo/.gitignore`).

## Admin page said 7 paying, Stripe 5: past-due subscribers were flipped back to "active" hourly (2026-11-14)

Owner: "It says I have only 5 paying on stripes site but 7 on my admin page
this needs to be synced up". Diagnosed on production first (the owner ran
`scripts/paying_check.py`), then fixed.

**What production said.** Stripe was charging 5 customers and all 5 were on
the admin's list. The two extra, **kipcrap** and **unkn0wnballer**, were
`past_due` in Stripe and `active` here. No sweep errors in 26 h. So not a
deleted customer, not a free subscription, not a shared customer.

**Cause.** The hourly sweep is two steps. `reconcile_one_user` asked Stripe
about each linked customer and correctly wrote `past_due`. Then
`_adopt_orphaned_subscriptions`, which exists to link subscriptions to
accounts that have NO customer stored, listed every live subscription
(`past_due` counts as live), found the account "not active", and set it to
`active`. Same pass, seconds later, every hour. The record read `active` all
but a few seconds of the day, so `_counts_as_paying` counted them, MRR
included their $25 and $15, the admin's "card failing" segment could never
show them, and their own Account screen said Active. An existing test covered
past_due but its fake Stripe returned the subscription only when asked by
customer; real Stripe returns it in the unfiltered list too.

**Fix (`_adopt_orphaned_subscriptions`).**
- An account that already has this customer linked is left alone: the sweep
  just wrote what Stripe said about it.
- An unlinked account is adopted in the state Stripe reports (`active`,
  `trialing` with Stripe's trial end, or `past_due`), never a made-up
  `active`. `live_subscriptions_by_user` now carries `trial_end`.
- Most committed subscription first, and the snapshot is updated after an
  adoption, so a second subscription for the same account meets the conflict
  check instead of overwriting the first.
- **Blast radius:** nothing that decides access changed. `past_due` keeps the
  plan (GRACE_STATUSES), so nobody loses anything; when Stripe gives up, the
  existing lapse path runs as before. What changes is what the record says.

**Two things added with it.**
- **The first sweep runs 2 minutes after a start** (`_RECONCILE_FIRST`), then
  hourly. It used to wait the full hour and every deploy restarts the clock:
  a billing fix took an hour to show, and a day with a deploy an hour never
  reconciled.
- **New live event `billing_changed`** (quiet: the handler re-reads `/me`, no
  toast), sent when a subscription's status changes and the plan does not,
  from both the sweep and the webhook's grace branch. The Account screen
  shows the status, so the realtime contract applies; before, a tab said
  "Active" until its next reload. `subscription_expired` / `_active` still
  cover the changes that do alter the plan.

**After the deploy:** within about 3 minutes the Paying tile reads 5, the
population line gains "2 card failing", and MRR drops by $40. (Both accounts
kept Pro while Stripe retried until 2026-11-16; see "A failing card loses the
paid plan" below, which reversed that.)

**`scripts/paying_check.py`** (read-only, 34 tests): each account the tile
counts next to Stripe's answer for its customer (PAYING / FREE / PAUSED /
TRIAL / NOT ACTIVE / GONE / UNKNOWN), anyone Stripe charges that the tile
leaves out, a sum that lands on Stripe's count, who has a card failing, and a
price check. Names only, no emails, ids cut to six characters.

**OPEN: four of the five paying accounts had a last invoice of $6.25** while
the admin counts each at $25.00 (ceezatlas, dornerclipz, RexborHH,
sexylexy____; inssesion paid $25.00). Not changed, not yet known:
- If it was a first-month code, the discount is gone from the subscription
  and $25 is right from the next invoice. The script's PRICE CHECK now prints
  whether a discount is still attached and until when; the owner's next paste
  settles it.
- If a discount is still attached, MRR is too high by $18.75 each. The likely
  reason would be `monthly_amount`, which reads `discount.coupon`:
  stripe-python 15.2.0 speaks API `2026-05-27.dahlia`, where the discount
  object is not the shape that code was written against, and
  `authoritative_subscription` does not expand `discounts` at all. Fix that
  only after the paste shows a running discount.

**Still true, still unfixed (not this bug):** `authoritative_subscription`
returns None on any exception, so a customer deleted in Stripe leaves its
account as it was for ever. Do not patch it by treating "No such customer" as
"inactive": with the wrong key in `.env` every customer reads that way and
one sweep would downgrade all of them. It needs a guard (other customers
resolving in the same pass) or a flag on the admin row.

## Admin Users tile: rows in two groups, "joined today", and who joined (2026-11-16)

Owner, with a screenshot of the tile ("200 free · 7 paying · 7 on trial · 2
comped · 2 card failing · 14 joined this week (since Sun, Nov 15) · 54 last
week · 5 staff", wrapped over four lines): "make it so that I can view new
users that sign up today as well in over here and also can we organize it
better".

- **The tile is two short lists side by side**, a label and its number to a
  row: **Plans** (Free, Paying, On trial, Comped, Card failing in red; a plan
  nobody is on is left out except Free and Paying; the rows still sum to the
  total) and **Joined** (Today, Yesterday, This week, Last week). Under them:
  "Week began Sun, Nov 15. N staff not counted."
- **It is the wide tile** (`#rail{grid-template-columns:2fr repeat(5,1fr)}`).
  The first version stacked nine rows in a normal-width tile and made the
  strip 600 px tall with five tiles of blank space; side by side it is ~400.
  At 980 px the strip is three equal columns as before. On a phone the Users
  tile takes the whole first row and the other five pair up after it, so the
  left-hand tiles are the EVEN ones there: the rules are scoped to `#rail`
  because the Active users strip shares `.rail` / `.cell` and keeps its own.
- **Today and yesterday are midnight to midnight where the viewer is**
  (`_day_bounds`, beside `_week_bounds`; both use `_viewer_zone`). Yesterday is
  the calendar day before, so it is right on a 23 or 25 hour day.
- **Each Joined row is a button** that lists who, in a panel under the strip
  (`#new-list`, hidden until a row is pressed; the same row again, or Close,
  hides it): account, plan, when they joined, how they found us, last active,
  channels; newest first; a name opens the account panel. New endpoint
  `GET /admin/new-users?window=today|yesterday|week|last_week&tz=`.
  `_joined_windows` is the one definition of the four windows for both the
  counts in `/admin/overview` (`new_today`, `new_yesterday`, `day_start`
  added) and the lists, so a count and its list cannot disagree.
- Realtime: the admin page re-reads the overview every 30 s, and the open
  list with it, so a sign-up appears in both without a reload.
- **Fixed with it:** a name in either list (active, joined) did nothing when
  the account was newer than the page's own list of accounts (re-read every
  60 s). `openFromList` now reads the accounts again when it cannot find one.
- `admin_new_users` is added to the allowed readers of the found-us answer in
  `tests/test_found_us.py`: it shows the answer to the admin, as the account
  panel does, and acts on nothing.
- The CSS is on the 4 px scale (the spacing test refused 2 px and 3 px), the
  script has no backslash and no inline handler, `node --check` passes.

Verified in a browser (Chromium, admin in New York, seeded accounts either
side of each boundary) at 1440, 1100, 900 and 390 px: the tile's rows, each
list and its order, an 11:59 PM sign-up landing in yesterday, the picked row
surviving the 30 s refresh, a name opening the account (including one the
page had not loaded), Close, Enter on a row, phone cards carrying their
column names, no page errors, no sideways scroll. 16 new tests; full suite
4513 passed.

## A failing card loses the paid plan; its channels are held, not deleted (2026-11-16)

Owner: "for the peoples whose cards are failing we need to do something about
that so they dont have access to the site". **This reverses a decision
recorded above** (the Billing section's grace handling, 2026-08): a `past_due`
subscriber used to keep the tier they were billed for through Stripe's whole
retry window. On this date two accounts (kipcrap, unkn0wnballer) were past due
and still on ten-channel plans.

**The rule now: no payment, no paid plan.** `plans.get_plan` returns Free for
`past_due` (`CARD_FAILING`). The stored tier is kept, so `active` brings it
straight back. My reading of "don't have access", stated to the owner: they
land on **Free**, like anybody who is not paying, not locked out of the site
altogether, and it applies at the first failed charge, with no days of grace.
Both are one-line choices if the owner wants them otherwise.

`incomplete` (a first payment mid-confirmation) is unchanged. `GRACE_STATUSES`
still lists both and still means "Stripe holds a subscription": never told it
ENDED, never sold a second one (checkout sends `past_due` to the portal).

**What happens to their channels: held, not deleted.** `_enforce_stream_limit`
is the one choke point every path already calls. For `past_due` it no longer
pops the excess: `_hold_streams_for_billing` pauses them and marks the record
`hold: "billing"` (no worker, no poll, no live slot, not counted against the
server). The channel added first keeps running, as Free allows one.
- Nothing but payment brings them back. `_resume_user_streams` (opening the
  site) skips held records; `patch_stream` no longer starts a worker for a
  paused channel (changing a preset was a way round); the clean-up tool's
  `is_free` leaves `past_due` accounts alone.
- `_settle_billing_hold(uid)` puts held channels in line with the billing as
  it is NOW: charge went through, enforce the plan then restart them all,
  oldest first; Stripe gave up (`inactive`), the normal lapse removes what
  Free does not cover; still failing, fill any unused Free allowance. It is
  called from the webhook's active branch, the sweep, and **every five minutes
  by `idle_stream_reaper`**, so no path that changes a status has to remember.
- The accounts already past due on deploy get no webhook. The reaper's
  existing lapse block catches them within five minutes: channels held, told
  once.

**What they are told.** Once per failure (Stripe sends an event per retry;
`_subscription_status_before` makes the repeats quiet): a toast
(`subscription_expired` with `_lapse_message(plan, "past_due")`: "Your payment
did not go through ... Update your card under Settings and your plan and
channels come straight back", never "ended") and a bell note. In the
dashboard, until it is fixed: a bar under the header on every screen with
**Update card** (`/billing/portal`), the Account screen's status "Payment
failed — on Free" with the same button in place of the upgrade row, and held
channels labelled "paused · payment failed". No new event names.

**Also changed because past_due now costs something:** the webhook's "another
subscription is still live" guard runs for `past_due` too, so a duplicate
subscription failing does not drop a customer whose real one is being paid.

**For the owner to know (told):** a customer whose card fails and is fixed two
days later is charged for the month from the original renewal date, and was on
Free for those two days. Stripe's own setting decides how long it keeps
retrying and what it does at the end (Settings, Billing, Subscriptions and
emails: retry schedule, and "send emails when card payments fail").

Tests: `tests/test_card_failing.py` (22: the hold, the four ways not to get
round it, the way back, Stripe giving up, the reaper catching an account
already past due, a paying account never held, and two that drive real Stripe
events through the webhook), and the tests that described the old rule were
rewritten to describe this one (`test_billing_grace`, `test_subscription_
reconcile`, `test_admin_stripe_sync`, `test_cleanup` unchanged because the
tool now exempts them). Six mutations each failed a test. Full suite 4540
passed; dashboard JSX parsed with Babel. **Seen in a browser:** the real
dashboard booted headless (React and Babel served from their npm packages,
the capture rig's trick) as a past-due account at 1440 and 390 px: the bar,
both held channels labelled, the Account row; the first render clipped the
button on a phone ("pdate car") and that was fixed.


## The owner is weighing a time limit on Free; what it costs to run (2026-11-17)

**Not decided. Nothing in the product changed.** Owner, 2026-11-17: "I am
thinking of giving the Free Tier a time limit of like 10-20 hours so it makes
people have to upgrade to paying tiers." They asked for a short deck of where
things stand first, and got one (six slides, delivered in chat, not in the
repo): the three plans as `PLAN_LIMITS` has them, Free in detail, the account
split from the admin page on 2026-11-16 (218 accounts: 200 free, 7 paying, 7 on
trial, 2 comped, 2 card failing, 5 staff not counted), the cost, and the idea
as an open question.

**The one running cost, from the owner: the server is $96 a month.** Record it
here because nothing in the repo or on prod can tell a later session. Stripe's
fee comes out of each payment, so it is not a bill. Four Pro subscriptions at
the full $25 cover the server; what actually comes in is still unknown here
(four of the five subscribers Stripe was charging on 2026-11-15 had a last
invoice of $6.25; the price check in `scripts/paying_check.py` is waiting on
its prod output).

**If the limit is built, these have to be answered first** (put to the owner on
the last slide, not answered yet): hours of what (time a channel is actually
watched, or time since sign-up); what happens at the limit (does the account
keep its clips and can it still open them); whether the 200 accounts already on
Free get the same limit; which number between 10 and 20.

**It reverses a recorded decision, so read that one before starting:** the
2026-08-26 note at the top of `src/billing/plans.py` ("Free is now permanent
and deliberately thin. It is not a sampler with a clock on it"), written after
the 7-day trial converted badly. And the site promises it in more than a dozen
places, all of which change with it: `grep -rn "no time limit\|never expires\|
stay free" src/` (home page, pricing lead, the questions section, the sign-in
page, the guides, the compare pages, `llms.txt`, and the three link-preview
descriptions).

**Found while reading those lines and fixed:** the sign-in page still said
"Plans start at $10/month", two weeks after Starter came off the site. It says
$25 now, and `tests/test_audit_fixes.py` holds the figure to the cheapest plan
in `SELLABLE_PLANS` instead of a typed number. Static page, nothing realtime.

## YouTube posting: where it stands, and uploads are private until YouTube's audit (2026-11-18)

Owner, 2026-11-17: "I need to work on getting youtube shorts auto upload added
to the site". **It is already built** (the 2026-09-15 section: uploader,
connect flow, Scheduler, and Autopilot posts to YouTube by itself) and has been
held back since 2026-10-05 by `PUBLIC_PLATFORMS`. What is missing is Google's
side, which only the owner can do.

**Prod, read by the owner on 2026-11-18 (out of date within the day: the keys
went in and the app was published, see "Google's app is published" below):**
`GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` are NOT set, `UPLOADS_ENABLED` is set,
`PUBLIC_PLATFORMS` is not set (so TikTok only). So no Google Cloud project is
wired in yet: this starts at step 1 of "Posting: platform setup" above. The
steps were given to the owner again in chat.

**There are TWO Google reviews, and the earlier notes only named one:**
1. *Consent-screen verification* (Google Auth Platform, Verification Center):
   removes the "unverified app" warning and the 100-user cap. Wants the home
   page, the privacy policy on the same domain, the domain verified in Search
   Console, a recording of the connect-and-post flow, and a reason per scope.
2. *YouTube API Services audit* ("YouTube API Services - Audit and Quota
   Extension Form"). **Until this passes, YouTube locks every video the app
   uploads to private**, whatever the upload asked for (API projects made
   after 2020-07-28), and a video locked that way cannot be made public later:
   it has to be posted again. This is also where more quota is asked for.

**What changed in the code (the only change):** `YOUTUBE_AUDITED` (new, default
off; `config/settings.py`), the YouTube twin of `TIKTOK_AUDITED`. While it is
off the uploader asks for `private` itself and the result carries a note
("Posted as private (visible only to you): YouTube keeps every upload from
Highlightz private until Google finishes reviewing the app..."), shown beside
"Posted · View" on the Scheduler card and in Post now, where TikTok's note
already shows. Before this the site asked for public and reported "Posted"
with a link nobody but the owner of the channel could open. With it on:
public, no note, unless YouTube's own answer says the video is not public, in
which case the card says that. No new event, no new screen: `note` already
rides the post result to the UI.

Blast radius: only `src/publish/providers/youtube.py`'s post step. Nobody but
admins and early-access accounts can connect YouTube today, and prod has no
Google keys, so nothing a customer does changes. Tests: three in
`tests/test_publish_posting.py` (private + note before the audit, including
when YouTube answers "public"; public and silent after; a non-public answer
after says so); each fails under its own mutation. Full suite 4543.

**The day YouTube's audit passes, both switches together:**
`PUBLIC_PLATFORMS=tiktok,youtube` and `YOUTUBE_AUDITED=true` in prod `.env`,
then restart. Opening the platform without the second leaves every customer's
upload private with the note.

**Not verified, say so when it matters:**
- No real upload to YouTube has ever been made by this code; it is tested
  against canned answers. The owner's first Post now as admin is the proof.
- The quota. The notes say 10,000 units a day at 1,600 an upload (six a day
  for the whole app). Third-party write-ups from 2026 say Google changed this
  to about 100 uploads a day in a bucket of its own; Google's pages could not
  be opened from the dev session (developers.google.com is outside its allowed
  hosts). The real figure is on the project's Quotas page in Cloud Console.
- Whether asking for `private` avoids the lock (so the owner of the channel
  can flip it public in YouTube Studio) or the lock applies anyway. The note
  is worded for either.

## YouTube opens to accounts ahead of Instagram, and the site says so everywhere (2026-11-18)

Owner, 2026-11-18, after putting the Google keys on prod (both read "set"):
"make the changes to the site and make it live. Make it known everywhere on
the landing page and everywhere on the site." This reverses the 2026-10-05
choice to keep YouTube "coming soon" until Google approves. It is the owner's
call and was made knowing uploads land private (told twice the day before).

**The switch is still `PUBLIC_PLATFORMS`.** The default stays `tiktok`; the
go-live is `PUBLIC_PLATFORMS=tiktok,youtube` in prod `.env` and a restart
(command given to the owner). Taking `youtube` back out and restarting undoes
all of it. **Not confirmed run yet**: check `.env` before assuming it is live.

**Why code had to change: the copy knew two states and this is a third.**
Every page branched on `_rel_auto()`: off meant "TikTok alone", on meant the
"everything" wording, which names Instagram. Adding `youtube` to the switch
would have promised Instagram Reels on the landing page, the FAQ, both briefs
and the compare page that minute. Now:
- `src/publish/release.py`: `auto_live()` (what is posted to by itself and
  open), `all_live()`, `youtube_private()` / `youtube_note()`, and
  `YOUTUBE_PRIVATE_NOTE`, the ONE sentence every surface uses ("Until Google
  finishes reviewing Highlightz, YouTube keeps what it uploads private on your
  channel."). It deliberately does not say the video can be made public by
  hand: whether YouTube allows that for an unaudited app is not known.
- `api.py`: `_rel_mixed()`, `_rel_auto_names()`, `_rel_youtube_sentence()`.
  The mixed branch is new in: the Scheduler block's sub-heading and "Connect
  once" card, the FAQ answer, structured data ("auto-posting to YouTube built
  in."), the link-preview swap (only the sentence that NAMES platforms),
  `llms.txt`, `llms-full.txt`. The "everything" branches are untouched except
  that they also carry the private sentence while it is true.
- `compare_content.py`: the "Auto-posts to Shorts and Reels" cell reads
  **Shorts** (a string, like "VOD only"), not a tick, with Reels "built and
  coming soon"; the "choose them if" card becomes "You want Reels or TikTok
  posted for you automatically."

**Made known (all follow the same switch, none appear while YouTube is held):**
- Landing: a second line above the headline, "NEW Autopilot: now posts to
  YouTube Shorts", leading to `#post` (`<!--PROOF_YOUTUBE-->`, filled per
  request like the campaigns one, which it sits above as a pair); a plan row
  "Posts to YouTube Shorts for you" No / Yes / Yes; the Scheduler block and
  FAQ reworded to lead with it.
- `llms-full.txt` plan table gets the same row.
- Dashboard: a bar under the header on every screen, "New: Highlightz posts
  your clips to YouTube Shorts for you." Pro: **Connect YouTube**
  (`/publish/connect/youtube`), shown only once the connections have answered
  and the channel is not connected. Everyone else: **See Pro**. Closed with ×
  (`hz_yt_shorts_seen` in localStorage, listed in the Cookie Policy). Not
  shown to a past-due account (it already has a bar).
- Dashboard wording that typed "YouTube and Instagram" now reads the account's
  own connections through `autoPosting(connections)` (Scheduler chips' hint,
  the drawer, Post now's tooltip, Autopilot's "Where should it post?", the
  first-run steps). With neither open it still reads "YouTube and Instagram",
  so the TikTok-only dashboard is word for word what it was.

**Realtime:** no new event. The bar and the hints are derived from `/me`
(`features.posting`, new `features.youtube_note`) and `/publish/connections`
(new `private_note` on the YouTube row, so an admin testing before release
reads it too); both are already in `refetchAll`, so a restart on the go-live
brings the bar to every open tab on reconnect, and connecting the channel
removes it without a reload.

**What a customer gets today, and what the owner was told:**
1. Uploads land PRIVATE until YouTube's API audit passes; every promise on the
   site carries the sentence, and the post result repeats it.
2. Google's consent screen must be "In production" (Audience, Publish app) or
   only listed test users can connect; unverified, it shows Google's warning
   screen and stops at 100 users.
3. No real upload has ever been made by this code. The first one is the proof.
4. The daily upload limit for the whole app is unknown from here (6 by the old
   notes, about 100 by 2026 write-ups).

**The day YouTube's audit passes:** `YOUTUBE_AUDITED=true` in prod `.env` and
restart. Uploads go out public and the private sentence leaves every page by
itself. **When Meta approves Instagram:** add `instagram` to
`PUBLIC_PLATFORMS`; the "everything" wording returns and the mixed branches
stop being reached.

Tests: `tests/test_youtube_rollout.py` (12: the arithmetic, every public page
rendered under the switch before and after the audit, the announcements only
while true, the TikTok-only pages unchanged, the dashboard strings); five
mutations each failed a test. `test_dashboard_contract` updated for the
derived sentence. Full suite 4555 passed; dashboard JSX parsed with Babel.
**Seen in a browser** (the real pages, headless, 1440 and 390 px, YouTube
open, Instagram held): the two lines above the headline, the Scheduler block,
three plan rows, the bar for a Pro and a Free account with the right button,
the Scheduler chips (Connect YouTube, Connect TikTok, Instagram · soon) and
hint, Autopilot's hint, the bar closing and staying closed after a reload; no
page errors, no sideways scroll.

## Google's app is published; the site warns people about Google's warning (2026-11-18)

Owner, 2026-11-18: "looks like youtube shorts is broken right now it says I
need to complete the verification process". **Nothing in the code was
broken.** The Google Cloud project's consent screen was in *Testing*, where
Google turns away every account that is not a listed test user with "has not
completed the Google verification process" (and where a connection that does
get made stops working after 7 days, because Google expires the refresh
token). The owner published it the same day (Google Auth Platform, Audience,
Publish app): "its published".

**Where Google's side stands now (told by the owner, not read from here):**
- Keys: `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` are in prod `.env` (the
  earlier section's "NOT set" is out of date). Never in the repo.
- Client: Web application, redirect URI
  `https://highlightz.app/publish/connect/youtube/callback`.
- Publishing status: In production, **not verified**. So everybody connecting
  sees "Google hasn't verified this app" and has to choose **Advanced**, then
  **Go to highlightz.app (unsafe)**; and the app stops at **100 accounts**
  until verification is approved.
- Branding given to Google: home page `https://highlightz.app`, privacy
  `https://highlightz.app/privacy`, terms `https://highlightz.app/tos`, and a
  120 px logo made from `src/dashboard/static/icon.png`.
- Still to do, owner's side: submit the consent screen in the Verification
  Center (review 1 of the two in the section above; wants a reason for each
  of the two scopes and a recording of connect-and-post). Offered: the
  wording for both scopes and the script for the recording. The YouTube API
  audit (review 2, `YOUTUBE_AUDITED`) is separate and unchanged.

**What changed in the code:** a page of the site's own before Google's
warning. `GET /publish/connect/youtube` now answers with a small card
(`_GOOGLE_UNVERIFIED_HTML` in `src/dashboard/api.py`, the same look as the
plan-change card) that says what Google is about to show, which two links to
choose, to tick every checkbox, what the two permissions are, and that it can
be disconnected in Settings. Its button goes to
`/publish/connect/youtube?go=1`, which is the old behaviour (state, PKCE,
redirect to Google). "Not now" goes to `/`.

**Why on the route and not beside a button:** there are six Connect YouTube
links in `aurora_html.py` (Settings, the Scheduler twice, the editor twice,
the "New: Highlightz posts your clips" bar), all plain links to this route. One page on the route
covers every one of them and any added later, and it is read at the moment it
matters. No JSX was touched.

**The switch:** `GOOGLE_APP_VERIFIED` (new, `config/settings.py`, default
off). **The day Google approves the consent screen:**
`GOOGLE_APP_VERIFIED=true` in prod `.env` and restart; the route sends people
straight to Google again. Leaving it off after approval costs one extra click
and describes a warning nobody sees, so do turn it on.

Realtime: nothing a tab shows changes here (it is a step on the way out to
Google and back), so there is no event. The connection appearing after the
callback is wired as before.

Blast radius: only `publish_connect`, only for `youtube`, only after the
checks that were already there (uploads allowed, platform configured,
platform open to this account), and before any state is put in the session.
The callback is untouched. Other platforms never reach the branch.

Tests: five in `tests/test_youtube_rollout.py` (the page and its words with
no redirect; `?go=1` goes to Google; with the switch on there is no page;
TikTok never gets it; the switch defaults off) and the existing connect test
in `tests/test_publish_posting.py` now goes through the page first. Four
mutations (ignore the switch, ignore `go`, every platform, never shown) each
failed a test. Full suite 4873 passed. **Seen in a browser** at 1280, 375
and 320 px: one card, no sideways scroll, both links 40 px or taller.

**Not verified:** that connecting works now that the app is published (the
owner has not said so yet), and what Google's screen looks like for this
project in particular. The words on the page ("Advanced", "Go to
highlightz.app (unsafe)") are Google's standard ones for an unverified app;
if the owner's screen reads differently, change the page to match it.

## Posting to X: built, and it does not exist until its keys are in (2026-11-18)

Owner, 2026-11-18, right after the YouTube release: "lets get X active now
too". Nothing for X existed (no platform, no provider), so this is a build,
not a switch. **Not run against X**: there are no X keys on prod yet, the dev
session cannot reach `api.x.com` or `docs.x.com`, and the calls are written
from X's documentation as web search reported it. The owner's first post as
admin is the proof; every refusal X makes is shown on the card in X's words.

**What X needs from the owner (given in chat):** an app in the X developer
console (console.x.com) with OAuth 2.0 user authentication, type "Web App",
callback `https://highlightz.app/publish/connect/x/callback`; its OAuth 2.0
Client ID and Client Secret as `X_CLIENT_ID` / `X_CLIENT_SECRET` in prod
`.env`; and **credit bought in the console**. No review to wait for: a post is
public at once.

**X BILLS PER POST. This is the product's first cost that grows with use.**
Pay-per-use since 2026-02, no free tier for a new developer: about $0.015 a
post, about $0.20 for a post whose text has a link, credit prepaid, HTTP 402
"credits depleted" when it is gone (third-party write-ups of X's price list,
2026-11; not read on X's own page). Guards, all in `config/settings.py`:
- `X_DAILY_POSTS_PER_USER` (default 10): past it a post is a RETRYABLE
  failure ("Today's 10 posts to X from Highlightz are used. This one goes out
  by itself when the next slot opens.") and the worker's 15-minute retry
  sends it when the rolling 24 hours allow. Counted on the connection
  (`extra["posts"]`, never in `public()`), after the post exists. Worst case
  per account: 10 x $0.015 x 30 = $4.50 a month. A reconnect resets the count
  (known, left alone).
- `X_ALLOW_LINKS` (default off): links are removed from the text sent to X
  and the card says "Links were left out of the X post." The matcher is
  approximate on purpose (scheme, `www.`, or a bare domain on a common
  ending).
- 402 is told as ours ("Highlightz's posting credit with X has run out. That
  is ours to fix, not yours; the post will be retried."), stays retryable, and
  is `log.error("x_credits_depleted")` so the alert email reaches the owner.

**The provider, `src/publish/providers/x.py`:** PKCE sign-in at
`x.com/i/oauth2/authorize` (scopes `tweet.read tweet.write users.read
media.write offline.access`), token exchange at `api.x.com/2/oauth2/token`
with the secret as HTTP Basic, `GET /2/users/me` for the @handle; then
`POST /2/media/upload/initialize`, `/{id}/append` in 4 MB multipart segments
(built by hand: `_http.request` takes bytes), `/{id}/finalize`, a STATUS poll
until `succeeded`, and `POST /2/tweets` with the media id. Text is cut to 280
counted X's way (twitter-text weights: emoji and CJK are two, a link is 23),
at a word, with an ellipsis; an empty caption posts the video alone.

**Refresh tokens are single use on X**, so `providers.ensure_fresh` now takes
a lock per connection and re-reads the stored tokens inside it (a Post now
landing during the worker's refresh would otherwise send a dead token and
strand the account). Applies to every provider; the others were not affected.

**X is OPTIONAL (`release.OPTIONAL`, `release.offered`).** With no keys it is
not "coming soon", it is absent: not in `public_platforms`, `held_platforms`,
`/publish/platforms`, or an account's `/publish/connections` (the admin keeps
a row for the set-up card). Typing `x` into `PUBLIC_PLATFORMS` without keys
changes no page (held by a test that compares every surface). With keys but
not public it reads "Posting to Instagram and X is coming soon." and the admin
can connect and test. Public: `PUBLIC_PLATFORMS=tiktok,youtube,x`.

**X is posted to by itself** (`release.AUTO`, `autopilot.AUTO_PLATFORMS`),
like YouTube; TikTok still never is.

**Wording.** The "named" branch added for YouTube now names whatever is live
(`_rel_accounts`, `_rel_products`, `_rel_only_youtube`): "Connect your
YouTube channel and X account once...", the line above the headline
("now posts to YouTube Shorts and X"), the plan row ("Posts to YouTube Shorts
and X for you"), structured data, link previews, both briefs, the paywall.
`_rel_mixed()` is now "anything but exactly YouTube + Instagram with nothing
held", since the old "everything" wording names only that pair. Compare: the
Shorts/Reels cell is decided by membership, and X adds "It posts to X by
itself too." Privacy Policy lists X among connectable accounts. Dashboard:
X mark in `POST_BRAND`, `AUTO_IDS`, and the "New" bar names what opened and
is closed per platform (`hz_yt_shorts_seen` holds a list; the first day's
`1` means YouTube), its button connecting whichever account is still to do.

**Platform limits (`platforms.py`):** 280 characters, mp4/mov, 2:20 (one
cut-off, so ideal == hard, exempted by name in `test_publish_platforms`), no
preferred ratio (the fit check skips an empty one, in Python and in JS).

Realtime: no new event (connect, disconnect and post results ride the
existing ones). Tests: `tests/test_x_posting.py` (26: the whole conversation
against canned answers, the cap, links, the 280 cut, 402, 429/401/5xx, the
refresh lock, absent-without-keys, and the rows and connect redirect through
the real API), three more in `tests/test_youtube_rollout.py` for the pages
with X open / in the switch with no keys / set up but held; six mutations
each failed a test. Full suite 4584 passed; JSX parsed with Babel. Seen in a
browser at 1440 and 390 px with YouTube and X open: the line above the
headline, the plan rows, the bar, Connect X on the Scheduler, the hints.

**Not verified, say so when it matters:** the exact request and response
shapes X accepts (above all the multipart append and the STATUS poll); X's
prices; whether an ordinary account may post 2:20 through the API; X's
automation rules for posting on a user's behalf (their OAuth consent is the
basis, and the cap keeps volume low). `docs.x.com` and `api.x.com` are outside
the dev session's allowed hosts.

## X is left blank; a survey when somebody cancels (2026-11-18)

**X:** owner, 2026-11-18, about the X keys: "leave it blank for now". Nothing
to do: with `X_CLIENT_ID` empty X does not exist anywhere on the site (the
section above). Do not prompt for it again unless they bring it up.

**The cancellation survey.** Owner, same message: "When users end their
subscription make them take a survey".

**Where a cancellation happens, and so where this hooks in.** Nobody cancels
on the site: "Manage billing" opens Stripe's page and the cancel button is
there. Until today the site learned nothing until the paid period ran out. So
the trigger is the webhook: `_cancel_survey_from_event` runs right after
`apply_subscription_event` for every `customer.subscription.*` event, inside
its own try/except (it sits in the code that hands out and takes away access;
a survey must never break that, and a test makes it throw to prove it).
`src/billing/cancel_survey.py` is the one place that reads the event:
- still active with `cancel_at_period_end` (or `cancel_at`): they pressed
  cancel. **Ask now.** Stripe sends them back to the dashboard seconds later
  and the question is waiting.
- that flag gone again: they kept the plan. The question is withdrawn.
- ended outright after being paid for, `cancellation_details.reason` empty or
  `cancellation_requested`: ask (an immediate cancel).
- a failed card is never asked "why did you cancel": not `past_due`, not a
  subscription Stripe gave up on (`payment_failed`), not one that was already
  inactive (our own refund-and-cancel of a duplicate signup).
- `cancellation_details.feedback` / `.comment` present: Stripe's own cancel
  page asked and they answered (that step is off unless switched on in
  Stripe's portal settings, and skippable there). It is recorded as the
  answer, in our vocabulary (`STRIPE_FEEDBACK`), and they are not asked twice.

**One question per cancellation.** `token` = subscription id + `canceled_at`.
Stripe repeats events and sends several per cancel; the same token is never
asked or recorded twice, and a second cancellation months later is a new one.

**Storage** (`src/auth/users.py`, beside `found_via`, same shape):
`cancel_survey_due` {token, asked_at, plan, ends_at} while unanswered, and
`cancel_surveys` [{reason, detail, at, plan, token, source}] on the account
(source `user` or `stripe`). On the account on purpose: deleting the account
deletes its answers. `CANCEL_REASONS`: too_expensive, not_using,
clips_quality, missing_feature, technical, hard_to_use, switched, temporary,
other (only `other` requires the line, up to 500 characters).

**The dashboard.** `/me.cancel_survey_due` ({plan, ends_at} or null) drives
`CancelSurveyModal`: "What made you cancel?" It cannot be skipped, the same
way the found-us question cannot (no close, no Escape, no backdrop click,
Send disabled until answered), and it goes in front of announcements, offers
and the onboarding questions (after found-us). The one other door is
"Changed your mind? Keep your plan" to the billing page; keeping the plan
there withdraws the question through the webhook. `POST /billing/cancel-survey`
only while one is due.

**Realtime:** the webhook sends `billing_changed` (already handled: re-reads
/me) when the question becomes due or is withdrawn, so an open tab shows or
drops it with no reload; the answer sends `cancel_survey_saved` (new, handler
added) so the account's other tabs close it. /me is in refetchAll, so a
reconnect re-derives it.

**The admin page:** a new tab, **Cancellations** (`GET /admin/cancellations`):
answers per reason with shares, every answer with the account, the plan and
their words ("on Stripe" marked), and who cancelled but has not answered yet.
Names only. Refreshes while open, like Onboarding.

**What it cannot do, and what was told to the owner:**
- Nobody can be made to answer who cancels and never opens the dashboard
  again. They show under "waiting". Switching on Stripe's own reason step
  (Stripe Dashboard, Settings, Billing, Customer portal, Cancellations,
  cancellation reasons) catches some of those at the moment they cancel, and
  those answers arrive here by themselves.
- It starts with cancellations made after the deploy. Subscriptions already
  set to cancel are only picked up if Stripe sends another event for them
  (it does when the period ends).
- The hourly sweep is deliberately NOT a second trigger: it only sees live
  subscriptions, cannot tell a cancel from a failed card for one that is
  gone, and a missed survey costs nothing.
- Needs `customer.subscription.updated` and `.deleted` on the Stripe webhook,
  which the billing code already depends on.

Tests: `tests/test_cancel_survey.py` (22: what each event means, one question
per cancellation, Stripe's answer counting once, Stripe's events driven
through the real `_process_stripe_event` for cancel / undo / immediate cancel
/ failed card / reason step / a survey that throws, the endpoint and /me, the
modal's answers matching the server's and having no way out, every emitted
event having a handler, the admin read-out and labels). Six mutations each
failed a test. Three older tests that pinned the modal ordering line or the
count of `billing_changed` senders were updated. Full suite 4606 passed; JSX
parsed with Babel; the admin script passes `node --check` with no
backslashes. **Seen in a browser** (real dashboard, headless, 1440 and 390
px): the question over the dashboard, Escape and a backdrop click leaving it
there, "Something else" refusing to send with nothing typed, the answer
saving and the question not returning after a reload, and the admin tab
listing both answers with the words typed.

## Feedback page: a name opens that account's details (2026-11-18)

Owner: "make it so I can click someones name in the feedback page and see the
details about them".

On `/admin/feedback-page` the name at the top of each thread is now a button.
Pressing it opens a drawer on the same page, beside the thread, so the reply
box is still there: plan (with what they pay), status, last seen, last
sign-in, joined, email, how they found us (and their words), referrer, promo;
why they cancelled, if they have answered the survey; lifetime clip decisions;
the channels they monitor; their eight most recent clips.

- **Read-only on purpose.** It makes two GETs (`/admin/users/{id}/streams`,
  `/clips`) and nothing else. Granting, revoking, offers, stopping channels and
  deleting stay on the admin page, where the controls and their confirmations
  already are. **Manage this account** goes to `/admin?user=<id>`, and the
  admin page now opens the drawer for the account named in the address (its
  boot `refresh()` gained a `.then`). **Message them** picks the person in
  the composer above, the way arriving with `?to=` does.
- **Drawn from what the page already had**: it loads every account for the
  composer (`PEOPLE`, from `/admin/users`). A name pressed before that list
  arrives waits for it (`PEOPLE_READY`); an account deleted since it wrote in
  reads "This account no longer exists." A thread with no `user_id` keeps a
  plain name.
- **One source, not two copies.** The drawer's CSS moved out of `ADMIN_HTML`
  into `_ADMIN_DRAWER_STYLE`, which both pages include (the admin page's HTML
  was hashed before and after: identical apart from the boot lines). The
  found-us and cancellation labels are lifted from the admin page's own tables
  at import (`_admin_js_table`, filled after both literals close like
  `<!--STALLED-->`).
- Closes with the X, Escape, or a click outside; focus returns to the name.
  On a phone the drawer is the full width, so the X is the way out.
- The composer's own list of people was left alone: a name there ticks the
  person, which is what that list is for.

No realtime change: the admin pages have no socket and nothing a user sees
moved. Tests: `tests/test_feedback_who.py` (11: the button, read-only, every
typed field escaped, labels and styles from one source, the deep link, both
scripts through `node --check` with no backslashes, the deleted account); four
mutations each failed one. `test_found_us` updated for the boot line. Full
suite 4617 passed. Seen in a browser at 1440 and 390 px with three threads:
the drawer for a paying account, Escape returning focus to the name, the
deleted account, Message them picking the person, and Manage this account
landing on the admin page with their drawer open.

## "Two servers": the reading, what it means, and a tool to time the loop (2026-11-18)

Owner: "I need to upgrade the server asap we are getting a lot of action how
can I make it so I have two servers working together basically".

**The first real busy-hour reading** (`scripts/stream_cost.py --sample=20`,
pasted by the owner, 2026-11-18 12:01 UTC, prod):
- 4 cores, 15.62 GB, 10.99 GB available (70% free), no swap, load 0.53 per
  core. **Disk is 192.69 GB** (51.88 used): the resize did grow it from 77.
- **33 live of 36 allowed** (pinned), 75 listed of 144.
- Highlightz used 85.8% of the box's 400% (about 21%). Per live channel: about
  160 MB and 1.3% of a core in its own processes.
- **The app's one loop: 43.6% of the one core it can use, about 1.3% per live
  channel.** Room by memory ~93 live, by CPU ~115, **by the loop ~52**. The
  script's verdict: RAISING IT LOOKS SUPPORTED, 36 -> 52, in one step.
- Cut clips on disk: **28.41 GB of 30.00 GB**. On a 192 GB disk the derived
  budget would be about 77 GB (40%), so `CLIP_FILE_MAX_TOTAL_MB` is pinned in
  prod `.env` (not read; inferred from the round 30.00). At that fill the
  store evicts clip videos early, free accounts' pending ones first.

**What the owner was told.**
1. A bigger server buys nothing today, and two servers cannot "work together"
   as the code stands. It is ONE process (`src/main.py`: uvicorn, the stream
   workers, the clip processor and every background task on one asyncio loop)
   with its state in memory and in JSON files on that disk, and the workers
   call the dashboard's objects directly (`dashboard_api._streams`,
   `broadcast`, `notify_clip_ready`, `SHARED_BUFFERS`). A second copy would be
   a second, separate site.
2. The limit is that one loop, at about 52 live on a server of ANY size.
3. Given (not confirmed run): one command that sets `MAX_CONCURRENT_STREAMS=44`
   (a step, not the computed 52: the limit has to hold on a heavy-chat night)
   and removes the `CLIP_FILE_MAX_TOTAL_MB` pin so the clip store follows the
   disk. Re-measure with 40+ live before going to about 50.
4. Past about 50 live the work is taking load OFF that loop. Whether that is a
   cheap fix or the big split depends on what the 44% is, which nobody knew.

**So: `scripts/loop_profile.py`, a tool that says what the loop is busy
with** (`src/maintenance/loop_profile.py`). For N seconds it wraps asyncio's
`Handle._run`, the one method every step of the loop goes through, and times
each step under what it belongs to: a named task by its kind
("worker-<user>:<channel>" is "worker"), an unnamed task by the function it
runs, anything else by the callback's name. The report: busy share of the one
core, each activity's share / steps a second / average / longest, the steps
that held the loop 50 ms or more, and the thread's own CPU (well below busy =
the loop was BLOCKED on a disk or a call, not computing). Names only: no
values, arguments or command lines, safe to paste.
- **Asked for with a file, not a signal**: the script drops
  `loop_profile.request` in the data folder and `watch_task` (one `exists()`
  a second, started in `main()`, never raises) answers it. A signal sent to a
  service still running older code would kill it; an unanswered file does
  nothing, and the script says "run the deploy command".
- Stdlib only (a deploy never runs pip). About a microsecond per step while
  the window is open; the wrapper comes off first thing when it closes, also
  when the report cannot be written.
- **The first version sampled the main thread from a second thread and was
  WRONG**: a second thread only looks when the main one lets go of the
  interpreter lock, which a loop of sub-millisecond steps does exactly as it
  goes back to waiting, so a task burning half a core read as 0.4% busy. A
  test with a known load caught it before it shipped. Do not "simplify" this
  back to sampling.
- It does not see INSIDE a step. All web requests appear together as
  starlette's middleware coroutine and uvicorn's `run_asgi`. The next
  question is asked of the one activity this names.

Run it while channels are live:
`cd /opt/highlightz && venv/bin/python scripts/loop_profile.py`

**What to do with its output (next session):** read the top two or three
rows. If the workers dominate, read what a worker does per chat message and
per audio block on the loop (parsing, scoring, the RMS of raw PCM in Python)
and move or batch it; halving 1.3% per channel doubles the ceiling without
touching the architecture. If web requests or sockets dominate, look at what
is polled and what is broadcast. If long steps show under "held the loop",
those are synchronous file writes or calls on the loop and move to a thread.
Only if none of that is enough is the answer the real split: workers in their
own processes (then their own server), talking to the site over Redis instead
of calling into it, with the clip files on storage both can reach.

Tests: `tests/test_loop_profile.py` (16: names never carry an account or a
channel, a half-busy loop reads as half busy, a blocking step is seen as
blocking, the wrapper always comes off, the bookkeeping cannot raise into the
loop, one window at a time, the request file, the watcher surviving anything,
no signals and nothing to install, the report). Full suite 4633 passed. Run
against the real app locally (`python -m src.main` with Redis, requests coming
in): the request was picked up and the report named the real activities.

## What was filling the loop, and taking it off (2026-11-18, second reading)

**The second reading, 43-44 channels live** (owner pasted both scripts,
2026-11-18, after `MAX_CONCURRENT_STREAMS=44`): `stream_cost.py` put the
app's one loop at **64.8%**, about 46 live by its 70% line; clip store 26.02
of 77.08 GB (the cap now follows the disk). `loop_profile.py`, 20 s, 54,806
steps: **busy 63.1%**, thread CPU 57.1% (6% of the busy time BLOCKED).

| share | what | what it was |
|---|---|---|
| 17.7% | `task: billing-reconcile` | 236 ms steps, longest 533 ms: a blocking Stripe HTTPS call inside `async def authoritative_subscription`, once per customer, during the hourly check (and 2 min after every restart) |
| 8.1% | starlette middleware coro | ONE step of 1.6 s: an admin endpoint parsing the whole lifetime ledger on the loop |
| ~13% | `recorder-prune-<channel>` x22 | 29 ms each, every 5 s: listing the channel's segments AND `total_bytes()`, a recursive glob of EVERY channel's folder. N recorders x N folders |
| 3.1% | `_SelectorSocketTransport._read_ready` | socket reads (chat, sockets, requests) |
| rest | per-channel `engine-`, `audiometer-reader-`, `profile-`, `finish-clip-`, clip-processor | the actual work; `finish-clip` and `clip-processor` hold the loop 125-138 ms at a time (not yet looked at) |

So about 40 of the 63 points were housekeeping, not channels. **The sustained
cost of a live channel on the loop is nearer 0.6% than the 1.4% the totals
suggested**, which by the loop alone is over 100 live.

**Fixed (commit of this section):**
1. **Recorder prune** (`src/ingestion/clip_recorder.py`): the listing and
   unlinking run on a two-thread pool of their own (`_IO`; the default pool
   also runs caption transcription), and the whole-store total is
   `total_bytes_shared()`: measured off the loop at most every 15 s for the
   whole process, stamped before the walk so the other recorders use the last
   figure meanwhile. What is kept and deleted is unchanged; the global cap
   still stops capture, a few seconds later at worst.
2. **Admin ledger reads** (`src/stats/stream_stats.py`): `all_rows_shared()`
   and `totals_by_user_shared()` parse on a worker thread, one parse at a time
   per reading, kept 60 s (`_SCAN_MAX_AGE`). `/admin/overview` (asked for every
   30 s by an open admin page), `/admin/users` (every 60 s) and
   `/admin/stream-stats` use them. `/admin/users` also counted clips once per
   ACCOUNT (users x clips); it is two `Counter`s now. **Accepted cost: lifetime
   totals on the admin page can be a minute behind.** What a user sees
   (`missed_since`, `for_user`) still reads the file directly. `conftest.py`
   forgets the kept reads around every test.
3. **Hourly billing check** (`src/billing/stripe_billing.py`):
   `authoritative_subscription` and `live_subscriptions_by_user` make their
   Stripe call with `asyncio.to_thread`. Because the app now keeps running
   during the call, `reconcile_one_user` re-reads the account afterwards and
   **leaves it alone if status, plan or customer changed meanwhile** (a
   webhook landed; its write is newer than Stripe's answer in hand). Three
   older tests modelled the store as already-updated from the first read and
   were rewritten to show `before` until the write.
   **NOT changed: every other Stripe call** (checkout, portal, the webhook's
   `has_other_live_subscription` / `customer_email`, cancels, refunds: about
   19 call sites in async functions) still blocks the loop for its round trip.
   They are per user action, not periodic, so they were not in the reading.
   Converting them is NOT mechanical: the webhook handler is effectively
   serialized today BECAUSE nothing in it yields, and two events for one
   customer would be able to apply out of order once it does. It needs a lock
   around `_process_stripe_event` first.
4. **The profiler** groups per-channel tasks into one row per kind (the known
   prefixes in `_PER_ITEM`, and any other names that differ only after their
   last hyphen), so the next report shows `recorder-prune` as one total and
   prints no channel names.

**Told to the owner:** the resize they did in the meantime could not, by
itself, let more channels in; with these fixes it can. One command: deploy,
`MAX_CONCURRENT_STREAMS=60` (a step; expected loop about 35% there, 70% if
only the prune fix worked), then both scripts again with the channels live
before going further. The new droplet's size has not been read back.

**Next, in order, from the next reading:** `finish-clip` / `clip-processor`
holds (synchronous work when a clip is finished); `profile-<channel>` (14 ms
steps: a JSON write per channel on the loop); `engine` and `audiometer-reader`
are the real per-channel floor. After that the limit is the box (CPU about 100
live on four cores by the last reading), and THEN a bigger server or a second
one is what adds capacity.

Tests: `tests/test_loop_relief.py` (13) and two in
`tests/test_admin_stripe_sync.py` (a webhook mid-check is not overwritten;
the two Stripe calls do not run on the loop's thread). Full suite 4648 passed.
Not yet run on production.

## The live limit follows what the server measures (2026-11-18)

**Owner:** "I want to maximize live monitored streams as much as possible
without breaking the server." `MAX_CONCURRENT_STREAMS` had been moved by hand
four times in a week (24, 36, 44, 60), each after somebody ran a script. A
fixed number is too low on a quiet night and too high on a loud one.

**What exists now (`src/ingestion/headroom.py`, `api.acquire_live_slot`).**
A task (`headroom`, in `main()`, never raises) reads three things every 2 s
and keeps a 15 s average: the app's one loop (the loop thread's own CPU, % of
one core), the box's CPU (`/proc/stat`, % of all cores), and `MemAvailable`.
It also tracks how late it wakes, which is the loop being held up.

- **`LIVE_AUTO_BASE` (new, default 0 = OFF).** Unset, nothing is consulted and
  the limit is `MAX_CONCURRENT_STREAMS`, exactly as before.
- **Set, the two numbers mean different things.** `LIVE_AUTO_BASE` live
  channels are let in without asking (a number the box is known to carry);
  from there up to `MAX_CONCURRENT_STREAMS` (now the HARD MAXIMUM, the most
  the box is ever asked for) a channel gets in only while one more would
  still leave the loop under 65%, the box under 75% and a tenth of memory
  (1.5 GB at least) free. Paying plans are held to wider lines, which is
  their reserved room when the limit is a measurement: Pro 70% / 80%, Studio
  75% / 85% (see the next section).
- **It can only say no.** Never past the hard maximum; a live channel is never
  put out; no readings for 12 s means nothing past the base.
- **It predicts.** A channel let in during the last 45 s has not reached the
  readings, so it counts as a full share (the measured average per settled
  channel, never under 1% of the loop / 1.5% of a core / 170 MB), and at most
  `STEP = 6` NEW channels may be in that state at once. Past the floor the
  limit climbs six channels per 45 s, each batch measured before the next. A
  channel that gave a slot back under 3 minutes ago and takes one again is
  reconnecting, not new (`note_released` / `note_admitted(key)`): it counts
  in the arithmetic but never holds up the climb. `release_live_slot` only
  reports a slot that was actually held, because every waiting channel calls
  it every 30 s.
- **A restart is not new load** (every deploy restarts; a Twitch hiccup drops
  every feed). Twice a minute the number of channels the readings say the
  box is carrying is noted, and **a channel that held a slot in the last 3
  minutes** is let straight back in, up to that many (`floor(key)`,
  `returning(key)`). It is written to `headroom.json` in the data folder,
  with the channels' keys, so a restart reads it (ignored when older than 10
  minutes or unreadable; a file from the first version, with no keys, counts
  for anybody that one time). Without this every deploy would have left
  channels above the base queued for minutes. **It is for the channels that
  were running and nobody else** (corrected the same day, see the next
  section): a NEW channel is always measured against its own plan's line.
  **What was running comes back up to the WIDER lines (75% / 85%)**; only
  past those is the note scaled down. So between 65% and 75% of the loop
  nothing new gets in, but a channel whose feed dropped for a moment does not
  lose its place. The note is the most seen in 3 minutes, never more than
  were actually live, so it cannot ratchet the limit up.
- A refused channel is `queued` as it always was ("waiting for a slot",
  asked again every 30 s); `live_slots_full` now carries `measured=<what ran
  out>`.
- **`app_loop_overloaded`** (an error, so it is emailed): the loop averaged
  over 85% for two minutes. At most every 30 minutes. This runs whether or
  not `LIVE_AUTO_BASE` is set.
- **Admin, Live now tile:** "room for about N more live (most M) · main
  thread X% · processors Y% · Z GB free", or "no room for more live: <what
  ran out>", plus "N live and waiting for room". `/admin/overview.streams`
  gained `queued` and `headroom`. With the base unset it reads as before.
- `capacity_limits` (startup log) gained `live_auto_base`.
  `scripts/stream_cost.py` says "THE SITE SETS ITS OWN LIVE LIMIT" instead of
  telling the owner to pin a number, and still says so if the BASE is higher
  than the sample supports (the base is the one part that is not measured).

**The listed ceiling now stops at 300 unless typed** (`_MAX_DERIVED_REGISTERED`
in `config/settings.py`). It derives as live x 4, and a hard maximum of 120
would have made it 480. Every listed Twitch channel that is not live asks
Helix `GET /streams?user_login=` every 30 s (2 a minute) and every live one
once a minute, against 800 points a minute for the whole app, shared with
clip creation: 480 listed is past the budget, and a 429 there is channels not
being noticed going live. Under 75 live x 4 nothing changes (44 gives 176, 60
gives 240). `MAX_REGISTERED_STREAMS` in `.env` still wins. **To list more than
300, the poll has to change first:** Helix takes 100 `user_login`s in one
request, so one shared poller for every waiting channel would cut this a
hundredfold and take work off the loop too. Not built: it is the
live-detection path and deserves its own change.

**What the owner was given:** one command that sets `LIVE_AUTO_BASE=44` and
`MAX_CONCURRENT_STREAMS=120` in prod's `.env`, deploys, and prints the
`capacity_limits` line; then `stream_cost.py --sample=20; loop_profile.py`
with channels live. 44 because it is the last number measured live there
(loop 64.8% BEFORE the loop fixes of the section above; those fixes are
still unmeasured on prod). 120 as a backstop only: by the last reading memory
and CPU ran out near 100 on the old box, and the gate reads both.

**The first deploy has no note to read**, so that one time the channels above
the base wait about a minute and then come in six per 45 s.

**To turn it off:** remove `LIVE_AUTO_BASE` from `.env`, set
`MAX_CONCURRENT_STREAMS` to the fixed number wanted, restart. Leaving 120
there WITHOUT the base would be a fixed limit of 120, which nothing has
measured.

**Verified:** `tests/test_headroom.py` (54: off changes nothing; each line;
pending and the step; the carry and a bad file; a dropped feed keeping its
place; Studio; the task measuring a busy loop and never raising; the admin
figures; the listed bound; the cost script). The whole app run locally with redis and `LIVE_AUTO_BASE=2`:
`headroom_started`, `/admin/overview` returning live readings, the admin
tile read in a browser at desktop and phone widths, no page errors.
**NOT verified: anything on production, and no real channel has been
admitted or refused by it.** The first evening it is on, look at
`journalctl -u highlightz | grep live_slots_full | tail` for the `measured=`
reasons and at the admin tile.

**Still open from before:** the droplet's new cores and memory have not been
read back; `finish-clip` / `clip-processor` holds, `profile-<channel>` writes
and the other blocking Stripe calls are untouched; "paying customers first"
for slots was offered and not asked for.

## Pro goes ahead too: one order, Studio, Pro, everybody else (2026-11-18)

**Owner:** "can we make pro get priority now too". Not asked which way, so
the default was taken and told to the owner: **Pro goes ahead of the accounts
that are not paying for it; Studio stays ahead of Pro.** Making Pro equal to
Studio would have quietly removed the thing Studio is sold on at $250
("front of the line" is on the landing, the paywall, the Terms).

**Flags (`src/billing/plans.py`).** `priority` is unchanged and still
Studio's alone, so every "Front of the line: Yes" on the site is still true
of exactly Studio. New `ahead`: true for Pro and Studio.
`uid_priority_level(uid)` turns the two into the number the code compares:
2 Studio (`LEVEL_FRONT`), 1 Pro (`LEVEL_AHEAD`), 0 the rest; never raises.
Starter (not sold) is 0 because the owner said Pro. **Admins, labelers and
trials resolve to a plan as before, so those that resolve to Pro now stand
where Pro stands** (they used to be at the back with everyone).

**The three places a line forms, none of which puts out work already
running:**
- **Live slots, fixed limit** (`api.acquire_live_slot`): Studio's reserve is
  as it was (up to 2, only for its channels listed and not live) and is held
  from Pro too. New: `_ahead_queued()` counts Pro channels whose status is
  `queued` (live on their platform and turned away). That many slots are
  held from level-0 accounts, never the last one. So when the box is full
  and a slot frees up, the waiting Pro channel gets it before any free
  account's channel. Deliberately NOT sized by Pro channels merely listed:
  nearly all of those are offline, and it would be a permanent reserve that
  keeps the box emptier for nobody.
- **Live slots, measured limit** (`headroom._LINES`): three sets of lines.
  Everybody 65% of the loop / 75% of the box; Pro 70% / 80%; Studio 75% /
  85%. So there is room for Pro when it is full for Free, and for Studio
  when it is full for Pro. 70% is the line `stream_cost.py` plans to. The
  loop-held-up check exempts Studio only.
- **Clip jobs** (`src/queue/job_queue.py`): a third Redis list,
  `superclipbot:clip_jobs:ahead`, drained after `:priority` and before the
  plain one (`_KEYS`); `queue_length` counts all three. This one matters
  under a backlog: the clip processor drops a job that waited past Twitch's
  capture window, so the back of the line is where clips are lost.
- **Renders** (`autopilot/render._PrioritySlot`): the heap rank is 0 Studio,
  1 Pro, 2 the rest (`_rank`). `True` still means the front in all three, so
  nothing that passed the old yes/no changes.
  `main.py`, `autopilot/runner.py` and `autopilot/auto_edit.py` now pass
  `uid_priority_level`; a test fails if one goes back to the yes/no, which
  would put Pro at the back of exactly these lines.

**A flaw in the measured limit, found doing this and fixed with it.** As
first pushed (3d57c09), the number the box was carrying let ANY channel in
without asking while fewer than that were live. So when a channel left for
good at 68% of the loop, whoever asked next took its place unmeasured: a
free account's channel could walk into the place a Pro one left, and new
channels were in effect measured against 75%, not 65%. It was bounded (never
more than had just been live) but it defeated the order. Now the carried
number applies only to a channel that held a slot in the last 3 minutes or
is listed in the restart file.

**What the site says:**
- Landing pricing, the Tutorial's table and llms-full.txt gained a row above
  "Front of the line": "Ahead of Free when busy" No / Yes / Yes (from the
  `ahead` flag, read across like the rest).
- Paywall: Pro's card lists "Ahead of Free accounts when the server is busy".
- `/me.plan_limits.ahead`. The stream card's hover note on a `queued`
  channel adds "Channels on Pro and Studio go first." for an account that is
  not ahead. (A hover note only: it does not show on a phone. The visible
  label is still "waiting for a slot".)
- **Not changed:** the Terms (they say Studio has priority at capacity,
  which is still true, and promise Free nothing about order), the FAQ,
  /compare, Settings' "Go Studio" row.

**Verified:** `tests/test_pro_priority.py` (28) and `tests/test_headroom.py`
(now 56); four older tests that pin the row next to "Front of the line" on
the landing were updated; full suite 4732 passed; JSX parsed. Landing
pricing and the paywall read in a browser at desktop and phone widths.
**Not verified on production**, and what share of live channels belongs to
free accounts there is not known, so how often this actually changes who
gets in has not been seen.

## Third reading: the server is a third used, the one loop is the wall at about 74 live (2026-11-18)

**Owner:** "I need to upgrade the server again desperately ... but there are
no servers available", then, with the reading: "Nothing is broken I am just
growing at a crazy rate."

**The reading** (prod at e991e16, `LIVE_AUTO_BASE=44`,
`MAX_CONCURRENT_STREAMS=120`, so the measured limit and Pro's place in the
line are both live): **8 cores (DO-Premium-AMD), 15.62 GB, datacenter NYC1**
(the hostname still says `s-1vcpu-2gb-nyc1`; a resize stays in its
datacenter). 56-57 live, 81 listed of 300.

| limit | room for | note |
|---|---|---|
| processors | ~245 live | Highlightz uses 137% of 800% |
| memory | ~114 live | ~148 MB a channel in its own processes; no swap |
| **the app's one loop** | **~74 live** | 52.4% of its one core at 56 live, ~0.9% a channel (was 1.4% before fac3107) |

So **a bigger server would not let one more channel in**, and the shortage of
servers does not matter until about 110 live, when memory runs out. The gate
stops new channels at 65% of the loop for everybody (about 70 live), 70% for
Pro, 75% for Studio.

Refusals in the 30 minutes before: 73 "channels that just went live are
still being measured", 8 "not been measured in the last few seconds", and
**none naming the loop, the processors or memory**: the limit had not been
reached; both reasons are what two deploys in that window produce (the first
had no note to read back).

**`loop_profile.py`, 20 s, 57 live: busy 57.2%, thread CPU 38.9%.**

| share | what | read as |
|---|---|---|
| 13.6% | `engine` | 47 steps/s, 2.9 ms each: one evaluation a second per channel. `_metrics.snapshot()` + signals + `on_score`. The biggest row; not looked into |
| 12.3% | `_SelectorSocketTransport._read_ready` | 253/s at 486 us: socket reads AND the protocol code they call (chat frames, requests) |
| 8.1% | `audiometer-reader` | 973 steps/s = **17 a second per channel, not the 5 the 0.2 s chunk implies**: `stdout.read(3200)` returns whatever the pipe has (~940 bytes) |
| 5.1% | `_accept_connection` | 21/s, average 2.5 ms, longest 490 ms: a few long stalls, not a slow function. nginx opens a connection per request (no upstream keepalive) |
| 3.2 + 2.8% | request handling | |
| 2.8% | `finish-clip` | 218 ms holds |
| 2.4% | `chat-*` | |
| ~2% | pipe transport callbacks | the audio pipes |

**18.3 points of the 57 were the loop WAITING inside a step, not computing**,
and the longest steps (490, 375, 234, 218 ms) are on unrelated rows. That
looks like something stalling the whole thread from time to time (a blocking
disk or network call somewhere, another thread holding the interpreter, or
memory tidying) and being billed to whichever step was running. The first
report could not say which.

**Changed in this commit (both safe on a healthy stream):**
1. **The profiler reads a CPU clock per step.** New `waiting` column (share
   minus computing), a "WAITING INSIDE A STEP" list (rows where it is at
   least 0.3 points and 15% of the row), "(computing for X of it)" on each
   long step, and "PYTHON TIDYING MEMORY": every garbage collection timed,
   by generation, and whether it ran on the loop's thread or another
   (`gc.callbacks`; removed again at the end of the window). Spread thinly
   over every row = held from outside; piled on a few = those rows block.
2. **`audio_meter._rms_db` no longer squares samples in a Python generator.**
   `_sum_squares` is exact integer arithmetic through numpy (already in
   `requirements.lock`; falls back to the old arithmetic without it), so the
   dB figure is **bit for bit what it was**: 20,007 chunks compared equal on
   both paths, including the exact -100.0 of a silent feed. 14.4 us to
   1.8 us a chunk here. **Expect only about 2 of the 8 points back**: most of
   that row is the task waking 17 times a second per channel, not the
   arithmetic.

**Not done, in the order I would take them, each after the next reading:**
- Whatever the `waiting` column points at (up to 18 points).
- **The audio reader as a pipe protocol** that keeps the newest chunk and
  works out its level only when the engine asks, once a second (about 8
  points). It changes how ffmpeg's output is consumed, on the path every
  live channel uses, so it needs a test against a real ffmpeg, and care that
  the level stays "the newest chunk" and never "the last second".
- **uvloop.** It is ALREADY INSTALLED (`uvloop==0.22.1` in
  `requirements.lock`, a dependency of uvicorn) and not used: `main.py`
  starts the stdlib loop. About 21 points of the table are loop machinery
  (socket reads, accepts, pipe callbacks). Behind an env switch, after
  checking the subprocess pipes under it. `loop_profile` hooks
  `asyncio.events.Handle._run`, which uvloop does not use, so the profiler
  would see nothing under it (stream_cost and the headroom meter still work).
- `engine` at 2.9 ms a step; `finish-clip` holds; nginx upstream keepalive.

**The real fix, told to the owner and waiting for their word: split the app
into worker processes** (the stream workers out of the web process, each
group with its own loop, talking through the Redis that is already there).
Then the one-loop wall is gone, this same box carries what its memory allows
(~114), and a bigger or a second server becomes a real lever. Everything a
worker calls on the dashboard directly today has to cross a process boundary:
`_streams`, `broadcast`, `notify_clip_ready`, `SHARED_BUFFERS`,
`acquire_live_slot` and the headroom readings. Several days, behind a switch.

**When hardware IS the answer (about 110 live): memory.** NYC1 is where the
droplet lives and where "no servers available" was seen. Ways round it, none
tried: another droplet type on the resize screen; a snapshot restored in
another datacenter (new IP, so the domain is repointed; some downtime);
another provider. A streamlink process per channel is ~53 MB of that 148 MB,
so there is a software lever on memory as well.

Tests: `tests/test_loop_profile.py` (+6), `tests/test_loop_relief.py` (+4).
Full suite 4742 passed. The new report was produced by the whole app running
locally. Not run on production.

## Fourth reading: a busy THREAD starves the loop; the ledger scans get a process (2026-11-18)

**The reading** (prod at b0b7988, 59 live, 84 listed, same 8 cores / 16 GB):
`stream_cost.py` put the loop at **44.0%, ~0.7% a channel, about 93 live by
the loop** (memory ~113, processors ~241). `loop_profile.py`, a different 20
seconds: busy 56.9%, thread CPU 43.8%, **13.1 points waiting**.

- **The audio change gave back more than promised:** `audiometer-reader`
  8.1% to 2.9% (83 us to 40 us a step).
- **The new columns answered the question.** Waiting sat on exactly three
  rows: `_SelectorSocketTransport._read_ready` 8.0 of 12.9, `_accept_connection`
  7.7 of 8.9, `engine` 2.9 of 9.7. The longest step was an `accept` of
  **1.2 s that computed for 75 ms**. In the same window other threads ran 588
  quick, 55 medium and 1 FULL (255 ms) garbage collections, which is about
  400,000 containers being allocated off the loop.

**What it is: the convoy on Python's one interpreter lock.** Only one thread
runs Python at a time. A step that makes a system call (read a socket,
accept a connection, write a log line) hands the interpreter over, and while
another thread is busy in Python it takes up to 5 ms to get it back, every
time. The 1.2 s `accept` was about 240 connections accepted one per 5 ms.
The busy thread was **the two lifetime-ledger scans** (`all_rows`,
`totals_by_user`) that fac3107 moved "off the loop" onto a worker thread
this morning: about four seconds of pure Python between them at 400,000
rows, once a minute for as long as an admin page is open. **That fix moved
the work and not the cost, and the first report could not show it.**

Reproduced here on a 400,000-row ledger, a loop doing socket round trips
while the scans run:

| scans run on | socket round trips a second | longest gap |
|---|---|---|
| a thread (as deployed) | 69,443 idle, **182 during** | 428 ms |
| their own process (now) | 63,574 idle, 64,640 during | 5.7 ms |

**THE RULE THIS LEAVES: `asyncio.to_thread` does not take CPU work off the
loop.** It takes WAITING off it (a network call, a disk). Work that computes
in Python for more than a few milliseconds needs to be done less, or in
another process. Check the others against this: `clip_recorder`'s
`total_bytes` walk (every 15 s), caption transcription, any sync endpoint.

**Changed in this commit:**
1. **`src/stats/ledger_scan.py`** (new): `python -m src.stats.ledger_scan
   <file>` runs the same two functions and prints one JSON answer after a
   marker; `os.nice(10)`; imports the ledger module and nothing of the app.
   `stream_stats._shared` uses it when the ledger is at least 2 MB
   (`_CHILD_MIN_BYTES`), **one run answering both readings** (one lock now,
   not one per reading). Smaller ledgers, and every failure (cannot start,
   non-zero exit, no or bad answer, over 120 s: killed), fall back to the
   thread exactly as before and log `ledger_scan_child_failed`. The answer is
   the old one through a JSON round trip (tested equal, order included).
   Cost: a ~4 s process on an idle core and a few hundred MB for those
   seconds, once a minute while an admin page is open. The admin page's own
   request still waits those seconds when the minute is up, as it did.
2. **One sentiment analyzer for the process** (`stream_worker._sentiment`).
   The profile loop built a new `SentimentIntensityAnalyzer` (reads and
   parses its word list from disk) for every channel on every pass: that was
   the whole of `task: profile`, 18 ms a step, **3.6% of the loop**. It
   keeps nothing between calls; tested to score identically to a fresh one.
3. The report's hint under "WAITING INSIDE A STEP" now says what this
   pattern means.

**Expected on the next reading, not yet seen:** the waiting column near
zero, no 1 s steps, `profile` gone from the top, busy about 40% at 59 live
(~0.7% a channel), so the loop's wall near 90-95 live and memory (~113) next.

**Still open, unchanged:** the audio reader as a pipe protocol (~3 points
now); `engine` 9.7% at 2 ms a step; socket machinery / uvloop; `cut-*` 2.8%
at 12 ms a step; `finish-clip` 186 ms holds; the worker-process split, which
is still the real fix and still waits for the owner's word.

Tests: `tests/test_loop_relief.py` (+12: the process gives the same answer,
does not parse in the app's process, one run for both readings and everyone
waiting, a small ledger stays on the thread, four ways of failing all end in
the thread, the script's output; the shared analyzer). Full suite 4754
passed. The whole app run locally on the 400,000-row ledger:
`/admin/overview` 200 in 3.9 s from the process, `/admin/users` 3 ms from the
same run, and 80 other requests meanwhile never slower than 18 ms. Not run on
production.

## Free watches while you are away until the queue is full, then pauses (2026-11-18)

**Owner:** "Free tier users need to have their lives turned off after they
hit their clip cap and dont have the tab open ... the free tier will clip
till capacity when off the tab and then the stream will not be monitored
after that. Also notify them that this is the case only because they are
free and they should upgrade if they want more but say it a better way."

**Why it is right for capacity too.** A channel whose owner's review queue is
full cannot clip: every moment it scores is recorded as a miss. With nobody
at the dashboard that is a live slot, two to four processes and a share of
the one loop spent on clips that cannot be made, on the plan that pays
nothing.

**The rule (`api._pause_if_queue_full_and_away`, asked by `idle_stream_reaper`
every 5 minutes, before the 8-hour check).** All of:
- the plan pauses at all: `plans.pauses_when_idle` (Free and locked; never a
  paid plan, a trial, or staff). The same accounts the 8-hour pause covers;
- nobody is there: no dashboard socket AND no authenticated request for
  `_QUEUE_PAUSE_GRACE` (300 s), `_away_seconds(uid)`. `_ws_last_seen` is
  stamped when a socket opens and when it closes;
- the queue is full by the count that refuses a clip: `pending_room(uid)`,
  `used >= cap`, `cap > 0`. Highlight clips have their own allowance and do
  not count.

Then `_pause_user_streams(uid, hold="queue_full")`: every channel of the
account that is not already paused, live or waiting, exactly as the idle
pause does (record kept, slot released, worker stopped), with
`hold: "queue_full"` on the record. **With the tab open nothing changes, full
or not. Not full, it keeps clipping with the tab closed.** The 8-hour pause
is untouched.

**A deploy is not everybody leaving.** It closes every socket at once, so
"away" is never counted from before `_PROCESS_STARTED_AT`: for 5 minutes
after a restart nobody can be paused by this, by which time open tabs have
long reconnected. Tested.

**Coming back** is the existing path: any authenticated request by an
account in `_paused_users` starts `_resume_user_streams`, which now also
takes `hold` off (a billing hold is still skipped). If they close the tab
again with the queue still full, it pauses again after the grace. It does
NOT restart by itself when pending clips age out while they are away:
"after that" is until they return.
**SUPERSEDED THE SAME DAY, see the next section:** a channel paused for a full
queue now restarts only when the queue has ROOM. Back with a full queue, it
stays paused until a clip is accepted or rejected; and "with the tab open
nothing changes" stopped being true (15 minutes at capacity pauses it).

**What they are told (`_queue_pause_words`, one place for all three):**
- **Bell note** (`user_store.add_notices`), at most one per 24 h
  (`_QUEUE_PAUSE_NOTICE_GAP`): "Your review queue filled up, so we paused
  <channel>". The body says what happened, that nothing already caught was
  touched, that it restarts by itself, "That is how the Free plan works: it
  keeps watching while you are away until your queue is full", and then what
  the next plan does as a fact with its price ("Pro keeps watching around
  the clock, with or without the tab open, and holds 200 clips. It is $25 a
  month if you ever want that; you can change plans from Settings."). No
  exclamation marks, no "upgrade now": the owner asked for a better way of
  saying it, and a test holds the tone.
- **A toast on the first tab they open afterwards**
  (`_queue_pause_welcome`, sent by the `/ws` handler right after the socket
  is registered, once): "Welcome back. Your review queue filled up while you
  were away, so <channel> was paused. It is starting again now. Pro keeps
  watching around the clock and holds 200 clips." In memory only; after a
  restart the bell note is what is left.
- **Before it happens:** the queue-full notice on Clip Review (the one that
  already shows "N highlights were not clipped") adds, for accounts with
  `me.plan_limits.pauses_when_idle`: "While your queue is full, Highlightz
  keeps watching only with this tab open; close it and your channel pauses
  until you are back. Pro keeps watching either way."
- The card and detail head read "paused · review queue full" with a hover
  note, for the moments a tab sees it.

**Realtime:** new event `queue_pause` (`{message}`), handled in
`ws.onmessage` with a toast; the pause itself still goes out as
`stream_updated` per channel, plus `inbox_changed` for the bell. `/me` gained
`plan_limits.pauses_when_idle` (already in `refetchAll`).

**The site says what the code does:** the FAQ ("Do I have to leave anything
running?" and "What happens when my review queue fills up?") and llms.txt.
The Terms promise Free nothing about this and were not changed.

**On the first deploy:** about five minutes after the restart, every Free
account that is away with a full queue is paused at once and gets the note.
How many is not known from here. `journalctl -u highlightz --since "-15min" |
grep -c streams_paused_queue_full` counts them; the admin tile's "paused"
and "live" figures move with it.

**Verified:** `tests/test_free_queue_pause.py` (28: who is and is not paused,
the grace, a restart, coming back, a billing hold left alone, the 8-hour rule
still working and not announcing twice, the first tab told once over a real
socket, the wording, once a day, a note that cannot be saved not stopping the
pause, the events, the copy). Two older tests updated for the wording and
the label. Full suite 4782 passed; JSX parsed. **In a real browser** (the
real rule, grace shortened to 4 s): a Free account with 20 pending clips was
paused with no tab, opened the dashboard and got the toast, the channel went
to `starting`, the bell showed one note (still one after leaving and
returning again), the Clip Review notice carried the new sentence at desktop
and phone widths without sideways scroll, and closing the tab paused it
again. Not run on production.

## Free: 15 minutes at capacity pauses it with the tab open too, and it waits for ROOM (2026-11-18)

**Owner** (later the same day): "make it so that even free users with tabs
open get the streams offline 15 min after their at capacity and have not
accepted or rejected anything. Also I had some users that had multiple tabs
of highlightz open before make sure there are no loop holes with getting more
clips on the free tier with that".

**The rule.** A Free account (`plans.pauses_when_idle`) whose review queue is
full is paused, hold `queue_full`, when EITHER
- it is away: no tab and no request for 5 minutes (the section above), OR
- **it has sat full for 15 minutes with nothing accepted or rejected**
  (`_QUEUE_FULL_UNREVIEWED`, 900 s), whatever tabs are open.

**The clock is the account's, never a tab's** (`_queue_full_reason`). It runs
from the latest of:
- when the queue filled: the newest clip waiting in it (`created_at`; a queue
  only gets fuller when a clip lands). Read from the clips, so it survives a
  restart;
- the last clip the account accepted, rejected, deleted, cleared, culled or
  took back (`_last_review_at`, stamped by `_reviewed(uid)` in those six
  endpoints and nowhere else);
- when the process started. `_last_review_at` is memory, a deploy forgets
  it, and somebody in the middle of their queue must not be paused for that.
  It costs an account that is NOT reviewing at most 15 more minutes after a
  deploy.
Opening a tab, a second, an eighth, a reconnect, a refresh: none of those is
on that list.

**IT STAYS PAUSED UNTIL THERE IS ROOM. This is the loophole that mattered.**
Every pause used to end on the account's next request (AuthMiddleware: "they
are back"). With a tab open there is always a next request, from that tab or
any other, so a pause ended that way would last seconds and come back every
15 minutes: watched for ever. Now:
- `_resume_user_streams` leaves a `queue_full` record paused while the queue
  is still full (`_queue_still_full`), keeps the account in `_paused_users`
  so it is asked again, and restarts everything else as before;
- the request path asks `_may_resume_now(uid)` first: for an account in
  `_queue_held` it counts the room at most once every 3 s (a page load is
  twenty requests and the count reads every clip) and says no while full;
- `_reviewed(uid)` asks again the moment a clip has been decided (the
  request's own pass through the middleware ran BEFORE the decision), so
  accepting or rejecting one restarts the channel at once, in every tab
  (`stream_updated`);
- `_queue_held` is rebuilt from the saved records like `_paused_users`, so a
  restart cannot turn the hold into one a request ends;
- an account that has moved to a paying plan is never kept paused by it, and
  removing the held channel does not leave the account stuck.
**This changes the away rule too, on purpose:** back with room, it restarts;
back with the queue still full, it stays paused and the first tab is told
"Accept or reject a clip and it starts again" (`back_full`; the `/ws` handler
picks between the two welcomes by whether the account is still held). It
used to restart on the visit and pause again when the tab closed, and a
restarted channel with a full queue can do nothing.

**Asked every minute** (`queue_full_watch`, started in `main.py` beside the
idle reaper, which still asks the same question on its own five-minute pass),
so fifteen means fifteen and not "the next five-minute pass after it".
**Cheap on purpose, it is on the one loop:** one pass over the clips
(`_queue_snapshot`: count and newest per account), one over the stream
records, and the account is only looked up if it is watching something and
its queue is at least as full as the smallest queue a pausing plan has. The
reaper's old per-account `pending_room` call (every clip, once per away Free
account, every five minutes) is gone the same way.

**What they are told** (`_queue_pause_words(..., reason)`): the toast, in the
tab that is open: "Your review queue has been full for 15 minutes, so
<channel> was paused. Accept or reject a clip and it starts again." The bell
note (still at most one a day) says which of the two it was, that nothing
caught was touched, the way back, and then Pro as a fact with its price.
On screen: the card's hover note, the Clip Review notice ("If it stays full
for 15 minutes with nothing accepted or rejected, or you close Highlightz,
your channel pauses until you make room"), and the Clip Review toolbar, which
counted every listed channel as "live" and now says "1 paused · queue full".
The FAQ (two answers) and llms.txt say the same.

**THE MULTI-TAB AUDIT (what the owner asked to be made sure of).** Read in
the code, each one:
- **Every allowance is the account's and is enforced on the server**, so a
  second tab is a second window on the same numbers: the queue (the clip
  processor checks `pending_room` plus clips still in flight BEFORE it makes
  a clip, and `notify_clip_ready` checks again when it lands); Highlights
  (`suggestion_room`); the weekly library (checked inside the lock in
  `approve_clip`, written there for exactly "two tabs approving at once");
  channels (`add_stream` checks and inserts inside the lock); "Clip now" (six
  a minute per account, and held to the same queue check); sockets (eight per
  account).
- **A tab that is only open asks for nothing:** the page has no timer that
  calls the server (only the socket's keep-alive, which is deliberately not
  activity), so a paused account's idle tabs do not knock on the door.
- **The one real way round** was the one above: any request restarted a
  paused channel. Closed.
- **Left alone, and why:** (1) Undo puts rejected clips back without asking
  the cap, so a queue can sit over 20 for a while: bounded by the 10 minutes
  an undo lives, takes no new clip while over, and refusing an undo would
  destroy work on a slip. (2) The weekly library count is of what is STORED,
  so deleting a kept clip returns its slot: a recorded decision
  (`library_room`'s docstring), not a tab matter. (3) Several ACCOUNTS on one
  channel each have their own allowance: not what was asked, and a different
  problem.

**On the first deploy:** accounts already paused for a full queue stop
restarting on a visit until they decide a clip. About 15 minutes after the
restart, every Free account at capacity with a tab open and nothing decided
is paused and told. How many is not known from here;
`journalctl -u highlightz --since "-30min" | grep -c queue_full_pause` counts
them (the line carries `reason`: `away` or `unreviewed`).

**Blast radius.** Free accounts with a full queue only: a paid plan, a trial
and staff return before anything is counted, and a queue that is not full is
never touched, so no healthy channel that could have clipped is stopped (a
full queue refuses every clip already). The 8-hour pause and the billing hold
are untouched. No new event name (`queue_pause` and `stream_updated` exist).
**Verified:** `tests/test_free_queue_pause.py` is now 55 (26 new: fifteen
means fifteen; a decision or a new clip restarts the clock; eight tabs buy
nothing; forty requests do not restart it and count the room once; deciding
a clip restarts it and tells the tab; undo does not; every deciding endpoint
stamps and nothing else does; a paying plan is never held; a restart; one
pass, one lookup). Full suite 5082; JSX parsed. **In a real browser, three
tabs of one Free account, the real rule and constants, asked every 2 s
instead of 60:** paused with two tabs open as the queue turned 15 minutes
full, both tabs told with no reload; three reloads and a third tab later it
was still paused; the card, the bell and the Clip Review notice said why;
one Reject in tab A and the other two tabs showed it starting again 0.2 s
later; no page errors, no sideways scroll at 1440 or 390. Not run on
production.

## Admin: who joined in the last hour (2026-11-18)

**Owner:** "give me a count for how many users I got in the last hour in the
admin page". A fifth row, first in the Users tile's **Joined** group: "Last
hour", above Today / Yesterday / This week / Last week. Like the others it is
a button that opens the list of who (name, plan, when, found us via, last
active, channels).

- It is one more window in `_joined_windows` (`hour`: the 60 minutes up to
  now, `_JOINED_HOUR_S`), so the count (`users.new_hour` in
  `/admin/overview`) and the list (`/admin/new-users?window=hour`) come from
  one definition and cannot disagree. Unlike the four calendar windows it
  needs no time zone. Staff are not counted, as everywhere in that tile.
- **It moves by itself:** the tile and any open list are re-read every 30
  seconds by the admin page's own timer (`loadOverview`, which ends with
  `loadNewList`), which is how every figure on that page stays current. No
  new event and nothing in the user dashboard.
- Not to be confused with **Active users, last hour** lower on the same page:
  that is people who USED the site in the hour; this is accounts CREATED in
  it.

Blast radius: one more key in a dict, one more number in the overview
payload, one more row in the admin page's script. Tests: four in
`tests/test_admin_panel.py` (the count, with staff and a 61-minute-old
account left out, whatever the zone; the list is the same people newest
first and admin-only; the window is 3,600 seconds to the second; the row is
first and opens its list).
**Seen in a browser** against the real app (1280 and 390 px): "Last hour 2"
above "Today 3", its list of the two (one marked paying), no page errors, no
sideways scroll. **And seen moving:** with the page left open, an account
added to the store turned the row to 3 and joined the open list 30 seconds
later with no reload.

## Admin: who STARTED PAYING, by the same five windows (2026-11-18)

**Owner** (with a screenshot of the Users tile): "Give me a paying section
that shows the different paying users from the different time increments". A
third group in the Users tile, **Started paying**, under Plans and Joined:
Last hour / Today / Yesterday / This week / Last week. Each row is a button
that lists who (name, plan, when they started paying, the day they joined,
found us via, last active, channels) with what those accounts are charged a
month in the heading.

- **Nothing recorded when an account started paying**, only its status now.
  The account record gains `paying_since`
  (`users._note_paying`, called by both subscription writers BEFORE the status
  is written): the moment a subscription becomes `active` from a state that
  was not already a paid one (never subscribed, cancelled, expired, a first
  payment confirming, a trial reaching its first charge).
  - A card that was failing and went through (`past_due` to `active`) is the
    SAME customer: the date is kept. Stopping keeps the date too (it is only
    read for accounts paying now); coming back writes a new one.
  - A comped plan (`grant_plan`) does not go through those writers and never
    gets a date; it is not counted as paying anywhere on the page either.
- **Subscribers from before this existed** have no date. The hourly Stripe
  check (`reconcile_one_user`) fills it from Stripe's own record
  (`stripe_billing.paying_since_of`: the subscription's start, or the end of
  its trial if it had one), only for an `active` account, and only when the
  date is empty (`users.set_paying_since`): a date written when it happened is
  never replaced. First run is about two minutes after a restart. Until then
  the tile says how many of the paying have no start date yet instead of
  leaving them out silently (`users.paying_undated`); the line goes away by
  itself.
- **Who is counted:** accounts paying NOW by the Paying tile's own rule
  (`_counts_as_paying`), by `paying_since`, in the windows Joined uses
  (`_joined_windows`), so no row can exceed the Paying figure and the count
  (`users.paying_new` in `/admin/overview`) and the list
  (`/admin/new-users?kind=paying`) cannot disagree. Somebody who started
  paying this week and has already cancelled is not in it: it answers "who of
  my paying accounts are new", not "how many sign-ups to paid were there".
- The page tells the two groups apart by `data-kind` on the row and
  `NEW_KIND` beside `NEW_WIN`: "Today" under Joined and "Today" under Started
  paying open different lists and light up separately.
- **It moves by itself**, like the rest of that tile: re-read every 30
  seconds. No new event, nothing in the user dashboard.

Blast radius: one more field on the account record, written only where a
subscription status is already being written; one more key in what the Stripe
check returns; two more numbers in the overview payload; an optional `kind`
on an admin-only list. Nothing a user sees. Tests: eight in
`tests/test_admin_panel.py` (when the date is and is not written; leaving and
coming back; Stripe's date only fills an empty one; how Stripe's record is
read; the hourly check fills an old subscriber and not a trial; the counts;
the list; the tile).
**Seen in a browser** against the real app (1280 and 390 px, New York time):
the third group under the other two with no sideways scroll, each of the five
rows opening its own list, the same row again closing it, "This week" under
Joined and under Started paying opening different lists, no page errors.
**And seen moving:** with the "Last hour" list open, an account that became
paying in the store turned the row from 2 to 3 and joined the open list 30
seconds later with no reload.
**Not seen:** the fill-in from Stripe against real Stripe (it is tested with
Stripe's answer stubbed). If the line about missing start dates is still
there an hour after a deploy, that is the thing to look at.

**OPEN, NOT DIAGNOSED (owner, the same day, after deploying it):** "it says 0
for all the paying stuff but thats not true". The owner then moved on to the
split before anything was run on production, so which of these it is is NOT
known; do not fix on a guess (CLAUDE.md, audits):
1. Looked at within two minutes of the restart, before the first Stripe
   check. The tile's note would say how many of the paying have no start date
   yet. Fixes itself.
2. The Stripe check ran and did not fill the dates: an error in the hourly
   check stops the whole pass (`subscription_reconcile_failed` in the
   journal), or Stripe's record gave no usable date. The note would still be
   there an hour on.
3. The dates ARE filled and are all older than last week, and the owner
   means something else by "paying" (somebody who subscribed this week and is
   not `active` with a Stripe customer, or is marked as a gift, is not in
   these rows by design).
What tells them apart, read-only on the server: the note under the tile; how
many paying accounts have `paying_since` in the accounts file and how old the
dates are; and the journal's `subscription_reconcile_done` /
`subscription_reconcile_failed` / `stripe_authoritative_lookup_failed` since
the restart. Read here, the code path is right: the check reaches the fill-in
line for an `active` account with or without drift (tested), and
`paying_since_of` reads a Stripe object by attribute as the rest of that
function does.

## Free pauses after 2 hours without using the site, not 8 (2026-11-19)

**Owner:** "do 2 hours for free", after `reaper_check.py` on production
showed every Free account where the rules put it, with a handful still
watched because their queue had room and nobody had been there for hours.

- `api._IDLE_STREAM_TIMEOUT = 7200` (`IDLE_PAUSE_HOURS = 2`). Still only plans
  that pause (`plans.pauses_when_idle`: Free and locked); a paid plan, a trial
  and staff return before the idle check, as before.
- **"Using" is unchanged:** an authenticated request, or a tab connecting. The
  tab's keepalive is NOT activity (deliberate: an abandoned open tab must go
  idle). At 8 hours nobody noticed; at 2 a Free user with the tab open and
  untouched may be right there when it pauses. So:
  - the channel card shows **Resume watching** for a channel paused this way
    (no `hold`), on its own line under the name (in the top row it squeezed
    the name), calling the new **`POST /streams/resume`**, which runs
    `_resume_user_streams` (every hold still applies: billing and a full
    queue stay paused) and reaches the tab as `stream_updated`;
  - the card and the detail head read "paused · 2 hours away"; the toast
    "Paused after 2 hours without you using Highlightz. Press Resume watching
    to start again. Paid plans keep watching while you are away.";
  - on phones a toast that wraps is now a rounded box (`--r-lg`), not a pill
    radius that drew a circle.
- Said everywhere it is said: the landing sentence (which also said monitoring
  stopped after 8 hours for everybody, wrong since paid plans stopped
  pausing), the FAQ, llms.txt, both admin drawers ("paused · away 2 hours"),
  `plans.py`, and `reaper_check.py` (its number and words now come from one
  constant; a test holds it equal to the site's).
- **On the first deploy:** `_user_last_active` is saved to disk, so about five
  minutes after the restart every Free account that has not made a request in
  2 hours is paused at once (`streams_paused_idle`). Tabs that reconnect after
  the restart stamp activity on connect, so anyone with a tab open is given a
  fresh 2 hours from the restart.

Blast radius: Free and locked accounts only, the idle rule's number; the
queue-full rules and the billing hold are untouched. Tests:
`tests/test_idle_two_hours.py` (14), five older tests updated to the new
words. **In a browser** against the running app, at 1440 and 390 px: the real
idle pause fired while the tab was open, the toast and "paused · 2 hours away"
arrived with no reload and no request from the page, Resume watching turned
the card to "starting" within 100 ms, no page errors, no sideways scroll.
Not run on production.

## Free gets 5 hours of live watching a week; more is $1 an hour (2026-11-19)

**Owner:** "lets get started with the free tiers only getting 5 hours a week
and they can pay for more and lets have it be 1$ an hour. Also make sure we
can track this in the admin page and see who buys it etc." (after asking for
the pros and cons of exactly this). Decided with the owner; do not relitigate.

**The rules** (`src/billing/watch_hours.py`, one module):
- **What is counted:** time a channel holds a LIVE SLOT (`acquire_live_slot`
  starts the clock in `api._watch_mark`, `release_live_slot` stops it,
  `watch_hours_task` folds it in every 60 s, never more than 120 s at once so a
  stalled loop is not hours of somebody's watching). Offline, paused, queued
  or listed costs nothing and counts nothing. Two channels live count twice.
- **The week:** Monday 00:00 UTC. Free hours first, then bought hours.
  **Bought hours do not expire** and carry across weeks.
- **Who:** plans with `meters_watching` (Free only). Pro, Studio, trials and
  staff are never counted. `FREE_WATCH_HOURS_WEEK` in `.env` (default 5);
  **0 switches all of it off** and every public page goes back to "no time
  limit" by itself (the pages read `watch_hours.public_words`).
- **The price:** `PRICE_CENTS = 100`, sold in `PACKS = (5, 10, 25)`. Not one
  hour at a time: a $1 charge loses about a third to the card fee, and $1
  checkouts are what card testers use. Every pack is still $1 an hour.
- **Out of hours:** `acquire_live_slot` refuses a slot, and within the minute
  `watch_hours_once` pauses the account's channels with **hold `"hours"`**,
  broadcasts `watch_hours` (with a toast) and leaves one bell note a week.
  A visit does NOT restart it (`_may_resume_now`, `_resume_user_streams`);
  hours do: buying, the week turning over, or a paid plan. That restart is
  live (`stream_updated` + `watch_hours`), within the minute.

**Buying:** `POST /billing/hours/checkout` (Free only, a real pack, the
server's price) → Stripe Checkout, `mode: payment`, metadata `kind:
"watch_hours"`. Credited by the webhook (`checkout.session.completed`, the
event campaigns already use) AND by the return route `GET /billing/hours/paid`
(asks Stripe directly, only for the signed-in account's own session), exactly
once per session id (the ledger `watch_hour_purchases.jsonl` is the check).
A session whose amount is not hours × $1 credits nothing and logs
`watch_hours_amount_mismatch`. **Unverified on production:** whether the
Stripe webhook endpoint is subscribed to `checkout.session.completed`. If it
is not, the return route still credits anyone who comes back from Stripe;
somebody who closes the tab on Stripe's page is credited only by the webhook.

**The owner's Stripe product (2026-11-20).** The owner added "1 Hour of
Highlightz" ($1.00, one-off, USD, with the logo) in Stripe. When
`STRIPE_PRICE_ID_HOURS` is set the checkout sells that price × hours, so the
page shows their name, description and image; `stripe_billing._hours_price`
re-checks it with Stripe at most once an hour and uses it only if it is still
an active one-off USD $1.00 price, otherwise it sends its own $1 line (a wrong
price would take money that `_hours_paid` then refuses to credit). The id is
written by `scripts/setup_hours_price.py` (finds the account's $1.00 one-off
prices itself; several → one finished command each, printing only the end of
each id; refusals say NOTHING WAS CHANGED), never typed off a screenshot.
Unset, everything works as before. Do not switch on automatic tax for these
checkouts without changing `_hours_paid`'s amount check, which expects
exactly hours × $1.

**What people see:** a meter at the top of Monitored streams (free left,
bought left, when it resets in their clock, Buy hours); a Buy hours dialog
(5/10/25, with the Pro line under it); a paused card reads "paused · out of
watching hours" with **Buy hours to keep watching**; the return from Stripe
toasts. `/me` carries `watch_hours`; the socket event `watch_hours` keeps the
meter moving for anyone live and lands every change (pause, purchase,
restart) with no reload.

**Admin:** a **Hours** tab (`GET /admin/hours`): totals this week / 7 days /
all time, every purchase newest first with who, how many, what was paid,
their running total and whether the webhook or the return confirmed it, and
every Free account's week (used, left, bought, paused for it). The MRR card
adds "+ $X in watching hours this week (N buyers)": one-off payments, shown
beside MRR, never in it. The user drawer has a Watching row; paused channels
read "paused · out of watching hours". `scripts/reaper_check.py` counts the
new pause separately and knows its log lines.

**Public copy, said everywhere:** landing (strap line, watch section, plan
table row "Live watching", pricing lead, FAQ, meta and share cards), the
sign-in note, the upgrade page (Pro: "Unlimited live watching"), /compare (it
said nothing is metered; now "on Pro and Studio, nothing", with Free's hours
in the same row), the tutorial, llms.txt and llms-full.txt, the Terms (a
generated paragraph: what is counted, the week, packs, one-off, no expiry,
refund terms apply) and the Privacy Policy (the weekly count, the balance and
the purchase record; deleting an account deletes the balance, the purchase
lines stay as the payment record).

**GRANDFATHERED (owner, 2026-11-20, before the first deploy):** "dont change
any of the free acounts active rn grand father them in and the new ones are
changed". Every account that EXISTS when the meter first switches on keeps
unlimited watching, on any plan, for good; only accounts created after it are
metered. `watch_hours.started_at()` writes the moment once
(`watch_hours_start.json`, the first time it is asked for with the meter on:
in practice the web process starting on the deploy) and never moves it;
`grandfathered()` compares `created_at` (every sign-up path sets it; a record
without one counts as old). If the file cannot be written, nobody is metered.
To end grandfathering later is a deliberate change to `grandfathered()`, not
a matter of deleting the file (that would only move the date forward). The
Terms and the FAQ name the date ("free accounts created before ... keep
unlimited watching"); the admin Hours tab shows the date and how many Free
accounts are on the limit against grandfathered; the drawer says
"grandfathered". A grandfathered account cannot buy hours (400, "This account
watches without a limit").

**Landing page (2026-11-20, owner: "make sure everything is updated on the
landing page as well"):** the FAQ has its own question, "How long does Free
watch for?" (the hours, Monday reset, $1 packs, Pro and Studio unlimited, and
the grandfather date), which the FAQ schema picks up; "Do I have to leave
anything running?" names the weekly hours as the third thing that pauses
Free; the billing answer keeps one short line. The announcement the owner
posts about it was written in chat (existing accounts: nothing changes; new
ones: 5 hours a week); post it AFTER the deploy, since it says "from today".

**Top-bar counter (2026-11-20, owner: "make sure new users will have a
counter on the top as well showing how much time they have to use left"):**
`HoursPill` in the dashboard header on every screen, only when
`me.watch_hours` is set (metered accounts; paid, trial, staff and
grandfathered see nothing). "1h 30m left" / "Out of hours" on a wide screen,
"1h 30m" / "0m" on a phone (the page title is what gives way, as before);
amber when out; a press opens Buy hours. Moves with the `watch_hours` event
and /me in refetchAll. Browser-checked at 1440, 390 and 320 px: no sideways
scroll, header height unchanged, live change on running out and on a
webhook purchase with no reload.

**On the first deploy:** existing accounts see no change at all. New Free
accounts get 5 hours from sign-up; the first `streams_paused_hours` lines come
once one of them has watched 5 live hours in a week.

Blast radius: Free accounts' live slots and the copy above. Paid plans never
reach the meter (`metered()` is False before anything is counted). Tests:
`tests/test_watch_hours.py` (39) and seven older copy tests moved to the
helper's wording. **In a browser** against the running app at 1440 and 390
px: meter, dialog, buying through the return route, running out with the tab
open (card, button, toast arrived with no reload), the webhook paying and the
card going to "starting" live, the admin Hours tab and MRR line; no page
errors, no sideways scroll. Not run on production.

## TikTok: approved app, unaudited posting (2026-11-19)

**Owner:** "I am still seeing some posts failing". `scripts/posting_check.py`
on production, then a read of every TikTok attempt on record:

- **TikTok:** no public post has ever gone out. Every post since 2026-10-05 asked
  for the visibility the person chose (`TIKTOK_AUDITED=true`) and every one was
  refused with "Please review our integration guidelines", the same refusal as
  2026-09-18 (an unaudited app asking for more than private). The posts that did
  go out, before Oct 5, were private and from staff.
- **Why:** TikTok has two checks. The 2026-10-05 email ("Your app is approved! You
  can now integrate your app with TikTok API and SDK") was the APP REVIEW: real
  accounts can connect. The **Direct Post audit** is separate and has not been
  applied for: the developer portal (developers.tiktok.com → Manage apps → the
  app → Content Posting API) shows Direct Post on with "Posted content will be
  subject to restrictions ... To lift these restrictions, apply for an audit" and
  an **Apply** link (owner's screenshot, 2026-11-19).
- **What to do:** apply for the audit (answers and demo script:
  `docs/tiktok-submission.md`, updated for it). Until it passes,
  `TIKTOK_AUDITED=false`, so posts go out private ("only you") instead of
  failing; the post screen and the FAQ already say so in that state, and the
  demo video needs it (a refused post shows nothing). A validated command that
  flips it was handed over in chat; whether it was run is not recorded here.
  Set it back to `true` only on the audit's own approval email.
- **The other failures in the same reading were not bugs:** YouTube's project
  quota (10,000 units a day, 1,600 an upload: about six uploads a day for every
  account together; the owner asks Google for more on the YouTube Data API v3
  Quotas page), and one channel's own YouTube daily limit. Both retry every 15
  minutes for 24 hours (`poster.RETRY_AFTER_S`, `schedule.GRACE_S`); the
  poster's many `post_failed` log lines are those retries, not separate posts.

No code changed. Not verified: whether TikTok accepts a private post for an
ordinary (non-staff) account from the unaudited app; the first one after the
switch says.

## The admin page says which channels are paused (2026-11-19)

**Owner:** "it still doesn't look like the reaper is removing the channels"
(after `reaper_check.py` had read clean on production).

**The reaper pauses, it never removes, on purpose.** A paused channel stays
on its owner's list, runs nothing, holds no slot, and comes back with them
(`_pause_user_streams`, whose docstring records what deleting cost before:
people came back to an empty list). That is unchanged. Removing channels is
the admin's **Clean up** tab, by hand. If the owner wants paused Free
channels taken off the list automatically after some time, that is a new rule
to decide with them, not a fix.

**What made it look broken, fixed:** the admin page counted paused channels
as if they were watched. The users table's Streams column was the total
(`stream_count`), and the account drawer listed every channel under
"Monitored streams". Now:
- `/admin/users` rows carry `streams_paused`; the Streams cell
  (`streamsCell`) shows the channels being watched with "N paused" beneath;
- the drawer says "Channels (N) · X watched, Y paused", lists watched first,
  and each paused one says why (`pausedWhy`: review queue full / card
  failing / away 8 hours), with a line saying what paused means; Stop and
  Stop all are still there;
- the feedback page's copy of the drawer says the same in its own words (it
  has none of the main page's helpers; a first draft reused a name that page
  already declared and would have blanked it, so every admin page's script is
  now parsed by a test);
- the Live now tile already left paused channels out ("N paused").

Blast radius: admin display only, plus one count in `/admin/users`. Tests:
`tests/test_admin_paused_channels.py` (11). In a browser against the running
app (1440 and 390 px): the table read "0 / 1 paused" for paused accounts and
"1" for a watched one, the drawer named each paused channel's reason, no page
errors, no sideways scroll.

## Instagram is off for ordinary accounts, and the poster now asks (2026-11-19)

**Owner:** "make sure instagram is off for users since it is not complete".

**How it is held (unchanged, and already there):** `PUBLIC_PLATFORMS` in
`.env` (default `tiktok`; `src/publish/release.py`). A platform not named
there is "coming soon" for an ordinary account: no Connect
(`publish_connect` answers 403), not choosable for "Post now"
(`publish_post_now`, 403), and every public page and plan pitch names only
what is open. Staff and accounts marked `early_access` are open to every
configured platform ON PURPOSE: that is how it is tested and how Meta's
reviewer gets in. Do not close that.

**The gap that was found and closed:** the gate was at those two doors only.
`poster.auto_platforms`, which is the one function the due-time worker,
Autopilot's queue, a retry and "Post" on a queue card all come through, asked
only "chosen, connected, not posted yet". So an ordinary account that ALREADY
held an Instagram connection (made while it was an early-access tester, or
while the platform was briefly public) kept being posted to. It now also asks
`release.open_for(platform, account)`; an account that cannot be looked up is
treated as ordinary. Nothing else in the site calls a provider's `post()`
(a test holds that), so that is every path.
- Adding a held platform to a queue item is still allowed (it reads "soon" on
  the card and is a reminder); it is never posted.
- Two sentences named Instagram to everybody whatever was open (the Post
  button's hint, the "Post a clip now" picker). They name no platform now.
  The "coming soon" pages for the whole feature still describe it; those are
  only shown while `UPLOADS_ENABLED` is off.

**What production has is NOT known from here** (`.env` and which accounts are
early access). `scripts/posting_check.py` reads it: the switch as the site
reads it, whether the running site has the poster rule, how many staff and
early-access accounts there are, which ordinary accounts hold a connection to
a held platform (by name, the only names it prints) and how many queued posts
name one. If it says Instagram is OPEN (the setting names it), closing it is a
change to `.env`: write a command that validates first (CLAUDE.md), do not
hand over an edit.

Blast radius: an ordinary account is no longer posted to on a platform it
could not connect today. An account on a public platform, staff and
early-access accounts are unchanged; ten older tests that posted to YouTube
or Instagram without saying the platform was open now say so. Tests:
`tests/test_posting_gate.py` (13; six fail on the old poster). Full suite
5146. The check was run here against a made-up store. Not run on production.

**FOUND AND FIXED (the owner's next message: "no like the post button is
literally doing nothing when I press it"). It was the Scheduler's "Post now",
and it was never a server fault.**
- A queued clip's drawer (`ScheduleDrawer`) had `disabled={auto.length === 0}`
  on "Post now": switched off whenever no ticked account is one the server
  posts to by itself. TikTok is never one (its choices are the person's,
  every post). **So for every account whose only open platform is TikTok,
  which is every ordinary account, that button was dead on every clip in the
  queue**, Autopilot's included.
- And it did not look dead. There was no style at all for a disabled
  `.rd-btn`: full colour, pointer cursor. Pressing it sent nothing and changed
  nothing (reproduced in a browser at 1440 and 390 px). The reason was a hover
  tooltip, which also named Instagram.
- **Now:** the button is never switched off. With something the server can
  post it posts, as before; otherwise it opens the Post dialog for THAT clip
  (`choosePost` -> `queuedAsClip(item, caption)` -> the App's `PostNowDialog`),
  with the accounts already ticked on the card and its caption, and the dialog
  sends `upload_id` in place of a clip id (`publish_post_now` always took one
  and reuses that clip's card). An account that cannot post at all is told so
  on the screen. `.rd-btn:disabled` is now dimmed with a default cursor,
  everywhere.
- Tests: `tests/test_post_button_never_dead.py` (7). **In a browser** against
  the running app, as an ordinary Pro account at 1440 and 390 px and as staff:
  the button is enabled, pressing it opens the dialog with TikTok ticked and
  the caption carried over, TikTok's choices are made, and "Post now to
  TikTok" sends `POST /publish/post-now` with the upload id (202). The post
  itself then fails here only because the test login is not a real TikTok
  account.
- **Lesson for the next "X is not working":** ask what the screen does before
  reading the server. Two rounds went to the posting path, which was fine.

*(What was written before the cause was known, kept because the rest of it
still stands:)* **"it looks like the post button in general is not working I
need this fixed" (owner, straight after the deploy).**
- **Tried here, in a real browser against the running app**, as an ordinary
  Pro account and as staff, each with approved clips that have video and with
  connected accounts: Post on a Clip Library card opens the dialog; ticking
  YouTube and pressing "Post now" sends `POST /publish/post-now`, which
  answers 202; the poster runs and the platform's answer lands on the card
  (here a refusal, because the test login is not real). No page error. So
  the button, the dialog, the endpoint and the poster work on this code.
- **The change made just before did not alter what Post does** for a platform
  that is open: `publish_post_now` already refused a held platform with the
  same question the poster now asks. It cannot have turned a working post
  into a failing one for an account the platform is open to.
- **One real fault was found and fixed while trying:** every picker asked
  only "connected and healthy", so an account holding an old connection to a
  held platform could still TICK it, and the post was then refused ("coming
  soon"). `canPostTo(c)` (connected, not held, healthy) is now the one
  question in the Post dialog, the Scheduler card, Autopilot's "where should
  it post" and the connected-accounts row; a held platform reads "Soon".
- **Where the answer is:** every attempt leaves its outcome on the queue item
  (`results[platform]`: posted, or failed with the platform's own reason), and
  a connection that a platform has rejected is marked `last_error` and cannot
  be ticked until it is reconnected. `scripts/posting_check.py` now prints
  both: posted and failed by platform for the last day and week, the
  commonest reasons, the last twelve attempts, how many connected accounts
  must reconnect first, and what the poster logged. **Read that before
  changing anything else.** Likely shapes, none confirmed: connections
  expired (TikTok and Google tokens do), TikTok's account lookup failing
  (`/publish/tiktok/creator`, which the dialog needs before Post is enabled),
  clips with no video (no Post button at all), or a platform's own refusal.
  Also ask the owner WHICH Post button and what the screen says.

## Autopilot is named in Clip Review and in the Clip Editor (2026-11-19)

**Owner:** "i need the autopilot to be labeled in the clip review tab and the
editor so people use it more". Autopilot had one door, its own tab. Somebody
approving clips, or cutting one by hand, was never told the product does the
edit and the scheduling for them.

- **One reading of its state for both places** (`autopilotState(me, ap,
  uploadsOn)` in `aurora_html.py`): nothing while the feature is held back
  (`UPLOADS_ENABLED` off) or its settings have not arrived; `'pro'` when the
  plan does not include it (named anyway: that is who a label is most use
  to); otherwise `'on'` or `'off'`. Read from state the app already keeps
  live (`autopilot`: `autopilot_changed` and refetchAll -> refetchPublishing;
  `me`), so no new event and nothing new to fetch.
- **Clip Review: a pill IN the title line** (`AutopilotChip`): "Autopilot on",
  "Autopilot off · turn on", "Autopilot · Pro". NOT a row of its own: nothing
  may be added above the first clip on that screen
  (`tests/test_dashboard_density.py`, and the long comment in `ReviewScreen`).
- **Clip Editor: a line under its header** (`AutopilotStrip`), where there is
  room to say what it does, with a button.
- **Pressing either OPENS the Autopilot tab. It never flips the switch.**
  Switching Autopilot on starts it through every clip already approved
  (`autopilot_put`), and that is a decision for the screen that says so. For
  a Free account the tab is the "Autopilot is a Pro feature" card with the
  upgrade button.
- The wording promises what the Autopilot tab itself promises (edited for
  vertical, added to the Scheduler) and no more: no captions, no "posted for
  you".
- Not done, and a possible next step if the label is not enough: saying it at
  the moment of approving (a note on the Approve button or a one-off toast),
  and a label inside the editing window itself rather than on the Clip
  Editor tab.

Blast radius: two small components and their styles; no endpoint, no event,
no change to what approving does. Tests: `tests/test_autopilot_label.py` (16;
the state function is run in Node for ten cases). **In a real browser**
against the running app: a Pro account saw "Autopilot off · turn on" in the
Clip Review title line with the first clip where it was; another tab switched
Autopilot on and the pill read "Autopilot on" with no reload; pressing it
opened the Autopilot tab; the Clip Editor line read on, then off, live, and
its button opened the tab; a Free account saw "Autopilot · Pro" and landed on
the Pro card; no page errors and no sideways scroll at 1440 or 390 px.

## Are the Free pause rules being applied on the server: `scripts/reaper_check.py` (2026-11-19)

**Owner:** "can you double check that all of the reaper bot settings are
working and kicking off free tier users for all the cases I mentioned earlier
I do not see it working". An audit (CLAUDE.md: read-only until a finding is
verified on the real target). The tests and the browser run say the rules
work; neither says anything about production. So:

    cd /opt/highlightz && venv/bin/python scripts/reaper_check.py

Read-only. For every Free account with a channel it reads the files the site
runs on (channels and whether each is paused, the queue and when its newest
clip landed, the saved last-request clock, the last accept or reject in the
ledger) and puts the account in one of: paused for a full queue; paused for
8 hours; watched with room in its queue; watched and inside its 15 minutes;
or **SHOULD BE PAUSED AND IS NOT**, with the rule and how late (the only
accounts it names). Then one verdict, worst first.

**THE FIRST THING IT RULES OUT, because it is the likeliest cause of "I do
not see it working":** the running site being OLDER than the code on disk.
Several commands handed over on 2026-11-18 and 19 updated the files without
restarting the site (`git fetch && git reset --hard` followed by a script:
`split_trial.py`, `growth.py`), on purpose, so that a look did not cost a
restart. After one of those the 15-minute rule and "stays paused until there
is room" are in the files and NOT in the process, and pause nobody. The
script compares when the site's process started (`/proc`) with when
`src/dashboard/api.py` and `src/main.py` were last written, says so first,
and prints the deploy command. **Whether that is what happened on production
is not known until the owner pastes the output.**

**The second likeliest, and the script says it in so many words:** nothing is
broken and the accounts the owner sees still live have ROOM in their queue.
No rule stops those. Free is watched until its queue is full, or 8 hours pass
without a visit; a quiet channel on a Free account never fills 20 clips. If
those are the accounts the owner wants gone, that is a new rule to decide
(for example the hours allowance discussed the same day), not a fault.

What it cannot see is which accounts have a tab open (memory, not a file).
It does not need to: a full queue is paused within 15 minutes with or without
one. The 8-hour check allows for the last-request clock being saved only
every five minutes. After a restart nobody is late for 15 minutes, as in the
rule itself.

**FIRST RUN ON PRODUCTION (owner's paste, 2026-11-19): it was the first
explanation.** The server was still on the commit from before the 15-minute
rule (the fetch in that very command moved it forward five commits), running
for about five hours. What the paste showed, without the figures (public
repository): most Free accounts with a channel were already paused for a full
queue by the rule that WAS running (away, five minutes); a handful were full,
undecided and still live for hours, which is exactly the tab-open case the
old code exempts; nobody was late for the 8-hour rule; and no rule had logged
an error. So nothing was broken: the new rule had never been started. The fix
was the deploy command.
**One thing in that paste was misleading and is fixed:** hundreds of
`idle_stream_reaper_pausing` lines for a couple of accounts actually paused
by the 8-hour rule. The line was written BEFORE asking, on every five-minute
pass, for every account already paused and idle. It is now written only when
something was paused (a test reproduces the repeat), so the count in this
script means pauses.
**Also learned:** Free accounts held under a quarter of the live channels at
that moment; paying and staff accounts held the rest. Worth remembering when
the question is what Free costs.

**SECOND RUN, 20 minutes after the deploy (owner's paste, same day):
CONFIRMED ON PRODUCTION.** The site had been started with the rule; every
account that had been full, undecided and still live was paused inside those
20 minutes (the pauses are in the journal as `queue_full_pause`); nothing was
late for either rule; no rule logged an error; and the verdict read "EVERY
FREE ACCOUNT IS WHERE THE RULES PUT IT". Free's share of the live channels
fell further. The accounts still watched all had room in their queue, which
is the plan. So the 15-minute rule, "stays paused until there is room" and
the away rule are live and seen working on real accounts; the 8-hour rule had
nobody late in either run. **Do not re-audit this without a new symptom.** If
the owner wants the accounts with room stopped as well (some had not made a
request in hours), that is a new rule, and the hours allowance discussed the
same day is the place it would come from.

**Verified here:** `tests/test_reaper_check.py` (18). And the real,
unmodified app (`python -m src.main`, real constants, nothing shortened) was
started with a Free account whose queue had been full for an hour and no tab
open: it paused the channel by itself five minutes after starting (the grace,
to the second), logged `queue_full_pause` with `reason: away`, the channel's
worker stopped retrying, and the check then read "EVERY FREE ACCOUNT IS WHERE
THE RULES PUT IT". The 15-minute rule with tabs open was seen in a browser the
day before (the section on it). Not run on production.

## How fast sign-ups are growing, and where that leads: `scripts/growth.py` (2026-11-19)

**Owner:** "we grew so much in the past few days if we grow at this rate how
big can we get in a few weeks. Take into account the fact that we grew more
and more each day". A first answer was worked out from the one screenshot of
the Users tile in the conversation, and the owner's reply was: "i got more
then this use accurate numbers". **The lesson: a figure read off a screenshot
hours old is not the figure; the accounts file on the server is.** So:

    cd /opt/highlightz && venv/bin/python scripts/growth.py

Read-only, counts only (never a name, an address or free text). It prints:
- sign-ups for each of the last 21 days in the owner's time zone
  (`OWNER_TZ`, America/New_York; `--tz=` changes it), counted as the admin
  page counts them: staff left out, a day is 12:00 AM to 12:00 AM;
- today against yesterday BY THE SAME TIME OF DAY (the only fair comparison
  before the day is over), and an estimate of today's total from yesterday's
  shape; before 6 AM it says today is too early to read and starts from
  yesterday instead;
- this week against the week before, and the fitted multiple of each day
  over the one before, for the last 7 full days and the last 3;
- **three paths to 7, 14 and 21 days**, each one line read at three points:
  A, it holds at today's level; B, it keeps growing for one more week by
  less each day (from the 7-day multiple, running out evenly) and then
  holds; C, the 7-day multiple every day to the end. **C is arithmetic, not
  a forecast**, and the output says so when it passes a million;
- where the last three days' accounts say they came from against the three
  before (the fixed answers of the sign-up question only);
- channels live now against accounts, and at how many accounts the live
  limit is reached if that share holds.

**What to keep saying when asked this again:** a few days of a spike cannot
tell holding from compounding; the server's live limit arrives before any of
the big numbers do; and the next two or three days of this output answer it
better than any projection. The figures themselves are the owner's to paste
into the chat, not for this file (the repository is public).

Tests: `tests/test_growth.py` (16: the owner's day not UTC's, staff and
broken records, the same-time comparison, the multiple, the three paths
checked by hand, the whole report on a made-up spike, nothing private
printed, the early-morning case, a falling week). Run here against a made-up
accounts file; not run on production.

## What security is in place: an inventory, and `scripts/security_check.py` (2026-11-18)

**Owner:** "what security measures do i have in place currently on my server,
site and my github". An audit, so nothing was changed; one read-only script
was added. **This repository is public (see `CLAUDE.md`), so the findings
themselves were given to the owner in chat and are not written here.** What is
safe to record:

- **The site, read from the code:** passwords are salted PBKDF2-SHA256
  (200,000 rounds); sign-in is throttled per address and resets the session;
  the session cookie is signed, HTTPS-only and SameSite=lax; stored platform
  tokens are encrypted with a key of their own; every response carries HSTS,
  a CSP, no-framing, nosniff and a referrer policy; CORS is the site's own
  origin only; every admin route re-checks the account in the store; the
  socket requires a signed-in session; Stripe and Kick webhooks are signature
  checked; the app will not seed an admin on the default password and makes a
  random session key when none is set. No CSRF token (SameSite and CORS carry
  that), and the CSP has to allow inline script because the dashboard is
  compiled in the browser.
- **The repository:** all 888 commits were searched for the shapes of real
  keys (Stripe, Google, GitHub, AWS, Slack, private keys, Twitch chat tokens)
  and for data files ever committed and deleted: nothing. `.env` was never
  committed. The one workflow runs the tests on `push` and `pull_request`,
  uses no secrets, and is not the `pull_request_target` kind.
- **The server:** the facts near the top of this file (firewall, TLS,
  backups, the service's user) are as old as the day they were written.
  `cd /opt/highlightz && venv/bin/python scripts/security_check.py` reads them
  again: updates, the firewall, what is listening and how far it reaches,
  SSH, the service's lock-down, `.env`'s permissions, Redis, the certificate,
  backups, and the site's own settings as yes or no. It prints no address, no
  value and no name, says "could not tell" rather than guess (unknown is
  never read as "off"), and ends with what only an account's own settings
  page can show (DigitalOcean, GitHub, Stripe, Google, Twitch).
  Tests: `tests/test_security_check.py` (9).
- **Decisions waiting on the owner:** whether to make the repository private
  (needs a deploy key on the server first), and an off-site copy of the
  backups, open since July.

## What each account costs, free against paying: `scripts/unit_costs.py` (2026-11-18)

**Owner:** "figure out my per person cost currently and do it free vs paying
users so i can see my margins". The numbers live on production, so this is a
read-only script the owner runs there:
`cd /opt/highlightz && venv/bin/python scripts/unit_costs.py`
(`--server=` the monthly server bill, `--other=` anything else monthly,
`--stripe-pct=`, `--stripe-fixed=`, `--days=`).

**THE FIRST REAL READING (owner's paste, 2026-11-18, a busy hour, 59 live;
server bill $112, which the owner then CONFIRMED: "112$ bill digital ocean";
other monthly costs counted as 0, the owner named none):**
- 345 accounts: **18 paying, all Pro at $25** (MRR $450; nobody on Starter,
  Studio or the old price), 312 free, 7 on trial, 2 gifted, 1 card failing,
  5 staff.
- Live: paying 44 channels from 14 accounts (75% of the load), free 15 from
  15 accounts (25%). Trials, gifted and staff: nothing live, nothing listed.
- **Paying: costs $5.84 an account** ($4.64 of server at 2.4 channels live
  each, $1.20 of card fee), pays $25, **margin $19.16 (77%)**. The heaviest
  (7 live) costs $14.49 and still leaves $10.51.
- **Free: the whole tier costs $28.47 a month**, $0.09 an account, $1.90 per
  free account that is live; each paying account carries $1.58 of it.
- The site: $450 in, $21.60 card fees, $112 server, **$316.40 left (70%)**.
- **One live channel is about $1.90 a month at this load.** A Pro account
  with all 10 live would cost $20.18 and leave $4.82. The figure falls as the
  same server carries more (about $1 at 110 live), which is the split's
  effect on margins.
- Among customers the 30-day clip split (paying 70%, free 30%) is close to
  the load split, so the moment was typical FOR CUSTOMERS.
- **Not typical: the five staff accounts caught 27,879 clips in 30 days, more
  than all paying accounts (20,444), and had nothing live or listed at that
  moment**, so this reading charges them nothing. Clip counts overstate their
  load (an admin's queue has no cap, so nothing of theirs is skipped), but if
  they usually run channels part of the bill is the owner's own and the
  customers' cost is lower than shown. A second run while they are live is
  the check. It also means `theburntpeanut`, added to an admin account
  earlier that day for the split's trial, was no longer listed (or paused).
- All 7 trials had no channel listed.
- The server bill is confirmed ($112, DigitalOcean, 2026-11-18). Still not
  known: whether anything else is paid monthly (backups, email, the domain),
  and the card fees as Stripe actually charged them (3.6% + $0.30 is from
  Stripe's list rates).

**The model, and why.** The costs are one server and the card processor. The
server exists to watch live channels (memory, processors and the loop all
grow with channels live at once; an account with nothing live costs next to
nothing), so **the bill is shared out by channels live right now**: an
account's cost is its share of them times the bill, plus, if it pays, the
processor's cut of its charge.
- **Who is live** comes from `headroom.json`, the note the meter writes every
  30 seconds of the keys holding a live slot (it exists whenever
  `LIVE_AUTO_BASE` is set, as on production). NOT from `streams.json`, whose
  statuses are only as fresh as the last save. Nothing live: it falls back to
  channels listed and says so. A note older than 10 minutes is said loudly.
- **Who is paying** is `/admin/overview`'s own partition, copied line for
  line (`segment_of`): staff, trialing, grace, free, comped (active with no
  Stripe customer, or `plan_source == "granted"`), paying. Priced with
  `plans.billed_monthly`, so a $15-era subscriber counts at $15. The revenue
  it prints is the admin page's MRR.
- Beside the split it shows clips caught in the last 30 days and video held
  per group, as a second opinion on whether this moment is typical.

**What it prints:** the assumptions; accounts and use per group; FREE against
PAYING (share of the bill, card cut, cost per account and per account live
now, paid per account, margin, and what each paying account carries of the
free ones); the paying accounts by plan; the whole site's month; one live
channel's cost at today's load; what each plan would cost if an account used
every channel it allows all month; and the eight accounts costing the most,
by NAME only (never an address, an id or a Stripe id).

**Told to it rather than read, and printed with where it came from:**
- The server bill, $112 a month by default: **the owner's DigitalOcean bill
  as they gave it on 2026-11-18** (it is also the list price for the 8 vCPU /
  16 GB / 320 GB Premium droplet). It goes stale the day the server is
  resized: change `SERVER_DEFAULT` and its date together. It does not include
  anything else paid monthly: `--other=` is 0 until the owner names something.
- The processor: 2.9% + 30 cents (Stripe's domestic card rate) plus 0.7%
  (Stripe Billing), so 3.6% + $0.30. International cards cost 1.5% more.

**What it is not.** One moment's split, not a month's. The server is sized
for the busy hour, so a busy hour is the right one to read, but a second run
at another hour is the check. An exact figure would need live time per
account kept over the month, which nothing records today (the ledger has
clips, not hours). If the margins become something the owner steers by, the
meter's 30-second note is where that tally would be kept, per GROUP rather
than per account so that no new personal record is created.

Tests: `tests/test_unit_costs.py` (17): the partition matches the admin
page's; a legacy subscriber at its real price; the bill adds back up to the
bill; the fallbacks; every margin is the subtraction it says; an assumed bill
is called assumed; nothing private in the output; it never writes. Run for
real through its own entry point against a local store.

## Clips Twitch will not make: our own recording as the backup (2026-11-18)

**Owner, 2026-11-18:** "can we have some sort of clipping being done for
streams that cant be clipped on twitch is this possible so those users can
still clip them?" Three cases were put to them (Twitch failing for reasons
that are not the streamer saying no; clipping limited to followers or
subscribers; clipping switched off), with the recommendation to do only the
first two and the reason: for the third, the clip overrides a setting the
broadcaster chose, it is the case most likely to bring complaints to Twitch,
and the realistic penalty is the app's API access, which would stop clip
creation for everybody. **The owner chose all three: "B but make it only as a
back up if those cases happen otherwise use the normal clipping method".**
That is a decision made with the risk stated, like capture and the Twitch
fetch before it. Do not relitigate it, and do not quietly widen it: Twitch's
own clip is asked for first, every time.

**The switch: `TWITCH_FILE_FALLBACK` (`config/settings.py`), OFF by default.**
Deploying this changes nothing. It needs `CLIP_CAPTURE_ENABLED` (the recording
IS the clip; on without capture the site logs the error
`twitch_file_fallback_needs_capture` at start), and it is never used for a
broadcaster who has opted out (`api.twitch_fallback_usable`: they are never
recorded, and an opt-out list that cannot be read counts as "no"). It is also
the way back: take the line out and restart.
- on: `cd /opt/highlightz && sed -i '/^TWITCH_FILE_FALLBACK=/d' .env && printf '\nTWITCH_FILE_FALLBACK=true\n' >> .env && systemctl restart highlightz`
- off: `cd /opt/highlightz && sed -i '/^TWITCH_FILE_FALLBACK=/d' .env && systemctl restart highlightz`
**NOT TURNED ON IN PRODUCTION when this was written.**

**What it does (`src/main.py`, "When Twitch will not make the clip").** The
clip queue asks Twitch as before. When Twitch refuses or fails, the moment is
handed to `_fall_back`, off the queue, which waits for the stream worker's cut
of that moment to FINISH and then stores a **file-only clip**: the record a
Kick clip has, platform `twitch`, `file_only: true`, `fallback_reason`,
`platform_url` the channel page, no `twitch_url` / `embed_url` /
`twitch_clip_id` (`ClipProcessor.file_only_record`).
| Twitch says | before | with the switch on |
|---|---|---|
| 403, clipping restricted or off (`ClipNotAuthorizedError`) | channel STOPPED, "Monitoring stopped" | channel keeps running; the moment is recorded; a window per (account, channel) of `_NOT_AUTHORIZED_RETRY_S` (1 h) in which Twitch is not asked; then asked again |
| title fails automod / channel unclassified | 10 / 5 minute window, every moment in it SKIPPED | same windows (Twitch is still spared the call), every moment in them recorded |
| Create Clip errors, or the clip never finishes | "couldn't be captured", the cut thrown away | the cut kept as the clip; no window |
| the user's sign-in expired | channel stopped, "sign out and back in" | unchanged: that is theirs to fix |
- **Why the window is per account for a restriction:** it is about who is
  asking. A follower may clip where a stranger may not, so another account on
  the same channel is still asked the normal way.
- **How real Twitch clips come back:** when a window ends the next moment
  asks Twitch. If it works, `_clip_succeeded` clears the refusal, the notice
  leaves the tabs and nothing more is recorded instead.
- **THE CARD ARRIVES WITH ITS VIDEO OR NOT AT ALL.** A Kick clip gets its card
  first and its video a minute later; here the recording can fail (a buffer
  miss, a recorder that is down) and a card with nothing behind it is a dud.
  `api.wait_for_clip_file` waits on the cue the stream worker sends when the
  cut is whole (`on_clip_file_ready`, from this process or an ingest worker);
  the cut is written straight to its final name, so "the file exists" is not
  that. A cue that came earlier is remembered for 15 minutes; a lost cue is
  covered at the deadline by "the file is there and nothing has written to it
  for 5 s". Deadline: when the cut was due plus 45 s, never under 10 s.
- **No recording:** nothing is stored and the file is discarded. A plain
  failure says "couldn't be captured" as before; a miss inside an automod or
  classification window says nothing (it replaces a silent skip); a restricted
  channel is stopped, as before the fallback, after 3 misses in a row
  (`_FALLBACK_MISSES_TO_STOP`), and a recording that does arrive starts the
  count again.
- A recording on its way counts as a review-queue slot (`_twitch_in_flight`),
  and a queue that filled meanwhile discards it.

**What else knows about it.**
- `api._file_only(clip)`: Kick, or `file_only`. The ten-minute sweep of
  pending clips with no video (`sweep_videoless_kick_clips`, name kept) now
  uses it, and its bell note says "recorded clips" when one was Twitch. The
  dead-Twitch-clip sweep and the fetch from Twitch both need a
  `twitch_clip_id`, so neither ever touches one.
- The viewer and the card (`aurora_html.py`): `fileOnly = kick ||
  clip.file_only` decides no link-out and no "plays on Twitch"; a line under
  the player says Twitch would not make the clip and this is Highlightz's
  recording; the card's link reads "Open the channel on Twitch". The picture
  is a frame of our own video, as for Kick.
- The standing notice: `/clip-refusals` rows carry `recording`, and
  `REFUSAL_COPY` has a `rec` sentence said instead of `who`, so it stops
  saying the channel was stopped when it was not. **Whether or not the switch
  is on,** the restricted notice now says the restriction is often to
  followers or subscribers and that following may lift it (it said "turned
  off ... only they can change that", which sent nobody to the fix).
- Terms §1, Privacy §1 and the Privacy list of what a clip stores say it
  **only while the switch is on** (`api._legal_with_fallback`, three
  placeholders, rendered at import like the retention figure).
  `tests/test_legal_pages_match_the_code.py` caught the two new record fields
  before they shipped undisclosed.
- No new event: the clip arrives through `notify_clip_ready`, the messages
  ride `clip_failed` and `refusals_changed`.

**Left as they are, knowingly.**
- "Clip now" on a restricted channel still makes nothing: the web process
  queues that job and no stream worker cuts a file for it (the same is true of
  a manual Kick clip). It is told as a missed clip and never counted against
  the channel.
- The landing FAQ, llms.txt and the tutorial still describe the normal path
  only ("a real Twitch clip plus the video file"), which is still what
  happens first. If the fallback becomes a selling point they need a line.
- The team's training studio lists file-only clips with a link that goes
  nowhere, as it already does for Kick clips.
- The admin refusal list does not say which channels are being recorded.
- The public showcase cannot feature one (it needs a Twitch clip link).

**Blast radius with the switch OFF (production on deploy):** the stop of a
restricted channel moved into `_stop_not_clippable` unchanged; every other
new line is behind `_fallback_on(job)`. Two things do change for everybody:
the wording of the restricted notice above, and `on_clip_file_ready` noting
that a cut finished (a dict entry, pruned).

**Verified.** `tests/test_twitch_file_fallback.py` (37), driving the real
`run_clip_processor` with a scripted Twitch: off is off (three tests);
recorded instead of stopped; asked first, not asked inside the window, asked
again after it; per account; automod and classification; never-finished and
failed; no recording, no card; three misses stop; manual never counts; queue
full; opt-out, unreadable opt-out, expired sign-in and Kick untouched; the
wait; the sweeps and the fetch; the notice; the viewer; the Terms both ways;
no new event. **23 mutations each failed a test.** Full suite at the commit.
**In a browser, against the real app with the switch on** (1280 and 390 px):
a recorded Twitch clip's card and viewer, the video playing from
`/clips/<id>/file`, the notice, no page errors, no sideways scroll; and the
real sweep removed a recorded clip whose video was missing.
**NOT verified:** anything against real Twitch. No real 403 from a restricted
channel, no real cut of a real stream, has gone through this; this container
has no Twitch credentials. The first restricted channel on production with
the switch on is the proof, and `journalctl -u highlightz | grep
twitch_fallback` shows each one (`twitch_fallback_clip`,
`twitch_fallback_no_file`).

## THE SPLIT: stream workers into processes of their own (started 2026-11-18)

**Owner, 2026-11-18:** "split it up lets start it". This is the open project.
Read this section before touching `src/main.py`, `stream_worker.py` or
anything named `ingest`. It is built in stages, each one safe to deploy with
the switch off (`INGEST_WORKERS`, default 0 = today's single process).

**Why.** Everything shares one event loop on one core (about 93 live by the
last reading); the box has eight cores at 18% and memory for about 113. After
the split the per-channel work (chat, scoring, the audio level, the cut)
runs in N worker processes, each with its own loop, and the web process
keeps the dashboard, the state, the clip processor and the gate. On this box
the wall becomes memory; and more memory or a second server then adds
capacity, which today they cannot.

**Shape.**
- **web** (today's process, `python -m src.main`): owns `_streams`, `_clips`,
  users, sockets, `acquire_live_slot` and the headroom gate, the clip
  processor, every background task. It STARTS and supervises the workers.
- **ingest-i** (`python -m src.ingestion.worker_main`, children of web, so
  one systemd unit and the same deploy command): run `StreamWorker`s. They
  never import `src.dashboard.api` (a second copy of the dashboard's state
  writing the same files would be the worst failure this can have; the
  worker process blocks the import outright).
- **Which worker gets a channel:** `crc32(channel.lower()) % N`, BY CHANNEL
  NAME, not by user. Several things are one-per-channel inside a process and
  must stay together: the video recorder (`clip_recorder.ensure(channel)`),
  `SHARED_BUFFERS[channel]`, and the viewer-clip poll that five users of one
  channel share (split across processes it would poll Helix twice and land
  every Highlight twice).
- **The channel between them** (`src/ingestion/bridge.py`, `Link`): one
  socketpair per worker, newline-delimited JSON, both ends can `call` (wait
  for an answer, 10 s) or `cast` (no answer, handled in order). A direct
  socket rather than Redis pub/sub because it is ordered, loses nothing, and
  its closing IS the signal that the other side died. A second server later
  speaks the same messages over TCP.
- **Death.** Web gone: the worker reads end-of-file and exits (and asks the
  kernel to signal it if the parent dies hard). Worker gone: `Pool` sees it,
  tells web (`on_lost`: give back that shard's live slots, show its channels
  as reconnecting), starts another with backoff, and `on_ready` sends it its
  channels again.

**Every crossing, from reading the code (2026-11-18). Worker to web:**
| today, in `stream_worker.py` / `main.spawn_worker` | becomes |
|---|---|
| `await dashboard_api.broadcast(ev, user_id=)` (and `score_update` once a second per channel) | cast `broadcast`; web relays to sockets |
| `dashboard_api._streams[key]["status"] = ...`, `record["preset"] = ...` | the worker keeps a mirror of ITS records; web applies status/preset from the `stream_status` / `stream_updated` events the worker already sends right after |
| `dashboard_api.acquire_live_slot(key)` (sync today) | call; the call site awaits it. No answer in time = no slot (queued, asks again in 30 s) |
| `release_live_slot(key)` | cast |
| `watchers_of(channel)`, `suggestion_room(uid)` | call |
| `notify_clip_ready(meta)`, `on_clip_file_ready(clip_id)` | call (they must not be lost) |
| `log.error(...)` | ALSO forwarded: `src/alerts` mails errors from the web process's log tap, so a worker's error would otherwise reach nobody |

**Web to worker:**
| today | becomes |
|---|---|
| `_publish_new_stream` / `_publish_remove_stream` (Redis pub/sub to the same process), `restore_streams()` | cast `spawn` / `stop` to the owning worker |
| approve / reject (`profile.record_clip`), sensitivity, preset, undo: the dashboard MUTATES the same `StreamerProfile` object the worker holds (`get_profile_manager` cache, 6 places in api.py) | the worker owns a live channel's profile; the dashboard sends the change as a command and shows what comes back in `profile_updated`. Two writers of one profile file is the trap here |
| Kick chat arrives as webhooks at the dashboard (`kick_events.handle_delivery` -> `_dispatch` -> the worker's `asyncio.Queue`) | worker casts `kick_listen(broadcaster_id)`; web forwards each message; `ensure_subscribed` stays in web (it owns `kick_event_subscriptions.json`), as a call |
| force clip | nothing: web already just pushes a `ClipJob` to Redis |
| `orphans.reap_orphan_capture(_worker_instances)` | runs inside each worker |

**What does NOT cross:** the clip processor and the Redis job queue stay in
web (workers already push `ClipJob`s to Redis). The cut of the local file
happens in the worker that owns the recorder, as today. Append-only ledgers
(`stream_stats.jsonl`, viewer clips) are safe to append from several
processes.

**The gate after the split.** `headroom` measures the web loop today. Each
worker will report its own loop in its heartbeat, and a channel is let in
against the loop of the worker it hashes to, plus the box's CPU and memory
as now. Until that stage the switch must not be turned on in production.

**Stages.**
0. **Done in this commit:** `bridge.Link`, `pool.Pool`, `worker_main` and
   their tests with real processes. Not wired into `main.py`: nothing in
   production changes and there is no switch to flip yet.
1. **Done (the commit after stage 0's):** the seam, `src/ingestion/host.py`.
   `stream_worker.py` no longer mentions the dashboard: its 18 crossings
   (`streams()`, `broadcast`, `acquire_live_slot`, `release_live_slot`,
   `watchers_of`, `suggestion_room`, `notify_clip_ready`,
   `on_clip_file_ready`) go through `host`, which in one process calls the
   dashboard function of the same name, looked up at call time. THIS IS LIVE
   IN PRODUCTION ON DEPLOY, switch or no switch, so
   `tests/test_ingest_host.py` holds that nothing changed: same arguments,
   same result, the same errors, `streams()` is the dashboard's own dict,
   and the three that used to be plain calls still finish without giving the
   loop a turn. It also holds the rule for later: nothing under
   src/ingestion, src/trigger, src/chat, src/output, src/queue or
   src/profiles imports the dashboard (host.py is the one door), and with
   `host._remote` set nothing reaches the dashboard at all.
   NOT yet through the seam: `main.spawn_worker` (the `score_update`
   broadcast and the final "offline") and everything web-to-worker. That is
   stage 2: move `spawn_worker` / `stop_worker` / `_workers` /
   `_worker_instances` / `SHARED_BUFFERS` out of `main.py` (a worker cannot
   import it) into a module both sides can use.
2. Spawn/stop/restore through the pool; statuses; slots; clips; errors.
   - **2a, done:** `spawn_worker`, `stop_worker`, `reap_orphan_capture_task`,
     `_workers`, `_worker_instances`, `SHARED_BUFFERS`, `PLATFORM_MAP` moved
     verbatim from `src/main.py` to **`src/ingestion/workers.py`** (a worker
     process must run them and cannot import `main`). `main.py` imports the
     names, so `main.spawn_worker` IS that function and `restore_streams` /
     `listen_for_new_streams` call it as before; `workers.set_queue(q)` hands
     it the Redis clip queue at startup. Its three dashboard touches
     (`score_update`, the final "offline" + `stream_updated`) go through
     `host`. Also live on deploy; the whole app was booted locally with one
     saved channel and its worker started.
   - **2b-2e, done (2026-11-18). A channel now runs in a worker process end
     to end, behind `INGEST_WORKERS` (default 0). DO NOT SET IT IN PRODUCTION
     YET: stage 3 is missing, see below.**
     - `src/ingestion/remote.py` (`Remote`): `host._remote` in a worker. The
       crossings over the `Link`, and the worker's MIRROR of its own stream
       records (`remember` on spawn, `forget` on stop). **No answer from the
       web process is always the careful answer**: no slot, nobody watching,
       no Highlight room, nothing trimmed; the two clip hand-overs raise.
       `score_update` is the one droppable message.
     - `worker_main`: structlog set up as in `main.py` with `"ingest": i` on
       every line; **errors are also sent to the web process** (`log_error`
       -> `alerts.note`), because the owner's alert email is a tap on the web
       process's log; handlers `spawn(record)` / `stop(channel, user_id)`
       call `workers.spawn_worker` / `stop_worker`; its own Redis `JobQueue`
       and orphan reaper.
     - `src/dashboard/ingest.py` (`Ingest`): the web side. `publish_new` /
       `publish_remove` (given to `set_stream_publisher` instead of the Redis
       pair), `on_ready` (sends a worker every unpaused record it owns: this
       replaces `restore_streams`), `on_lost` (releases that worker's slots,
       marks its channels `reconnecting`, tells the tabs), and one handler
       per crossing. **Three rules it enforces, each tested:** a worker
       speaks only for channels that hash to it; "paused" is never replaced
       and a paused or removed channel is never given a slot; a tab is sent
       the web process's own record, of which a worker can change only
       `status` and `preset`.
     - `main.py`: `if settings.ingest_workers > 0` builds `Ingest`, logs
       `ingest_split_on` as a warning, starts the pool instead of
       `restore_streams()`, stops it on the way out.
     - **Found on the way, and the kind of thing to keep looking for:**
       `_cut_local_file` called `clip_files.trim_to_cap`, which decides what
       to delete from the dashboard's clip records and, when it cannot read
       them, falls back to "evict by age alone". In a worker that would have
       deleted approved videos. It is now `host.trim_clip_store()` (only the
       web process trims) and `trim_to_cap` itself refuses to run in a
       worker. **A module that imports the dashboard lazily, inside a
       function, with an `except Exception` round it, fails SILENTLY in a
       worker.** Today those are `src/clips/files.py` (three lookups, all
       behind the trim) and nothing else worker-side code calls; check again
       before stage 5 (`grep -rn "from src.dashboard" src | grep -v
       "^src/dashboard"`).
     - **Verified:** `tests/test_ingest_e2e.py` (11; six start real worker
       processes against the real dashboard module with a scripted stream
       worker: channels land on their own worker, statuses and scores reach
       the record and the right user, slots come from the web gate and are
       refused when full, clips are handed over, a worker's error reaches
       the alert tally, add/remove, a paused channel staying paused, a killed
       worker's slots released and its channels back on its replacement with
       the other worker untouched). `tests/test_ingest_host.py` (21),
       `tests/test_ingest_split.py` (22). **The whole app booted locally with
       `INGEST_WORKERS=2`:** the saved channel's REAL `StreamWorker` ran
       inside a worker process (profile created, Twitch refused the empty
       credentials, "reconnecting"), every line marked `"ingest"`, no import
       of the dashboard attempted, 65 MB per idle worker, and the workers
       exited with the web process. NOT verified: a real channel going live
       in a worker (needs Twitch or Kick credentials and the network).
3. **Profiles and Kick chat: done (2026-11-18).**
   - **Profiles** (`src/profiles/ops.py`). A change is a dict
     (`record_clip` / `restore` / `set`) and `ops.apply` makes it on the
     ProfileManager of the process it runs in, returning
     `{profile, before, touched}`. `api.py` asks
     `_profile_held_elsewhere(uid, channel)` before each of its four changes
     (undo, approve, reject, sensitivity/preset): true only with the split on
     and a worker watching that channel, in which case
     `Ingest.change()` calls the worker (`profile_apply`) and the answer goes
     to the tabs; otherwise the original code runs untouched. `Ingest._watching`
     is "told to watch, not yet heard to have stopped"; a worker's `stopped`
     cast carries the profile's last state and the worker forgets it, so a
     returning channel reads the file again. A worker that cannot be reached:
     the change is made in the web process from what the worker last saved,
     never dropped. The web process's copy follows every `profile_updated` a
     worker sends. **Trap found by the tests:** `StreamerProfile.from_dict`
     removes keys from the dict it is given; copy before calling it on
     anything that is going on to a tab.
   - **Kick chat** (`kick_events._remote`). In a worker, the first `listen`
     for a broadcaster casts `kick_listen`, the last `unlisten` casts
     `kick_unlisten`, and `ensure_subscribed` is a call to the web process
     (which alone owns `kick_event_subscriptions.json`; no answer = not
     subscribed). The web side listens like any chat session would and a pump
     task per (worker, broadcaster) casts each message on as `kick_chat`
     (droppable, like chat for a stalled session); pumps die with the worker.
   - **Checked and fine across processes:** `dismissed_suggestions` (reads
     its file on every call), the user store (file, snapshot keyed on the
     file), opt-outs (file), the append-only ledgers.
   - Tests: `tests/test_ingest_profiles.py` (11), `tests/test_ingest_kick.py`
     (6), both with real worker processes.
4. **The gate per worker, the reports per process and the alarm per worker:
   all done (2026-11-18).**
   - `headroom.allow(..., loop=reading)`: with a reading, the LOOP judged is
     that worker's (its own lines per plan, its own "is it being held up",
     and one more channel costed from that worker's own channels); the box's
     processors and memory are judged as before; a reading older than 12 s
     (a worker down, or silent) is a refusal that names the worker. Without
     a reading nothing in `allow` changed.
   - `Pool` keeps a 15 s average of each worker's reported loop and lag
     (`Worker.loop_avg`, `lag_avg`); `Ingest.loop_for(stream_key)` builds the
     reading for the worker the channel hashes to; `main.py` hands it to the
     dashboard with `set_ingest_readers`, and `acquire_live_slot` passes it
     only when one exists.
   - Admin: `/admin/overview.streams.headroom.workers` (index, up, loop_pct,
     streams, restarts, rss_mb) and the Live now tile adds
     "workers 31% / 28% / down".
   - **Known simplifications, careful rather than exact:** channels not yet
     measured are all counted against the worker being asked, wherever they
     went (slows the climb, never speeds it); the "what the box was carrying"
     note is still one number for the box and is scaled by the WEB loop,
     which with the split is nearly idle, so after a restart it lets back
     what was running even if one worker had been over its line.
   - **The owner's tools see the workers (owner, 2026-11-18: "continue with
     the split processes now").**
     - `scripts/stream_cost.py`: `python -m src.ingestion.worker_main` is
       kind `worker` (it was "other python", so the loops the split adds were
       in no figure). `procs()` rows gained the parent pid and the worker's
       `--index`; `loops(a, b, s)` gives one entry per process that has a
       loop (web first, then workers) with its loop %, CPU, memory and **the
       live channels it is running, read from /proc**: a channel's streamlink
       is a child of the process that watches it, so nothing is asked of the
       site. Printed as "THE APP'S LOOPS", even with nothing live. The loop
       limit is `loop_room`: no workers, the figure it always printed; the
       web process still running channels (a trial), the web loop's room plus
       the workers' channels as they are; every channel in a worker, **the
       busiest worker's room times the number of workers** (channels are
       dealt by name, about evenly, so the site is full when its busiest
       worker is), or the web loop's own room if that is smaller (it relays
       every channel's scores; more workers do not raise that one, and the
       output says which it is).
     - `scripts/loop_profile.py`: the request file is still picked up by the
       web process, which now opens a window in every worker at the same
       moment (`Ingest.loop_profiles` calls the worker's `loop_profile`
       handler, which runs `loop_profile.measure`) and writes ONE report: its
       own table ("THE WEB PROCESS: ...", counting only the channels that run
       there) and then one per worker. `loop_profile.start(..., others=)`
       holds the report until the others are in, at most `OTHERS_WAIT_S` (12
       s), and a worker that is down or silent gets a sentence instead of a
       table. Without the split `others` is None and nothing differs.
     - **The alarm:** `headroom.watch_worker_loops(readings)`, fed by
       `Ingest.loop_readings()` from the meter task
       (`headroom.run(..., loops=)`). Same rule as the web loop's
       (`_overdue`: over 85% for 120 s, said once, then every 30 minutes
       while it lasts), one clock per worker; logs **`ingest_loop_overloaded`**
       (worker, loop_pct, live, for_s, fix) as an error in the web process,
       so the owner is emailed. A worker that is down reads as too old and is
       NOT called overloaded (`ingest_worker_lost` has said so). Needed
       because with the split the web loop, the only one the old alarm
       reads, is idle whatever the channels are doing.
     - **`scripts/split_check.py` (new): is the split healthy, in one paste.**
       Is it on and is every worker there (/proc); the trial's channels and
       their statuses (streams.json; names only for a trial's channels,
       counts otherwise); what the workers logged in the last 30 minutes of
       the journal, as EVENT NAMES AND COUNTS only (worker lines are the ones
       carrying `"ingest": i`); workers that died; workers that tried to load
       what they must not; and whether a channel in a worker has been found
       live, received audio, recorded video and had a clip cut
       (`stream_found`, `audio_meter_receiving_audio`,
       `clip_recorder_pipeline_up`, `clip_cut_ok`). One verdict, worst thing
       first. `--minutes=N`, `--log=<file>` for a machine without systemd.
     - Tests: `tests/test_stream_cost.py` (+12, one against real processes
       in /proc), `tests/test_loop_profile.py` (+10),
       `tests/test_ingest_e2e.py` (+9: real workers timing their own loops
       together; a real swamped worker being the one named by the alarm),
       `tests/test_split_check.py` (20). Fourteen mutations each failed a
       test. Full suite 4924.
     - **Seen on a real boot here** (`INGEST_WORKERS=2`, six saved channels,
       no Twitch credentials so nothing live): `loop_profile.py` printed
       three tables; with one worker killed two seconds into the window its
       table said "did not answer (LinkClosed)", the other two were whole,
       and the pool had it back with its channels in under a second;
       `stream_cost.py` listed "the app: web", "the app: workers 2" and a
       line per loop; as a trial (`INGEST_WORKERS=1 INGEST_ONLY=<one>`)
       `split_check.py --log=` said one worker, the channel on worker 0,
       "CLEAN SO FAR".
   - **Checked again before the trial, as this section asked** (2026-11-18):
     `grep -rn "from src.dashboard" src | grep -v "^src/dashboard"` is the
     same list as before (`src/clips/files.py` behind the trim, the autopilot
     runner and a maintenance script, none run by a worker). The capture
     cleanup (`orphans.reap_orphan_capture`) compares objects held in ITS OWN
     process and cannot touch another process's capture. A recorder prunes
     only its own folder; the total cap is read from the folder, so it is one
     cap whoever is recording. `deploy/highlightz.service` restricts nothing
     a worker needs (it starts streamlink and ffmpeg the same way today), and
     stopping the unit stops the workers with it (one control group).
   - **Found while building the Twitch fallback (2026-11-18), FIXED the same
     day, before every channel moves:** `clip_files.discard` / `discarded` is
     a registry in ONE process's memory (the 2026-10-13 fix: a moment the
     queue drops gets no file). With a channel in an ingest worker the queue
     is in the web process and the cut in the worker, so the worker looked in
     its own empty copy and cut the file anyway. Now the cut ASKS:
     `host.clip_dropped(clip_id)`, before it writes and again after. In one
     process that is the same lookup at the same point without giving the
     loop a turn; in a worker it is a call to the web process
     (`Remote.clip_dropped` -> `Ingest.h_dropped`). Asked rather than told
     (a cast of every drop to the owning worker) so that nothing has to be
     replayed to a worker that restarted. **No answer means "not dropped":**
     a file nobody wanted is cleaned up, a file somebody wanted and did not
     get is lost. The belt for that case: `Ingest.h_file_ready` removes a
     dropped moment's file when the worker reports it and tells nobody.
     The same handler now drops the web process's cached listing of the clip
     folder (`clip_files._forget_scan`): the worker dropping ITS copy did
     nothing for a page loaded in the web process in the next five seconds.
     `tests/test_ingest_dropped.py` (8): a REAL worker process running the
     REAL `_cut_local_file` against the real web side: dropped before the cut
     is never written, dropped during the cut is removed, kept arrives and is
     announced; the worker's own registry was empty throughout. With the old
     lookup put back, that test fails.
   - **Still not done, and only the trial can do it:** a real Twitch and a
     real Kick channel live in a worker; approve, reject, undo, pause,
     resume, remove, force a clip; kill a worker by hand. Nothing here has
     seen a real stream in a worker process.
5. **Production, in two steps. The first is ready to be tried.**
   - **A TRIAL ON ONE CHANNEL (`INGEST_ONLY`, built 2026-11-18).** With
     `INGEST_WORKERS=1` and `INGEST_ONLY=<channel>[,<channel>]`, only the
     named channels run in a worker process; every other channel runs in the
     web process exactly as today (`Ingest.handles`; `main._route_new` /
     `_route_remove` send the rest to the old Redis publisher;
     `restore_streams(skip=ingest.handles)` starts the rest in-process;
     `loop_for` returns None for them, so the web loop is judged as always;
     a worker may not report on, take a slot for, or be cleaned up as one of
     them). Booted locally both ways: named, the saved channel's real
     StreamWorker ran in the worker process; not named, in the web process.
     **What the trial is for:** a real Twitch or Kick stream has never run in
     a worker. Watch one channel there: it goes live, scores move on its
     card, a clip is caught, its video is cut, approve / reject / undo move
     its threshold, pausing and coming back work, the journal has no
     `ImportError` or `must not be imported` from `"ingest": 0`.
     **To end the trial:** remove both lines from `.env` and restart.
     **How it is started, checked and ended: `scripts/split_trial.py`**
     (2026-11-18, replacing a pasted `sed` command, see below). With no
     arguments it changes nothing: it prints where the split stands and the
     channels a trial could use (on an admin account first, live first,
     fewest accounts first), each with its finished command.
     `split_trial.py start <channel>` refuses a name nobody has added, then
     writes `INGEST_WORKERS=1` and `INGEST_ONLY=<channel>` INTO `.env` (same
     file, so its `640 root:highlightz` is kept; every other line untouched)
     and restarts the site. `split_trial.py stop` takes both out and
     restarts. Check with `scripts/split_check.py`.
     **WHAT WENT WRONG THE FIRST TIME (owner's paste, 2026-11-18).** The
     reply gave three commands and said to deploy first with "the command at
     the bottom"; the start command contained the word `CHANNEL` to be
     replaced by hand. The owner pasted the first block as written. So
     production was restarted with `INGEST_WORKERS=1`, `INGEST_ONLY=CHANNEL`
     on whatever code it had, which was NOT the latest (`split_check.py` was
     not there). What that did depends on the commit it was running, which
     was not known when this was written:
       - before `4a7318e`: both settings unknown and ignored
         (`extra="ignore"`): nothing happened;
       - `4a7318e` to `6ebfb1a`: `INGEST_WORKERS` honoured and `INGEST_ONLY`
         unknown, so EVERY channel went into one worker on code without the
         later stages (before `6a26d5e` a dashboard approve or reject did not
         reach the worker's profile; before `786a7dc` Kick chat did not reach
         a worker at all) until the repair;
       - `25aff63` or later: a trial on a channel called "channel", which
         nobody lists: one idle worker, everything else as always.
     **WHICH IT WAS (owner's paste, same day): production was at `73b62c1`,
     the harmless case.** One idle worker (69 MB), every channel in the web
     process, no errors. It also means everything through `73b62c1` (the
     seam, the Free pause, the YouTube page) has been live with real streams
     since that restart, and that a worker process starts and stays up under
     the production unit. The owner, with many users active, chose not to
     restart again: the files were updated on disk WITHOUT a restart
     (`git fetch && git reset --hard`, then `split_trial.py`; safe here
     because every module changed after `73b62c1` was already loaded), the
     owner added `theburntpeanut` to their admin account, and the trial is
     to be started with `split_trial.py start theburntpeanut` (one restart).
     The rule this produced is in `CLAUDE.md` ("Commands for the owner are
     pasted exactly as written").
     **Two things the check got wrong that day, both fixed:** (1) with
     `INGEST_ONLY` naming nobody it said "CLEAN SO FAR ... leave it running
     through a live stream", so the owner ran it three times waiting for
     something that could not happen; it now says "THE TRIAL HAS NOT
     STARTED" (after a missing worker, a forbidden import and a death,
     before anything that reads as clean). (2) It printed the status in
     `streams.json` as if current. **That file is written when a channel is
     added, removed or paused (12 call sites of `_save_streams`), never when
     a worker reports**, so a channel added a minute ago reads "starting"
     for as long as nobody saves again. The check now says "last saved as",
     and shows what each worker is capturing right now from /proc.
     **Seen in that paste and not looked at:** the web process wrote about
     147,000 structured log lines in 30 minutes (about 80 a second) with 59
     or so channels live. Each is a JSON dump and a write on the loop. Worth
     a `split_check`-style count by event name before the next round of
     loop work.
     Several names may be given (`start a,b`; one Twitch and one Kick is the
     best trial). **No real trial has run on production yet**: the only time
     the switch was on there is the mistake described above.
     **The listing picks channels that are LIVE NOW (2026-11-18).** It read
     "live" from `streams.json`, which is only as fresh as the last add,
     remove or pause; a trial started on a channel that only looked live
     waits for nothing. It now reads the site's own note of who holds a live
     slot (`headroom.json`, rewritten every 30 seconds; `live_names`), falls
     back to the saved statuses when that note is missing or older than three
     minutes and says which it used. Order: live first, then on an admin
     account, then the fewest accounts. It also prints ONE finished command
     for the two best live channels together (`best_pair`: one of each
     platform if there is one), because the last thing a trial waits for is a
     clip being caught and two channels are quicker than one.
   - **Everything: `scripts/split_trial.py all` (built 2026-11-18).** Owner:
     "alright lets get back to splitting I need all the cores carrying the
     load". It writes `INGEST_WORKERS=<half the cores, 2 to 8>` (4 on the
     8-core box), removes `INGEST_ONLY`, and restarts the site once.
     **It refuses, changing nothing, unless the trial that is running has
     been seen to work** (`not_ready`, the worst thing first): a trial is on
     and names a channel somebody has added; every worker is there; the
     journal could be read; no worker loaded what it must not; none died in
     the last hour; a channel in a worker was found live, received audio,
     recorded video and had a clip cut; and the workers logged no error. It
     reads all of that through `split_check.py`'s own functions (`evidence`),
     so "the trial worked" has one definition, and `split_check.py` prints
     the finished `all` command on its "CLEAN, AND A CHANNEL HAS DONE
     EVERYTHING" verdict and on no other.
     - **`all --errors-read`**: an error logged by the trial's worker blocks
       `all`, because some errors are ordinary (`worker_session_error` is how
       a dropped feed is logged; seen on every local boot) and some are not,
       and nothing here can tell which. Whoever reads `split_check.py`'s list
       and finds them ordinary hands over that form, finished. It waives the
       errors and nothing else. No script prints it.
     - **Why half the cores and not all of them** (the owner asked for all):
       every live channel already runs a streamlink and an ffmpeg process,
       and those were always spread over the cores by the kernel, as is the
       clip processor. What sat on ONE core was the app's loop. A worker is
       one such loop; at about 0.7% of a loop per channel, 120 live is about
       a fifth of each of four, and memory (about 113 live on 16 GB) is then
       the wall, not the loops. More workers than that add nothing until
       there is more memory. **Changing the number re-deals every channel**
       (`crc32 % N`), which is only a restart's worth of reconnecting, but do
       not change it for no reason.
     - **The way back** from a trial and from everything alike is
       `split_trial.py stop` (one restart).
     - **Mixed versions degrade safely**, which matters because the files are
       updated on disk before the restart that loads them: a worker on the
       new code asking an old web process `clip_dropped` gets an error, which
       reads as "not dropped", and cuts the file as it always did.
     - **Seen on a real boot here** (`INGEST_WORKERS=4`, eight saved channels,
       no Twitch credentials so nothing live): four workers up and given
       their channels, the real `StreamWorker` running in three of them (the
       fourth was dealt none of the eight names), no import of the dashboard,
       about 72 MB a worker, all four gone with the web process;
       `split_check.py --log=` read "EVERY channel is watched in a worker"
       and named the errors. `all` itself has only run in tests (it needs the
       journal). The tools to measure the first hour exist
       (`stream_cost.py`, `loop_profile.py`, `split_check.py`, and the
       `ingest_loop_overloaded` email).
     - **Still true:** nothing here has seen a real Twitch or Kick stream in
       a worker process. That is what the trial is, and why `all` will not
       run without one.
   - **THE FIRST REAL TRIAL (2026-11-23), on kaicenat (Twitch) and blueface
     (Kick).** Kai was offline the whole time (the site saw him offline at
     every check), so only blueface ran. **blueface, in worker 0, did
     everything:** found live, audio, rolling video, a clip cut; the worker
     logged no error and no warning. That is the first real stream in a
     worker process. The next trial adds a live Twitch channel.
   - **Found by it, FIXED the same day: every restart read as a worker
     dying.** `split_check` said "workers that died: 1" right after the
     restart that started the trial. Reproduced here: systemd stops the unit
     with SIGTERM to every process in it at once (KillMode control-group),
     the worker exits on it at once, and the web process, still shutting
     down, read the closed link as a crash: `ingest_worker_lost` and
     `ingest_worker_channels_interrupted` as errors (alert emails), the
     channels shown as reconnecting, a new worker started into the dying
     service, and the death counted by `split_check` and by `all`'s gate for
     an hour after every deploy. `Pool.stop()` never ran: it is in main()'s
     finally block, and **main()'s finally block does not run on SIGTERM at
     all**, because uvicorn (0.46) re-raises the signal when its own shutdown
     is done and the default action ends the process there. (So the rest of
     that block, stopping in-process workers and closing the queue, does not
     run on a deploy either; systemd's cgroup kill is what ends their
     streamlink and ffmpeg. Pre-existing, unchanged.)
     - `main.make_server` wraps uvicorn's `handle_exit` (the handler uvicorn
       installs when it starts serving): `_site_stopping()` runs every
       `on_site_stopping` hook first. `Ingest.site_stopping` ->
       `Pool.site_stopping` only sets a flag (it runs inside a signal handler).
     - A worker whose link closes with that flag up is logged
       `ingest_worker_stopped_with_site` (info), reaped, and not announced
       or started again. One that ended by SIGTERM without the flag gets
       `SITE_STOP_WAIT_S` (2 s) for it, because the two signals land
       together and either can be seen first. Anything else (a crash, SIGKILL,
       SIGTERM with the site staying up: somebody's `kill`) is lost exactly
       as before.
     - Reproduced before and after: the app with `INGEST_WORKERS=1`, SIGTERM
       to the web process and the worker together. Before: both errors 4 s
       into a clean stop. After: one info line. Tests in
       `tests/test_ingest_split.py` (+5, real worker processes); four
       deliberate breakages, each caught.
     - **The restart that loads this is still stopped by the old code**, so
       it logs one last false death; `all`'s gate (no death in the last hour)
       clears an hour after it.
   - **RESUMED (owner, 2026-12-15: "I want to get the cores sorted out").**
     The split had been on hold since 2026-11-23 with the trial left on.
     Worker-side code changed since then only for Kick Highlights and the VOD
     scanner. Both go through `host` (`watchers_of` gained `platform` on all
     three sides: host, Remote, `Ingest.h_watchers`), and no new dashboard
     import exists outside src/dashboard. The split, worker, Kick Highlight,
     stream_cost and loop_profile tests all pass. The owner was given ONE
     command: deploy, then `split_trial.py all`, with
     `|| systemctl restart highlightz` so that a refusal still restarts for
     the deploy, and a success restarts only once. `all`'s own gate
     (`not_ready`) is still what decides whether it goes ahead.


## Sign-in audit (2026-11-21); fixed: signed in looked signed out, and 7-day sign-ins

Owner: "can we do a full audit on the site there has been a lot of sign in bugs
still", then "Fix all 3 please". The audit was read-only first: every sign-in
path read (Twitch, Kick, password, sign out, deletion, the middleware, the
socket), every dashboard screen clicked through in Chromium as admin and Free at
desktop and phone width (no script errors, nothing pans), the suite green, and
a read-only log check run on prod by the owner (counts only; the figures stay
in the chat, the repository is public).

**What the server does is right.** The cookie is Secure, HttpOnly, Lax, and
renewed on every answer; the signing key is set on prod. A session ends only on
Sign out, account deletion, or an account that cannot be found; users.json is
written atomically and only by the web process (INGEST workers never touch it).
Deploys and restarts sign nobody out: the dashboard leaves for /login only on a
real 401. Session-ending socket events are scoped to the account. The 401s in
the log are bots probing for WordPress.

**What was wrong, fixed in this commit:**
1. **/login showed the form to people who were signed in.** A bookmark, a
   home-screen icon, the bar's "Sign in", or Back after signing in (Twitch
   replays its old answer; the callback sends it to /login?error=invalid_state,
   which is common in the log) all looked exactly like being signed out. Signed
   in, /login now redirects to the dashboard (or the `next` target), error or
   not, and is not counted as a login_view. A session whose account was deleted
   goes /login -> / and AuthMiddleware ends it there: no loop (tested).
2. **Every public page's bar said "Sign in" / "Get started" to everybody.**
   Signed in, `site_nav.for_visitor` (through `campaigns_tab(signed_in=)`) swaps
   them for a "Dashboard" button on /tos, /privacy, /cookies, /tutorial (the
   dashboard links there), /compare, /blog and its articles; /promote keeps its
   campaign button and gets a Dashboard link. A test holds that every copy of
   the bar uses the markup the swap looks for.
3. **A sign-in lasted 7 days from the last visit.** Now 30 (`SESSION_DAYS`).
   The log showed this was NOT the main cause (nobody in the 6-8 day column),
   but anyone visiting less than weekly was signed out every time.

Tests: `tests/test_signed_in_stays_signed_in.py` (27); every fix broken on
purpose once, each caught.

**Still open:**
- **Most "signed out" moments in the log come within 10 minutes of a dashboard
  load.** The first check could not tell apart a real sign-out, a different
  person or app on the same address and browser string (every iPhone on one iOS
  version sends the same one), and a dashboard download cut short (nginx logs a
  200 with the bytes it got out). `scripts/signout_check.py` (read-only, counts
  only, streams the logs: millions of lines on a box with no swap) sorts each
  one by what it was and what came next. Its output decides whether anything
  else needs fixing. Tests: `tests/test_signout_check.py`.
- **www.highlightz.app does not resolve** (checked on prod). Anyone typing www
  gets a browser error. Needs a DNS record at DigitalOcean, the certificate
  extended to it, and an nginx redirect to the bare domain: owner's call.
- In-app browsers (TikTok, Instagram) keep their own cookies; the log shows
  very few signed-in visits from them, so not worth a banner today.

## Edited clips show in the Clip Library (2026-11-21)

Owner: "Edited posts dont show up in the clip library we need to make it show
in the clip library". An edit is a render in the uploads library (`source:
"render"`), written by the editor's export (`POST /uploads?source=render`) and
by Autopilot (`runner.py`). The Clip Library listed approved clips only, so an
edit was visible in the Clip Editor's list and the Scheduler and nowhere else.

- **Edited shelf** at the top of the Clip Library (`EditedShelf`,
  `EditedCard`), for accounts that can open the editor (`uploadsOn`; /uploads
  refuses the rest). Every render, newest first, 6 then "Show all". Each card
  plays inline, has Edit (opens it in the Clip Editor through `editorTarget`,
  only when the tab is on) and Download (`?download=1`), and says where it went
  from its Scheduler item (`editStatus`): "Posted to TikTok" (linked to the
  post), "Post failed", "Posting…", "Scheduled <time>", or "In the Scheduler".
- **Realtime:** `useEdits` fetches on mount and on `hz_refetch` (every
  reconnect), and follows the `upload_added` / `upload_removed` events the App
  already forwards as `hz_ws`. The status comes from the App's `queue`, which
  is live already. No new events. Checked in Chromium: an edit saved and then
  deleted from another session appeared and disappeared without a reload.
- Not linked to the source clip's card: editor exports carry no clip id. The
  render's name starts with the clip's ("channel - title-9x16.mp4").

Tests: `tests/test_library_edits.py` (10; the status line run in node).

## Approve and reject on the Live Streams tab (2026-11-23)

Owner: "make it so you can accept or reject clips in the live streams tab"
(the split is ON HOLD at the owner's word: the trial on blueface + coachlim
keeps running as it is; `split_trial.py all` clears its gate an hour after
the last restart and has NOT been run).

The tab's "Recent clips · <channel>" row always drew Approve and Reject on a
waiting clip (RdClip does it for any pending clip), but `StreamsScreen` handed
the cards `()=>{}` for onApprove, onReject and onOpen, so the buttons and the
thumbnail did nothing. Now the App passes the same `approveClip`,
`rejectClip`, `setModalClip` and `onEditClip` as Clip Review, so the two
screens cannot disagree and a decision here leaves Clip Review at once (one
clips state; other tabs follow `clip_updated` / `clip_removed` from the
existing routes). The row lists waiting clips first (newest first), then the
decided ones, 8 in all; "N waiting for you" beside the heading, and "N more
in Clip Review" when more are waiting than it shows. Checked in Chromium with
12 seeded clips: approve 10 -> 9 waiting, reject 9 -> 8, both reflected in a
second tab without a reload and on the server; the clip opens in the player;
phone width does not pan. Tests: `tests/test_streams_tab_review.py` (4).

## Approve and reject are instant (2026-11-23)

Owner: "there is some latency when clicking reject or accept I dont want that
to be the case". The card changed only when `/clips/{id}/approve` or
`/reject` answered, and before answering the server rewrites the whole clip
store (`_save_clips`, on the loop, under `_data_lock`), logs the outcome for
learning and stats, and moves the channel's profile (with the split, a call to
the worker), all on the loop that scores every live channel.

App's `approveClip` / `rejectClip` now change the clips state BEFORE the
request (approved, or removed) and the server's answer confirms it. Refused,
the clip is put back as it was with the reason (403 weekly cap, any other
error, the server not reached); a clip another tab removed meanwhile is not
brought back, and a newer copy that arrived over the socket is kept. No
instant approve when the weekly keep limit is already reached (`libFull`, the
same count the Review meter shows): the server will refuse, and flipping the
card twice is worse than waiting for its sentence. Every screen calls these
two (Clip Review, Live Streams, the player), so all of them are instant.
`clipsRef` holds the clips as last rendered for the put-back. Checked in
Chromium with the server slowed to 1.5 s: the card changed in 0.06-0.08 s; a
refused reject came back with "Could not reject that clip. It is still
waiting for you." Tests: `tests/test_instant_review.py` (6).

NOT changed, and worth measuring before touching: the server's own time for
these routes (`_save_clips` rewrites every clip on each decision). The click no
longer waits for it, but the loop still does the work.

## The holiday sale on the landing page (2026-11-24)

Owner: "promote that we are doing a 50% off deal for the holidays when you use
code CLIPPER at checkout put it all over and make it like holiday themed as
well". `src/dashboard/holiday_sale.py`, applied per request by
`render_landing()`, so it starts and stops with no deploy.

- **Where:** a fixed red ribbon above the nav with a string of twinkling
  lights (the nav is pushed down by `--sale-h`; the nav-height block measures
  ribbon + bar into `--nav-h`, so anchors and the sticky FAQ lead clear both);
  a pill above the headline (hidden on phones); a gift tag hanging on a string
  beside the headline (under the button below 1100px); a "wrapped present"
  card first in Pricing (`id="holiday"`, where every sale link goes) with a
  countdown, a copy button and **Get Pro for $12.50** (`/login?next=pro` ->
  `/billing/checkout?plan=pro`; `pro` and `studio` were added to
  `_AFTER_SIGN_IN`); the first-month price on the Pro and Studio columns
  (`<!--SALE_PLAN_key-->` in `_pricing()`); the FAQ's first question, open;
  "Happy holidays" and a code line in the closing frame; a footer line; snow
  on a canvas in the two black frames (only while on screen, still under
  reduced motion). All divs/asides: still eight sections.
- **Wording is "50% off your first month"** everywhere, never bare "50% off":
  the code is a Stripe coupon with Duration "Once". Prices are the plans' own
  halved (`PLAN_LIMITS`).
- **Settings:** `HOLIDAY_SALE_CODE` (default CLIPPER; empty = off now),
  `HOLIDAY_SALE_PERCENT` (50), `HOLIDAY_SALE_LAST_DAY` (2027-01-01; the sale
  leaves the page at midnight US Pacific after it, and a tab left open removes
  every piece at the same moment). An unreadable date means no sale.
- **The discount itself is Stripe's.** Checkout's code box
  (`allow_promotion_codes`) takes it; nothing about the discount is in our
  code. `scripts/promo_check.py` (read-only) asks Stripe whether the code is
  active, 50%, "once", covers both plans' products and has not run out or
  expired. Not run against live Stripe from here.
- Realtime: the landing page is not the app (no socket); the end-of-sale
  removal in the open tab is the only live part and is driven by the clock.

Tests: `tests/test_holiday_sale.py` (33). Browser: 1440, 1180, 768, 390, 360,
no overflow and no console errors; copy button puts CLIPPER on the clipboard;
clock ticks; at the end time the page went back to exactly its old self.

## Studio is yearly, same $250 (2026-11-24)

Owner: "change the 250$ one to be a yearly subscription now too instead so lets
make the changes for that as well but keep the same price". Studio: $250 a
YEAR for new subscribers. Pro stays $25 a month.

- **One switch, written with the price.** `STUDIO_INTERVAL` (default `month`)
  is what every page reads (`plans.period()` / `plans.price_text()`).
  `scripts/setup_studio_yearly.py` (run on the server; `--check` first if
  wanted) finds or makes the $250-a-year price on the Studio product, then in
  ONE .env write sets `STRIPE_PRICE_ID_STUDIO=<yearly>`, `STUDIO_INTERVAL=year`
  and `STRIPE_PRICE_ID_STUDIO_MONTHLY=<the old monthly>`, and points every
  portal configuration that switches plans at Pro monthly + Studio yearly.
  Refuses with NOTHING WAS CHANGED. Until it runs, the site still says (and
  bills) Studio monthly, so the words and the charge never disagree.
- **Guard:** while Studio is yearly, Checkout and the in-place switch ask
  Stripe (hourly cache, off the loop) that Studio's price really bills yearly;
  if not, `/billing/paywall?unavailable=studio` and `plan_price_wrong_period`
  in the log. Monthly plans are never asked. A Stripe read error does not
  block a sale.
- **Studio monthly subscribers keep it** (`plan_for_price` maps
  `STRIPE_PRICE_ID_STUDIO_MONTHLY` to studio, like Starter). Nobody's
  subscription is touched. The script prints how many there are. The switch
  page shows them what they really pay (`_billed_every`, from
  `stripe_price_id` on the account).
- **Switching month <-> year:** Stripe restarts the period on the day of the
  switch (`always_invoice`): Pro -> Studio is charged a year today less the
  unused Pro month; Studio -> Pro turns the unused year into account credit.
  `/billing/change` says exactly that.
- **Where the period shows:** pricing columns ("per year"), FAQ, Terms 4,
  paywall (/yr), the switch page, llms.txt and llms-full, the landing JSON-LD
  (rewritten at import from its one literal), compare and tutorial tables
  (built at import), the stream-limit and idle refusals, the queue-full
  notice (`next_price_text`), Settings rows (`/me.prices`, in refetchAll via
  /me; `next_plan.price_text`). MRR counts a year as a twelfth
  (`billed_monthly` fallback; Stripe's own figure already did).
- **Holiday sale:** CLIPPER is a "once" coupon, so on yearly Studio it is 50%
  off the first YEAR ($125). The sale copy says so ("first payment"; "Studio
  $125 for your first year"). If it should be Pro-only, restrict the coupon
  to the Pro product in Stripe and say so here.

Tests: `tests/test_studio_yearly.py` (27). Browser: pricing at 1440 and 360
in yearly mode, no overflow, ribbon one line.

## CLIPPER works on Pro only (2026-11-24)

Owner: "make CLIPPER work on Pro only". (Replaces the last bullet of the
Studio-yearly section: Studio is no longer in the sale.)

- **The page:** `HOLIDAY_SALE_PLANS` (default `pro`) is which plans the sale
  names. It now says "50% off your first month of Pro", the phone ribbon
  "Pro: 50% off first month", the card and FAQ add "The code is for Pro only;
  Studio is not part of the sale.", and Studio's column has no sale price.
  `pro,studio` puts Studio back in (its first YEAR, once yearly).
- **Stripe:** a coupon cannot be narrowed after it is made, so
  `scripts/promo_restrict.py` (`--check` first if wanted) makes a new coupon
  like the old one but for the Pro product only, switches the old CLIPPER
  promotion code off and gives the new coupon the code CLIPPER, carrying over
  its expiry, first-order rule, minimum and what is left of a redemption
  limit. Refuses with NOTHING WAS CHANGED; if the new code fails it switches
  the old one back on (and says loudly if even that fails). Re-running when
  it is already Pro only does nothing. Handles both Stripe API shapes for a
  promotion code's coupon (`promotion.coupon` and the older `coupon`).
- `scripts/promo_check.py` now also fails a code that works on Studio.
- **Checkout:** a pre-applied offer code Stripe refuses for the plan (a
  personal or bulk CLIPPER offer naming Studio) now opens the ordinary
  Checkout with the code box instead of an error (`offer_code_refused_at_checkout`).

Tests: `tests/test_promo_pro_only.py` (16).

## Site audit, all five findings fixed (2026-11-24)

Owner: "lets run an audit on the site", then "fix all".

1. **Looking sets no cookie.** The landing and sign-in pages used to write a
   session cookie on every visitor (the funnel journal), against the Cookie
   Policy's "strictly necessary". Now `landing` and `login_view` are counted
   with nothing written; the journal starts at the click out to Twitch. Staff
   are kept out of the counts by `hz_staff`, set by the response to a staff
   sign-in (both OAuth callbacks and the password form) and checked before
   counting those two steps. A staff browser never seen before is counted
   once, on its first visit; from then on never. Cookie Policy: the session
   row says when it is set, new rows for `hz_staff` and `hz_sale_hidden`;
   all three documents dated November 24, 2026.
2. **Free asks for nothing refused.** The upload screen and Clip Library no
   longer GET `/uploads` (or the edits list) on a plan without uploads: one
   403 on every load, gone.
3. **Sign-out is a POST.** GET `/logout` shows "Sign out of Highlightz?" with
   a POST button (signed out: straight to /login). The portal's sign-out link
   is a form now; the dashboard and admin buttons already POSTed.
4. **The sale reaches signed-in accounts.** `/me.sale` (`holiday_sale.for_app`):
   the sale for anyone not already paying (staff always, to check it), None
   otherwise or after it ends. The dashboard shows a dismissable strip over
   every screen (copy code, See plans; dismissed per code in
   `localStorage hz_sale_hidden`) and a line under each "Upgrade to Pro". It
   hides itself at `ends_ms` in an open tab; /me is in refetchAll. The plans
   page (`/billing/paywall`) has a line above the plans and the first
   payment's price on each plan in the sale.
5. **The dashboard is compiled ahead of time.** Every load used to download
   Babel (about 3 MB) and compile the JSX in the browser, about five seconds.
   `scripts/build_dashboard.js` compiles the JSX in `aurora_html.py` with the
   same Babel and settings to `src/dashboard/static/dashboard.js`, stamped
   with the sha256 of the JSX it came from. `src/dashboard/bundle.py` serves
   the page with that file in place of Babel ONLY when the stamp matches the
   JSX now; otherwise it serves the page as before (compiling in the browser)
   and logs `dashboard_bundle_stale`. So a forgotten rebuild is slow, never
   wrong. **After any JSX change: `node scripts/build_dashboard.js` and commit
   the file** (the test fails until you do). Start-up went from about 5 s to
   under 0.3 s in the browser checks.

Tests: `tests/test_audit_nov24.py`, the three journal tests in
`tests/test_funnel.py` rewritten for the new rule. Browser: every screen for
Pro, Free and staff at 390 and 1440, no console errors, no failed requests.

## Dashboard: Campaigns and Promote are one tab, the Marketplace (2026-12-08)

Owner: "combine the campaign and promote pages and call it marketplace instead".

- One nav item, `marketplace` ("Marketplace", trophy), shown to an account
  that can use either half (`canCampaignsFor` or `canPromoteFor`). One HEAD
  entry. Inside, `MarketTabs` switches between Campaigns and "Promote your
  stream" ("Promote" on a phone), shown only when the account can use both;
  `mTab` falls back to the half it can use.
- `goMarket(tab)` is the one way in, used by every link that named either old
  screen: `?view=campaigns` (landing "Browse the campaigns"), `?view=promote`
  (the /promote sign-up, Stripe's return), announcements' "See the campaign",
  "See it in the Marketplace" on a published request. A tab saved on the old
  `campaigns`/`promote` routes reloads into the Marketplace. Only the section
  survives a reload (the editor rule in `test_iphone_black_screen.py`), so a
  reload opens on Campaigns.
- Words: "See it in the Marketplace", "Live in the Marketplace until",
  "open it in the Marketplace and press Join", the AI brief's "open the
  Marketplace and join one", /promote's "listed in the Marketplace inside
  Highlightz". The public site's "Campaigns" link (to /promote) is unchanged.
- Held by `tests/test_marketplace_tab.py`.

## Campaigns marketplace: Reach's live campaigns under ours (2026-12-08)

Owner: "is there a way we can show people in the clipping marketplace current
clipping campaigns that are going on in reach so people can clip them".

- Reach has no feed or API, but lists its live campaigns on two public pages.
  `scripts/reach_campaigns_check.py`, run on production, showed both answer the
  server (200, signed out: the list is the same for everyone, joining one
  changes nothing): reachclipping.com/campaigns (Vercel; per campaign: Live,
  streamer or brand, title, an "MVR" figure, budget) and
  reachclipping.whop.site/campaigns (Cloudflare; per campaign: title, pay per
  1,000 views or "Prize pool", budget used, link to its Content Rewards page).
- `src/campaigns/reach.py` reads both every 30 minutes
  (`reach_campaigns_task`, started in `src/main.py`), keeps Reach's live ones,
  adds the pay and paid-out figure from the storefront by title, saves to
  `reach_campaigns.json` for restarts, and broadcasts
  `reach_campaigns_changed` (everyone) when the list changes. A read that
  parses to nothing keeps the last good list; a list older than 6 hours is not
  shown, so an ended campaign is never advertised. Failures log at INFO
  (`reach_campaigns_fetch` / `reach_campaigns_empty`): an outside site being
  down must not email the owner. Links only to reachclipping.com or
  contentrewards.com, without query strings. "MVR" is not shown: nothing
  published says what it stands for.
- `GET /campaigns/reach` (same access as the marketplace, declared before
  `/campaigns/{campaign_id}`). The Campaigns tab shows "Paying now on Reach"
  under our own campaigns (Live and Live & upcoming filters): title, budget or
  pool, pay, paid out, streamer, "Join on Reach" in a new tab, and a link to
  the money guide. In `refetchAll`, and re-read on the event.
- If the section goes empty on production: `journalctl -u highlightz | grep
  reach_campaigns` says whether the pages stopped answering or changed shape;
  the check script shows the new shape.
- Then "add a button under them for people to queue up the correct streamer
  connected to the campaign". Reach's list names a streamer or a brand, not a
  channel, and a name search would give "CORE" to whoever owns twitch.tv/core.
  So each campaign's own page is read (once, then weekly; its Content Rewards
  page if Reach's names nobody) for the Twitch and Kick channels it links
  (`channels_in`). A channel linked from most pages is the site's own and is
  dropped; Reach's and Content Rewards' own handles always are; at most three,
  the ones named in the campaign first. The card's **Watch <channel>** adds it
  through the dashboard's normal `addStream` (plan limits, opt-outs, the wake),
  then reads **Watching**. A campaign with no channel (brands) offers **Find
  <name>**: Live Streams with the name typed into the add box and the search
  open, for the user to pick. `scripts/reach_campaigns_check.py channels`
  prints, read-only, the button each live campaign gets on production.
- **Production check, same day:** 34 live campaigns; every match from Reach's
  own pages was right (yugi2x, clix, jasontheween, silky, lacy, pilat, arky,
  yourragegaming, laurenhamdenn, threadguy, jshock9nine, yusuf7n), but kick/tjr
  was on 12 cards: Content Rewards' campaign pages (the fallback) carry a
  promotion for TJR's $100,000 campaign. Fix (`related`): a channel is offered
  only if its login holds the campaign's streamer name or a word of its title,
  or sits inside one. Every right match above passes; tjr stays on TJR's own
  campaign only; the rest get "Find <name>". Reach's own campaign ("REACH")
  gets no Find button. Held by the PROD rows in `tests/test_reach_campaigns.py`.
- **Pictures** ("they all have pictures on the site is it possible to get those
  pictures?"): the card's picture from Reach's list (the widest image in the
  card, not an avatar or logo), else the campaign page's own share image
  (og:image, which sites publish for link previews), unless that image is on
  most pages (the site's default). https only. Shown as the card's header like
  our own campaigns, loaded by the browser straight from Reach with
  `referrerPolicy="no-referrer"`, never copied to our server; a failed picture
  falls back to the plain header. Pages cached before pictures were kept are
  read once more for them. `scripts/reach_campaigns_check.py channels` prints
  each campaign's picture too. Production run: all 34 campaigns have their own picture
  (Reach's R2 storage).
- **Kick streamers go to the Kick side** ("some of the streamers stream on kick
  so make sure that redirects the user correctly to the kick side of the site").
  Live Streams lists only the side you are on, so a Kick channel added from the
  Twitch side was added out of sight. Watch now (`watchChannel` in the App):
  adds the channel if it is not watched yet (through `addStream`, which now
  returns whether it worked; a refused add goes nowhere), switches to the
  channel's side with the usual platform sweep, and opens Live Streams with it
  selected (`focus` on StreamsScreen). "Watching <channel>" opens it the same
  way. Find stays on the side you are on (no channel is known for it).
- Then: "make it known on the top that people have to join these campaigns on
  reach and then view the rules because each one has different rules and
  regulations. Make the highlightz campaign shiny and pop more. Also can we
  make it so that everyday or certain amount of time we check the current
  campaigns and update them."
  - A line heads the Reach section (`.rch-note`). First a highlighted box;
    the owner then: "That warning is too big I need it to be a small
    disclaimer ... dont highlight it or anything". Now one small muted line:
    "Make sure to check each campaign's rules on Reach before you post to it."
    The card link reads "Rules & join on Reach".
  - Highlightz's own campaign cards (`.cmp-card.hz`): the Highlight purple,
    a gradient edge and glow that hold still, and a shimmering, twinkling
    "Highlightz" badge (the VOD Highlight rows' rule: animate the badge, never
    the card; still under reduced motion).
  - The list was already read every 30 minutes (new campaigns in, ended ones
    out, budgets and payouts current). Each campaign's own page (its streamer,
    its picture) is now read daily instead of weekly (`CHANNEL_TTL_S`).

## Landing page: the guides in big letters (2026-12-08)

Owner: "advertise the blog page on the landing page use key words like 'how to
make money clipping' and 'how we compare to others' in big letters around the
landing page so more people see it".

- Both phrases are the links' own text (what search engines read as the
  target's topic), in four places, all inside existing sections because the
  page is held at eight (`test_landing_not_a_template.py`):
  - under the first button (`.proof-guides`), a row of the two links;
  - under the big figures (`.guides`), the two as poster-size lines (up to
    96px) with "Every clipping guide on the blog" under them;
  - under the plans (`.guide-price`), "How we compare to others";
  - at the close, under the last buttons (`.end-guides`), the row again.
- "How to make money clipping" goes to `/blog/how-clippers-make-money`; "How we
  compare to others" to `/compare`.
- The FAQ answers both searches ("How do clippers make money?", "How does
  Highlightz compare to other clipping tools?"), so the FAQ schema built from
  that markup carries them too.
- Held by `tests/test_landing_guides.py`. Checked on desktop and phone: no
  sideways scroll, no console errors.

## Clip Editor: the whole video downloaded once, seeks are local (2026-12-08)

After the storyboard shipped the owner sent a screenshot of its blurry frame
under "Loading the video..." with "still taking too long to load". The
storyboard covered the wait; it did not remove it: every seek on the server's
copy is a new byte-range request and a wait on the network.

- The editor now downloads the whole file once in the background, starting
  after the first frame shows (`edFetchWhole` in `aurora_html.py`), and
  switches the hidden `<video>` to that copy (a `blob:` URL). From then on a
  seek is only a decode. A label by the clock shows "Instant editing in a
  moment · N%" while it downloads; the server's copy keeps working meanwhile.
- The switch keeps everything: the cut, the hook, the playhead. `onMeta` does
  nothing during it (it would reset the trim), nothing is painted until the
  local copy shows the same frame, seeks made meanwhile queue, and a playing
  preview carries on from the same spot. A local copy that will not play goes
  back to the server's copy, at the same spot.
- Limits: 700 MB, or 160 MB on a phone / a device under 4 GB / Data Saver
  (those stay on the server copy for bigger files). Read in pieces folded into
  Blobs every 8 MB, so memory never holds it twice.
- Then the owner: "it still takes a long time to download". Their run of
  `scripts/editor_speed_check.py` showed an idle server with CPUs to spare and
  small editor videos (30-52 MB, a 3-minute one at about 2.3 Mbps), so a
  server-made smaller editing copy would save about half at most: the time is
  the transfer. So a video is now downloaded at most once:
  - **Uploaded from this tab:** the server stores the exact bytes
    (`save_stream`), so the editor plays the user's own File. No download.
    (A test fails if `save_stream` ever starts rewriting files.)
  - **Kept in the browser:** a downloaded or uploaded video goes into Cache
    Storage (`hz-editor-videos-v1`, index in localStorage `hz_ed_videos`),
    oldest out past 2 GB (400 MB on phones). Reopening it, even after a reload
    or another day, needs no download. Removed when the upload is deleted;
    everything cleared on sign-out and on account deletion.
  - **First download:** 8 MB byte ranges, three at a time (faster than one
    stream on many connections), one retry per piece; a server that ignores
    Range still works as one stream.
  - Measured locally: upload then edit, no download and the editor on the
    File at once; reopen after a reload, from the store with zero range
    requests; a fresh browser on a 200 Mbps line, 184 MB in 11 s in 22 pieces,
    three at once. `fetch()` of a `blob:` URL is refused by the page's CSP
    (connect-src), which is why the export reads the Blob directly.
- Then a screenshot and "Still seeing this loading video problem as soon as I
  start trimming the video". The download starts as the editor opens, which
  is when trimming starts, and its three pieces took the line from the seek
  being waited on. Measured on a throttled 25 Mbps line: the exact frame
  after a trim drag 0.6-1.3 s with no download running, 1.8-3.5 s with the
  download running. Now:
  - **Seeks first.** While a seek is out or a bar is held, the pieces in
    flight are dropped (aborted, which frees the line at once; pausing the
    reader does not) and resume from the byte they reached after 300 ms with
    no seek (`ED_CALM_MS`). Same run: 0.6-1.35 s with the download running.
  - **No "Loading the video..." pill over a storyboard frame**: the stage
    already shows the moment. The pill still shows when nothing stands in.
  - **A report per step**: `POST /editor-stat` logs `editor_local` at INFO
    (not warning: repeating warnings email the owner) with how the copy came
    (upload / tab / store / download / none / closed), size, seconds, MB/s,
    time spent giving way to seeks, the switch's ms, or a play error. To see
    what a browser did: `journalctl -u highlightz --since "30 min ago" | grep editor_local`.
- The CSP gained `media-src 'self' blob:` (a blob video was refused). The
  export reads its audio from the downloaded Blob, so an export no longer
  downloads the whole file again.
- Measured in Chromium, 100 Mbps / 60 ms line, 184 MB file: the exact frame
  after a click 0.2-0.5 s from the server, about 0.1 s from the local copy; a
  held drag or the hook 30-70 ms; an export afterwards had the source's sound
  (same loudness) and fetched nothing from the server.

## Clip Editor timeline: hook row, three looks, storyboard scrub preview (2026-12-08)

Owner: hard to grab the hook, hard to tell trimming from moving the hook from
moving the playhead, and "you have to wait so long for the video to load each
time you try to move the hook or ... any of the other bars".

- **The wait.** Every drag set `video.currentTime`, and the stage only changed
  once the browser had fetched and decoded that spot of a big file. Now the
  playhead and clock follow the finger at once (`targetRef`), and when a seek has
  been pending for more than `SB_AFTER_MS` (120 ms) the stage paints a small frame
  from a storyboard instead, with the crop, blur bars and captions applied, until
  the real frame lands. The storyboard is `GET /uploads/{id}/storyboard`
  (`src/uploads/storyboard.py`): keyframes only (`-skip_frame nokey`), 160 px
  tiles, 10x10 JPEG sheets as data URLs, at most 1200 frames, cached beside the
  upload as `<file>.storyboard.json` and deleted with it. Owner-scoped like the
  thumbs. Exports never use it (`L.busy` turns it off).
- **Three looks.** The hook has its own dashed pink row under the filmstrip:
  press anywhere in it to place the hook there, drag the block to move it, drag
  its right edge for the length. Trim handles stay on the filmstrip; the
  playhead is a white line with a knob on top. A legend above the strip names all
  three, and while dragging it says what is moving and where ("Trimming the
  start · 0:12.4", "Moving the hook · 1:36.0 – 1:44.0", "Playhead · 2:25.5").
- **Grabbing.** Presses are decided by row and distance (`HANDLE_GRAB_PX` 18,
  `HOOK_EDGE_PX` 14), not by which element is on top, so a handle under the
  playhead can still be grabbed. The cursor shows what a press will take.
- Measured on a 3-minute 8 Mbps file over a throttled 12 Mbps / 80 ms line: the
  stage shows the dragged-to moment 2-5 ms after a drag stops (was 0.7 s for the
  hook, and over 12 s for a held playhead drag). Checked on a phone: tapping the
  hook row places the hook; no sideways scroll.

## Clip Editor speed: filmstrip, nginx buffering, browser cache (2026-12-08)

Owner: "the editor still works slow is there any way to make it so its faster
for the user". Measured on a 3-minute 720p60 file at 25 Mbps / 60 ms: first
frame 0.55 s, seeks 0.15-0.7 s, 60 fps playback, app range responses 2-5 ms.
So the editor itself is quick on a good line; what was slow or wasteful:
- **Filmstrip** 4.2 s: sixteen exact seeks, each decoding a whole GOP. Now
  keyframe-only (`-skip_frame nokey -noaccurate_seek`), four at a time, with an
  exact retry for a tile that comes back empty: 0.6 s (`src/uploads/thumbs.py`).
- **nginx buffering (unverified on prod).** Each seek is an open-ended range
  ("bytes=N-"); nginx's default `proxy_buffering on` pulls the rest of the file
  from the app into a temp file per request. `/uploads/{id}/file` now sends
  `X-Accel-Buffering: no`, which nginx honours per response. Confirm with
  `sudo venv/bin/python scripts/editor_speed_check.py` (read-only: load,
  nginx buffering lines, and the newest big videos' bitrate / keyframe spacing /
  index position, no names).
- **Reopening a clip** downloaded it again: the file now carries
  `Cache-Control: private, max-age=86400` (an upload never changes under its id).

Next lever if it is still slow (not built): a light preview copy for long or
high-bitrate files (540p, keyframe every second), used for scrubbing while the
export still reads the original. It costs server CPU per file, so the check
above should come first.

## Clip Editor on big videos: trim handles grab, the stage never goes black (2026-12-08)

Owner, on a 3-minute 1280x720 clip: "I went to trim the video and it would not
move and then I changed the aspect ratio and everything went black ... it
eventually worked but I need this to work faster and not bug for the user".

Reproduced in Chromium with a 3-minute file over a throttled connection. Not a
server problem: `/uploads/{id}/file` answers byte ranges (206). Two editor bugs:
- **Handles.** On open the playhead (z-index 3) sat on the start handle (2), and
  the end handle hung half outside the strip, clipped by its overflow: a press
  scrubbed instead of trimming. Now the timeline takes a handle by distance
  (`HANDLE_GRAB_PX`, 18 px from its bar, keeping where the finger took hold),
  and the bars sit just inside their cut points, whole.
- **Black stage.** React rewrote the canvas's width/height on a shape change,
  which clears it, and with the video still fetching the part the playhead had
  moved to there was nothing to repaint from. The paint loop owns the size now
  and keeps the last picture through a resize while no frame is ready, and a
  "Loading the video..." pill shows (after 300 ms) until one is.

Tests: `tests/test_editor_trim_big_video.py`.

## AI search and web search: the guides and the case for Highlightz (2026-12-08)

Owner: "make sure all of this is visible to ai searches and also comes up on
web searches as well to help make us more known to people".

**Checked on production first (read-only):** robots.txt allows every crawler;
GPTBot, OAI-SearchBot, ClaudeBot, PerplexityBot, Googlebot, bingbot, Applebot and
meta-externalagent all get 200 on the guide, the platform guide and /compare;
the sitemap lists every blog page; pages are server-rendered. No
google-site-verification or msvalidate meta tag is served, so Search Console,
if set up, was verified by DNS (unknown; owner-only, see the 2026-10-27 note).

**What was missing, now fixed:**
- `/llms.txt` named "the five main clipping marketplaces". Its Pages list now
  carries every guide by title and search description (generated from
  `blog_content.articles()`), a "Why clippers choose Highlightz" section from
  `compare_content._why_points()`, and the Clip Editor's hook / Blur Bars /
  captions (captions only while `CAPTIONS_ENABLED`).
- `/llms-full.txt` carried one guide of six. It now carries every guide in full
  (`blog_html.article_markdown`, the same content the pages render: places to
  earn, the tips, every platform profile with its eight requirements, ours while
  campaigns are open, sources, picture links) and the compare page's reasons.
- Guide structured data (BlogPosting): `image` lists the guide's own pictures,
  `keywords` (`blog_content.KEYWORDS`), and `mentions` names Highlightz
  Campaigns and the six platforms as organisations on the two platform guides.
- /compare structured data: our SoftwareApplication carries `url` and a
  `featureList` of the reasons; the page's FAQ is also published as FAQPage.
- Nothing else to do for Bing / Copilot / ChatGPT search: IndexNow resubmits the
  changed pages two minutes after the deploy (their lastmod moves).

Tests: `tests/test_ai_search.py`.

## Blog: Highlightz Campaigns beside the six platforms (2026-12-08)

Owner, on the platform tiles: "add our marketplace to this as well". While
`CAMPAIGNS_ENABLED` is on, `blog_content.campaigns_platform()` puts Highlightz
Campaigns across the top of the tiles (a full-width tile, so the six keep two
even rows under it, with our logo and a "Free to join" badge) on /blog and in
the platform guide, and gives it a profile first in the guide answering the same
eight questions as the others (no minimum views, no fees for clippers, paid when
winners are confirmed, and so on). It is not in `PLATFORMS` and carries no fit
rating, and the intro says so ("it is ours"). Closed campaigns: nothing shows.
Tests: two in `tests/test_blog_tips.py`.

## /compare: "Why clippers choose Highlightz", and our card circled (2026-12-08)

Owner: "on the compare page write why people should choose highlightz and
circle highlightz as the best option on the top where it compares all 3".

- **The circle:** the Highlightz price card at the top has a hand-drawn-looking
  ember ring (a `::before` drawn outside the card, slightly rotated, so the three
  cards keep sharing their subgrid rows) and a "Best pick for clippers" badge on
  it. Opus Clip and Eklipse are unchanged.
- **The reasons** (`compare_content.WHY_US`, rendered right under the cards):
  catches the moment live; watches channels that are not yours (counts from the
  plans); nothing to run out of; costs less (only while Pro is under Eklipse's
  $24.99); the Clip Editor (only while it is out); Highlight clips (no word on
  how they are found); campaigns (only while `CAMPAIGNS_ENABLED`); free to
  start, no watermark.
- The page's "Where they beat us" section stays: it is what makes the rest
  believable.

Tests: four in `tests/test_compare.py`. Browser: 1440, 1000 and phone width,
no sideways scroll.

## Blog: the money guide got the clipping tips; Reach added; /compare caught up (2026-12-08)

Owner: "add a clipping tips part in the blog. Make this combined with the how
to make money part ... find some other sites you can use to make money
clipping and mention ours as a place to earn at ... Reach ... Also update the
compare page as well", with the tips to cover: the hook, the blurred
background, captions (each with a screenshot from our editor), covers, the
caption and hashtags, how each app's algorithm works, when to post, how many,
and the tools (our editor, CapCut, DaVinci Resolve, the apps' own).

- **`/blog/how-clippers-make-money`** (same URL, so links and search keep
  working) is now "How to make money clipping in 2026: where to get paid, and
  clips that get views". Order: where to get paid (Highlightz Campaigns first
  while campaigns are open, then Reach, Content Rewards, Vyro, Clipify,
  Ssemble, Vues, and Clipping.net / Promote.fun / Elev8or as newer ones), the
  pay chart and the four routes as before, then the tips: open on a hook,
  blurred background, captions, cover/caption/hashtags, how TikTok / Shorts /
  Reels decide, when to post (Buffer, Sprout Social, Metricool), how many, and
  what to edit with. Checked and `dateModified` 8 December 2026.
- **Editor lines are `("shipped", block, block)`** (new block kind in
  `blog_html._block`): the Clip Editor is described and pictured only while
  `compare_content._shipped()` is true, the blog's rule 5.
- **The three screenshots** (`static/blog/editor-hook.webp`,
  `editor-blur-bars.webp`, `editor-captions.webp`) are the real editor, signed
  in as an ordinary Pro user, with footage made for them: a made-up game and a
  cartoon streamer ("nova"), so nobody's real stream is shown. Captions were
  supplied to the page for the shot. To redo them, the same way: a local
  server, any clip uploaded, Playwright on the editor at 1440x900, scale 2.
  `SHOTS` entries are now (path under static/, alt, width, height).
- **Reach** is Reach Clipping (reachclipping.com), a sixth platform profile,
  fit Strong (mostly streamer pools: Kai Cenat, Lacy, Clix, Silky, YourRAGE),
  10% kept from payouts, runs on Content Rewards' system. Not ReachCat
  (reach.cat), a different company; the profile says so. **"Whop Content
  Rewards" is now "Content Rewards"** (its own company since 2025, own app at
  contentrewards.com since August 2026; 10% creator fee per its Creator Terms).
  Slug stays `whop`. Profiles carry their own `checked` date now.
- **Sources:** as before, the dev box cannot open these sites, so facts came
  through search on 8 December 2026: platforms' own pages where search showed
  their text, otherwise independent guides. Every claim is linked on the page.
  Re-check Reach's pages before any big push.
- **/compare:** the headline and the FAQ said "Pro is $25" as literals. They
  are now worked out from the real price ($15 on production: "Pro is $15.
  Eklipse Premium is $24.99. And Pro watches channels that are not yours"), our
  Pro and Studio cards say "Down from $25/mo" / "Down from $250/yr", the
  channel cell is the plans' 10-30 (it said "3-10"), Eklipse's free plan is
  "preview only since June 2026" (its own blog), Opus Clip's yearly price is
  left to their page (two figures reported), the editor row names the hook,
  Blur Bars and Cam + Game, VODs are Twitch and Kick, and "where they beat us"
  no longer says we give no edit once the editor is out. Opus and Eklipse cards
  show "checked 8 December 2026".

Tests: `tests/test_blog_tips.py` (new), `tests/test_blog.py` (six platforms,
pictures by path and shape), three new checks in `tests/test_compare.py`,
`tests/test_studio_yearly.py` reads the FAQ through its function. Browser: the
guide, the platform guide, /blog and /compare at 1440 and phone width, no
sideways scroll, every picture loads.

## The Clip Editor has a hook again, for every style (2026-12-08)

Owner: "the hook part is gone in the editor. I want people to be able to
select a moment during the video they can show in the beginning to grab the
viewers attention make it so they can set a hook and have it played at the
beginning." (The 2026-09-28 removal was of the Auto Edit-only picker; the
owner has now asked for it back. Autopilot and the clip popup stay fully
automatic: no picker there.)

- **What the user does:** in the editor's side panel, under Style, the
  **Hook** section: play the video, press **Hook here** (or `H`) at the
  moment. The hook lands a second early so the build-up is in it, 8 s long
  by default (5 / 8 / 10 s buttons). A pink HOOK box appears on the timeline:
  drag it to move it, drag its right edge to change the length. **Play hook**
  plays the finished video from the top. **Remove** takes it away.
- **What the video is:** the hook first, then the cut (in-point to
  out-point), as pieces played back to back (`editSegments` in
  `aurora_html.py`). The hook can come from anywhere in the clip. At the join
  the cut opens on a zoom punch with a whoosh, its title already up. The
  preview plays it the same way and loops hook, cut, hook.
- **Export:** both paths render the pieces. The fast (WebCodecs) path encodes
  each piece with its frames stamped at the piece's place in the file, with a
  keyframe at the join; the audio is rendered offline per piece. The recorder
  fallback pauses the recorder across the seek. The Export button, the
  progress and the Scheduler's length include the hook.
- **Auto Edit style:** sends the hook (`{start, end}`, 5-10 s, the server's
  own rule in `src/autopilot/plan.py`) with "Make auto-edit"; nothing is sent
  when none is set, so one press still makes the edit.
- Also fixed: editor times printed one tenth low for some values (22.4 showed
  as 22.3, floating point in `edTime`).

Verified in Chromium against a local server, with a source whose colour
encodes its time: hook 14.4-22.4 s and cut 2-9 s exported to 15.0 s with the
hook's frames first and the cut's after the join, sound on both sides. The
recorder fallback gave the same order, and Auto Edit posted the hook. Tests:
`tests/test_editor_hook.py` (runs the piece helpers in node);
`tests/test_auto_edit.py`'s old "no hook picker" test now pins the new rule.

## Kick VODs can be scanned (2026-12-08)

Owner: "can we make it so you can scan kick vods". Probed from production
first (`scripts/kick_vod_probe.py`, read-only): Kick's site gives a channel's
past broadcasts at `/api/v2/channels/<slug>/videos` (start_time UTC, duration
in MILLISECONDS, channel_id, `video.uuid` = the id in kick.com/<slug>/videos/
<uuid>; `source` empty and `/api/v1/video/<uuid>` 405, so no VOD video and no
audio), chat replay at `/api/v2/channels/<channel_id>/messages?start_time=`
(about 5 s per request), and clips tagged with `livestream_id` (placement not
given: a clip is placed by when it was made, so clips cut from the VOD after
the stream are left out).

- `src/vod/kick_vod.py`: `parse_kick_vod`, `fetch_kick_vod_info`,
  `fetch_kick_vod_chat` (3 workers over the VOD, de-duplicated by message id,
  continues from the last message when an answer stops short, paced to
  REQUESTS_PER_SECOND = 6 across the scan, stops with a sentence after 3
  refusals: this box watches live Kick channels through the same site, and a
  scan must never get it blocked), `kick_vod_clips`.
- `run_vod_analysis(..., platform="kick")`: same scoring, ranking, top-up and
  Highlights; no audio pass; moments are `platform: kick`, no embed, linked
  to the VOD page (`platform_url` / `vod_url`; a timestamp address on Kick was
  not verified, so the window says the time). A placed viewer clip becomes a
  Kick Highlight (`_as_kick_highlight`: kick_clip_id + kick_video_url,
  fetched on demand, so downloadable / editable / postable).
- `/vod/analyze` tries the Kick link first; the videoless-Kick sweep leaves
  `is_vod_moment` alone; the VOD screen takes either link and says a Kick
  scan takes a few minutes; the clip window says "At 1h2m in the VOD" with
  "Open the VOD on Kick".
- A 3-hour Kick VOD is about 2,200 chat requests: ~15 minutes at the pace.
- **Pace, measured (same day):** the first real scan (tjr, 85 min) at 6 a
  second sustained was refused and stopped after 3 refusals.
  `scripts/kick_chat_pace_check.py` then got 10/10 answers at 1, 2 and 4 a
  second, so the limit is volume over time, not bursts. Now: START_RATE 2.5 a
  second, halved on each 403/429 (FLOOR_RATE 0.5), the same window asked
  again after a 10-60 s wait, a step back up after 25 answers; it stops only
  after 15 refusals in a scan or 4 in a row at the floor. Each refusal is
  logged as `kick_vod_chat_refused` with the rate it dropped to.
- **Kick's newer page addresses** (owner's link, same day: "it said it did
  not find the VOD"): kick.com/tjr/videos/01a2532b-5b00-747a-... is a
  version-7 id that is NOT in the channel's video list (which still carries
  the old v4 `video.uuid`s; `?page=2` returns the same 16 rows, and both
  single-video addresses answer 405/404). A v7 id's first 48 bits are Unix
  milliseconds, and this one's (2026-12-08 01:01:20) is the latest
  broadcast's `start_time` to the second, so `fetch_kick_vod_info` matches a
  v7 link to the broadcast that started within 2 minutes of it
  (`_uuid7_time`). Checked with `scripts/kick_vod_check.py <link>`
  (read-only).

Tests: `tests/test_kick_vod.py`; the info-keys contract test now covers both
fetches.

## VOD scanner brought up to date: Highlight clips that work (2026-12-08)

Owner: "make sure the VOD scanner is up to date with all the changes we have
made including the highlight clips we have done so people can use it and get
good results". Audit of `src/vod/analyzer.py`: its scoring is the live
formula (`scoring.*`, CHAT_WEIGHTS, multi-signal bonus, clip-it floor, audio
weight pinned by a test), so nothing there was stale. Two real gaps, fixed:

- **The viewer-clip lookup missed most VODs' clips.** Helix Get Clips with no
  dates returns the channel's ALL-TIME most-viewed clips; the 500 read were
  old favourites, so on a channel with history the scanned VOD's clips were
  rarely among them. `get_clips_for_vod(..., started_at=)` now asks from the
  VOD's `created_at` (from `fetch_vod_info`) to now, which also catches clips
  viewers cut from the VOD afterwards.
- **A viewer-clipped moment was a VOD timestamp, not a clip.** No clip id, so
  no Download / Edit / Post, while every live Highlight has them; and not
  `suggested`, so rejecting one ran `record_clip(approved=False)` on the live
  profile for a moment the formula never picked. `analyzer._as_highlight`
  makes it the Twitch clip: `twitch_clip_id`, clip `twitch_url` / `embed_url`
  / thumbnail / duration, `suggested=True` (Highlight badge, Highlights row,
  excluded from learning), the VOD link kept as `vod_url`. It is fetched on
  demand like any Twitch clip (`clip_fetch.fetchable`).

**Still true, not changed:** a moment the formula DETECTED (no viewer clip)
has no video: it plays and links at the VOD timestamp and cannot be
downloaded, edited or posted. Cutting it from the VOD would widen the Twitch
download path (`src/clips/fetch.py` says not to without the owner); offered,
not done. The scanner is Twitch-only (Kick VODs are not scanned), and the
audio pass is `VOD_AUDIO_ENABLED` (default off; catches loud reactions over
calm chat, makes a scan take minutes).

Tests: `tests/test_vod_highlights.py`.

## Pro (and Studio) get unlimited Highlight clips (2026-12-08)

Owner: "let pro get unlimited highlight clips from now on". `max_suggested`
is `UNLIMITED_PENDING` on Pro and on Studio (Studio is everything in Pro and
more, so it cannot have fewer); Free keeps 5. `plans.highlights_text` prints
"Unlimited" (never the sentinel) on the pricing columns, FAQ, llms, tutorial
and compare. What still bounds them: the per-channel hourly cap in
`suggested_clips.py` (MAX_PER_HOUR). Never loop to a plan's limit: a test that
filled Pro's budget one clip at a time ran the container out of memory.
Tests: `tests/test_pro_unlimited_highlights.py`.

## Landing: Highlight clips from Kick; YouTube Shorts "fully live" (2026-12-08)

Owner: "fix the highlightz clip description on the landing page since you can
get them from kick now as well also fix the yt shorts now and say its fully
live with tiktok and instagram coming soon".

- **Highlight clips:** while `CLIP_FETCH_ENABLED` is on (Kick Highlights need
  it), the Kick channel card adds "Highlight clips too." (`<!--KICK_HL-->`),
  the Kick FAQ and llms.txt say "Highlight clips come from both Twitch and
  Kick." (`api._hl_where`) and "What are Highlight clips?" ends "hosted by
  Twitch or Kick". Off, the old Twitch-only words stand. How they are found
  is still never said.
- **YouTube Shorts fully live, TikTok and Instagram coming soon.**
  `release.advertised_live()` is what PUBLIC pages may call live: open and
  able to post publicly, so TikTok drops out while `TIKTOK_AUDITED` is off
  (every TikTok post lands private) — but only when something else is live,
  so a TikTok-only release reads as it always did. `advertised_held()` feeds
  the "Posting to ... is coming soon" sentence on the landing, FAQ, llms,
  compare and tutorial; the "TikTok is one press from the clip" lines show
  only while TikTok is advertised. The hero pill reads "New · Posting to
  YouTube Shorts is fully live · TikTok and Instagram coming soon" ("YouTube
  Shorts fully live" on a phone, one line), or the old "now posts to" while
  YouTube uploads would land private. Accounts still post to TikTok in the
  app; flip `TIKTOK_AUDITED=true` on TikTok's approval email and every page
  names it live again.

Tests: `tests/test_landing_dec08_copy.py`.

## Studio $100 a year, $250 struck; the code ads became new-price ads (2026-12-08)

Owner: "I also updated the yearly one to 100$ now do the same thing and cross
out the 250 also stop advertising the discount code and instead advertise the
new pricing".

- **Studio** works exactly like Pro below: `STUDIO_PRICE` (default 250) feeds
  `PLAN_LIMITS["studio"]`; `plans.LIST_PRICES` holds both old prices and
  `was_price` strikes either; `STRIPE_PRICE_ID_STUDIO_OLD` maps the $250
  yearly price to Studio; the JSON-LD `highPrice` follows Studio's price.
  `scripts/studio_price_100.py` (`--check` first if wanted) accepts
  STRIPE_PRICE_ID_STUDIO as $250/yr, $250/mo (Studio never went yearly) or
  $100/yr (already pointed at a price made by hand: it then finds the $250/yr
  price on the product), finds or makes $100/yr, lists movers before changing
  anything, writes STRIPE_PRICE_ID_STUDIO / _OLD / STUDIO_PRICE=100 /
  STUDIO_INTERVAL=year (and _MONTHLY if that was the price) in one write,
  updates the portal, and moves live $250/yr subscriptions with no proration.
  **Studio MONTHLY subscribers are counted and left alone** (moving monthly
  to yearly restarts billing and charges today) — the owner decides.
- **No more code ads.** `HOLIDAY_SALE_CODE` now defaults to empty, and while
  any plan sells for less than it did, `src/dashboard/price_news.py` takes
  every sale placeholder instead (top bar, hero pill, a card at the top of
  Pricing `id="new-prices"`, an open FAQ "Did the prices change?", the closing
  line, the plans page's top line) and the sale is not shown even with a code
  set (`holiday_sale.apply/paywall_pieces/for_app` defer to it). Shown only
  while a price is really lower. The plans page's "promo code" note became
  the new prices (or how to cancel); the app's two promo-code lines are gone;
  every "$25/month" literal (four Upgrade buttons, Settings, the paywall's
  "from", the sign-in note) reads the live price; the app's `SaleLine` shows
  "New lower price: ~~$25/month~~ $15/month" under upgrade buttons. The
  CLIPPER code itself still works in Stripe until it is switched off there.
- **The Christmas look stays** (owner, same day: "keep the christmas theme
  just advertise the new prices instead"). Until HOLIDAY_SALE_LAST_DAY
  (`holiday_sale.theme_end`, independent of the code) the lowered prices use
  the holiday pieces (`price_news.apply_holiday`): the red ribbon with
  lights ("Holiday price drop"), the hero pill, the gift tag ($15, "It was
  $25", Studio $100/yr), the wrapped present in Pricing (`id="holiday"`,
  "New lower prices, for good.", no countdown), a "Holiday" tag on the
  lowered columns, the FAQ, "Happy holidays", snow, the red line on the plans
  page (`pn-holiday`), and in the app the holiday strip and lines with the
  struck prices (`/me.sale.kind == "prices"`, non-paying accounts, ends with
  the theme). After that day the plain look above takes over by itself.

Tests: `tests/test_studio_price_100.py`, `tests/test_price_news.py`.
Browser: landing at 1440 and 360 with both prices lowered, no overflow.

## Pro is $15 a month for good, $25 struck through (2026-12-08)

Owner: "make the permanant price for pro 15$ and lets also put a slash through
the old 25$ price next to it and grandfather our other users into it" (read
as: everyone paying $25 moves to $15).

- **One setting, written with the price.** `PRO_PRICE` (default 25) sets
  `PLAN_LIMITS["pro"]["price"]` at import (`plans._pro_price`; anything but a
  whole 1..25 reads as 25), so every page, the JSON-LD, compare, tutorial,
  llms, Terms, the sale and the MRR fallback follow it. `plans.was_price` /
  `was_text` give the struck price (Pro's $25 while it sells for less).
- **Struck through:** landing pricing and paywall (`api._was_html`, with
  hidden "Was ... , now" words for screen readers), and Settings' "Want
  more?" line (`/me.was_prices`, in refetchAll via /me). The holiday sale's
  first month becomes $7.50 by itself.
- **`scripts/pro_price_15.py`** (on the server; `--check` reports only):
  checks STRIPE_PRICE_ID_PRO is the $25 monthly price, finds or makes a $15
  monthly price on the Pro product, lists every live subscription on $25
  (active, trialing, past_due, unpaid; all pages) BEFORE making or writing
  anything, then one .env write (`STRIPE_PRICE_ID_PRO=<$15>`,
  `STRIPE_PRICE_ID_PRO_OLD=<$25>`, `PRO_PRICE=15`), points plan-switching
  portal configurations at Pro $15 + Studio, and moves each $25 subscription
  to $15 with `proration_behavior: none` (nothing charged or refunded today,
  same renewal date, discounts kept). Refuses with NOTHING WAS CHANGED; a
  failed move is listed and the run exits 1 (run again to retry); a second
  run changes nothing. The app needs a restart afterwards.
- `plan_for_price` maps `STRIPE_PRICE_ID_PRO_OLD` to Pro, so anyone left on
  $25 stays Pro. The webhook records each moved subscriber's new
  `monthly_price`, so the admin MRR follows.

Tests: `tests/test_pro_price_15.py`.

## A Kick clip's card arrives with its video (2026-12-08)

Owner: "when a clip lands it has like 5-10 seconds before I can view it" (on
Kick; not age restriction, which only changes how a Twitch clip plays). A Kick
clip is only the file the stream worker cuts after the moment's tail is
buffered, and its card used to be stored at the trigger and sit on "Cutting
the video now". `main._store_kick_when_cut` now stores it once the cut is
whole (`wait_for_clip_file`, the Twitch fallback's timing), off the queue and
counted in `_twitch_in_flight` meanwhile; no video in time means no card and a
`clip_failed` toast. `_announce_stored_file` then sends `clip_file_ready` for
the stored card (the cut's own one went out before the card existed and was
dropped, and `clip_ready` carries no file flag) and runs the cut's cue. The
Twitch fallback had the same gap and uses it too. NOT for the Clip button
(`_is_manual`): nothing cuts a file for a manual job, so a manual Kick clip
is still stored at once and still has no video (open, 2026-12-08). Tests:
`tests/test_kick_clip_waits_for_video.py`.

## Kick Highlights: what viewers clip on Kick, in Clip Review (2026-12-08)

Owner: "is there a way to see what other people are clipping on kick like how
we have highlight clips on twitch". Checked from production before building:
`https://kick.com/api/v2/channels/<slug>/clips` (the site's endpoint, the same
door `search_channels` and `top_streams` use, with `_BROWSER_HEADERS`)
answered HTTP 200 on four channels, twenty clips each, newest first with no
parameters; each clip's `video_url` is an HLS playlist on `clips.kick.com`,
and ffmpeg `-c copy` turned one into a 31 s 1080p MP4 on the server. Kick has
no official clips API: this endpoint can change or close without notice, the
same risk the add-stream suggestions already carry.

- **Poll** (`stream_worker._record_kick_clips`): every 90 s per Kick channel
  under its own gate key `kick:<slug>` (`viewer_clips.mark_polled`), only
  while `CLIP_FETCH_ENABLED` is on and the broadcaster has not opted out on
  Kick. `kick.recent_clips` shape-checks every row (clip id, a
  `clips.kick.com/.../*.m3u8` URL and nothing else, a UTC time; private clips
  and other channels' clips dropped) and hands Helix-shaped rows to the same
  `SuggestionBuffer`, under its own key (`buffer_for(chan, platform="kick")`),
  so ripening, clustering, the hourly cap, dismissals and budgets are
  Twitch's. No learning record is written for Kick.
- **Watchers per platform.** `watchers_of(channel, platform)` now filters by
  platform (missing = Twitch), through `host`, `remote` and the ingest
  handler. This also stops a Twitch Highlight landing for somebody watching a
  same-named Kick channel, which it could before.
- **The clip** is `platform: kick, suggested: true` with `kick_clip_id` and
  `kick_video_url` (the playlist), `platform_url` the channel page, and NO
  `embed_url`/`twitch_*` (an m3u8 in an iframe would be a broken player).
  Kick's clip page URL is not linked: it was never confirmed to open.
- **Video**: `src/clips/fetch.py` copies the playlist with ffmpeg (no
  encoder), through the same slot, dedupe, `.part` rename, caps and switch as
  Twitch, and checks Kick's opt-out list. A new Kick Highlight is fetched at
  once (`_fetch_when_capture_misses` skips the capture wait: nothing captures
  a viewer's clip). Opening one without its video asks for it again; the modal
  says "Getting the video from Kick" and offers "Get it from Kick" after a
  failure. The videoless-Kick sweep leaves a fetchable Highlight alone.
- **Terms and Privacy** now say a Kick viewer clip's video is retrieved from
  Kick; all three legal pages re-dated December 8, 2026.

Tests: `tests/test_kick_highlights.py`.

## YouTube uploads today, on the Admin page (2026-12-07)

Owner: "add a daily counter to track youtube uploads to the admin tab so I can
make sure we dont go over the 100". `src/publish/youtube_quota.py` keeps a
tally per Pacific day (YouTube's quotas reset at midnight Pacific) in
`<storage>/youtube_uploads.json`, the last 35 days. The uploader counts an
upload when YouTube accepts the videos.insert request (the call the 100-a-day
bucket charges, so a session whose bytes then fail still counts), and a
refusal when YouTube answers that the quota is used up (one stuck post retries
every 15 minutes, so it can show several). Counting never breaks a post.
`/admin/overview` carries `youtube`, shown as a line of its own under the
tiles (`.yt-line`; a seventh tile made six-digit figures run into each other,
owner's screenshot): "YouTube uploads today" shows
the count, "of 100 a day · N left · resets at midnight Pacific, in Xh Ym ·
yesterday N", and refusals if any; amber from 80, red at 100; re-read with the
tiles every 30 s. The count starts from this deploy: earlier uploads today
are not in it. Tests: `tests/test_youtube_upload_tally.py`; a conftest fixture
keeps tests out of the real tally.

## The Clip Editor follows the Clip Library (2026-12-07)

Owner: "clips stay in the editor despite removing them from the clip library.
You also cannot see the progress of a clip being edited when you close it even
though it says it is going on in the background."

- **Deleting a clip takes its editor copy.** Every approved clip is copied
  into the Clip Editor (`library_copy_if_approved`, linked by
  `editor_upload_id`), and `DELETE /clips/{id}` never removed that copy.
  `_drop_editor_copy` now deletes it and broadcasts `upload_removed` (the
  editor list's existing handler). Only a `source == "clip"` copy; exports
  (`render`) stay; a copy any Scheduler item uses stays, so a queued or posted
  card keeps its video. Undo brings the clip back; Edit makes a fresh copy.
- **An Auto Edit shows after the editor is closed.** The job (in memory,
  admin-only while tested) now carries `stage` ("captions", then "render")
  from `make_from`'s `on_stage`, broadcast on each step. `GET
  /uploads/auto-edits` lists the account's jobs ({} for accounts without the
  feature). `UploadScreen` reads it on open and on every reconnect
  (`hz_refetch`) and follows `upload_auto_edit`; each card shows
  `AutoEditLine`: "Auto-editing: writing captions / rendering the video ·
  started 2:14 PM", then "Auto-edit ready" or "Auto-edit failed: why". The
  editor's own note names the step too. There is no percentage: the render
  reports steps, not progress within one.

Tests: `tests/test_editor_follows_the_library.py` (7). Full suite 5,480.

## YouTube's required lines in the Terms and Privacy Policy (2026-12-07)

Found while filling in the YouTube API Services audit form ("Audit and Quota
Extension Form"), whose auditors check the API client's legal pages against
the YouTube API Services Developer Policies (III.A). Neither page mentioned
YouTube. Added:
- **Terms, Section 8** (`id="youtube"`): the Service uses YouTube API
  Services; connecting a channel or using the YouTube features binds the user
  to the YouTube Terms of Service (linked), with links to our Privacy Policy
  and Google's.
- **Privacy Policy, 6b** (`id="youtube"`): uses YouTube API Services; YouTube
  Terms and Google Privacy Policy linked; what is accessed (channel name and
  ID; uploads with the user's title and description; nothing else read,
  changed or deleted; no analytics), stored (tokens, channel name and ID, each
  uploaded video's ID and link), used and shared (only to post and show the
  result; not sold; shared with Google only); cookies (none added); removing
  access (Disconnect revokes with Google and deletes tokens and channel at
  once; Google's security settings page linked; posted links stay in the
  Scheduler until removed or the account is deleted).
- All three legal documents re-dated December 7, 2026 (they move together;
  `test_all_three_documents_are_dated_together`).

`tests/test_youtube_policy_lines.py` holds the lines and checks the claims
against the code (the two API calls, Disconnect revoking and deleting).

**Not done, worth knowing for the audit:** if a user revokes access from
Google's side instead of pressing Disconnect, the stored tokens stay until our
next use of them fails and the connection is marked for reconnecting. YouTube's
policy asks for stored data to be deleted within 7 days of a revocation. If the
auditors raise it, the fix is to delete a YouTube connection whose refresh is
refused (`refresh` raises with `reauth=True`) instead of keeping it.

**Where the audits stand (2026-12-07): all three are submitted.**
- TikTok Direct Post audit (App ID and answers in `docs/tiktok-submission.md`;
  demo video recorded by the owner, titled and trimmed).
- Google consent-screen verification: both YouTube scopes added on Data
  Access with their justification; the demo video is unlisted on the owner's
  YouTube. Publishing status was already "In production"; the 100-user cap
  counts for the project's lifetime until this passes.
- YouTube API Services audit ("Audit and Quota Extension Form"), as ANTI
  Technology LLC, use case "Video Uploading & Account Management", endpoints
  **videos.insert and channels.list only**, 160,000 units a day asked for
  videos.insert (100 uploads at 1,600). Evidence: the live Privacy Policy's
  6b section, the home page's footer link, the Terms as a PDF, OAuth and
  upload screenshots, an architecture and a user-flow diagram, the screencast.

**A commitment made on the form:** any new YouTube use (another endpoint,
reading stats, comments, playlists...) must be reported to YouTube and
approved BEFORE it ships. Flag it to the owner before building one.

**Google's answer to the YouTube form (same day, from YouTube API Quota):**
"100 uploads/day included by default: Video uploads (videos.insert) cost 1
unit per upload in a separate 100/day bucket, not the old 1,600 units/upload.
No audit needed for public uploads: check your code for privacyStatus private
and change it to public." So the private lock in these notes is out of date,
and so is the 1,600-unit figure. `scripts/youtube_public.py on` sets
`YOUTUBE_AUDITED=true` in prod `.env` (keeps 640 root:highlightz, restarts,
reads it back; refuses with NOTHING WAS CHANGED): uploads ask for public and
the "private until Google finishes reviewing" sentence leaves every page. If
YouTube still answers that a video is not public, the Scheduler card says so.
Withdraw the form (reply "Withdraw") only after a public upload is seen to
work. The consent-screen verification is a separate review and still stands.

**When approvals arrive:** TikTok's -> `TIKTOK_AUDITED=true`; YouTube's
API audit -> `YOUTUBE_AUDITED=true` (both in prod `.env`, then restart), each
only on that platform's own approval email.

## Post the same clip as often as you like; Post now shows in the Scheduler (2026-12-07)

Owner: "make it so I can post the same clip as many times as I would like in
the scheduler and anywhere else. Also the clip is not showing up on the
scheduler when I post it straight from the clip library".

**Why it never showed:** `ScheduleScreen` listed two things only: cards with
a time (`due_at > 0`, the week) and unscheduled cards still pending or failed
(the tray). A Post now card has no time, so the moment it went to `posting`
it matched neither. It now sits on the week at the moment it went out (its
last result's `at`, or `created_at` while posting); display only, and its
chip cannot be dragged (posting and posted never could). No server change for
this: the card was always created and broadcast (`schedule_added`).

**Posting again:**
- `POST /publish/post-now` no longer answers 409 "Already posted to ...".
  It reuses a card only if it is still pending or failed, has not gone out to
  any platform asked for, and would not post anywhere unticked; otherwise it
  makes a NEW card, so each post keeps its own result and link. A press while
  the same clip is going out to one of those platforms is still a 409
  ("Already posting."), so a double press is not a double post.
- The Scheduler's clip picker (`AddClipPicker`) no longer hides clips already
  in the queue. The server reuses the clip's existing copy, so this adds a
  card, not a second copy of the video.
- The 200-card cap (`schedule.MAX_PER_USER`) counts only cards still to go
  (pending, posting, failed). Posted history no longer counts, so it is not
  a lifetime limit; it is also never pruned, so the file grows with use.
- Unchanged on purpose: a single card never posts to a platform twice
  (`reset_for_retry` keeps successes), Autopilot still queues each clip once,
  and TikTok is still never posted without the person's press.

Tests: `tests/test_post_now.py` (posting again makes a new card; a double
press is refused; the Scheduler shows posted-now cards and offers every clip),
`tests/test_publish_schedule.py` (posted cards do not count toward the cap),
two source-pinning tests updated. Full suite passes (5,460); JSX compiled.

## The Clip Library drew every clip at once (2026-12-07)

A customer with a very large library reported the web app crashing. The cause
(confirmed on prod by the owner's read, figures kept in the chat): the Clip
Library drew every approved clip at once. On a throwaway server with a test
library of several thousand clips (Chromium, 1440 wide) that was about 165,000
elements, 98 MB of script memory, about 3,000 picture requests in four seconds
and 3.8 s to the first card; Safari, and a phone above all, gives out before
that.

**Fix.** The grid draws 60 cards (`PAGE` in `LibraryScreen`) and adds 60 more
as its end scrolls within 1,200 px (an IntersectionObserver), or on "Show more
(N more)". A new sort, streamer or kind filter starts again at the top; a clip
arriving over the socket does not move the page. Card pictures are
`loading="lazy" decoding="async"` (Review's cards too). After, on the same test
library: 60 cards, about 2,900 elements, 11 MB, 40 picture requests, 0.5 s;
scrolling and the button add 60 at a time. Tests:
`tests/test_library_paging.py`; the full suite passes (5,457).

**Not changed:** the app still downloads every clip record (`GET /clips`, all
statuses) on load and on every reconnect, several MB for a library this size.
Paging that on the server is the next step if such libraries become common.

## Clips do not have to come from Highlightz (2026-12-07)

Owner: "lets change the rules of the site so that you do not have to use only
clips from highlightz and you can clip manually if you would like to for the
campaigns". Nothing in the code or the Terms limited where a clip came from:
an entry is a post added by its link, made any way. The site just never said
so. Now it does, in two places:
- The campaign page's Rules start with "Clip it however you like": a clip made
  with Highlightz or by hand (Twitch's Clip button, a screen recording, any
  editor) counts the same, as long as it follows the rules. Shown on every
  campaign, above the link rule and the campaign's own rules.
- The streamer FAQ on `/promote` gains "Do clippers have to use Highlightz to
  make their clips?" (No; every entry is added by its link.)
Static copy only, so nothing new to broadcast.

## Every clip needs its link to count (2026-12-04)

Owner, launching a streamer's campaign: "make it in the rules also that every
clip needs to have a link submitted in order for it to count. Make all the
necessary changes for this". This makes the entry links of 2026-10-25 (above,
"dont make it forced") required, at the owner's word.

- **A setting per campaign, `links_required`** (`src/campaigns/__init__.py`).
  - It is on for every campaign made from now on, including one made from a
    streamer's request.
  - Admin -> Campaigns -> Edit has a box for it, ticked by default.
  - An edit that does not send the field keeps the campaign's value.
  - A campaign stored before the field existed has it on only if it starts
    on or after `LINKS_RULE_FROM` (2026-12-04 00:00 UTC). A campaign that is
    already running keeps the rules its clippers entered under.
- **Counting** (`src/campaigns/results.py`).
  - A post made from Highlightz waits as "link not added". It is on no
    leaderboard until its clipper adds that post's link.
  - The added link replaces the post's entry. It keeps the post's time (for
    tie-breaks and the dates) and any counts already typed for it.
  - Nobody else can enter that post. Taking the link back leaves the post
    waiting again.
  - A post made anywhere else counts by its link, as before.
  - Campaigns with the rule off are unchanged.
  - `LINK_MAX` went from 20 to 50, because every clip now comes in by a link.
- **What clippers see** (`aurora_html.py`; `static/dashboard.js` rebuilt).
  - **Rules:** the rule is shown first, above the campaign's own rules.
  - **"Post it here" box:** the rule is shown, before joining too.
  - **Your entries:** headed "Add the link to every clip", with the rule
    under the field. A post from Highlightz says "Add its link to count" and
    has one button, "Add its link", which sends that post's own link.
  - **Posting banner and empty leaderboard:** both say to add the link.
  - **Admin Results** shows "link not added".
- **Public copy:** the AI brief (`/llms.txt`), the landing card and the
  campaigns guide all say a clip counts once its link is added. The guide has
  an "Its link" row, and "Where Highlightz fits" says the same.
  `CAMPAIGNS_CHECKED` is now 4 December 2026. The Terms already say an
  entrant must follow the campaign's rules, so they are unchanged.
- **Realtime:** no new events.
  - Adding a link sends `campaigns_changed` to the clipper at once, and to
    everyone moments later (`_campaigns_changed_soon`).
  - An admin save sends `campaigns_changed`, and `links_required` rides in
    the `/campaigns` listing (already in `refetchAll`).
- **Verified:**
  - `tests/test_campaign_links_required.py` (15): the setting and its
    defaults, a request's campaign, counting, replacing, refusing someone
    else's post, take-back, campaigns with the rule off, the API with its
    broadcasts, the admin save, the pages and the compiled bundle.
  - Older campaign tests pin the rule off where they test a post from
    Highlightz entering by itself.
  - The full suite passes (5,420) and the JSX parses.
  - Browser (Chromium, a throwaway server, phone width, two clippers): the
    rule showed in Rules and in the side box; a Pro clipper's post from
    Highlightz waited with "Add its link"; one press turned it into a
    counting entry. The other clipper's open leaderboard showed them about
    3 s later with no reload. No console errors, no failed requests, no
    sideways scroll.

## A live campaign named on the landing page (2026-12-04)

Owner, launching a streamer's campaign: "put it on the landing page that it
is currently being run".

- **The line above the headline:** while a published campaign is live,
  `_live_campaign_line()` (api.py) fills that line. It reads "Live now",
  then the campaign's title, then its prize pool (for example "$500 prize
  pool"), then an arrow, and links to `/login?next=campaigns`. A visitor
  signs in and lands on the Campaigns tab.
- **It replaces the streamer pitch:** while a campaign is live, the usual
  "New Campaigns: get your stream clipped" line is not shown, so there is
  one campaigns line, not two. The Campaigns block in Pricing is unchanged.
- **No deploy or restart needed:** the page is rendered per request, so the
  line shows the moment a campaign is published and live, and goes when its
  posting closes. With several live, it shows the one closing soonest.
- **It follows `CAMPAIGNS_ENABLED`** (the clippers' marketplace), not the
  streamers' request switch.
- **The title is escaped.** A long title is cut with an ellipsis so the
  line stays on one line. On a phone the pool is hidden and the letter
  spacing is tighter, the same rule as the line it replaces.
- **Verified:**
  - `tests/test_landing_campaigns.py` (3 new): the live line and its link;
    no second campaigns line; only a campaign that is published and live now
    (not drafts, upcoming or ended ones); hidden while the marketplace is
    closed; escaping; the money format.
  - The full suite passes (5,423).
  - Chromium at 390, 360 and 1440 px: one line, no sideways scroll, no
    console errors, and the link goes to sign-in. A 28-character title fits
    whole at 390 and gets an ellipsis at 360.

## Admin Growth tab: the streamer growth hub (2026-12-04)

Owner: "change the growth tab completely in the admin page so we can actually
monitor growth ... a hub for the streamer we are clipping in the campaign and
... a tracker for all their socials that we will update manually. This will
help with testimony and showing people how much they grow from running a
campaign. Make it cover youtube, instagram, and tiktok and also either their
twitch or kick ... a lot of benchmarks like average views at the time,
followers, average likes, everything like this".

- **Tabs:** Growth is now the hub. The old Growth content (invite links,
  affiliates, referrals, promo codes) is unchanged under a new **Referrals**
  tab beside it (`panel-referrals`, `tc-referrals`). Nothing was removed.
  (2026-12-16: that tab is now **Affiliates**; see the affiliate programme
  section. Invite links and promo codes moved to the bottom of Users.)
- **Who is in it** (`src/campaigns/growth.py`, store
  `streamer_growth.json`):
  - Every streamer a campaign names is listed by themselves, matched by
    stream platform and channel name.
  - **+ Add streamer** adds one before any campaign names them, so their
    starting numbers are on record. A campaign that names them later is
    matched to the same entry.
  - The profile holds their YouTube, Instagram and TikTok links or handles,
    notes, and the campaign to compare against (by default the latest one
    that names them).
- **Readings, typed in by hand:** one form with a date and a row per
  platform: their streaming platform, then TikTok, YouTube and Instagram.
  Each row has two boxes, followers and average views (average viewers for
  Twitch or Kick), saved together (`POST .../{id}/readings`, which checks
  every box before saving any). "12,400", "12.4K" and "1.2M" are all read
  correctly. Picking a date that already has numbers fills the boxes, and
  saving replaces only what was typed. That is also how Edit works from a
  platform's readings; Delete removes one reading.
  - **Simplified twice the same day.**
    - The first version had 7 to 11 numbers per platform and a form per
      platform. The owner said: "make it a little more simpler there is too
      much going on wayyy too many textboxes".
    - The second had 4 numbers per platform and one platform at a time. The
      owner said: "just give me 4 simple text boxes - streaming platform,
      tiktok, youtube and instagram and then the average views and
      following. Thats all I need".
    - The engagement rate went with the likes and comments it was made from.
    - Links, campaign choice and notes sit behind **Edit details**.
- **Before and after:**
  - "Before" is the last reading on or before the campaign's start date,
    or the first reading if none is that early. That case is flagged on the
    page and in the testimony as not a true baseline.
  - "Now" is the latest reading. Each number gets its change and
    percentage.
  - Each reading is tagged before, during (the grace period counts) or
    after the campaign.
- **On the page**, from the top:
  - the streamer's links and **Edit details**;
  - **Add numbers**;
  - the before/after table per platform (only platforms with two dates);
  - **Testimony**: plain sentences built from that table, editable but not
    saved, with Copy and **Download CSV** (notes are made formula-safe);
  - per platform that has readings, a chart of one number at a time with
    the campaign shaded (single series, last value labelled, a tooltip per
    point, rounded grid steps) and the readings with Edit and Delete. Edit
    loads that date into the form.
- **API:** all admin-only. `GET /admin/growth`;
  `POST /admin/growth/streamers` (create, or update by id);
  `DELETE /admin/growth/streamers/{id}`;
  `POST`, `PUT` and `DELETE .../{id}/snapshots[/{snap}]`;
  `GET .../{id}/growth.csv`.
- **Realtime:** the admin page re-reads after each save, like the rest of
  the admin page. No socket events; nothing a non-admin sees changes.
- **Repository:** no streamer data is committed. Names and numbers live only
  in the server's store.
- **Verified:**
  - `tests/test_growth_hub.py` (30): number parsing and refusals; who is
    listed; adding and duplicates; accounts and campaign choice; reading
    validation, editing and deleting; baseline choice and the flag;
    change and percent; the engagement rule; phases; testimony; CSV formula
    safety; admin-only on every route; the whole API flow; the page wiring.
  - The admin script parses in node, and the hub's JS has no backslashes.
  - The full suite passes (5,453).
  - Chromium on a throwaway server: entered TikTok and Twitch readings,
    including "12.4K" and a refused "abc"; the table, testimony, two charts
    and a tooltip; edited and deleted a reading; the CSV; Referrals still
    loads. No console errors besides the intended refusal, and no sideways
    scroll at 390 px. Two fixes came from this run: long dropdowns and the
    phone-card labels had pushed the page sideways.

## The ad series, 2026-11-23 to 12-01 (made outside the repo)

Ten short vertical ads (1080x1920, 30 fps, AAC) for the owner, one after
another, each delivered as an mp4 in chat. **None of it is in the repo:** the
sources were built in that session's scratchpad (`ads3/` for the 2D ones,
`town/` for the 3D ones), which is deleted when the container is reclaimed.
If an ad has to be changed later, ask the owner for the mp4 and rebuild; or,
if they want, the sources can be saved into `promo/` like the Duxxion and GTA
ones.

| ad | length | what it is |
|---|---|---|
| "1 lawn chair" | 44.5 s | 200 balloons, six miles up, a jealous pigeon, a landing on an ice cream truck |
| "The duck" | 47.5 s | a rubber duck takes over a live stream |
| "The potato mayor" | 41.2 s | deadpan breaking news, nothing to do with streaming ("Soup.") |
| "1 extension cord" (holiday) | 51.0 s | 40,000 lights on one plug, the whole street dark but his house |
| "The wild streamer" | 49.2 s | nature documentary: the greatest shot of his life, three viewers, one his mum |
| "Five things nature does…" | 56.3 s | weird animals countdown, same narrator (owner rejected the hippo and flamingo gags; a penguin that flies and a sloth replaced them) |
| the same, "brainrot" cut | 59.8 s | owner: "make it funnier think brain rot humor" |
| "In this town…" | 47.0 s | game story: blocky avatars wear view tags; Tyler (grey 12) finds Highlightz, glows up to a gold 10M |
| "Huss huss huss" | 34.0 s | the same world re-cut on the viral meme; Tyler in the first person |
| "Huss" v3 | 35.1 s | the meme's sound and rhythm fixed (below) |
| "Huss" v4 | 35.1 s | 2026-12-02: the huss re-made to match a reference clip the owner sent (below); owner: "still getting it wrong" |
| "Huss" v5 | 35.1 s | 2026-12-02: the huss rebuilt and fitted to that clip again, far closer (below); the same picture as v4. Owner: "That huss sound is perfect" |
| "Huss" v6, "The jump" | 44.0 s | 2026-12-02: a new story with a hook, a countdown race and dialogue (below) |
| "The chest" (v7) | 57.0 s | 2026-12-02: the first ad made under `docs/HOUSE_RULES.md`; "in this town everyone clips", Grandpa's chest, Highlightz (below) |
| "Maple Street" (v8) | 57.7 s | 2026-12-03: bright daytime, a pastel street of clippers; the famous mailman's secret is Highlightz; v2 at real-world scale; v3 names the Highlightz.app Pro subscription, 58.9 s (below) |
| "Clipping Pays" (v10) | 59.8 s | 2026-12-04: "in this town, clipping pays"; the reveal explains the Campaigns marketplace and announces a real streamer's upcoming campaign (below) |
| "The Heist" (v11) | 58.8 s | 2026-12-05: a heist parody for that streamer's live campaign: the "heist" is the campaign's own steps, and the hard part is adding every clip's link (below) |
| "The Montage" (v12) | 58.1 s | 2026-12-06: a training-montage parody for the same campaign, announced but not yet open: the drills are the campaign's steps, "start training before the 14th" (below) |
| "The Goose" | 57.5 s | 2026-12-09: nonsense numbers (a goose that eats a dollar a second becomes mayor), then clipping pays and the Highlightz pitch. Rough cut only: owner, "these are too long people are going to swipe away" |
| "Pick It Up" (v13) | 21.4 s | 2026-12-09: "If you saw [the prize] lying on the street, would you pick it up? Obviously." Then the Highlightz campaign's prizes, the three steps, the date (below) |
| "Already Free" (v14) | 19.9 s | 2026-12-09: "You already watch streams for hours. For free." A viewer clips a streamer falling off his chair; "the highlightz dot app campaign" spoken (below) |

**What every ad was allowed to claim** (checked against the code and the
site's own wording each time; hold any new ad to the same):
- Scoring is "a transparent formula, not AI". Never call it AI.
- Twitch and Kick, watched live; "No card needed"; Free to start.
- Approve -> Autopilot edits the clip and puts it in the Scheduler, which
  posts to YouTube Shorts by itself (`approve_clip` -> `src/autopilot/runner.py`).
  TikTok is never automatic: one press. **YouTube uploads go out public since
  2026-12-07** (Google: public uploads need no audit; `YOUTUBE_AUDITED=true`
  on prod, confirmed by the owner's test post). **TikTok posts land private
  until the Direct Post audit**; the owner was
  told this with every ad that shows posting.
- CLIPPER: 50% off the first month of **Pro only**, until Jan 1 (the
  2026-11-24 sections). **Six of the ten say it** (every 2D one except the
  lawn chair: "fifty percent off your first month ... with code Clipper.
  Until January first."), so those six are out of date from Jan 2 and must
  not run after the sale ends. The lawn chair and the three game-story ads
  do not mention it.
- No real streamers or accounts: channels are invented (zane_plays, mia_vibes,
  blockbuster…). No Twitch, Kick, YouTube or TikTok logos: names in text only.

**How they were made** (so the next one is quick):
- 2D ads: one HTML canvas page per ad, rendered frame by frame by headless
  Chromium (Playwright) into ffmpeg. Narration Kokoro TTS (`kokoro-onnx`),
  word times by faster-whisper for the captions; music and effects
  synthesised in numpy; the bed ducked under the voice.
- 3D ads: three.js 0.170 in headless Chromium with SwiftShader
  (`--use-angle=swiftshader --enable-unsafe-swiftshader --ignore-gpu-blocklist`),
  3-9 s a frame, so rendered as three chunks in parallel and joined.
- Dashboard shots are the real app: a local server signed in as a Pro test
  account, every data request answered by Playwright with staged data, the
  WebSocket played by the script (`score_update`, `clip_ready`), captured at
  3x when the screen fills the frame. No real account's data is ever shown.
- Checks before sending: stills of every shot; speech-to-text over the final
  mix (every line heard); EBU R128 (about -16 LUFS, no clipping).

**What the owner asked for, by the end (the "huss" ad), in their words where
possible:**
- The meme's format: Tyler talks to camera, deadpan, "calm ... slightly
  lower-pitched young male voice" (Kokoro `am_puck`, speed 0.9), alternating
  with hard cuts to ~0.7 s "huss huss huss" triplets of him grinding. The
  narration never plays over a huss.
- **The huss** (v3 brief): quick, high, breathy, percussive, each one
  different. Never text-to-speech saying "huss", never one sample repeated.
  Every breath lands on something on screen: the arm slams the mouse, the
  scrub stops, a clip pops into the queue.
- **v4 (2026-12-02): owner sent a 1.7 s screen recording of the original
  creator's post and said "I need the sound to match this sound exactly".**
  Measured on it: a triplet of breaths ~193 / 151 / 148 ms long starting
  0 / 232 / 416 ms (gaps ~40 ms), ~0.4 s before the next; each a ~10 ms "h",
  a voiced young "hu" (~220 Hz, an "uh" vowel, F2 ~1.7 kHz) gone by 70-90 ms,
  and a broad 2-16 kHz "sss" peaking 40-70 ms in, ~11 dB under the voice.
  It has the creator's music bed under it. The ad's huss is a from-scratch
  sound-alike fitted to those numbers (settings only; none of the clip's
  audio is used). Measured against the clip: timing exact; voice/hiss peaks
  within a few ms; balance within ~1-2 dB; spectral distance 6.8 dB against
  the clip's own 2.8-4.8 dB between its breaths. Speech-to-text hears the
  clip as "hush" and ours as "ha", the one difference left.
  **The clip itself was not pasted in: it is the creator's recording, and an
  ad needs their permission.** The owner was told; if they have it, the real
  clip can replace the breaths (same onsets).
- **v5 (2026-12-02): owner: "still getting it wrong ... really work hard to
  match the sound as perfectly as possible".** v4 had measured the clip with
  its music still under it and got the voice an octave low. With the music
  separated out, the clip's breath is: a breathy "h", then a squeaky voice
  whose pitch arcs up and back (1st 324 -> 454 Hz, 2nd 406 -> 461, 3rd 440 ->
  480), on a vowel strongest near 0.9 and 1.8 kHz, the 1.8 kHz peak sliding
  to ~2.2-2.5 kHz as the tongue moves into the "sh"; then the pitch drops
  (~300 Hz, the 1st ~220) into a faint murmur, and a bright 4-16 kHz hiss
  that brightens and runs past the voice. Breaths 0 / 237 / 421 ms apart,
  ~195 / 150 / 157 ms long; 2nd and 3rd ~1.2 dB under the 1st.
  The new generator makes each breath from scratch (harmonics on the measured
  pitch arc through a moving vowel, vowel-shaped noise for the "h", noise
  through a coarse 8-band x 4-moment shape for the hiss), with ~75 settings
  per breath fitted by CMA-ES to the clip's measurements (log-mel picture,
  band levels, harmonic strengths). Distance to the clip: v4 ~19, v5 ~7.6,
  the clip against its own second copy ~6. Speech-to-text hears the clip as
  "Hush! Hush! Hush!" and v5's breaths as the same, every triplet in the ad.
  In the mix the clicks and slams under the breaths had made it read "push";
  they now sit lower (0.2) and land 20 ms after each breath starts (under a
  frame, so still in sync), and the last triplet's pop is a brighter blip.
  The ad's one sped-up triplet (10.8 s) still reads unreliably in the mix.
  Same stance: none of the clip's audio is in the ad; only measurements.
- **House rules (owner, 2026-12-02): every video follows `docs/HOUSE_RULES.md`**
  (saved word for word, with the owner-approved adjustments for Highlightz
  ads at the top; CLAUDE.md points to it). "The chest" (below) was the first
  ad made under them; Tyler's voice is now `am_adam`, base speed 1.045.
- **The huss is settled (owner, 2026-12-02): "That huss sound is perfect.
  Lets keep that for everything involving the Huss projects moving forward."**
  It is saved in the repo, `promo/huss/` (`huss.py` + `huss_params.json`,
  with a README). Use it unchanged for every Huss ad; never refit it, never
  go back to text-to-speech or a sample. Mixing it: a click under a breath at
  0.15 of it, 30 ms after the breath starts; nothing at all under a breath
  that has no impact on screen. Before sending, run speech-to-text on every
  triplet in the final mix (it should read "Hush! Hush! Hush!", as the
  reference does); a triplet that reads "puss" or "push" gets another seed.
- **v6 "The jump" (2026-12-02): owner: "This story is really boring though. We
  need some suspense, a hook in the beginning and some more dialogue involved
  as well."** Same world, look and cast; a new story in five beats:
  1. Hook, first second: Tyler, close, at night: "Fifteen seconds till Zane's
     big jump." A countdown chip ("ZANE'S JUMP IN 0:15") on screen; huss.
     "Clip it first... and you blow up."
  2. The rival: "Everyone else is at that party." Rex (5M, gold) on the porch:
     "Tyler? He still clips by hand." Mia: "Twelve views!" Jade: "Oh, bless
     him." Tyler: "Rex gets five million views. I get twelve."
  3. The race, cross-cut, the countdown in real time: huss; Rex, phone out,
     "Three... two..."; the jump on Tyler's screen ("NO WAY"); Tyler's huss,
     rewinding by hand; Rex: "Posted. Again." Tyler's tag 12 -> 11: "Eleven
     views."
  4. The turn (as before): "Then I found Highlightz." It watches the streams
     live; catches the moment; "I just hit approve"; YouTube Shorts.
  5. Payoff: the glow-up drop (12 -> 10M); at the party Mia: "Wait...
     Tyler?!" Rex: "Who posted that?!" Tyler: "Not me." Back home Highlightz
     stacks clips (huss): "Highlightz does the hussing now."
  Voices (Kokoro): Tyler `am_puck` 0.9, Rex `am_michael`, Mia `af_bella`,
  Jade `af_heart`. Everyone's mouth moves with their own line (an open-mouth
  version of each painted face, driven by the line's loudness per frame);
  captions are in the speaker's colour with a name over anyone but Tyler.
  Sound: a heartbeat under the race, quickening into a riser and a hit on
  the jump; the party itself at the porch; silence from "Posted. Again."
  through "Then I found Highlightz"; the drop at the glow-up.
  Framing lesson: in 9:16 two people side by side do not fit a medium shot.
  Talk is shot as singles, or as a two-shot staged in depth.
- The mix has three layers only: the voice; ONE music track (sparse under the
  talking, out completely under every triplet, silence after "Eleven views",
  one Jersey-club drop at the glow-up with breaths chopped onto its beat, a
  fade under the end card); five effects (party thump, ding on 12 -> 11,
  Approve click, whoosh, counter ticks) plus the clicks under the breaths. No
  ambience, chatter, hiss or glitch, and nothing louder than the voice.
- Picture: medium shots and close-ups with only a few avatars, so the tags
  can be read; the product section at most 6 s, on his laptop screen in the
  room with the UI filling the frame, three moments each held 1 s or more;
  end card 3 s.
- **Tyler's look must not drift.** His skin (warm light tan) and hair (short,
  brown) had turned white and pink under the brand and party lights: the fix
  is materials lit from within and kept out of tone mapping, with no
  environment reflection on them. Only his outfit changes in the glow-up.

### "The chest" (v7), 2026-12-02: the first ad made under the house rules

**The owner's brief:** a more appealing, energetic voice for Tyler, and the
story "in this town everyone clips, and the better you clip the more you're
cherished; even the dogs clip; then there's me, I suck at clipping, until I
found my grandpa's old treasure chest in the attic: it was Highlightz; now I'm
the best clipper in town and get all the girls." Then the house rules, to be
followed every time.

**Approvals, in order** (each was a real stop):
1. The voice and the script. Tyler is Kokoro `am_adam` (picked from five
   auditions), base speed 1.045 (the 30-word test line takes 9.0 s); Mia
   `af_bella`, Jade `af_heart`. The 31-beat script "The chest" (153 words,
   57.0 s) was approved as written.
2. The look: storyboard sheets (the first and last frame of every beat), the
   floor plans with the cameras, the cast line-up. Owner: "I like everything
   go ahead".
3. The rough cut. Owner: "rough cut looks good".

**What is in it:**
- Biscuit, Tyler's dog, is the non-speaking friend (2M views, "SQUIRRELS
  MISSED: 0"). Grandma is a cameo, filming from her window.
- The huss twice (`promo/huss`, unchanged): Tyler at the desk, and the empty
  room where Highlightz stacks clips. Three chopped breaths sit on the drop at
  the glow-up. Every one reads "Hush! Hush! Hush!" in speech-to-text on the
  final mix.
- The product section shows the real dashboard UI with invented channels: it
  watches streams live, the trigger score climbs, and Approve leads to
  "YouTube Shorts AUTO". The end card says "Start free at highlightz.app / No
  card needed." The claims are the series' usual ones (above).

**QA, as the rules require:**
- A per-frame layout check: every overlay reports its box, and every face and
  hand its place on screen. It caught faces in the caption band (beats 6, 11
  and 20), "[CREAK]." on a face (17), tags on Biscuit's face (2 and 28), hands
  in the band (3, 15 and 26–27), and the girls standing in front of Tyler
  (26–27). All were reframed or restaged and re-rendered.
- Sound checks: fx onsets ≤ 30 ms after their events, lines placed to the
  sample, SII min 0.84 (mean 0.94), music 15–20 dB under the lines, no
  clicks, −14.0 LUFS, true peak −1.5 dBTP.
- Judgement calls were listed in the self-check document delivered with the
  video.

**How it was built** (the sources are in the session scratchpad, `ep7/` and
`town/e7/`, which is deleted with the container; ask the owner before saving
them to `promo/`):
- `ep.py` is the single source (beats, lines, shots, captions plan). It
  generates the beat sheet and the scene's `timeline7.js`.
- The voice lines are measured first:
  - each line is cleaned to −19.2 LUFS mono;
  - word times come from sherpa-onnx (zipformer, modified beam search);
  - faster-whisper is the second reader;
  - `fitpace.py` fits per-line speeds (cap 1.35) to the words-per-second rule.
- The scene renders frame-exact per beat, motion-blur sub-frames per beat
  (heavier only on the huss slams and the spin). This costs 3–17 s a frame on
  SwiftShader; about 2 h for the whole film.
- The mix (`sound7.py`): three stems, cues placed from the timeline's own
  events, a voice-keyed duck, and a true-peak limiter fitted to −14 LUFS.

**Lessons:**
- Projecting 3D points for overlays (tags, hearts) needs
  `cam.updateMatrixWorld()` first. The renderer only refreshes the camera
  when it draws, so a layout pass without a draw (or the last motion-blur
  sub-frame) reads the previous camera.
- A `// comment` appended to a long one-line statement silently disables the
  rest of that line. This happened three times; put comments on their own
  line.
- Background shell commands are killed after 2 h. Start long renders and the
  local web server with `setsid nohup … &`, and re-arm a log monitor every
  30 min.
- A tick or click on a huss breath's onset erases the "h" (it reads as
  "push"). Keep it 30 ms after the onset at 0.15 of the breath level, as the
  huss README says.

### "Maple Street" (v8), 2026-12-03: bright daytime, houses and neighbours

**The owner's brief:** "another video, same type of vibe and situation where
clipping is praised, but bright and colorful and daytime, and show houses with
people around. Keep the huss part in there as well."

**Approvals, in order** (each was a real stop):
1. The script "Maple Street": 30 beats, 157 words. Owner: "perfect getr
   started". The voices stayed as in "The chest" (Tyler `am_adam` at 1.045,
   Mia `af_bella`, Jade `af_heart`). Measured, it runs 57.7 s.
2. The look: storyboard sheets, floor plans with the cameras, the cast line-up
   (new: the mailman, Mrs. Kim, the lemonade kid, a garden gnome). Owner:
   "approved, go ahead".
3. The rough cut. Owner: approved, with a note: "everything is a little too
   zoomed in and there is a lot of instances where characters are overlapping
   and it does not look good; fix everything when making the final; otherwise
   the story is good". The final widened every shot and restaged the ones where
   anyone stood in front of anyone (below).

**What is in it:** the famous mailman (gold 10M tag, a squirrel clip),
neighbours filming each other, a lemonade stand that takes views, an ice cream
truck that plays clips, Mrs. Kim's gnome with a fan club; Tyler (grey 9) on his
porch; the huss twice (`promo/huss`, unchanged: the porch, then the hammock
where Highlightz stacks clips by itself, nothing under it); the mailman leaves
him a box with a laptop running Highlightz; the street's phones buzz and his
tag rolls 9 -> 10M on the drop. The product beats use the real dashboard UI
with invented channels; the claims are the series' usual ones (above).

**QA, as the rules require, plus one new check:**
- The owner's note led to a new per-frame check: each character's on-screen
  silhouette (its meshes' boxes on a 20 px grid), from which overlaps between
  characters and characters cut off by the frame edge are measured. It found
  overlaps in 12 shots and tight framing in 11; after restaging, the largest
  contact is 9% (two figures standing side by side), nobody stands in front of
  anyone, and only the two inserts crop their holder.
- The layout check (captions, tags, faces, hands) passes on every frame.
- Sound: fx onsets <= 11 ms after their events, lines placed to the sample,
  SII min 0.80 (mean 0.90; the drop sits ~18.5 dB under its lines), music
  17.5-19.9 dB under every line, no clicks, -14.0 LUFS, true peak -1.6 dBTP.
  Both huss triplets read "Hush! Hush! Hush!" in speech-to-text on the final.
- Judgement calls (in the self-check delivered with the video): beat 17 at
  2.55 words/s (faster speeds garbled "laptop"); three captions 1 frame late
  (the 8-frame rule); a saturation lift on the picture for "bright and
  colorful".

**How it was built:** as "The chest" (sources in the session scratchpad, `ep8/`
and `town/e8/`, deleted with the container). Daytime needed a sky dome, a
direct sun with shadows, a soft face key on close shots and a saturation lift
after tone mapping (ACES greys the sky and pastels). About 2 h to render on
SwiftShader, and 1.5 h more for the re-render of 24 beats after the note.

**Lessons:**
- In a 9:16 frame, figures side by side run out of width fast. Stack them in
  depth (nearer ones lower in frame) or space them out, and measure overlaps
  per frame instead of judging from a few stills: the owner sees every frame.
- Frame wider than feels natural on a monitor. Close-ups read as "too zoomed
  in" on a phone; medium and wide shots carry this series.
- A high camera from across the street, square on to the house, separates a
  passer-by on the sidewalk from someone on the porch.
- The container restarts every hour or so: check the local web server before
  each render (`curl` it) and restart it with `setsid nohup`.

**v2, after the owner watched v1:** "the scale of everything is messed up,
people are as big as the houses... the garden gnome is giant and his hat is
messed up... the people are wayyy bigger than the lemonade stand... things are
also still too zoomed in". The figures had been built at the house-rules size
(5.5 units) but the street was built for a person of about 2.5 (doors 3.1,
walls 6.2). v2 scales every person and the dog to 0.45, rebuilds the props to
the same scale (gnome knee high, the stand's counter at waist height, chairs,
grill, car, mailboxes, hammock, table), refits the gnome's hat (a cone seated
on a band, the face clear), and re-frames every 3D shot wider (the huss, the
box and the wink shots twice). Mrs. Kim now stands beside her gnome, so his
size reads against a person: he comes to her knee. The script, voices,
timings and mix are unchanged; 26 of the 30 beats were re-rendered (the four
flat screen inserts kept). QA as v1: the layout check passes on every frame,
no two characters overlap anywhere, the sound checks are unchanged.

**v3, the owner's note on v2:** "you need to say a highlightz.app pro
subscription when you mention it so it makes more sense to people". Beat 17
now says "Inside: a laptop with a Highlightz dot app Pro subscription." (the
owner chose this over the shorter "Inside: a Highlightz.app Pro
subscription", knowing the beat runs 3.27 s, over the 2.7 s pace cap). Pro is
a real sellable plan (`src/billing/plans.py`). Read at 1.15 like the old line;
whisper word-perfect. Beat 17 was padded so everything after it moves by
exactly 38 frames: every other segment was reused unchanged, only beat 17 and
the end card were re-rendered, and the mix was rebuilt on the new timeline.

**Caption bug found on the way (fixed in v3):** the caption builder turns
"highlightz dot app" into one chunk (HIGHLIGHTZ.APP) but took the word stamps
one per spoken word, so every chunk after it in that line popped early: in
v1/v2 the end card's "ASK THE" came up 25 frames early (on "dot"). The QA
missed it because it matched each chunk to the nearest stamp of any word. Now
the stamps are merged the same way, and the QA matches each chunk to its own
first word. "The chest" (v7) has the same early end-card captions ("BEFORE" on
"dot", "YOUR DOG DOES" on "app"); not re-done unless the owner asks.

**Lesson (v2):** build the figures to the world, not to a number from another
set. Before the look stop, put a person beside a door, an eave, the main prop
and a small prop in one still and check the ratios against real life (a door
is about 1.2 x a person, a gnome about knee high, a counter at the waist).
The owner sees scale before anything else.

### "Clipping Pays" (v10), 2026-12-04: the Campaigns marketplace

**The owner's brief:** a script that says "in this town, people clip for
money; the more views you get the more money you get", ends on "oh wait, this
is just highlightz.app", explains the marketplace (making money by clipping
streamers), and announces a real streamer's clipping campaign as "soon to be
announced" with a three-place prize pool. Keep the viral huss and the
blocky-figure story. The owner sent the streamer's logo and their prize
amounts, and gave the pronunciation of the name. These stay out of this file
because the repository is public: the logo, the name and the amounts are in
the session's working files and in the ad.

**Approvals, in order** (each was a real stop):
1. The script (30 beats). Owner: "approved", with the pronunciation of the
   streamer's name.
2. The look: storyboard sheets, floor plans, the logo card. Owner: "approved".
3. Rough cut 1. The owner's notes:
   - "the mailman is floating on his chair"
   - "grandmas hottub water is brown"
   - "the laptop goes through the main characters legs"
   - "when explaining the campaigns talk a tad slower"
   - "make it say post to tiktok, reals AND shorts"
   - "some parts of the video the talking speeds up randomly ... I want it to
     have the same pace the whole time"
4. Rough cut 2 (all six fixed). Owner: "approved, go ahead and make the
   final". The final is a byte copy of that file.

**What is in it:**
- A town where view tags carry cash pills: the mailman retired on a lounger,
  Grandma in a hot tub, Biscuit's two-story doghouse, and Tyler at 12 views
  and below zero.
- The huss twice (`promo/huss`, unchanged).
- A record-scratch freeze that pulls back into a laptop running Highlightz.
- The real Campaigns screens: the grid, a campaign page with a pasted link,
  the leaderboard climbing, the winners. They come from a throwaway local
  store with invented streamers and clippers.
- The stream monitor for "Highlightz Pro even catches the moments for you".
- The streamer's logo slam, the campaign's podium with the prizes, and the
  end card.

**Marketplace claims, checked against the code:**
- Streamers fund campaigns, and the budget is the prize pool.
- Any account can join and enter by pasting the link to its own TikTok,
  Instagram or YouTube post. Posting from Highlightz is Pro.
- The top places win.

**Rough cut 1 fixes, and how they were found:**
- **Floating mailman:** he hovered about 0.5 units above the lounger. The
  thighs of a seated figure sit at its hip height (2.0 of its own units), not
  at its origin. A probe now prints world boxes of the parts that must touch:
  `contact.cjs` reads them through `window.__dbg`.
- **Brown water:** the water disc sat inside the tub's closed cylinder. The
  wooden top cap covered it, so the tub looked filled with brown. The water
  now sits just above the cap, opaque.
- **Laptop through the legs:** `tylerSit` put the laptop at 2.05 of Tyler's
  units, inside his thighs (top 2.5). This placement came from ep8 and is the
  same in "Maple Street". Now it is 2.53.
- **Pace:** the pace fit had sped some lines up (to 1.35) to keep them inside
  the 2.8-3.7 words/s window. That is what the owner heard as random
  speed-ups. Every line is now at its voice's base speed (`vo/speeds.json`
  empty). The campaign lines get 0.1 s more pause after each one.
- **Length:** at the slower pace the runtime came to 60.2 s, so both huss
  beats became 1.6 s (from 2.0) and the scratch freeze 0.85 s (from 1.0). Ten
  spoken beats now sit outside the words/s window. This is recorded as the
  owner's call.

**QA:** the layout check passes on every frame. No two characters overlap
and none is cut off. Sound: 18/18 checks (`qa10.py`); line 17's ka-ching was
lowered 4 dB so the line clears the clarity floor (SII 0.81). The mix is
-14.0 LUFS with a true peak of -1.5 dBTP. Both huss triplets read "Hush!
Hush! Hush!" on the final.

**Lessons:**
- **Keep one speed per voice.** Fitting each line's words per second by
  speeding it up reads as the voice randomly speeding up. Fit the runtime
  with pauses and sound-only beats instead, and list the pace-window misses
  as judgement calls.
- **Check contact in numbers before the look stop.** Measure seated figures
  against their seats, props on laps, and anything inside a closed shape (a
  closed cylinder's cap hides what is inside it). Do it from world boxes, not
  from one camera angle.
- **Never put a `//` comment inside a one-line JS statement.** It comments
  out the rest of the line: here, a pose and a visibility flag, silently.
  Comments go on their own line.
- **Deliver the approved file itself.** x264 re-encodes of the same segments
  differ from run to run (here PSNR 45 dB), so the final is a byte copy of
  the approved cut, not a re-encode.

### "The Heist" (v11), 2026-12-05: a heist parody for a live campaign

**The brief:** "lets start on another video to promote the campaign like I
made before": the featured streamer's clipping campaign, now live (the same
streamer as "Clipping Pays"; the name, logo and amounts stay out of this
file, as before). The first script ("My Dog Is Winning") got "different
script". This one: Tyler plans a heist on the campaign's prize pool, and the
heist turns out to be the campaign's own steps.

**Approvals, in order** (each was a real stop):
1. The script (30 beats, 152 words). Owner: "approved lets get started".
2. The look: storyboard sheets, the app screens, the floor plan. Owner:
   "approved, make the rough cut".
3. Rough cut 1. Owner: "This video is great just make sure we mention its on
   highlightz.app at the beginning people dont know that". Line 2 now ends
   "on highlightz dot app", with the caption HIGHLIGHTZ.APP and a
   Highlightz.app badge popping under the prize on the map.
4. Rough cut 2. Owner: "approved, finish it and push".

**What is in it:** Tyler's garage at night as the crew's headquarters (one
hanging lamp, a table with a map, a pinboard with red string), Mia, Jade
and Biscuit (sunglasses, never talks). The hook: they are stealing the
prize pool, "Legally." The plan is the campaign: join (free, no card),
clip the streams, post to TikTok, Reels or Shorts with the two hashtags,
then "the hard part": add every clip's link under Your entries. Most views
on one clip wins; Mia goes first; Biscuit wants half. The huss twice
(`promo/huss`, unchanged): Mia clipping, then the crew pasting links. The
real campaign page and leaderboard, from a throwaway local store with
invented clippers. 58.8 s.

**Claims, checked against the code and the campaign page:** joining is
free with no card; posts go on TikTok, Instagram Reels or YouTube Shorts
with the campaign's hashtags; a clip counts only once its link is added
under Your entries (the first rule on the page); the winners are the most
views on a single clip.

**QA after the approval found layout faults, and the final fixes them.**
The layout check had not been run on either rough cut. Run on rough cut 2
it found: captions below the safe zone in beats 2 and 10 (the scene had
set them at y 1420 and 1470; now 1360, as the rules say under a
mid-screen document); a name tag and the post pills reaching x 964-1000
(their clamps used 1000, not 920); hands on the table and two faces in the
caption band (the camera aimed 1.5-3° lower in seven shots, and the
Biscuit close-up framed a little wider); the bag tags and the LIVE logo
overlapping on one cut. Fifteen beats were re-rendered. The story, the
voices and the mix did not change. The final is therefore not a byte copy
of the approved cut; the owner was told.

**Judgement calls left in** (in the self-check): the highlight rings
around four full-width app cards run past x 80-920, because the app
screen fills the frame; one hand near the edge for 5 frames in the
slow-motion walk; three captions 2-3 frames late, held back by the
8-frame rule; the crew staged around one table, partly behind one
another, as approved.

**Checker changes worth keeping:**
- `layout_check.py` skips a hand that is hidden behind something. A ray
  from the camera to the hand (`hidden()` in the scene) found Mia's hand
  "in the caption band" behind a money bag, where nobody can see it.
- A part of another overlay (the LIVE pill on the logo) is declared with
  `of: 'logo'` and not counted as an overlap.
- Frame numbers in the checks use the scene's rounding
  (`int(x + .5)`), not Python's `round()`, which rounds 1048.5 down to
  1048 and made the assembler refuse two beats.

**Lessons:**
- **Run the layout check before every rough cut, not after the approval.**
  "Clipping Pays" did, and its approved cut was the final. Here the checks
  came after the approval, so the final had to differ from what the owner
  approved.
- **Clamp overlays to the safe zone, not to the frame.** Every overlay
  helper should clamp its right edge at x 920, which is where the
  platform buttons begin.
- **A set must sit well inside the sky dome.** The garage first stood at x
  500, where the dome (radius 500) cut through it as a dashed white line;
  it now stands at x 260.
- **Over-the-shoulder shots of blocky figures get blocked** by shoulders
  and hats. Shots at a figure's eyes (its head hidden) read better.

### "The Montage" (v12), 2026-12-06: a training montage before a campaign opens

**The brief:** "Start working on a new one going forward just know its
announced but the campaign starts the 14th and also we added one more
hashtag #clippedbyhighlightz but you dont have to use all of them just one
of them." The same streamer's campaign as "The Heist" (name, logo and
amounts stay out of this file, as before). Three ideas went to the owner;
they picked "Training montage". Approvals, each a real stop: the script
("approved, any one hashtag works"), the look ("approved, make the rough
cut and fix the app bug"), the rough cut ("approved, finish it and push").

**What is in it:** Tyler's garage turned into a gym at dawn (whiteboard,
trophy shelf, wall calendar, tear-off pad, a little treadmill, skipping
rope), Tyler as coach with a whistle and clipboard, Mia with a sweatband
round her hat, Jade, and Biscuit in a red sweatband, there for the snacks. The drills are the campaign: join (free,
no card), clip fast, post to TikTok, Reels or Shorts with one hashtag
(#clippedbyhighlightz, typed out by the scene), and drill four, "the hard
one": every clip's link under Your entries. The huss twice (`promo/huss`,
unchanged): Mia speed-clipping, then the calendar tearing to the 14th. A
montage groove in E major at 124 BPM with two scripted dead stops. The app
screens from a throwaway local store, shown at 80% so every highlight ring
stays in the safe zone. 58.1 s.

**Claims, checked against the code and the campaign as set up:** posting
opens on the 14th; joining is free with no card; any one of the three
hashtags is enough; a clip counts only once its link is added under Your
entries; the most views on a single clip wins. The upload text says to post
the ad before the 14th: after that, "posting opens December fourteenth" is
out of date.

**The final is the approved rough cut, byte for byte.** The lesson from "The
Heist" held: the per-frame layout check ran on every frame before the
render (and found clutter in five shots, fixed before rendering), and the
sound QA ran on the rough cut before it was sent. That QA found three
captions 1-3 frames late, each behind a short chunk held up for 8 frames;
they were re-split (MIA CUTS / THE CLIPS, AND IF WE / LOSE?) or allowed to
pop on the cut frame, and three beats re-rendered, before the owner saw it.

**An app bug found while making it, fixed the same day:** a joined user of
an upcoming campaign saw "You had no entries in this campaign." under Your
entries. It now says "No entries yet. Entries open when the campaign
starts." (`CampaignMyEntries` in `aurora_html.py`).

**Lessons:**
- **A caption chunk of one or two short words** ("MIA", "AND IF") cannot
  stay up 8 frames before the next word starts, so the next chunk pops late.
  Write caption plans with at least two syllables of runway per chunk, or
  let a beat's first chunk pop on the cut frame (`gen_js.py` now does).
- **A camera behind a closed door sees the door.** Every inside shot keeps
  its camera in front of the garage door's plane (z 4.4 or less here).
- **Show full-width app screens at 80%** (`UIK = .8`): the rings around their
  cards then fit inside x 80-920, which "The Heist" left as a judgement call.

### "Pick It Up" (v13), 2026-12-09: a 21-second ad for the campaign

**The brief:** "make it like 'if you saw [the prize] laying on the ground in
the street would you pick it up? Obviously' then mention highlightz campaign
and how we are basically giving away [the prize] for free to the guy in first
place", then "also mention that 2nd and 3rd get money too", then "dont have
awkward pausing in the voice over". It came after "The Goose" (2D, 57.5 s,
Kokoro Adam), whose rough cut the owner turned down as too long. The prize
amount is in the ad and stays out of this file, as before.

**Approvals, in order** (each a real stop): the script (11 lines, with the
2nd-and-3rd line added), the look (two contact sheets, "approved"), the rough
cut ("yes"). Three open questions got no answer and were settled by default,
and told to the owner: the streamer is not named ("the Highlightz
campaign"), the date line stays, and 2nd and 3rd show no amounts.

**What is in it:** 2D, drawn in code (the Goose pipeline: Canvas in headless
Chromium, rendered frame by frame into ffmpeg; Kokoro am_adam at 1.045).
- The cash lying on the asphalt.
- A passer-by stops; a hand snatches it on "Obviously".
- The Highlightz campaign card.
- The gold medal and its prize, then a leaderboard where "your clip" climbs
  to 1st.
- A podium with silver and bronze landing.
- The three steps ticking off: join free, post with #clippedbyhighlightz,
  add the link.
- The calendar torn to the 14th, then the end card.
- The last shot is framed like the first, so it loops.

**Claims:** the same as "The Montage" (posting opens the 14th, free with no
card, one hashtag is enough, a clip counts once its link is added, most views
on one clip wins), plus the owner's own brief that 2nd and 3rd are paid. The
upload text says to post it before the 14th.

**New ways of working, now in the house rules' ad adjustments:**
- Ads run about 20–25 s.
- Each sentence is one TTS take, cut into beats at word boundaries, with
  pauses capped at 0.15 s. Joining half-sentences ("The Goose" did) is what
  makes the pauses sound awkward.

**QA before and after the rough cut:**
- Captions, cue sync (36/36 within a frame), loudness (−14.0 LUFS, −1.5 dBTP)
  and the loop all passed before it was sent.
- After approval the full set ran: A/V sync 0 ms, band-audibility
  intelligibility per take, music 15–20 dB under, clicks.
- That found the ka-ching covering "Obviously" (0.78 → 0.97 once moved
  after the word) and two pizzicato notes cut off without a fade.
- So the final's sound differs slightly from the approved cut; the owner was
  told. The picture is the same.
- Judgement calls are in the self-check delivered with it. Pocketsphinx
  stood in for sherpa-onnx and read back 88% (it hears "dot app" as
  "daughter"), and forced alignment matched every word.

**Lesson:** an instrument note rendered to a fixed length needs a release
fade at its end. A plucked note cut off at 0.35 s left a step the click check
caught.

### "Already Free" (v14), 2026-12-09: the second short campaign ad

**The brief:** "make another with a similar situation make sure you say
highlightz.app campaign in the video though".

**How the idea was found (worth keeping):**
- A first script reused the "Pick It Up" shape with a jacket pocket. Owner:
  "get more creative".
- Three gimmick metaphors followed: a claw machine, couch cushions, a vending
  machine that takes clips. Owner: "nah these are terrible ideas".
- What worked was a real moment the audience lives: watching streams for
  hours for nothing, chat spamming "CLIP IT", nobody clipping. Of three such
  hooks (also "Clip It" and a mom skit) the owner picked "Already Free".
- **Lesson:** pitch hooks from the viewer's own life on stream, not objects
  standing in for the campaign.

**Approvals:** the script ("good"), the look ("good"), the rough cut ("yes").

**What is in it** (19.9 s, the "Pick It Up" pipeline):
- The couch, from 9 p.m. to 3 a.m.
- "EARNED: $0.00" with a moth out of the wallet.
- An invented streamer (zane_plays) falls off his chair while chat spams
  CLIP IT, and the viewer taps Clip.
- The clip flies out and climbs to 42,000 views, lands in a
  "HIGHLIGHTZ.APP CAMPAIGN" card, and takes 1st on the leaderboard.
- The podium, steps, calendar and end card are shared with "Pick It Up".
- It ends back on the couch with "EARNED: $0.00" and loops.
- Music: lo-fi on the couch, a dead stop for the stream moment, the groove
  from the clip, lo-fi again on the last line so the loop is seamless.

**Claims:** as "Pick It Up". The upload text says to post it before the 14th.

**QA:** the full set ran before the rough cut was sent, so the final is the
approved cut byte for byte. Judgement calls are in the self-check:
- The pocketsphinx read-back hears "highlightz dot app" as "highlights
  daughter". The owner was asked to check it by ear.
- One sentence crosses a cut at a word boundary.
- The chat column reaches x 1000.


## "Clipping bot" pages for Google (2026-12-09)

Owner asked how to come up on Google for searches like "twitch clipping bot"
and "clipping bot", then "yes do it". Nothing on the site used those words,
and competitors rank with one page per phrase.

**What was added:**
- Three public pages, one per phrase: `/twitch-clipping-bot`,
  `/kick-clipping-bot`, `/auto-clipper`. Copy in `bot_content.py`, page in
  `bot_html.py` (the `/compare` look, its CSS and JS reused). The phrase is in
  the title, h1 and description of each.
- Every number on them is computed, never typed:
  - channels from `PLAN_LIMITS`;
  - prices from `plans.price_text`, with "(down from …)" while `was_text`
    has a struck price;
  - Free's hours from `watch_hours`.
- The editing sentence shows only once `_shipped()`. "Posts by itself" shows
  only for platforms that are both `auto_live` and `advertised_live`.
- The homepage title, description and FAQ now say "clipping bot".
- A guide, `/blog/best-twitch-clipping-bots`: chat !clip bots, Discord bots
  and automatic clippers, with sources.
- A "Clipping bot" footer link on every public page, after
  `<!--FOOT_CAMPAIGNS-->` (the Campaigns link must stay next to Blog).
- The pages are in the sitemap, llms.txt, IndexNow and `_OPEN_PATHS`. Their
  routes are registered above the `/{slug}` catch-all.

**Rules the tests hold:** "AI" appears only as "not AI" or "Is it AI?". No
real streamers. The Highlight clips mechanism is not described.

**Owner's part (not code):** Search Console → URL Inspection → Request
indexing for the four URLs; listings (Product Hunt, AlternativeTo, SaaSHub)
and bio links for backlinks. Ranking takes weeks.

Tests: `tests/test_bot_pages.py`.

## Landing scroll lag: --lit lives on the wall, not on <html> (2026-12-09)

Owner: "the landing page seems laggy when I scroll or when I hit the links
fast". Measured in Chromium (Playwright, CPU slowed 4×) on prod's page and
on local before/after, switching each moving part off in turn.

- **The cause:** the scroll wave wrote `--lit` on `<html>` every scroll frame
  (unrounded), and the nav loop wrote it about 10 times a second at rest. A
  custom property on `<html>` restyles the entire document. Its only reader
  is `.wall`'s top hairline. The scroll frame also read seam rects after
  that write, forcing a second layout every frame.
- **The fix:** both writers set `--lit` on the wall element (`wall` /
  `wallEl`). The scroll frame measures every seam before writing and reuses
  those rects. Nothing looks different: the wall's border colour is the
  same before and after (another rule overrides it, which was already so).
- **Result (local, same machine):** choppy frames while scrolling fast went
  from 143 to 46, and when clicking the nav links fast from 69 to 15.
  Style-recalc time while scrolling fell from 7.4 to 2.8 (throttled seconds).
- **Not the cause:** the holiday snow canvases, the 96 twinkling ribbon
  lights, the tag swing and box-shadows. Switching them off made no
  measurable difference after the fix, so they were left alone.

Tests: `test_landing_hero.py::test_lit_is_never_written_on_the_whole_page`.

## Autopilot is a section of the Editor; the tab is called "Editor" (2026-12-09)

Owner: "combine autopilot with the editor call it editor and just have a
section where you can turn on autopilot and mess with the settings there".

- **Nav:** the Autopilot tab is gone. "Clip Editor" is now **Editor** (route
  id still `uploads`), with header "Edit clips for vertical, or let Autopilot
  do it for every clip you accept". Public pages still call the feature the
  Clip Editor; only the app's tab and in-app pointers changed.
- **The section** (`AutopilotSection`, was `AutopilotScreen`) sits under the
  Editor's "Your clips" bar, where `AutopilotStrip` was (the strip is gone).
  Always in view: the switch, the three counts, Settings, "Go through my
  accepted clips now", and Clear queue. **Settings** opens the old screen's
  two tabs ("Posting and activity", "Auto Edit settings"). Open or closed is
  kept per browser in `hz_ap_open` (listed in the Cookie Policy). The App
  builds the section with the live state and hands it to `UploadScreen` as
  `autopilotSection`, so realtime is unchanged (autopilot_changed,
  clip_updated, refetchAll).
- **Old ways in:** the Clip Review chip and the Scheduler's button call
  `openAutopilot()`, which opens the Editor with the section open and
  scrolled into view (`apFocus`). A tab restored on the old 'autopilot' route
  (savedRoute) does the same through a route effect. The header reads
  `HEAD[view]` with a fallback, so an unknown route can no longer throw.
- **Gates:** the section renders nothing when UPLOADS_ENABLED is off or the
  plan lacks the editor. The Editor's own "coming soon" and Pro card ("The
  Editor is a Pro feature", which now mentions Autopilot) cover both.

Checked in Chromium, signed in on a throwaway local admin: nav, switch on and
off, Settings, both old ways in, phone width, no console errors.
Tests: `tests/test_autopilot_label.py` (section, ways in, old route).

## Campaigns marketplace: Clipt's open campaigns under Reach's (2026-12-09) — REMOVED 2026-12-16

**Removed (owner, 2026-12-16: "in the marketplace lets remove the clipt
section their campagins are lame get rid of all of it").** Gone: the "Paying
now on Clipt" section, `GET /campaigns/clipt`, `clipt_campaigns_task` (no
longer started in `src/main.py`), `src/campaigns/clipt.py`, the
`clipt_campaigns_changed` event and its handler, `refetchClipt` in
`refetchAll`, `scripts/clipt_campaigns_check.py` and its tests. Nothing reads
or writes `clipt_campaigns.json` any more; the old file on the server is
harmless and can be deleted. What follows is the history of what it was.


Owner: "I found a site called clipt.ai that runs some campaigns they look
smaller so it could be a good idea to add the to our marketplace", then
"one problem is there is only a few gamers on here so make sure it is known".

- The campaigns are Clipt's at **www.cliptai.com**. clipt.ai is a different
  product (an AI video maker). The dev container cannot reach either.
  `scripts/clipt_campaigns_check.py` (read-only, run from the fetched branch
  with no deploy; `detail` for the markup) showed on production:
  - `/marketplace/campaigns` answers signed out (200, Vercel, ~9 KB of
    server-rendered HTML);
  - robots.txt allows it (only /api/, /admin and sign-in paths are not);
  - the terms say nothing about automated access;
  - under `<h2>Open campaigns</h2>`, one `<li>` per campaign: a link to
    `/c/<creator>/<campaign>` with the title, a `<p>` description, and a `<p>`
    "$1.25 per 1,000 views. Budget $1,000" (or "Budget $1,600" alone).
  - No pictures; 5 open campaigns that day, one of them gaming.
- `src/campaigns/clipt.py` reads that page every 30 minutes
  (`clipt_campaigns_task`, started in `src/main.py`), saves
  `clipt_campaigns.json`, and broadcasts `clipt_campaigns_changed` to
  everyone when the list changes. As with Reach: a read that parses to
  nothing keeps the last good list, a list older than 6 hours is not shown,
  and failures log at INFO. Links only to `www.cliptai.com/c/...`.
- `GET /campaigns/clipt` (marketplace access, declared before
  `/campaigns/{campaign_id}`). The Campaigns tab shows "Paying now on Clipt"
  under Reach's (Live and Live & upcoming filters).
  - Cards: budget, pay per 1,000 views in cents ("$0.50"), the description,
    "Rules & join on Clipt".
  - **Pictures** (owner: "can we get the pictures too or no?"). The list has
    none, but each campaign page publishes its own share image
    (`og:image`, `www.cliptai.com/api/og/campaign?id=...`). That was one
    per campaign on production; `pictures` in the check script prints them.
    - Each campaign page is read once, then daily (`PAGE_TTL_S`), for that
      address only, and only https on cliptai.com is kept.
    - An image on most pages counts as the site's default and is dropped.
    - The browser loads the picture straight from Clipt with no referrer;
      our server never fetches it. (Clipt's robots.txt disallows /api/ for
      crawlers. Our server does not crawl it; a share image is published
      for exactly this kind of display.)
    - No picture, or one that fails to load: the card has no header at
      all, since an empty one read as a placeholder.
  - `gaming` (stream or game words in the title or description) puts a
    **Gaming** label on a card and lists it first.
  - One small muted line says most are not gaming or streams and how many
    are, then to check each campaign's rules on Clipt.
  - In `refetchAll`, and re-read on the event.
- If the section goes empty on production: `journalctl -u highlightz | grep
  clipt_campaigns` says whether the page stopped answering or changed shape;
  the check script's `detail` shows the new markup.

Tests: `tests/test_clipt_campaigns.py` (parses the production markup).

## Site audit, code findings fixed (2026-12-14)

Owner: "do an audit on the site full audit", then "Fix the code items".
Measured on production's public pages in Chromium (axe-core 4.10 for
accessibility); the dashboard locally as an admin and a Free account.
Healthy and unchanged: all 19 sitemap pages 200, gzip HTML, canonicals,
valid JSON-LD, no broken links, no console errors, no phone overflow, HTTPS
and security headers, nothing private exposed, every dashboard tab, 65/65
socket events handled.

- **/static cached and compressed** (`src/dashboard/static_files.py`,
  `CachedStaticFiles`). There was no Cache-Control, and the dashboard script
  (611 KB) went over the wire whole: production's nginx gzips HTML only.
  - Versioned (`?v=`, as `bundle.py` writes the script) means a year,
    immutable; anything else a day.
  - Text files of 1 KB or more are gzipped once per file version and kept
    in memory (the script: 611 KB down to 152 KB). Images and fonts are
    left alone.
  - Same ETag, `Vary: Accept-Encoding`, so 304s still work.
- **Unknown addresses are a 404 page, not /login.** AuthMiddleware sends a
  signed-out request to `/login` only if a route would serve its path
  (`_route_exists`, ignoring the `/{slug}` catch-all and a trailing slash).
  Otherwise it serves `NOT_FOUND_HTML`, which now carries noindex, a
  `<main>` and "Back to Highlightz". `/blog/<anything not published>` is a
  404 too. API callers still get 401 JSON.
- **Tutorial screenshots are WebP** (quality 88): 4.75 MB down to 0.55 MB
  for all 11, and /tutorial from 2.1 MB to about 0.3 MB. The PNGs stay so
  old links resolve. `tutorial_content` names the .webp.
- **Free accounts no longer GET /uploads/auto-edits.** The Editor's
  Auto Edit jobs fetch is gated like `load()` (`editorOpen`). It had come
  back on 2026-12-07 and broke the November audit's rule.
- **Contrast on paper (light) sections, to 4.5:1:**
  - `--paper-ink-3` is #6A6970 (was #77767C, 4.08:1), in api.py's two token
    blocks and tutorial_html.
  - Orange text on paper is #9A5600 (the ember is 1.8:1 there): /compare
    and clipping-bot step numbers, blog list numbers and "!" markers,
    tutorial step numbers, "Tip" labels and plan tags, legal kickers.
  - Blog fit labels lost their opacity, and /opt-out's grey line is
    #8a8a9a.
  - The ember stays on dark sections and for borders.
  - Left as is, on purpose: the landing's signal list and the wall's
    inactive tiles, dim until lit by the animation.
- **Landmarks and headings:**
  - `<main>` on the landing, /compare, the clipping-bot pages, /promote,
    the blog index and /opt-out.
  - Blog "Sources", "More guides" and the closer, and the tutorial's CTA,
    are named regions (aria-label).
  - Tutorial tips are `<div role="note">`, not `<aside>`.
  - Visually hidden level-2 headings (`.sr`) on /compare's cards and the
    platforms guide's list. `test_compare` and `test_blog` allow
    `class="sr"` h2s.
  - The nav logo's alt is empty where "Highlightz" follows it.
  - /compare's empty corner `<th>` is a `<td>`.
  - The opt-out "Log in here" link is underlined.
- **Search titles:**
  - Homepage: "Highlightz — Twitch & Kick Clipping Bot That Clips Live".
  - Homepage description: 152 characters. It keeps "then reframes it for
    vertical and posts it for you", which `_SOCIAL_SWAPS` rewrites while
    posting is held.
  - /auto-clipper: "Auto Clipper for Live Twitch & Kick Streams | Highlightz".
  - Articles can set `seo_title` (the <title> only; the h1 stays). The
    money guide uses it.
- **Permissions-Policy:** camera, microphone, geolocation, payment and usb
  are off. Clipboard, autoplay and fullscreen (the Twitch player) are left
  alone.

**Not code, the owner's:**
- www.highlightz.app has no DNS record, and the certificate covers the apex
  only. To add it: an A record for `www`, then certbot for both names and a
  redirect to the apex.
- nginx shows its version (`server_tokens off`).
- `unsafe-eval` stays in the CSP: the in-browser compile fallback for a
  stale bundle needs it.

Tests: `tests/test_static_cache.py`, `tests/test_not_found_page.py`, plus
updated `test_referrals`, `test_landing_hero`, `test_compare` and
`test_blog`.

## Reviews on the landing page (2026-12-16)

Owner: "lets post our reviews to our page even though we only have a few put
it on our landing page". `_reviews_block()` in `src/dashboard/api.py` renders
them per request into the `numbers` section (under the big figures, above the
guides), as "What clippers say" with the average. Inside an existing section
on purpose: the page keeps its eight sections.

- **Only `reviews.published()`**: the user ticked the consent box AND it was
  published in /admin → Reviews. The admin tab cannot publish a review without
  consent, and that stays (someone's words on a public page is their call).
- Newest first, up to six, never chosen by stars. Star-only reviews (no
  comment) are not shown and not averaged: the average is over exactly the
  cards a visitor reads. Nothing published = no block at all.
- Users' text and names are escaped; the account name never appears, only the
  display name they chose ("Highlightz user" when blank).
- No `aggregateRating` JSON-LD: Google treats a site's reviews of itself as
  self-serving, so the stars stay visible text only.
- Server-rendered, so crawlers read it. The landing page is not a live app;
  publishing shows on the next load. Tests: `tests/test_landing_reviews.py`.

## The first clip, pushed (2026-12-16)

Owner: "how can I push that first good clip harder", then "build all of them
including the free vod scan". The admin Funnel's "Added a channel" → "Got a
clip" step is the number this is meant to move.

- **Live picks on the first screen** (`LivePicks` in aurora_html): 4 busy live
  Twitch channels and 2 Kick ones from `/streams/suggest`'s popular list, one
  tap each through the same add path. Still one input and one button on that
  screen and still **no platform switch** (the 2026-09 decision): the one input
  now also takes a kick.com link. `addOnSide` switches to the side the channel
  streams on so a Kick pick is not added out of sight.
- **The empty Clip Review waits with them** (`FirstClipWait`): each watched
  channel's live score against its clip line (same numbers as the Live Streams
  card), "nothing you watch is live right now" with live picks, the free scan,
  and "Notify me when my first clip lands" (sets the existing `notify_clips`
  pref). Review still never adds a stream: a pick goes through `watchChannel`,
  the hand-off a campaign card's Watch uses (test_dashboard_contract records
  the exception).
- **One free VOD scan per Free account.** `/vod/analyze` lets a plan without
  the scanner through once: claimed (`users.free_vod_used_at`) only after the
  link parses, with no await between the check and the claim; given back if
  the scan fails or is cancelled while running before it finds anything.
  `/me.free_vod_scan` says whether it is there; every change broadcasts
  `free_vod_changed` (handler refetches /me). `/vod/latest?channel=&platform=`
  finds a channel's newest past stream so the scan is one tap. Cost: one scan
  of server time per new Free account (max 12 moments, same caps as Pro).
- **A background tab calls them back**: "(1) New clip" in the title until the
  tab is looked at, and a soft ping for anyone with `notify_clips` on (no email:
  there is no mail service yet).
- Tests: `tests/test_first_clip.py`; the free-tier VOD tests now start past
  the free scan.

## The affiliate programme, public and self-serve (2026-12-16)

Owner: "Build affiliate page", after "a public affiliate page with a recurring
commission" (around 30% had been proposed). **Terms, in one place,
`src/auth/affiliates.py`: COMMISSION_PCT 30, COMMISSION_MONTHS 12, PAYOUT_MIN
$25, PAYOUT_METHOD PayPal.** The page, the portal, Settings (`/me
.affiliate_terms`) and the admin estimate all read them; change them there.

- **`/affiliates`** (`src/dashboard/affiliates_html.py`): public, in the
  sitemap, the /compare design. Hero, how it works, the math (from the Pro
  price), who it is for, what they recommend (claims as everywhere: Twitch and
  Kick live, transparent formula, approve and it posts to YouTube Shorts by
  itself, free plan with no card), the terms, FAQ. "Get your link" goes to
  `/portal`, or `/login?next=affiliate` signed out (`_AFTER_SIGN_IN`). The
  footer link rides site_nav's FOOT_MARK, so every public page has it.
- **Self-serve in `/portal`**: any signed-in account with no code gets a claim
  form (`POST /portal/claim`, `affiliates.claim`): one code per account, never
  a built-in REFERRERS key or a code that already has signups attributed
  (no taking someone's history), plus site words in `_RESERVED`. The admin can
  still assign, change or remove codes as before.
- **Links are `highlightz.app/r/<code>`** now (`?ref=` still works). `/r/` is an
  open prefix: affiliate codes are claimed while the server runs, so the open
  set cannot be fixed at start; the handler 404s an unknown code. Before this,
  an affiliate's /r/ link bounced a signed-out visitor to sign-in and lost the
  referral (only the hard-coded referrers were open).
- **Earnings are an ESTIMATE** (`affiliates.commission_for`): each referred
  account paying now earns 30% of its plan's price per payment in its first 12
  months from `paying_since` (Studio once, monthly plans monthly). Discounts,
  refunds and accounts that paid and left are not in it. The portal and
  /admin → Referrals → Affiliates (new "Earned (est.)" and "Pay to" columns)
  say so. **Payouts are manual**: check Stripe, then pay the PayPal email.
- **Payout email**: `POST /portal/payout`, validated, stored on the user as
  `affiliate_payout_email` (private: the affiliate and the admin only).
- Settings → Account has an "Earn with Highlightz" card (new tab, so the
  dashboard's socket survives).
- **In every top bar too** (owner, same day: "add it to the top menu bar"):
  `site_nav.AFF_TAB` at the NAV marker after Campaigns, marked current on
  /affiliates. To fit, the links sit closer from 1241 to 1599px and the wide
  reading-size bar starts at 1600 (was 1480; it needs ~1570px now), in all
  three copies of the bar's CSS (landing, legal shell, tutorial BASE_CSS).
  Measured: nothing touches or passes the right edge from 1241 to 1920.
- Tests: `tests/test_affiliate_program.py`; /affiliates added to the public
  surface and SEO lists.

### The admin Affiliates tab (2026-12-16)

Owner: "remove the referrals section in the admin portal and redo to
specifically monitor affiliates and just call it affiliates. Put everything
we need in there". The Referrals tab is now **Affiliates** (`panel-affiliates`,
`tc-affiliates`), all from one read of `/admin/affiliates` (rows, summary,
payouts, terms):

- **Tiles**: affiliates, signups (30 days), paying, estimated this month,
  owed (earned less paid), ready to pay.
- **Ready to pay**: owed at least PAYOUT_MIN with a PayPal email, a Copy
  button for the email and **Mark paid** (prompts for the amount, default the
  amount owed, and a note such as the PayPal transaction id). It records the
  payout: `POST /admin/affiliates/{user_id}/payout` →
  `users.add_affiliate_payout` (`affiliate_payouts` on the affiliate's record).
  `affiliates.paid_total` / `owed` take it off, here and in their portal ("Paid
  to you so far", "Owed now"). Those over the minimum with no email are named.
- **Every affiliate**: code, account (and PayPal email), since
  (`affiliate_since`, set when a code is first given), signups, last 30d,
  connected, paying, kept week 2, earned, paid, owed. Buttons: Accounts (who
  they brought in, `GET /admin/affiliates/{user_id}/accounts`, with each
  account's estimated commission from `affiliates.account_commission`), Copy
  link, Mark paid, Remove. The assign-a-code form stays.
- **Payouts sent**: the history, newest first.
- **Referral links with no account**: the hard-coded REFERRERS that no
  affiliate owns (not "direct").
- **Invite links and promo codes** moved, unchanged, to the bottom of Users.
- The admin page has no socket; every action re-reads the tab.
- Tests: `tests/test_affiliate_program.py` (payouts, owed, accounts, admin
  only), `tests/test_growth_hub.py` (the tab).

## YouTube Live, step 1: a server check before building (2026-12-16)

Owner: "can we get youtube live on our platform that would be very nice"
(after reading about a competitor that watches Twitch, Kick and YouTube).

**Not offered to users yet.** `_VALID_PLATFORMS` is still `{"twitch",
"kick"}` and `tests/test_youtube_live.py` pins that. YouTube is switched on
only after `scripts/youtube_live_check.py` passes ON PROD, because YouTube
often refuses servers in data centres ("sign in to confirm you're not a bot"),
and the dev container cannot reach YouTube at all (blocked by its network),
so nothing here has touched the real site yet.

- **No Data API.** The initial-commit `youtube.py` / `youtube_chat.py` used it
  and were never reachable. Its quota cannot pay for live monitoring
  (`search.list` is 100 units against 10,000 a day; liveChatMessages at a 5 s
  poll is several days' quota per stream per day). Both files are rewritten:
  - `src/ingestion/platform/youtube.py`: reads `youtube.com/@handle/live` (or
    `/channel/UC.../live`) and `parse_live_page()` sorts it into live /
    offline / upcoming / **blocked** / unknown. Blocked raises
    `YouTubeBlocked` and unknown raises RuntimeError, so a refusal is never
    shown as "offline". Viewers from `originalViewCount`.
  - `src/chat/platform/youtube_chat.py`: the chat pop-out's continuation
    token, then `youtubei/v1/live_chat/get_live_chat`, choosing "Live chat"
    (every message) over "Top chat". Super Chats, stickers, new and gifted
    memberships go to `hype_cb` (wired to `notify_sub_raid` in
    stream_worker). No chat on a broadcast: run() waits and retries rather
    than returning, since returning would end the capture session.
- **The check** (owner runs it; changes nothing, no restart):
  `cd /opt/highlightz && git fetch origin && git reset --hard origin/claude/handoff-context-n4badl && venv/bin/python scripts/youtube_live_check.py`
  It finds a channel live around the clock (Lofi Girl, Sky News, Al Jazeera,
  ABC News), then runs the page reader, streamlink for 12 s as the recorder
  runs it, and the chat reader for 20 s, and prints one RESULT line.
- **Step 2, once it passes:** clips are capture-only, like Kick (YouTube has no
  clip API). To do: `_VALID_PLATFORMS` and the other two platform checks in
  api.py plus main.py; channel names with a dot (YouTube handles allow one,
  `_CHANNEL_RE` does not); opt-out for YouTube; the recorder is already
  URL-driven; thumbnails from our own video (the Kick way); add-channel UI and
  FirstRun accepting youtube.com links; Clip Review links; then the public
  copy that says "Twitch and Kick" (landing, llms, compare, legal), which
  only changes once it works on prod. If the check says blocked, the options
  are cookies from a signed-in account or a residential proxy: the owner's
  call, not ours.

### YouTube Live, step 1b: the check was refused; signing in with a spare account

The first prod run: `@LofiGirl: blocked (Sign in to confirm you're not a
bot)`. Options given to the owner (spare account's cookies, a paid proxy, or
leave YouTube out); the owner chose "Try a spare account".

- `scripts/youtube_signin.py`: asks for the cookies.txt exported from a
  browser signed in to a SPARE Google account (never the one connected for
  Shorts posting), refuses ("NOTHING WAS CHANGED") anything that is not a
  signed-in youtube.com export, and saves it to `settings.youtube_cookies_file`
  (default `youtube_cookies.txt` at the repo root, `640 root:highlightz`,
  gitignored: it is a sign-in, treat it like `.env`). Never prints a cookie.
- `youtube.py`: `load_cookies()` (re-read when the file changes),
  `request_cookies()` on every page request, `auth_headers()` (SAPISIDHASH)
  on the chat API, `streamlink_config()` writes them to an owner-only
  streamlink `--config` file so they never show in `ps`.
- The check prints "Signed in: yes/no" first and uses the cookies in all
  three steps. Owner's steps: new Google account; Chrome extension "Get
  cookies.txt LOCALLY" allowed in Incognito; sign in to youtube.com in an
  Incognito window; export; close the window WITHOUT signing out (signing
  out kills the cookies); paste the file into youtube_signin.py.
- Sign-ins expire (weeks): when the check or, later, the service logs
  `youtube_blocked`, the fix is a fresh export through the same script.

### YouTube Live, step 1c: the refusal was the first request, not the server (2026-12-22)

Owner: "really youtube is the important one lets build that out. First lets
get back to working on youtube live then we can work on links" (links = one
box that takes any Twitch, Kick or YouTube link; not started).

`www.youtube.com` is now allowed in the dev workspace, so the page and chat
readers were run against the real site for the first time, signed out, from a
data-centre address. streamlink cannot run in the dev container (the local
urllib3 clash that fails `tests/test_streamlink_urllib3.py`), and YouTube's
video hosts are not reachable from it, so **the video step is still unproven
and only prod can prove it.**

- **The page.** YouTube refused the FIRST request of a new visit and served
  the next one, which carried the visitor cookies its first answer set: eight
  fresh visits out of eight, then twenty requests in a row with no refusal.
  The Dec 16 check stopped at its first refusal, which is why it said the
  server was refused. `read_live_page()` now asks again in the same visit
  (`BLOCKED_RETRIES` 2, `BLOCKED_PAUSE_S` 1.5, `attempts` in the answer, log
  `youtube_block_cleared`) before it says blocked. Live, offline, a channel
  that does not exist and viewer counts all read correctly on real channels.
- **The chat.** Works on the real site. Two things found:
  - The first answer after connecting is history (59 messages, the oldest
    over an hour old). It is now counted (`received`, `backlog`) and never
    handed to the engine (`delivered`), or every session would start with a
    false chat spike.
  - **To do before users get it:** YouTube asks for a poll every 10 s, so
    chat arrives in lumps and the engine's 15-second window sees one or two
    lumps. Spread each lump by the messages' own `timestampUsec`, and move
    the clip window back by the delay that adds.
  - Sky News and ABC News have chat switched off (read correctly as no chat);
    Lofi Girl and Al Jazeera have it on, so they come first in the check.
- **The video.** The watch page carries no HLS address for a live broadcast
  now (only `serverAbrStreamingUrl` and adaptive formats), so the recorder
  depends on streamlink's own lookup, and that lookup was refused from the
  dev workspace's address in a fresh visit. Whether prod's streamlink is let
  through, signed out or with the spare account, is what the check answers.
  Asking YouTube for a video address as one of its phone or TV apps to get
  round the check was NOT tried and is not to be built unless the owner
  decides it: it is a different thing from signing in.
- **The check** (`scripts/youtube_live_check.py`) tries every channel before
  it says refused, says when a page was "refused at first, served on request
  N", and its RESULT line now tells a video refusal ("refused the VIDEO ...
  while signed out / even signed in") from any other video failure.
- **Next, by what the check prints on prod:**
  - page, video and chat work: build step 2 (the list under step 1), plus the
    chat spreading above, and pass the cookies file to streamlink in the
    recorder and the audio meter (neither does yet) if the pass needed it.
  - video refused while signed out: the owner does the spare-account sign-in
    (`scripts/youtube_signin.py`, steps under step 1b) and runs the check
    again.
  - video refused even signed in: stop and tell the owner; the remaining
    choices (a paid residential proxy, or leaving YouTube out) are theirs.

Tests: `tests/test_youtube_live.py`.

### YouTube Live, step 1d: prod is refused signed out; the sign-in moves to the admin page (2026-12-23)

The fixed check on prod, signed out: all four channels blocked, three asks
each. So asking again got through from the dev workspace's address but not
from prod's, and the Dec 16 verdict stands for prod: it must be signed in.
The owner then ran `youtube_signin.py`, got the paste prompt, pressed Enter
and cancelled; nothing was saved. Pasting a cookies file into a terminal is
the wrong tool for this owner, and the sign-in has to be redone every few
weeks anyway, so it is now a tab on the admin page.

- **Admin, YouTube tab** (last tab). The six steps are written on the page
  (spare account, the "Get cookies.txt LOCALLY" extension, Incognito, Export,
  close without signing out). Choose the exported file, **Save sign-in**,
  then **Run the check**: the check's own lines appear as it prints them and
  end in its RESULT line. **Remove sign-in** deletes it. The page has no
  socket, so it re-reads on open, on window focus and every 2 s while a
  check runs.
- **Endpoints** (admin only): `GET /admin/youtube` (signed in or not, when
  and where it was saved, the last check), `POST /admin/youtube/signin`
  `{text}` (checked by the same `check_cookies_text` as the script; a refusal
  says "Nothing was changed"), `POST /admin/youtube/signout`,
  `POST /admin/youtube/check` (starts `scripts/youtube_live_check.py` as a
  child process, one at a time, stopped after four minutes). No answer and no
  log line carries a cookie.
- **Two files, newest wins.** The service may write only inside `clips/`
  (the unit's `ReadWritePaths`), so the page saves to
  `clips/youtube_cookies.txt` (`page_cookies_path`, mode 600) and the root
  script still saves to the repo root (`server_cookies_path`). `cookies_path()`
  is whichever was saved last. Remove deletes only the page's file. Both are
  gitignored, and nothing serves `clips/` by file name.
- **Only YouTube's cookies are kept** (`youtube_only`): an export of the
  whole browser also carries the Google account's other cookies, which
  nothing here sends, so they are dropped on save, by the script too.
- **Next** is unchanged from step 1c: by the RESULT line. Works: build step
  2. Video refused even signed in: stop, the remaining choices are the
  owner's.

Tests: `tests/test_youtube_admin.py`, `tests/test_youtube_live.py`.

### YouTube Live, step 2: MOMENTS, not clips (2026-12-23)

**The check on prod, signed in with the spare account:** the live page works,
the chat works, and the video is refused ("LOGIN_REQUIRED: Sign in to confirm
you're not a bot" from streamlink's own lookup). So nothing can be recorded.
The owner was given three routes (moments with no file, leave YouTube out, a
paid residential proxy) and **chose "Moments, no file"**. Do not relitigate:
no recorder, no proxy, and nothing that pretends to be one of YouTube's apps
to get round the refusal.

**What a YouTube moment is.** Highlightz watches a YouTube stream's chat,
scores it with the same formula (chat only: there is no sound to measure),
and when it triggers it stores WHERE in the broadcast that was. In review it
plays in YouTube's own embedded player starting at that second, with an "Open
on YouTube" link to the same second. There is no file: no download, no
Editor, no Scheduler, no Autopilot for a moment, and each of those says why.

- **Who gets it: the admin's switch**, Admin, YouTube tab, "Who gets YouTube
  Live": Nobody (the default), Staff and early access, Everyone.
  `src/youtube_live.py`, a file in `clips/` (`youtube_live.json`), so no
  terminal and no restart. `/me.features.youtube_live` carries it;
  `POST /admin/youtube/offer {mode}` sets it, broadcasts
  `youtube_live_changed` to every socket (handled in `ws.onmessage` by
  `refetchAll()`), and **narrowing it stops the YouTube channels of every
  account that loses it** (`stop_stream_internal`; their moments stay).
- **The dashboard has a third side, YouTube,** only while `ytOn`. Live
  Streams, Clip Review, Clip Library and Settings work on it. VOD Scanner,
  Editor and Scheduler are closed there (`YT_BLOCKED`, `YouTubeNoFile`), in
  the route and the nav alike. Somebody on the YouTube side when it is taken
  away is put back on Twitch, once `/me` has answered.
- **Adding a channel.** The box takes `@name`, a bare name,
  `youtube.com/@name[/live]` or `youtube.com/channel/UC...`
  (`youtube.normalize_channel`; a video link is refused with a sentence, and
  the dashboard now shows a 422's sentence as written, `errText`). A channel
  id is stored as its @name (`YouTubePlatform.handle_for`), since stored
  channels are lowercase and ids are case-sensitive. YouTube is asked once
  whether the channel exists (400 with a sentence if not: this app turns
  every 404 into its "page not found"). If YouTube is refusing the server the
  channel is added as typed. No search and no "live now" list for YouTube.
- **Names with a full stop.** YouTube handles have them, so `_CHANNEL_RE`
  (api) and `_CHANNEL_RE_Q` (job queue) allow one INSIDE a name, never at an
  end and never doubled. Twitch and Kick names are still held to the old
  rule when added (`_TWITCH_KICK_CHANNEL_RE`).
- **The worker** (`stream_worker.py`): a YouTube session starts no audio
  meter and no recorder and takes no hardware slot. It puts
  `youtube_video_id`, `youtube_started_at` and `youtube_latency_s` on the
  stream's record (`_note_youtube_broadcast`, then `stream_updated`), which is
  what a manual "Clip" builds its moment from (`main._force_clip`). An
  offline YouTube channel is looked at once a minute, not twice.
  `YouTubeBlocked` (the server's sign-in ran out) is status "reconnecting"
  with no error toast and a 120 s wait; the Admin tab shows "YouTube refused
  this server ... ago" (`youtube.last_blocked`) until a newer sign-in is saved.
- **One read of a channel's page serves everybody for 45 s**
  (`youtube._page_cache`, a refusal for 90 s), so several workers and several
  accounts on one channel cost YouTube one request.
- **Where in the broadcast** (`src/output/youtube_links.py`, `window`):
  trigger time, less the broadcast's latency (3, 7 or 15 s by its
  `latencyClass`: chat reacts to what viewers see), less how late chat reaches
  the engine, less the usual run-up, counted from `startTimestamp`. A
  broadcast that has run more than 12 hours gets no second (YouTube only lets
  viewers go back 12 hours, and a round-the-clock channel "began" years ago):
  the moment then links to the broadcast itself, and the card says so.
- **Chat in lumps is spread back out** (`youtube_chat.py`): YouTube asks for a
  poll every 10 s; each message is handed to the engine at its own typed time
  plus a fixed delay, using only differences between YouTube's stamps, so a
  wrong server clock changes nothing. Measured on real chats: 15 messages
  from a lump-fed chat arrived at 15 different moments.
- **The record** (`ClipMetadata`): `youtube_video_id`, `start_seconds`,
  `end_seconds`, `embed_url` (on `www.youtube-nocookie.com`, the player's
  privacy-enhanced address; CSP `frame-src` allows it), `platform_url`,
  `thumbnail_url` (the broadcast's picture, not the moment's). `_file_state`
  is `"link"`. `_clip_into_library` (Editor, Scheduler, post now) and the
  fetch endpoint answer 409 with `YOUTUBE_NO_FILE`; approving a moment starts
  neither the library copy nor Autopilot.
- **Legal pages say it only while it is offered** (`_legal_with_youtube`, per
  request): the Privacy Policy's clip-metadata entry (the video id and the
  two seconds, and that no video is recorded) and the Cookies page (YouTube's
  player may set cookies when played).

**Not verified, and only prod or a browser can:**
- A real trigger on a real YouTube broadcast end to end (the dev container
  has no Redis queue running and no long-lived worker). The pieces were each
  run: the page and chat readers on the real site, the worker session with
  fakes, the processor, and the dashboard driven in a browser against the
  real app with a stored moment.
- **Whether YouTube's embedded player honours `start=` on a broadcast that
  is still live.** It does on a finished one. If a live moment opens at the
  live edge instead, "Open on YouTube" (`&t=`) is the fallback, and this is
  the first thing to look at in the staff test.
- The split (`INGEST_WORKERS`, not production): the worker sets the YouTube
  fields on its own mirror and sends `stream_updated`; whether the web
  process copies them onto its record there was not checked.

**Before switching it to Everyone** (none of it is done, on purpose, until
the owner has tried it as staff): the public copy that says "Twitch and Kick"
(landing, llms, compare, tutorial, Terms section 1), an opt-out for YouTube
channels (today's opt-out proves identity with a Twitch or Kick sign-in, and
nothing does that for YouTube), the same-name limit (a stream is keyed by
account and name, so one account cannot watch `name` on Twitch and `@name`
on YouTube at once; Kick has the same limit today), and plan wording (a
moment counts against the review queue and the weekly keep limit like a
clip).

Tests: `tests/test_youtube_moments.py`, `tests/test_youtube_live.py`,
`tests/test_youtube_admin.py`.

## A cleared video no longer leaves a dead player (2026-12-23)

Owner: "3 clips I got from a VOD scan are not playable at all". The clip
window showed a dead `<video>` at 0:00 with Download, Edit and Post offered.

**Cause, verified on prod and reproduced.** `scripts/vod_clips_check.py`
(read-only, kept: it says for each recent VOD scan clip whether its file is
there and whether a browser can play it) showed the files were MISSING, not
broken: unreviewed clips without their video, approved ones with it, the
store near its cap. That is the size cap doing what it is meant to
(`files.trim_to_cap`: unreviewed first, approved last). The bug was that
nothing told an open tab. `has_file` is said when the clip arrives and
`clip_file_ready` turns it on; no event turned it off. On a dev machine: a
real Twitch clip's file plays in the clip window through the real app; with
the file removed behind an open tab the same window is a `<video>` with error
4 and a 404 for `/clips/{id}/file`.

**Fixed, both ends:**
- The store notes every video the cap or the age sweep clears
  (`files.note_cleared` / `take_cleared`; an orphan is not noted). The web
  process announces them every 5 s (`api.cleared_videos_task`, started in
  `main.py`; `announce_cleared_videos`): `clip_updated` with the clip as it
  now is, to its owner only. The record is marked `file_evicted_at` so its
  state reads "expired" (held a while, then cleared to make room) and not
  "the recording missed this"; the mark goes when a file arrives
  (`on_clip_file_ready`).
- The clip window takes a video that will not load off the screen at once
  (`onFileError`, `fileFailed`) and asks the server what is true of that clip
  (`hz_clip_check`, App: `GET /clips/{id}`), once per clip. Then the existing
  paths take over: a viewer's Twitch clip plays in Twitch's player, a VOD cut
  is cut again on opening, Download fetches on demand.

**Not changed, and the owner's to decide if it matters:** how long an
unreviewed clip keeps its video. With the store near its cap that is short
(the guarantee is one hour, `_TRIM_MIN_AGE_S`); approving a clip is what
keeps its video longest, and a bigger disk is what lengthens it for the rest.

Tests: `tests/test_cleared_videos.py`.

## An export is not a post: nothing is added to the Scheduler by itself (2026-12-24)

Owner: "dont make it auto upload to the scheduler when you download a clip".

The Editor's Export downloaded the video, saved the render to the Editor
library, and (for accounts with the Scheduler) also added it to the
Scheduler's queue by itself. So downloading a clip to keep left an item
waiting to be posted that nobody had asked for.

- **Export now downloads and saves to the Editor library, and that is all**
  (`runExport` in `aurora_html.py`; the save stays because the phone's Save
  video and the button below both need the server's copy).
- **Add to Scheduler is a button** in the row under Export, beside Download
  again (`addToScheduler`): it sends the saved render with the ratio and
  length it was exported at, waits for the save before it can be pressed,
  and then reads "In your Scheduler. Open it". The server's `schedule_added`
  is what puts it in every open tab's queue, as before.
- **Wording that said exports arrive by themselves is gone:** the Scheduler's
  first-run step and its empty picker (now "Press Add a clip, or Add to
  Scheduler after exporting"), its header, and three public sentences in
  `api.py` ("The Scheduler takes any clip you send it", not "every clip you
  export").
- **Not changed:** Autopilot, which is the feature whose job is to queue
  clips by itself when switched on, and the Scheduler's own Add a clip and
  Post a clip now. **(Changed 2026-12-28: Autopilot queues, and an export is
  added by itself, only with the Scheduler's own switch on. See "The
  Scheduler's own switch" below.)**

Tests: `tests/test_export_is_not_a_post.py`. Driven in a browser against the
real app: an export made one POST (the save), the queue stayed empty, and
the button added exactly one item.

## Reach campaigns: the launch day on each card, and a read line for the owner (2026-12-24)

Owner: "also make sure we updating the reach campaigns I see a lot on there
that I dont see on mine that just came", then "can we also put the date it
was put out at if possible also".

**What was checked, and what was not.** The reader was run from a dev box
that day, through the server's own code path (`reach.refresh`, httpx): all
three lists answered, and every campaign on any of them was listed, the two
launched the day before on top. So nothing in the code drops a new campaign.
**What production's own server gets from the three pages has not been seen
yet**, and that is the open question: the storefront and Content Rewards
pages were only ever read from a dev box (Reach's own list and the storefront
from production on 2026-12-08, Content Rewards never), and a site can serve
one box and refuse another. If production reads Reach's own list alone, the
newest campaigns are missing, because that list lags the other two by days.
Do not change the reader on a guess: read the line below first.

- **The read line.** Every read keeps how each list answered
  (`reach.sources()`: campaigns from Reach's own list, the storefront and
  Content Rewards, the time, and why a list was not read: "HTTP 403",
  "ConnectTimeout", "not read"). `/campaigns/reach` sends it to admins only,
  and the Marketplace shows them one small line under the Reach heading:
  "Lists read 3 min ago: Reach's own 18 · storefront 26 · Content Rewards 23".
  A 0 there is the answer. A change in those counts counts as a change, so
  `reach_campaigns_changed` goes out and the line is live like the list.
- **The check** (`scripts/reach_campaigns_check.py list`, read-only) now
  starts with how each page answered that box (HTTP status, size, campaigns
  found, and what a refusal said) and ends with the server's saved list:
  how old, what its last read got from each list, and every campaign just
  read that is NOT on it.
- **Production, 2026-12-25 (the owner ran the check):** all three pages
  answered the server, every campaign read was on its saved list, and the
  list was the same one a dev box gets. So production is NOT being refused,
  and the reader was whole at that moment. Still unexplained: what the owner
  saw missing. Two things left to look at before changing anything: whether
  some earlier reads were short (`scripts/reach_campaigns_check.py history`
  reads the server's log for the last six days: reads per day, the campaigns
  each listed, the short ones, every page that failed), and the name of a
  campaign the owner sees on Reach that is not on the marketplace. Also
  looked at that day, from a dev box: Reach's home page, its storefront's
  home page and its other Content Rewards page link more campaigns than the
  three lists, but every one of those not on the marketplace is paused,
  ended or gone, so no live campaign Reach lists in public is missing. Known and
  not yet changed: when ONE list page fails on a read, its campaigns drop
  out until the next good read ten minutes later, while all three failing
  keeps the whole list. If the history shows short reads, hold a failed
  list's last campaigns over (bounded by `STALE_S`) instead.
- **If a list is refused on production:** do not send a browser's name to get
  round it. Ask Reach for a feed, or find another public page that lists the
  same campaigns, and say so to the owner.
- **The launch day.** Each card reads "On Reach · Launched Dec 23"
  (`reachDay`, the viewer's own date format, the year only when it is not
  this one). The time is Content Rewards' launch time for the campaigns on
  its list. The rest are dated from the campaign's own Content Rewards page,
  whose description (JSON-LD) carries `datePublished`, the same moment
  (`reach.published_at`): the page the storefront card links, or the one
  Reach's own campaign page links (`reach.cr_link`, only when it links
  exactly one). Read with the daily page read that already finds the channel
  and the picture, one more page at most, and kept with it, so a campaign
  that later leaves the dated list keeps its date. A campaign nothing dates
  shows no date, never a made-up one. Pages are read BEFORE the sort now, so
  a campaign dated from its page is ordered by that date.
- **A wrong name on the newest campaign, fixed.** "$5,300 Kazlic Clipping
  Campaign" was read as the amount "$5,300 K" and the name "azlic" (so the
  card offered "Find azlic"). An amount's K or M now counts only when it is
  written onto the number (`_AMOUNT`: "$15K" yes, "$5,300 Kazlic" no).
- **Not touched:** the Clipt and Vyro sections, the ten-minute cadence, the
  six-hour stale rule, the Watch and Find buttons.

Tests: `tests/test_reach_launch_dates.py`. Seen in a browser against the
real app with that day's real list: 31 cards, 28 dated, newest first, the
read line for the admin only, nothing overflowing on a phone.

## The price switch, part 1: Pro $25 and Studio $250 for new subscribers (2026-12-26)

Owner, 2026-12-26: "when do the new prices start". Read that morning on the
live site: the "Prices go up Dec 26" notice had come down on schedule
(midnight Pacific) and NOTHING had switched, because only the notice was ever
built. The page was back to advertising "Holiday price drop: Pro was $25, now
$15" on the day it had said the prices would rise. Asked what happens to
people already on Free, the owner said: "give the people using it 2 weeks to
keep it free after that they have to pay". That is the go-ahead for the whole
switch; this section is its first part, the one the owner called the
important one.

- **`scripts/prices_back_up.py`** (on the server; `--check` reports only).
  For Pro and for Studio: the price now sold must be the lowered one ($15 a
  month, $100 a year) or already the old one; the old price ($25 a month,
  $250 billed as often as Studio is now) is the one `.env` remembers
  (`STRIPE_PRICE_ID_PRO_OLD` / `_STUDIO_OLD`), else the product's one active
  price of that amount, else it is made; an archived one is switched back on.
  Both plans are read and checked BEFORE anything is made or written. Then
  one `.env` write with a backup: the two ids swapped and `PRO_PRICE=25`,
  `STUDIO_PRICE=250`. Portal configurations that switch plans offer the two
  list prices. Refuses with NOTHING WAS CHANGED; a second run changes nothing.
- **No subscription is touched.** The promise on the page ("a plan bought
  before then keeps its price", owner 2026-12-21: "Yes, they keep it") is
  kept by leaving every $15 and $100 subscription exactly where it is. After
  the swap `_OLD` holds the LOWERED price: read it as "a price no longer sold
  whose subscribers keep their plan" (`plan_for_price` maps it whatever its
  amount). The MRR is Stripe's own figure per subscriber (`monthly_price`),
  so it does not jump.
- **The pages follow by themselves** once the app restarts with the new
  numbers: $25/month and $250/year everywhere, nothing struck, and
  `price_news.current()` is None so no "new lower prices" or holiday price
  pieces. Rendered locally with those settings: landing, plans page, compare,
  llms, Terms, tutorial, sign-in.
- **Never move those subscribers to the new price**, by script or by hand in
  Stripe, unless the owner says the promise has ended.
- Tests: `tests/test_prices_back_up.py`. Not run against the live Stripe
  account (no key here): the owner runs it.

## The price switch, part 2: Basic at $5 replaces Free; two weeks for the people on it (2026-12-26)

Owner, 2026-12-21: "the free tier will be going away after christmas ... Free
will now 5$ a month and the hours things will go away". Asked on 2026-12-26
what happens to the people already on Free: **"give the people using it 2
weeks to keep it free after that they have to pay"**. Decided with the owner;
do not relitigate. Mine, said to the owner and easy to change: the plan is
called **Basic**.

**Nothing changes until the owner runs `scripts/free_to_basic.py` on the
server.** The code is deployed dormant: with `FREE_CLOSED_AT` unset every page
and every rule is what it was (the whole older suite holds that).

**The switch** (`scripts/free_to_basic.py`, `--check` reports only). Finds or
makes the Stripe product "Highlightz Basic" and its $5-a-month price, then ONE
`.env` write with a backup: `STRIPE_PRICE_ID_BASIC`, `FREE_CLOSED_AT=<now>`,
`FREE_WATCH_HOURS_WEEK=0`; then plan-switching portal configurations offer
Basic, Pro and Studio. Refuses with NOTHING WAS CHANGED. **The date is written
once**: a second run never moves `FREE_CLOSED_AT` (that would quietly give
everybody a different two weeks). To undo the close: delete that line from
`.env` and restart; Free is open again exactly as before.

**The rules** (`src/billing/plans.py`: `free_closed`, `had_free`,
`keeps_free`, `floor`, `sellable`, `free_state`):
- **Basic** is Free's numbers, paid: 1 channel, 20 in the queue, 5 Highlight
  clips, 30 kept a week, no VOD Scanner or Editor. Two differences, both
  because it is paid: no weekly hours, and it keeps watching while you are
  away (`pauses_when_idle` False, like every paid plan). In `PAID_PLANS`
  always; in `sellable()` only once Free has closed (ask `sellable()`, never
  `SELLABLE_PLANS`, which is the list while Free is open).
- **`get_plan` has a floor.** Everything that used to "land on free" (never
  subscribed, cancelled, lapsed, finished trial, failing card) lands on
  `floor(user)`: Free while Free is open or the account is inside its two
  weeks, `locked` (zero channels, zero queue) after. Anyone on a plan, staff
  and trials are untouched. `had_free` compares `created_at` with the close;
  a record with no date is an old account.
- **A new account** (created after the close) is `locked` from the start: it
  can sign in, look round and pick a plan. Adding a channel answers 402 with
  the plan to pick. **It has no free VOD scan** (changed 2026-12-27; see "No
  plan, no free scan" below).
- **The two weeks end by the clock**, no event. The reaper's pass (every 5
  minutes) finds the account over its allowance and `_enforce_stream_limit`
  **HOLDS its channels with `hold: "plan"`** (paused, kept, costing nothing)
  instead of deleting them, then `_announce_free_ended` tells it once: a
  toast and a bell note. `_BILLING_HOLDS = ("billing", "plan")`: neither
  restarts on a visit; `_settle_billing_hold` releases both the moment the
  plan allows it (webhook, sweep, reaper). A plan smaller than what was held
  keeps the oldest channels and drops the rest. A subscription that ends with
  no Free under it is held the same way. A deleted account still loses them.
- **The hours are off for everyone** (`FREE_WATCH_HOURS_WEEK=0`, the meter's
  own off switch). Balances and the purchase ledger stay on disk and the
  admin Hours tab still shows them. **Owner's call, not made:** whether
  anyone holding bought hours gets a refund; the Hours tab lists them.

**What people see.** `/me.free` carries the state; `FreeEndBar` shows it under
the header on every screen until the account picks a plan: "The Free plan
ends on January 9, in 11 days" (the viewer's own date, days counted in the
tab), "Your Free plan has ended", or "Pick a plan to start clipping". The tab
re-reads everything a few seconds after the end itself (a timer on
`ends_at`; `/me` is in `refetchAll`, so a reconnect is covered). A held
channel's card reads "paused · pick a plan" with a button to the plans page.
Settings says the same in the plan status row. The plans page
(`/billing/paywall`) shows Basic, Pro, Studio and its headline speaks to
whoever is reading (`_paywall_copy_closed`).

**Every public page follows the switch** and none offers a free plan after it:
landing (plan columns, FAQ, hero, strap lines, meta and share cards, JSON-LD
`lowPrice`), sign-in, compare, tutorial, the three clipping-bot pages, blog,
school, affiliates, llms.txt and llms-full.txt, and the Terms and Privacy
Policy (which name both dates of the two weeks, and take the close as their
effective date). Generated text reads `_free_closed()` itself; literal lines
are swapped at import (`_free_closed_swaps`, `_legal_free_closed_swaps`, the
same shape as `_SOCIAL_SWAPS`), which is right because the switch is written
to `.env` and the app restarts. "Your first scan is free" stays: it is.
/promote keeps "no card": asking for a campaign needs neither a plan nor one.

**Admin:** chips for Basic and No plan; the row's note reads "Free until
<day>" inside the two weeks and "Free ended <day>" after; Basic counts in the
Paying tile and can be granted.

**Not done, on purpose:**
- No email to the people on Free. The bar is in the app; the owner can post
  an announcement and has the copy-emails buttons in Admin.
- The Dec 21 notice module (`price_news.rise`) is left as it is; with the
  list prices back it shows nothing.
- Starter subscribers, the $15 and $100 subscribers: untouched.

Tests: `tests/test_free_closes.py` (the rules, the holds, the script) and
`tests/test_free_closed_pages.py` (a fresh interpreter with the switch set:
every sitemap page, sign-in, plans page and the two llms files; no claim that
was true of Free, and Basic where it should be). Seen in a browser against the
running app with Free closed: an account inside its two weeks, one made after
the close, a Basic subscriber; landing, sign-in and the plans page at desktop
and phone width; no page errors, no sideways scroll. **Not run against the
live Stripe account**, and no real $5 checkout has been made.

## Basic gets 5 VOD scans a month (2026-12-26)

Owner: "lets make it so people get 5 VOD scans a month on the basic
membership".

- **The allowance** is a plan number, `vod_scans_month` (`plans._VOD_MONTH`):
  5 on Basic, 0 everywhere else. Basic does NOT get the scanner itself
  (`vod` stays False): Pro and Studio scan without a count, an account on
  Free keeps its one free scan and nothing more, and an account with no plan
  has none (2026-12-27, "No plan, no free scan" below).
- **A month is any thirty days** (`VOD_SCAN_WINDOW_S`), rolling, for the
  reason the library week rolls: a reset on the 1st would hand somebody who
  joins on the 28th ten scans in a week. Each scan comes back thirty days
  after it was used. The pages say "5 a month"; the scanner says the rest.
- **Counted** in `vod_scans_at` on the account (`users.vod_scan_times`,
  `add_vod_scan`, `remove_vod_scan`), pruned to the window as it is written.
  `/vod/analyze` counts a scan when it starts and only after the link
  parses, re-checking with no await in between so two tabs cannot both take
  the last one. The sixth is refused (403) with the day the next one comes
  back. A scan that fails or is cancelled before finding anything is given
  back, once (`_give_back_free_vod`, which now covers both kinds).
- **Live:** `/me.vod_scans` ({limit, used, left, next_at}; None on any other
  plan) is in `refetchAll` with the rest of `/me`, and every change sends
  the existing `free_vod_changed` event, whose handler re-reads `/me`. No
  new event name.
- **What people see:** the VOD Scanner reads "3 of 5 scans left this month.
  Each one comes back 30 days after you use it"; with none left, "That was
  your 5 scans for this month. The next one comes back on January 13" and an
  upgrade to Pro. Settings lists "5 VOD scans a month". The first-clip panel
  offers a Basic account its quick scan too, saying it uses one.
- **The pages**, once Basic is sold: the plan columns and tables say "5 a
  month" (`plans.vod_text`), the Basic card and the plans page's lead name
  it, and the FAQ, tutorial, school, compare, llms files and the Terms ("5
  scans of past broadcasts in any 30-day period") say it. With Free open
  nothing changes: Basic is not shown and Free's cell is still "1 free scan".
- To change the number: `PLAN_LIMITS["basic"]["vod_scans_month"]`. Every
  page and the scanner read it.

Tests: `tests/test_basic_vod_scans.py`. Seen in a browser against the running
app: a Basic account with three left, one with none (card with the date, no
picker), a new account (its one free scan), desktop and phone, no sideways
scroll.

## The school: accounts, warming up, and the algorithms (2026-12-30)

Owner: "can you talk about setting up accounts more in the clipping school it
is a question a lot of people ask about. Do real research about warming up
accounts, if you have to or not and talk about the algorithms".

Fifteen lessons now (`learn_content.py`). Order: 2 set up your clip accounts
(rewritten), **3 `warm-up-a-new-account`** (new), ..., 7 edit, **8
`how-the-algorithms-work`** (new), 9 post it right, ...

- **The answer on warming up is no**, and the lesson says it in its first
  word. No app's help pages ask for it, no published test shows it helps, and
  most guides that teach it sell warm-up tools, phones or accounts. Sources
  for and against are both cited. What does hold a new account back: bot-like
  behaviour, reposts, duplicate files, an under-16 birth date on TikTok.
- **The accounts lesson** covers each app's settings (TikTok: one email or
  phone per account; YouTube: phone verification, two channels per number a
  year; Instagram: professional account and Account Status), how many
  accounts, when to add one, and not buying aged ones.
- **2026's rules on reposted clips**, which the school did not have and which
  matter most to clippers: Instagram (30 April) stopped recommending accounts
  that mostly post other people's content, and borders, watermarks, subtitles
  and credits do not count as changes; YouTube (1 October) cut the reach of
  Shorts re-uploaded with nothing added, templates included. "Grow without
  getting banned" quoted Instagram's 2022 version and was corrected. The
  lesson says plainly that captions and a crop do not make a clip original,
  ours included: do not write copy that claims otherwise.
- **Unknown, and said so:** how either app treats a clip posted on the
  clipper's own account with the streamer's permission; when TikTok's US
  algorithm will be retrained.
- The per-app ranking block moved out of "Post it right" (one place, so it
  cannot drift). `Lesson.updated` feeds `dateModified`.
- The apps' help pages are not reachable from the dev box: they were read
  through search results on 2026-12-30. Re-check them when editing.

Tests: `tests/test_school_accounts.py`. Seen at desktop and phone width.

## TikTok goes live: the switch asks TikTok first (2026-12-31)

Owner: "tiktok has been accepted for auto post now lets set it up and then
announce it everywhere".

- **`scripts/tiktok_public.py on`** is the go-live, one command: it asks
  TikTok, sets `TIKTOK_AUDITED=true`, sends the in-app update to every
  account once, and restarts. `check` asks and changes nothing; `off` undoes
  it. Whether it has been run on production, and what TikTok answered, is not
  recorded here: `scripts/tiktok_public.py` with no word says which way it is.
- **Why it asks.** On 2026-10-05 the app-review email was taken for this
  approval and every TikTok post failed for six weeks. The script uses an
  admin's own connected TikTok to open one upload with a public setting, the
  exact request an unaudited app is refused, and sends no video. Not a yes:
  NOTHING WAS CHANGED. It never touches a customer's account, and never
  refreshes a login (the running site would be left with a spent token).
- **"Auto post" is not automatic posting.** The approval lets a pressed Post
  go out public. The application told TikTok that nothing is posted there
  automatically, on a schedule or in bulk, and the Privacy Policy says the
  same, so Autopilot and timed posts still skip it (`poster.auto_platforms`,
  unchanged). If the owner wants scheduled TikTok posts, tell TikTok first,
  then collect the person's choices when they schedule.
- **What the pages say when it flips.** Every "TikTok coming soon" goes by
  itself (`release.advertised_live`). Fixed on the way: the landing pill now
  reads "Posting to YouTube Shorts and TikTok is fully live" (it would have
  dropped TikTok without a word), and llms.txt, llms-full.txt and the plans
  line no longer say the Scheduler or Autopilot posts to TikTok.
- **Not verified:** the check has not been run against live TikTok from here.
  That an upload nobody finishes is dropped is TikTok's documented behaviour,
  not something seen.

Tests: `tests/test_tiktok_public_script.py`; pins in the rollout tests updated.

## The school: view jail (2026-12-30)

Owner: "mention things about different platforms like tiktoks 300 view jail or
youtubes 1000 view jail and how to break out of both of them. do good research
on these again as well".

- **New lesson 11, `view-jail`** ("View jail: stuck at 300 or 1,000 views"),
  after "Read your numbers". Sixteen lessons now. Linked from the warm-up and
  numbers lessons and the glossary.
- **What the research found:** getting stuck is real, a fixed limit is not.
  No app describes one. A 2026 count of 512,411 TikToks (6,955 accounts) saw
  no pile-up at 200; the typical account gets about 330 views. YouTube's Shorts
  lead described a "seed audience" in 2023 and never gave its size. On 27,710
  Shorts from small channels the typical one got 463 views and a third
  reached 1,000.
- **How to break out**, per app: check the clip is allowed in the feed, find
  where people leave, then fix the first second, the length and the kind of
  moment, over twenty clips compared in fives (marked as our advice).
  Reposting the same file and starting a new account are covered with figures
  against both.
- The studies come from companies that sell creator tools and are
  correlations. The lesson says both; keep that note if the figures change.
- **Corrected in "Edit for the phone":** it said the hook, captions and title
  make a clip yours. Under 2026's rules they do not count as original, so it
  now says your own take does.

Tests: in `tests/test_school_accounts.py`. Seen at desktop and phone width.

## The Scheduler's own switch, and deleting an edit from the Clip Library (2026-12-28)

Owner, with a screenshot of the Clip Library's Edited shelf, every card
reading "In the Scheduler": "I have no way to delete these clips", then
"these are clips in my library that went straight to the scheduler. Make it
so that you only get clips in the scheduler if you turn it on in the
scheduler otherwise dont put them there. Also make it so you can delete them
in the clip library".

**What those cards were.** Editor exports from before 2026-12-24, when an
export still added itself to the Scheduler (their `due_at` is 0 and the names
carry the browser editor's "9×16"; Autopilot always sets a time and writes
"9x16"). After that change the one thing still queueing by itself was
Autopilot.

**The switch.** The account preference `scheduler_auto` (`users.PREF_DEFAULTS`),
**off for every account** until it is turned on from the Scheduler screen
("Add edited clips automatically", `SchedulerAutoSwitch`, above Add a clip).

- **Off:** nothing reaches the Scheduler by itself.
  - Autopilot still edits every accepted clip. The render is saved to the
    library (the Clip Library's Edited shelf and the Editor's list) and the
    clip's record is `{"status": "edited", "upload_id"}`. No Scheduler item.
    An edited clip is finished: no pass takes it again (`eligible`,
    `_collect`), "Clear queue" leaves it, and the X in the activity list is
    hidden (the endpoint answers 409 with where to delete it instead).
  - An Editor export waits for its Add to Scheduler button, as since 12-24.
- **On:** Autopilot queues each edit exactly as before (`"scheduled"`, with
  Post to / When / Caption), and the Editor adds an export when its save
  finishes (`schedAutoRef` in `runExport`; the row then reads "In your
  Scheduler").
- Turning it on queues only what is edited from then on. Edits made while it
  was off stay where they are.
- **Add a clip, Add to Scheduler and Post now are untouched:** they are
  somebody pressing a button.
- `runner.queues_edits(uid)` is the one place the server reads it.

**Accounts that had Autopilot posting for them** stop getting new posts until
they turn the switch on (the owner's instruction: off unless turned on in the
Scheduler). Posts already queued still go out. They are told twice: the
Autopilot section says "Edited clips are not put in your Scheduler ..." with a
button to the Scheduler, and the first time Autopilot edits a clip for an
account that has a post it queued, the bell gets one notice
(`runner._tell_not_queued`, once per account: `scheduler_switch_told_at`).

**Live:** the switch saves through `PUT /prefs`; the response is applied at
once (`onPrefs`), other tabs follow the existing `prefs_changed`, and `/me`
(in `refetchAll`) carries it after a reconnect. No new event. The Autopilot
section, the Scheduler line and the Editor all read `me.prefs.scheduler_auto`.

**Deleting an edit.** Each card on the Clip Library's Edited shelf has a
trash button (`EditedCard`). It asks first, in words that say what else goes
(`editDeleteAsk`: "It comes out of your Scheduler too", or "What is already
posted stays up"), then calls the `DELETE /uploads/{id}` the Editor's list
already used: the file goes, its Scheduler card goes, and every tab hears
`upload_removed` and `schedule_removed`. The card goes at once in the tab
that pressed it (`forget` from `useEdits`). **Not while that clip is
posting:** the button is disabled, and `DELETE /uploads/{id}` itself answers
409 while the poster has the clip in hand (`poster._inflight`), for the
Editor's list too. The original approved clip is not touched.

**Wording that changed with it:** the Autopilot section's lines, third step
("Edited" with the switch off) and settings hint; Clip Review's Autopilot
chip; the clip card's badge ("Autopilot · edited"); the FAQ's two Autopilot
sentences and the clipping-bot page's one.

**Not done:** an "Add to Scheduler" button on an edited card in the Clip
Library (today: open it in the Editor, or use the Scheduler's Add a clip for
the original).

Tests: `tests/test_scheduler_switch.py`; `tests/test_export_is_not_a_post.py`
updated (the export's one call is behind the switch). The older Autopilot
tests turn the switch on for themselves, since queueing is what they test.
Seen in a browser against the running app, two tabs: delete asked and done,
the other tab's Scheduler lost the card with no reload; the switch on and off
with the Editor's Autopilot section following in the other tab; phone width,
no sideways scroll. **Not run against a real Autopilot render** (the dev box
has no clip files): that path is covered by the tests with a stand-in render.

## No plan, no free scan (2026-12-27)

Owner, told what a sign-up with no plan could still do: "dont let them get a
free scan".

- **The rule** (`api._free_vod_available`): the one free scan belongs to the
  Free plan. An account whose plan is `locked` (made after Free closed, or
  past its two weeks) scans nothing until it picks a plan. An account still
  inside its two weeks of Free keeps the scan Free came with (owner, asked
  the same day: "no they can keep their one scan"); if it has not used it
  when the two weeks end, it is gone. With Free open nothing changes.
  Basic, Pro and Studio are untouched.
- **What a no-plan account can still do:** sign in, open every screen, read
  the marketplace and the school, and play or download any clip it already
  has. It cannot watch a channel, keep a clip, scan a past stream, or use
  the editor or scheduler.
- **The scanner** (`/vod/analyze`) refuses it with the plans that do scan
  ("Pick a plan to scan a past stream. On every plan: 5 a month on Basic, no
  limit on Pro and Studio."), not with "you have used your free scan".
- **The app:** `/me.free_vod_scan` is False for these accounts, so the bar
  across the top, the first-clip panel and the VOD screen stop offering it.
  The VOD screen shows "Pick a plan to scan a past stream" with Basic's
  count (`/me.free.entry.vod_scans`) and a "See plans" button to the plans
  page. `/me` is in `refetchAll`; no new event.
- **The pages**, once Free has closed, no longer promise a free scan: the
  landing page's VOD block ("On every plan: 5 a month on Basic, no limit on
  Pro and Studio.", `_vod_scan_plans`), the FAQ, the sign-in note, the
  tutorial, the school lesson, the affiliates page and both llms files. A
  plan with neither the scanner nor an allowance now reads "No" in a plan
  table once Free has closed (`plans.vod_text`). With Free open every page
  reads as it did.

Tests: `tests/test_no_plan_no_scan.py` (the rule, the refusal, `/me`, the
screen, and every public page rendered with Free closed and with it open).
Seen in a browser against the running app with Free closed: a new account
(no offer anywhere, the plans card, the scan refused), an account inside its
two weeks (still has its one scan), a Basic account (3 of 5 left), desktop
and phone, no sideways scroll.

## Reviews on the site: a clear choice, and "Ask to publish" (2026-12-26)

Owner: "why cant we use peoples reviews on my site I have like great reviews
I want to use and showcase to people", then "why do they have to tick the box
no one has ticked it yet".

- **A yes is still needed, and that is not changing.** The words are the
  person's, the page is public, and the form told them the review was private
  unless they agreed. The landing block (`_reviews_block`) shows a review only
  when it has consent, the owner pressed Publish, and it has a comment. The
  admin page cannot publish without consent; there is no override.
- **Why nobody had said yes:** the ask was a small unticked box worded like a
  warning, so sending the review meant "private" by default. It was the
  wording, not the reviewers.
- **The form now asks as a choice.** No checkbox. The name field is always
  there, one line says what each button does, and the two send buttons are
  "Send and show it on the site" (the gradient one) and "Send privately".
  "Not now" and "Don't ask again" are unchanged. Same endpoint, same fields
  (`publish_consent`, `display_name`).
- **The owner can ask somebody who already left one, once.** Admin, Reviews:
  a review with a comment and no consent has "Ask to publish"
  (`POST /admin/reviews/{id}/ask`, `reviews.ask`). The reviewer gets a bell
  notice and, the next time the app is open (or at once, if it is), a card
  with their stars and words: "Yes, show it" / "No, keep it private", and a
  name to show (`ReviewPublishAsk`, `POST /reviews/consent`,
  `reviews.answer`). Yes sets consent and the Publish button appears in
  admin; nothing goes on the site until the owner presses it. No is final:
  the row reads "asked, said no" and there is no second ask. A review with no
  comment cannot be asked about, since the site only shows reviews with words.
- **Live:** `/me.review_publish_ask` (in `refetchAll` with the rest of `/me`)
  and the event `review_publish_ask`, sent to the reviewer only, whose
  handler re-reads `/me`. The admin page has no socket; its row changes on
  its own re-read.
- Clicking outside the card only hides it for that visit. It comes back the
  next time the app is opened, until they answer.

Tests: `tests/test_review_ask.py`. Seen in a browser against the running app:
owner asks, the reviewer's open tab shows the card with no reload, they say
yes with a name, Publish appears, the review shows on the landing page; the
form with its two send buttons; phone width, no sideways scroll.

**Not built:** reviews that came from outside the app (Discord, DMs, X).
Those need the person's yes in writing and a way to enter them by hand.

## One contact address: business@highlightz.app (2026-12-16)

Owner (screenshot of ToS section 16): "change this and any other spot that
asks about an email to business@highlightz.app". Every `support@highlightz.app`
is now `business@highlightz.app`: ToS, Privacy (rights requests), cookies
page, the 404/portal error pages, the "Studio not open" message, llms.txt,
the Organization JSON-LD contact point, the tutorial, /promote, the
opt-out confirmation, and Settings' Studio "Direct support" row. Older
sections of this file still say support@; they are history. Use business@
in anything new, and make sure that mailbox is the one being read.

## Pick a past stream (2026-12-18)

The owner asked: "can we build in VODs to the site so people can just select
past VODs". Past Streams (the VOD Scanner tab) now opens with a "Pick a past
stream" card: choose Twitch or Kick, type any streamer's name (or tap one of
the user's own monitored streams under "Yours"), and their recent past
streams are listed with thumbnail, title, date, length and views. Each row's
Scan button runs the same `/vod/analyze` a pasted link does, so plan limits,
the free scan and the job list are unchanged. Pasting a link still works, in
the card below ("Or paste a VOD link").

- `GET /vod/list?platform=twitch|kick&channel=NAME` (signed in): the name is
  cleaned (lowercase, `@` stripped, letters, digits, `_` and `-`, 60
  characters). Answers `{channel, platform, vods: [...]}`, each VOD
  `{id, url, title, duration, created_at, thumbnail_url, views}`. Cached
  120 s per (platform, name), pruned past 500 entries. A wrong platform or an
  empty name is a 400 with a plain sentence.
- Twitch: `list_twitch_vods` in `src/vod/analyzer.py` (Helix users, then
  videos `type=archive`, up to 20). Kick: `list_kick_vods` in
  `src/vod/kick_vod.py` (the channel's `/videos`; rows whose UUID
  `parse_kick_vod` refuses are skipped). Both return `[]` on any failure, and
  the screen then says the streamer has no past streams to show.
- Realtime: the list is fetched when asked for, not on mount, so there is
  nothing to add to `refetchAll()`; scans started from it use the existing
  VOD job events.
- Not checked against the live Twitch and Kick APIs from the dev container
  (no Twitch credentials there, and Kick refuses it); unit tests cover the row
  shaping and the endpoint (`tests/test_vod_picker.py`). If a streamer with
  public VODs shows none on prod, check the server log for the Helix or Kick
  call first.

### Advertised on the landing page and in the tutorial (2026-12-18)

Owner, after confirming the list works on prod: "advertise about this on the
landing page and also throw this in the tutorial".

- **Landing.** A "Missed it live? Scan it after." block (`#vods`) inside the
  Watch section, under the live wall: a div, not a ninth section. Copy on the
  left, the real VOD Scanner screen (`static/landing/tour-vod.webp`, re-cut
  from the new tutorial capture) on the right, "Scan a past stream" to
  `/login` and "Your first scan is free." A "New: Scan any streamer's past
  streams" line above the headline leads to it (on a phone it shortens to
  "Scan past streams", one line like the others). Free's VOD Scanner cell
  reads "1 free scan" on the pricing page, in llms-full and in the
  tutorial's table, and the FAQ answer describes the picker.
- **Tutorial.** The VOD Scanner section walks the picker (Twitch or Kick, a
  name or Yours, Show streams, Scan), the tip covers pasting a link and the
  preset, the note gives Free's one scan. New FAQ "A streamer shows no past
  streams."; the link FAQ names the Kick address too. `08-vod-scanner` is
  re-shot with the picker.
- **`scripts/capture_tutorial_media.mjs` works again.** Since accounts that
  are not in the store are signed out, its minted cookie landed on the
  marketing page; it now writes a throwaway `users.json` with the demo
  account and points the spawned server at it (`LOCAL_STORAGE_PATH`), and
  takes `--only=08-vod-scanner` to re-shoot one screen. It needs
  `node_modules/react{,-dom}/umd/*.production.min.js` (the error says how).
- **Dashboard fix found while filming it.** A Scan pressed in the list
  showed its error in the paste card below and its progress further down
  still, so it looked like nothing happened. The error now sits under the
  row that was pressed, and a scan that starts scrolls its progress card
  into view.

## A VOD scan sends clips, not timestamps (2026-12-18)

Owner: "instead of it putting a moment of the stream it actually makes the
clip ... the highlight clips it has been giving me have been god awful some
are literally 5 seconds long with no context those have to be better and more
accurate ... the thumbnail its just the streams thumbnail I would like it to
be a section of the clip ... the big thing is the first mention though I want
it to send an actual clip".

**The decision this records.** The 2026-12-08 section above said cutting a
detected moment out of the VOD "would widen the Twitch download path" and was
offered, not done; `fetch.py` said eager bulk fetching "needs its own
decision". This is that decision, the owner's, in the words above: every scan
now cuts its moments from the Twitch VOD as it finishes. Still one download
at a time (fetch.py's slot), the same CLIP_FETCH_ENABLED switch, opt-out
check, size cap and copy-never-encode, at 720p60 like the live capture. The
Terms and Privacy Policy say so (all three documents re-dated December 18).

- **The cut** (`src/clips/fetch.py`): a clip record with `vod_cut`
  {vod_id, start, duration} is fetchable; `fetch(..., vod=)` runs
  `streamlink --stream-url https://www.twitch.tv/videos/<id> 720p60,...`
  then `ffmpeg -ss start -i <playlist> -t duration -map 0:v:0 -map 0:a:0?
  -c copy` into the store (`.part`, then renamed). Checked here against a
  local HLS playlist: asked 47.0 s, got 47.2 s, 35 s long, plays. Not yet
  checked against Twitch from this container; `scripts/vod_clip_check.py`
  does one real 40 s cut on prod into a temp folder.
- **The window** (`analyzer._detected_window`): from 25 s before chat first
  crossed the bar (less the 2 s chat lag) to 8 s after the excitement
  settled, 30-60 s; a long run is held to its peak with 40 s of lead-up.
- **Highlights** (`_viewer_clip_groups`, `_highlight_kept`,
  `_highlight_score`): viewer clips within 45 s are one moment; a lone clip
  under 3 views or 15% of the VOD's top, with no chat reaction above the
  VOD's own bar, is dropped (it used to score 55+ for existing). Score is
  log-views on the VOD's scale plus corroboration. A viewer clip of 25 s or
  more stays that clip (fetched as a file); a shorter one is cut again from
  the VOD with context, `[offset - 15, offset + 2 x duration + 8]`, which
  holds it whether Twitch's `vod_offset` is the clip's start (documented) or
  the press of the button (seen in the wild).
- **The scan** cuts each survivor, makes its picture at the moment
  (`thumbs.ensure`, `thumb_at`), sets `thumbnail_url` "" and (for a cut)
  `embed_url` "", and only then sends it (`on_moment`), so the queue gets
  clips one by one. Progress phase `cut` ("Cutting the clips... 3 of 12").
  A cut that fails leaves the moment as before and still fetchable. Kick
  detected moments are unchanged (Kick gives no VOD video); Kick Highlights
  are fetched during the scan too.
- **Dashboard**: the clip window plays the file for a VOD clip even when an
  embed exists; opening one whose file was cleared cuts it again
  (`hz_fetch_clip`, same as Kick Highlights); Watch on the scan card opens
  the clip window; `/me.features.vod_clips` picks the How-it-works text.
- Tests: `tests/test_vod_clips.py`.

### Said on the site (2026-12-18, after prod's check passed)

`scripts/vod_clip_check.py` on prod: CLIP_FETCH_ENABLED on, a 40 s cut from
a busy channel's VOD in 3.4 s at 1280x720 with sound, 15.5 MB, picture made.
Owner then: "yes update the landing page and tutorial". While
CLIP_FETCH_ENABLED is on, the landing's past-streams block
(`_vods_clips_line`), the landing FAQ answer, the clipping-bot page
(`bot_content._vod_clips`) and the tutorial's VOD Scanner section say a
Twitch scan's moments arrive as their own clips (30 s to a minute with the
build-up, picture from the clip) and Kick's link to the VOD; with it off,
the old timestamp wording comes back. The tutorial's "Do you record my
stream?" now mentions the stretch copied from a scanned VOD.

### Kick VOD moments cut too (2026-12-18)

Owner: "make the kick vod moments real clips too". The 2026-12-08 probe
found no Kick VOD video, but it only asked two doors with aiohttp: the list
row's `source` (empty) and `api/v1/video/<uuid>` (405). streamlink 8.4.0 (the
pinned version) has a Kick plugin that reads that same API through its own
TLS adapter and Chromium-style headers (and solves Kick's JS challenge with
a browser when one is installed), so Kick cuts go through it exactly like
Twitch's: `vod_cut.vod_id` is the list row's `video.uuid`
(`kick_vod.fetch_kick_vod_info` now returns it as `video_uuid`; it is not the
v7 id some page addresses carry), `fetch.vod_page` builds
`https://kick.com/video/<uuid>`, Kick's opt-out list is asked. Short Kick
viewer clips are cut again with context; 25 s and longer stay the viewer's
clip. With no `video_uuid`, or a refused cut, moments stay links as before.

**Not proven on prod when pushed.** `scripts/vod_clip_check.py --kick` does
one real Kick cut; if streamlink is refused it tries the other doors (the
API asked directly, the list's `source`) and says which works. The public
copy (landing, FAQ, clipping-bot page, tutorial) still says Kick moments
link to the VOD; change it once that check passes. The dashboard's
How-it-works text is already platform-neutral.

First run of `vod_clip_check.py --kick` on prod: "could not find a busy Kick
channel with a long enough VOD listed". The busy channels it tries are live,
and a live Kick channel's list starts with the broadcast still running
(`is_live`, duration 0); `latest_kick_vod` took that row. Fixed for the
product too: `kick_vod._finished` keeps still-live rows out of the picker and
out of "their last stream". The check now reads each channel's list itself,
prints why it skips one, and uses the first finished VOD.

Second run on prod: kaashplays' 8.8 h VOD; Kick's list now carries a v7 id
(01a283fa-2ec8-7350-...), `api/v1/video/<id>` answers 404 (so streamlink
8.4.0's Kick plugin fails) and the list's `source` is empty. streamlink
8.6.3's Kick plugin has moved to `web.kick.com/api/v1/channels/<channel
id>/videos/<id>` -> `data.recording_url`. Not upgraded (streamlink also runs
live capture; that is its own change): `kick_vod.kick_vod_recording` asks
that address with the site headers, and `fetch.vod_playlist` hands the
master playlist to streamlink as `hls://...` to pick 720p60, then ffmpeg
cuts. Kick `vod_cut` now carries `channel_id`. The check prints which door
answered.

Third run on prod, passed: kaashplays' VOD resolved through Kick's newer VOD
API in 0.9 s (stream.kick.com), a 40 s 1280x720 cut with sound in 0.8 s,
15.6 MB, picture made. So the landing block, its FAQ, the clipping-bot page,
the tutorial, the Terms and the Privacy Policy now say Twitch and Kick alike.

## Admin: Usage tab, who is using it and who has gone silent (2026-12-18)

Owner: "make a new tracking thing on the admin page that tells us who is
actually using the site and who has gone silent".

- **Why a new log.** The admin already had last visit (`_user_last_active`)
  and last sign-in, but a tab left open "visits" all day, and a rejected clip
  is deleted outright, so working through a queue left no trace.
  `src/stats/usage.py` counts, per account per day, the actions that mean use:
  approve, reject (and bulk cull), add_channel, vod_scan, download (the
  `?download=1` press only), edit (clip to the editor), post (schedule, post
  now). Counts and the time of the latest only, no clip, channel or title.
  60 days kept, written at most every 5 minutes and on the idle reaper's tick,
  never raises into a request, deleted with the account
  (`delete_account`). The Privacy Policy's Account information entry says so.
  Hooks are `api._used(uid, action)` at each endpoint's success point.
- **`GET /admin/usage`** (admin only, staff left out): every account in one
  group by the last thing it did (the log, or from before it, its latest
  approved clip's `approved_at`), then its last visit
  (`_usage_group`, pure): Using it (did something in 7 days), Just looking
  (visited in 7 days, did nothing), Never started (never added a channel or
  had a clip, not seen this week), Going quiet (seen 7-30 days ago), Silent
  (not seen for 30+). Each row: plan and paying, what it last did and when,
  actions 7d / 30d, clips kept in 30 days, clips waiting, channels, last
  seen, joined, email.
- **The tab** (Usage, after Users): group chips with counts (hover shows how
  many are paying), Paying only, a filter, Copy emails (of what is shown, for
  a re-engagement email), names open the user drawer. Re-read on open, on
  window focus and every 60 s while on screen (the admin page has no socket).
- The log starts at deploy, so for the first weeks "did" leans on approved
  clips; the lede says the date counting began.

Tests: `tests/test_admin_usage.py`.

**Signed up, not used since (2026-12-21).** Owner: "make a button on my admin
page that can grab every email the user signed up with I need it specifically
for users who signed up and have not used it since". On the Usage tab: an
orange **Copy emails: signed up, not used since (N)** button and a **Not used
since sign-up** chip that shows who they are. The rule is
`_unused_since_signup` (pure): did nothing after its first day, or nothing at
all, and joined at least 3 days ago (`_UNUSED_GRACE_S`); visits do not count;
an account with no join date counts only if it never did anything. Paying
accounts are included (the chip's hover says how many). The server sends the
full list as `unused_emails` (deduplicated ignoring case, newest sign-ups
first), so the button ignores the filters and the 3000-row cap. Same caveat as
the tab: actions before the log began (Dec 18) are known only from approved
clips.

## The Clipping School, /learn (2026-12-18)

Owner: "lets try to make our brand around the clipping software that actually
teaches people how to make money clipping", then "yes build it". The brand
line: "Everyone else sells you a course or a tool. Highlightz is both, and the
course is free."

- **Content** is `src/dashboard/learn_content.py`: eight lessons (how clippers
  get paid; pick a campaign; choose your streamers; catch the moment; edit for
  the phone; post it right; submit, track and get paid; grow without getting
  banned). Each has sources, three "Remember" points and a "Do it in
  Highlightz" step. Figures reuse the blog's checked sources and its pay chart
  (`blog_content.PAY_PER_1K`), so the two cannot disagree.
- **Rules** (held by `tests/test_learn.py`): no income promises; never "AI";
  never where Highlight clips come from; the Editor and Scheduler only while
  shipped (`blog_content._shipped`); Highlightz Campaigns only while
  `CAMPAIGNS_ENABLED` (block kind `("campaigns", on, off)`); plan numbers from
  `PLAN_LIMITS`.
- **Pages** are `src/dashboard/learn_html.py`, built on the blog's CSS, head,
  blocks and close. "Mark this lesson done" lives in the reader's browser only
  (localStorage `hz_learn_done`); the course page counts them. Course and
  LearningResource structured data.
- **Plumbing**: routes `/learn` and `/learn/{slug}` above the catch-all; open
  paths, sitemap, `_PAGE_SOURCE`, the llms.txt list and llms-full (every
  lesson in markdown); unknown `/learn/<x>` is the 404 page, not sign-in.
- **Found from everywhere**: a "Learn" tab on every public bar (before
  Campaigns; `site_nav.LEARN_TAB`) and a footer link after Affiliates; a big
  "Learn to clip for money" card first in the landing numbers band, and "The
  free Clipping School" in the closing row. The landing bar still fits at
  1241px with Campaigns and Affiliates showing (checked in a browser).
- **Deep links**: `/login?next=streams|review|library|vod|uploads|schedule`
  signs in and opens that screen (`_AFTER_SIGN_IN` to `/?view=<screen>`, and
  the dashboard's mount effect calls `setRoute`). A signed-in reader goes
  straight there.

## The editor, simpler (2026-12-18)

Owner: "how can we really make the editor better. Really ideally I want
something super smooth and simple ... reference good and simple editors".
References: StreamLadder (layout, then captions, then export; saved
templates), Opus Clip and Submagic (caption styles as one-click themes,
fix any word), Instagram Edits and CapCut (the preview is the phone). The
panel order the owner chose on 2026-09-16 (style, title, captions, then More
options) is kept; what changed is inside it.

- **Preview is the output's shape**: `.ed-stage` takes `aspect-ratio` from
  the ratio and centres, so a vertical export is a phone on the panel instead
  of a strip inside a wide black box. Drag maths already worked off the
  canvas' displayed size, so framing is unchanged.
- **One gradient button**: Export. Hook here, Play hook, Captions on and the
  More options toggles use a soft "on" state. Notes shortened.
- **Caption looks** (`CAP_LOOKS`): Bold, Boxed, Clean, Big tiles set
  capHi / capUpper / capWord / capSize. Position and size stay under More
  options.
- **Fix words**: each caption line editable; the preview changes at once and
  `PUT /uploads/{id}/captions` saves `{texts, tab}` a moment after typing
  stops. Only text is accepted (`transcribe.apply_text_edits`; changed lines
  spread their words over the line's own span, unchanged lines keep Whisper's
  timings). Broadcast as `captions_ready` with `tab`, and the typing tab skips
  its own echo. Exports, Auto Edit and other tabs use the fixed words.
- **Show app buttons**: an HTML overlay on a 9:16 preview shading roughly
  where TikTok, Reels and Shorts draw their buttons (top 8%, bottom 16%, a
  right strip). Never painted into the export. **Blur Bars captions moved
  from 'low' to 'bottom'** because the overlay showed 'low' sits in that zone.
- **Your last style**: a successful export stores its style in this browser
  (`hz_ed_style`); the next editor open applies it, with "Start fresh" to
  drop it. Uploads carry no channel, so it is one style, not per streamer.
  Auto Edit is never restored.
- **After export**: "Post it from the Scheduler" closes the editor and opens
  the Scheduler (`onOpenScheduler`, passed from App through UploadScreen).
- Cookie Policy lists `hz_ed_style`, `hz_ed_safe` and `hz_learn_done`.
- Checked in a browser on a local server with a real uploaded clip and
  saved captions: looks, Fix words (PUT sent, file updated), export
  (downloaded, saved, added to the Scheduler), the Scheduler button, the
  style coming back on reopen, phone width with no overflow, no JS errors.

**Not done, needs a decision** (said to the owner): start captions
automatically when the editor opens (faster-whisper is one job at a time on
the one server); render exports on the server as MP4 so the tab can close;
find the facecam automatically for Cam + Game; per-streamer saved styles
(needs the channel on uploads).

### Kick Highlights check (2026-12-18)

Owner: "are kick highlight clips working I dont see it working". Kick is
unreachable from the dev box, so `scripts/kick_highlights_check.py` (read
only) runs on prod: CLIP_FETCH_ENABLED, Kick and Twitch Highlights stored
(24 h / 7 days / newest), watched Kick channels, the journal's
`kick_clips_unusable` lines, and Kick's clips list asked exactly as the poller
asks, with the reason any clip fails `_clip_row`'s shape check. Suspect, not
proven: Kick moved its VOD ids and API the same day, and the clip check
expects `clip_...` ids and `clips.kick.com` playlists.

### Tutorial video, "Your First Clip" (2026-12-18)

Owner: "can we make a super simple tutorial video with ai voiceover kokoro
adam you make it yourself and do the needful". Taken, like the ad-style ads'
"use your best judgement for everything", as no approval stops; the owner
was told. 23.5 s, 1080x1920, on the ads page artifact (first card) with its
posting text (AI voice disclosed).

- **Script** (one Kokoro `am_adam` 1.045 take per sentence, 0.3 s gaps):
  how to get your first clip with highlightz dot app / sign in with Twitch
  or Kick / search for a streamer and tap their name / it watches the stream
  live / when chat goes wild the clip lands in Clip Review / press Approve /
  in your Clip Library, ready to download / on Pro the Editor makes it
  vertical with captions / start free at highlightz dot app, no card needed.
  The Scheduler is left out: a local server shows every posting app as
  "soon". Picking a streamer from the search list monitors it at once
  (there is no separate Monitor press), so the line says "tap their name".
- **Picture: the real dashboard**, phone layout (390x844 at 3x), signed in as
  a made-up Pro demo account on a local server, every list served with
  invented data, the live score played over a stub WebSocket, the Editor on
  the made-up "nova" footage with real saved captions. Each step is a
  rounded panel with a tap mark, a ring on the element and a step label.
  The sign-in shot is cropped above the price line (a local server shows the
  default price, not production's).
- **Sound**: synthesized lo-fi bed 17-18 dB under the voice, a click per tap,
  typing ticks, a riser while the score climbs. -14.0 LUFS, -2.0 dBTP.
  Speech-to-text read every line back.

### Kick Highlights stopped around 15 December (found 2026-12-19)

The server's check: Kick Highlights 2,424 in the week before, none in the
last 24 h, the newest 95 h old, while Twitch Highlights kept arriving (410 in
24 h). `kick.com/api/v2/channels/<slug>/clips` still answers 200 but lists
no clips for busy live channels (drb7h, n3on, absi, cuffem) and only years-old
ones for jasontheween; one watched channel answers 404. The list and the
video download both still work for those old clips, which is why the check's
first verdict wrongly said "work": it now needs a clip from the last 24 hours.
Kick moved its VODs to web.kick.com on 18 December; the clips have likely
moved too. `scripts/kick_clips_probe.py` (read only) asks each candidate
address from prod; the fix waits for its answer.

### Kick Highlights fixed: Kick's newer clips API (2026-12-19)

`scripts/kick_clips_probe.py` on prod, four busy live channels:
`https://web.kick.com/api/v1/channels/<channel id>/clips` listed twenty clips
each, the newest minutes old; the old address listed none; `/api/v1/clips?
channel_id=` returned the same site-wide clips for every channel (not used).
- `kick.fetch_clip_list(slug)`: the channel's numeric id from
  `kick.com/api/v2/channels/<slug>` (asked once per process, `_CHANNEL_IDS`),
  then the newer address; the old one only if that fails. `recent_clips`
  and the check script both read it.
- `_clip_row` takes `playback_url` (newer) or `video_url`/`clip_url` (old),
  and `views_count`. The clip id, the clips.kick.com playlist shape and the
  UTC time are unchanged, so the video fetch is the same.
- **Fresh clips only** (`kick.recent_only`, `KICK_CLIP_WINDOW_S` 900 s):
  Kick's list is the newest twenty whatever their age, and nothing upstream
  filtered by age (Twitch asks Helix for the last 7 minutes). Without this the
  first poll after a restart would land hours-old clips as new Highlights.
- Blast radius: the Kick clip poll only. It cannot reduce Kick Highlights:
  the old address returns nothing for live channels, and it stays the
  fallback. Verify after deploy with `scripts/kick_highlights_check.py`
  ("from the web address", RESULT working) and new Kick Highlights in Clip
  Review within a few minutes of a watched Kick channel being clipped live.

### Product Hunt linked from the site (2026-12-21)

The owner is on Product Hunt (`https://www.producthunt.com/products/highlightz`,
the product page, not one launch). A search found neither the listing nor any
link to it from highlightz.app, so:
- `site_nav.PH_LINK` ("Product Hunt", plain text, `rel="noopener"`) closes the
  footer's first group on every public page, through the same `FOOT_MARK`
  replacement as Affiliates and Learn.
- `api.ORG_PROFILES` names it, so the Organization JSON-LD carries `sameAs`.
  Add another profile there only when the owner confirms it is theirs (the
  "Highlightz Official" YouTube channel has not been confirmed).
- Tests: `tests/test_product_hunt.py`. No dashboard change, nothing realtime.
- SEO follow-ups for the owner (not code): answer the Product Hunt thread
  "What is the best AI clipping tool for Twitch and Kick streams in 2026?",
  which ranks for "best twitch clipping bots 2026", and ask users for reviews.

## The prices go back up on December 26: the notice (2026-12-21)

Owner: "put on the landing page that the free tier will be going away after
christmas and the price will be going back to the old 25$ and the old studio
price. Free will now 5$ a month and the hours things will go away also after
christmas as well. The hours thing is less important but the price change
is". Asked and answered the same day: the day is **December 26**, and **a
plan bought before then keeps its price for as long as it stays subscribed**
("Yes, they keep it"). That promise is on the page: whatever does the switch
must NOT move existing $15 Pro or $100 Studio subscriptions.

- **`PRICE_RISE_DAY`** (settings, default `2026-12-26`; empty = no notice).
  `price_news.rise(news)`: until midnight US Pacific going INTO that day, and
  only while Pro or Studio still sells for less (`price_news.current()`).
- **Landing page** (holiday look, `price_news.rise_pieces`): the ribbon
  ("Prices go up Dec 26 · Lock in Pro $15/mo · Studio $100/yr · N days left"),
  the hero pill, the gift tag ("Until Dec 26 · $15 · Back to $25"), the card
  in Pricing (`id="holiday"`, "Lock in today's prices before December 26.",
  the three plans now/then incl. Free $0 then $5/mo, a countdown to the
  rise), each column's tag (Free: "Ends Dec 26 · Then $5/mo, no hour limit"),
  the open FAQ "Are the prices changing?", the closing line. The page script
  takes every piece down at the rise in an open tab (`END` = the rise).
- **Plans page:** the line above the plans says it. **App:** `/me.sale.rise`
  (`for_app`, `ends_ms` = the rise, so `useSale` hides it then); `SaleStrip`
  and `SaleLine` say it; hiding the old strip does not hide this one.
- **"For good" is gone everywhere** (the 2026-12-08 wording): the card, the
  column tags, the FAQ, the fine print, the app's strip and line. The billing
  FAQ no longer says Free "never expires".
- Tests: `tests/test_price_rise.py`; `tests/test_price_news.py` holds the
  plain holiday look with `PRICE_RISE_DAY` empty. Browser: 1440, 390, 360,
  no overflow.

**NOT DONE: the switch itself.** Nothing changes on December 26 except that
the notice goes away. Still to build and run before then (each needs the
owner): Stripe Pro back to $25/month and Studio to $250/year for NEW
subscriptions only (`PRO_PRICE` / `STUDIO_PRICE` back to the list prices, the
old $15 and $100 prices kept mapped to their plans so those subscribers keep
their plan and price); a $5/month plan replacing Free; the free plan's
weekly hours and pay-by-the-hour removed; what happens to existing free
accounts (owner's call, not yet asked).

## The blog is tools only; the advice is in the Clipping School (2026-12-21)

Owner: "get rid of the clipping advice on the blog page and only talk about
tools on there. put all clipping advice in teh school".

- **The blog keeps** the clipping-bot guide, the platform guide (the six
  marketplaces and their requirements; its "Before you join" advice became a
  pointer to lesson 2) and Highlightz Campaigns. Index retitled "Clipping
  tools"; the pay chart section became a pointer to the school with a button.
- **Moved into the school, every fact and source kept:** the money guide with
  its tips (lesson 2 gained the marketplaces one by one and how streamer
  programs pay; lesson 5 the step-by-step edits and "What to edit with";
  lesson 6 how each app ranks a clip, posting times per app and how often),
  the find-campaigns guide (lesson 2: Discord servers, rate cards, the Kick
  gambling warning), and the TikTok and YouTube guides as **new lesson 9,
  `paid-by-the-apps`** ("When TikTok and YouTube pay you"). Nine lessons now.
- **Old addresses 301 to the lesson** (`blog_content.MOVED`, public through
  `moved_paths()` in `_OPEN_PATHS`): how-clippers-make-money -> /learn,
  tiktok-creator-rewards and youtube-for-clippers -> /learn/paid-by-the-apps,
  find-streamer-campaigns -> /learn/pick-a-campaign. They left the sitemap;
  the lessons are in it.
- **Links repointed:** the landing page's "How to make money clipping" (hero,
  numbers band, closing row; the owner's 2026-12-08 SEO phrase) now goes to
  /learn, the band's second card is the clipping-bot guide, the FAQ answer
  names the Clipping School, and the app's Reach panel says "New to it? The
  free Clipping School teaches it." (dashboard.js rebuilt).
- Tests: `tests/test_blog_tools_only.py` (tools only, the four redirects, the
  facts in the lessons, no page links an old address); the blog, tips,
  campaigns, AI-search, AI-brief, landing-guides and school tests updated.
- **For the owner:** in Search Console, request indexing for
  /learn/paid-by-the-apps; the four old blog URLs need nothing (they redirect).

## Reach in the marketplace: every live campaign, newest first (2026-12-21)

Owner: "our marketplace is missing a lot of the new campaigns I need this to be
fixed so we are constantly covering the newest reach clipping campaigns".

**Found (read from this box after the owner allowed Reach's hosts; the pages
are public and the same for everyone):** Reach's own list
(reachclipping.com/campaigns, 37 "Live") lagged its campaigns on Content
Rewards. The six newest (the $20,000 TFUE Tournament campaign launched the day
before, Nalopia & Jacque, TimTheTatMan, Read The Room x CLIX, JNA GOLF, the two
Lacy 30-day pools) were on the storefront and on Content Rewards only, and
`merge()` used the storefront for pay figures alone. Title matching was exact
too, so 21 of 37 rows had no pay figure ("Yusuf7n $2,500 Clipping Campaign" vs
"$2,500 Yusuf7n Clipping Campaign").

**Fix (`src/campaigns/reach.py`):**
- A third list, **contentrewards.com/c/reach** (`CR_LIST`, `parse_cr`): the
  campaigns as data streamed into the page (`self.__next_f.push`,
  `initialPage.campaigns`): id, title ("$$" = a leading "$"), launch time,
  budget, spent, rate (a range like "$0.75–$1" kept as `rate`/`rate_to`) or
  pool, thumbnail, opens/closes. Spent, closed and not-yet-open campaigns are
  left out. `nextCursor` set logs `reach_campaigns_more` (one page held all 23).
- `merge(reach, store, cr)`: one row per campaign from all three. Same
  campaign = the same Content Rewards page, or the same distinctive words
  (`_words`, order and "Clipping Campaign" ignored) and the same amount in the
  title (else budget within 5%): keeps "$20,000 CORE Pool" and "$30,000 CORE
  Pool" apart and the topped-up "$15,000 CORE GAMING" ($19.4K) together.
  Reach's own list gives the streamer name and the Reach page; a title alone
  gives a name for Find only when simple (`_name_from`).
- `newest_first`: by launch time; a row with none counts from when it first
  appeared (`seen`, saved), unless it was there on the first read (`since`).
- `REFRESH_S` 10 minutes (was 30); `MAX_ROWS` 80. App: rate ranges, and
  "Rules & join on Content Rewards" where the card links there.
- **Live read from this box:** 45 campaigns (23 from Content Rewards), TFUE
  first, all 45 with a picture, 15 with a Watch button.
- `scripts/reach_campaigns_check.py list` (read only) prints every campaign the
  marketplace will list, newest first, with the lists it is on.
- Tests: `tests/test_reach_newest.py`; `tests/test_reach_campaigns.py` updated
  for the third read and the 10 minutes.
- **Verify on prod after the deploy:** `journalctl -u highlightz --since "15 min
  ago" | grep reach_campaigns_read` shows `count=` and `from_cr=` (above 0).

## VOD scanner: streamer names suggested while typing (2026-12-21)

Owner: "make it so in the vod scanner where you can look up a streamer it
suggests streamers when you start typing so you dont have to type out the full
name of the streamer".

- The "Pick a past stream" name box (`VodScreen`) is a combobox now: typing
  asks `/streams/suggest?all=1&platform=<pf>&q=` (the Live Streams search:
  Helix on Twitch, Kick's search on Kick), 250 ms after the last key, and only
  the answer to the latest text is shown (`whoQ`). Rows: avatar, name, LIVE,
  game. Click, or arrow keys and Enter, picks one and shows that streamer's
  past streams (`findPast`); Enter with nothing highlighted looks up the name
  as typed, as before. Switching Twitch/Kick re-asks for the other platform.
- `all=1` (`include_watched`, an `Annotated` query alias so a direct call
  defaults to False): channels the user already monitors are suggested too;
  the Live Streams box still leaves them out.
- `.vod-findcard` lifts the card above the "Or paste a VOD link" card, which
  otherwise painted over the list (each glass card is its own stacking
  context, as the Live Streams rail found).
- Nothing new is fetched on mount and no state is shared, so nothing to add to
  `refetchAll` or the socket.
- Tests: `tests/test_vod_suggest.py`. Browser: 1280 and 390, list visible over
  the next card, keyboard and click both open the right streamer.

## VOD scans: the same stream gives the same results (2026-12-21)

Owner: "when you paste a link in the VOD scanner is produces different results
then when you pick from the saved streams why is this the case ... I need them
to be consistent".

**Why (from the code; prod's logs not yet read):** both ways send /vod/analyze
the same VOD id and the same preset (the paste card's select; Kick slugs are
lowercased either way), so the request was never the difference. The scan was:
- Twitch chat (`fetch_vod_chat`): the first page that failed (non-200, a parse
  error, or `comments: null`) ended the fetch, and the scan scored the chat
  before it as if it were all of it. Read live 2026-12-21: Twitch answers
  `comments: null` + "service error" both PAST the end of a VOD (14742 s VOD:
  57 messages at 14741, the error at 14745, 14800, 20000) and on a mid-VOD
  hiccup, so a hiccup looked exactly like the end of the stream.
- Kick chat: a failed window (an exception three times, or any 5xx) was left
  out silently.
- Highlights: both viewer-clip readers answer [] on any failure, so one
  hiccup dropped every Highlight from that scan only.
- By design, not changed: a scan uses the user's learned threshold for the
  channel, so approving or rejecting clips between two scans moves the bar.

**Fix:**
- `_comments_page`: each page asked up to `_PAGE_TRIES` (6) times over about
  30 s; `comments: null` before `duration - 1` is a hiccup and asked again,
  at or past it is the end as before; `video: null` is the end. All tries
  failed: the fetch stops and `report` gets `{"complete": False,
  "stopped_at": offset}`.
- Kick (`fetch_kick_vod_chat`): exceptions and 5xx asked again up to
  `WINDOW_TRIES` (5); a window never answered is counted (`missed_s`); a 4xx
  is an answer, as before.
- Viewer clips read a second time (2 s later) when the first read gives none.
- `chat_note()`: the sentence for what was not read, sent as `chat_note` on
  `vod_progress`, kept on the job (`_on_progress` whitelist, so `/vod/jobs`
  and a reconnect have it), shown on the scan card (`.vod-chatnote`).
  Logged as `vod_chat_incomplete`.
- Tests: `tests/test_vod_consistent.py`; the fake chat readers in
  test_kick_vod, test_vod_clips and test_vod_scan_with_audio take `report`.
- Checked live from this box against gql.twitch.tv: mid-VOD page read, end
  found at and past the VOD's length, a broken request tried 6 times then
  reported.
- To see whether old scans were cut short on prod: `journalctl -u highlightz
  --since "14 days ago" -o cat | grep -E "vod_chat_fetched|vod_gql_failed|vod_gql_parse_error|kick_vod_chat_fetched|vod_viewer_clips_skipped"`
  (the same vod_id with two different `total_messages` is the proof).

### Why the two scans differed, read on prod; re-scans pinned (2026-12-21)

The owner ran the log commands. No `vod_gql_failed`/`vod_gql_parse_error` in 14
days, so the chat retry above was not the cause this time. VOD 2964126946, same
user, scanned at 16:30 and 17:20: chat 25,647 vs 25,640 messages (the same),
but `threshold` 52.2 -> 56.5 (`calibration: profile`: the user had judged the
first scan's clips in between), viewer clips 287 -> 305 (Highlights merged 4
-> 10), candidates 393 -> 344, 60 kept each time. And every scan added its 60
as new clips (random `uuid4` ids), so the queue held both sets.

**Fix (src/vod/analyzer.py):**
- `vod_pins.json` (`_PINS_FILE`, `load_pin`/`save_pin`): per user, platform and
  VOD, the first scan's `threshold`, `spike_mult`, `with_audio` and the viewer
  clips it read. A re-scan within `PIN_TTL_S` (30 days) uses them
  (`calibration: pinned` in `vod_analysis_scanning`) and does not read viewer
  clips again; a pin whose clip read came back empty is filled by a later read.
  Saved right after the viewer-clip read, before cutting, so a scan cancelled
  while cutting still pins. At most `MAX_PINS` (300), oldest dropped. A pin is
  only used when `with_audio` matches (the audio pass changes the bar).
- `moment_id`: uuid5 of user, platform, VOD and the moment's second, so a
  re-scan's moment is the clip already there. Its file is not cut again
  (`clip_files.exists`), and api's `_on_moment` keeps the existing clip, the
  user's approve/reject included: listed on the new scan's card, not added,
  counted or announced (`clip_ready`) a second time.
- Learning still applies to a VOD's FIRST scan, and to every new VOD; only
  re-scans of one VOD are held to its first scan for 30 days.
- Tests: `tests/test_vod_consistent.py` (re-scan after the bar moved, pinned
  viewer clips, empty pin filled, TTL and scope, stable ids, the existing
  clip kept); `tests/conftest.py` isolates `_PINS_FILE`.

## The Learn tab is "Clipping School" (2026-12-21)

Owner: "call the learn tab 'clipping school'". `site_nav.LEARN_TAB`,
`LEARN_TAB_ON` and the footer's `LEARN_LINK` read "Clipping School" (the
address stays /learn). Browser: one row with no overflow at 1260 to 1600 on /,
/learn, /blog and /compare; below about 1250 the bar collapses as before.

## The school and the blog: the gaps filled (2026-12-21)

Owner: "make sure the blog and school are covering everything important".
Checked against what a clipper needs from start to paid; the gaps, now filled:

- **Four new lessons** (13 in all, in this order): 1 how clippers get paid,
  **2 Set up your clip accounts** (`set-up-your-accounts`: one lane per
  account, never impersonate, Creator/Business account for TikTok analytics,
  link accounts to campaigns, 2-step verification, never buy views), 3 pick a
  campaign, 4 streamers, 5 the moment, 6 edit, 7 post, **8 Read your numbers
  and fix your clips** (`read-your-numbers`: swiped away, average watch time,
  retention, sends; what each tells you to change; one change at a time;
  TikTok numbers take 24 to 48 h), 9 submit and get paid, 10 grow without
  bans, **11 Copyright: claims, strikes and fair use**
  (`copyright-claims-and-strikes`: claim vs strike, strikes expire after 90
  days, three can end a channel, fair use's four factors, what to do; "not
  legal advice"), **12 Run a streamer's clip channel** (`run-a-clip-channel`:
  portfolio first, the pitch, pay models without figures, YouTube channel
  permissions, a written agreement), 13 when the apps pay you, which gained
  **Facebook and Snapchat** (both invite-only; Snapchat's own help page).
  X and Instagram were left out: 2026 sources on X's program conflict (it was
  reported replaced in September), and nothing reliable was found for Instagram.
- Cross-references between lessons use titles, never "lesson N" (a test holds
  it: the numbers move when a lesson is added).
- **Glossary** on /learn (`learn_content.GLOSSARY`, 16 terms, each linking the
  lesson that says more), in `course_markdown` too, so llms-full has it.
- **Blog: "Editing, caption and scheduling tools for clippers in 2026"**
  (`TOOLS_SLUG` = editing-and-posting-tools): editors, captions, schedulers
  (the apps' own, Buffer's free plan, Metricool, Later's trial), which to
  pick. Ours only in `shipped` blocks, and no "Approve posts to Shorts" claim
  there (that follows its own switch). The editing lesson links it.
- Tests: `tests/test_school_coverage.py`; counts in test_learn and
  test_blog_tools_only updated.
- **For the owner:** request indexing for the four new lessons and the tools
  guide in Search Console.

## Landing: the poster-size guide links under the figures removed (2026-12-21)

Owner (with a screenshot): "remove this part of the landing page I dont like
how it looks". The `.guides` block in section 3 (Numbers) is gone: "How to make
money clipping", "The kinds of clipping bot", "How we compare to others" and
"Every clipping tool guide on the blog", with its `.guides`/`.guides-all`
styles. Kept: the hero's and the closing frame's link rows (/learn, /compare)
and the big "How we compare to others" under the plans (`.guide-price`, which
still uses `.guide`/`.guide-t`). `tests/test_landing_guides.py` holds the new
counts (money phrase 2, compare 3) and that the block does not come back.

## TikTok can be scheduled (2026-12-31)

Owner: "I want everyone on the pro to be able to access scheduling to yt and tiktok". They
had been told the day before that the TikTok application described posting by hand only, and
asked for it anyway: that is the decision. YouTube scheduling was already open to Pro and
Studio. TikTok was not, because a scheduled card had nowhere to keep the choices TikTok makes
a person take for each video.

**How it works.** Scheduler, open a clip, tick TikTok: the panel asks who can view (no
default), comments/duets/stitches, commercial content and shows the music-usage line, exactly
as Post now does. "Schedule for TikTok" sends `PATCH /publish/schedule/{id}` with
`options.tiktok`; the server checks them with the same function as Post now
(`_clean_tiktok_options`) and adds the `account_id` they were made for. The poster then sends
the clip at its time.

- **One gate:** `poster.tiktok_approved(item)`. No choices, or another TikTok account connected
  since: it does not go there. `auto_platforms` asks it for the due-time worker, Retry and Post
  now on a card alike. **Autopilot still never posts to TikTok** (`release.AUTO`,
  `autopilot.AUTO_PLATFORMS`): it has nobody to ask.
- **Nothing is left out in silence.** A card for YouTube and TikTok without the choices used to
  post to YouTube and read "Posted". TikTok now gets its own failed row saying what is missing
  (`_tiktok_needs`), the card reads "Needs attention", and the week marks a waiting clip "Finish
  TikTok". That row never blocks YouTube's own retry.
- **A restart mid-post** no longer lets TikTok go again by itself (`reclaim_posting_orphans`:
  not retryable for TikTok): it holds the video for minutes before answering, so it has most
  likely gone out, and going again would post it twice.
- **The worker posts for up to three accounts at once** (`ACCOUNTS_AT_ONCE`), one clip at a
  time within an account. It was one at a time for everybody, and a TikTok post can wait three
  minutes. A clip removed or moved while it waits its turn is not posted.
- **The page:** `useTikTokChoices` + `TikTokChoices` are one hook and one box for the Post now
  dialog and the Scheduler panel; change them once. `autoPosting().timed` names what the
  Scheduler posts to (TikTok included), `.and` what Autopilot posts to (never TikTok). A clip
  given its first time with nowhere to go opens its panel. The panel's content no longer
  shrinks (it squashed the caption box).
- **Words:** `_rel_timed()`, `_rel_timed_accounts()`, `_rel_timed_products()` in api.py name what
  goes out at a time; TikTok is in them only while `_rel_tiktok_live()`. The Privacy Policy says
  when a TikTok post goes out, and all three legal pages are dated December 31, 2026. The go-live
  update sent by `scripts/tiktok_public.py on` covers scheduling too.
- **What TikTok is told** is in `docs/tiktok-submission.md`, with the note about scheduling ready
  to send.

Checked in a browser against pretend platforms: scheduled to both and both went out at the time;
TikTok left unanswered, said so, answered, posted; another account connected, asked again and not
sent; phone width; Post now unchanged. Not checked: a real scheduled post on TikTok.

## The facelift (2026-12-31)

Owner: "okay now I want a huge ui facelife. i really want this site super polished and clean. I
want you to look into what makes good sites like mine look more professional I dont want any clunky
ui I want you to change everything but the landing page because I love the way it looks right now
only change what is inside the site".

**The landing page was not touched**: `LANDING_HTML` is byte for byte what it was. Its four product
pictures (`static/landing/tour-*.webp`) therefore still show the OLD app. Retaking them changes how
the landing page looks, so it is the owner's call; it has been offered.

**Then, the same day, of the plain near-black version with one amber button**: "I like the look
but I still want the colors like I had on the other screen I need it colorful and I dont want it
too different so people dont understand it anymore". So what stands is the clean LAYOUT in the OLD
COLOURS, with every button where it was and named as it was. Do not take the colour out again.

**The rules** (held by `tests/test_look.py` and `tests/test_design_tokens.py`):
- **Colour goes through names**, so Kick turns it green and YouTube red: `--grad` (the pink-to-purple
  button, tab badge, switch, bars, avatars), `--grad-soft` (selected), `--lit` (what every panel is
  made of), `--acc` (text and lines). Green is yes and live, red is no and delete, orange (`--warm`)
  is Force clip and a hot score.
- The page is one painted purple ground, lit from two corners and still. No `backdrop-filter`
  anywhere: it made clips judder (measured, `tests/test_player_smoothness.py`).
- Two shadows, `--shadow-pop` and `--glow`, plus a Highlight card's small one.
- **The calendar has no light in it** (owner, 2026-09-19).
- Four corners: 6, 10, 14, 18 px. Nine text sizes: 12 13 14 16 18 20 24 32 44. Sora for titles and
  big figures, Plex Mono for small measurements and times, Inter for everything read. Labels are
  sentence case.
- Sora's equal-width "1" has a slab foot and reads as another font, so its figures are not
  `tabular-nums`; the ones that tick are right-aligned.
- Every control shows a keyboard ring. `all:unset` drops it, which is why the rule is written twice.

**What is different from before the facelift.** The sidebar has names beside its icons, in the same
order (icons only between 701 and 1080 px, a drawer on phones). Live, the bell and the account are
still at the top right. A clip card is in the same order with room to breathe, and Edit has its name.
A watched channel is one row with its Clip button; its raw engine figures are one "Live readout"
beside the chart, in words, open. Clips and edits show their first frame with a play mark
(`ClipVideo`) instead of a black player.

**Owner's earlier wishes kept**: the Highlight purple; the shimmering "Highlight clip" badge in the
VOD Scanner and on Highlightz's own campaigns; calibration said above the score; the calendar with
no aura; Reach's rule line small; Download named, not only an icon; the pink hook row, the trim
handles and the white playhead as three different things. The Highlight cards keep a small
still glow; their pulse went.

**Bugs found on the way and fixed**: "Learned signal weights" drew empty bars; Basic was called Pro
in one place; the platform switch's pill was narrower than its label; a question popup opened with
its first answer ringed, as if picked; the first screen's box collapsed on a phone; "Unlimited live
watching (Free has ...)" was still said on the plans page after Free closed; the Tutorial described a
welcome popup that has not existed since the first screen replaced it.

**Also restyled**: sign-in, the plans page, and the plan-change, sign-out, billing and Google-warning
notices. The admin and affiliate pages already matched.

**The Tutorial's pictures** were retaken with `node scripts/capture_tutorial_media.mjs`, which now
writes the WebP the page uses as well as the PNG, shows live channels with invented game pictures
(`scripts/demo_thumbs`), and says Basic rather than Free. Run it again after changing a screen it
shows.

## Is somebody in the admin page? (2026-12-31)

Two scripts, for when it looks as if somebody got in or is trying to:

- `venv/bin/python scripts/login_check.py` (read-only) reads all of nginx's logs and says who
  opened an admin page and what they changed there, shows the minutes round it for an address that
  was also guessing passwords, sums up the guessers, and lists every account that can open the
  admin page. `/admin` answers 200 to an admin account and nobody else, so one address the owner
  does not know in part 1 is the finding. OPTIONS never counts: the site answers it 200 for every
  address, `/admin` and made-up ones alike, signed in or not (it was read as a break-in once).
  "No sign of it" is not proof (its docstring says why). It prints addresses and account names: for
  the chat, not for this file.
- `cd /opt/highlightz && systemctl stop highlightz && venv/bin/python scripts/lock_admin.py now;
  systemctl start highlightz` ends every sign-in (a new DASHBOARD_SECRET_KEY, so customers sign in
  again once) and gives each password admin a new random password, shown once. It refuses, changing
  nothing, while the site is up or if TOKEN_ENCRYPTION_KEY is not a key of its own: connected
  posting accounts are locked with that one and must not be lost.

Changing DASHBOARD_PASSWORD in .env does NOT change the admin's password: it only makes a first
admin on a server that has none.

The alert `stripe_webhook_invalid` with "Unable to extract timestamp and signatures from header"
means a message with NO Stripe signature: not Stripe. A wrong webhook secret says "No signatures
found matching the expected signature" instead, and that one is a real fault. Do not put the name in
ALERT_IGNORE: it would hide the second with the first.

## Too many wrong passwords pause the form (2026-12-31)

Owner: "create the rule for too many sign in attempts". `src/auth/password_guard.py`, used by
`POST /login` and nothing else. Over the last hour: 10 wrong from one address and that address
waits; 30 wrong from everybody together and password sign-in is paused for an hour. While it is
paused no password is looked at, and the right one gets the same answer as a wrong one
(`?error=signin_paused`). Twitch and Kick sign-in are untouched, so customers never notice.

- **The owner cannot be locked out by somebody guessing.** `hz_staff` (set by every admin sign-in,
  Twitch and Kick included) is now signed and names the account; a browser that has it skips both
  limits and has 10 wrong an hour of its own. An old plain "1" still keeps staff out of the visitor
  counts but opens nothing. The Cookie Policy's row says so.
- **Emails** to ALERT_EMAIL_TO: when the form is paused (at most one every 6 hours) and every time
  an admin account is signed in to with its password (address, browser, the `lock_admin.py` command).
  Not for Twitch or Kick sign-ins, and not for a reviewer's password account.
- Counted in memory: a restart starts from zero. The older limit of 10 presses a minute per address
  (`_check_login_rate`) stays, for load.
- A new test client has the same address as every other: `tests/conftest.py` clears the counts.

Tests: `tests/test_password_guard.py`.

import logging
import os
import shutil
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import model_validator
from typing import Literal

_log = logging.getLogger(__name__)

_DEFAULT_SECRET = "change_me"
_DEFAULT_PASSWORD = "highlightz"


# ── HOW MANY STREAMS THIS BOX CAN CARRY ──────────────────────────────────────
# LIVE streams. This distinction is the whole point and it was wrong for a long
# time: the ceiling used to count REGISTERED channels, which cost almost
# nothing. A channel whose streamer is offline sits in a loop asking "are you
# live yet?" every 30 seconds — no streamlink, no ffmpeg, no chat socket. And
# offline is the normal state: people queue up an evening's roster in advance,
# which stream_worker's own comments call "the normal case". Prod proved it —
# 8 channels registered, load average 0.00, 95% idle. Users were being refused
# on the strength of channels that were costing nothing at all.
#
# Every LIVE stream spawns TWO OS subprocesses, a streamlink pulling an
# audio-only rendition and an ffmpeg decoding it to raw PCM (see
# src/ingestion/audio_meter.py). They are separate processes, so the kernel
# spreads them over every core the machine has — which is why adding vCPUs
# genuinely raises this ceiling rather than doing nothing, as it would if the
# cost sat inside one Python event loop.
#
# THE NUMBER IS MEASURED, NOT CHOSEN. On the original 1-vCPU droplet, eight
# live streams sat at 93.4% of a single core. That is saturation, not capacity:
# it leaves nothing for the web app, the chat sockets or the scoring loop, and
# a box at 100% stops responding rather than degrading. Six per core is that
# measurement with the headroom put back.
#
# Re-measure with scripts/stream_cost.py after any change to the audio meter,
# and set MAX_CONCURRENT_STREAMS explicitly in .env if the derived number is
# ever wrong for a particular box.
_STREAMS_PER_CPU = 6
_MIN_CONCURRENT_STREAMS = 6      # never derive a ceiling below one core's worth
_MAX_CONCURRENT_STREAMS = 400    # a nonsense cpu count must not uncap the box

# How many channels may be REGISTERED per live slot. Registration is nearly
# free, so this is deliberately generous — it exists to stop somebody queueing
# five hundred channels and filling the process, not to ration anything. What
# keeps the box safe when a queued roster all goes live at once is admission
# control at go-live (api.acquire_live_slot), NOT this number.
_REGISTERED_PER_LIVE_SLOT = 4

# ...AND IT STOPS WHERE TWITCH'S BUDGET DOES. Every listed Twitch channel that
# is not live asks Helix "is it live yet?" every 30 seconds (two requests a
# minute, src/ingestion/stream_worker.py), and every live one asks once a
# minute. Helix gives the whole app 800 a minute, shared with making clips. At
# 300 listed and nobody live that is 600 a minute; past it Helix starts
# answering 429 and channels stop being noticed going live, which is the
# product failing for everyone at once. So a DERIVED ceiling never goes past
# this, however high the live limit is set (2026-11-18: the measured live limit
# made a hard maximum of 120 sensible, and x4 of that is 480). A number typed
# as MAX_REGISTERED_STREAMS still wins. Raising this for real means asking
# Helix about 100 channels in one request instead of one each.
_MAX_DERIVED_REGISTERED = 300


def _usable_cpus() -> int:
    """Cores this process may actually use.

    os.cpu_count() reports the HOST's cores, which is wrong inside a container
    with a CPU quota — it would hand a 0.5-core container the ceiling of a
    32-core host. The cgroup quota is checked first for that reason. On a plain
    VM (which is what the droplet is) there is no quota and cpu_count is right.
    """
    try:
        with open("/sys/fs/cgroup/cpu.max") as fh:          # cgroup v2
            quota, period = fh.read().split()
            if quota != "max":
                return max(1, int(int(quota) / int(period)))
    except Exception:
        pass
    try:                                                     # cgroup v1
        with open("/sys/fs/cgroup/cpu/cpu.cfs_quota_us") as fh:
            quota = int(fh.read())
        with open("/sys/fs/cgroup/cpu/cpu.cfs_period_us") as fh:
            period = int(fh.read())
        if quota > 0 and period > 0:
            return max(1, quota // period)
    except Exception:
        pass
    try:
        return max(1, len(os.sched_getaffinity(0)))
    except Exception:
        return max(1, os.cpu_count() or 1)


def default_max_concurrent_streams() -> int:
    """The ceiling this machine can carry, derived from its cores.

    Hardcoding it meant the number was only ever right for the box it was
    written on: it sat at 20 on a 1-vCPU droplet that measured out at 6, and
    would have stayed at 20 after an upgrade to eight times the machine. This
    tracks the hardware in both directions."""
    n = _usable_cpus() * _STREAMS_PER_CPU
    return max(_MIN_CONCURRENT_STREAMS, min(_MAX_CONCURRENT_STREAMS, n))


# ── THE DISK BUDGETS FOLLOW THE MACHINE TOO ──────────────────────────────────
# Two budgets share the one disk, and both were typed as constants for the
# 2-vCPU droplet's 77 GB: 4 GB for every live channel's rolling video buffer
# and 15 GB for the cut clips. The ceilings above grow with a resize; these did
# not, which made the bigger ceiling a promise the disk budget would break:
#
#   * THE BUFFER BUDGET IS A FUSE (see ClipRecorder._prune_loop): past it,
#     capture stops. A live channel's ring is the newest ~190 s of whatever
#     rendition it has, 80 to 200 MB (720p60 at 3.5 Mbps to a 1080p60 source at
#     8.5). At 12 live that is at most 2.4 GB and the 4 GB fuse never blew. At
#     the 48 live an 8-core box derives it is up to 9.6 GB, so the fuse would
#     blow on a healthy box and take Kick's video with it (a Kick clip is
#     nothing but the file cut from that ring).
#   * THE CLIP STORE evicts the oldest unreviewed videos once it is over its
#     cap (files.trim_to_cap). At 15 GB that was already costing clips their
#     video (prod, 2026-11-10: 2,781 of 3,165 unreviewed clips had none), and
#     more live channels fill it faster.
#
# So both derive from the disk they sit on, the same way the ceilings derive
# from the cores. THE OLD NUMBERS ARE FLOORS: nothing here can lower a budget
# below what it was, on any box. A value set in .env (CLIP_CAPTURE_MAX_TOTAL_MB,
# CLIP_FILE_MAX_TOTAL_MB) still wins, 0 included, which means "no cap" to the
# code that enforces them.
_CAPTURE_FLOOR_MB = 4096         # what it was: 4 GB across every buffer
_CAPTURE_MB_PER_LIVE = 200       # one live channel's ring at its fattest
_CAPTURE_DISK_FRAC = 0.15        # ...but never more of the disk than this
_CLIP_STORE_FLOOR_MB = 15360     # what it was: 15 GB of cut clips
_CLIP_STORE_DISK_FRAC = 0.40     # 77 GB disk -> 30 GB; 320 GB disk -> 128 GB


def _disk_total_mb(path: str) -> int:
    """Size in MB of the disk holding `path`, or 0 when it cannot be read.

    The folder may not exist yet on a first start, so this walks up to the
    nearest parent that does: it is the same disk either way."""
    p = os.path.abspath(path or ".")
    while True:
        try:
            return int(shutil.disk_usage(p).total // (1024 * 1024))
        except OSError:
            parent = os.path.dirname(p)
            if parent == p:
                return 0
            p = parent


def default_clip_capture_max_total_mb(live_ceiling: int, disk_mb: int) -> int:
    """Room for every live slot's ring at its fattest, within a share of the
    disk, and never under the old 4 GB. An unreadable disk keeps the old
    number: a budget is not raised on a disk nobody could measure."""
    if disk_mb <= 0:
        return _CAPTURE_FLOOR_MB
    want = max(0, int(live_ceiling)) * _CAPTURE_MB_PER_LIVE
    return max(_CAPTURE_FLOOR_MB, min(want, int(disk_mb * _CAPTURE_DISK_FRAC)))


def default_clip_file_max_total_mb(disk_mb: int) -> int:
    """A share of the disk for cut clips, never under the old 15 GB."""
    if disk_mb <= 0:
        return _CLIP_STORE_FLOOR_MB
    return max(_CLIP_STORE_FLOOR_MB, int(disk_mb * _CLIP_STORE_DISK_FRAC))


_CAPACITY_FIELDS = ("max_concurrent_streams", "max_registered_streams",
                    "clip_capture_max_total_mb", "clip_file_max_total_mb")


def capacity_summary(s) -> dict:
    """The limits in force and what they were worked out from, for the startup
    log line and the capacity scripts. The derivations above log through the
    stdlib at import, before logging is configured, so those lines never reach
    the journal; this is the one that does (src/main.py, `capacity_limits`)."""
    return {
        "cores": _usable_cpus(),
        "disk_mb": _disk_total_mb(s.local_storage_path),
        "live": s.max_concurrent_streams,
        # 0 = the live limit is fixed; above 0, measured from here up to "live".
        "live_auto_base": max(0, int(s.live_auto_base or 0)),
        "listed": s.max_registered_streams,
        "capture_mb": s.clip_capture_max_total_mb,
        "clip_store_mb": s.clip_file_max_total_mb,
        "pinned": sorted(f for f in _CAPACITY_FIELDS if f in s.model_fields_set),
    }


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Twitch
    twitch_client_id: str = ""
    twitch_client_secret: str = ""
    twitch_oauth_token: str = ""

    # YouTube
    youtube_api_key: str = ""
    # A spare YouTube account's sign-in cookies (Netscape cookies.txt), which
    # get this server past YouTube's "not a bot" check (2026-12-16). Written
    # by scripts/youtube_signin.py; relative paths are from the repo root.
    # Never committed (.gitignore).
    youtube_cookies_file: str = "youtube_cookies.txt"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Storage
    storage_backend: Literal["s3", "gcs", "local"] = "local"
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_region: str = "us-east-1"
    s3_bucket: str = "superclipbot-clips"
    gcs_project_id: str = ""
    gcs_bucket: str = "superclipbot-clips"
    local_storage_path: str = "./clips"

    # Off-site state backups (src/maintenance/backup.py). Local rotation always
    # runs; upload happens only when a bucket is configured. Endpoint URL makes
    # any S3-compatible store work (DigitalOcean Spaces:
    # https://<region>.digitaloceanspaces.com; credentials via
    # AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY above).
    backup_s3_bucket: str = ""
    backup_s3_endpoint: str = ""
    backup_keep_local: int = 14     # newest N local archives kept by rotation

    # Email alerts when something breaks (src/alerts). Off until one way of
    # sending is set: RESEND_API_KEY (an HTTPS API — use this on DigitalOcean,
    # which blocks outgoing SMTP on most droplets) or SMTP_HOST/SMTP_USER/
    # SMTP_PASSWORD. `python -m src.alerts` sends a test. They go to the
    # business inbox unless ALERT_EMAIL_TO says otherwise (owner, 2026-10-20:
    # "make it send to business@highlightz.app").
    alert_email_to: str = "business@highlightz.app"
    alert_email_from: str = "Highlightz alerts <onboarding@resend.dev>"
    resend_api_key: str = ""
    smtp_host: str = ""
    smtp_port: int = 587            # 587 STARTTLS, 465 implicit TLS
    smtp_user: str = ""
    smtp_password: str = ""
    alert_warning_burst: int = 20   # the same warning this many times in an hour
    alert_cooldown_minutes: int = 360
    alert_max_per_day: int = 12
    alert_ignore: str = ""          # comma-separated event names never alerted on

    # FFmpeg / streamlink
    ffmpeg_path: str = "ffmpeg"
    streamlink_path: str = "streamlink"

    # Clip Upload library. These are the only place in the product where we
    # hold video bytes, so the caps matter: the droplet has a 50 GB disk and a
    # full disk takes down clipping, billing and the dashboard at once, not
    # just uploads. upload_max_total_mb is the real safety net (it bounds the
    # whole feature no matter how many users sign up); the per-user cap is
    # fairness between users, and the per-file cap rejects obvious junk early.
    # A 60s 1080p60 Twitch clip is ~50-100 MB, so 300 MB is generous per file.
    upload_max_file_mb: int = 300
    upload_max_user_mb: int = 2048       # 2 GB per user
    upload_max_total_mb: int = 25600     # 25 GB across all users

    # Release flag. Clip Upload is built and tested but held back until the
    # editing/publishing half exists — shipping "upload a file, then nothing"
    # is worse than not shipping it. Off means users get an under-construction
    # screen AND the API refuses, so a direct POST cannot fill the disk while
    # the tab is hidden. Admins bypass it so the owner can exercise the real
    # feature on prod; their dashboard says plainly that users cannot see it.
    # Flip to true (UPLOADS_ENABLED=true in .env) to launch.
    # RELEASED to Pro on 2026-09-15 (owner: "open up the editor to pro users
    # now"). The plan gate (PLAN_LIMITS[...]["uploads"]) is what keeps it Pro;
    # this flag is the kill switch. UPLOADS_ENABLED=false takes the editor
    # away from everyone but admins in one restart.
    uploads_enabled: bool = True

    # ── Clip capture (src/ingestion/clip_recorder.py) ────────────────────
    #
    # The rolling video buffer that lets a clip be a FILE the user can
    # download, edit and schedule, rather than a link to somebody else's
    # infrastructure. This is the setting group that decides what the feature
    # costs, so each number is chosen rather than defaulted:
    #
    # QUALITY is the biggest lever on the bill. 720p60 is what short-form
    # platforms re-encode to anyway, and it is roughly half the bandwidth of
    # source 1080p60. The fallback chain matters as much as the first entry:
    # streamlink picks the first available, and a channel streaming at 900p
    # with no 720p rendition must still record rather than silently not.
    #
    # BUFFER_S has to cover the longest pre-roll the rules can ask for plus
    # the settle window the engine waits out before firing (see
    # _monitor_and_fire), with room for a late viewer-clip pairing. Three
    # minutes is comfortably past all of it; it is also what bounds disk:
    # one channel's ring is roughly 45 MB at a thin 720p and up to 200 MB
    # for a 1080p60 source (scripts/stream_cost.py prints the real figure).
    #
    # SEGMENT_S is the cut precision. Twitch emits ~2s HLS segments with a
    # keyframe at each boundary, so 2 aligns with the source and makes the
    # ring cheap to prune.
    #
    # MAX_TOTAL_MB is the fuse. Capture stops when the buffers exceed it,
    # because a degraded feature is survivable and a full disk is not.
    clip_capture_enabled: bool = False
    clip_capture_quality: str = "720p60,720p,best"
    clip_capture_buffer_s: int = 180
    clip_capture_segment_s: int = 2
    # Unset = derived at startup from the live ceiling and the disk (see
    # default_clip_capture_max_total_mb). This number is its floor.
    clip_capture_max_total_mb: int = _CAPTURE_FLOOR_MB

    # ── Autopilot (src/autopilot) ──────────────────────────────────────────
    # Pro, per user, off by default: an approved clip is rendered to 9:16
    # by ffmpeg on this box and queued for posting. One render at a time.
    # drawtext needs a real TTF for the title and captions; DejaVu Sans Bold
    # ships with Ubuntu. Missing font = no text, not a failed render.
    autopilot_font: str = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    autopilot_render_timeout_s: float = 300.0

    # How long a cut clip stays on disk. Retention is per plan (see
    # src/billing/plans.py) and this is the ceiling none of them may exceed:
    # the library is a working area for getting a clip posted, not an archive
    # we promise to keep. Clips are deleted with their record and with the
    # account regardless of this.
    clip_file_max_age_days: int = 30
    # Unset = derived at startup from the disk (see
    # default_clip_file_max_total_mb). This number is its floor.
    clip_file_max_total_mb: int = _CLIP_STORE_FLOOR_MB

    # Fetching a clip's video FROM TWITCH, for clips the live capture did not
    # produce a file for. Owner's decision, 2026-09-15, made with the risk in
    # front of them: this is the grey path (Twitch's playback-token endpoint,
    # via streamlink) that the product had deliberately stayed off since July.
    # Off by default for the same reason capture is — a feature that pulls
    # bytes does not arrive switched on by a deploy. CLIP_FETCH_ENABLED=true.
    #
    # TIMEOUT bounds one streamlink run; a 30s clip is a few MB and takes
    # seconds, so anything past this is stuck. MAX_MB rejects a file that is
    # not the ~30s clip it claims to be.
    clip_fetch_enabled: bool = False
    # TWITCH_FILE_FALLBACK. When Twitch will not make a clip, keep OUR OWN
    # recording of the moment as the clip instead (owner, 2026-11-18: "B but
    # make it only as a back up if those cases happen otherwise use the
    # normal clipping method"). Twitch's own clip is still tried first, every
    # time; this is only what happens when it refuses (the broadcaster has
    # clipping restricted or off, the stream title fails automod, the channel
    # is unclassified) or fails (the clip never finishes, Create Clip errors).
    # The clip is then the file cut from live capture, exactly as every Kick
    # clip is, so it needs CLIP_CAPTURE_ENABLED and is never made for a
    # broadcaster who has opted out (they are never recorded).
    #
    # OFF BY DEFAULT, like capture and the Twitch fetch before it, and for the
    # same reason: it is a decision, not a deploy. For a restricted channel it
    # makes a clip the broadcaster's own Twitch setting said no to. The risk
    # the owner accepted is in docs/HANDOFF.md ("Clips Twitch will not make");
    # this switch is also how it is turned back off in one line.
    twitch_file_fallback: bool = False
    clip_fetch_timeout_s: int = 120
    clip_fetch_max_mb: int = 200

    # Importing a user's own Twitch clips is a SEPARATE, already-complete
    # feature: it lists metadata through documented Helix and needs no editor
    # to be useful ("every clip on my channel in one place" is the whole
    # thing). Its own flag so it can ship without the unfinished upload half —
    # the reason uploads are held back does not apply to it.
    clip_import_enabled: bool = False

    # The Campaigns marketplace (src/campaigns). Admins always see it; this
    # opens it to every signed-in account, published campaigns only. Off while
    # it is being built and filled (owner, 2026-09-30: "make an admin only
    # section and start to work on the marketplace").
    campaigns_enabled: bool = False

    # Streamer-funded campaigns (src/campaigns/requests.py; owner, 2026-10-23:
    # "the other side of the marketplace where streamers can come and submit
    # campaigns"). A streamer with a free account requests one, an admin
    # reviews it, the streamer pays through Stripe, and paying publishes it to
    # the marketplace above. Off until switched on: the /promote page, its
    # Campaigns tab in the site nav and the request screen show to admins only.
    campaign_requests_enabled: bool = False
    # The fee, added ON TOP of the budget, which goes to clippers in full.
    # Owner, 2026-10-23: "make the fee for the campaigns be 5% not 25$ + 5%",
    # so no flat part by default; the setting stays for a flat fee per
    # campaign later. Shown on /promote and in every quote, so a change here
    # is a restart and nothing else (a request keeps the quote it was sent
    # with until it is edited).
    campaign_flat_fee_usd: float = 0.0
    campaign_fee_pct: float = 5.0
    campaign_min_budget_usd: float = 100.0
    campaign_max_budget_usd: float = 50000.0

    # The holiday sale on the landing page (src/dashboard/holiday_sale.py;
    # owner, 2026-11-24: "promote that we are doing a 50% off deal for the
    # holidays when you use code CLIPPER at checkout"). The page only
    # advertises it: the discount is the Stripe promotion code of this name,
    # which Checkout's code box accepts. It leaves the page by itself after
    # the last day (to midnight US Pacific); HOLIDAY_SALE_CODE set to nothing
    # takes it down sooner. scripts/promo_check.py asks Stripe whether the
    # code really is what the page says.
    # OFF since 2026-12-08 (owner: "stop advertising the discount code and
    # instead advertise the new pricing"): the page advertises the lower
    # prices instead (src/dashboard/price_news.py), and while those are live
    # the sale is not shown even with a code set here.
    holiday_sale_code: str = ""
    holiday_sale_percent: int = 50
    holiday_sale_last_day: str = "2027-01-01"
    # The plans the code works on, comma separated (owner, 2026-11-24: "make
    # CLIPPER work on Pro only"). The page names only these, and
    # scripts/promo_restrict.py makes the Stripe coupon apply to only these.
    holiday_sale_plans: str = "pro"
    # The day the prices go back up (owner, 2026-12-21: "the free tier will be
    # going away after christmas and the price will be going back to the old
    # 25$ and the old studio price. Free will now 5$ a month and the hours
    # things will go away"). Until midnight US Pacific at the START of this
    # day, while Pro or Studio still sells for less than it did, the page,
    # the plans page and the app say so, with the owner's promise that a
    # plan bought before then keeps its price (src/dashboard/price_news.py
    # rise()). Empty or unreadable: no notice. The notice only announces it:
    # the prices themselves change when the price scripts are run.
    price_rise_day: str = "2026-12-26"

    # Auto-captions (Whisper, on this box — owner's call over a paid API).
    #
    # DEFAULTS RAISED 2026-09-15. They started at tiny.en / greedy / no prompt,
    # the cheapest settings Whisper has, because this is a 1 vCPU / 2 GB box
    # that also runs an audio meter per monitored channel. Measured on prod
    # with src/maintenance/caption_model_test.py against real clips: tiny.en
    # mis-hears words a viewer would notice, and greedy decoding TRUNCATES —
    # it drops the tail of what was said. base.en with a beam of 5 read
    # correctly on the same audio. The owner's brief was "highest quality", so
    # that is the default now; the cost is a slower caption job, never a
    # slower clip — captioning is serialised to one clip at a time
    # (src/captions/transcribe.py) and bounded by captions_timeout_s, and clip
    # detection always wins the core. CAPTIONS_MODEL=tiny.en puts it back.
    captions_enabled: bool = False
    captions_model: str = "base.en"
    # For an account whose language (prefs.language, src/language.py) is not
    # English. The .en models know only English: given Spanish they write
    # English (luclips, 2026-10-21). `base` is the same size and cost as
    # base.en; `small` hears better and takes ~2.5x the CPU. Loaded only the
    # first time such an account needs captions, beside the English one.
    captions_model_multilingual: str = "base"
    captions_timeout_s: float = 240.0
    # Whisper's voice-activity filter drops audio it judges to be non-speech
    # BEFORE transcription, so anything it gets wrong is gone — there is no
    # later stage that can recover it. On a real 30s clip it kept 8s and cut
    # the sentence in half; short-form clips are exactly its weak case (loud
    # game audio and music under the speech). Off by default: transcribing the
    # whole clip costs more CPU but cannot silently lose the second half of
    # what someone said. CAPTIONS_VAD=true to put it back.
    captions_vad: bool = False

    # DECODING QUALITY, both defaulted to what has always been running so that
    # adding them changes nothing until somebody deliberately turns a knob.
    #
    # beam_size=1 is greedy decoding: markedly cheaper and markedly less
    # accurate than a beam search. 5 is Whisper's own default and the usual
    # remedy for "it keeps picking the wrong word", at roughly 2-3x the decode
    # cost — which on this box is CPU that clip detection may want.
    captions_beam_size: int = 5
    # Whisper accepts a sentence of context to bias its vocabulary. This one
    # names the register these clips are in — shouted, slangy speech over game
    # audio — without naming any specific word, because a prompt can also make
    # a small model INSERT the words it names when the audio is unclear. Kept
    # generic for that reason; CAPTIONS_INITIAL_PROMPT= (empty) switches it off.
    captions_initial_prompt: str = ("Live Twitch stream. A streamer reacts and "
                                    "commentates over gameplay, with chat.")

    # WHO DECIDES THE EDIT (src/autopilot/builder.py).
    #
    #   none        the deterministic formula in plan.py. The default.
    #   ollama      a model you host yourself. Free per clip; you own the box.
    #   anthropic   Claude. Costs per clip; nothing to host.
    #
    # Every provider falls back to the formula on every failure, so no value
    # of this can lose a post — the worst case is the video the product made
    # yesterday. Default "none" because both model paths cost something real:
    # anthropic costs money per clip, ollama costs a machine.
    llm_provider: str = "none"

    # ANTHROPIC. Sends clip metadata and, where they exist, transcripts to a
    # third party — which the Privacy Policy has to name before a single clip
    # goes out that way (it does, Section 3). Deploys do not run
    # `pip install`, so the package can be missing on a box whose .env has
    # the key; `llm_plan.configured()` checks for both.
    #   venv/bin/pip install anthropic   then   LLM_PROVIDER=anthropic
    anthropic_api_key: str = ""
    # claude-opus-5 is $5/$25 per million tokens in/out; claude-haiku-4-5 is
    # $1/$5 — five times cheaper on both halves, for a job that is choosing a
    # window and writing two lines of copy. Try Haiku before paying for Opus.
    #
    # Models differ in what they ACCEPT, not just in price: adaptive thinking
    # and `effort` are 4.6-and-later features and 400 on older ones. The
    # builder asks the Models API what this model takes and shapes the
    # request to match (`llm_plan._capabilities`), so changing this line is
    # safe — but check `scripts/edit_preview.py --llm` after you do, because
    # a rejected request falls back to the formula rather than erroring.
    llm_model: str = "claude-opus-5"
    # A clip that waits four minutes for a plan is a clip that missed its
    # slot. Past this the formula takes over and the post still goes out.
    llm_timeout_s: float = 90.0

    # OLLAMA. Needs no key and no new package — httpx is already installed —
    # just a reachable Ollama and a model that is pulled on it.
    #
    # NOT ON THE DROPLET. Prod measured 2 vCPU / 3.8 GiB / NO SWAP
    # (2026-09-21), 3.0 GiB available at idle and less once channels go live.
    # A 3B model at 4-bit is ~2 GB of weights before its KV cache, and with
    # no swap an over-allocation is not slow, it is the OOM killer taking the
    # biggest process — the server. Point this at your desktop or a box you
    # rent; `ollama_plan.warn_if_local()` says so if it points here, and
    # `scripts/ollama_check.py` does the arithmetic against the real machine.
    #
    # Ollama binds to 127.0.0.1 by default, so a desktop serving the droplet
    # needs OLLAMA_HOST=0.0.0.0 set on THAT machine — and it has no auth of
    # its own, so put it behind a tunnel or a firewall rule rather than on
    # the open internet.
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.1:8b"
    # Local inference on modest hardware is slow, and a cold call also pays
    # to load the weights from disk, so this is far longer than the hosted
    # path's. It is still a ceiling: past it the formula takes over.
    ollama_timeout_s: float = 180.0

    # App behaviour
    log_level: str = "INFO"
    # Bind address for the dashboard server. Nginx proxies via localhost, so
    # 127.0.0.1 keeps uvicorn unreachable from outside even if the firewall is
    # misconfigured. Set DASHBOARD_HOST=0.0.0.0 only when the process itself
    # must accept external connections (e.g. inside a Docker port mapping).
    dashboard_host: str = "127.0.0.1"
    dashboard_port: int = 8000
    dashboard_secret_key: str = _DEFAULT_SECRET
    dashboard_password: str = _DEFAULT_PASSWORD
    dashboard_https_only: bool = True
    # Separate key for Fernet-encrypting Twitch OAuth tokens at rest.
    # Set TOKEN_ENCRYPTION_KEY in .env to a random 32-byte hex string so
    # token encryption is independent of the session signing key.
    # If unset, falls back to deriving from dashboard_secret_key (old behaviour).
    token_encryption_key: str = ""
    buffer_duration_seconds: int = 90
    clip_pre_roll_seconds: int = 30
    clip_post_roll_seconds: int = 10
    # LIVE streams at once. Derived from the machine, overridable with
    # MAX_CONCURRENT_STREAMS in .env. See default_max_concurrent_streams().
    max_concurrent_streams: int = 0
    # THE MEASURED LIVE LIMIT (src/ingestion/headroom.py). 0 is off: the limit
    # is the number above and nothing else. Above 0, this many live channels
    # are let in exactly as before, and from there up to MAX_CONCURRENT_STREAMS
    # a channel is let in only while the server measures room for one more
    # (the app's loop, the processors, memory). Set LIVE_AUTO_BASE to a number
    # the box is known to carry and MAX_CONCURRENT_STREAMS to the most it
    # should ever be asked for.
    live_auto_base: int = 0
    # FREE'S WEEKLY WATCHING (src/billing/watch_hours.py; owner, 2026-11-19:
    # "the free tiers only getting 5 hours a week and they can pay for more
    # and lets have it be 1$ an hour"). Hours a Free account's channels may
    # hold a live slot each week (Monday 00:00 UTC to the next); bought hours
    # come after. 0 switches the meter off for everybody: nothing is paused
    # for it and the balances on disk are kept.
    free_watch_hours_week: int = 5
    # THE SPLIT (docs/HANDOFF.md, "THE SPLIT"). 0 is the single process.
    # Above 0, stream workers run in this many processes of their own, each
    # with its own loop. Production's .env is not edited by hand for this:
    # scripts/split_trial.py starts a trial on one channel (`start`), moves
    # every channel once that trial has been seen to work (`all`), and turns
    # it off (`stop`), checking before it writes each time.
    ingest_workers: int = 0
    # A TRIAL OF THE SPLIT ON A FEW CHANNELS. Channel names, comma separated.
    # Empty (the default) means every channel goes to the workers when
    # INGEST_WORKERS is set. With names here, ONLY those channels run in a
    # worker process and every other channel runs in this process exactly as
    # it does today: the way to see a real stream in a worker without
    # betting the whole site on it.
    ingest_only: str = ""
    # REGISTERED channels at once, across the whole process. Derived from the
    # live ceiling; override with MAX_REGISTERED_STREAMS in .env.
    max_registered_streams: int = 0
    # Decode a VOD's audio during a scan so AUDIO_SPIKE — the heaviest non-chat
    # signal the live engine has — contributes to VOD moments too. Off by
    # default because it changes a scan from seconds to minutes and pulls the
    # whole audio track: switch it on deliberately per box.
    vod_audio_enabled: bool = False

    # Twitch OAuth (primary login + per-user clip creation)
    twitch_redirect_uri: str = "https://highlightz.app/auth/twitch/callback"
    # Set ADMIN_TWITCH_ID in .env — do not hard-code a real ID in source.
    admin_twitch_id: str = ""

    # Kick OAuth (secondary platform — link after Twitch login)
    kick_client_id: str = ""
    kick_client_secret: str = ""
    kick_redirect_uri: str = "https://highlightz.app/auth/kick/callback"

    # ── Posting (src/publish/providers, src/publish/poster.py) ────────────
    #
    # Owner's decision, 2026-09-15: the Scheduler POSTS. A user connects
    # their YouTube / TikTok / Instagram account and the server uploads the
    # clip at the scheduled time. Each platform needs an app the OPERATOR
    # registers once; a blank id means "not set up" and the Connect button
    # says so instead of failing. Redirect URIs are derived from
    # PUBLIC_BASE_URL: <base>/publish/connect/<platform>/callback — register
    # those three exact URLs in each developer console.
    public_base_url: str = "https://highlightz.app"
    # Google Cloud console → OAuth client (Web application), YouTube Data API
    # v3 enabled. Default quota is 10,000 units/day and one upload costs
    # 1,600, so SIX uploads a day across every user until Google raises it —
    # request the increase in the console as soon as the app has users.
    google_client_id: str = ""
    google_client_secret: str = ""
    # TikTok for Developers → app with Login Kit + Content Posting API. Until
    # the app passes TikTok's audit every post is forced private
    # (SELF_ONLY); the card says so when that happens.
    tiktok_client_key: str = ""
    tiktok_client_secret: str = ""
    # X (Twitter). The OAuth 2.0 Client ID and Client Secret of the app in the
    # X developer console (console.x.com; app type "Web App", callback
    # https://highlightz.app/publish/connect/x/callback). Blank = X does not
    # exist anywhere on the site: no chip, no row, no word of it.
    x_client_id: str = ""
    x_client_secret: str = ""
    # X BILLS PER POST (pay-per-use since 2026-02: about $0.015 a post, about
    # $0.20 when the text has a link). Autopilot posts every clip an account
    # approves, so one account is held to this many posts to X in any 24
    # hours; past it a post waits and goes out when a slot opens. 0 = no cap.
    x_daily_posts_per_user: int = 10
    # Links are left out of the text sent to X, because one link costs what
    # thirteen posts do. Turn on to send captions as written.
    x_allow_links: bool = False
    # HAS TIKTOK AUDITED THE APP? Off until they have, because an unaudited
    # app may only post SELF_ONLY and asking for anything else makes
    # video/init refuse the whole post with "Please review our integration
    # guidelines" — measured on production 2026-09-18, where creator_info
    # offered FOLLOWER_OF_CREATOR / MUTUAL_FOLLOW_FRIENDS / SELF_ONLY and the
    # provider reached for the second. TikTok keeps offering levels the app
    # cannot use, so the offer is not permission and this flag is the only
    # thing that knows the difference. Turn it on (TIKTOK_AUDITED=true) the
    # day the audit passes and posts go out at the most public level the
    # creator allows; nothing else changes.
    tiktok_audited: bool = False
    # HAS YOUTUBE AUDITED THE APP? Off until it has. YouTube locks every video
    # uploaded by an API project that has not passed its API Services audit
    # (projects made after 2020-07-28) to PRIVATE, whatever the upload asked
    # for, and says nothing in the answer. So before the audit the uploader
    # asks for private itself and the card says why, instead of reporting
    # "Posted" with a link nobody else can open. This is NOT the consent-screen
    # verification (that only removes the "unverified app" warning); it is the
    # separate "YouTube API Services - Audit and Quota Extension Form". Turn it
    # on (YOUTUBE_AUDITED=true) the day that audit passes, together with adding
    # youtube to PUBLIC_PLATFORMS; uploads then go out public and the note goes.
    youtube_audited: bool = False
    # GOOGLE_APP_VERIFIED. Google's OTHER review (Google Auth Platform,
    # Verification Center), about the consent screen, not about uploads. Until
    # it is approved, everybody connecting YouTube is first shown "Google
    # hasn't verified this app" and has to choose Advanced, then "Go to
    # highlightz.app (unsafe)". While this is false the site says so on a page
    # of its own before sending anyone there (api.publish_connect). Set it to
    # true the day Google approves and the page is gone.
    google_app_verified: bool = False
    # Which posting platforms ordinary accounts may connect (src/publish/
    # release.py). Admins and early-access accounts get every configured one.
    # Released 2026-10-05 with TikTok only; add instagram / youtube as Meta
    # and Google approve the apps (PUBLIC_PLATFORMS=tiktok,instagram).
    public_platforms: str = "tiktok"
    # Meta for Developers → "Instagram API with Instagram Login". The user's
    # Instagram must be a Professional (Business/Creator) account. Instagram
    # does not take bytes: it fetches the render from a public URL, which is
    # what /media/<signed token> is for.
    instagram_app_id: str = ""
    instagram_app_secret: str = ""
    # Domain ownership, for the consoles that ask before they will take a
    # redirect URI. Meta tag method: "name=content,name2=content2" — both
    # TikTok and Meta hand you exactly that pair. The file method needs no
    # setting (drop the file in src/dashboard/static/verify/), and a DNS TXT
    # record needs nothing here at all. Google Search Console and Bing
    # Webmaster Tools take the same pair ("google-site-verification=...",
    # "msvalidate.01=...").
    site_verification_tags: str = ""
    # IndexNow (src/dashboard/indexnow.py): tell Bing, Yandex, Seznam, Naver
    # and Yep the moment a public page is new or changed. Self-checking: only
    # the server that actually answers for highlightz.app ever submits.
    indexnow_enabled: bool = True
    # How long a signed /media link stays valid. Instagram fetches within
    # minutes of the container being created; an hour is generous.
    publish_media_ttl_s: int = 3600

    # Detection
    enable_audio_detection: bool = True  # pull audio-only feed for the audio-spike signal

    # Stripe billing
    stripe_secret_key: str = ""
    stripe_publishable_key: str = ""
    # Legacy single-price id ($15 era). Kept so the webhook can recognize old
    # subscriptions (mapped to the 'pro' plan) — do not reuse for new signups.
    stripe_price_id: str = ""
    # Two-tier prices (recurring Price IDs from the Stripe dashboard).
    stripe_price_id_starter: str = ""   # $10/month (no longer sold; existing subscribers)
    stripe_price_id_pro: str = ""       # $PRO_PRICE/month
    # Pro's price, in dollars a month (owner, 2026-12-08: "make the permanant
    # price for pro 15$ and lets also put a slash through the old 25$ price").
    # Every page reads it (plans.PLAN_LIMITS). scripts/pro_price_15.py writes
    # PRO_PRICE=15 together with the $15 price id above, so the words and the
    # charge can never disagree; 25 until it runs.
    pro_price: int = 25
    # Pro's $25 price, once $15 replaced it: not sold, and the script moves
    # everyone off it, but anyone still on it is Pro (plan_for_price).
    stripe_price_id_pro_old: str = ""
    stripe_price_id_studio: str = ""    # $STUDIO_PRICE a STUDIO_INTERVAL (2026-11-03)
    # Studio's price, in dollars a STUDIO_INTERVAL (owner, 2026-12-08: "I also
    # updated the yearly one to 100$ now do the same thing and cross out the
    # 250"). scripts/studio_price_100.py writes STUDIO_PRICE=100 with the $100
    # yearly price id, the way PRO_PRICE is written; 250 until it runs.
    studio_price: int = 250
    # Studio's $250 yearly price, once $100 replaced it: anyone still on it
    # is Studio (plan_for_price).
    stripe_price_id_studio_old: str = ""
    # Studio yearly (owner, 2026-11-24: "change the 250$ one to be a yearly
    # subscription now too instead ... keep the same price"). How often a NEW
    # Studio subscription is billed: every page that prints Studio's price
    # reads it (plans.period). scripts/setup_studio_yearly.py writes "year"
    # together with the yearly price id above, and keeps the monthly price
    # below, so the words and the charge can never disagree.
    studio_interval: str = "month"
    # The monthly Studio price, once the yearly one replaced it: no longer
    # sold, but subscribers already on it are still Studio (plan_for_price).
    stripe_price_id_studio_monthly: str = ""
    # BASIC, AND THE END OF FREE (owner, 2026-12-21: "the free tier will be
    # going away after christmas ... Free will now 5$ a month and the hours
    # things will go away"; 2026-12-26, about the accounts already on Free:
    # "give the people using it 2 weeks to keep it free after that they have
    # to pay"). All three are written by scripts/free_to_basic.py in ONE .env
    # write, never by hand, and until it runs nothing changes:
    #   STRIPE_PRICE_ID_BASIC  the $5-a-month price a Basic checkout sells;
    #   FREE_CLOSED_AT         the moment (unix seconds) Free closed. From then
    #                          no account starts on Free, and an account that
    #                          already existed keeps Free for FREE_GRACE_DAYS
    #                          more, then has to pick a plan
    #                          (src/billing/plans.py: free_closed, keeps_free).
    #                          0 = Free is open, as it always was.
    stripe_price_id_basic: str = ""
    free_closed_at: float = 0.0
    free_grace_days: int = 14
    # Free's watching hours, $1 each, one-off (src/billing/watch_hours.py).
    # The owner's product in Stripe ("1 Hour of Highlightz"), so Checkout shows
    # its name, description and image. Optional: unset, or not a live $1.00 USD
    # one-time price, and the checkout sends its own $1 line instead. Written
    # by scripts/setup_hours_price.py, never typed from a screenshot.
    stripe_price_id_hours: str = ""
    stripe_webhook_secret: str = ""

    # Trigger thresholds
    chat_velocity_multiplier: float = 2.5
    trigger_score_threshold: float = 0.45
    keyword_score_weight: float = 0.35
    velocity_score_weight: float = 0.35
    sentiment_score_weight: float = 0.15
    audio_score_weight: float = 0.15

    @model_validator(mode="after")
    def warn_insecure_defaults(self) -> "Settings":
        import secrets as _secrets
        # 0 means "nobody pinned it" — derive from this machine. Done here
        # rather than with a default_factory so an explicit MAX_CONCURRENT_
        # STREAMS in .env still wins, and so the resolved number is logged:
        # a capacity ceiling nobody can see is one nobody will question.
        if self.max_concurrent_streams <= 0:
            object.__setattr__(self, "max_concurrent_streams",
                               default_max_concurrent_streams())
            _log.info(
                "max_concurrent_streams derived from hardware: %d LIVE streams "
                "(%d usable cpu x %d each). Set MAX_CONCURRENT_STREAMS in .env "
                "to pin it.",
                self.max_concurrent_streams, _usable_cpus(), _STREAMS_PER_CPU,
            )
        if self.max_registered_streams <= 0:
            object.__setattr__(
                self, "max_registered_streams",
                min(self.max_concurrent_streams * _REGISTERED_PER_LIVE_SLOT,
                    max(_MAX_DERIVED_REGISTERED, self.max_concurrent_streams)))
            _log.info(
                "max_registered_streams derived: %d registered channels "
                "(%d live slots x %d). Set MAX_REGISTERED_STREAMS in .env to "
                "pin it.",
                self.max_registered_streams, self.max_concurrent_streams,
                _REGISTERED_PER_LIVE_SLOT,
            )
        # The two disk budgets, unless .env pins them. model_fields_set is
        # "what was given", so an explicit value wins whatever it is, and the
        # object.__setattr__ below does not mark the field as given.
        disk_mb = _disk_total_mb(self.local_storage_path)
        if "clip_capture_max_total_mb" not in self.model_fields_set:
            object.__setattr__(
                self, "clip_capture_max_total_mb",
                default_clip_capture_max_total_mb(self.max_concurrent_streams, disk_mb))
            _log.info(
                "clip_capture_max_total_mb derived: %d MB for the rolling "
                "buffers (%d live slots, %d MB disk). Set "
                "CLIP_CAPTURE_MAX_TOTAL_MB in .env to pin it.",
                self.clip_capture_max_total_mb, self.max_concurrent_streams, disk_mb)
        if "clip_file_max_total_mb" not in self.model_fields_set:
            object.__setattr__(self, "clip_file_max_total_mb",
                               default_clip_file_max_total_mb(disk_mb))
            _log.info(
                "clip_file_max_total_mb derived: %d MB for cut clips (%d MB "
                "disk). Set CLIP_FILE_MAX_TOTAL_MB in .env to pin it.",
                self.clip_file_max_total_mb, disk_mb)
        if self.dashboard_secret_key == _DEFAULT_SECRET:
            _log.critical(
                "SECURITY: DASHBOARD_SECRET_KEY is using the default value. "
                "Sessions are NOT secure. Set DASHBOARD_SECRET_KEY in .env: "
                "python -c \"import secrets; print(secrets.token_hex(32))\""
            )
            object.__setattr__(self, "dashboard_secret_key", _secrets.token_hex(32))
        if self.dashboard_password == _DEFAULT_PASSWORD:
            _log.critical(
                "SECURITY: DASHBOARD_PASSWORD is using the default value 'highlightz'. "
                "Change it in .env immediately."
            )
        if not self.admin_twitch_id:
            _log.warning(
                "ADMIN_TWITCH_ID not set in .env — no Twitch account will be "
                "auto-granted admin on login. Set ADMIN_TWITCH_ID=<your_twitch_id>."
            )
        # Resolve relative storage path to absolute so path-containment checks
        # are stable regardless of the process working directory.
        if not os.path.isabs(self.local_storage_path):
            object.__setattr__(
                self, "local_storage_path", os.path.abspath(self.local_storage_path)
            )
        return self


settings = Settings()

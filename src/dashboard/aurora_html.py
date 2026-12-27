"""Aurora dashboard HTML — single-file React SPA served at GET /."""

DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Highlightz</title>
<link rel="icon" type="image/png" href="/static/icon.png">
<style>
/* Self-hosted, like the four faces the marketing pages already load. This
   was an @import of Google Fonts from inside <style> — the slowest possible
   way to load a face, because the stylesheet has to parse before the request
   even starts, and a third-party request on every dashboard load. Same
   typeface, same weight range: nothing about the rendering changes. */
@font-face{font-family:'Inter';font-style:normal;font-weight:400 800;
  font-display:swap;src:url(/static/fonts/inter-var.woff2) format('woff2')}
:root {
  --rd-bg: #0e0b11; --rd-bg-2: #17131c;
  --panel: rgba(255,255,255,.035); --panel-2: rgba(255,255,255,.055); --panel-hi: rgba(255,255,255,.08);
  --hair: rgba(255,255,255,.08); --hair-2: rgba(255,255,255,.14);
  --fg: #f2eaf7; --fg-2: #b9aec4; --fg-3: #9c90a6;
  --acc: #c489e4; --acc-2: #b86adc;
  --grad: linear-gradient(135deg,#f943ff 0%,#b86adc 52%,#7c6bff 100%);
  --grad-soft: linear-gradient(135deg,rgba(249,67,255,.18),rgba(124,107,255,.18));
  --glow: 0 0 0 1px rgba(196,137,228,.35),0 8px 30px -6px rgba(184,106,220,.45);
  --live: #2ee08a; --live-soft: rgba(46,224,138,.14);
  --pending: #ffc25c; --pending-soft: rgba(255,194,92,.14);
  /* The highlight identity — the crowd-suggested cards. Purple by the
     owner's call (it was gold), and still its OWN name rather than a reuse
     of --acc: the constraint that survives the recolour is that this badge
     must be visibly unlike the viral badge (orange-to-pink) and the crowd
     -clipped badge (green-to-teal) sitting next to it. */
  --sug: #c489e4; --sug-deep: #b86adc;
  --danger: #ff5a78; --danger-soft: rgba(255,90,120,.14);
  --r-sm:10px; --r-md:14px; --r-lg:18px; --r-xl:24px; --r-pill:999px;
  --font:'Inter',system-ui,-apple-system,sans-serif;
  --shadow-1:0 1px 2px rgba(0,0,0,.4); --shadow-2:0 10px 30px -10px rgba(0,0,0,.6);
  --shadow-card:0 18px 40px -16px rgba(0,0,0,.65);
  /* SPACING SCALE. Every margin, padding and gap in this file now resolves to
     one of these. 779 values across the four styled surfaces were off any
     scale before this; nothing gets an arbitrary number again. */
  --s-1:4px; --s-2:8px; --s-3:12px; --s-4:16px; --s-5:24px;
  --s-6:32px; --s-7:48px; --s-8:64px; --s-9:96px; --s-10:128px;
  /* TYPE SCALE. Seven steps, no fractional pixels — a fractional size never
     lands on a device pixel, which is most of why the product read as
     slightly-off everywhere. */
  --t-caption:12px; --t-small:14px; --t-body:16px; --t-h3:17px;
  --t-h2:24px; --t-h1:30px; --t-display:44px;
  --measure:68ch;
  /* MOTION. One curve, matching the marketing site's, and three durations.
     --dur-event is reserved for the score wall trigger and nothing else. */
  --ease:cubic-bezier(.16,1,.3,1);
  --dur-fast:150ms; --dur-slow:400ms; --dur-event:900ms;
}
/* ══ FIRST RUN ════════════════════════════════════════════════════════════
   THE PROBLEM THIS REPLACES. A brand-new account's first sight of the product
   was a fixed-inset blurred overlay carrying a logo, a heading, a lead
   paragraph, five numbered steps and a CTA — about 250 words — with the
   dashboard greyed out behind it. Everything it said is already on the landing
   page and in the walkthrough, both of which the user has just had the chance
   to read. It was a document standing between somebody and the thing they had
   just signed up for.

   Behind it was the second half of the problem: a full dashboard chrome — nav
   rail, header, platform switch, live pill, user chip — wrapped around an
   empty panel that said there was nothing to report. An empty screen is an
   invitation to act, not a report that there is nothing to report.

   So this state does exactly one thing: get a channel name entered. One input,
   one button, one line saying what happens next. No nav, no tabs, no zeroed
   stats. Everything else in the app appears the moment there is something for
   it to hold. ══ */
.fr{min-height:100vh;display:grid;place-items:center;padding:var(--s-5);
  background:var(--rd-bg)}
.fr-in{width:100%;max-width:520px;text-align:center}
.fr-mark{height:32px;margin-bottom:var(--s-6);opacity:.9}
.fr h1{font-size:var(--t-h1);font-weight:800;letter-spacing:-.025em;
  line-height:1.15;margin-bottom:var(--s-3)}
.fr-sub{font-size:var(--t-small);color:var(--fg-2);line-height:1.6;
  margin-bottom:var(--s-6)}
.fr-row{display:flex;gap:var(--s-2);align-items:stretch}
.fr-row .rd-input{flex:1;font-size:var(--t-body);padding:var(--s-3) var(--s-4)}
.fr-note{margin-top:var(--s-4);font-size:var(--t-caption);color:var(--fg-3);
  letter-spacing:.02em}
.fr-err{margin-top:var(--s-3);font-size:var(--t-small);color:var(--danger)}
/* The streamer's way past "add a channel": to the Promote screen. */
.fr-alt{all:unset;box-sizing:border-box;cursor:pointer;margin-top:var(--s-6);display:inline-flex;align-items:center;gap:8px;
  padding:8px 16px;border-radius:99px;border:1px solid var(--hair);font-size:var(--t-small);font-weight:700;color:var(--fg-2)}
.fr-alt:hover{color:var(--fg);border-color:var(--hair-2)}
.fr-alt:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
/* The clipper's way past it, to Campaigns, sits close under the streamer's,
   so the two read as one pair of ways out rather than two separate things. */
.fr-alt + .fr-alt{margin-top:var(--s-3)}
@media(max-width:520px){
  .fr-row{flex-direction:column}
}
/* ══ THE FIRST CLIP, PUSHED (owner, 2026-12-16: "build all of them including
   the free vod scan"). A platform switch on the first screen, one-tap live
   channels under it and on the empty Clip Review, the channel's score against
   its clip line while a new user waits, and the one free VOD scan. ══ */
.lp{margin-top:var(--s-6);text-align:left}
.lp-h{font-size:var(--t-caption);font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--fg-3);margin-bottom:var(--s-2)}
.lp-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:var(--s-2)}
.lp-item{all:unset;box-sizing:border-box;cursor:pointer;display:flex;align-items:center;gap:var(--s-2);min-width:0;
  padding:var(--s-2) var(--s-3);border-radius:12px;border:1px solid var(--hair);background:rgba(255,255,255,.03)}
.lp-item:hover{border-color:var(--hair-2);background:rgba(255,255,255,.06)}
.lp-item:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.lp-item[disabled]{opacity:.5;cursor:default}
.lp-dot{width:8px;height:8px;border-radius:50%;background:var(--live);flex-shrink:0;box-shadow:0 0 8px var(--live)}
.lp-txt{flex:1;min-width:0}
.lp-n{display:block;font-weight:700;font-size:var(--t-small);color:var(--fg);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.lp-g{display:block;font-size:var(--t-caption);color:var(--fg-3);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.lp-go{font-size:var(--t-caption);font-weight:700;color:var(--acc);flex-shrink:0}
.lp-pf{font-size:var(--t-caption);font-weight:700;color:var(--fg-3);text-transform:uppercase;letter-spacing:.06em}
.lp-pf.kick{color:#53fc18}
@media(max-width:520px){ .lp-grid{grid-template-columns:minmax(0,1fr)} }
.fw{width:100%;max-width:560px;margin:var(--s-5) auto 0;text-align:left;display:flex;flex-direction:column;gap:var(--s-3)}
.fw-row{padding:var(--s-3) var(--s-4);border-radius:14px;border:1px solid var(--hair);background:rgba(255,255,255,.03)}
.fw-top{display:flex;align-items:center;gap:var(--s-2);font-size:var(--t-small)}
.fw-top b{color:var(--fg);font-weight:700}
.fw-st{margin-left:auto;font-size:var(--t-caption);font-weight:700;color:var(--fg-3)}
.fw-st.live{color:var(--live)}
.fw-bar{position:relative;height:8px;margin-top:var(--s-2);border-radius:99px;background:rgba(255,255,255,.06);overflow:hidden}
.fw-bar i{position:absolute;inset:0;border-radius:99px;background:var(--grad);transform-origin:0 50%;transition:transform var(--dur-slow) ease}
.fw-bar em{position:absolute;top:-2px;bottom:-2px;width:2px;background:var(--fg);opacity:.8}
.fw-note{margin-top:var(--s-2);font-size:var(--t-caption);color:var(--fg-3);line-height:1.5}
.fw-box{padding:var(--s-4);border-radius:14px;border:1px solid rgba(247,167,69,.35);background:rgba(247,167,69,.06);font-size:var(--t-small);color:var(--fg-2);line-height:1.6}
.fw-box b{color:var(--fg)}
.fw-acts{display:flex;flex-wrap:wrap;gap:var(--s-2);margin-top:var(--s-3)}
.fw-err{margin-top:var(--s-2);font-size:var(--t-small);color:var(--danger)}

/* ══ THE WAKE ═════════════════════════════════════════════════════════════
   What happens between "a channel was added" and "the dashboard is running".
   It used to be nothing: the panel simply swapped. Three beats over 1.5s, all
   transform and opacity, so the system reads as coming up rather than as a
   screen being replaced.

   beat 1  0-400ms   the channel name settles in as a chip
   beat 2  400-900ms the frame draws: hairlines, then the threshold sweeps
   beat 3  900-1500  the score counts up from zero and the trace begins  ══ */
.wake{position:fixed;inset:0;z-index:40;display:grid;place-items:center;
  background:var(--rd-bg);padding:var(--s-5)}
.wake-in{width:100%;max-width:560px}
.wake-chip{display:inline-flex;align-items:center;gap:var(--s-2);
  padding:var(--s-1) var(--s-3);border-radius:var(--r-pill);
  border:1px solid var(--hair-2);font-size:var(--t-caption);font-weight:600;
  letter-spacing:.06em;text-transform:uppercase;color:var(--acc);
  opacity:0;transform:translate3d(0,8px,0);
  transition:opacity var(--dur-slow) var(--ease),transform var(--dur-slow) var(--ease)}
.wake.b1 .wake-chip{opacity:1;transform:none}
.wake-frame{margin-top:var(--s-5);border:1px solid var(--hair);border-radius:var(--r-md);
  padding:var(--s-5);opacity:0;transform:translate3d(0,12px,0);
  transition:opacity var(--dur-slow) var(--ease),transform var(--dur-slow) var(--ease)}
.wake.b2 .wake-frame{opacity:1;transform:none}
.wake-score{font-size:var(--t-display);font-weight:800;letter-spacing:-.03em;
  font-variant-numeric:tabular-nums;line-height:1;min-width:3ch;display:inline-block}
.wake-rule{height:1px;background:var(--acc);margin:var(--s-4) 0;
  transform:scaleX(0);transform-origin:left center;
  transition:transform var(--dur-slow) var(--ease)}
.wake.b2 .wake-rule{transform:scaleX(1)}
.wake-lab{font-size:var(--t-caption);letter-spacing:.14em;text-transform:uppercase;
  color:var(--fg-3)}
.wake-status{margin-top:var(--s-4);font-size:var(--t-small);color:var(--fg-2);
  opacity:0;transition:opacity var(--dur-slow) var(--ease)}
.wake.b3 .wake-status{opacity:1}
.wake{cursor:pointer}
.wake-skip{margin-top:var(--s-4);font-size:var(--t-caption);color:var(--fg-3);letter-spacing:.06em;
  text-transform:uppercase;opacity:0;transition:opacity var(--dur-slow) var(--ease)}
.wake.b1 .wake-skip{opacity:1}

/* ══ THE RETURNING HEADER ═════════════════════════════════════════════════
   One fact, at the size of the fact. Coming back to the product, the thing
   that matters is how many clips are waiting and whether the week's keep limit
   is close — not a row of panels each holding a number. ══ */
.today{display:flex;align-items:flex-end;gap:var(--s-5);flex-wrap:wrap;
  padding:var(--s-5) 0 var(--s-6)}
.today-n{font-size:var(--t-display);font-weight:800;letter-spacing:-.03em;
  line-height:.9;font-variant-numeric:tabular-nums;color:var(--fg)}
.today-k{font-size:var(--t-body);color:var(--fg-2);margin-bottom:4px}
.today-act{margin-left:auto}
.today-meter{width:100%;margin-top:var(--s-2);font-size:var(--t-caption);
  color:var(--fg-3);letter-spacing:.02em}
.today-bar{height:4px;border-radius:var(--r-pill);background:var(--hair);
  overflow:hidden;margin-top:var(--s-2);max-width:280px}
.today-bar i{display:block;height:100%;background:var(--pending);
  transform-origin:left center;transform:scaleX(var(--v,0));
  transition:transform var(--dur-slow) var(--ease)}
@media(prefers-reduced-motion:reduce){
  .wake-chip,.wake-frame,.wake-rule,.wake-status,.wake-skip,.today-bar i{transition:none}
  .wake-chip,.wake-frame,.wake-status,.wake-skip{opacity:1;transform:none}
  .wake-rule{transform:scaleX(1)}
}
/* ══ KEYBOARD FOCUS ═══════════════════════════════════════════════════════
   THE PRODUCT HAD NONE. Not a thin one, not an inherited one — zero
   :focus-visible rules in the whole dashboard, against five on the marketing
   pages. Measured in Chromium on the Clip Review screen: 49 visible
   interactive elements with neither an outline nor a ring when focused. The
   nav rail, every action button, every link button. Tabbing through the app
   moved an invisible cursor.

   :focus-visible rather than :focus, so a mouse click does not leave a ring
   behind — that is the reason the default outline gets removed in the first
   place, and removing it without putting this back is how the product ended
   up here.

   One rule, from the tokens, on the base element types plus the classes the
   app actually uses. outline-offset keeps the ring clear of the border on
   controls that already have one. ══ */
:where(a,button,input,select,textarea,summary,[tabindex]):focus-visible,
.rd-btn:focus-visible,.rd-navitem:focus-visible,.rd-menu-btn:focus-visible,
.rd-dir:focus-visible,.rd-input:focus-visible,.rd-filter:focus-visible,
.rd-user-chip:focus-visible,.plat-sw-btn:focus-visible{
  outline:2px solid var(--acc);outline-offset:2px;border-radius:var(--r-sm)}
/* Inside the nav rail the items are flush to the edge, so the ring needs to
   sit inside the box rather than outside it or the left half is clipped. */
.rd-nav .rd-navitem:focus-visible{outline-offset:-2px}
/* Windows high-contrast replaces colours wholesale; a transparent outline is
   the documented way to keep a visible ring there. */
@media (forced-colors: active){
  :where(a,button,input,select,textarea,summary,[tabindex]):focus-visible{
    outline:2px solid CanvasText}
}
*{box-sizing:border-box;margin:0;padding:0}
html,body{height:100%}
body{font-family:var(--font);color:var(--fg);background:var(--rd-bg);-webkit-font-smoothing:antialiased;overflow:hidden}
button{font-family:inherit;cursor:pointer}
::selection{background:rgba(196,137,228,.3)}
/* grid-template-rows is NOT optional here. Without it the single row is
   implicit and `auto`, which sizes to the frame's max-content — so a tall
   screen made the frame taller than the 100vh app and the bottom fell off the
   window (measured: a 1000px frame in a 975px viewport, and 790 in 700).
   minmax(0,1fr) pins the row to the app's own height and lets the flex column
   inside do the scrolling, which is what it is there for. */
.rd-app{position:relative;height:100vh;display:grid;grid-template-columns:104px 1fr;
  grid-template-rows:minmax(0,1fr);isolation:isolate}
/* A COLUMN, NOT A ROW TEMPLATE, and that is the whole fix.
   This was `grid-template-rows:68px 1fr` with THREE children: the header, the
   trial banner, and the screen. A two-row template gives row 2 — the banner —
   the 1fr, and drops the screen into an implicit auto row. What that did
   depended entirely on how tall the screen's content happened to be:

     Clip Review   rows resolved 68 /  44 / 863   looked fine, by luck
     Settings      rows resolved 68 / 381 / 526   the 44px banner became 381px
     Feedback      rows resolved 68 / 436 / 470   and 436px

   — hundreds of pixels of empty purple under the header on any screen whose
   content did not fill the window, and the screen itself squashed to match.
   Worse, below ~790px of viewport the auto row pushed the frame PAST 100vh
   (measured: a 790px frame in a 700px window) and `overflow:hidden` clipped
   the difference, so the bottom of every page became unreachable — no scroll,
   no scrollbar, just gone.

   A flex column cannot get this wrong: children keep their natural height and
   the screen takes what is left, whether the banner is there or not. */
.rd-frame{display:flex;flex-direction:column;min-height:0;overflow:hidden}
.rd-frame > *{flex:0 0 auto}
.rd-frame > .rd-screen{flex:1 1 auto}
/* The header's 68px used to come from the row template, so it needs its own
   height now — otherwise it collapses to its content. */
.rd-header{height:68px}
.rd-screen{min-height:0;overflow:hidden;display:flex;flex-direction:column}
.rd-app::before{content:'';position:fixed;inset:0;z-index:-2;
  background:radial-gradient(900px 480px at 18% -8%,rgba(184,106,220,.20),transparent 60%),
    radial-gradient(760px 420px at 92% 6%,rgba(249,67,255,.13),transparent 55%),
    radial-gradient(700px 600px at 60% 110%,rgba(124,107,255,.12),transparent 60%),var(--rd-bg)}
.rd-app::after{content:'';position:fixed;inset:0;z-index:-1;pointer-events:none;
  background:radial-gradient(120% 120% at 50% 0%,transparent 60%,rgba(0,0,0,.55))}
.glass{background:var(--panel);border:1px solid var(--hair);-webkit-backdrop-filter:blur(22px) saturate(140%);backdrop-filter:blur(22px) saturate(140%)}
.rd-header{display:flex;align-items:center;gap:16px;padding:0 24px;border-bottom:1px solid var(--hair);
  background:rgba(10,10,14,.55);-webkit-backdrop-filter:blur(22px);backdrop-filter:blur(22px);z-index:5}
/* Hardcoded to the Highlightz brand purple (the --acc default), not var(--acc)
   itself: .kick-theme reassigns --acc to Kick's brand green, and this badge
   is a fixed brand mark that must stay purple on both platforms, the same
   way the --live green it replaced was constant across platforms. */
.rd-live{display:inline-flex;align-items:center;gap:8px;font-size:12px;font-weight:600;color:#c489e4;
  background:rgba(196,137,228,.14);padding:4px 12px;border-radius:var(--r-pill);border:1px solid rgba(196,137,228,.35)}
.rd-live .dot{width:7px;height:7px;border-radius:50%;background:#c489e4;animation:ping 2s infinite}
@keyframes ping{0%{box-shadow:0 0 0 0 rgba(196,137,228,.5)}70%{box-shadow:0 0 0 7px rgba(196,137,228,0)}100%{box-shadow:0 0 0 0 rgba(196,137,228,0)}}
@keyframes spin{to{transform:rotate(360deg)}}
.rd-search{flex:1;max-width:420px;position:relative}
.rd-search input{width:100%;background:rgba(255,255,255,.04);border:1px solid var(--hair);border-radius:var(--r-pill);
  color:var(--fg);font-size:12px;padding:8px 12px 8px 32px;outline:none;transition:var(--dur-fast)}
.rd-search input::placeholder{color:var(--fg-3)}
.rd-search input:focus{border-color:rgba(196,137,228,.5);background:rgba(255,255,255,.06);box-shadow:0 0 0 4px rgba(184,106,220,.12)}
.rd-search .si{position:absolute;left:13px;top:50%;transform:translateY(-50%);color:var(--fg-3)}
.rd-header .spacer{flex:1}
.rd-iconbtn{width:38px;height:38px;border-radius:50%;display:grid;place-items:center;
  background:rgba(255,255,255,.04);border:1px solid var(--hair);color:var(--fg-2);transition:var(--dur-fast)}
.rd-iconbtn:hover{color:var(--fg);background:rgba(255,255,255,.08)}
.rd-avatar{width:38px;height:38px;border-radius:50%;background:var(--grad);display:grid;place-items:center;
  font-weight:700;font-size:14px;color:#14021c;border:none;box-shadow:var(--glow)}
.rd-user-chip{display:flex;align-items:center;gap:8px;padding:4px 12px 4px 4px;border-radius:999px;
  background:rgba(255,255,255,.05);border:1px solid var(--hair)}
.rd-user-chip img{width:32px;height:32px;border-radius:50%;object-fit:cover}
.rd-user-chip .uc-init{width:32px;height:32px;border-radius:50%;background:var(--grad);display:grid;
  place-items:center;font-weight:700;font-size:12px;color:#14021c}
.rd-user-chip .uc-name{font-size:12px;font-weight:600;color:var(--fg-2)}
.rd-body{display:grid;grid-template-columns:322px 1fr;gap:16px;padding:16px 24px;overflow:hidden;min-height:0}
.rd-col{min-height:0;display:flex;flex-direction:column;gap:16px}
/* Clip Review has no side rail any more — adding streams moved to Live
   Streams — so the grid takes the full width instead of leaving a gap. */
.rd-body-full{grid-template-columns:1fr}
.rd-streampick{cursor:pointer;border-radius:15px;transition:var(--dur-fast)}
.rd-streampick.on{box-shadow:0 0 0 1px var(--acc-2)}
.rd-rail{border-radius:var(--r-lg);padding:16px;display:flex;flex-direction:column;gap:16px;overflow:hidden}
.rd-rail-head{display:flex;align-items:center;justify-content:space-between}
.rd-eyebrow{font-size:12px;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:var(--fg-3)}
.rd-count{font-size:12px;font-weight:600;color:var(--fg-2);background:rgba(255,255,255,.05);padding:4px 8px;border-radius:var(--r-pill)}
.rd-addrow{display:flex;gap:8px}
.rd-suggwrap{position:relative;flex:1;min-width:0;display:flex}
.rd-suggwrap .rd-input{width:100%}
.rd-sugg{position:absolute;top:calc(100% + 6px);left:0;z-index:60;background:#101016;
  border:1px solid var(--hair-2);border-radius:12px;box-shadow:0 14px 36px rgba(0,0,0,.55);
  max-height:320px;overflow-y:auto;overflow-x:hidden;padding:4px;
  /* Wider than the input on purpose: names + LIVE + viewers/game must fit on
     one line with no horizontal scrolling. Caps to the viewport on phones. */
  width:340px;max-width:calc(100vw - 44px)}
.rd-sugglabel{font-size:12px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--fg-3);padding:8px 8px 4px}
.rd-suggitem{display:flex;align-items:center;gap:8px;padding:8px 8px;border-radius:8px;cursor:pointer;font-size:12px;color:var(--fg)}
.rd-suggitem:hover{background:rgba(255,255,255,.06)}
.rd-suggitem .meta2{color:var(--fg-3);font-size:12px;margin-top:4px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.rd-sugglive{font-size:12px;font-weight:800;letter-spacing:.05em;color:#fff;background:#e91916;border-radius:4px;padding:4px 4px;flex-shrink:0}
.rd-suggempty{padding:12px 8px;font-size:12px;color:var(--fg-3)}
/* The label row carries the "Clear all" action, so it stops being padding-only
   and becomes a flex row. Same padding as before so nothing shifts. */
.rd-sugglabelrow{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:8px 8px 4px}
.rd-sugglabelrow .rd-sugglabel{padding:0}
.rd-suggclear{background:none;border:0;cursor:pointer;font:inherit;font-size:12px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--fg-3);padding:4px 4px;border-radius:5px}
.rd-suggclear:hover{color:var(--fg);background:rgba(255,255,255,.07)}
/* Per-row dismiss. Hidden until the row is hovered so eight of these do not
   read as a column of buttons, but kept focusable for keyboard users. */
.rd-suggx{margin-left:auto;flex-shrink:0;background:none;border:0;cursor:pointer;color:var(--fg-3);opacity:0;padding:4px;border-radius:5px;display:flex;align-items:center}
.rd-suggitem:hover .rd-suggx{opacity:1}
.rd-suggx:focus{opacity:1}
.rd-suggx:hover{color:var(--fg);background:rgba(255,255,255,.1)}
.rd-input{flex:1;min-width:0;background:rgba(255,255,255,.04);border:1px solid var(--hair);border-radius:var(--r-md);
  color:var(--fg);font-size:12px;padding:12px 12px;outline:none;transition:var(--dur-fast)}
.rd-input::placeholder{color:var(--fg-3)}
.rd-input:focus{border-color:rgba(196,137,228,.5);box-shadow:0 0 0 4px rgba(184,106,220,.1)}
.rd-select{background:rgba(255,255,255,.04);border:1px solid var(--hair);border-radius:var(--r-md);
  color:var(--fg);font-size:12px;padding:0 8px;outline:none;cursor:pointer}
.rd-select option{background:#15151c}
/* The account language picker (LanguagePicker): in the editor's Captions
   panel and the Auto Edit tab. A label and a select on one line. */
.lang-pick{margin:8px 0}
.lang-pick label{display:flex;align-items:center;gap:8px;font-size:12px;color:var(--fg-3)}
.lang-pick .rd-select{flex:1;min-width:0;max-width:260px;height:32px}
/* Settings tab (2026-09-16): one row per monitored channel with its preset
   and sensitivity dial, and a collapsible reference card. */
.rd-chan-row{display:grid;grid-template-columns:minmax(120px,1fr) 160px minmax(200px,1.4fr);gap:16px;align-items:center;
  padding:12px 0;border-top:1px solid var(--hair)}
.rd-chan-row:first-of-type{border-top:0}
.rd-chan-name{min-width:0;display:flex;flex-direction:column;gap:4px}
.rd-chan-name b{font-size:14px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.rd-chan-name span{font-size:12px;color:var(--fg-3)}
.rd-chan-ctl{display:flex;flex-direction:column;gap:4px;min-width:0}
.rd-chan-ctl>span{font-size:12px;color:var(--fg-3)}
.rd-chan-ctl .rd-select{width:100%}
.rd-chan-sens input[type=range]{width:100%;margin:8px 0 0;accent-color:var(--acc)}
.rd-chan-ends{display:flex;justify-content:space-between;font-size:12px;color:var(--fg-3)}
.rd-chan-ends i{font-style:normal}
@media(max-width:760px){.rd-chan-row{grid-template-columns:1fr;gap:8px}}
.rd-details summary{list-style:none;cursor:pointer;display:flex;align-items:center;gap:8px}
.rd-details summary::-webkit-details-marker{display:none}
.rd-details summary::after{content:'›';margin-left:auto;color:var(--fg-3);font-size:17px;transition:transform var(--dur-fast)}
.rd-details[open] summary::after{transform:rotate(90deg)}
.rd-btn{border:none;border-radius:var(--r-md);padding:12px 16px;font-size:12px;font-weight:600;
  display:inline-flex;align-items:center;justify-content:center;gap:8px;color:#fff;
  background:rgba(255,255,255,.06);border:1px solid var(--hair);transition:var(--dur-fast);white-space:nowrap}
.rd-btn:hover{background:rgba(255,255,255,.1)}
/* A SWITCHED-OFF BUTTON LOOKS SWITCHED OFF. There was no rule for it at all:
   a disabled .rd-btn kept its full colour and its pointer, so it read as a
   live button that did nothing when pressed (owner, 2026-11-19: "the post
   button is literally doing nothing when I press it"). */
.rd-btn:disabled{opacity:.5;cursor:default}
a.rd-btn{text-decoration:none}
.kick-theme{--acc:#53fc18;--acc-2:#39b515;--grad:linear-gradient(135deg,#53fc18 0%,#39b515 100%);--grad-soft:linear-gradient(135deg,rgba(83,252,24,.14),rgba(57,181,21,.10));--glow:0 0 0 1px rgba(83,252,24,.3),0 8px 30px -6px rgba(57,181,21,.4)}
.kick-theme .rd-btn.grad{box-shadow:0 6px 18px -6px rgba(83,252,24,.5)}
.kick-theme .rd-filter.active{box-shadow:0 4px 14px -4px rgba(83,252,24,.5)}
.kick-theme .rd-navitem.active::before{background:rgba(83,252,24,.1)}
.kick-theme .rd-navitem.active .ic{color:#53fc18}
/* The YouTube side (2026-12-23), offered only while the admin's switch says
   so. Same five rules as Kick's, in YouTube's red. */
.yt-theme{--acc:#ff5a52;--acc-2:#e0352b;--grad:linear-gradient(135deg,#ff5a52 0%,#e0352b 100%);--grad-soft:linear-gradient(135deg,rgba(255,90,82,.14),rgba(224,53,43,.10));--glow:0 0 0 1px rgba(255,90,82,.3),0 8px 30px -6px rgba(224,53,43,.4)}
.yt-theme .rd-btn.grad{box-shadow:0 6px 18px -6px rgba(255,90,82,.5)}
.yt-theme .rd-filter.active{box-shadow:0 4px 14px -4px rgba(255,90,82,.5)}
.yt-theme .rd-navitem.active::before{background:rgba(255,90,82,.1)}
.yt-theme .rd-navitem.active .ic{color:#ff5a52}
.rd-btn.grad{background:var(--grad);border:none;color:#fff;box-shadow:0 6px 18px -6px rgba(184,106,220,.6)}
.rd-btn.grad:hover{filter:brightness(1.08);box-shadow:0 8px 24px -6px rgba(184,106,220,.75)}
.rd-btn.live{background:var(--live);color:#052012;border:none}
.rd-btn.live:hover{filter:brightness(1.08)}
.rd-btn.danger{background:var(--danger-soft);color:var(--danger);border:1px solid rgba(255,90,120,.3)}
.rd-btn.danger:hover{background:rgba(255,90,120,.22)}
.rd-btn.ghost-force{background:rgba(255,138,76,.14);color:#f7a745;border:1px solid rgba(255,138,76,.3)}
.rd-btn.ghost-force:hover{background:rgba(255,138,76,.24)}
.rd-btn.sm{padding:8px 12px;font-size:12px;border-radius:10px}
/* The holiday sale (SaleStrip, SaleLine), only while it runs. */
.hz-salestrip{display:flex;align-items:center;flex-wrap:wrap;gap:8px 12px;margin:0 0 16px;padding:12px 16px;
  border-radius:var(--r-md);background:linear-gradient(135deg,rgba(193,39,45,.24),rgba(184,106,220,.16));
  border:1px solid rgba(255,227,163,.35);font-size:12px;line-height:1.5}
.hz-salestrip-t{flex:1 1 240px;min-width:0}
.hz-salestrip-code{letter-spacing:.08em;color:#ffe3a3}
.hz-salestrip-x{background:none;border:none;color:inherit;opacity:.7;font-size:16px;cursor:pointer;padding:4px 8px}
.hz-salestrip-x:hover{opacity:1}
.hz-saleline{margin-top:8px;font-size:12px;line-height:1.5;color:#ffe3a3}
.hz-was{opacity:.75;text-decoration:line-through;text-decoration-color:#ffe3a3}
.pn-line{margin-top:8px;font-size:12px;line-height:1.5;color:var(--fg-2)}
.pn-line b{color:var(--fg)}
.rd-streams{display:flex;flex-direction:column;gap:8px;overflow-y:auto;padding-right:4px;min-height:0}
.rd-stream{border-radius:var(--r-md);padding:12px;background:rgba(255,255,255,.025);border:1px solid var(--hair);transition:var(--dur-fast)}
.rd-stream:hover{border-color:var(--hair-2);background:rgba(255,255,255,.045)}
.rd-stream-top{display:flex;align-items:flex-start;justify-content:space-between;gap:8px}
.rd-stream-top>div:first-child{min-width:0;flex:1;overflow:hidden}
.rd-stream .nm{font-size:14px;font-weight:700;letter-spacing:-.01em;display:flex;align-items:center;gap:8px;overflow:hidden}
.rd-stream .nm .plat{width:6px;height:6px;border-radius:50%;flex-shrink:0;background:var(--acc);box-shadow:0 0 8px var(--acc)}
.rd-stream .mt{font-size:12px;color:var(--fg-2);margin-top:4px;display:flex;gap:4px;align-items:center;flex-wrap:wrap}
.rd-chip{font-size:12px;font-weight:600;padding:4px 8px;border-radius:var(--r-pill);background:rgba(255,255,255,.06);color:var(--fg-2);text-transform:capitalize}
.rd-stream-actions{display:flex;gap:4px;align-items:center;flex-shrink:0}
.rd-x{width:26px;height:26px;border-radius:8px;display:grid;place-items:center;background:transparent;border:none;color:var(--fg-3);transition:var(--dur-fast)}
.rd-x:hover{color:var(--danger);background:var(--danger-soft)}
.rd-score{margin-top:12px}
.rd-score-top{display:flex;align-items:baseline;justify-content:space-between;margin-bottom:8px}
.rd-score-top .lbl{font-size:12px;color:var(--fg-2);font-weight:500}
.rd-score-top .val{font-size:17px;font-weight:800;letter-spacing:-.03em;font-variant-numeric:tabular-nums;line-height:1}
.rd-track{height:8px;border-radius:var(--r-pill);background:rgba(255,255,255,.07);overflow:hidden;position:relative}
.rd-fill{height:100%;border-radius:var(--r-pill);transition:background .6s;position:relative}
.rd-fill::after{content:'';position:absolute;right:0;top:0;bottom:0;width:14px;background:rgba(255,255,255,.5);filter:blur(5px);opacity:.7}
.rd-thr{position:absolute;top:-2px;bottom:-2px;width:2px;background:rgba(255,255,255,.65);box-shadow:0 0 5px rgba(255,255,255,.45);border-radius:1px;pointer-events:none}
/* A sweep across the whole track, not a fill animation, because the percentage
   can legitimately sit still for minutes: the audio decode reports every 30s of
   decoded audio, and a bar that has not moved since the last update is
   indistinguishable from a hung job. This keeps moving regardless of progress,
   and works at 0% where a fill-based shimmer would have nothing to shimmer. */
.rd-track.working::after{content:'';position:absolute;top:0;bottom:0;width:36%;
  background:linear-gradient(90deg,transparent,rgba(196,137,228,.5),transparent);
  animation:rdScan 1.7s ease-in-out infinite;pointer-events:none}
@keyframes rdScan{0%{left:-36%}100%{left:100%}}
.rd-livedot{display:inline-block;width:6px;height:6px;border-radius:50%;background:var(--acc);
  margin-right:8px;vertical-align:middle;animation:rdBreathe 1.4s ease-in-out infinite}
@keyframes rdBreathe{0%,100%{opacity:.35;transform:scale(.82)}50%{opacity:1;transform:scale(1)}}
@media(prefers-reduced-motion:reduce){
  /* Still legible without motion: the elapsed counter alone proves liveness. */
  .rd-track.working::after{animation:none;opacity:.25}
  .rd-livedot{animation:none;opacity:.9}
}
.rd-sigs{display:flex;gap:4px;margin-top:8px;flex-wrap:wrap}
.rd-sig{font-size:12px;padding:4px 8px;border-radius:6px;background:rgba(255,255,255,.05);color:var(--fg-2);font-variant-numeric:tabular-nums}
/* Training studio sliders */
.tr-dim-head{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:4px}
.tr-dim-label{font-size:14px;font-weight:700}
.tr-dim-hint{font-size:12px;font-weight:500;color:var(--fg-3);margin-left:8px}
.tr-dim-val{font-size:17px;font-weight:800;color:var(--acc);font-variant-numeric:tabular-nums;min-width:26px;text-align:right}
.tr-slider{width:100%;height:6px;-webkit-appearance:none;appearance:none;background:rgba(255,255,255,.09);border-radius:99px;outline:none;cursor:pointer}
.tr-slider::-webkit-slider-thumb{-webkit-appearance:none;appearance:none;width:18px;height:18px;border-radius:50%;background:linear-gradient(135deg,#f943ff,#b86adc);box-shadow:0 0 10px rgba(184,106,220,.6);cursor:pointer}
.tr-slider::-moz-range-thumb{width:18px;height:18px;border:none;border-radius:50%;background:linear-gradient(135deg,#f943ff,#b86adc);box-shadow:0 0 10px rgba(184,106,220,.6);cursor:pointer}
.rd-profile{margin-top:12px;padding:12px;border-radius:var(--r-md);background:rgba(0,0,0,.25);border:1px solid var(--hair)}
.rd-pgrid{display:grid;grid-template-columns:1fr 1fr;gap:8px 12px}
.rd-pcell .k{font-size:12px;color:var(--fg-3);text-transform:uppercase;letter-spacing:.06em;font-weight:600}
.rd-pcell .v{font-size:14px;font-weight:700;font-variant-numeric:tabular-nums;margin-top:4px}
.rd-learn{margin-top:8px;font-size:12px;font-weight:600;display:flex;align-items:center;gap:4px}
.rd-learnbar{flex:1;height:4px;border-radius:var(--r-pill);background:rgba(255,255,255,.08);overflow:hidden}
.rd-learnbar>div{height:100%;background:var(--grad);border-radius:var(--r-pill);transition:transform var(--dur-slow) var(--ease)}
/* CALIBRATION. The engine suppresses every trigger until the profile has
   `calibration_target` velocity samples (60, one every 3s, so about three
   minutes). A channel therefore sits there looking live and producing
   nothing, and before this the card said so in the least helpful way
   available: it printed "Calibrated" at ten samples, which is not the
   engine's gate and told the user the opposite of what was happening.

   The fill only moves every three seconds, which reads as frozen. The sweep
   is what says "working" between those steps. */
/* The banner. Tinted from the accent so it carries the platform's colour on
   both Twitch and Kick, and bordered so it reads as its own block rather
   than as a caption on the score below it. */
.rd-calbox{margin-top:12px;padding:12px;border-radius:12px;background:var(--grad-soft);
  border:1px solid var(--hair-2)}
@supports (color:color-mix(in srgb,#000 50%,#fff)){
  .rd-calbox{border-color:color-mix(in srgb,var(--acc) 28%,transparent)}
}
.rd-calbox .rd-cal{margin-top:0}
.rd-calbox .rd-cal-note{margin-top:8px}
.rd-cal{margin-top:8px;display:flex;align-items:center;gap:8px;flex-wrap:wrap;
  font-size:12px;font-weight:700;color:var(--acc)}
.rd-cal .dot{width:8px;height:8px;border-radius:var(--r-pill);background:var(--acc);
  flex-shrink:0;animation:calPulse 1.4s ease-in-out infinite}
@keyframes calPulse{0%,100%{opacity:1;transform:scale(1)}50%{opacity:.3;transform:scale(.65)}}
.rd-calbar{position:relative;flex:1;min-width:96px;height:8px;border-radius:var(--r-pill);
  background:rgba(255,255,255,.08);overflow:hidden}
/* scaleX, not width: width is not a composited property, so animating it
   relayouts the card every frame. The learn bar beside it already does this
   and test_nothing_transitions_a_layout_property enforces it. */
.rd-calbar>i{display:block;width:100%;height:100%;border-radius:var(--r-pill);
  background:var(--grad);transform-origin:left center;
  transition:transform var(--dur-slow) var(--ease)}
.rd-calbar::after{content:'';position:absolute;left:0;top:0;bottom:0;width:38%;
  background:linear-gradient(90deg,transparent,rgba(255,255,255,.3),transparent);
  animation:calSweep 1.6s linear infinite}
@keyframes calSweep{from{transform:translateX(-110%)}to{transform:translateX(330%)}}
.rd-cal-n{color:var(--fg-3);font-weight:600;flex-shrink:0}
.rd-cal-note{margin-top:4px;font-size:12px;font-weight:500;color:var(--fg-3);line-height:1.5}
/* THE BORDER FOLLOWS THE THEME, which a hardcoded rgba did not. .kick-theme
   overrides --acc and --grad-soft, so on Kick the first version of this chip
   was green text on a green wash inside a Twitch-purple outline. The plain
   hairline is the fallback for browsers without color-mix; the @supports
   below tints it from whichever accent is in force. */
.rd-chip.cal{background:var(--grad-soft);color:var(--acc);border:1px solid var(--hair-2)}
@supports (color:color-mix(in srgb,#000 50%,#fff)){
  .rd-chip.cal{border-color:color-mix(in srgb,var(--acc) 35%,transparent)}
}
@media(prefers-reduced-motion:reduce){
  /* The bar still fills; only the two loops stop. Someone who asked for less
     motion still needs to see that this is in progress. */
  .rd-cal .dot,.rd-calbar::after{animation:none}
}
.rd-empty{text-align:center;color:var(--fg-3);font-size:12px;padding:32px 12px;line-height:1.6}
.rd-empty .ic{color:var(--fg-3);display:flex;justify-content:center;margin-bottom:8px}
.rd-main{min-height:0;display:flex;flex-direction:column;gap:16px;overflow:hidden}
.rd-toolbar{display:flex;align-items:center;gap:12px}
.rd-toolbar h2{font-size:17px;font-weight:700;letter-spacing:-.02em}
/* The title line now carries the count itself, because the screen name is
   already in the page header two inches above and saying it twice cost a whole
   row. Sized up from 12px accordingly: it is the first thing on the line. */
/* LEAD WITH IT. This is the single fact that decides what a returning user
   does, and Clip Review is the screen they land on — but it was set at 14px
   in a row of controls, the same size as the sort labels beside it. At
   --t-h2 it is the first thing the eye lands on and the rest of the toolbar
   reads as what it is: the controls for the thing the number counts.
   tabular-nums and a fixed min-width so 9 becoming 10 cannot shift the
   controls to its right. */
.rd-toolbar-count{font-size:var(--t-h2);font-weight:800;color:var(--fg);
  letter-spacing:-.025em;line-height:1;font-variant-numeric:tabular-nums;
  min-width:5ch;margin-right:var(--s-2)}
@media(max-width:700px){ .rd-toolbar-count{font-size:var(--t-h3)} }
.rd-toolbar-meta{display:inline-flex;align-items:center;gap:4px;font-size:12px;color:var(--fg-3);
  font-variant-numeric:tabular-nums}
.rd-toolbar-meta svg{color:var(--live)}
/* The last few of the weekly library allowance. Amber rather than red: they
   have not done anything wrong and nothing is broken, they are just near the
   end of what the plan keeps. Colour AND the wording change, so the state does
   not rest on hue alone. */
.rd-toolbar-meta.warn{color:var(--pending)}
.rd-toolbar-meta.warn svg{color:var(--pending)}
/* Free's watching hours (WatchHoursMeter): under "Monitored streams". */
.rd-wh{display:flex;flex-direction:column;gap:var(--s-2);padding:var(--s-3);border-radius:var(--r-md);
  border:1px solid var(--hair);background:rgba(255,255,255,.03);font-size:12px;color:var(--fg-2)}
.rd-wh.out{border-color:var(--pending);background:rgba(255,184,77,.08)}
.rd-wh-top{display:flex;align-items:center;justify-content:space-between;gap:var(--s-2);flex-wrap:wrap}
.rd-wh-top b{color:var(--fg)}
.rd-wh-bar{height:4px;border-radius:999px;background:rgba(255,255,255,.08);overflow:hidden}
.rd-wh-bar i{display:block;height:100%;background:var(--grad)}
.rd-wh.out .rd-wh-bar i{background:var(--pending)}
.rd-wh-sub{color:var(--fg-3);line-height:1.4}
.rd-packs{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:var(--s-2)}
.rd-pack{all:unset;box-sizing:border-box;cursor:pointer;display:flex;flex-direction:column;gap:var(--s-1);
  padding:var(--s-3);border-radius:var(--r-md);border:1px solid var(--hair);background:rgba(255,255,255,.04);text-align:center}
.rd-pack:hover{border-color:var(--acc)}
.rd-pack b{font-size:18px;color:var(--fg)}
.rd-pack span{font-size:12px;color:var(--fg-3)}
.rd-pack[aria-busy="true"]{opacity:.6;cursor:default}
/* Free's watching left, in the top bar on every screen (HoursPill). The long
   words on a wide screen, the bare time on a phone, where the page title is
   what gives way (the header block for max-width:700px). */
.rd-hours{all:unset;box-sizing:border-box;cursor:pointer;display:inline-flex;align-items:center;gap:var(--s-1);
  font-size:12px;font-weight:600;color:var(--fg);white-space:nowrap;flex-shrink:0;
  padding:var(--s-1) var(--s-3);border-radius:var(--r-pill);border:1px solid var(--hair);background:rgba(255,255,255,.04)}
.rd-hours:hover{border-color:var(--acc)}
.rd-hours:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.rd-hours.out{color:var(--pending);border-color:var(--pending);background:rgba(255,184,77,.08)}
.rd-hours-s{display:none}
/* The end of Free (FreeEndBar): one line under the header on every screen. */
.rd-freebar{display:flex;align-items:center;flex-wrap:wrap;gap:var(--s-2);padding:var(--s-2) var(--s-5);
  background:var(--pending-soft);border-bottom:1px solid var(--pending-soft);font-size:12px;font-weight:600;color:var(--pending)}
.rd-freebar-rest{color:var(--fg-2);font-weight:500}
.rd-freebar-go{margin-left:auto;color:#000;background:var(--pending);text-decoration:none;
  padding:var(--s-1) var(--s-3);border-radius:var(--s-2);font-weight:700;white-space:nowrap}
@media(max-width:700px){.rd-freebar{padding:var(--s-2) var(--s-4)}}
@media(max-width:700px){
  .rd-hours{padding:var(--s-1) var(--s-2)}
  .rd-hours-l{display:none}
  .rd-hours-s{display:inline}
}
/* Autopilot, named where clips are decided (AutopilotChip). A pill in the
   title line, never a row of its own: nothing may be added above the first
   clip on this screen (tests/test_dashboard_density.py). "off" is the one
   that asks for a press, so it is the one drawn in the accent. */
.rd-apchip{display:inline-flex;align-items:center;gap:var(--s-1);font:inherit;font-size:12px;font-weight:600;
  line-height:1;padding:var(--s-2) var(--s-3);border-radius:999px;cursor:pointer;white-space:nowrap;
  border:1px solid rgba(255,255,255,.14);background:rgba(255,255,255,.05);color:var(--fg-2)}
.rd-apchip svg{color:var(--acc)}
.rd-apchip:hover{border-color:var(--acc);color:var(--fg)}
.rd-apchip.on{border-color:rgba(46,224,138,.4);background:var(--live-soft);color:var(--fg)}
.rd-apchip.on svg{color:var(--live)}
.rd-apchip.off{border-color:var(--acc);background:var(--grad-soft);color:var(--fg)}
.rd-apstrip{margin:var(--s-3) 0 0;padding:var(--s-3) var(--s-4);border-radius:12px;
  border:1px solid rgba(255,255,255,.12);background:var(--grad-soft)}
.rd-apstrip .sc-sub{flex:1;min-width:220px;color:var(--fg-2)}
.rd-apstrip .sc-sub b{color:var(--fg)}
.rd-apstrip > svg{color:var(--acc);flex-shrink:0}
.rd-toolbar-acts{display:flex;gap:8px;align-items:center;margin-left:auto}
/* The controls row: what you are LOOKING at, kept apart from the row above,
   which is what you can DESTROY. */
.rd-controls{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.rd-sortwrap{display:flex;align-items:center;gap:0;margin-left:auto}
/* Sort field and direction read as one control, so they are welded: the field
   menu loses its right radius and the direction button its left, and they
   share the seam. Two separate pills invited people to read the arrow as
   unrelated to the menu beside it. */
.rd-sortwrap .rd-menu-btn{border-top-right-radius:0;border-bottom-right-radius:0;border-right-color:transparent}
.rd-dir{display:inline-flex;align-items:center;gap:4px;font:inherit;font-size:12px;font-weight:600;
  color:var(--fg-2);background:rgba(255,255,255,.04);border:1px solid var(--hair);
  border-top-left-radius:0;border-bottom-left-radius:0;
  border-top-right-radius:var(--r-md);border-bottom-right-radius:var(--r-md);
  padding:8px 12px;cursor:pointer;transition:var(--dur-fast);white-space:nowrap}
.rd-dir:hover{color:var(--fg);background:rgba(255,255,255,.07);border-color:var(--hair-2)}

/* ── RdMenu ── a dropdown that obeys this stylesheet, unlike <select>. */
.rd-menu{position:relative}
.rd-menu-btn{display:inline-flex;align-items:center;gap:8px;font:inherit;font-size:12px;font-weight:600;
  color:var(--fg-2);background:rgba(255,255,255,.04);border:1px solid var(--hair);
  border-radius:var(--r-md);padding:8px 12px;cursor:pointer;transition:var(--dur-fast);white-space:nowrap}
.rd-menu-btn:hover{color:var(--fg);background:rgba(255,255,255,.07);border-color:var(--hair-2)}
.rd-menu-btn.open{color:var(--fg);border-color:var(--acc);background:rgba(184,106,220,.10)}
.rd-menu-lbl{color:var(--fg-3);font-weight:600}
.rd-menu-val{color:var(--fg);font-weight:700;max-width:15ch;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.rd-menu-caret{display:flex;color:var(--fg-3);transition:transform var(--dur-fast)}
.rd-menu-caret.open{transform:rotate(180deg)}
.rd-menu-pop{position:absolute;top:calc(100% + 6px);left:0;z-index:60;min-width:100%;
  max-height:290px;overflow-y:auto;padding:4px;border-radius:12px;
  background:#15151f;border:1px solid var(--hair-2);
  box-shadow:0 18px 40px -12px rgba(0,0,0,.7);display:flex;flex-direction:column;gap:4px}
.rd-menu-pop.right{left:auto;right:0}
.rd-menu-item{display:flex;align-items:center;gap:8px;width:100%;text-align:left;
  font:inherit;font-size:12px;font-weight:600;color:var(--fg-2);background:none;border:0;
  padding:8px 8px;border-radius:8px;cursor:pointer;transition:var(--dur-fast)}
.rd-menu-item:hover{background:rgba(255,255,255,.06);color:var(--fg)}
.rd-menu-item.on{color:var(--acc);background:rgba(184,106,220,.12)}
.rd-menu-item-l{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.rd-menu-item-s{font-size:12px;color:var(--fg-3);font-weight:500}
.rd-menu-tick{display:flex;flex-shrink:0}
.cull-panel{position:absolute;top:calc(100% + 8px);right:0;z-index:40;width:260px;padding:16px;border-radius:12px;display:flex;flex-direction:column;gap:8px}
.cull-row{display:flex;justify-content:space-between;align-items:baseline}
.cull-lbl{font-size:12px;color:var(--fg-2);font-weight:600}
.cull-val{font-size:24px;font-weight:800;font-variant-numeric:tabular-nums}
.cull-slider{width:100%;accent-color:var(--acc);cursor:pointer}
.cull-preview{display:flex;justify-content:space-between;font-size:12px;font-weight:700}
.plat-switch{position:relative;display:flex;gap:0;background:rgba(255,255,255,.06);border:1px solid var(--hair);border-radius:99px;padding:4px;user-select:none}
.plat-sw-pill{position:absolute;top:3px;bottom:3px;left:3px;width:calc(50% - 3px);border-radius:99px;pointer-events:none;transition:transform var(--dur-slow) var(--ease-spring),background var(--dur-slow) ease,box-shadow var(--dur-slow) ease}
.plat-sw-pill.kick{transform:translateX(100%);background:#53fc18;box-shadow:0 2px 14px -3px rgba(83,252,24,.7)}
.plat-sw-pill.twitch{transform:translateX(0);background:#9146ff;box-shadow:0 2px 14px -3px rgba(145,70,255,.7)}
/* Three sides when YouTube is offered: the pill is a third wide and its
   third stop is YouTube's. */
.plat-switch.three .plat-sw-pill{width:calc((100% - 6px) / 3)}
.plat-sw-pill.youtube{transform:translateX(200%);background:#ff5a52;box-shadow:0 2px 14px -3px rgba(255,90,82,.7)}
.plat-sw-btn{position:relative;z-index:1;flex:1;border:none;border-radius:99px;padding:8px 16px;font-size:12px;font-weight:700;cursor:pointer;background:transparent;transition:color var(--dur-slow) ease,transform var(--dur-fast) ease;-webkit-tap-highlight-color:transparent}
.plat-sw-btn:active{transform:scale(.93)}
.plat-sw-btn.sw-on-twitch{color:#fff}.plat-sw-btn.sw-on-youtube{color:#fff}.plat-sw-btn.sw-on-kick{color:#0a0a0e}.plat-sw-btn.sw-off{color:var(--fg-2)}
/* ── Platform-switch sweep ─────────────────────────────────────────────────
   A skewed band in the target platform's colour crosses the whole app in
   800ms (PLAT_SWEEP_MS in the script: the swap happens at 400ms, while the
   band covers everything), with "Switching to Kick/Twitch" riding on it.
   Then the new screen settles in. 800ms is a deliberate reveal, so it keeps
   its own value rather than a duration token. */
.plat-wipe{position:fixed;inset:0;z-index:900;pointer-events:none;overflow:hidden}
.plat-wipe-band{position:absolute;top:-20%;bottom:-20%;left:-40%;right:-40%;
  transform:translateX(-135%) skewX(-14deg);animation:plat-band 800ms ease-in-out both}
.plat-wipe-twitch .plat-wipe-band{background:linear-gradient(135deg,#9146ff 0%,#7c6bff 100%)}
.plat-wipe-kick .plat-wipe-band{background:linear-gradient(135deg,#53fc18 0%,#39b515 100%)}
.plat-wipe-youtube .plat-wipe-band{background:linear-gradient(135deg,#ff5a52 0%,#e0352b 100%)}
.plat-wipe-youtube .plat-wipe-word{color:#fff}
@keyframes plat-band{0%{transform:translateX(-135%) skewX(-14deg)}36%,64%{transform:translateX(0) skewX(-14deg)}100%{transform:translateX(135%) skewX(-14deg)}}
.plat-wipe-word{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px;
  animation:plat-word 800ms ease-in-out both}
.plat-wipe-k{font-size:12px;font-weight:700;letter-spacing:.18em;text-transform:uppercase;opacity:.85}
.plat-wipe-word b{font-size:44px;font-weight:800;letter-spacing:-.03em;line-height:1}
.plat-wipe-twitch .plat-wipe-word{color:#fff}
.plat-wipe-kick .plat-wipe-word{color:#0a0a0e}
@keyframes plat-word{0%,22%{opacity:0;transform:translateY(16px)}34%,66%{opacity:1;transform:none}78%,100%{opacity:0;transform:translateY(-16px)}}
.rd-screen.plat-in{animation:plat-in var(--dur-slow) var(--ease) both}
@keyframes plat-in{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
@media(prefers-reduced-motion:reduce){.plat-wipe{display:none}.rd-screen.plat-in{animation:none}}
.rd-filters{display:flex;gap:4px;background:rgba(255,255,255,.04);padding:4px;border-radius:var(--r-pill);border:1px solid var(--hair)}
.rd-filter{border:none;background:transparent;color:var(--fg-2);font-size:12px;font-weight:600;
  display:inline-flex;align-items:center;gap:8px;
  padding:8px 12px;border-radius:var(--r-pill);transition:var(--dur-fast)}
.rd-filter:hover{color:var(--fg)}
.rd-filter.active{color:#fff;background:var(--grad);box-shadow:0 4px 14px -4px rgba(184,106,220,.6)}
/* .rd-filter-n (the count badge on a chip) was removed with Clip Review's
   status chips — Review is pending-only now, so All/Pending/Approved was one
   live chip and two that selected nothing. The chip styles above stay: the
   Training mode toggle and the admin sort still use them, without counts. */
/* SPLIT QUEUE. Two independently sorted sections, inside ONE scroller.
   .rd-grid is itself the scrolling box (flex:1 + overflow-y:auto), so stacking
   two of them gives the screen two scrollbars and pins each half inside its own
   little viewport. The scroll moves out to the wrapper and the sections are
   plain grids with the same columns. */
.rd-sects{flex:1;overflow-y:auto;padding-right:4px;min-height:0;
  display:flex;flex-direction:column;gap:24px}
.rd-sect-g{display:grid;grid-template-columns:repeat(auto-fill,minmax(310px,1fr));
  gap:16px;align-items:stretch}
.rd-sect-h{display:flex;align-items:center;gap:8px;margin-bottom:12px;
  padding-bottom:8px;border-bottom:1px solid var(--hair)}
.rd-sect-t{font-size:12px;font-weight:700;letter-spacing:.12em;
  text-transform:uppercase;color:var(--fg-3)}
/* Same pill as .rd-count, down to the padding: it is the same idea (a count
   beside a label) and two near-identical pills read as a mistake. */
.rd-sect-n{font-size:12px;font-weight:600;color:var(--fg-2);
  background:rgba(255,255,255,.05);padding:4px 8px;border-radius:var(--r-pill)}
/* In a section header the picker sits right; in the toolbar it already does. */
.rd-sortwrap.compact{margin-left:auto}
.rd-grid{flex:1;overflow-y:auto;padding-right:4px;display:grid;grid-template-columns:repeat(auto-fill,minmax(310px,1fr));gap:16px;align-content:start;align-items:stretch;min-height:0}
/* min-height, not height. The thumbnail is 16:9 of the COLUMN width, so a card in
   a wide column is taller than one in a narrow column — a fixed 360px fits at the
   310px grid minimum and clips the action row (the "Open on Twitch" button) once
   columns get wider. The grid still stretches every card in a row to the tallest,
   so rows stay level. */
.rd-clip{border-radius:var(--r-lg);overflow:hidden;background:var(--panel);border:1px solid var(--hair);transition:transform var(--dur-slow) var(--ease),border-color var(--dur-slow),box-shadow var(--dur-slow);display:flex;flex-direction:column;min-height:360px}
.rd-clip:hover{transform:translateY(-4px);border-color:rgba(196,137,228,.35);box-shadow:var(--shadow-card)}
/* aspect-ratio, not the height:0 + padding-bottom:56.25% hack. Percentage padding
   resolves to ZERO while a grid row is being intrinsically sized, so the row came
   out shorter than the card it had to hold and the thumbnail pushed the buttons
   out through the bottom edge. aspect-ratio is counted during intrinsic sizing,
   which is what makes min-height above actually reach the content. */
.rd-media{position:relative;width:100%;aspect-ratio:16/9;overflow:hidden}
.rd-thumb{position:absolute;inset:0}
.rd-thumb::after{content:'';position:absolute;inset:0;background:linear-gradient(180deg,transparent 40%,rgba(0,0,0,.55))}
.rd-media::after{content:'';position:absolute;inset:0;background:linear-gradient(180deg,transparent 40%,rgba(0,0,0,.55));pointer-events:none;z-index:1}
.rd-play{position:absolute;inset:0;display:grid;place-items:center;z-index:2}
.rd-play .ring{width:56px;height:56px;border-radius:50%;display:grid;place-items:center;padding-left:4px;
  background:rgba(20,12,30,.4);border:1.5px solid rgba(255,255,255,.85);color:#fff;backdrop-filter:blur(4px);transition:transform var(--dur-fast),background var(--dur-fast)}
.rd-clip:hover .rd-play .ring{transform:scale(1.08);background:var(--grad);border-color:transparent;box-shadow:var(--glow)}
/* Both badges overlay the clip player, so a backdrop-filter on them means the
   browser re-blurs that patch of video on every decoded frame. They also sit
   one-per-card in the review grid, each its own blur layer, which is what made
   scrolling a full queue heavy. An opaque background gives the same contrast
   over a bright thumbnail for none of the per-frame cost. */
.rd-scorebadge{position:absolute;top:10px;right:10px;z-index:2;display:inline-flex;align-items:center;gap:4px;
  font-size:12px;font-weight:700;padding:4px 8px;border-radius:var(--r-pill);color:#fff;
  background:rgba(10,8,14,.82);border:1px solid rgba(255,255,255,.16);font-variant-numeric:tabular-nums}
.rd-scorebadge .pip{width:6px;height:6px;border-radius:50%}
.rd-viralbadge{position:absolute;top:10px;left:10px;z-index:2;display:inline-flex;align-items:center;gap:4px;
  font-size:12px;font-weight:800;padding:4px 8px;border-radius:var(--r-pill);color:#fff;
  background:rgba(10,8,14,.82);border:1px solid rgba(255,255,255,.16);font-variant-numeric:tabular-nums}
.rd-viralbadge.hot{background:linear-gradient(135deg,#f7a745,#f943ff);border-color:transparent;box-shadow:0 3px 14px -3px rgba(247,167,69,.65)}
.rd-viralbadge.warm{color:#ffc25c;border-color:rgba(255,194,92,.35)}
/* HIGH INTEREST. Highlightz measured an unusual spike of audience activity at
   this timestamp — used by both the crowd suggester and the VOD scanner, which
   are the same finding arrived at two ways. Sits under the virality badge so
   both are readable. */
.rd-clippedbadge{position:absolute;top:38px;left:10px;z-index:2;display:inline-flex;align-items:center;gap:4px;
  font-size:12px;font-weight:800;letter-spacing:.02em;padding:4px 8px;border-radius:99px;color:#0b0b12;
  background:linear-gradient(135deg,#3ee08a,#2ee0c8);box-shadow:0 3px 12px -3px rgba(62,224,138,.6)}
/* ── Crowd suggestions ────────────────────────────────────────────────────
   A moment VIEWERS clipped, surfaced without consulting our score. It has to
   look unlike everything else in the grid, because it means something else:
   every other card is the detector saying "I found this", and this one is the
   detector saying "I did not, they did".

   Its own purple, --sug (it was gold; recoloured on the owner's call). The
   viral badge runs orange-to-pink and the crowd-clipped badge is green-to-
   teal, so this still reads as its own thing at a glance rather than as a
   variant of either.

   NO backdrop-filter, deliberately — see the note above the badge rules. These
   sit over a playing clip and a blur layer there costs a re-blur of that patch
   on every decoded frame, which is what made scrolling a full queue stutter.

   WHAT ONLY THE SUGGESTED CARDS DID, AND WHAT IT COST. The first version of
   this ran a full-card pulse — a ::after ring animating opacity from 0 to .75
   on a 2.6s loop — over a 30px-blur glow on the card itself. The comment here
   claimed the compositor could do that "without repainting the card". It could
   not: the pseudo-element was never promoted to its own layer, so every frame
   repainted the card region, and that repaint dragged the expensive glow in
   with it. The two compounded, and the cost scaled with how many suggestions
   were on screen — which is why it was ONLY ever the suggested clips.

   MEASURED on the real page at 1440x1000 with 20 suggested cards, isolating
   one change at a time:
       as it shipped                     47.6 fps   p95 33.4ms   23% dropped
       pulse off                         54.8 fps   p95 33.3ms    7%
       pulse off + glow off              60.0 fps   p95 16.8ms    0%
   So BOTH were real, the pulse the larger half. `will-change:opacity` on the
   ring was tried and made it WORSE (45.6 fps, 23%) — promoting twenty layers
   costs more than the repaint it saves.

   WHAT IT DOES NOW. The ring is gone, the glow keeps a 14px blur instead of
   30, and the pulse moved to the BADGE — one small element per card rather
   than the whole card's area, which is cheap enough to be free:
       static glow + badge pulse         60.0 fps   p95 16.8ms    0% dropped
   The card still reads as glowing and alive; it just stopped repainting
   a 310x323 region twenty times over on every frame to do it. */
.rd-clip.suggested{position:relative;border-color:rgba(196,137,228,.7);
  box-shadow:0 0 0 1px rgba(196,137,228,.3),0 4px 14px -6px rgba(184,106,220,.45)}
.rd-clip.suggested:hover{border-color:rgba(196,137,228,.95);
  box-shadow:0 0 0 1px rgba(196,137,228,.45),0 8px 22px -8px rgba(184,106,220,.6)}
.rd-sugbadge{position:absolute;top:10px;right:10px;z-index:2;display:inline-flex;align-items:center;gap:4px;
  font-size:12px;font-weight:800;letter-spacing:.02em;padding:4px 8px;border-radius:var(--r-pill);
  color:#221129;background:linear-gradient(135deg,var(--sug),var(--sug-deep));
  animation:sugpulse 2.6s ease-in-out infinite}
/* The pulse, on the badge and nothing else. ~90x26px of repaint per card
   instead of the whole card, which is the entire difference between 23% of
   frames dropped and none. */
@keyframes sugpulse{
  0%,100%{box-shadow:0 3px 10px -3px rgba(184,106,220,.5)}
  50%{box-shadow:0 3px 20px -2px rgba(184,106,220,.95)}
}
/* A player is open: stop animating. Same reasoning as the blur rules below —
   anything repainting on a timer competes with video decode. */
body.hz-player .rd-sugbadge{animation:none;box-shadow:0 3px 14px -3px rgba(184,106,220,.7)}
@media(prefers-reduced-motion:reduce){
  .rd-sugbadge{animation:none;box-shadow:0 3px 14px -3px rgba(184,106,220,.7)}
}
/* .rd-sugby (a chip naming the viewer whose clip this is) was removed. The
   queue now describes what HIGHLIGHTZ did — it detected the moment from a
   spike in audience interest — rather than crediting individual clippers,
   which read as though the product had outsourced the work. The name is no
   longer stored either: once nothing displayed it, `suggested_by` was a third
   party's identity kept for no reason, so the field is gone from the record. */
/* Amber, matching the weekly-allowance warning: not an error and not a
   verdict on the clip, just a fact that changes what you can do with it. Sits
   bottom-right so it never collides with the score or suggested badge. */
.rd-apbadge{position:absolute;left:10px;bottom:10px;z-index:2;display:inline-flex;align-items:center;gap:4px;
  font-size:12px;font-weight:700;letter-spacing:.02em;padding:4px 8px;border-radius:7px;
  color:#fff;background:rgba(124,107,255,.92)}
.rd-apbadge.failed{background:rgba(255,138,76,.92);color:#0a0a0a}
.rd-apbadge.rendering{background:rgba(196,137,228,.92);color:#0a0a0a}
.rd-apbadge.waiting_file{background:rgba(255,255,255,.18)}
.ap{margin-top:12px;padding:16px}
.ap.on{border-color:rgba(184,106,220,.35)}
.ap-head{display:flex;align-items:center;gap:12px}
.ap-title{flex:1;min-width:0;display:flex;align-items:center;gap:12px}
.ap-title h3{margin:0}
.ap-title .desc{font-size:12px;color:var(--fg-3)}
.ap-switch{all:unset;box-sizing:border-box;cursor:pointer;width:48px;height:28px;border-radius:99px;background:rgba(255,255,255,.12);
  border:1px solid var(--hair-2);position:relative;flex-shrink:0;transition:background var(--dur-fast)}
.ap-switch i{position:absolute;top:2px;left:2px;width:22px;height:22px;border-radius:50%;background:#fff;transition:transform var(--dur-fast)}
.ap-switch.on{background:var(--grad);border-color:transparent}
.ap-switch.on i{transform:translateX(20px)}
.ap-switch:disabled{opacity:.6;cursor:default}
.ap-body{margin-top:16px;display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px}
.ap-grp{display:flex;flex-direction:column;gap:8px;min-width:0}
.ap-grp label{font-size:12px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--fg-3)}
.ap-row{display:flex;align-items:center;gap:8px;font-size:12px;color:var(--fg-3)}
.ap-row .ed-in{width:auto;flex:0 1 160px}
.ap-toggles{flex-direction:row;flex-wrap:wrap;align-items:center;grid-column:1/-1}
.apx{max-width:1080px;margin:0 auto;padding:8px 0 48px;display:flex;flex-direction:column;gap:24px}
.apx .hint{font-size:12px;color:var(--fg-3);line-height:1.5}
.apx.apx-embed{max-width:none;margin:0;padding:0;scroll-margin-top:16px}
.apx-more{display:flex;flex-direction:column;gap:24px}
.apx-tabs{display:inline-flex;gap:4px;padding:4px;border-radius:99px;background:rgba(255,255,255,.05);border:1px solid var(--hair);align-self:flex-start}
.apx-tabs button{all:unset;cursor:pointer;display:inline-flex;align-items:center;gap:8px;padding:8px 16px;border-radius:99px;font-size:14px;font-weight:700;color:var(--fg-3)}
.apx-tabs button:hover{color:var(--fg)}
.apx-tabs button.on{background:var(--grad-soft);color:#fff;box-shadow:inset 0 0 0 1px rgba(196,137,228,.4)}
/* On a phone a row of four pills (the Campaigns filter) is wider than the
   screen; it scrolls inside its own pill instead of panning the page. */
@media(max-width:700px){.apx-tabs{max-width:100%;overflow-x:auto;scrollbar-width:none}.apx-tabs::-webkit-scrollbar{display:none}.apx-tabs button{flex-shrink:0;white-space:nowrap}}
.apx-hero{padding:24px;border-radius:24px;border:1px solid var(--hair);display:flex;flex-direction:column;gap:24px;
  background:linear-gradient(135deg,rgba(184,106,220,.12),rgba(255,255,255,.03))}
.apx-hero.on{border-color:rgba(184,106,220,.5)}
.apx-hero-top{display:flex;align-items:center;gap:16px}
.apx-ico{width:48px;height:48px;border-radius:16px;display:grid;place-items:center;background:var(--grad);color:#14021c;flex-shrink:0}
.apx-hero-tx{flex:1;min-width:0}
.apx-hero-tx h2{margin:0;font-size:24px;font-weight:800;letter-spacing:-.02em;display:flex;align-items:center;gap:12px}
.apx-hero-tx p{margin:4px 0 0;font-size:14px;color:var(--fg-2);line-height:1.5}
.apx-pill{font-size:12px;font-weight:700;letter-spacing:.04em;padding:4px 12px;border-radius:99px;background:rgba(255,255,255,.08);color:var(--fg-3)}
.apx-pill.on{background:rgba(74,222,128,.14);color:var(--live)}
.apx-pill.work{background:var(--grad-soft);color:#fff}
.apx-flow{display:grid;grid-template-columns:1fr auto 1fr auto 1fr;align-items:center;gap:12px}
.apx-step{display:flex;flex-direction:column;gap:4px;padding:16px;border-radius:16px;background:rgba(0,0,0,.22);border:1px solid var(--hair);text-align:center}
.apx-step b{font-size:30px;font-weight:800;letter-spacing:-.02em;font-variant-numeric:tabular-nums;line-height:1}
.apx-step span{font-size:12px;font-weight:600;color:var(--fg-3)}
.apx-step.work b{color:var(--acc)}
.apx-step.done b{color:var(--live)}
.apx-arrow{color:var(--fg-3);display:grid;place-items:center}
.apx-arrow svg{transform:rotate(-90deg)}
.apx-fail{font-size:14px;color:var(--danger);background:var(--danger-soft);border-radius:12px;padding:12px 16px}
.apx-fail{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.apx-fail > span{flex:1;min-width:200px}
/* ── The Marketplace: Campaigns and Promote, one tab ── */
.mk-tabs{align-self:flex-start;display:inline-flex;gap:4px;padding:4px;border-radius:14px;
  background:rgba(255,255,255,.04);border:1px solid var(--hair)}
.mk-tabs button{all:unset;cursor:pointer;display:inline-flex;align-items:center;gap:8px;padding:8px 16px;
  border-radius:10px;font-size:14px;font-weight:700;color:var(--fg-2);transition:background var(--dur-fast),color var(--dur-fast)}
.mk-tabs button:hover{color:var(--fg)}
.mk-tabs button.on{background:var(--grad);color:#fff}
.mk-tabs button:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
@media(max-width:520px){ .mk-tabs{align-self:stretch} .mk-tabs button{flex:1;justify-content:center;padding:8px 12px} .mk-long{display:none} }
.cmp{max-width:1180px;margin:0 auto;padding:8px 0 48px;display:flex;flex-direction:column;gap:24px}
.cmp-top{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;flex-wrap:wrap}
.cmp-top h2{margin:0;font-size:24px;font-weight:800;letter-spacing:-.02em}
.cmp-muted{margin:4px 0 0;font-size:14px;color:var(--fg-3);line-height:1.5}
.cmp-n{margin-left:4px;font-size:12px;opacity:.7}
.cmp-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:16px}
.cmp-card{all:unset;box-sizing:border-box;cursor:pointer;display:flex;flex-direction:column;border-radius:16px;overflow:hidden;
  border:1px solid var(--hair);background:rgba(255,255,255,.03);transition:border-color var(--dur-fast),transform var(--dur-fast)}
.cmp-card:hover{border-color:rgba(184,106,220,.5);transform:translateY(-2px)}
.cmp-card:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.cmp-img{position:relative;aspect-ratio:16/9;background:var(--grad-soft);display:grid;place-items:center;color:var(--acc)}
.cmp-img img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.cmp-img .cmp-status{position:absolute;top:12px;left:12px}
.cmp-img .cmp-status.draft{left:auto;right:12px}
/* HIGHLIGHTZ'S OWN CAMPAIGNS POP (owner, 2026-12-08: "Make the highlightz
   campaign shiny and pop more"), above Reach's: the Highlight purple, a
   gradient edge and a glow that hold still, and the shimmer and twinkle on
   the badge only, as on the VOD scan's Highlight rows (animate the badge,
   never the whole card). */
.cmp-card.hz{border-color:rgba(196,137,228,.7);
  background:linear-gradient(160deg,rgba(184,106,220,.2),rgba(124,107,255,.06) 45%,rgba(255,255,255,.03));
  box-shadow:0 0 0 1px rgba(196,137,228,.35),0 16px 40px -16px rgba(184,106,220,.85),inset 0 1px 0 rgba(255,255,255,.08)}
.cmp-card.hz:hover{border-color:rgba(241,212,255,.9);box-shadow:0 0 0 1px rgba(241,212,255,.5),0 20px 48px -14px rgba(184,106,220,.95)}
.cmp-card.hz .cmp-pool{background:linear-gradient(110deg,#f1d4ff,var(--sug) 60%);-webkit-background-clip:text;background-clip:text;color:transparent}
.cmp-hz-badge{position:absolute;left:12px;bottom:12px;display:inline-flex;align-items:center;gap:4px;padding:4px 12px;
  border-radius:var(--r-pill);font-size:12px;font-weight:800;letter-spacing:.02em;color:#221129;
  background:linear-gradient(110deg,var(--sug-deep) 0%,var(--sug) 35%,#fbe9ff 50%,var(--sug) 65%,var(--sug-deep) 100%);
  background-size:250% 100%;animation:hlShimmer 2.6s linear infinite;box-shadow:0 0 14px -2px rgba(196,137,228,.9)}
.cmp-hz-badge::before,.cmp-hz-badge::after{content:'';position:absolute;width:4px;height:4px;border-radius:50%;
  background:#fff;box-shadow:0 0 6px 2px rgba(255,255,255,.9);animation:hlTwinkle 1.8s ease-in-out infinite}
.cmp-hz-badge::before{top:-4px;right:8px}
.cmp-hz-badge::after{bottom:-4px;left:12px;animation-delay:.9s}
@media(prefers-reduced-motion:reduce){
  .cmp-hz-badge{animation:none;background-position:50% 0}
  .cmp-hz-badge::before,.cmp-hz-badge::after{animation:none;opacity:.8}
}
.cmp-status{font-size:12px;font-weight:700;letter-spacing:.04em;padding:4px 12px;border-radius:99px;background:rgba(0,0,0,.55);color:var(--fg-2)}
.cmp-status.live{background:rgba(46,224,138,.18);color:var(--live)}
.cmp-status.upcoming{background:var(--grad-soft);color:#fff}
.cmp-status.counting{background:var(--pending-soft);color:var(--pending)}
.cmp-status.draft{background:rgba(255,190,90,.16);color:var(--fg)}
.cmp-body{display:flex;flex-direction:column;gap:8px;padding:16px}
.cmp-title{font-size:16px;font-weight:800;letter-spacing:-.01em}
.cmp-sum{font-size:14px;color:var(--fg-2);line-height:1.5;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.cmp-meta{display:flex;align-items:center;gap:8px;flex-wrap:wrap;font-size:12px;color:var(--fg-3);font-weight:600}
.cmp-pool{font-size:16px;font-weight:800;color:var(--live)}
.cmp-dot{width:4px;height:4px;border-radius:50%;background:var(--fg-3)}
.cmp-streamers{display:flex;gap:8px;flex-wrap:wrap}
.cmp-chip{display:inline-flex;align-items:center;gap:4px;font-size:12px;font-weight:700;padding:4px 12px;border-radius:99px;
  background:rgba(255,255,255,.06);border:1px solid var(--hair);color:var(--fg);text-decoration:none}
.cmp-chip small{font-size:12px;color:var(--fg-3);font-weight:600}
/* Reach's campaigns, under ours: text cards that open Reach in a new tab. */
.rch{display:flex;flex-direction:column;gap:16px;padding-top:24px;border-top:1px solid var(--hair)}
.rch h3{margin:0;font-size:20px;font-weight:800;letter-spacing:-.02em}
.rch .cmp-muted a{color:var(--acc)}
.rch-when{font-size:12px;color:var(--fg-3);font-weight:600}
.rch-note{margin:-8px 0 0;font-size:12px;color:var(--fg-3)}
.clp-about{margin:0;font-size:12px;line-height:1.5;color:var(--fg-3);display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.clp-game{color:var(--acc);border-color:var(--acc)}
.rch-card{cursor:default;color:var(--fg)}
.rch-card:hover{transform:none}
.rch-title{color:var(--fg);text-decoration:none}
.rch-title:hover{text-decoration:underline}
.rch-acts{margin-top:auto;padding-top:4px;display:flex;align-items:center;flex-wrap:wrap;gap:8px 12px}
.rch-plat{font-size:12px;font-weight:600;opacity:.75}
.rch-watching{all:unset;cursor:pointer;display:inline-flex;align-items:center;gap:4px;font-size:12px;font-weight:700;color:var(--live)}
.rch-watching:hover{text-decoration:underline}
.rch-watching:focus-visible{outline:2px solid var(--acc);outline-offset:2px;border-radius:4px}
.rch-on{font-size:12px;font-weight:700;color:var(--fg-3);letter-spacing:.04em}
.rch-day{color:var(--fg-2);letter-spacing:0}
.rch-img{text-decoration:none}
.rch-img .cmp-status.live{background:rgba(10,8,14,.78)}
.rch-go{display:inline-flex;align-items:center;gap:4px;font-size:12px;font-weight:700;color:var(--acc);text-decoration:none}
.cmp-chip.tag{color:var(--acc)}
.cmp-streamers.big .cmp-chip{font-size:14px;padding:8px 16px}
a.cmp-chip:hover{border-color:var(--hair-2)}
.cmp-page{max-width:1180px;margin:0 auto;padding:8px 0 48px;display:flex;flex-direction:column;gap:24px}
.cmp-back{align-self:flex-start;display:inline-flex;gap:8px;align-items:center}
.cmp-hero{border-radius:24px;overflow:hidden;aspect-ratio:21/9;background:var(--grad-soft);border:1px solid var(--hair)}
.cmp-hero img{width:100%;height:100%;object-fit:cover;display:block}
.cmp-hero-ph{width:100%;height:100%;display:grid;place-items:center;color:var(--acc)}
.cmp-cols{display:grid;grid-template-columns:minmax(0,1fr) 360px;gap:24px;align-items:start}
.cmp-main{display:flex;flex-direction:column;gap:16px;min-width:0}
.cmp-main h2{margin:0;font-size:30px;font-weight:800;letter-spacing:-.02em;line-height:1.15}
.cmp-head{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.cmp-when{font-size:14px;color:var(--fg-2);font-weight:600}
.cmp-lede{margin:0;font-size:16px;color:var(--fg-2);line-height:1.6}
.cmp-dates{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.cmp-dates div{display:flex;flex-direction:column;gap:4px;padding:16px;border-radius:16px;border:1px solid var(--hair);background:rgba(255,255,255,.03)}
.cmp-dates span,.cmp-k{font-size:12px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--fg-3)}
.cmp-dates b{font-size:16px}
.cmp-dates .wide{grid-column:1/-1}
.cmp-dates small{font-size:12px;color:var(--fg-3)}
.cmp-join{display:flex;align-items:center;gap:16px;padding:24px;border-radius:24px;border:1px solid rgba(196,137,228,.4);background:var(--grad-soft)}
.cmp-join-tx{display:flex;flex-direction:column;gap:4px;flex:1;min-width:0}
.cmp-join-tx b{font-size:16px}
.cmp-join-tx span{font-size:14px;color:var(--fg-2);line-height:1.5}
.cmp-join-tx .cmp-join-n{color:var(--fg);font-weight:700}
.cmp-join-tx small{font-size:12px;color:var(--fg-3)}
.cmp-join-tx small.bad{color:var(--danger)}
.cmp-join .rd-btn{flex-shrink:0;display:inline-flex;gap:8px;align-items:center;justify-content:center}
.cmp-status.joined{background:transparent;border:1px solid var(--hair-2);color:var(--fg-2)}
.cmp-mine{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:8px}
.cmp-mine li{display:flex;align-items:center;gap:12px;flex-wrap:wrap;padding:12px;border-radius:12px;border:1px solid var(--hair);background:rgba(255,255,255,.03)}
.cmp-mine-l{display:flex;flex-direction:column;gap:4px;min-width:0;flex:1 1 180px}
.cmp-mine-l a{display:block;color:var(--fg);font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cmp-mine-l small{font-size:12px;color:var(--fg-3)}
.cmp-mine-s{font-size:14px;font-weight:700;color:var(--live);white-space:nowrap}
.cmp-mine-s.wait{color:var(--fg-2);font-weight:600}
.cmp-mine-s.off{color:var(--fg-3);font-weight:600;white-space:normal}
.cmp-add{display:flex;flex-direction:column;gap:8px}
.cmp-add-row{display:flex;gap:8px;flex-wrap:wrap}
.cmp-add-row .ed-in{flex:1 1 240px;min-width:0}
.cmp-add small{font-size:12px;color:var(--fg-3);line-height:1.5}
.cmp-add small.bad{color:var(--danger)}
.cmp-count{display:flex;align-items:center;gap:16px;padding:24px;border-radius:24px;border:1px solid var(--hair);background:rgba(255,255,255,.03)}
.cmp-count-n{font-size:44px;font-weight:800;letter-spacing:-.03em;line-height:1;color:var(--acc);font-variant-numeric:tabular-nums;
  animation:cmp-bump var(--dur-slow) var(--ease)}
.cmp-count-tx{display:flex;flex-direction:column;gap:4px;min-width:0}
.cmp-count-tx span:last-child{font-size:14px;color:var(--fg-2);line-height:1.5}
@keyframes cmp-bump{from{transform:scale(1.25);color:var(--fg)}to{transform:scale(1)}}
@media(prefers-reduced-motion:reduce){.cmp-count-n{animation:none}}
.cmp-joined{color:var(--acc);font-weight:700}
@media (max-width:560px){.cmp-join{flex-direction:column;align-items:stretch}}
.cmp-sec{display:flex;flex-direction:column;gap:12px;padding-top:16px;border-top:1px solid var(--hair)}
.cmp-sec h3{margin:0;font-size:16px;font-weight:800;display:block}
.cmp-rules,.cmp-pre{white-space:pre-wrap;overflow-wrap:anywhere}
.cmp-rules{font-size:14px;line-height:1.7;color:var(--fg-2);padding:24px;border-radius:16px;border:1px solid var(--hair);background:rgba(0,0,0,.2)}
.cmp-rule-key{margin:0;font-size:14px;line-height:1.6;color:var(--fg-2);padding:16px 24px;border-radius:16px;border:1px solid rgba(196,137,228,.4);background:var(--grad-soft)}
.cmp-rule-key b{color:var(--fg)}
.cmp-side{display:flex;flex-direction:column;gap:16px;position:sticky;top:0}
.cmp-box{display:flex;flex-direction:column;gap:12px;padding:24px;border-radius:24px;border:1px solid var(--hair);background:rgba(255,255,255,.03)}
.cmp-box p{margin:0;font-size:14px;line-height:1.5}
.cmp-box .rd-btn{justify-content:center;display:inline-flex;gap:8px;align-items:center}
.cmp-big{font-size:44px;font-weight:800;letter-spacing:-.03em;line-height:1;color:var(--live)}
.cmp-split{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:8px}
.cmp-split li{display:flex;justify-content:space-between;font-size:14px;padding:8px 12px;border-radius:12px;background:rgba(255,255,255,.04)}
.cmp-split li span{color:var(--fg-2)}
.cmp-banner{display:flex;align-items:center;gap:12px;margin:0 0 16px;padding:12px 16px;border-radius:12px;font-size:14px;
  background:var(--grad-soft);border:1px solid rgba(196,137,228,.4);color:var(--fg)}
.cmp-banner > span{flex:1;min-width:0}
.pn-camp{display:flex;flex-direction:column;gap:8px;padding:12px 16px;border-radius:12px;border:1px solid rgba(196,137,228,.35);background:var(--grad-soft)}
.pn-camp .rd-select{width:100%}
.pn-req{display:flex;gap:8px;flex-wrap:wrap}
.pn-req span{font-size:12px;font-weight:700;padding:4px 8px;border-radius:99px;background:rgba(46,224,138,.14);color:var(--live)}
.pn-req span.miss{background:var(--danger-soft);color:var(--danger)}
/* The leaderboard, the winners and a winner's own prize. */
.cmp-board-sub{margin:0;font-size:14px;color:var(--fg-2);line-height:1.5}
.cmp-rows{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:4px}
.cmp-row{display:grid;grid-template-columns:32px minmax(0,1fr) auto;gap:12px;align-items:center;padding:8px 12px;
  border-radius:12px;background:rgba(255,255,255,.03);border:1px solid transparent;font-size:14px}
.cmp-row.you{background:var(--grad-soft);border-color:rgba(196,137,228,.4)}
.cmp-rank{font-weight:800;color:var(--fg-3);text-align:center;font-variant-numeric:tabular-nums}
.cmp-row.top .cmp-rank{color:var(--live)}
.cmp-who{display:flex;flex-direction:column;min-width:0}
.cmp-who b{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.cmp-who small{font-size:12px;color:var(--fg-3)}
.cmp-you{font-style:normal;font-size:12px;font-weight:700;color:var(--acc);margin-left:8px}
.cmp-score{font-weight:800;text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.cmp-score small{display:block;font-size:12px;font-weight:600;color:var(--fg-3)}
.cmp-gap{text-align:center;font-size:12px;color:var(--fg-3);letter-spacing:.2em}
.cmp-paid{font-size:12px;font-weight:700;padding:4px 8px;border-radius:99px;background:var(--live-soft);color:var(--live);margin-left:8px}
.cmp-box.cmp-prize{border-color:rgba(46,224,138,.45);background:linear-gradient(180deg,rgba(46,224,138,.1),rgba(255,255,255,.03))}
.cmp-pay{display:flex;flex-direction:column;gap:8px}
.cmp-pay small{font-size:12px;color:var(--fg-3);line-height:1.5}
.cmp-pay small.bad{color:var(--danger)}
.cmp-won{color:var(--live);font-weight:800}
/* One column on a phone: the side boxes follow the page, except a winner's
   prize, which goes first (it asks them where to send the money). */
@media (max-width:900px){.cmp-cols{grid-template-columns:1fr}.cmp-side{display:contents}.cmp-prize{order:-1}.cmp-main h2{font-size:24px}.cmp-hero{aspect-ratio:16/9}}
/* ── Promote: streamers ask for (and pay for) campaigns ── */
.pm{max-width:1180px;margin:0 auto;padding:8px 0 48px;display:flex;flex-direction:column;gap:24px}
.pm-fee{display:flex;align-items:center;gap:12px;flex-wrap:wrap;padding:12px 16px;border-radius:12px;font-size:14px;line-height:1.5;
  color:var(--fg-2);background:rgba(255,255,255,.03);border:1px solid var(--hair)}
.pm-fee > span{flex:1;min-width:220px}
.pm-fee b{color:var(--fg)}
.pm-fee a{color:var(--acc);text-decoration:none;font-weight:700;white-space:nowrap}
.pm-list{display:flex;flex-direction:column;gap:16px}
.pm-card{border-radius:20px;border:1px solid var(--hair);background:rgba(255,255,255,.03);padding:24px;display:flex;flex-direction:column;gap:16px}
.pm-card.approved{border-color:rgba(46,224,138,.4)}
.pm-card.changes_requested{border-color:rgba(255,194,92,.45)}
.pm-card.declined,.pm-card.cancelled{opacity:.72}
.pm-card-top{display:flex;gap:16px;align-items:flex-start}
.pm-pic{width:64px;height:64px;border-radius:14px;overflow:hidden;flex-shrink:0;display:grid;place-items:center;background:var(--grad-soft);color:var(--acc)}
.pm-pic img{width:100%;height:100%;object-fit:cover;display:block}
.pm-card-tx{flex:1;min-width:0;display:flex;flex-direction:column;gap:4px}
.pm-card-h{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.pm-card-h b{font-size:17px;font-weight:800;letter-spacing:-.01em;overflow-wrap:anywhere}
.pm-card-sub{font-size:13px;color:var(--fg-3);line-height:1.5}
.pm-card-money{text-align:right;display:flex;flex-direction:column;gap:4px;flex-shrink:0}
.pm-card-money b{font-size:20px;font-weight:800;color:var(--live);font-variant-numeric:tabular-nums}
.pm-card-money span{font-size:12px;color:var(--fg-3)}
.pm-pill{font-size:12px;font-weight:700;letter-spacing:.02em;padding:4px 12px;border-radius:99px;background:rgba(255,255,255,.08);color:var(--fg-2);white-space:nowrap}
.pm-pill.work{background:var(--grad-soft);color:#fff}
.pm-pill.warn{background:var(--pending-soft);color:var(--pending)}
.pm-pill.ok{background:var(--live-soft);color:var(--live)}
.pm-pill.off{background:rgba(255,255,255,.06);color:var(--fg-3)}
.pm-msg{margin:0;font-size:14px;color:var(--fg-2);line-height:1.55}
.pm-msg b{color:var(--fg)}
.pm-note{display:flex;flex-direction:column;gap:4px;padding:12px 16px;border-radius:12px;font-size:14px;line-height:1.5;
  background:rgba(255,255,255,.04);border-left:3px solid var(--acc)}
.pm-note.warn{border-left-color:var(--pending);background:var(--pending-soft)}
.pm-note.off{border-left-color:var(--fg-3)}
.pm-note.ok{border-left-color:var(--live)}
.pm-note b{font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:var(--fg-3)}
.pm-note span{white-space:pre-wrap;overflow-wrap:anywhere;color:var(--fg)}
.pm-card-act{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.pm-track{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px}
.pm-track div{display:flex;flex-direction:column;gap:8px;font-size:12px;font-weight:700;color:var(--fg-3)}
.pm-track i{height:4px;border-radius:4px;background:rgba(255,255,255,.08)}
.pm-track .done i{background:var(--live)}
.pm-track .now i{background:var(--grad)}
.pm-track .now.warn i{background:var(--pending)}
.pm-track .done,.pm-track .now{color:var(--fg)}
.pm-det{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px;padding-top:16px;border-top:1px solid var(--hair)}
.pm-det > div{display:flex;flex-direction:column;gap:4px;min-width:0}
.pm-det > div > span{font-size:12px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--fg-3)}
.pm-det p{margin:0;font-size:14px;color:var(--fg-2);line-height:1.55;white-space:pre-wrap;overflow-wrap:anywhere}
.pm-det .wide{grid-column:1/-1}
/* A published request's results: entries, views, the best clips, winners. */
.pm-res{display:flex;flex-direction:column;gap:12px;padding:16px;border-radius:16px;border:1px solid var(--hair);background:rgba(0,0,0,.2)}
.pm-res-stats{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
.pm-res-stats div{display:flex;flex-direction:column;gap:4px;min-width:0}
.pm-res-stats b{font-size:24px;font-weight:800;font-variant-numeric:tabular-nums}
.pm-res-stats span,.pm-res-k{font-size:12px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--fg-3)}
.pm-res ol{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:4px}
.pm-res li{display:flex;gap:8px;align-items:baseline;font-size:14px;padding:8px 12px;border-radius:12px;background:rgba(255,255,255,.04);min-width:0}
.pm-res li a{color:var(--fg);font-weight:700;text-decoration:none;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pm-res li a:hover{color:var(--acc)}
.pm-res li small{font-size:12px;color:var(--fg-3);white-space:nowrap}
.pm-res li > b{margin-left:auto;font-variant-numeric:tabular-nums;white-space:nowrap}
.pm-empty{display:flex;flex-direction:column;gap:24px}
.pm-steps{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}
.pm-steps > div{padding:16px;border-radius:16px;border:1px solid var(--hair);background:rgba(0,0,0,.2);display:flex;flex-direction:column;gap:4px}
.pm-steps b{font-size:14px}
.pm-steps span{font-size:13px;color:var(--fg-3);line-height:1.5}
.pm-steps i{font-style:normal;font-size:12px;font-weight:800;color:var(--acc)}
/* The request form: numbered sections, and the bill beside them. */
.pm-form{display:grid;grid-template-columns:minmax(0,1fr) 340px;gap:24px;align-items:start}
.pm-secs{display:flex;flex-direction:column;gap:16px;min-width:0}
.pm-sec{padding:24px;border-radius:20px;border:1px solid var(--hair);background:rgba(255,255,255,.03);display:flex;flex-direction:column;gap:16px;min-width:0}
.pm-sec-h{display:flex;gap:12px;align-items:flex-start}
.pm-sec-h h3{margin:0;font-size:16px;font-weight:800;line-height:32px}
.pm-sec-h p{margin:0;font-size:13px;color:var(--fg-3);line-height:1.5}
.pm-f{display:flex;flex-direction:column;gap:8px;min-width:0}
.pm-f > label,.pm-lab{font-size:12px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--fg-3)}
.pm-f small{font-size:12px;color:var(--fg-3);line-height:1.5}
.pm-f small.bad{color:var(--danger)}
.pm-f small.good{color:var(--live)}
.pm-f textarea.ed-in{resize:vertical;line-height:1.5}
.pm-two{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.pm-chan{display:grid;grid-template-columns:120px minmax(0,1fr) 40px;gap:8px;align-items:center}
.pm-x{all:unset;box-sizing:border-box;cursor:pointer;width:40px;height:40px;border-radius:12px;display:grid;place-items:center;color:var(--fg-3);border:1px solid var(--hair)}
.pm-x:hover{color:var(--fg);border-color:var(--hair-2)}
.pm-x:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.pm-places{display:flex;flex-direction:column;gap:8px}
.pm-place{display:grid;grid-template-columns:64px minmax(0,1fr) 40px;gap:8px;align-items:center}
.pm-place > span{font-size:13px;font-weight:700;color:var(--fg-2)}
.pm-money{position:relative;display:block}
.pm-money > i{position:absolute;left:12px;top:50%;transform:translateY(-50%);font-style:normal;font-size:14px;color:var(--fg-3);pointer-events:none}
.pm-money > input.ed-in{padding-left:24px;font-variant-numeric:tabular-nums}
.pm-money.big > i{font-size:22px;left:14px}
.pm-money.big > input.ed-in{font-size:24px;font-weight:800;padding:12px 16px 12px 32px}
.pm-chips{display:flex;gap:8px;flex-wrap:wrap}
.pm-chipbtn{all:unset;box-sizing:border-box;cursor:pointer;font-size:12px;font-weight:700;padding:8px 12px;border-radius:99px;border:1px solid var(--hair);color:var(--fg-2)}
.pm-chipbtn:hover{border-color:var(--hair-2);color:var(--fg)}
.pm-chipbtn.on{background:var(--grad-soft);border-color:rgba(196,137,228,.4);color:#fff}
.pm-chipbtn:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.pm-checks{display:flex;gap:8px;flex-wrap:wrap}
.pm-check{display:inline-flex;align-items:center;gap:8px;font-size:14px;color:var(--fg);padding:8px 12px;border-radius:12px;border:1px solid var(--hair);cursor:pointer}
.pm-check.on{border-color:rgba(196,137,228,.45);background:var(--grad-soft)}
.pm-check input{accent-color:var(--acc);margin:0}
.pm-agree{display:flex;gap:12px;align-items:flex-start;font-size:14px;line-height:1.55;color:var(--fg-2);cursor:pointer}
.pm-agree input{margin-top:4px;accent-color:var(--acc);flex-shrink:0}
.pm-agree a{color:var(--acc)}
.pm-bill{position:sticky;top:0;display:flex;flex-direction:column;gap:12px;padding:24px;border-radius:20px;border:1px solid rgba(196,137,228,.35);
  background:linear-gradient(135deg,rgba(184,106,220,.12),rgba(255,255,255,.03))}
.pm-bill-row{display:flex;justify-content:space-between;gap:12px;font-size:14px;color:var(--fg-2)}
.pm-bill-row b{color:var(--fg);font-variant-numeric:tabular-nums;white-space:nowrap}
.pm-bill-total{display:flex;justify-content:space-between;align-items:baseline;gap:12px;padding-top:12px;border-top:1px solid var(--hair);font-weight:800}
.pm-bill-total b{font-size:28px;letter-spacing:-.02em;font-variant-numeric:tabular-nums}
.pm-bill .rd-btn{width:100%}
.pm-err{font-size:14px;color:var(--danger);background:var(--danger-soft);border-radius:12px;padding:12px 16px;line-height:1.5}
.pm-lock{font-size:14px;color:var(--fg);background:var(--pending-soft);border-radius:12px;padding:12px 16px;line-height:1.5}
.pm-picrow{display:flex;gap:16px;align-items:center;flex-wrap:wrap}
.pm-picbox{width:176px;aspect-ratio:16/9;border-radius:12px;overflow:hidden;background:var(--grad-soft);display:grid;place-items:center;color:var(--acc);flex-shrink:0}
.pm-picbox img{width:100%;height:100%;object-fit:cover;display:block}
.pm-filebtn{position:relative;overflow:hidden;cursor:pointer}
.pm-filebtn input{position:absolute;inset:0;opacity:0;cursor:pointer}
@media (max-width:980px){.pm-form{grid-template-columns:1fr}.pm-bill{position:static}}
@media (max-width:700px){.pm-two{grid-template-columns:1fr}.pm-steps{grid-template-columns:1fr 1fr}.pm-card-top{flex-wrap:wrap}
  .pm-card-money{text-align:left;width:100%;flex-direction:row;align-items:baseline;gap:8px}.pm-chan{grid-template-columns:92px minmax(0,1fr) 40px}
  .pm-sec{padding:16px}.pm-track{gap:4px}}
@media (max-width:420px){.pm-steps{grid-template-columns:1fr}}
.apx-actions{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.apx-cols{display:grid;grid-template-columns:minmax(0,3fr) minmax(0,2fr);gap:24px;align-items:start}
.apx-card{padding:24px;border-radius:24px;border:1px solid var(--hair);background:rgba(255,255,255,.03)}
.apx-card h3{margin:0 0 16px;font-size:16px;font-weight:800;letter-spacing:-.01em;display:block}
.apx-card-h{display:flex;align-items:flex-start;justify-content:space-between;gap:16px}
.apx-card-h h3{margin-bottom:16px}
.apx-sec{display:flex;gap:16px;padding:24px 0;border-top:1px solid var(--hair)}
.apx-sec:first-of-type{border-top:0;padding-top:0}
.apx-sec:last-child{padding-bottom:0}
.apx-n{width:32px;height:32px;border-radius:50%;display:grid;place-items:center;flex-shrink:0;font-size:14px;font-weight:800;
  background:var(--grad-soft);border:1px solid rgba(196,137,228,.4)}
.apx-sb{flex:1;min-width:0;display:flex;flex-direction:column;gap:12px}
.apx-sb h4{margin:0;font-size:14px;font-weight:700;line-height:32px}
.apx-opts{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:8px}
.apx-opt{all:unset;box-sizing:border-box;cursor:pointer;display:flex;flex-direction:column;gap:4px;padding:12px 16px;border-radius:12px;
  border:1px solid var(--hair);background:rgba(255,255,255,.03)}
.apx-opt:hover{border-color:var(--hair-2)}
.apx-opt.on{border-color:rgba(184,106,220,.55);background:var(--grad-soft)}
.apx-opt b{font-size:14px}
.apx-opt span{font-size:12px;color:var(--fg-3);line-height:1.4}
.apx-tags{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.apx-prev-l{font-size:12px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--fg-3)}
.apx-prev{font-size:14px;line-height:1.5;padding:12px 16px;border-radius:12px;background:rgba(0,0,0,.25);border:1px dashed var(--hair-2);color:var(--fg-2);word-break:break-word}
.apt-row em.note{color:var(--fg-3)}
.apx-empty{display:flex;flex-direction:column;align-items:center;gap:8px;text-align:center;padding:32px 16px;color:var(--fg-3);font-size:14px;line-height:1.5}
.apx-empty b{color:var(--fg);font-size:16px}
.apt-stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:12px;margin-top:16px}
.apt-stats div{display:flex;flex-direction:column;gap:4px;padding:12px;border-radius:12px;background:rgba(255,255,255,.04);border:1px solid var(--hair)}
.apt-stats b{font-size:24px;font-weight:800;letter-spacing:-.02em;font-variant-numeric:tabular-nums}
.apt-stats span{font-size:12px;color:var(--fg-3)}
.apt-stats .bad b{color:var(--danger)}
.apt-bar{height:8px;border-radius:99px;background:rgba(255,255,255,.08);margin-top:12px;overflow:hidden}
.apt-bar i{display:block;height:100%;width:100%;background:var(--grad);border-radius:99px;transform-origin:left;transition:transform var(--dur-fast)}
.apt-list{display:flex;flex-direction:column;margin-top:12px}
.apt-row{display:flex;align-items:center;gap:12px;flex-wrap:wrap;padding:12px 0;border-top:1px solid var(--hair)}
.apt-row:first-child{border-top:0}
.apt-row b{flex:1;min-width:160px;font-size:14px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.apt-row em{flex-basis:100%;font-style:normal;font-size:12px;color:var(--danger)}
.apt-pill{font-size:12px;font-weight:700;padding:4px 12px;border-radius:99px;background:rgba(255,255,255,.08);color:var(--fg-2);flex-shrink:0}
.apt-pill.rendering{background:var(--grad-soft);color:var(--fg)}
.apt-pill.scheduled{background:rgba(74,222,128,.14);color:var(--live)}
.apt-pill.failed{background:var(--danger-soft);color:var(--danger)}
.apt-pill.skipped{background:rgba(255,255,255,.06);color:var(--fg-3)}
.apt-act{display:flex;align-items:center;gap:8px;flex-shrink:0;margin-left:auto}
.apt-x{all:unset;box-sizing:border-box;cursor:pointer;width:32px;height:32px;border-radius:8px;display:grid;place-items:center;color:var(--fg-3);flex-shrink:0}
.apt-x:hover{background:var(--danger-soft);color:var(--danger)}
.apt-x:disabled{opacity:.4;cursor:default}
.apx-confirm{display:flex;align-items:center;gap:8px;flex-wrap:wrap;padding:12px 16px;border-radius:12px;background:var(--danger-soft);font-size:14px}
.apt-tpls{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin-top:16px}
.apt-tpl{all:unset;box-sizing:border-box;cursor:pointer;display:flex;flex-direction:column;gap:8px;padding:16px;border-radius:16px;
  border:1px solid var(--hair);background:rgba(255,255,255,.03)}
.apt-tpl:hover{border-color:var(--hair-2)}
.apt-tpl.on{border-color:rgba(184,106,220,.55);background:var(--grad-soft)}
.apt-tpl b{font-size:14px;display:flex;align-items:center;gap:8px}
.apt-tpl b small{font-size:12px;font-weight:700;color:var(--acc);letter-spacing:.04em;text-transform:uppercase}
.apt-tpl > span:last-child{font-size:12px;color:var(--fg-3);line-height:1.5}
.apt-prev{position:relative;width:48px;height:84px;border-radius:8px;overflow:hidden;background:linear-gradient(160deg,#3a2a52,#15101f);border:1px solid var(--hair)}
.apt-prev i{position:absolute;left:0;right:0;top:50%;height:27px;transform:translateY(-50%);background:linear-gradient(120deg,#e9a3ff,#7c6bff)}
.apt-prev.fill i{top:0;bottom:0;height:auto;transform:none}
.rd-agebadge{position:absolute;right:10px;bottom:10px;z-index:2;display:inline-flex;align-items:center;gap:4px;
  font-size:12px;font-weight:700;letter-spacing:.02em;padding:4px 8px;border-radius:7px;
  color:#0a0a0a;background:rgba(250,204,21,.92)}
.rd-dur{position:absolute;left:10px;bottom:10px;z-index:2;font-size:12px;font-weight:600;color:#fff;
  background:rgba(10,8,14,.6);padding:4px 8px;border-radius:7px;font-variant-numeric:tabular-nums}
.rd-clip-body{padding:12px;flex:1;display:flex;flex-direction:column}
.rd-clip-head{display:flex;align-items:center;justify-content:space-between;gap:8px}
.rd-clip-ch{font-size:14px;font-weight:700;letter-spacing:-.01em;display:flex;align-items:center;gap:8px}
.rd-clip-ch .av{width:22px;height:22px;border-radius:7px;background:var(--grad);display:grid;place-items:center;font-size:12px;font-weight:800;color:#1a0322}
.rd-status{font-size:12px;font-weight:600;padding:4px 8px;border-radius:var(--r-pill);display:inline-flex;align-items:center;gap:4px;text-transform:capitalize}
.rd-status.pending{background:var(--pending-soft);color:var(--pending)}
.rd-status.approved{background:var(--live-soft);color:var(--live)}
.rd-status.rejected{background:var(--danger-soft);color:var(--danger)}
.rd-clip-title{font-size:12px;color:var(--fg);margin-top:8px;font-weight:500;line-height:1.4;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.rd-clip-meta{display:flex;gap:8px;margin-top:8px;flex-wrap:wrap;overflow:hidden;max-height:48px}
.rd-tag{font-size:12px;color:var(--fg-2);background:rgba(255,255,255,.05);padding:4px 8px;border-radius:var(--r-pill)}
/* "Preparing" wears the button's shape so the row does not reflow when it
   becomes the real download, but it is visibly not pressable. */
.rd-dl-wait{opacity:.6}
/* The explanation that stands in for a download button. Quiet — it is an
   answer, not an error, and the clip itself is fine. */
.rd-dl-note{margin-top:8px;padding:12px;border-radius:10px;font-size:12px;
  line-height:1.5;color:var(--fg-2);background:rgba(255,255,255,.03);
  border:1px solid var(--hair)}
.rd-dl-note b{color:var(--fg)}
.rd-clip-actions{display:flex;gap:8px;margin-top:auto;padding-top:12px;flex-wrap:wrap}
/* `flex:1 1 auto`, NOT `flex:1`. The shorthand `flex:1` means `1 1 0%` — a
   flex-basis of ZERO — so every button in the row got an identical share of
   the width no matter what was written on it. An icon-only Download button
   and "Open on Twitch" were allotted the same space, and since .rd-btn is
   white-space:nowrap the longer label simply ran out through the card's
   overflow:hidden and lost its last characters.
   With an `auto` basis each button starts at its content width and shares
   only the LEFTOVER space, and — the part that actually saves it — a row
   that cannot fit now triggers the flex-wrap above, because items finally
   have a real width to be too wide with. At a zero basis nothing is ever too
   wide, so the wrap never fired and clipping was the only outcome. */
.rd-clip-actions .rd-btn{flex:1 1 auto}
.rd-resolved{display:flex;align-items:center;gap:8px;font-size:12px;color:var(--fg-2);padding:4px 0;flex-wrap:wrap}
.rd-grid-empty{grid-column:1/-1;text-align:center;padding:64px 0;color:var(--fg-3)}
.rd-grid-empty .ic{display:flex;justify-content:center;margin-bottom:16px;color:var(--fg-3)}
.rd-grid-empty .big{font-size:17px;font-weight:700;color:var(--fg);margin-bottom:8px;letter-spacing:-.01em}
/* A <button> now, not an <a> — it switches route inside the SPA rather than
   navigating away. font:inherit and the background reset are what stop a
   button inheriting the browser's chrome instead of this style. */
.rd-emptylink{display:inline-block;margin-top:16px;font-size:12px;font-weight:600;color:var(--acc);
  padding:8px 16px;border-radius:9px;border:1px solid var(--hair-2);transition:var(--dur-fast);
  font-family:inherit;background:none;cursor:pointer}
.rd-emptylink:hover{background:rgba(255,255,255,.05);border-color:var(--acc);color:var(--fg)}
.rd-toast{position:fixed;bottom:26px;left:50%;transform:translate(-50%,90px);opacity:0;
  display:inline-flex;align-items:center;gap:8px;padding:12px 16px;border-radius:var(--r-pill);
  background:rgba(18,14,24,.85);border:1px solid rgba(196,137,228,.35);color:var(--fg);font-size:12px;font-weight:500;
  -webkit-backdrop-filter:blur(20px);backdrop-filter:blur(20px);box-shadow:0 16px 40px -12px rgba(0,0,0,.7);z-index:50;transition:transform var(--dur-fast) var(--ease),opacity var(--dur-fast) var(--ease),background var(--dur-fast) var(--ease),border-color var(--dur-fast) var(--ease),color var(--dur-fast) var(--ease)}
.rd-toast.show{transform:translate(-50%,0);opacity:1}
.rd-undo{position:fixed;left:50%;bottom:26px;transform:translateX(-50%);z-index:80;
  display:flex;align-items:center;gap:12px;padding:12px 12px;border-radius:12px;
  background:rgba(18,18,24,.96);border:1px solid var(--hair-2);
  box-shadow:0 10px 34px rgba(0,0,0,.5);font-size:12px;color:var(--fg);
  -webkit-backdrop-filter:blur(18px);backdrop-filter:blur(18px)}
.rd-undo .ico{display:flex;color:var(--fg-3)}
.rd-undo .msg{font-weight:600}
.rd-undo .act{background:rgba(184,106,220,.18);border:1px solid var(--acc);color:var(--acc);
  font-weight:700;font-size:12px;padding:4px 12px;border-radius:8px;cursor:pointer}
.rd-undo .act:hover{background:rgba(184,106,220,.3);color:var(--fg)}
.rd-undo .left{font-size:12px;color:var(--fg-3);font-variant-numeric:tabular-nums;min-width:26px}
.rd-undo .x{background:none;border:none;color:var(--fg-3);cursor:pointer;font-size:14px;line-height:1;padding:0 4px}
.rd-undo .x:hover{color:var(--fg)}
@media(max-width:600px){.rd-undo{left:12px;right:12px;transform:none;justify-content:center}}
.rd-toast .ico{width:24px;height:24px;border-radius:50%;background:var(--grad);display:grid;place-items:center;color:#fff}
::-webkit-scrollbar{width:8px;height:8px}
::-webkit-scrollbar-track{background:transparent}
::-webkit-scrollbar-thumb{background:rgba(255,255,255,.1);border-radius:99px;border:2px solid transparent;background-clip:padding-box}
::-webkit-scrollbar-thumb:hover{background:rgba(255,255,255,.18);background-clip:padding-box}
.rd-nav{display:flex;flex-direction:column;align-items:center;gap:4px;padding:16px 0;
  border-right:1px solid var(--hair);background:rgba(10,10,14,.5);
  -webkit-backdrop-filter:blur(22px);backdrop-filter:blur(22px);z-index:6}
.rd-nav .logo{margin-bottom:16px;display:flex}
/* The mark is a transparent PNG cropped to its own ink, so `height` is now the
   height of the GLYPH — under the old plated JPEG the same 44px was mostly
   empty background with a ~19px mark floating in it. Sizes here and everywhere
   else were re-picked against the visible mark, not carried over. */
.rd-nav .logo img{height:34px;filter:drop-shadow(0 0 12px rgba(196,137,228,.45))}
.rd-navitem{width:88px;height:64px;border-radius:16px;display:flex;flex-direction:column;
  align-items:center;justify-content:center;gap:4px;background:transparent;border:none;
  color:var(--fg-3);font-size:12px;font-weight:600;letter-spacing:.01em;transition:var(--dur-fast);position:relative}
.rd-navitem:hover{color:var(--fg-2);background:rgba(255,255,255,.05)}
/* Closed off on Kick. The button is really `disabled`; this only makes that
   legible — and the not-allowed cursor plus killed hover stops it reading as
   an unresponsive app. */
.rd-navitem.blocked{opacity:.32;cursor:not-allowed;filter:saturate(.4)}
.rd-navitem.blocked:hover{color:var(--fg-3);background:transparent}
.rd-navitem.active{color:#fff}
.rd-navitem.active::before{content:'';position:absolute;inset:0;border-radius:16px;
  background:var(--grad-soft);border:1px solid rgba(196,137,228,.3)}
.rd-navitem.active .ic{color:var(--acc)}
.rd-navitem .ic,.rd-navitem span{position:relative;z-index:1}
.rd-nav .sp{flex:1}
/* Drawer affordances exist only at the mobile breakpoint (see @media below). */
.rd-menubtn,.rd-navscrim{display:none}
.rd-nav .navbadge{position:absolute;top:7px;right:9px;min-width:16px;height:16px;padding:0 4px;
  border-radius:99px;background:var(--grad);color:#fff;font-size:12px;font-weight:800;display:grid;place-items:center;z-index:2}
.rd-header .htitle{font-size:17px;font-weight:700;letter-spacing:-.02em}
.rd-header .hsub{font-size:12px;color:var(--fg-3);margin-top:4px}
.rd-scroll{flex:1;overflow-y:auto;min-height:0;padding:16px 24px}
.rd-section-title{display:flex;align-items:center;gap:12px;margin-bottom:16px}
/* The Clip Review header rows, reused on a screen whose container has no flex
   gap of its own. Same two rows, same order, so the two clip screens read the
   same way. */
.rd-cliphead{display:flex;flex-direction:column;gap:12px;margin-bottom:16px}
.rd-section-title h2{font-size:17px;font-weight:800;letter-spacing:-.025em}
.rd-section-title .cnt{font-size:12px;color:var(--fg-3)}
/* 322px matches the old Clip Review rail: the add-stream box moved here and
   the search input needs the same room, otherwise the placeholder truncates
   next to the preset dropdown. */
.rd-streams-layout{display:grid;grid-template-columns:322px 1fr;gap:16px;flex:1;min-height:0;padding:16px 24px}
/* Search above preset — side by side leaves the input too narrow to read. */
.rd-addrow{flex-direction:column}
.rd-chanlist{display:flex;flex-direction:column;gap:8px;overflow-y:auto;min-height:0;padding-right:4px}
.rd-chanlist .rd-eyebrow{padding:4px 4px 4px}
.rd-chan{text-align:left;padding:12px;border-radius:15px;background:rgba(255,255,255,.025);
  border:1px solid var(--hair);transition:var(--dur-fast);display:flex;align-items:center;gap:12px;width:100%}
.rd-chan:hover{background:rgba(255,255,255,.05)}
.rd-chan.active{background:var(--grad-soft);border-color:rgba(196,137,228,.32)}
.rd-chan .av{width:38px;height:38px;border-radius:12px;background:var(--grad);display:grid;place-items:center;
  font-weight:800;color:#1a0322;font-size:12px;flex-shrink:0}
.rd-chan .nm{font-weight:700;font-size:14px;letter-spacing:-.01em}
.rd-chan .mt{font-size:12px;color:var(--fg-2);margin-top:4px}
.rd-chan .mini{margin-left:auto;font-size:16px;font-weight:800;font-variant-numeric:tabular-nums}
.rd-detail{display:flex;flex-direction:column;gap:16px;overflow-y:auto;min-height:0;padding-right:4px}
.rd-detail-head{display:flex;align-items:center;gap:16px}
.rd-detail-head .av{width:54px;height:54px;border-radius:16px;background:var(--grad);display:grid;place-items:center;
  font-weight:800;color:#1a0322;font-size:17px;box-shadow:var(--glow)}
.rd-detail-head h2{font-size:24px;font-weight:800;letter-spacing:-.025em}
.rd-detail-head .mt{font-size:12px;color:var(--fg-2);margin-top:4px;display:flex;gap:8px;align-items:center}
.rd-detail-head .sp{flex:1}
.rd-card2{border-radius:18px;padding:16px}
.rd-chart-head{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:4px}
.rd-chart-head .lbl{font-size:12px;font-weight:600;color:var(--fg-2)}
.rd-chart-head .big{font-size:30px;font-weight:800;letter-spacing:-.03em;font-variant-numeric:tabular-nums}
.rd-chart{width:100%;height:180px;display:block;overflow:visible}
/* Chart furniture (2026-09-16): axis labels, the bar pill, clip markers, the
   pulsing live head. The pulse is an ambient loop, so it keeps its own
   duration rather than a token. */
.rd-chart-t{font-family:var(--mono);font-size:12px;fill:var(--fg-3);opacity:.8}
.rd-chart-t.hot{fill:#ffb347;opacity:1;font-weight:700}
.rd-chart-t.clip{fill:var(--fg);opacity:.9;font-weight:700;font-size:12px}
.rd-chart-pulse{transform-box:fill-box;transform-origin:center;animation:rd-pulse 1800ms ease-out infinite}
@keyframes rd-pulse{0%{transform:scale(1);opacity:.9}100%{transform:scale(3.2);opacity:0}}
/* flex-shrink:0 is load-bearing: .rd-detail is a flex column with a fixed
   height, and a flex item with overflow:hidden loses its automatic minimum
   height, so an over-full column squeezed this card to a sliver (prod,
   2026-09-16, "You broke it"). overflow:hidden only clips the pulse ring. */
.rd-chart-card{position:relative;overflow:hidden;flex-shrink:0}
.rd-chart-head>div{display:flex;flex-direction:column;gap:4px}
.rd-chart-state{font-size:12px;color:var(--fg-3)}
.rd-chart-state.hot{color:#ffb347;font-weight:700}
@media(prefers-reduced-motion:reduce){.rd-chart-pulse{animation:none}}
.rd-metrics{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}
.rd-metric{border-radius:15px;padding:16px}
.rd-metric .k{font-size:12px;color:var(--fg-2);font-weight:500}
.rd-metric .v{font-size:24px;font-weight:800;letter-spacing:-.03em;margin-top:8px;font-variant-numeric:tabular-nums}
.rd-weight{display:flex;align-items:center;gap:12px;margin-bottom:12px}
.rd-weight:last-child{margin-bottom:0}
.rd-weight .wl{width:130px;font-size:12px;color:var(--fg-2)}
.rd-weight .wt{flex:1;height:8px;border-radius:99px;background:rgba(255,255,255,.07);overflow:hidden}
.rd-weight .wf{height:100%;border-radius:99px;background:var(--grad);transition:transform var(--dur-slow) var(--ease)}
.rd-weight .wv{width:46px;text-align:right;font-size:12px;font-weight:700;font-variant-numeric:tabular-nums}
.rd-settings{max-width:900px;margin:0 auto;display:flex;flex-direction:column;gap:16px;width:100%}
/* VOD Scanner, sized up (2026-09-16): a wider column, 16px copy, and an
   input and button big enough to be the point of the screen. */
.rd-vod{max-width:1100px;gap:24px}
.rd-vod .rd-section-title h2{font-size:24px}
.rd-vod .rd-section-title .cnt{font-size:14px}
.rd-vod .rd-card{padding:32px}
.rd-vod .rd-card h3{font-size:17px}
.rd-vod .rd-card h3 .si{width:36px;height:36px}
.rd-vod .rd-card .desc{font-size:14px;margin-left:48px;margin-bottom:24px}
.rd-vod .rd-input{font-size:16px;padding:16px 16px;border-radius:14px}
.rd-vod .rd-select{font-size:14px;height:48px;padding:0 16px}
.rd-vod .rd-btn.grad{font-size:14px;padding:16px 24px;border-radius:14px}
.rd-vod .rd-btn.sm{font-size:14px;padding:8px 16px}
.rd-vod .rd-eyebrow{font-size:12px}
.rd-vod .rd-grid-empty .big{font-size:24px}
.rd-vod .rd-grid-empty{font-size:16px}
/* Pick a past stream (2026-12-18): a streamer's past broadcasts, one row each,
   thumbnail, title, when and how long, and a Scan button. */
.rd-vod .vod-find{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.rd-vod .vod-find .rd-input{flex:1 1 240px;min-width:0}
.rd-vod .vod-find .vod-who{flex:1 1 240px}
.rd-vod .vod-findcard{position:relative;z-index:5}
.vod-chatnote{display:flex;gap:8px;align-items:flex-start;padding:12px 16px;margin-bottom:12px;border-radius:10px;
  background:rgba(255,190,80,.08);border:1px solid rgba(255,190,80,.25);color:var(--pending);font-size:14px;line-height:1.5}
.vod-chatnote svg{flex-shrink:0;margin-top:4px}
.rd-suggitem.on{background:rgba(255,255,255,.06)}
.rd-vod .vod-pf{display:flex;gap:4px}
.rd-vod .vod-mine{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:12px}
.rd-vod .vod-list{display:flex;flex-direction:column;gap:8px;margin-top:16px}
.rd-vod .vod-pick{display:flex;align-items:center;gap:12px;padding:8px;border-radius:12px;border:1px solid var(--hair)}
.rd-vod .vod-pick img,.rd-vod .vod-pick .vod-ph{width:128px;height:72px;border-radius:8px;object-fit:cover;flex-shrink:0;background:var(--grad-soft);display:grid;place-items:center;color:var(--acc)}
.rd-vod .vod-pick-txt{flex:1;min-width:0}
.rd-vod .vod-pick-txt .t{font-weight:600;font-size:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.rd-vod .vod-pick-txt .m{font-size:12px;color:var(--fg-3);margin-top:4px}
@media (max-width:560px){
  .rd-vod .vod-pick{display:grid;grid-template-columns:96px minmax(0,1fr);gap:8px 12px}
  .rd-vod .vod-pick img,.rd-vod .vod-pick .vod-ph{width:96px;height:54px}
  .rd-vod .vod-pick-txt .t{white-space:normal;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
  .rd-vod .vod-pick .rd-btn{grid-column:1 / -1;justify-content:center}
}
/* ── Tutorial tab ── two columns: a sticky contents rail and the prose. The
   rail is position:sticky inside the scroller, so it follows without a scroll
   listener moving it. */
/* Sized up 2026-09-16 (owner: "make the tutorial bigger on this page"):
   a wider column, body type at 16px, section heads at 24px, and the
   screenshots follow the column so they grow with it. */
.rd-tut{max-width:1320px;margin:0 auto;width:100%;display:grid;grid-template-columns:208px minmax(0,1fr);gap:48px;align-items:start}
.tut-toc{position:sticky;top:0;display:flex;flex-direction:column;gap:4px;padding-top:4px}
.tut-toc-k{font-size:12px;font-weight:700;letter-spacing:.09em;text-transform:uppercase;color:var(--fg-3);padding:0 12px 8px}
.tut-toc-l{text-align:left;background:none;border:0;cursor:pointer;font:inherit;font-size:14px;color:var(--fg-2);padding:8px 12px;border-radius:8px;border-left:2px solid transparent}
.tut-toc-l:hover{color:var(--fg);background:rgba(255,255,255,.04)}
.tut-toc-l.on{color:var(--acc);border-left-color:var(--acc);background:rgba(184,106,220,.10);font-weight:600}
.tut-toc-out{margin-top:12px;font-size:14px;color:var(--fg-3);text-decoration:none;padding:8px 12px}
.tut-toc-out:hover{color:var(--acc)}
.tut-main{min-width:0;display:flex;flex-direction:column;gap:32px;padding-bottom:64px;overflow-wrap:anywhere}
/* scroll-margin so a jumped-to heading is not welded to the top edge */
.tut-sec{scroll-margin-top:12px;min-width:0}
.tut-title{font-size:30px;font-weight:800;letter-spacing:-.025em;margin-bottom:8px}
.tut-lead{font-size:16px;color:var(--fg-2);line-height:1.6;max-width:70ch}
.tut-h{font-size:24px;font-weight:800;letter-spacing:-.02em;margin-bottom:8px;display:flex;align-items:center;gap:12px}
.tut-plan{font-size:12px;font-weight:800;letter-spacing:.06em;text-transform:uppercase;color:var(--acc);background:rgba(184,106,220,.16);padding:4px 8px;border-radius:999px}
.tut-body{font-size:16px;color:var(--fg-2);line-height:1.7;max-width:70ch}
.tut-body b,.tut-steps b,.tut-note b,.tut-tip b{color:var(--fg);font-weight:700}
.tut-steps{margin:12px 0 0;padding-left:24px;display:flex;flex-direction:column;gap:12px;font-size:16px;color:var(--fg-2);line-height:1.6;max-width:70ch}
.tut-note{margin-top:12px;font-size:14px;color:var(--fg-3);line-height:1.6;max-width:70ch}
.tut-fig{margin:16px 0 0}
.tut-media{width:100%;height:auto;border-radius:12px;border:1px solid var(--hair);display:block;background:rgba(255,255,255,.02)}
.tut-cap{margin-top:8px;font-size:14px;color:var(--fg-3);line-height:1.5}
.tut-ph{margin-top:16px;border:1px dashed var(--hair);border-radius:12px;padding:24px 24px;display:flex;flex-direction:column;gap:4px;background:rgba(255,255,255,.02)}
.tut-ph-k{font-size:12px;font-weight:700;letter-spacing:.07em;text-transform:uppercase;color:var(--fg-3)}
.tut-ph-a{font-size:14px;color:var(--fg-2);line-height:1.6}
.tut-tip{margin-top:12px;border-left:2px solid var(--acc);background:rgba(184,106,220,.07);border-radius:0 10px 10px 0;padding:12px 16px}
.tut-tip-k{font-size:12px;font-weight:800;letter-spacing:.08em;text-transform:uppercase;color:var(--acc)}
.tut-tip p{margin-top:4px;font-size:16px;color:var(--fg-2);line-height:1.6}
.tut-tablewrap{margin-top:12px;overflow-x:auto;border:1px solid var(--hair);border-radius:12px}
.tut-table{width:100%;border-collapse:collapse;font-size:16px;min-width:460px}
.tut-table th,.tut-table td{padding:12px 12px;text-align:left;border-bottom:1px solid var(--hair)}
.tut-table thead th{font-size:12px;letter-spacing:.05em;text-transform:uppercase;color:var(--fg-3);font-weight:700}
.tut-table tbody th{font-weight:600;color:var(--fg-2)}
.tut-table tbody tr:last-child th,.tut-table tbody tr:last-child td{border-bottom:0}
.tut-faq{margin-top:12px;border-top:1px solid var(--hair)}
.tut-q{border-bottom:1px solid var(--hair)}
.tut-q-h{width:100%;display:flex;align-items:center;justify-content:space-between;gap:16px;background:none;border:0;cursor:pointer;font:inherit;font-size:16px;font-weight:600;color:var(--fg);text-align:left;padding:16px 4px}
.tut-q-h:hover{color:var(--acc)}
.tut-q-c{color:var(--fg-3);font-size:17px;flex-shrink:0}
.tut-q.on .tut-q-c{color:var(--acc)}
.tut-q-a{padding:0 4px 16px;font-size:16px;color:var(--fg-2);line-height:1.7;max-width:74ch}
.tut-q-a b{color:var(--fg)}
.tut-q-a a{color:var(--acc)}
@media(max-width:820px){
  /* The rail becomes a scrolling strip above the prose rather than vanishing —
     on a phone the contents list is how you skip to the part you need. */
  .rd-tut{grid-template-columns:1fr;gap:16px}
  .tut-toc{position:static;flex-direction:row;overflow-x:auto;gap:4px;padding-bottom:4px}
  .tut-toc-k{display:none}
  .tut-toc-l{white-space:nowrap;border-left:0;border-bottom:2px solid transparent;border-radius:8px 8px 0 0}
  .tut-toc-l.on{border-left:0;border-bottom-color:var(--acc)}
  .tut-toc-out{margin-top:0;white-space:nowrap}
  .tut-title{font-size:17px}
}
.rd-card{border-radius:18px;padding:24px}
.rd-card h3{font-size:14px;font-weight:700;display:flex;align-items:center;gap:8px;letter-spacing:-.01em}
.rd-card h3 .si{width:30px;height:30px;border-radius:9px;background:var(--grad-soft);color:var(--acc);display:grid;place-items:center}
.rd-card .desc{font-size:12px;color:var(--fg-3);margin:4px 0 16px 32px}
/* ── Clip Editor ── */
.rd-drop{border:2px dashed var(--hair);border-radius:16px;padding:32px 16px;text-align:center;
  cursor:pointer;transition:border-color var(--dur-fast),background var(--dur-fast);background:rgba(255,255,255,.015)}
.rd-drop:hover{border-color:var(--acc-2);background:rgba(184,106,220,.05)}
.rd-drop.over{border-color:var(--acc);background:rgba(184,106,220,.11)}
.rd-drop .di{color:var(--acc);margin-bottom:8px}
.rd-drop .dt{font-size:14px;font-weight:700;margin-bottom:4px}
.rd-drop .ds{font-size:12px;color:var(--fg-3)}
.rd-quota{height:7px;border-radius:99px;background:rgba(255,255,255,.07);overflow:hidden;margin:8px 0 4px}
.rd-quota i{display:block;height:100%;border-radius:99px;background:var(--grad);transition:transform var(--dur-slow) var(--ease)}
.rd-quota-full i{background:linear-gradient(135deg,#ff5a78,#f7a745)}
.rd-up{border-radius:14px;border:1px solid var(--hair);background:rgba(255,255,255,.02);overflow:hidden;
  display:flex;flex-direction:column}
.rd-up video{width:100%;aspect-ratio:16/9;background:#000;display:block;object-fit:contain}
.rd-up .ub{padding:12px 12px;display:flex;align-items:center;gap:8px}
.rd-up .un{font-size:12px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:1}
.rd-up .um{font-size:12px;color:var(--fg-3);margin-top:4px}
/* The Clip Library's Edited shelf (owner, 2026-11-21): the same card as the
   Clip Editor's list, with where the edit was posted on it. */
.rd-recent-h{display:flex;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:12px}
.rd-recent-n{color:var(--pending);background:var(--pending-soft);border-radius:99px;padding:4px 8px;
  font-size:12px;font-weight:700;letter-spacing:0;text-transform:none}
.rd-recent-h .rd-btn{margin-left:auto;text-transform:none;letter-spacing:0}
.rd-edits{margin:0 0 24px}
.rd-edits-h{display:flex;align-items:center;gap:8px;font-size:13px;font-weight:700;color:var(--fg)}
.rd-edits-h .n{color:var(--fg-3);font-weight:600}
.rd-edits-h .rd-btn{margin-left:auto}
.rd-edit .um{display:flex;flex-wrap:wrap;align-items:center;gap:4px 8px}
.rd-edit .um .edp-tag{margin-left:0}
.was-price{color:var(--fg-3);text-decoration:line-through;text-decoration-color:var(--danger)}
/* The VOD scan's moment rows. A Highlight clip is lit: the Highlight purple
   (--sug), a static glow on the row, and the shimmer and twinkle on the
   small badge only (the rule above .rd-clip.suggested: animate the badge,
   never the whole card). */
.vod-row{display:flex;align-items:center;gap:12px;padding:8px 12px;border-radius:12px;
  background:rgba(255,255,255,.03);border:1px solid var(--hair)}
.vod-row.vod-hl{position:relative;border-color:rgba(196,137,228,.75);
  background:linear-gradient(100deg,rgba(184,106,220,.22),rgba(124,107,255,.08) 55%,rgba(255,255,255,.03));
  box-shadow:0 0 0 1px rgba(196,137,228,.3),0 0 24px -6px rgba(184,106,220,.7),inset 0 0 20px -10px rgba(249,67,255,.5)}
.vod-sc{min-width:44px;height:44px;border-radius:12px;display:grid;place-items:center;
  font-weight:800;font-size:14px;flex-shrink:0;font-variant-numeric:tabular-nums}
.vod-sc.hl{color:#221129;background:linear-gradient(135deg,#f1d4ff,var(--sug) 45%,var(--sug-deep));
  box-shadow:0 0 16px -2px rgba(196,137,228,.85)}
.vod-hl-badge{position:relative;display:inline-flex;align-items:center;gap:4px;padding:4px 8px;
  border-radius:var(--r-pill);font-size:12px;font-weight:800;letter-spacing:.02em;color:#221129;
  background:linear-gradient(110deg,var(--sug-deep) 0%,var(--sug) 35%,#fbe9ff 50%,var(--sug) 65%,var(--sug-deep) 100%);
  background-size:250% 100%;animation:hlShimmer 2.6s linear infinite;
  box-shadow:0 0 14px -2px rgba(196,137,228,.9)}
.vod-hl-badge::before,.vod-hl-badge::after{content:'';position:absolute;width:4px;height:4px;border-radius:50%;
  background:#fff;box-shadow:0 0 6px 2px rgba(255,255,255,.9);animation:hlTwinkle 1.8s ease-in-out infinite}
.vod-hl-badge::before{top:-4px;right:8px}
.vod-hl-badge::after{bottom:-4px;left:12px;animation-delay:.9s}
@keyframes hlShimmer{from{background-position:100% 0}to{background-position:-150% 0}}
@keyframes hlTwinkle{0%,100%{opacity:0;transform:scale(.4)}50%{opacity:1;transform:scale(1)}}
.vod-hl-btn{border-color:rgba(196,137,228,.6);color:#f1d4ff}
body.hz-player .vod-hl-badge,body.hz-player .vod-hl-badge::before,body.hz-player .vod-hl-badge::after{animation:none}
@media(prefers-reduced-motion:reduce){
  .vod-hl-badge{animation:none;background-position:50% 0}
  .vod-hl-badge::before,.vod-hl-badge::after{animation:none;opacity:.8}
}
.vod-wait{margin-top:8px;font-size:12px;line-height:1.5;color:var(--fg-3)}
.vod-wait b{color:var(--fg-2)}
.ae-line{margin-top:8px;font-size:12px;line-height:1.4;color:var(--fg-2);display:flex;align-items:center;gap:8px}
.ae-line.ok{color:var(--ok, #4ade80)}
.ae-line.bad{color:var(--danger)}
.ae-dot{width:8px;height:8px;border-radius:50%;background:var(--acc);flex-shrink:0;animation:aePulse 1.2s ease-in-out infinite}
@keyframes aePulse{0%,100%{opacity:.35}50%{opacity:1}}
.edp-tag.ok{background:var(--live-soft);color:var(--live);text-decoration:none}
.edp-tag.bad{background:var(--danger-soft);color:var(--danger)}
.edp-tag.wait{background:var(--pending-soft);color:var(--pending)}
.rd-edit .ub .rd-btn{flex-shrink:0}
/* Twitch clip import cards */
.rd-tw{border-radius:14px;border:1px solid var(--hair);background:rgba(255,255,255,.02);
  overflow:hidden;display:flex;flex-direction:column}
.rd-tw iframe{width:100%;aspect-ratio:16/9;border:none;display:block;background:#000}
.rd-tw .tw-thumb{position:relative;display:block;width:100%;aspect-ratio:16/9;padding:0;border:none;
  background:#0b0b12;cursor:pointer;overflow:hidden}
.rd-tw .tw-thumb img{width:100%;height:100%;object-fit:cover;display:block;transition:transform var(--dur-slow)}
.rd-tw .tw-thumb:hover img{transform:scale(1.04)}
.rd-tw .tw-noimg{width:100%;height:100%;display:grid;place-items:center;color:var(--fg-3)}
.rd-tw .tw-play{position:absolute;inset:0;margin:auto;width:40px;height:40px;border-radius:50%;
  display:grid;place-items:center;background:rgba(0,0,0,.55);color:#fff;
  -webkit-backdrop-filter:blur(4px);backdrop-filter:blur(4px);transition:var(--dur-fast)}
.rd-tw .tw-thumb:hover .tw-play{background:var(--acc-2);transform:scale(1.08)}
.rd-tw .tw-dur{position:absolute;right:7px;bottom:7px;font-size:12px;font-weight:700;color:#fff;
  background:rgba(0,0,0,.7);padding:4px 4px;border-radius:6px}
.rd-tw .tw-meta{padding:8px 12px;display:flex;flex-direction:column;gap:4px;min-width:0}
.rd-tw .tw-title{font-size:12px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.rd-tw .tw-sub{font-size:12px;color:var(--fg-3)}
.rd-tw .tw-link{font-size:12px;color:var(--acc);font-weight:600;margin-top:4px}
.rd-tw .tw-link:hover{text-decoration:underline}
/* ── Editor ── */
.tw-box{width:min(900px,100%);border-radius:18px;padding:16px}
.tw-frame{position:relative;width:100%;aspect-ratio:16/9;border-radius:12px;overflow:hidden;background:#000}
.tw-frame iframe{position:absolute;inset:0;width:100%;height:100%;border:none}
/* Announcement: above the editor (200) and every other layer, because the
   one job of this surface is to be impossible to miss. */
.rd-ann-bg{position:fixed;inset:0;z-index:300;background:rgba(5,4,8,.82);display:grid;place-items:center;padding:24px}
.rd-ann{width:min(520px,100%);padding:24px;border-radius:20px;display:flex;flex-direction:column;gap:12px}
.rd-ann-k{display:inline-flex;align-items:center;gap:8px;font-family:var(--mono);font-size:11px;letter-spacing:.14em;text-transform:uppercase;color:var(--acc)}
.rd-ann h3{margin:0;font-size:20px;font-weight:800;letter-spacing:-.01em}
.rd-ann-body{white-space:pre-wrap;font-size:14px;line-height:1.6;color:var(--fg-2);max-height:50vh;overflow:auto}
.rd-ann .rd-btn{align-self:flex-end}
/* The notifications bell, left of the account chip, and its panel. The panel
   hangs from the HEADER (position:relative here), not from the bell, so on a
   phone it can span the screen edge to edge instead of overflowing it. It
   lives inside the header's stacking context (z-index 5), so every modal
   still covers it. */
.rd-header{position:relative}
.rd-inbox{display:flex;flex-shrink:0}
.rd-bell{position:relative}
.rd-bell.on{color:var(--fg);background:rgba(255,255,255,.1)}
.rd-bell-n{position:absolute;top:-4px;right:-4px;min-width:17px;height:17px;padding:0 4px;border-radius:99px;
  background:var(--grad);color:#fff;font-size:10px;font-weight:800;line-height:17px;text-align:center;
  box-shadow:0 0 0 2px var(--rd-bg)}
/* OPAQUE, not .97: checked in Chromium at phone width, a near-opaque fill
   hanging out of the header let the screen underneath read through it at
   roughly a fifth of its brightness ("Waiting for clips" across the offer). */
.rd-inbox-panel{position:absolute;top:calc(100% + 8px);right:24px;width:min(380px,calc(100vw - 24px));
  max-height:min(70vh,560px);display:flex;flex-direction:column;border-radius:16px;overflow:hidden;
  background:#100e16;border:1px solid var(--hair);box-shadow:0 24px 60px -18px rgba(0,0,0,.8)}
.rd-inbox-head{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:12px 16px;
  border-bottom:1px solid var(--hair);font-size:14px}
.rd-inbox-x{display:grid;place-items:center;width:28px;height:28px;border-radius:8px;background:none;border:none;color:var(--fg-3)}
.rd-inbox-x:hover{color:var(--fg);background:rgba(255,255,255,.06)}
.rd-inbox-list{list-style:none;overflow-y:auto;min-height:0}
.rd-inbox-item{display:flex;flex-direction:column;gap:8px;padding:12px 16px;border-bottom:1px solid var(--hair)}
.rd-inbox-item:last-child{border-bottom:none}
.rd-inbox-item.fresh{background:rgba(196,137,228,.08);background:color-mix(in srgb,var(--acc) 9%,transparent)}
.rd-inbox-k{display:flex;align-items:center;gap:8px;font-family:var(--mono);font-size:10px;letter-spacing:.12em;
  text-transform:uppercase;color:var(--acc)}
.rd-inbox-new{padding:0 4px;border-radius:99px;background:var(--grad);color:#fff;letter-spacing:.06em}
.rd-inbox-when{margin-left:auto;color:var(--fg-3);letter-spacing:.04em;text-transform:none}
.rd-inbox-t{font-size:14px;font-weight:700;color:var(--fg);overflow-wrap:anywhere}
.rd-inbox-b{white-space:pre-wrap;font-size:13px;line-height:1.55;color:var(--fg-2);overflow-wrap:anywhere}
.rd-inbox-cta{align-self:flex-start;text-decoration:none;padding:8px 16px;font-size:12px}
.rd-inbox-empty{padding:24px 16px;text-align:center;font-size:13px;line-height:1.55;color:var(--fg-3)}
@media(max-width:700px){
  .rd-inbox-panel{left:8px;right:8px;width:auto;top:calc(100% + 6px);max-height:75dvh}
}
/* Onboarding: the two questions, asked once after Twitch is attached. Shares
   the announcement backdrop so it lands in front of everything. */
.rd-onb{width:min(620px,100%);padding:24px;border-radius:20px;display:flex;flex-direction:column;gap:12px}
.rd-onb h3{margin:0;font-size:22px;font-weight:800;letter-spacing:-.02em}
.rd-onb .sub{font-size:14px;line-height:1.55;color:var(--fg-2)}
.rd-onb-cards{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:4px}
.rd-onb-card{text-align:left;padding:16px;border-radius:16px;cursor:pointer;
  background:rgba(255,255,255,.04);border:1px solid var(--line);color:inherit;
  display:flex;flex-direction:column;gap:4px;
  transition:border-color var(--dur-fast) var(--ease),background var(--dur-fast) var(--ease)}
.rd-onb-card:hover{background:rgba(255,255,255,.07)}
/* The selected state has to READ. A 1px border swap and a 12% tint did not:
   rendered in the harness, the chosen card was nearly indistinguishable from
   the other one, on the single most important choice in the flow. The ring
   doubles the edge without moving the layout (a 2px border would reflow the
   text by a pixel), and the title takes the accent as a second signal. */
.rd-onb-card.on{border-color:var(--acc);background:color-mix(in srgb,var(--acc) 18%,transparent);
  box-shadow:0 0 0 1px var(--acc)}
.rd-onb-card.on .t{color:var(--acc)}
.rd-onb-card .t{font-size:15px;font-weight:700}
.rd-onb-card .d{font-size:13px;line-height:1.5;color:var(--fg-2)}
.rd-onb-goals{display:flex;flex-wrap:wrap;gap:8px;margin-top:4px}
.rd-onb-goal{padding:8px 16px;border-radius:999px;cursor:pointer;font-size:13px;font-weight:600;
  background:rgba(255,255,255,.04);border:1px solid var(--line);color:inherit;
  transition:border-color var(--dur-fast) var(--ease),background var(--dur-fast) var(--ease)}
.rd-onb-goal:hover{background:rgba(255,255,255,.08)}
.rd-onb-goal.on{border-color:var(--acc);color:var(--acc);
  background:color-mix(in srgb,var(--acc) 20%,transparent);box-shadow:0 0 0 1px var(--acc)}
.rd-onb-foot{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-top:4px}
.rd-onb-step{font-family:var(--mono);font-size:11px;letter-spacing:.14em;text-transform:uppercase;color:var(--fg-3)}
.rd-onb-err{font-size:13px;color:var(--bad)}
.rd-onb-pre{margin:0;padding:16px;border-radius:12px;background:rgba(0,0,0,.35);
  border:1px solid var(--line);font-family:var(--mono);font-size:13px;line-height:1.6;
  color:var(--fg-2);overflow:auto;max-height:40vh}
@media (max-width:620px){.rd-onb-cards{grid-template-columns:1fr}}
/* "Where did you find us?": the optional line under the answer. 16px so a
   phone does not zoom the page when the field takes focus; flex:none because
   .rd-input grows along a row and this one sits in a column. */
.rd-fu-more{display:flex;flex-direction:column;gap:8px}
.rd-fu-more label{font-size:13px;font-weight:600;color:var(--fg-2)}
.rd-fu-more .rd-input{flex:none;font-size:16px;padding:12px 16px}
.ed-bg{position:fixed;inset:0;z-index:200;background:rgba(4,4,8,.86);display:flex;
  align-items:center;justify-content:center;padding:16px;-webkit-backdrop-filter:blur(8px);backdrop-filter:blur(8px)}
/* The editor is a flex column so the side panel can scroll on its own while
   the stage, transport and timeline stay put — the old single scrolling box
   pushed the export button below the fold on every laptop. */
/* A grid: header across the top, main | side in the middle, and the export
   footer as its OWN row under the side column. It is never inside a
   scroller, so it can never cover a control on a phone. */
.ed{width:min(1220px,100%);max-height:94vh;display:grid;grid-template-columns:minmax(0,1fr) 340px;
  grid-template-rows:auto minmax(0,1fr) auto;border-radius:20px;
  background:var(--rd-bg-2);border:1px solid var(--hair);outline:none;overflow:hidden}
/* Solid, not glass: the late @supports .glass rule paints a near-transparent
   gradient, and through it the library page bled into the editor on a phone. */
.ed.glass{background:var(--rd-bg-2)}
.ed-head{grid-column:1/-1;display:flex;align-items:center;gap:12px;padding:12px 16px;border-bottom:1px solid var(--hair);flex-shrink:0}
.ed-ico{color:var(--acc);display:flex}
.ed-title{flex:1;min-width:0}
.ed-head h3{font-size:16px;font-weight:700;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ed-sub{font-size:12px;color:var(--fg-3);font-variant-numeric:tabular-nums;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ed-x{width:32px;height:32px;border-radius:var(--r-sm);border:1px solid var(--hair);background:rgba(255,255,255,.05);
  color:var(--fg-2);display:grid;place-items:center;cursor:pointer;flex-shrink:0;transition:background var(--dur-fast),color var(--dur-fast)}
.ed-x:hover{background:rgba(255,255,255,.1);color:#fff}
.ed-x:disabled{opacity:.4;cursor:default}
.ed-body{display:contents}
.ed-main{grid-column:1;grid-row:2/4;display:flex;flex-direction:column;gap:8px;padding:16px;min-width:0;min-height:0;overflow:auto}
/* The stage is the framing control: drag pans, wheel and pinch zoom.
   touch-action:none so a finger on the picture moves the picture, not the page. */
.ed-stage{position:relative;background:#000;border-radius:14px;overflow:hidden;display:block;
  height:min(52vh,620px);cursor:grab;touch-action:none;user-select:none;-webkit-user-select:none;flex-shrink:0;
  margin:0 auto;max-width:100%}
.ed-stage:active{cursor:grabbing}
.ed-stage.busy{cursor:progress}
/* The canvas is pinned to the stage's box and letterboxes its own bitmap.
   As a grid item with max-width/max-height it did NOT scale in Chromium: the
   row was auto-sized, so a percentage height resolved to auto and a 720x1280
   canvas sat at native size, cropped to the top of the stage — hiding the
   captions and the bottom of every frame. Absolute against a definite-height
   parent cannot resolve any other way. */
.ed-stage canvas{position:absolute;inset:0;width:100%;height:100%;object-fit:contain;display:block;pointer-events:none}
.ed-loading{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;gap:8px;font-size:12px;color:var(--fg-3)}
.ed-loading span{width:16px;height:16px;border-radius:50%;border:2px solid var(--hair-2);border-top-color:var(--acc);animation:edspin .8s linear infinite}
/* While a big video fetches the part the playhead moved to: a pill over the
   picture, not a black stage, so it reads as loading rather than broken. */
.ed-loading.wait{inset:auto 0 16px 0;pointer-events:none}
.ed-loading.wait b{display:inline-flex;align-items:center;gap:8px;padding:8px 12px;border-radius:999px;
  background:rgba(0,0,0,.72);color:#fff;font-weight:600}
@keyframes edspin{to{transform:rotate(360deg)}}
.ed-hint{position:absolute;left:50%;bottom:12px;transform:translateX(-50%);padding:4px 12px;border-radius:var(--r-pill);
  background:rgba(4,4,8,.7);color:var(--fg-2);font-size:12px;text-align:center;width:max-content;max-width:calc(100% - 24px);
  pointer-events:none;animation:edfade 6s forwards}
.ed-hint.on{animation:none;color:#fff}
@keyframes edfade{0%,70%{opacity:1}100%{opacity:0}}
.ed-transport{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.ed-play{width:40px;height:40px;border-radius:50%;border:none;background:var(--grad);color:#fff;display:grid;place-items:center;
  cursor:pointer;flex-shrink:0;box-shadow:0 6px 18px -6px rgba(184,106,220,.6);padding:0}
.ed-play:disabled{opacity:.4;cursor:default;box-shadow:none}
.ed-pause{width:12px;height:14px;border-left:4px solid #fff;border-right:4px solid #fff;display:block}
.ed-step{width:32px;height:32px;border-radius:var(--r-sm);border:1px solid var(--hair);background:rgba(255,255,255,.05);
  color:var(--fg-2);font-size:17px;line-height:1;cursor:pointer;padding:0;transition:background var(--dur-fast),color var(--dur-fast)}
.ed-step:hover{background:rgba(255,255,255,.1);color:#fff}
.ed-step:disabled{opacity:.4;cursor:default}
.ed-clock{font-size:14px;font-variant-numeric:tabular-nums;margin-left:4px}
.ed-clock b{font-weight:700}
.ed-clock .dim{color:var(--fg-3)}
.ed-dl{display:inline-flex;align-items:center;gap:8px;font-size:12px;color:var(--fg-3);font-variant-numeric:tabular-nums;white-space:nowrap}
.ed-dl i{width:8px;height:8px;border-radius:50%;background:var(--acc);animation:edpulse 1.2s ease-in-out infinite}
@keyframes edpulse{50%{opacity:.3}}
.ed-cut{margin-left:auto;display:flex;gap:4px}
.ed-mark{padding:8px 12px;border-radius:var(--r-sm);border:1px solid var(--hair);background:rgba(255,255,255,.05);color:var(--fg-2);
  font-size:12px;font-weight:600;cursor:pointer;transition:background var(--dur-fast),color var(--dur-fast)}
.ed-mark:hover{background:rgba(255,255,255,.1);color:#fff}
.ed-mark:disabled{opacity:.4;cursor:default}
/* The timeline: a filmstrip with the cut lit and the rest dimmed, two handles
   and a playhead. Handles are 24px wide for a thumb; the visible bar is 12. */
.ed-tl{position:relative;height:52px;border-radius:12px;overflow:hidden;background:rgba(255,255,255,.04);border:1px solid var(--hair);
  touch-action:none;user-select:none;-webkit-user-select:none;cursor:pointer;flex-shrink:0}
.ed-tl.off{pointer-events:none;opacity:.6}
.ed-film{position:absolute;inset:0;display:grid;grid-template-columns:repeat(16,1fr)}
.ed-film img,.ed-film span{width:100%;height:100%;object-fit:cover;display:block;pointer-events:none;background:rgba(255,255,255,.03)}
.ed-dim{position:absolute;top:0;bottom:0;background:rgba(4,4,8,.72);pointer-events:none}
.ed-dim.l{left:0}
.ed-dim.r{right:0}
.ed-sel{position:absolute;top:0;bottom:0;border-top:3px solid var(--acc);border-bottom:3px solid var(--acc);pointer-events:none;box-sizing:border-box}
.ed-hd{position:absolute;top:0;bottom:0;width:24px;margin-left:-12px;cursor:ew-resize;z-index:2;display:grid;place-items:center}
/* INSIDE THE STRIP (2026-12-08). Centred on their points, the start handle
   sat half off the strip's left edge under the playhead and the end handle
   half off its right edge, clipped by overflow:hidden: a sliver to grab, and
   pressing it scrubbed instead ("I went to trim the video and it would not
   move"). Each bar now sits just inside its cut point, whole; the timeline
   also picks a handle by distance, not by what is drawn on top. */
.ed-hd.l{margin-left:0;place-items:center start}
.ed-hd.r{margin-left:-24px;place-items:center end}
.ed-hd i{position:relative;display:block;width:12px;height:100%;background:var(--acc);box-shadow:0 0 0 1px rgba(0,0,0,.5)}
.ed-hd.l i{border-radius:8px 4px 4px 8px}
.ed-hd.r i{border-radius:4px 8px 8px 4px}
.ed-hd i::after{content:'';position:absolute;top:50%;left:50%;width:2px;height:16px;transform:translate(-50%,-50%);background:rgba(0,0,0,.55);border-radius:1px}
/* THREE THINGS, THREE LOOKS (owner, 2026-12-08: "make it easier to
   distinguish whether you are trimming the clip, moving the hook, or moving
   the bar that tells you what part of the clip you are in"). TRIM is the
   filmstrip row and its two accent handles; the HOOK is its own pink row
   under it; the PLAYHEAD is a white line through both rows with a knob above
   them. The line over the rows names each, and while dragging says what is
   moving and to where. Presses are sorted by row and distance in EdTimeline,
   never by which element is on top, so nothing here takes pointer events. */
.ed-tlw{display:flex;flex-direction:column;gap:8px;flex-shrink:0}
.ed-tlw.off{pointer-events:none;opacity:.6}
.ed-say{display:flex;align-items:center;gap:16px;min-height:20px;font-size:12px;color:var(--fg-3);flex-wrap:wrap}
.ed-say .lg{display:inline-flex;align-items:center;gap:8px}
.ed-say .lg i{display:inline-block;flex:none}
.ed-say .lg.trim i{width:4px;height:14px;border-radius:2px;background:var(--acc)}
.ed-say .lg.hook i{width:16px;height:10px;border-radius:3px;background:#f943ff}
.ed-say .lg.head i{width:2px;height:14px;background:#fff;box-shadow:0 0 4px #fff}
.ed-say .now{display:none;align-items:center;gap:8px;font-weight:700;color:#fff;font-variant-numeric:tabular-nums}
.ed-say .now i{display:inline-block;width:8px;height:8px;border-radius:50%;background:#fff}
.ed-say[data-mode] .lg{display:none}
.ed-say[data-mode] .now{display:inline-flex}
.ed-say[data-mode="trim"] .now i{background:var(--acc)}
.ed-say[data-mode="hook"] .now i{background:#f943ff}
.ed-rows{position:relative;display:flex;flex-direction:column;gap:8px;padding-top:12px;
  touch-action:none;user-select:none;-webkit-user-select:none;cursor:pointer}
.ed-hrow{position:relative;height:28px;border-radius:8px;border:1px dashed rgba(249,67,255,.45);
  background:rgba(249,67,255,.06)}
.ed-hrow-hint{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;
  font-size:12px;font-weight:600;color:rgba(249,67,255,.9);pointer-events:none;white-space:nowrap;overflow:hidden}
.ed-ph{position:absolute;top:0;bottom:0;width:16px;margin-left:-8px;z-index:3;pointer-events:none}
.ed-ph b{position:absolute;left:7px;top:12px;bottom:0;width:2px;background:#fff;box-shadow:0 0 6px #fff}
.ed-ph u{position:absolute;left:2px;top:0;width:12px;height:12px;border-radius:50%;background:#fff;
  box-shadow:0 0 0 2px rgba(0,0,0,.5),0 0 8px rgba(255,255,255,.6)}
/* THE HOOK, on the strip (owner, 2026-09-24; back for every style 2026-12-08).
   A pink box over the thumbnails: drag it onto the moment, drag its right
   edge for the length. Under the trim handles and the playhead (z-index 1),
   so a hook that sits on the in-point never hides the handle. */
.ed-hook{position:absolute;top:0;bottom:0;z-index:1;box-sizing:border-box;border-radius:8px;
  border:2px solid #f943ff;background:linear-gradient(90deg,rgba(249,67,255,.55),rgba(124,107,255,.55));
  box-shadow:0 0 0 1px rgba(0,0,0,.45),0 0 18px rgba(249,67,255,.6);pointer-events:none}
.ed-hook:active{cursor:grabbing}
.ed-hook b{position:absolute;top:50%;left:8px;transform:translateY(-50%);font-size:12px;font-weight:800;letter-spacing:.06em;line-height:1.5;
  padding:0 8px;border-radius:999px;background:var(--grad);color:#fff;pointer-events:none;white-space:nowrap}
.ed-hook i{position:absolute;top:0;bottom:0;right:-4px;width:12px;cursor:ew-resize;display:grid;place-items:center}
.ed-hook i::after{content:'';width:4px;height:24px;border-radius:2px;background:#fff;box-shadow:0 0 0 1px rgba(0,0,0,.5)}
.ed-choice{display:grid;gap:8px}
.ed-ch{display:flex;flex-direction:column;align-items:flex-start;gap:4px;text-align:left;padding:12px;border-radius:12px;
  border:1px solid var(--hair);background:rgba(255,255,255,.04);color:var(--fg-2);cursor:pointer}
.ed-ch b{font-size:14px;color:#fff}
.ed-ch span{font-size:12px;line-height:1.4}
.ed-ch.on{background:var(--grad-soft);border-color:rgba(249,67,255,.6);box-shadow:0 0 0 1px rgba(249,67,255,.25)}
.ed-ch:disabled{opacity:.5;cursor:default}
.ed-steps{display:grid;gap:8px;margin-top:12px}
.ed-stepl{display:flex;gap:8px;align-items:flex-start;font-size:12px;line-height:1.5;color:var(--fg-2)}
.ed-stepl .n{flex:none;width:20px;height:20px;border-radius:50%;background:var(--grad);color:#fff;font-weight:800;
  display:grid;place-items:center;font-size:12px}
.ed-stepl b{color:#fff}
.ed-tlinfo{display:flex;justify-content:space-between;font-size:12px;color:var(--fg-2);font-variant-numeric:tabular-nums}
.ed-tlinfo i{font-style:normal;color:var(--fg-3);margin-right:4px}
.ed-tlinfo .mid{font-weight:700;color:#fff}
.ed-side{grid-column:2;grid-row:2;display:flex;flex-direction:column;min-height:0;border-left:1px solid var(--hair)}
.ed-tpls{padding:16px 16px 0;display:flex;flex-direction:column;gap:8px;flex-shrink:0}
.ed-sec-t{font-size:12px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--fg-3);
  display:flex;align-items:center;gap:8px;padding:16px 16px 0}
.ed-tpls .ed-sec-t{padding:0}
.ed-sec-t b{width:20px;height:20px;border-radius:50%;background:var(--grad-soft);border:1px solid rgba(196,137,228,.4);
  color:#fff;font-size:12px;display:grid;place-items:center;letter-spacing:0}
/* Five cards, two to a row, the fifth across the bottom: big enough to
   read and hit, with the diagram beside the name rather than stacked. */
.ed-tpl-row{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.ed-tpl{display:flex;flex-direction:row;align-items:center;gap:12px;padding:8px 12px;border-radius:12px;
  border:1px solid var(--hair);background:rgba(255,255,255,.04);color:var(--fg-2);cursor:pointer;min-width:0;text-align:left;
  transition:background var(--dur-fast),border-color var(--dur-fast),color var(--dur-fast)}
.ed-tpl:last-child{grid-column:1/-1}
.ed-tpl:hover{background:rgba(255,255,255,.08);color:#fff}
.ed-tpl.on{background:var(--grad-soft);border-color:rgba(196,137,228,.6);color:#fff;box-shadow:0 0 0 1px rgba(196,137,228,.25)}
.ed-tpl:disabled{opacity:.5;cursor:default}
.ed-tpl-n{font-size:14px;font-weight:700;line-height:1.2;min-width:0;overflow-wrap:anywhere}
/* AUTO EDIT, featured (owner, 2026-09-24: "can we make the auto edit stand
   out more"). Its own full-width card above the grid, in the brand gradient
   the Export button wears, with a sparkle, a NEW tag and one line saying
   what it does — it is the one style that is a finished edit, not a preset. */
.ed-tpl-feat{width:100%;margin-bottom:8px;padding:12px;gap:12px;color:#fff;
  background:var(--grad-soft);border-color:rgba(249,67,255,.55);
  box-shadow:0 0 0 1px rgba(249,67,255,.18),0 8px 24px -10px rgba(184,106,220,.7)}
.ed-tpl-feat:hover{background:linear-gradient(135deg,rgba(249,67,255,.28),rgba(124,107,255,.28));color:#fff}
.ed-tpl-feat.on{background:var(--grad);border-color:transparent;box-shadow:0 8px 24px -8px rgba(184,106,220,.9)}
.ed-feat-ic{width:36px;height:36px;border-radius:12px;background:var(--grad);display:grid;place-items:center;
  color:#fff;flex-shrink:0;box-shadow:0 4px 12px -4px rgba(249,67,255,.7)}
.ed-tpl-feat.on .ed-feat-ic{background:rgba(255,255,255,.22);box-shadow:none}
.ed-feat-tx{display:flex;flex-direction:column;align-items:flex-start;gap:4px;min-width:0}
.ed-feat-tx .ed-tpl-n{display:flex;align-items:center;gap:8px;font-size:16px}
.ed-feat-new{font-size:12px;font-weight:800;letter-spacing:.06em;text-transform:uppercase;line-height:1.5;
  padding:0 8px;border-radius:999px;background:#fff;color:#b33ed1}
.ed-feat-d{font-size:12px;font-weight:500;line-height:1.4;color:rgba(255,255,255,.72)}
.ed-tpl-feat.on .ed-feat-d{color:rgba(255,255,255,.92)}
/* Tiny 9:16 diagrams of each layout, drawn in CSS so they are the same
   colours as the rest of the panel. i = the main picture, b = the accent. */
.ed-tpl-ic{position:relative;width:20px;height:34px;border-radius:4px;background:rgba(255,255,255,.08);overflow:hidden;flex-shrink:0}
.ed-tpl-ic i,.ed-tpl-ic b{position:absolute;display:block;border-radius:2px;background:rgba(255,255,255,.55)}
.ed-tpl-ic.camgame i{left:0;right:0;top:0;height:40%;background:rgba(255,255,255,.55)}
.ed-tpl-ic.camgame b{left:0;right:0;top:44%;height:32%;background:rgba(255,255,255,.3)}
.ed-tpl-ic.full i{inset:0;border-radius:0}
.ed-tpl-ic.full b{left:4px;right:4px;bottom:6px;height:4px;background:var(--acc)}
.ed-tpl-ic.blur i{left:0;right:0;top:34%;height:32%}
.ed-tpl-ic.blur b{inset:0;background:rgba(255,255,255,.14);border-radius:0}
.ed-tpl-ic.punch i{left:-4px;right:-4px;top:2px;bottom:2px;border:2px solid rgba(255,255,255,.55);background:rgba(255,255,255,.2)}
.ed-tpl-ic.punch b{left:4px;right:4px;bottom:6px;height:4px;background:var(--acc)}
.ed-tpl-ic.hook i{inset:0;border-radius:0;background:rgba(255,255,255,.3)}
.ed-tpl-ic.hook b{left:3px;right:3px;top:4px;height:6px;background:#fff}
.ed-tpl-ic.auto i{left:0;right:0;top:34%;height:32%}
.ed-tpl-ic.auto b{left:4px;right:4px;bottom:4px;height:4px;background:var(--acc)}
/* The adjust sections: one open at a time, each header carrying its current
   setting so the whole state reads at a glance without opening anything. */
/* The side column scrolls as one: style cards, the Title and Captions
   boxes, then "More options" and (when open) the accordion under it. */
.ed-side{overflow-y:auto}
.ed-quick{padding:16px 16px 0;display:flex;flex-direction:column;gap:8px;flex-shrink:0}
.ed-seg-sm button{padding:8px 8px;font-size:12px;min-width:48px;text-transform:capitalize}
.ed-wide{flex:1;justify-content:center;display:inline-flex;align-items:center}
.ed-more{all:unset;box-sizing:border-box;display:flex;align-items:center;gap:12px;margin:16px 16px 0;padding:12px 16px;
  border:1px solid var(--hair);border-radius:12px;background:rgba(255,255,255,.03);cursor:pointer;flex-shrink:0}
.ed-more:hover{background:rgba(255,255,255,.05)}
.ed-more.open{border-color:rgba(196,137,228,.4)}
.ed-more.open .ed-sec-c{transform:rotate(90deg)}
.ed-more:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.ed-panel{padding:8px 16px 16px;display:flex;flex-direction:column;gap:8px;flex-shrink:0}
.ed-sec{border:1px solid var(--hair);border-radius:12px;background:rgba(255,255,255,.03);overflow:hidden;flex-shrink:0}
.ed-sec.open{border-color:rgba(196,137,228,.4);background:rgba(255,255,255,.04)}
.ed-sec-h{all:unset;box-sizing:border-box;width:100%;display:flex;align-items:center;gap:12px;padding:12px 16px;cursor:pointer;
  transition:background var(--dur-fast)}
.ed-sec-h:hover{background:rgba(255,255,255,.04)}
.ed-sec-l{font-size:14px;font-weight:700;color:var(--fg);flex-shrink:0;min-width:64px}
.ed-sec-s{flex:1;min-width:0;font-size:12px;color:var(--fg-3);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;text-align:right}
.ed-sec.open .ed-sec-s{color:var(--acc)}
.ed-sec-c{color:var(--fg-3);font-size:16px;line-height:1;transition:transform var(--dur-fast)}
.ed-sec.open .ed-sec-c{transform:rotate(90deg)}
.ed-sec-b{padding:4px 16px 16px;display:flex;flex-direction:column;gap:16px;border-top:1px solid var(--hair)}
.ed-foot{grid-column:2;grid-row:3;padding:16px;border-top:1px solid var(--hair);border-left:1px solid var(--hair);display:flex;flex-direction:column;gap:8px;flex-shrink:0;background:rgba(14,11,17,.6)}
.ed-export{width:100%;padding:16px 16px;font-size:16px;border-radius:12px}
.ed-grp{display:flex;flex-direction:column;gap:8px}
.ed-grp label{font-size:12px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--fg-3);margin-top:8px}
.ed-grp label:first-child{margin-top:8px}
.ed-row{display:flex;align-items:center;gap:8px}
.ed-row input[type=range]{flex:1;accent-color:var(--acc);cursor:pointer;min-width:0}
.ed-num{font-size:12px;color:var(--fg-3);font-variant-numeric:tabular-nums;min-width:44px;text-align:right}
.ed-in{width:100%;background:rgba(255,255,255,.05);border:1px solid var(--hair);border-radius:12px;
  padding:12px 12px;color:var(--fg);font-size:14px;font-family:inherit}
.ed-in:focus{outline:none;border-color:var(--acc-2)}
/* A native <select> paints its popup with the OS scheme: on a light-scheme
   page that is a white list, and .ed-in's light text on it was unreadable
   (owner, 2026-09-16: "the drop downs are white and you cant read the
   words"). Tell the browser the control is dark and give every option the
   dashboard's own surface and ink. */
select.ed-in,select.rd-select{color-scheme:dark}
.ed-in option,.rd-select option{background:#15151c;color:var(--fg)}
.ed-seg{display:flex;gap:4px;flex-wrap:wrap}
.ed-seg button{flex:1;min-width:64px;padding:12px 8px;border-radius:12px;font-size:14px;font-weight:700;
  background:rgba(255,255,255,.05);border:1px solid var(--hair);color:var(--fg-3);cursor:pointer;transition:var(--dur-fast)}
.ed-seg button.on{background:var(--grad-soft);border-color:rgba(196,137,228,.4);color:#fff}
.ed-seg small{display:block;font-size:12px;font-weight:500;color:var(--fg-3)}
.ed-seg button.on small{color:rgba(255,255,255,.75)}
.ed-prog{height:6px;border-radius:99px;background:rgba(255,255,255,.08);overflow:hidden}
.ed-prog i{display:block;height:100%;width:100%;transform-origin:left;transform:scaleX(0);background:var(--grad);border-radius:99px;transition:transform var(--dur-fast) linear}
.ed-note{font-size:12px;color:var(--fg-3);line-height:1.5}
/* THE EDITING WINDOW, restyled to match Autopilot (2026-09-29). Layout and
   look only: every control, id and behaviour is the same. A calmer shell, a
   header with a real title block, the transport + filmstrip together in one
   strip, and a side panel whose sections all start at the same edge (the
   Style heading sat 16px left of Title and Captions before). */
.ed{width:min(1240px,100%);grid-template-columns:minmax(0,1fr) 380px;border-radius:24px;
  background:linear-gradient(180deg,rgba(184,106,220,.07),rgba(184,106,220,0) 260px),var(--rd-bg-2);
  box-shadow:0 32px 96px -32px rgba(0,0,0,.9)}
.ed.glass{background:linear-gradient(180deg,rgba(184,106,220,.07),rgba(184,106,220,0) 260px),var(--rd-bg-2)}
.ed-head{gap:16px;padding:16px 24px}
.ed-ico{width:40px;height:40px;border-radius:12px;align-items:center;justify-content:center;background:var(--grad);color:#14021c;flex-shrink:0}
.ed-head h3{font-size:16px;font-weight:800;letter-spacing:-.01em}
.ed-sub{margin-top:4px}
.ed-x{width:40px;height:40px;border-radius:12px}
.ed-main{gap:16px;padding:24px}
.ed-stage{border-radius:16px;border:1px solid var(--hair);box-shadow:0 16px 48px -24px rgba(0,0,0,.8)}
.ed-strip{display:flex;flex-direction:column;gap:12px;padding:16px;border-radius:16px;border:1px solid var(--hair);background:rgba(255,255,255,.03)}
.ed-side{background:rgba(255,255,255,.015)}
.ed-side::after{content:'';flex:0 0 24px}
.ed-tpls,.ed-quick{padding:24px 24px 0;gap:12px}
.ed-quick .ed-sec-t,.ed-tpls .ed-sec-t{padding:0}
.ed-sec-t{padding:24px 24px 0}
.ed-tpl-row{gap:12px}
.ed-tpl{padding:12px 16px;border-radius:16px}
.ed-tpl-ic{width:24px;height:40px;border-radius:6px}
.ed-tpl-feat{padding:16px;margin-bottom:0}
.ed-more{margin:24px 24px 0;border-radius:16px}
.ed-panel{padding:12px 24px 24px;gap:12px}
.ed-sec{border-radius:16px}
.ed-foot{padding:24px;gap:12px;background:rgba(14,11,17,.72)}
.ed-export{padding:16px 24px;font-size:16px;border-radius:16px}
@media(max-width:860px){
  .ed{border-radius:16px}
  .ed-head{padding:12px 16px}
  .ed-main{padding:16px}
  .ed-tpls,.ed-quick{padding:16px 16px 0}
  .ed-sec-t{padding:16px 16px 0}
  .ed-more{margin:16px 16px 0}
  .ed-panel{padding:12px 16px 16px}
  .ed-foot{padding:16px}
}
.ed-note.ok{color:var(--acc)}
/* ── Simpler editor (owner, 2026-12-18) ── The preview is the output's own
   shape on the panel, not a black box; the app-buttons overlay sits on it;
   caption looks are tiles; Export is the one gradient button. */
.ed-main{background:radial-gradient(ellipse at 50% 30%,rgba(184,106,220,.06),transparent 70%)}
.ed-safe{position:absolute;inset:0;pointer-events:none}
.ed-safe i{position:absolute;display:block;background:rgba(255,77,109,.2);border:1px dashed rgba(255,140,160,.75)}
.ed-safe i.t{left:0;right:0;top:0;height:8%;border-top:0;border-left:0;border-right:0}
.ed-safe i.r{right:0;top:40%;bottom:16%;width:14%;border-right:0}
.ed-safe i.b{left:0;right:0;bottom:0;height:16%;border-bottom:0;border-left:0;border-right:0}
.ed-safe span{position:absolute;left:8px;bottom:8px;font-size:12px;font-weight:700;color:#fff;
  padding:4px 8px;border-radius:999px;background:rgba(255,77,109,.85)}
.ed-mark.on{background:rgba(255,77,109,.16);border-color:rgba(255,140,160,.6);color:#fff}
.ed-saved{margin-left:auto;display:inline-flex;align-items:center;gap:8px;text-transform:none;letter-spacing:0;font-weight:600;
  color:var(--fg-2)}
.ed-saved button{all:unset;cursor:pointer;color:var(--acc);font-weight:700}
.ed-saved button:hover{text-decoration:underline}
.ed-side .rd-btn.on{background:var(--grad-soft);border-color:rgba(196,137,228,.5);color:#fff}
.ed-looks{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px}
.ed-look{display:flex;flex-direction:column;align-items:stretch;gap:4px;padding:4px;border-radius:12px;cursor:pointer;
  border:1px solid var(--hair);background:rgba(255,255,255,.04);color:var(--fg-2);min-width:0}
.ed-look:hover{background:rgba(255,255,255,.08);color:#fff}
.ed-look.on{border-color:rgba(196,137,228,.7);background:var(--grad-soft);color:#fff}
.ed-look:disabled{opacity:.5;cursor:default}
.ed-look-s{display:flex;align-items:center;justify-content:center;gap:4px;height:40px;border-radius:8px;
  background:linear-gradient(135deg,#2b2140,#16121f);font:800 12px/1 Inter,system-ui,sans-serif;color:#fff;overflow:hidden}
.ed-look-s em{font-style:normal;font-weight:800;line-height:1}
.ed-look.bold .ed-look-s{font-size:15px;text-shadow:0 0 2px #000,0 0 2px #000,0 0 2px #000}
.ed-look.bold .ed-look-s em,.ed-look.boxed .ed-look-s em,.ed-look.big .ed-look-s em{color:#F7A745}
.ed-look.boxed .ed-look-s em,.ed-look.big .ed-look-s em{background:#000;padding:4px 8px;border-radius:4px}
.ed-look.boxed .ed-look-s{font-size:13px}
.ed-look.clean .ed-look-s{font-weight:700;font-size:13px;text-shadow:0 0 2px #000}
.ed-look.big .ed-look-s{font-size:18px}
.ed-look-n{font-size:12px;font-weight:700;text-align:center}
.ed-fix{display:flex;flex-direction:column;gap:8px;max-height:280px;overflow:auto;padding-right:4px}
.ed-fix-r{display:flex;align-items:center;gap:8px}
.ed-fix-r span{flex:none;width:44px;font-size:12px;color:var(--fg-3);font-variant-numeric:tabular-nums}
.ed-fix-r .ed-in{padding:8px 12px;font-size:16px}
@media(min-width:861px){.ed-fix-r .ed-in{font-size:14px}}
.ed-note kbd{font-family:inherit;font-size:12px;padding:0 4px;border-radius:4px;border:1px solid var(--hair-2);background:rgba(255,255,255,.06);color:var(--fg-2);margin:0 4px 0 0}
/* Phone: the editor is the whole screen. Stage on top, then the transport
   and strip, then the tabs; the export button sticks to the bottom so it is
   never below a fold. */
@media(max-width:860px){
  .ed-bg{padding:0}
  .ed{width:100%;height:100%;max-height:none;border-radius:0;border:none;grid-template-columns:1fr}
  .ed-body{grid-column:1;grid-row:2;overflow:auto;display:flex;flex-direction:column;min-height:0}
  .ed-main{grid-column:auto;grid-row:auto;overflow:visible;padding:12px;flex-shrink:0}
  .ed-stage{height:min(42vh,420px)}
  .ed-side{grid-column:auto;grid-row:auto;border-left:none;border-top:1px solid var(--hair);min-height:0;flex:1 0 auto}
  .ed-panel{overflow:visible;padding-bottom:32px}
  .ed-foot{grid-column:1;grid-row:3;border-left:none;background:rgba(14,11,17,.96)}
  .ed-cut{margin-left:0;width:100%}
  .ed-cut .ed-mark{flex:1}
  .ed-tpl-n{font-size:14px}
  .ed-tpls{padding:12px 12px 0}
  .ed-panel{padding:8px 12px 32px}
}
.pub-row{display:flex;align-items:center;gap:8px;margin-top:8px}
.pub-row .rd-btn{flex-shrink:0;min-width:104px;justify-content:center}
.pub-ok{font-size:12px;color:var(--acc)}
.pub-warn{font-size:12px;color:#f7a745;line-height:1.4}
.q-row{display:flex;align-items:center;gap:8px;padding:8px 12px;margin-bottom:4px;
  border-radius:12px;background:rgba(255,255,255,.03);border:1px solid var(--hair)}
.q-row.due{border-color:rgba(184,106,220,.5);background:var(--grad-soft)}
.q-row.missed{border-color:rgba(255,138,76,.35)}
.q-when{flex-shrink:0;min-width:74px;font-size:12px;font-weight:700;color:var(--acc)}
.q-row.missed .q-when{color:#f7a745}
.q-mid{flex:1;min-width:0}
.q-name{font-size:12px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.q-sub{font-size:12px;color:var(--fg-3);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
/* ── Scheduler: account chips, inbox tray, month calendar, day list, drawer ── */
.sc-top-row{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.sc-acct{display:inline-flex;align-items:center;gap:8px;padding:8px 12px;border-radius:99px;
  border:1px solid var(--hair);background:rgba(255,255,255,.03);font-size:12px;font-weight:600;
  color:var(--fg-2);text-decoration:none;transition:border-color var(--dur-fast),background var(--dur-fast)}
a.sc-acct:hover{border-color:var(--hair-2);background:rgba(255,255,255,.06);color:var(--fg)}
.sc-acct.on{border-color:rgba(184,106,220,.45);color:var(--fg);background:var(--grad-soft)}
.sc-acct.err{border-color:rgba(255,138,76,.5);color:#f7a745}
.sc-acct.off{opacity:.5}
.sc-acct .dot{width:8px;height:8px;border-radius:99px;background:var(--fg-3);flex-shrink:0}
.sc-acct.on .dot{background:#5ce0a8}
.sc-acct.err .dot{background:#f7a745}
.sc-acct button{all:unset;cursor:pointer;color:var(--fg-3);display:inline-flex;margin-left:4px}
.sc-acct button:hover{color:var(--fg)}
.sc-hint{font-size:12px;color:var(--fg-3);margin:8px 0 0}
/* Admin posting-setup card: the callback URL and .env keys per platform. */
.sc-setup{margin:12px 0 0;border:1px solid rgba(255,138,76,.28);background:rgba(255,138,76,.06);border-radius:12px;padding:8px 12px;font-size:12px;color:var(--fg-2)}
.sc-setup summary{cursor:pointer;font-weight:700;color:var(--pending);list-style:none}
.sc-setup summary::-webkit-details-marker{display:none}
.sc-setup-row{display:flex;flex-direction:column;gap:4px;padding:12px 0 0;border-top:1px solid var(--hair);margin-top:12px}
.sc-setup-row b{color:var(--fg)}
.sc-setup-row code{font-family:monospace;font-size:12px;background:rgba(255,255,255,.06);padding:0 4px;border-radius:4px;word-break:break-all;margin-right:4px}
.sc-setup-row .rd-btn{margin-left:8px;padding:4px 8px}
.sc-setup-note{margin-top:12px;color:var(--fg-3)}
.sc-sub{font-size:12px;color:var(--fg-3);line-height:1.5}
.sc-sub a{color:var(--acc)}
.sc-inbox{margin-top:12px;padding:12px 16px}
.sc-inbox-head{display:flex;align-items:center;gap:8px;font-size:12px;font-weight:700;color:var(--fg-2);margin-bottom:8px;flex-wrap:wrap}
.sc-inbox-head .sc-sub{font-weight:500}
.sc-tray{display:flex;gap:8px;overflow-x:auto;padding-bottom:4px}
.sc-tile{flex:0 0 auto;width:168px;padding:8px 12px;border-radius:12px;background:rgba(255,255,255,.04);
  border:1px solid var(--hair);cursor:grab;display:flex;flex-direction:column;gap:4px;transition:border-color var(--dur-fast)}
.sc-tile:hover{border-color:rgba(184,106,220,.45)}
.sc-tile:active{cursor:grabbing}
.sc-tile b{font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.sc-tile span{font-size:12px;color:var(--fg-3)}
/* FLAT, NOT GLASS. --panel is rgba(255,255,255,.035), so a .glass card is
   almost entirely transparent and .rd-app's three background radials shine
   straight through it. On a small card that reads as a tint; across a 650px
   calendar it is an aura sweeping diagonally over the half-hour lines, which
   is what the owner saw (2026-09-19). A grid of times is a data surface and
   wants one flat colour behind it, so this card opts out: a solid background
   and no backdrop blur, which the opaque fill made pointless work anyway. */
.sc-cal{margin-top:12px;padding:16px;background:var(--rd-bg-2);
  -webkit-backdrop-filter:none;backdrop-filter:none}
.sc-cal-head{display:flex;align-items:center;gap:8px;margin-bottom:12px}
.sc-cal-head h3{flex:1;font-size:16px;font-weight:800;letter-spacing:-.02em;margin:0}
.sc-cal-nav{all:unset;box-sizing:border-box;cursor:pointer;width:32px;height:32px;border-radius:10px;display:grid;
  place-items:center;border:1px solid var(--hair);color:var(--fg-2);font-size:16px;line-height:1}
.sc-cal-nav:hover{background:rgba(255,255,255,.06);color:var(--fg)}
/* The week grid. One column per day, one row per 30 minutes, and the row
   heights are fixed (WK_SLOT_PX in the script must match .wk-cell height) so
   the body can be scrolled to a slot by arithmetic instead of measuring. */
.wk-dow{display:grid;grid-template-columns:64px repeat(7,minmax(0,1fr));border-bottom:1px solid var(--hair-2)}
.wk-dh{display:flex;flex-direction:column;align-items:center;padding:8px 0}
.wk-dh b{font-size:12px;font-weight:700;color:var(--fg-3);text-transform:uppercase;letter-spacing:.06em}
.wk-dh i{font-size:16px;font-weight:800;font-style:normal;color:var(--fg-2);line-height:1.3}
.wk-dh.is-today i{color:var(--acc)}
.wk-dh.is-today b{color:var(--acc)}
/* padding-top is not decoration: .wk-gut is shifted up 8px so each label
   sits ON its gridline, and without room above, the midnight label is
   shifted outside the scroll box and clipped in half. */
.wk-body{max-height:520px;overflow:auto;padding-top:8px}
.wk-row{display:grid;grid-template-columns:64px repeat(7,minmax(0,1fr))}
.wk-gut{font-size:12px;color:var(--fg-3);text-align:right;padding-right:8px;white-space:nowrap;
  transform:translateY(-8px)}
/* The half-hour line is quieter than the hour line, which is what makes the
   grid readable at a glance instead of 48 identical stripes. */
.wk-row.half .wk-gut{opacity:.45}
.wk-cell{height:28px;position:relative;cursor:pointer;min-width:0;
  border-top:1px solid var(--hair);border-left:1px solid var(--hair)}
.wk-row.half .wk-cell{border-top-color:rgba(255,255,255,.03)}
.wk-cell:hover{background:rgba(255,255,255,.05)}
.wk-cell.is-today{background:rgba(184,106,220,.05)}
.wk-cell.is-today:hover{background:rgba(184,106,220,.12)}
.wk-cell.is-over{background:rgba(184,106,220,.22)}
/* The affordance for the whole point of the grid: every empty slot is a
   place a clip can go, and nothing else on the card says so. */
.wk-cell.free:hover::after{content:'+';position:absolute;left:0;right:0;top:0;bottom:0;
  display:grid;place-items:center;font-size:14px;font-weight:800;color:var(--acc);opacity:.7}
.wk-cell .sc-chip{position:absolute;left:4px;right:4px;top:2px;bottom:2px;border-radius:8px}
.wk-n{position:absolute;right:4px;bottom:2px;font-size:12px;font-weight:800;color:var(--fg-3)}
.sc-chip{display:flex;align-items:center;gap:4px;padding:4px 8px;border-radius:8px;font-size:12px;line-height:1.2;
  background:rgba(255,255,255,.06);border:1px solid transparent;min-width:0;cursor:pointer;transition:background var(--dur-fast)}
.sc-chip:hover{background:rgba(255,255,255,.1)}
.sc-chip i{width:8px;height:8px;border-radius:99px;flex-shrink:0;background:var(--acc)}
.sc-chip.posted i{background:#5ce0a8}
.sc-chip.posted{opacity:.75}
.sc-chip.failed i,.sc-chip.missed i{background:#f7a745}
.sc-chip.posting i{animation:scPulse 1s infinite}
.sc-chip.due{border-color:rgba(184,106,220,.5)}
@keyframes scPulse{0%,100%{opacity:1}50%{opacity:.25}}
.sc-chip span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.sc-chip .t{color:var(--fg-3);flex-shrink:0}
@media(max-width:760px){
  /* The gutter shrinks and the chips lose their text, but the grid stays a
     grid: a week of half-hours collapsed into a list is the layout this
     replaced. */
  .wk-dow,.wk-row{grid-template-columns:32px repeat(7,minmax(0,1fr))}
  .wk-gut{font-size:12px;padding-right:4px}
  .wk-row.half .wk-gut{display:none}
  .sc-chip span,.sc-chip .t{display:none}
  .sc-chip{padding:4px}
}
/* Clicking an empty slot asks which exported clip goes there. Centred rather
   than anchored to the cell: a 28px cell has no room for a popover, and an
   anchored one near the right edge or the bottom of the scroll would need
   collision logic for nothing. */
.wk-pick-bg{position:fixed;inset:0;z-index:150;background:rgba(4,4,8,.72)}
.wk-pick{position:fixed;z-index:151;left:50%;top:50%;transform:translate(-50%,-50%);
  width:min(420px,92vw);max-height:80vh;overflow-y:auto;display:flex;flex-direction:column;gap:12px;padding:16px;
  border-radius:16px;border:1px solid var(--hair-2);background:rgba(16,14,22,.97);
  box-shadow:0 24px 64px -24px rgba(0,0,0,.8)}
.wk-pick.wide{width:min(560px,94vw)}
.tt-box{display:flex;flex-direction:column;gap:12px;padding:16px;border-radius:12px;border:1px solid var(--hair);background:rgba(255,255,255,.03)}
.tt-who{display:flex;align-items:center;gap:12px;font-size:14px}
.tt-who img{width:32px;height:32px;border-radius:50%;object-fit:cover}
.tt-who b{font-weight:700}
.tt-vid{width:100%;max-height:200px;background:#000;border-radius:8px;display:block}
.tt-f{display:flex;flex-direction:column;gap:8px}
.tt-l{font-size:12px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--fg-3)}
.tt-chk{display:flex;align-items:center;gap:8px;font-size:14px;cursor:pointer}
.tt-chk.off{opacity:.5;cursor:default}
.tt-chk small{font-size:12px;color:var(--fg-3)}
.tt-decl{font-size:12px;line-height:1.5;color:var(--fg-2)}
.tt-decl a{color:var(--acc)}
.wk-pick h4{font-size:16px;font-weight:800;letter-spacing:-.02em;margin:0}
.wk-pick .when{font-size:13px;color:var(--acc);font-weight:700}
.wk-pick-list{overflow:auto;display:flex;flex-direction:column;gap:4px}
.wk-pick-row{all:unset;box-sizing:border-box;cursor:pointer;display:flex;align-items:center;gap:8px;
  padding:8px;border-radius:12px;border:1px solid var(--hair);min-width:0}
.wk-pick-row:hover{background:rgba(255,255,255,.06);border-color:var(--acc)}
.wk-pick-row b{flex:1;min-width:0;font-size:13px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.wk-pick-row span{font-size:12px;color:var(--fg-3);flex-shrink:0}
.wk-pick-empty{font-size:13px;color:var(--fg-3);line-height:1.5}
.wk-pick-sub{font-size:13px;color:var(--fg-3);line-height:1.5}
/* The way in for a clip that never went through the editor. Above the tray
   rather than inside it: the tray hides itself when empty, and an empty
   queue is exactly when this button is needed. */
.sc-addrow{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-top:12px}
.sc-addrow .sc-sub{font-size:13px;color:var(--fg-3)}
.sc-state{font-size:12px;font-weight:800;color:var(--acc);flex-shrink:0}
.sc-state.failed,.sc-state.missed{color:#f7a745}
.sc-state.posted{color:#5ce0a8}
/* No backdrop blur on the scrim: the drawer holds a playing <video>, and a live
   blur layer beside a decoding video drops frames (test_player_smoothness). */
.sc-drawer-bg{position:fixed;inset:0;z-index:150;background:rgba(4,4,8,.72)}
.sc-drawer{position:fixed;top:0;right:0;bottom:0;z-index:151;width:min(460px,100%);display:flex;flex-direction:column;
  background:rgba(16,14,22,.97);border-left:1px solid var(--hair-2);box-shadow:-24px 0 64px -24px rgba(0,0,0,.8);
  animation:scSlide .2s ease-out}
@keyframes scSlide{from{transform:translateX(24px);opacity:0}to{transform:none;opacity:1}}
.sc-dr-head{display:flex;align-items:center;gap:8px;padding:16px;border-bottom:1px solid var(--hair)}
.sc-dr-head b{flex:1;min-width:0;font-size:14px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.sc-dr-body{flex:1;overflow:auto;padding:16px;display:flex;flex-direction:column;gap:12px}
.sc-dr-body video{width:100%;max-height:280px;border-radius:12px;background:#000;object-fit:contain}
.sc-dr-foot{padding:12px 16px;border-top:1px solid var(--hair);display:flex;gap:8px;flex-wrap:wrap}
.sc-dr-foot a{text-decoration:none}
.sc-lbl{font-size:12px;font-weight:700;color:var(--fg-3);text-transform:uppercase;letter-spacing:.06em}
.sc-pchips{display:flex;gap:8px;flex-wrap:wrap}
.sc-pchip{display:inline-flex;align-items:center;gap:8px;padding:8px 12px;border-radius:99px;border:1px solid var(--hair);
  background:rgba(255,255,255,.03);font-size:12px;font-weight:600;cursor:pointer;color:var(--fg-2);transition:border-color var(--dur-fast),background var(--dur-fast)}
.sc-pchip:hover{border-color:var(--hair-2)}
.sc-pchip.on{border-color:rgba(184,106,220,.55);background:var(--grad-soft);color:var(--fg)}
.sc-pchip small{font-size:11px;font-weight:800;letter-spacing:.06em;text-transform:uppercase;color:var(--acc)}
.sc-pchip:disabled{opacity:.5;cursor:default}
.sc-res{display:flex;flex-direction:column;gap:4px;font-size:12px}
.sc-res div{display:flex;gap:8px;align-items:flex-start}
.sc-res b{width:72px;flex-shrink:0}
.sc-res a{color:var(--acc)}
.sc-note{color:var(--fg-3)}
.sr-tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}
@media(max-width:620px){.sr-tiles{grid-template-columns:repeat(2,1fr)}}
.sr-tile{background:rgba(255,255,255,.04);border:1px solid var(--hair);
  border-radius:12px;padding:12px;text-align:center}
.sr-tile .k{font-size:12px;color:var(--fg-3);text-transform:uppercase;letter-spacing:.05em}
.sr-tile .v{font-size:24px;font-weight:800;letter-spacing:-.02em;margin-top:4px}
.sr-list{margin-top:8px;display:flex;flex-direction:column;gap:8px}
.sr-row{display:flex;align-items:center;gap:12px}
.sr-when{flex-shrink:0;width:104px;font-size:12px;color:var(--fg-3)}
.sr-bar{flex:1;height:8px;border-radius:99px;background:rgba(255,255,255,.07);overflow:hidden}
.sr-bar i{display:block;height:100%;background:var(--grad);border-radius:99px}
.sr-nums{flex-shrink:0;font-size:12px;color:var(--fg-2)}
.rd-lost{display:flex;align-items:center;gap:12px;padding:12px 16px;margin-bottom:12px;
  border-radius:14px;background:rgba(255,138,76,.09);border:1px solid rgba(255,138,76,.3)}
.rd-lost .ic{flex-shrink:0;color:#f7a745;display:grid;place-items:center}
.rd-lost .tx{flex:1;min-width:0;font-size:12px;line-height:1.5;color:var(--fg-2)}
.rd-lost .tx b{color:#f7a745}
.rd-lost-x{flex-shrink:0;background:none;border:0;color:var(--fg-3);font-size:24px;
  line-height:1;cursor:pointer;padding:0 4px;transition:color var(--dur-fast)}
.rd-lost-x:hover{color:var(--fg-1)}
/* The refusal notice is the same banner in red. A different colour because it
   is a different KIND of problem: the amber one is a limit the user can act on
   by upgrading or clearing, this one is a wall on the broadcaster's side that
   they cannot act on at all. Same shape so the X reads as the same control. */
.rd-refused{background:rgba(255,122,138,.08);border-color:rgba(255,122,138,.32)}
.rd-refused .ic,.rd-refused .tx b{color:#ff7a8a}
@media(max-width:640px){.rd-lost{flex-direction:column;align-items:flex-start}}
.rv{max-width:460px;width:100%;padding:24px 24px;border-radius:20px;
  display:flex;flex-direction:column;gap:12px}
.rv h3{font-size:17px;font-weight:800;margin:0}
.rv-sub{font-size:12px;color:var(--fg-3);margin:0;line-height:1.5}
.rv-stars{display:flex;gap:4px;margin:4px 0}
.rv-star{background:none;border:0;cursor:pointer;font-size:30px;line-height:1;
  padding:0 4px;color:rgba(255,255,255,.2);transition:color var(--dur-fast)}
.rv-star.on{color:#ffc25c}
.rv-quote{margin:0;padding:var(--s-3);border-radius:var(--s-3);border:1px solid var(--hair);
  background:rgba(255,255,255,.03);font-size:14px;line-height:1.5;color:var(--fg);white-space:pre-wrap}
.rv-actions{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-top:4px}
.rv-actions .rd-btn.grad{flex:1 1 120px;justify-content:center}
.rv-done{display:flex;flex-direction:column;align-items:center;gap:8px;
  padding:24px 0;color:var(--acc);text-align:center}
.ed-warn{font-size:12px;color:#f7a745;background:rgba(255,138,76,.1);
  border:1px solid rgba(255,138,76,.28);border-radius:10px;padding:8px 8px;line-height:1.4}
.rd-how{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
@media(max-width:760px){.rd-how{grid-template-columns:1fr}}
.rd-step{display:flex;gap:12px;align-items:flex-start;padding:12px 16px;border-radius:14px;
  background:rgba(255,255,255,.025);border:1px solid var(--hair)}
.rd-step .sn{flex-shrink:0;width:22px;height:22px;border-radius:7px;display:grid;place-items:center;
  background:var(--grad-soft);color:var(--acc);font-size:12px;font-weight:800}
.rd-step .st{font-size:12px;font-weight:700;display:flex;align-items:center;gap:4px;margin-bottom:4px}
.rd-step .sb{font-size:12px;color:var(--fg-3);line-height:1.5}
/* Clip Editor page, restyled to match Autopilot (2026-09-29): a centred column,
   a toolbar instead of a repeated heading, a real drop target, cards with a
   hover, and storage as its own strip. Same class names as before. */
.rd-settings.edp{max-width:1080px;gap:24px;padding-bottom:48px}
.edp-bar{display:flex;align-items:center;gap:16px;flex-wrap:wrap;margin-bottom:0;padding:16px 24px;border-radius:24px;
  border:1px solid var(--hair);background:linear-gradient(135deg,rgba(184,106,220,.10),rgba(255,255,255,.03))}
.edp-count{display:flex;align-items:center;gap:12px;min-width:0}
.edp-ic{width:40px;height:40px;border-radius:12px;display:grid;place-items:center;flex-shrink:0;background:var(--grad);color:#14021c}
.edp-count b{display:block;font-size:16px;font-weight:800;letter-spacing:-.01em}
.edp-count > div > span{display:block;font-size:12px;color:var(--fg-3);margin-top:4px}
.edp-tag{display:inline-block;margin-left:8px;padding:4px 8px;border-radius:99px;font-size:12px;font-weight:700;letter-spacing:.02em;
  background:var(--grad-soft);color:var(--fg)}
.edp-ql{font-size:12px;font-weight:700;letter-spacing:.06em;text-transform:uppercase}
.edp .rd-drop{padding:48px 24px;border-radius:24px;border:1px dashed rgba(196,137,228,.45);
  background:linear-gradient(180deg,rgba(184,106,220,.06),rgba(255,255,255,.015))}
.edp .rd-drop .di{width:64px;height:64px;border-radius:50%;margin:0 auto 16px;display:grid;place-items:center;
  background:var(--grad-soft);border:1px solid rgba(196,137,228,.4)}
.edp .rd-drop .dt{font-size:16px;font-weight:800;letter-spacing:-.01em}
.edp .rd-drop .ds{margin-top:4px}
.edp .rd-lib-grid{margin-top:0;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:16px}
.edp .rd-up{border-radius:16px;transition:border-color var(--dur-fast),transform var(--dur-fast)}
.edp .rd-up:hover{border-color:rgba(196,137,228,.45);transform:translateY(-2px)}
.edp .rd-up .ub{padding:16px}
.edp .rd-up .un{font-size:14px}
.edp .rd-lib-foot{margin-top:0;padding:12px 24px;border-radius:16px;border:1px solid var(--hair);background:rgba(255,255,255,.03)}
.edp .rd-lib-foot .rd-quota{max-width:none}
.edp .rd-lib-admin{margin-bottom:0;border-radius:12px}
.edp .rd-howbox{margin-bottom:0}
.edp .rd-step{border-radius:16px;padding:16px}
/* Clip Editor library: a header with two buttons, a drop strip, the clips. */
.rd-lib-head{flex-wrap:wrap}
.rd-lib-actions{margin-left:auto;display:flex;gap:8px;align-items:center}
.rd-lib-actions .rd-btn{display:inline-flex;align-items:center}
.rd-btn.on{background:rgba(184,106,220,.16);color:var(--acc)}
.rd-lib-admin{display:flex;align-items:center;gap:8px;font-size:12px;color:var(--pending);
  padding:8px 12px;border-radius:10px;border:1px solid rgba(255,138,76,.28);background:rgba(255,138,76,.08);
  margin-bottom:16px}
.rd-lib-admin code{font-family:monospace}
.rd-howbox{position:relative;margin-bottom:16px}
.rd-howbox-x{position:absolute;top:8px;right:8px;padding:4px 8px}
.rd-howbox .rd-step:last-child{padding-right:48px}
.rd-drop.slim{display:flex;align-items:center;justify-content:center;gap:12px;padding:12px 16px;
  border-radius:12px;text-align:left}
.edp .rd-drop.slim{padding:16px 24px;border-radius:16px}
.edp .rd-drop.slim .di{width:auto;height:auto;margin:0;border:0;background:none}
.rd-drop.slim .di{margin:0;display:flex}
.rd-drop.slim .dt{margin:0;font-size:12px}
.rd-drop.slim .ds{margin:0}
@media(max-width:760px){.rd-drop.slim{flex-wrap:wrap;gap:4px}.rd-drop.slim .di{display:none}}
.rd-lib-prog{margin-top:12px}
.rd-lib-grid{margin-top:16px;display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:12px}
.rd-lib-foot{margin-top:16px;display:flex;align-items:center;gap:12px;font-size:12px;color:var(--fg-3)}
.rd-lib-foot .rd-quota{flex:1;margin:0;max-width:240px}
.rd-picks{display:flex;gap:8px;flex-wrap:wrap}
.rd-pick{display:inline-flex;align-items:center;gap:8px;max-width:220px;padding:8px 12px;
  border-radius:99px;background:rgba(255,255,255,.05);border:1px solid var(--hair);
  color:var(--fg-2);font-size:12px;font-weight:600;cursor:pointer;transition:var(--dur-fast)}
.rd-pick:hover{background:var(--grad-soft);border-color:rgba(196,137,228,.4);color:#fff}
.rd-pick span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.rd-uprow{display:flex;align-items:center;gap:12px;padding:8px 0;border-bottom:1px solid var(--hair)}
.rd-uprow:last-child{border-bottom:none}
.rd-uprow .pb{flex:1;height:6px;border-radius:99px;background:rgba(255,255,255,.07);overflow:hidden}
.rd-uprow .pb i{display:block;height:100%;background:var(--grad);border-radius:99px;transition:transform var(--dur-slow) var(--ease)}
.rd-preset-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:12px}
.rd-preset{border-radius:14px;padding:16px;border:1px solid var(--hair);background:rgba(255,255,255,.02)}
.rd-preset .pn{font-weight:700;font-size:14px;text-transform:capitalize;display:flex;align-items:center;justify-content:space-between}
.rd-preset .pn .badge2{font-size:12px;font-weight:700;color:var(--acc);background:var(--grad-soft);padding:4px 8px;border-radius:99px}
.rd-preset .pr{display:flex;justify-content:space-between;font-size:12px;color:var(--fg-2);margin-top:8px}
.rd-preset .pr b{color:var(--fg);font-weight:700;font-variant-numeric:tabular-nums}
.rd-field{display:flex;align-items:center;justify-content:space-between;gap:16px;padding:12px 0;border-bottom:1px solid var(--hair)}
.rd-field:last-child{border-bottom:none;padding-bottom:0}
.rd-field:first-of-type{padding-top:0}
.rd-field .fl{font-size:12px;font-weight:500}
.rd-field .fd{font-size:12px;color:var(--fg-3);margin-top:4px}
/* NO backdrop-filter here, deliberately. This element covers the whole
   viewport, so a blur on it makes the browser re-blur everything behind it on
   every frame ANYTHING behind changes — and the nav logo (rdLogoGlow), the
   live dots (ping) and any spinner animate forever. Stack a decoding video on
   top of that and playback stutters. It only looked fine in fullscreen because
   the fullscreen element renders in the top layer, where none of this applies,
   which is exactly the shape of the bug that was reported.
   Measured on the real CSS: 50ms median frame with the blur, 16.7ms without.
   The dim is carried by a more opaque background instead. */
.rd-modal-bg{position:fixed;inset:0;background:rgba(5,4,8,.88);
  z-index:60;display:grid;place-items:center;padding:32px}
.rd-modal{width:min(900px,100%);max-height:90vh;border-radius:22px;overflow:hidden;display:flex;flex-direction:column;
  box-shadow:var(--shadow-card);background:rgba(16,14,22,.9);border:1px solid var(--hair-2)}
.rd-modal-media{position:relative;width:100%;padding-bottom:46%;flex-shrink:0}
.rd-modal-media .thumb{position:absolute;inset:0}
.rd-modal-media .thumb::after{content:'';position:absolute;inset:0;background:linear-gradient(180deg,transparent 50%,rgba(0,0,0,.6))}

/* ── While a clip player is open, the page stops maintaining blur layers ─────
   The rule above stripped the blur from the four things that sit ON or OVER
   the player, and that was only half of it: the page BEHIND a player is still
   being composited, and every backdrop-filter still on it is still being
   maintained, frame after frame, while the video decodes. Fullscreen is smooth
   because the browser stops painting the page underneath entirely — which is
   why the same clip judders windowed and does not in fullscreen, the second
   time that symptom has been reported.

   The modal scrim is 88% opaque and the editor scrim 86%, so none of this blur
   is meaningfully VISIBLE while a player is up. Dropping it costs nothing to
   look at and gives the frame budget back. It is scoped to
   `body.hz-player` — present only while a player is on screen — so ordinary
   browsing keeps the glass exactly as it was.

   MEASURED on the real page, canvas repainting every frame in the real modal,
   two passes each:
       nothing changed   45.6 fps   p95 33.4ms   29% of frames dropped
       nav blur off      58.3 fps   p95 16.8ms    2%
       header blur off   59.1 fps   p95 16.8ms    1%
       stat cards off    59.6 fps   p95 16.8ms    0%
       all of them off   59.6 fps   p95 16.8ms    0%
   Note what that says: removing ANY of them is most of the win, which is why
   picking a single culprit would have been the wrong reading. The page cannot
   afford to keep several blur layers alive next to a decoding video, so while
   one is playing it keeps none.

   ONE ENTRY PER BLURRING SELECTOR IN THIS STYLESHEET, and a test asserts that
   set equality rather than checking a hand-picked list. The last fix listed
   four selectors by hand and the test froze that list, so the five it had not
   thought of were never covered and the bug came back on every other screen.
   Add a backdrop-filter anywhere and that test fails until you have decided
   whether it may stay alive next to a decoding video. */
body.hz-player .glass,          /* every panel: cards, stat tiles, .tw-box    */
body.hz-player .rd-header,
body.hz-player .rd-nav,
body.hz-player .rd-navscrim,
body.hz-player .rd-toast,
body.hz-player .rd-undo,
/* One per card, so this is 40 blur layers on a full queue and 200 on a Pro
   one. At 40 clips the measurement above already reached 0% dropped without
   touching them, so they are not what was breaking playback — they are here
   because a page that has stopped keeping blur layers should not keep forty of
   them, and behind an 88%-opaque scrim not one is visible. */
body.hz-player .rd-play .ring,
body.hz-player .rd-tw .tw-play,
/* .ed-bg WRAPS the editor/import player rather than sitting behind it, which is
   the worse case: an ancestor blur re-rasterises the subtree it contains. */
body.hz-player .ed-bg{-webkit-backdrop-filter:none;backdrop-filter:none}
.rd-modal-close{position:absolute;top:14px;right:14px;width:36px;height:36px;border-radius:50%;border:none;
  /* Sits ON the player, so a blur here re-blurs that patch of video every
     frame it decodes. Opaque background instead — same look, no per-frame work. */
  background:rgba(10,8,14,.86);color:#fff;display:grid;place-items:center;z-index:2}
.rd-modal-close:hover{background:rgba(10,8,14,.85)}
.rd-modal-play{position:absolute;inset:0;display:grid;place-items:center}
.rd-modal-play .ring{width:76px;height:76px;border-radius:50%;display:grid;place-items:center;padding-left:4px;background:var(--grad);color:#fff;box-shadow:var(--glow)}
.rd-modal-body{padding:16px 24px;overflow-y:auto}
.rd-modal-head{display:flex;align-items:center;gap:12px}
.rd-modal-head .av{width:40px;height:40px;border-radius:12px;background:var(--grad);display:grid;place-items:center;font-weight:800;color:#1a0322}
.rd-modal-head h3{font-size:17px;font-weight:700;letter-spacing:-.02em}
.rd-modal-head .mt{font-size:12px;color:var(--fg-2);margin-top:4px}
.rd-modal-grid{display:grid;grid-template-columns:1fr 1fr;gap:24px;margin-top:16px}
.rd-sigbar{margin-bottom:12px}
.rd-sigbar .sh{display:flex;justify-content:space-between;font-size:12px;margin-bottom:4px}
.rd-sigbar .sh .sk{color:var(--fg-2)}
.rd-sigbar .sh .sv{font-weight:700;font-variant-numeric:tabular-nums}
.rd-sigbar .st{height:7px;border-radius:99px;background:rgba(255,255,255,.07);overflow:hidden}
.rd-sigbar .sf{height:100%;border-radius:99px;background:var(--grad)}
.rd-modal-actions{display:flex;gap:8px;margin-top:8px}
.rd-modal-actions .rd-btn{flex:1}
.rd-meta-row{display:flex;justify-content:space-between;font-size:12px;padding:8px 0;border-bottom:1px solid var(--hair)}
.rd-meta-row:last-child{border-bottom:none}
.rd-meta-row .mk{color:var(--fg-2)}
.rd-meta-row .mv{font-weight:600}
@media(max-width:900px){
  .apx-cols{grid-template-columns:minmax(0,1fr)}.apx-hero-tx h2{font-size:20px}.apx-flow{gap:8px}.apx-step{padding:12px 8px}
  .rd-body{grid-template-columns:1fr;grid-template-rows:auto 1fr}
  .rd-col{max-height:300px}
  /* Stacked, so it is now TALLER than the window rather than two columns that
     each scroll on their own. Without a scroller of its own the bottom of this
     screen was simply unreachable between 701px and 900px wide — the band
     between the desktop layout and the page-scroll mobile mode, which nothing
     had ever been checked at. Measured before the frame fix and after it: the
     last control sat 7802px down a 900px window either way, so this is its own
     bug rather than a consequence of that one. */
  .rd-streams-layout{grid-template-columns:1fr;overflow-y:auto}
  .rd-metrics{grid-template-columns:repeat(2,1fr)}
  .rd-modal-grid{grid-template-columns:1fr}
}
@media(max-width:700px){
  /* Scrollable instead of fixed-height */
  body{overflow:auto}
  .rd-app{grid-template-columns:1fr;height:auto;min-height:100dvh;
    grid-template-rows:auto}
  .rd-frame{min-height:0;overflow:visible}
  /* No bottom bar to clear anymore — content runs to the bottom of the screen. */
  .rd-screen{overflow:visible;padding-bottom:16px}
  .rd-navscrim{display:block}

  /* Vertical nav → slide-out drawer. The old bottom tab bar cost 58px of
     every screen and squeezed 9 tabs into it; the drawer gives the content
     the full viewport and each destination a full-width row. */
  .rd-nav{position:fixed;top:0;bottom:0;left:0;z-index:60;width:268px;max-width:82vw;
    flex-direction:column;align-items:stretch;gap:4px;padding:16px 12px calc(18px + env(safe-area-inset-bottom));
    border-right:1px solid var(--hair);border-top:none;overflow-y:auto;
    background:#0c0c12;
    transform:translateX(-102%);transition:transform var(--dur-slow) var(--ease);
    box-shadow:0 0 40px rgba(0,0,0,.6)}
  .rd-nav.open{transform:translateX(0)}
  .rd-nav .logo{display:flex;justify-content:center;margin-bottom:12px}
  .rd-nav .sp{flex:1;display:block;min-height:10px}
  .rd-navitem{width:auto;height:auto;min-height:48px;flex-direction:row;justify-content:flex-start;
    align-items:center;gap:12px;padding:0 12px;border-radius:12px;font-size:14px;font-weight:600;text-align:left}
  /* Badge is first in DOM (absolute on desktop); in the row layout it belongs
     at the end — order:3 keeps it there instead of shoving the icon/label right. */
  .rd-navitem .navbadge{position:static;order:3;margin-left:auto}
  /* Scrim: tap anywhere off the drawer to dismiss. */
  .rd-navscrim{position:fixed;inset:0;z-index:59;background:rgba(0,0,0,.55);
    opacity:0;pointer-events:none;transition:opacity var(--dur-slow) ease;-webkit-backdrop-filter:blur(2px);backdrop-filter:blur(2px)}
  .rd-navscrim.open{opacity:1;pointer-events:auto}
  .rd-menubtn{display:inline-flex;align-items:center;justify-content:center;width:38px;height:38px;
    flex-shrink:0;border-radius:11px;background:rgba(255,255,255,.06);border:1px solid var(--hair);
    color:var(--fg);cursor:pointer}

  /* Page-scroll mode: the frame stops constraining height at all, so the
     screen must not try to fill it. */
  .rd-frame > .rd-screen{flex:0 0 auto}

  /* Header */
  .rd-header{padding:0 12px;gap:8px;height:56px}
  .rd-menubtn{display:inline-flex}
  .rd-header .htitle{font-size:14px}
  .rd-header .hsub{display:none}
  .rd-header .rd-live{display:none}

  /* Review screen */
  .rd-body{grid-template-columns:1fr;padding:12px;gap:12px;overflow:visible}
  .rd-col{max-height:none}
  .rd-main{gap:12px;overflow:visible}
  .rd-toolbar{flex-wrap:wrap;gap:8px}
  .rd-filters{margin-left:0;width:100%;justify-content:space-between}
  .rd-filter{flex:1;text-align:center;padding:8px 4px}
  .rd-grid{grid-template-columns:1fr;padding-right:0;overflow:visible}
  .rd-clip{height:auto}

  /* Streams screen */
  .rd-streams-layout{grid-template-columns:1fr;padding:12px;gap:12px;overflow:visible}
  .rd-chanlist{overflow-y:visible;max-height:none}
  .rd-detail{overflow-y:visible}
  .rd-metrics{grid-template-columns:repeat(2,1fr);gap:8px}
  .rd-weight .wl{width:90px;font-size:12px}

  /* Settings */
  .rd-scroll{padding:12px}
  .rd-settings{gap:12px}
  .rd-preset-grid{grid-template-columns:1fr;gap:8px}
  .rd-card{padding:16px}

  /* Modal: full-screen sheet */
  .rd-modal-bg{padding:0;align-items:flex-end}
  .rd-modal{width:100%;max-height:92dvh;border-radius:22px 22px 0 0;overflow:hidden}
  .rd-modal-media{padding-bottom:56.25%}
  .rd-modal-body{flex:1;min-height:0;overflow-y:auto;padding:12px 16px}
  .rd-modal-grid{grid-template-columns:1fr;gap:16px}
  .rd-modal-actions{flex-wrap:wrap}

  /* Header: hide username text, just show avatar on narrow screens */
  .rd-user-chip .uc-name{display:none}
  .rd-user-chip{padding:4px;gap:0}

  /* Toast: no bottom bar to sit above now. A rounded box, not a pill: a
     pill radius on a message that wraps to several lines drew a circle
     (seen 2026-11-19 with the pause notes). One line still reads as a pill. */
  .rd-toast{bottom:20px;font-size:12px;padding:8px 16px;max-width:90vw;text-align:center;border-radius:var(--r-lg)}
}
/* ═══ Aurora v2 — pure-CSS visual layer. Appended last so it wins at equal
   specificity; NO markup/logic depends on it. Theme-aware: every accent is
   derived from var(--acc)/var(--acc-2) via color-mix, so the (gated) kick
   theme keeps working. Wrapped fallbacks degrade to the original look. ═══ */
.rd-app::before{content:'';position:fixed;inset:0;z-index:-2;
  background:
    radial-gradient(1050px 560px at 15% -10%,rgba(184,106,220,.26),transparent 62%),
    radial-gradient(860px 500px at 94% 2%,rgba(249,67,255,.16),transparent 58%),
    radial-gradient(940px 720px at 55% 116%,rgba(124,107,255,.16),transparent 62%),
    var(--rd-bg)}
.rd-app::after{content:'';position:fixed;inset:0;z-index:-1;pointer-events:none;
  background-image:radial-gradient(rgba(255,255,255,.045) 1px,transparent 1px);
  background-size:26px 26px;
  -webkit-mask-image:radial-gradient(1000px 640px at 50% 0%,#000 20%,transparent 78%);
  mask-image:radial-gradient(1000px 640px at 50% 0%,#000 20%,transparent 78%)}
@supports (background:linear-gradient(#000,#000) padding-box) and (color:color-mix(in srgb,#000 50%,#fff)){
  .glass{border-color:transparent;
    background:linear-gradient(var(--panel),var(--panel)) padding-box,
      linear-gradient(165deg,color-mix(in srgb,var(--acc-2) 34%,transparent),
        rgba(255,255,255,.075) 30%,rgba(255,255,255,.06) 66%,
        color-mix(in srgb,var(--acc) 26%,transparent)) border-box;
    box-shadow:0 18px 44px -22px rgba(0,0,0,.6)}
  /* THE CALENDAR OPTS OUT, and it has to be done here rather than only at
     .sc-cal: this block redefines .glass further down the stylesheet, so an
     earlier .sc-cal rule loses on source order however opaque it is. What it
     is opting out of is a gradient BORDER (165deg, magenta through white to
     purple) plus a fill of --panel at .035 alpha that lets .rd-app's radials
     through. On a small card that is a rim light; wrapped around a 650px
     grid of times it is the aura the owner asked to be rid of. */
  .sc-cal{border-color:var(--hair);background:var(--rd-bg-2);box-shadow:none}
  .rd-modal{border-color:transparent;
    background:linear-gradient(rgba(16,14,22,.94),rgba(16,14,22,.94)) padding-box,
      linear-gradient(165deg,color-mix(in srgb,var(--acc-2) 45%,transparent),
        rgba(255,255,255,.1) 34%,rgba(255,255,255,.08) 64%,
        color-mix(in srgb,var(--acc) 34%,transparent)) border-box}
  .rd-toast{border-color:transparent;
    background:linear-gradient(rgba(18,14,24,.88),rgba(18,14,24,.88)) padding-box,
      linear-gradient(120deg,color-mix(in srgb,var(--acc-2) 55%,transparent),
        rgba(255,255,255,.14),color-mix(in srgb,var(--acc) 45%,transparent)) border-box}
  .rd-navitem.active::before{border-color:transparent;
    background:linear-gradient(135deg,color-mix(in srgb,var(--acc-2) 16%,transparent),
        color-mix(in srgb,var(--acc) 11%,transparent)) padding-box,
      linear-gradient(150deg,color-mix(in srgb,var(--acc) 55%,transparent),
        rgba(255,255,255,.1) 45%,color-mix(in srgb,var(--acc-2) 40%,transparent)) border-box}
}
.rd-btn.grad{position:relative;overflow:hidden}
.rd-btn.grad::after{content:'';position:absolute;top:0;left:-80%;width:50%;height:100%;
  background:linear-gradient(100deg,transparent,rgba(255,255,255,.34),transparent);
  transform:skewX(-20deg);transition:transform var(--dur-slow) var(--ease)}
.rd-btn.grad:hover::after{left:135%}
.rd-clip:hover{box-shadow:0 26px 54px -20px rgba(0,0,0,.72),
  0 0 44px -16px color-mix(in srgb,var(--acc-2) 55%,transparent)}
.rd-chan.active,.rd-stream:hover{box-shadow:0 0 30px -14px color-mix(in srgb,var(--acc-2) 45%,transparent)}
.rd-header{background:linear-gradient(180deg,rgba(12,11,17,.72),rgba(10,10,14,.5))}
.rd-nav{background:linear-gradient(180deg,rgba(13,12,19,.66),rgba(10,10,14,.44))}
.rd-navitem.active .ic{filter:drop-shadow(0 0 9px color-mix(in srgb,var(--acc) 75%,transparent))}
::-webkit-scrollbar-thumb{background:color-mix(in srgb,var(--acc-2) 26%,rgba(255,255,255,.08));
  border-radius:99px;border:2px solid transparent;background-clip:padding-box}
::-webkit-scrollbar-thumb:hover{background:color-mix(in srgb,var(--acc-2) 44%,rgba(255,255,255,.1));background-clip:padding-box}
@media(prefers-reduced-motion:no-preference){
  .rd-nav .logo img{animation:rdLogoGlow 4.5s ease-in-out infinite alternate}
  @keyframes rdLogoGlow{from{filter:drop-shadow(0 0 9px rgba(196,137,228,.4))}
    to{filter:drop-shadow(0 0 17px rgba(196,137,228,.75))}}
  .rd-screen{animation:rdScreenIn var(--dur-slow) var(--ease)}
  @keyframes rdScreenIn{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
  /* REMOVED: a staggered fade-up on the first six clip cards, 400ms with
     delays out to 250ms. Decoration removed for this phase, and the reason is
     what the screen is FOR: Clip Review is a work surface where you approve
     and reject in a run, and the grid re-renders on every decision. The
     stagger therefore did not play once on arrival — it replayed on every
     click, so the cards nearest the one you just acted on slid up again while
     you were reaching for the next. An entrance that repeats is not an
     entrance, it is a flinch.

     .rd-screen keeps its entrance: a screen is entered once per navigation,
     which is the case the animation was written for. */
}
@media(max-width:700px){
  /* Cull panel: fixed bottom sheet above nav bar so it can't overflow the right edge */
  .cull-panel{position:fixed;bottom:66px;left:10px;right:10px;width:auto;top:auto;z-index:50}

  /* ── Mobile usability pass ──
     Root cause of the old jank: several rows had an unshrinkable min-content
     width (~439px) — header title+switch+live+avatar on one nowrap line, stat
     tiles with nowrap labels, the toolbar — so the whole app laid out wider
     than the phone and taps landed off-target. Kill each constraint. */
  html,body{overflow-x:hidden}
  /* Collapse the desktop sidebar track (the nav is a fixed bottom bar here) and
     break min-content propagation: 1fr means minmax(auto,1fr), and 'auto' lets
     any deep unwrappable row push the whole app wider than the phone. */
  .rd-app{grid-template-columns:minmax(0,1fr)}
  .rd-body{grid-template-columns:minmax(0,1fr)}
  .rd-streams-layout{grid-template-columns:minmax(0,1fr)}
  .rd-frame,.rd-screen,.rd-main,.rd-col,.rd-rail{min-width:0}
  .rd-header{flex-wrap:wrap;height:auto;min-height:0;padding:8px 12px;gap:8px 8px}
  .rd-header>*{min-width:0}
  .rd-header .htitle{font-size:16px}
  .rd-header .hsub{display:none}
  .plat-sw-btn{padding:8px 12px;font-size:12px}
  .rd-live{font-size:12px;padding:4px 8px}
  .rd-toolbar{flex-wrap:wrap;gap:8px}
  .rd-addrow{flex-wrap:wrap}
  .rd-addrow .rd-input{flex:1 1 100%}
  .rd-addrow .rd-suggwrap{flex:1 1 100%}
  .rd-addrow .rd-select{flex:1}
  .rd-grid{grid-template-columns:1fr}
  /* The bottom nav is gone (drawer now), so scrolling content keeps only a
     small breathing gap instead of reserving a whole tab bar's height. */
  .rd-body,.rd-scroll,.rd-streams-layout{padding-bottom:16px}
  .rd-detail,.rd-chanlist{padding-bottom:16px}
  /* Opaque drawer: the aurora layer above gives .rd-nav a translucent
     gradient, which would let page content read through a panel that now
     floats OVER the content instead of sitting beside it. */
  .rd-nav{background:#0c0c12}
  /* First-run welcome card: phone-comfortable padding */
  .wm-card{padding:24px 16px !important;border-radius:18px !important}
  /* Toolbars: the two filter groups (status + sort) must wrap, not push wide */
  .rd-toolbar>div{flex-wrap:wrap;min-width:0}
  .rd-filters{width:auto;max-width:100%;flex-wrap:wrap}
  .rd-filter{flex:1 1 auto}
  .rd-section-title{flex-wrap:wrap}
  /* Clip cards: a long channel name must truncate, not shove the status pill out */
  .rd-clip-head{min-width:0}
  .rd-clip-ch{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  /* Stream detail header: long channel names wrap; Force clip stays on screen */
  .rd-detail-head{flex-wrap:wrap}
  .rd-detail-head>div{min-width:0}
  .rd-detail-head h2{font-size:17px;word-break:break-word}
}
/* THE BELL MADE THE PHONE HEADER ONE BUTTON TOO LONG (2026-10-14). Measured in
   Chromium: with it, the row above wrapped at 360-390px and left the account
   avatar alone on a second line (header 58px -> 106px on every screen). So on
   a phone the row never wraps: the buttons keep their size, a little spacing
   comes out, and the page TITLE is the one thing that gives way, with an
   ellipsis. Measured after: 58px and no sideways scroll from 320 to 700px;
   "Clip Review" whole from 360px up. After the block above, which it must
   beat at equal specificity. */
@media(max-width:700px){
  .rd-header{flex-wrap:nowrap;gap:4px}
  .rd-header .spacer{display:none}
  .rd-header .plat-switch{margin-left:auto}
  .rd-header .plat-sw-btn{padding:8px}
  .rd-header .rd-bell{width:34px;height:34px}
  .rd-header>div:not([class]){flex:0 1 auto}
  .rd-header .htitle{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .rd-header .rd-menubtn,.rd-header .plat-switch,.rd-header .rd-inbox,.rd-header .rd-user-chip,.rd-header .rd-hours{flex-shrink:0}
}
/* A screen that crashed (ErrorBoundary): what happened and a way out, in
   place of a blank page. Tokens from :root, so the whole-app fallback, which
   renders outside .rd-app, looks the same. */
.rd-crash{max-width:440px;width:calc(100% - 32px);box-sizing:border-box;margin:48px auto;padding:24px;
  border-radius:14px;background:var(--rd-bg-2);
  border:1px solid rgba(255,255,255,.08);color:var(--fg);text-align:center}
.rd-crash h3{margin:0 0 8px;font-size:17px}
.rd-crash p{margin:0 0 16px;color:var(--fg-2);font-size:13px;line-height:1.5}
.rd-crash-row{display:flex;gap:8px;justify-content:center;flex-wrap:wrap}
</style>
</head>
<body>
<div id="root"></div>
<script>
/* ── Crash reports ────────────────────────────────────────────────────────────
   Uncaught errors, unhandled rejections and a screen the ErrorBoundary caught
   go to POST /client-error (api.py), which logs them as client_error. Before
   this, a page that broke on someone's phone left nothing on our side at all
   (luclips, 2026-10-21). A plain script ahead of React and Babel, so even a
   page that never starts (a syntax error white-screens the whole app) says
   why. At most 8 a page, each message once, and nothing for what the page
   cannot act on: a dropped network (every deploy restarts the server under
   every open tab), a cross-origin "Script error.", the ResizeObserver loop
   warning, or a reply that was not JSON because the server was restarting. */
(function(){
  var sent = {}, count = 0;
  var NOISE = /ResizeObserver loop|Failed to fetch|Load failed|NetworkError|network connection was lost|AbortError|operation was aborted|not valid JSON|Unexpected token|JSON.parse|did not match the expected pattern/i;
  window.hzReport = function(kind, message, stack, where){
    try {
      var m = String(message || '').slice(0, 300);
      if (!m || m.indexOf('Script error') === 0 || NOISE.test(m) || count >= 8) return;
      var key = kind + '|' + m;
      if (sent[key]) return;
      sent[key] = 1; count++;
      fetch('/client-error', {method: 'POST', keepalive: true,
        headers: {'Content-Type': 'application/json', 'Accept': 'application/json'},
        body: JSON.stringify({kind: kind, message: m, stack: String(stack || '').slice(0, 1500),
                              where: String(where || window.hzWhere || '').slice(0, 40)})
      }).catch(function(){});
    } catch (e) {}
  };
  window.addEventListener('error', function(e){
    window.hzReport('error', e && e.message, e && e.error && e.error.stack);
  });
  window.addEventListener('unhandledrejection', function(e){
    var r = e && e.reason;
    window.hzReport('rejection', (r && r.message) || String(r), r && r.stack);
  });
})();
</script>
<script src="https://unpkg.com/react@18.3.1/umd/react.production.min.js" crossorigin="anonymous" integrity="sha384-DGyLxAyjq0f9SPpVevD6IgztCFlnMF6oW/XQGmfe+IsZ8TqEiDrcHkMLKI6fiB/Z"></script>
<script src="https://unpkg.com/react-dom@18.3.1/umd/react-dom.production.min.js" crossorigin="anonymous" integrity="sha384-gTGxhz21lVGYNMcdJOyq01Edg0jhn/c22nsx0kyqP0TxaV5WVdsSH1fSDUf5YJj1"></script>
<script src="https://unpkg.com/@babel/standalone@7.29.0/babel.min.js" crossorigin="anonymous" integrity="sha384-m08KidiNqLdpJqLq95G/LEi8Qvjl/xUYll3QILypMoQ65QorJ9Lvtp2RXYGBFj1y"></script>
<script src="/static/vendor/mp4-muxer.js"></script>
<script src="/static/vendor/webm-muxer.js"></script>
<script type="text/babel">
const { useState, useEffect, useRef, useCallback } = React;

// ── An expired session must SAY so ──────────────────────────────────────────
//
// This tab stays open for hours while streams run, and the session behind it
// can lapse while it does. Until this existed, that failed in silence: every
// poll was answered with the HTML sign-in page, each fetch tried to parse it
// as JSON, threw, and was swallowed by the .catch() that every call site has.
// The screen simply stopped updating, with nothing on it saying why, and the
// only way out was for the user to guess and reload.
//
// The server now answers a script with 401 instead of a page (_is_api_request
// in api.py). This is the other half: turn that into the one thing that can
// actually help, which is sending them to sign in again.
//
// WRAPPED HERE RATHER THAN AT 44 CALL SITES so a call added later cannot
// forget it, and so the Accept header goes out on every request — that header
// is what gets a 401 rather than a redirect from a browser too old to send
// Sec-Fetch-Dest, which would otherwise still be silently parsing HTML.
(function(){
  const real = window.fetch;
  let leaving = false;
  window.fetch = function(input, init){
    const url = (typeof input === 'string') ? input : (input && input.url) || '';
    // Same-origin API calls only. An absolute URL is somebody else's server and
    // none of this applies to it.
    const ours = url.charAt(0) === '/';
    if (ours) {
      init = Object.assign({}, init);
      const h = new Headers((init && init.headers) || (typeof input === 'object' && input.headers) || {});
      if (!h.has('Accept')) h.set('Accept', 'application/json');
      init.headers = h;
    }
    return real.call(this, input, init).then(function(res){
      if (ours && res.status === 401 && !leaving) {
        // Once. Several polls can land at the same moment and every one of
        // them is a 401; without the guard they fight over the location.
        leaving = true;
        window.location.href = '/login';
      }
      return res;
    });
  };
})();

// ONE name per signal, for the whole app. There were two of these tables — the
// clip modal called KEYWORD "Keyword hits" and the streams screen called the
// same signal "Keyword", so the product had two names for one thing depending
// on which screen you were standing on. It mirrors SIGNAL_LABELS in
// src/trigger/signals.py, and a test fails if the two ever disagree.
//
// Screens still choose WHICH signals they list — the modal shows the four the
// formula scores on, the streams panel shows every weight the learner has
// touched. They just no longer choose what those signals are called.
const SIGNAL_LABELS = {
  CHAT_VELOCITY:     'Chat velocity',
  KEYWORD:           'Keyword hits',
  SENTIMENT:         'Sentiment',
  AUDIO_SPIKE:       'Audio spike',
  MANUAL:            'Manual',
  VIEWER_SPIKE:      'Viewer spike',
  SILENCE_BURST:     'Silence burst',
  EMOTE_HOMOGENEITY: 'Emote wall',
};
const signalLabel = k => SIGNAL_LABELS[k] || k;

// ── Clip ordering, once, for every screen that shows clip cards ─────────────
//
// Clip Review and Clip Library render the SAME cards from the same store, and
// they had drifted: Review got a sort menu and a styled streamer picker, while
// the Library still had a bare <select> and no way to order anything at all.
// Two screens showing one set of clips, one of which could not be sorted.
//
// So the keys, the comparator and the direction wording live here and both
// screens use them. Each screen still decides WHICH sorts it offers and what it
// defaults to — the Library leads with "Date approved" because it is the record
// of what you decided to keep, Review leads with "Date added" because it is a
// queue — but neither owns a private copy of how sorting works.
const CLIP_SORTS = {
  newest:   {l:'Date added',    date:true,  k: c => c.created_at || 0},
  // approved_at only exists from the day it shipped; older clips fall back to
  // capture time, which leaves their relative order unchanged.
  approved: {l:'Date approved', date:true,  k: c => c.approved_at || c.created_at || 0},
  // Every key coalesces to 0. A clip captured before a field existed has no
  // value for it and must sort to the bottom rather than making the comparator
  // return NaN — which sorts nothing at all, silently.
  trigger:  {l:'Trigger score', date:false, k: c => c.trigger_score || 0},
  virality: {l:'Virality',      date:false, k: c => c.virality_score || 0},
  length:   {l:'Clip length',   date:false, dir:['Longest first','Shortest first'],
             k: c => c.duration_seconds || 0},
  // TEXT, not a number. The comparator subtracts, and subtracting two strings
  // is NaN — which sorts nothing and looks like the control is broken rather
  // than like a bug. `text` is what routes it to localeCompare.
  channel:  {l:'Streamer name', date:false, text:true,
             k: c => (c.channel || '').toLowerCase()},
  // 'AUDIENCE SIGNAL', NOT 'CLIPPERS'. This is clipper_count, and the card and
  // the detail panel have deliberately called it Audience signal (Detected /
  // Strong / Very strong) since it shipped — because the raw number names
  // OTHER PEOPLE'S actions, and a reviewer who has never read an API doc has
  // no idea what one of them is. Putting the raw word in this menu walked back
  // into exactly that, and told the reader something about where the moment
  // came from that the rest of the UI had settled on not saying. The menu uses
  // the words already printed on the card.
  //
  // ONLY EXISTS ON A HIGHLIGHT. An ordinary clip carries no audience signal —
  // not a zero, NONE — so `only` sinks the clips the measure cannot describe
  // rather than ranking them worst on it. Same reasoning the grouping below
  // applies to trigger_score, and the same mistake the old "0% trigger" badge
  // made.
  //
  // A VIEW-COUNT SORT WAS OFFERED HERE AND IS GONE. Nothing on the card or in
  // the detail panel shows that number, so it ordered by something the reader
  // cannot see — and naming it after Twitch said the clip already existed
  // there before they kept it.
  audience: {l:'Audience signal', date:false, only:true,
             // The detail panel grades this Detected / Strong / Very strong,
             // so the direction says strongest, not "high".
             dir:['Strongest first','Weakest first'],
             k: c => c.clipper_count || 0},
};

// WHAT a clip is, as a filter. Asked for directly: highlights became their own
// kind of thing and there was no way to look at just them, or just the ones the
// formula caught.
// Named for the badge on the card, which is the only thing the reader has to
// go on. A clip is either marked "Highlight" or it is not; "Detected only" was
// our word for the other half and appears nowhere they can see it.
const CLIP_KINDS = [
  {v:'all',       l:'All clips'},
  {v:'highlight', l:'Highlights only'},
  {v:'detected',  l:'Everything else'},
];

// HOW the queue is ordered, and the reason this control exists at all.
//
// The queue lifts highlights above everything else on every sort. That is the
// right default — they are the ones worth looking at first — but it is applied
// BEFORE the sort key, so it silently overrides it: asking for date order and
// getting every highlight first is not date order. There was no way to see the
// queue in one true sequence. "Strict order" turns the grouping off and sorts
// by exactly what was asked for, nothing else.
// "Strict order" describes the comparator, not what the reader gets. What they
// get is a list running straight down in whatever they sorted by, with the
// highlights left wherever they fall.
const CLIP_GROUPS = [
  {v:'highlights', l:'Highlights first'},
  {v:'strict',     l:'Straight down the list'},
  // Two lists, each with its own sort. 'Highlights first' groups them but ONE
  // key still governs both, so there was no way to order highlights by how
  // strong the signal was while ordering the rest by score. This splits the
  // queue in two and gives each half its own control.
  {v:'split',      l:'Sorted separately'},
];

// Both screens narrow the same way, so neither owns a private copy of it.
function filterClips(list, chan, kind) {
  return list.filter(c =>
    (chan === 'all' || c.channel === chan) &&
    (kind === 'all' || (kind === 'highlight') === !!c.suggested));
}

// `queueMode` means "this screen is the review queue, so group it" — Review
// passes true, the Library false. It was called `pendingFirst` when status was
// the only grouping; crowd suggestions added a second one, and a name promising
// exactly one of them would have been the misleading half of the truth.
function sortClips(list, sortBy, sortDir, group) {
  const s = CLIP_SORTS[sortBy] || CLIP_SORTS.newest;
  // `group` replaced a queueMode boolean. The Library passed false and Review
  // passed true, which left no way to express the third state the user asked
  // for: this IS the queue, and I still want one unbroken order.
  const queueMode = group === 'highlights';
  return [...list].sort((a,b)=>{
    // Pending first, but ONLY on a date sort, and only where the caller asked
    // for it. That grouping is what makes Review a queue rather than a gallery;
    // applying it to an explicit score sort would defeat the request, because
    // asking for the highest trigger score and getting a wall of already-
    // approved clips above a 95 is not sorting by trigger score.
    if(queueMode && s.date){
      const sp={pending:0,approved:1,rejected:2};
      if(sp[a.status]!==sp[b.status]) return sp[a.status]-sp[b.status];
    }
    // SUGGESTIONS LEAD THE QUEUE ON EVERY SORT, not only the date ones.
    //
    // They used to be confined to date sorts, on the reasoning that a
    // suggestion carries trigger_score 0 and pinning it above a 95 would be
    // answering a different question than the one asked. That reasoning had
    // the wrong premise: a suggestion is UNSCORED, not scored zero. Sorting it
    // to the bottom of "highest trigger score" states, falsely, that the
    // detector looked at it and rated it worst — the same mistake the "0%
    // trigger" badge made on the card, and it buried the clips a human framed
    // underneath every mediocre one the formula produced.
    //
    // So they lead, and the rest of the list still sorts exactly as asked.
    // Still INSIDE the status band above: an already-approved suggestion must
    // never outrank a clip still waiting on a decision, which is the one thing
    // the queue ordering exists to prevent.
    if(queueMode){
      const sg = c => c.suggested ? 0 : 1;
      if(sg(a)!==sg(b)) return sg(a)-sg(b);
    }
    // A measure that does not apply to this clip sinks it, in BOTH directions:
    // "fewest clippers first" must not answer with a wall of clips that were
    // never crowd-clipped at all.
    if(s.only){
      const ap = c => c.suggested ? 0 : 1;
      if(ap(a)!==ap(b)) return ap(a)-ap(b);
    }
    const d = s.text ? String(s.k(a)).localeCompare(String(s.k(b)))
                     : s.k(a) - s.k(b);
    if(d) return sortDir === 'asc' ? d : -d;
    // Ties are common — virality is banded and a quiet stream produces runs of
    // identical trigger scores. Newest inside a tie keeps the order stable.
    return (b.created_at||0) - (a.created_at||0);
  });
}

// The direction control says what it will DO, in the words that fit the field.
// "Ascending" on a date column is a small riddle; "Oldest first" is not.
function dirLabelFor(sortBy, sortDir) {
  const s = CLIP_SORTS[sortBy] || CLIP_SORTS.newest;
  // An explicit pair wins. "High to low" is true of every number and tells the
  // reader nothing about THIS one: a length sorted high-to-low is longest
  // first, and the words they can act on are the ones that say so.
  if(s.dir) return sortDir === 'desc' ? s.dir[0] : s.dir[1];
  if(s.text) return sortDir === 'desc' ? 'Z to A' : 'A to Z';
  return s.date ? (sortDir === 'desc' ? 'Newest first' : 'Oldest first')
                : (sortDir === 'desc' ? 'High to low'  : 'Low to high');
}

const Icon = ({ name, size=16, stroke=2, fill='none', style }) => {
  const P = {
    check: <polyline points="20 6 9 17 4 12"/>,
    x: <><path d="M18 6 6 18"/><path d="m6 6 12 12"/></>,
    menu: <><path d="M3 6h18"/><path d="M3 12h18"/><path d="M3 18h18"/></>,
    play: <polygon points="6 3 20 12 6 21 6 3" fill="currentColor" stroke="none"/>,
    plus: <><path d="M5 12h14"/><path d="M12 5v14"/></>,
    zap: <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>,
    megaphone: <><path d="m3 11 18-5v12L3 14v-3z"/><path d="M11.6 16.8a3 3 0 1 1-5.8-1.6"/></>,
    trophy: <><path d="M6 9H4.5a2.5 2.5 0 0 1 0-5H6"/><path d="M18 9h1.5a2.5 2.5 0 0 0 0-5H18"/><path d="M4 22h16"/><path d="M10 14.66V17c0 .55-.47.98-.97 1.21C7.85 18.75 7 20.24 7 22"/><path d="M14 14.66V17c0 .55.47.98.97 1.21C16.15 18.75 17 20.24 17 22"/><path d="M18 2H6v7a6 6 0 0 0 12 0V2Z"/></>,
    radio: <><path d="M4.9 19.1C1 15.2 1 8.8 4.9 4.9"/><path d="M7.8 16.2c-2.3-2.3-2.3-6.1 0-8.5"/><circle cx="12" cy="12" r="2"/><path d="M16.2 7.8c2.3 2.3 2.3 6.1 0 8.5"/><path d="M19.1 4.9C23 8.8 23 15.1 19.1 19"/></>,
    film: <><rect width="18" height="18" x="3" y="3" rx="2"/><path d="M7 3v18"/><path d="M17 3v18"/><path d="M3 7.5h4"/><path d="M3 12h18"/><path d="M3 16.5h4"/><path d="M17 7.5h4"/><path d="M17 16.5h4"/></>,
    logout: <><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" x2="9" y1="12" y2="12"/></>,
    search: <><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></>,
    bell: <><path d="M10.268 21a2 2 0 0 0 3.464 0"/><path d="M3.262 15.326A1 1 0 0 0 4 17h16a1 1 0 0 0 .74-1.673C19.41 13.956 18 12.499 18 8A6 6 0 0 0 6 8c0 4.499-1.411 5.956-2.738 7.326"/></>,
    sparkles: <><path d="M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.581a.5.5 0 0 1 0 .964L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.963 0z"/><path d="M20 3v4"/><path d="M22 5h-4"/><path d="M4 17v2"/><path d="M5 18H3"/></>,
    trending: <><polyline points="22 7 13.5 15.5 8.5 10.5 2 17"/><polyline points="16 7 22 7 22 13"/></>,
    grid: <><rect width="7" height="9" x="3" y="3" rx="1"/><rect width="7" height="5" x="14" y="3" rx="1"/><rect width="7" height="9" x="14" y="12" rx="1"/><rect width="7" height="5" x="3" y="16" rx="1"/></>,
    cog: <><path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/></>,
    download: <><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" x2="12" y1="15" y2="3"/></>,
    upload: <><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" x2="12" y1="3" y2="15"/></>,
    sliders: <><line x1="4" x2="4" y1="21" y2="14"/><line x1="4" x2="4" y1="10" y2="3"/><line x1="12" x2="12" y1="21" y2="12"/><line x1="12" x2="12" y1="8" y2="3"/><line x1="20" x2="20" y1="21" y2="16"/><line x1="20" x2="20" y1="12" y2="3"/><line x1="2" x2="6" y1="14" y2="14"/><line x1="10" x2="14" y1="8" y2="8"/><line x1="18" x2="22" y1="16" y2="16"/></>,
    database: <><ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5V19A9 3 0 0 0 21 19V5"/><path d="M3 12A9 3 0 0 0 21 12"/></>,
    user: <><path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></>,
    card: <><rect width="20" height="14" x="2" y="5" rx="2"/><line x1="2" x2="22" y1="10" y2="10"/></>,
    trash: <><path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/></>,
    chat: <><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></>,
    video: <><path d="m22 8-6 4 6 4V8z"/><rect width="14" height="12" x="2" y="6" rx="2" ry="2"/></>,
    clock: <><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></>,
    link: <><path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/></>,
    book: <><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/></>,
    chevron: <polyline points="6 9 12 15 18 9"/>,
    arrowdown: <><path d="M12 5v14"/><polyline points="19 12 12 19 5 12"/></>,
    arrowup: <><path d="M12 19V5"/><polyline points="5 12 12 5 19 12"/></>,
    alert: <><path d="M10.3 3.6 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.6a2 2 0 0 0-3.4 0z"/><path d="M12 9v4"/><path d="M12 17h.01"/></>,
  };
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill={fill}
      stroke="currentColor" strokeWidth={stroke} strokeLinecap="round" strokeLinejoin="round"
      style={{ display:'block', flexShrink:0, ...style }}>
      {P[name]}
    </svg>
  );
};

const scoreColor = s => s >= 75 ? 'var(--live)' : s >= 50 ? 'var(--pending)' : 'var(--acc)';
const scoreFill  = s => s >= 75 ? 'var(--live)' : s >= 50 ? 'var(--pending)' : 'var(--grad)';
const initials   = s => (s||'').slice(0,2).toUpperCase();
const fmtTime    = ts => ts ? new Date(ts*1000).toLocaleTimeString([],{hour:'numeric',minute:'2-digit'}) : '';
const fmtDur     = s  => s  ? Math.round(s)+'s' : '';
// The placeholder when a clip has no picture at all. Still one colour per
// channel, but only from the brand's side of the wheel (blue to magenta): the
// hash used to land anywhere, and at this darkness most of the warm half
// reads as brown — the owner's "ugly brown images".
const thumbFor   = ch => { let h=0; for(const c of (ch||'')) h=(h*31+c.charCodeAt(0))%360; const hue=235+h%85; return `linear-gradient(135deg,hsl(${hue} 52% 26%),hsl(${hue+30} 58% 12%))`; };
// A clip's own picture when the platform gave none (every Kick clip): a frame
// of the video Highlightz cut, from /clips/<id>/thumb (src/clips/thumbs.py).
// has_file flips live on clip_file_ready, so a card swaps its placeholder for
// the frame with no refresh; has_thumb keeps it after the video is evicted.
const clipPic    = c => (c && c.id && (c.has_file || c.has_thumb)) ? '/clips/' + c.id + '/thumb' : '';
// Twitch hands us a small ~480px preview; request a 1280x720 variant for crisp
// cards. If that size 404s, the <img> onError falls back to the original URL.
const RE_PREVIEW = new RegExp('-preview-[0-9]+x[0-9]+[.]');
const hiResThumb = url => (url||'').replace(RE_PREVIEW, '-preview-1280x720.');
// Strips a filename extension. Same reason as RE_PREVIEW: written as a literal
// it needs a backslash, and a backslash in this file is Python's, not JS's.
const RE_EXT = new RegExp('[.][^.]+$');

// Thumbnail load failed. Freshly-created Twitch clips 404 until Twitch finishes
// generating the preview frame (and the 1280x720 upscale may never exist), so we
// step down: hi-res -> original -> our own frame of the clip (data-local, when
// we hold its video) -> gradient placeholder. We track progress on data
// attributes because e.target.src returns the *resolved* absolute URL, which
// can differ from the stored URL by encoding and break a naive string compare.
function thumbFallback(e, channel) {
  const img = e.target;
  const orig = img.getAttribute('data-orig') || '';
  if (orig && img.getAttribute('data-tried') !== '1') {
    img.setAttribute('data-tried', '1');
    img.src = orig;
    return;
  }
  const local = img.getAttribute('data-local') || '';
  if (local && img.getAttribute('data-tried-local') !== '1') {
    img.setAttribute('data-tried-local', '1');
    img.src = local;
    return;
  }
  img.style.display = 'none';
  if (img.parentElement) img.parentElement.style.background = thumbFor(channel);
}

// Catmull-Rom spline → cubic beziers: a smooth curve that still passes through
// every point (honest data, just rounded instead of zig-zagged).
function rdSmoothPath(pts){
  if(pts.length<3){
    return pts.map((p,i)=>(i?'L':'M')+p[0].toFixed(1)+' '+p[1].toFixed(1)).join(' ');
  }
  const t=1/6;   // tension — standard Catmull-Rom factor, low overshoot
  let dStr='M'+pts[0][0].toFixed(1)+' '+pts[0][1].toFixed(1);
  for(let i=0;i<pts.length-1;i++){
    const p0=pts[i-1]||pts[i], p1=pts[i], p2=pts[i+1], p3=pts[i+2]||p2;
    const c1x=p1[0]+(p2[0]-p0[0])*t, c1y=p1[1]+(p2[1]-p0[1])*t;
    const c2x=p2[0]-(p3[0]-p1[0])*t, c2y=p2[1]-(p3[1]-p1[1])*t;
    dStr+=' C'+c1x.toFixed(1)+' '+c1y.toFixed(1)+' '+c2x.toFixed(1)+' '+c2y.toFixed(1)
         +' '+p2[0].toFixed(1)+' '+p2[1].toFixed(1);
  }
  return dStr;
}

/* Monotone cubic interpolation (Fritsch–Carlson). Unlike Catmull-Rom it
   never overshoots between samples, so a score that steps up and holds draws
   a clean shoulder rather than a bump above the value it actually reached. */
function rdMonotonePath(pts){
  const n = pts.length;
  if(n<2) return '';
  if(n===2) return 'M'+pts[0][0].toFixed(1)+' '+pts[0][1].toFixed(1)+' L'+pts[1][0].toFixed(1)+' '+pts[1][1].toFixed(1);
  const dx=[], dy=[], m=[];
  for(let i=0;i<n-1;i++){ dx.push(pts[i+1][0]-pts[i][0]); dy.push(pts[i+1][1]-pts[i][1]); m.push(dx[i]?dy[i]/dx[i]:0); }
  const t=[m[0]];
  for(let i=1;i<n-1;i++) t.push((m[i-1]*m[i]<=0)?0:(m[i-1]+m[i])/2);
  t.push(m[n-2]);
  for(let i=0;i<n-1;i++){
    if(m[i]===0){ t[i]=0; t[i+1]=0; continue; }
    const a=t[i]/m[i], b=t[i+1]/m[i], s=a*a+b*b;
    if(s>9){ const k=3/Math.sqrt(s); t[i]=k*a*m[i]; t[i+1]=k*b*m[i]; }
  }
  let d='M'+pts[0][0].toFixed(1)+' '+pts[0][1].toFixed(1);
  for(let i=0;i<n-1;i++){
    const h=dx[i]/3;
    d+=' C'+(pts[i][0]+h).toFixed(1)+' '+(pts[i][1]+t[i]*h).toFixed(1)
      +' '+(pts[i+1][0]-h).toFixed(1)+' '+(pts[i+1][1]-t[i+1]*h).toFixed(1)
      +' '+pts[i+1][0].toFixed(1)+' '+pts[i+1][1].toFixed(1);
  }
  return d;
}

/* The live trigger-score chart. Smoother in three ways (owner, 2026-09-16:
   "can we make this graph smoother"):
   1. Drawn at the SVG's real pixel width (ResizeObserver) instead of a 600px
      viewBox stretched to the card, which flattened every curve's control
      points and put visible kinks in the line.
   2. A fixed 40-slot window, right-aligned, and a 5-tap kernel (1 2 3 2 1)
      over the samples, so a one-second spike is a swell rather than a tooth
      and the x-spacing never changes as the history fills up.
   3. Each plotted value eases toward its target on requestAnimationFrame
      (same idea as the score bar), so a new sample makes the line glide left
      rather than snap. Drawn with a monotone cubic, so it never overshoots. */
const CHART_SLOTS = 40;
function RdScoreChart({ data, threshold = 0, marks = [] }) {
  // Designed, not generic (owner, 2026-09-16): the chart shows the one thing
  // the number means — where the score sits against THIS channel's bar. The
  // bar is drawn across it, the line turns hot where it crosses, the live
  // head glows, a time axis says how far back the window reaches, and a
  // marker stands where a clip fired.
  const h=180, pad=6, padB=22, padL=4;
  const svgRef = useRef(null);
  const [w, setW] = useState(600);
  useEffect(()=>{
    const el = svgRef.current; if(!el) return;
    const measure = ()=>{ const cw = el.getBoundingClientRect().width; if(cw>0) setW(Math.round(cw)); };
    measure();
    if(typeof ResizeObserver==='undefined') return;
    const ro = new ResizeObserver(measure); ro.observe(el);
    return ()=>ro.disconnect();
  },[]);

  const clamp=v=>Math.max(0,Math.min(100,+v||0));
  const raw = (data && data.length ? data : [0]).map(clamp).slice(-CHART_SLOTS);
  const full = raw.length<CHART_SLOTS ? Array(CHART_SLOTS-raw.length).fill(raw[0]).concat(raw) : raw;
  const K=[1,2,3,2,1], KS=9;
  const target = full.map((_,i)=>{
    let s=0; for(let k=-2;k<=2;k++){ const j=Math.max(0,Math.min(full.length-1,i+k)); s+=full[j]*K[k+2]; }
    return s/KS;
  });

  // Eased display values: a ref for the animation, a tick to repaint.
  const curRef = useRef(null);
  const tgtRef = useRef(target);
  const rafRef = useRef(null);
  const [, setTick] = useState(0);
  tgtRef.current = target;
  if(curRef.current===null) curRef.current = target.slice();
  useEffect(()=>{
    const step = ()=>{
      const cur = curRef.current, tgt = tgtRef.current;
      let maxd = 0;
      for(let i=0;i<tgt.length;i++){
        const d = tgt[i]-(cur[i]===undefined?tgt[i]:cur[i]);
        cur[i] = (cur[i]===undefined?tgt[i]:cur[i]) + d*0.22;
        if(Math.abs(d)>maxd) maxd=Math.abs(d);
      }
      cur.length = tgt.length;
      setTick(t=>t+1);
      if(maxd>0.05) rafRef.current = requestAnimationFrame(step);
      else { for(let i=0;i<tgt.length;i++) cur[i]=tgt[i]; }
    };
    cancelAnimationFrame(rafRef.current);
    rafRef.current = requestAnimationFrame(step);
    return ()=>cancelAnimationFrame(rafRef.current);
  },[data]);

  const vals = curRef.current;
  const plotH = h - pad - padB;                       // top pad to the axis line
  const yOf = v => pad + (1 - clamp(v)/100) * plotH;
  const xOf = i => padL + (i/(vals.length-1)) * (w - padL - pad);
  const pts = vals.map((v,i)=>[xOf(i), yOf(v)]);
  const line = rdMonotonePath(pts);
  const base = pad + plotH;
  const area = line+` L ${(w-pad).toFixed(1)} ${base} L ${padL} ${base} Z`;
  const last = pts[pts.length-1];
  const thr = threshold > 0 ? clamp(threshold) : 0;
  const yThr = thr ? yOf(thr) : null;
  const over = thr ? (vals[vals.length-1] >= thr) : false;
  // Clip markers: a clip fired at time t sits (now - t) seconds back; one
  // sample per second, so that many slots from the right edge.
  const now = Date.now();
  const markSlots = (marks||[]).map(t => vals.length-1 - Math.round((now - t)/1000)).filter(s => s >= 0 && s < vals.length);
  // Time axis: a tick every 10 slots, labelled from the right.
  const ticks = []; for(let s=vals.length-1; s>=0; s-=10) ticks.push(s);
  return (
    <svg ref={svgRef} className={'rd-chart'+(over?' over':'')} viewBox={`0 0 ${w} ${h}`} preserveAspectRatio="none">
      <defs>
        <linearGradient id="cg" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="rgba(184,106,220,.42)"/><stop offset="1" stopColor="rgba(184,106,220,0)"/>
        </linearGradient>
        <linearGradient id="cl" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stopColor="#7c6bff"/><stop offset=".6" stopColor="#c489e4"/><stop offset="1" stopColor="#f943ff"/>
        </linearGradient>
        <linearGradient id="ch" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="rgba(255,138,76,.45)"/><stop offset="1" stopColor="rgba(255,138,76,0)"/>
        </linearGradient>
        <filter id="cglow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="4"/></filter>
        {yThr!==null && <clipPath id="cabove"><rect x="0" y="0" width={w} height={Math.max(0, yThr)}/></clipPath>}
      </defs>
      {/* Grid: three faint rules with quiet labels, and the axis line. */}
      {[25,50,75].map(v=><g key={v}>
        <line x1={padL} x2={w-pad} y1={yOf(v)} y2={yOf(v)} stroke="rgba(255,255,255,.05)" strokeWidth="1"/>
        <text x={padL+4} y={yOf(v)-4} className="rd-chart-t">{v}</text>
      </g>)}
      <line x1={padL} x2={w-pad} y1={base} y2={base} stroke="rgba(255,255,255,.10)" strokeWidth="1"/>
      {ticks.map(s=><g key={s}>
        <line x1={xOf(s)} x2={xOf(s)} y1={base} y2={base+4} stroke="rgba(255,255,255,.18)" strokeWidth="1"/>
        <text x={xOf(s)} y={h-6} className="rd-chart-t" textAnchor={s===vals.length-1?'end':'middle'}>
          {s===vals.length-1 ? 'now' : '−'+(vals.length-1-s)+'s'}
        </text>
      </g>)}
      {/* The area and the line, in the brand gradient. */}
      <path d={area} fill="url(#cg)"/>
      <path d={line} fill="none" stroke="url(#cl)" strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round"/>
      {/* The channel's bar, and the line turning hot above it. */}
      {yThr!==null && <g>
        <line x1={padL} x2={w-pad} y1={yThr} y2={yThr} stroke="rgba(255,138,76,.55)" strokeWidth="1" strokeDasharray="4 4"/>
        <g clipPath="url(#cabove)">
          <path d={area} fill="url(#ch)"/>
          <path d={line} fill="none" stroke="#ff8a4c" strokeWidth="6" strokeLinejoin="round" strokeLinecap="round" opacity=".35" filter="url(#cglow)"/>
          <path d={line} fill="none" stroke="#ffb347" strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round"/>
        </g>
        {/* The label sits at the left end of the bar, away from the live head. */}
        <g transform={`translate(${padL+4} ${yThr})`}>
          <rect x="0" y="-10" width="58" height="20" rx="10" fill="rgba(20,2,28,.85)" stroke="rgba(255,138,76,.45)"/>
          <text x="29" y="4" className="rd-chart-t hot" textAnchor="middle">bar {Math.round(thr)}</text>
        </g>
      </g>}
      {/* Clip markers. */}
      {markSlots.map((s,i)=><g key={'m'+i}>
        <line x1={xOf(s)} x2={xOf(s)} y1={pad+8} y2={base} stroke="rgba(255,255,255,.22)" strokeWidth="1" strokeDasharray="2 3"/>
        <rect x={xOf(s)-16} y={pad-2} width="32" height="16" rx="8" fill="rgba(255,255,255,.10)"/>
        <text x={xOf(s)} y={pad+10} className="rd-chart-t clip" textAnchor="middle">clip</text>
      </g>)}
      {/* The live head: a soft glow, a pulse ring, the dot. */}
      <circle cx={last[0]} cy={last[1]} r="12" fill={over?'rgba(255,179,71,.35)':'rgba(196,137,228,.35)'} filter="url(#cglow)"/>
      <circle className="rd-chart-pulse" cx={last[0]} cy={last[1]} r="5" fill="none" stroke={over?'#ffb347':'#c489e4'} strokeWidth="1.5"/>
      <circle cx={last[0]} cy={last[1]} r="4" fill="#fff"/>
    </svg>
  );
}

function RdStream({ s, scoreData, profile, onRemove, onForce, ahead }) {
  const rawScore = scoreData ? (scoreData.score||0) : 0;
  const breakdown = scoreData ? (scoreData.breakdown||{}) : {};

  // Engine heartbeat: a local 1s tick measures the gap since the last
  // score_update. A live worker emits ~1/s, so a >10s gap on a live stream
  // means the engine is stalled — without this, a dead worker just silently
  // freezes the card and looks identical to a calm chat.
  const [nowTick, setNowTick] = useState(Date.now());
  useEffect(() => {
    const t = setInterval(() => setNowTick(Date.now()), 1000);
    return () => clearInterval(t);
  }, []);
  const staleSecs = scoreData && scoreData.at ? Math.floor((nowTick - scoreData.at) / 1000) : null;

  // Smooth the bar via rAF easing — avoids jarring jumps on large WS updates
  const [displayScore, setDisplayScore] = useState(rawScore);
  const curRef = useRef(rawScore);
  const tgtRef = useRef(rawScore);
  const rafRef = useRef(null);
  useEffect(() => {
    tgtRef.current = rawScore;
    const step = () => {
      const d = tgtRef.current - curRef.current;
      if (Math.abs(d) < 0.05) { curRef.current = tgtRef.current; setDisplayScore(tgtRef.current); return; }
      curRef.current += d * 0.1;
      setDisplayScore(curRef.current);
      rafRef.current = requestAnimationFrame(step);
    };
    cancelAnimationFrame(rafRef.current);
    rafRef.current = requestAnimationFrame(step);
    return () => cancelAnimationFrame(rafRef.current);
  }, [rawScore]);
  const score = displayScore;
  const p = profile || {};
  const samples = p.velocity_samples||0;
  // STRAIGHT FROM THE ENGINE'S GATE, not a number picked here. The profile
  // carries is_calibrated (velocity_samples >= calibration_target) and the
  // percentage, and the trigger refuses to fire on exactly that condition —
  // so the card cannot claim a channel is ready while the engine is still
  // holding every clip back. A channel with no profile yet is calibrating:
  // it is about to start, and it certainly is not calibrated.
  const calTarget = p.calibration_target || 60;
  const calibrating = !p.is_calibrated;
  const calPct = p.calibration_pct != null
    ? p.calibration_pct
    : Math.min(100, samples / calTarget * 100);
  // 'queued' means the channel IS live and every slot on the box is taken.
  // Amber like reconnecting, because both are "not running yet, shortly" —
  // and labelled, because the bare word means nothing to a viewer.
  const statusColor = s.status==='live' ? 'var(--live)' : (s.status==='reconnecting'||s.status==='queued') ? 'var(--pending)' : 'var(--fg-2)';
  const statusLabel = s.status==='queued' ? 'waiting for a slot' : s.status==='paused' ? (s.hold==='billing' ? 'paused · payment failed' : s.hold==='plan' ? 'paused · pick a plan' : s.hold==='queue_full' ? 'paused · review queue full' : s.hold==='hours' ? 'paused · out of watching hours' : 'paused · 2 hours away') : s.status;
  const platColor = s.platform==='kick' ? '#53fc18' : s.platform==='youtube' ? '#ff5a52' : 'var(--acc)';
  // Paused for going quiet (no hold): the person may be right here, with the
  // tab open and untouched (Free pauses after 2 hours without a request), so
  // the card offers the way back instead of waiting for a click elsewhere.
  // The server applies its own rules; the result arrives as stream_updated.
  const idlePaused = s.status==='paused' && !s.hold;
  const [resuming, setResuming] = useState(false);
  const resume = async () => {
    if (resuming) return;
    setResuming(true);
    try { await fetch('/streams/resume', {method:'POST'}); } catch (e) {}
    finally { setResuming(false); }
  };
  return (
    <div className="rd-stream">
      <div className="rd-stream-top">
        <div>
          <div className="nm"><span className="plat" style={{background:platColor,boxShadow:`0 0 8px ${platColor}`}}/>{s.channel}</div>
          <div className="mt">
            <span className="rd-chip" style={s.platform==='kick'?{background:'rgba(83,252,24,.12)',color:'#53fc18',border:'1px solid rgba(83,252,24,.3)'}:s.platform==='youtube'?{background:'rgba(255,90,82,.12)',color:'#ff5a52',border:'1px solid rgba(255,90,82,.3)'}:{}}>{s.platform==='youtube'?'YouTube':s.platform}</span>
            <span className="rd-chip">{s.preset}</span>
            <span style={{color:statusColor,fontWeight:600}}
                  title={s.status==='queued'?('This channel is live. Every monitoring slot on the server is busy, so it starts as soon as one frees up.'+(ahead?'':' Channels on Pro and Studio go first.')):(s.status==='paused'&&s.hold==='queue_full')?'Your review queue is full, so there is no room for another clip. Accept or reject one and it starts again.':''}>{statusLabel}</span>
            {calibrating && s.status==='live' &&
              <span className="rd-chip cal" title="Learning this channel's normal before it will clip anything">calibrating</span>}
          </div>
        </div>
        <div className="rd-stream-actions">
          <button className="rd-btn ghost-force sm" onClick={()=>onForce(s.channel)}><Icon name="zap" size={12}/>Clip</button>
          <button className="rd-x" onClick={()=>onRemove(s.channel)} title="Remove"><Icon name="x" size={14}/></button>
        </div>
      </div>
      {/* Its own line, under the name: in the top row it squeezed the
          channel name to a few letters on the narrow card. */}
      {idlePaused &&
        <button className="rd-btn grad sm" onClick={resume} disabled={resuming}
          title="Start watching this channel again" style={{width:'100%',marginTop:'var(--s-2)'}}>
          <Icon name="radio" size={12}/>{resuming ? 'Starting…' : 'Resume watching'}</button>}
      {/* No plan (Free has closed, 2026-12-26): the channel is kept, and a
          plan is the way back. */}
      {s.status==='paused' && s.hold==='plan' &&
        <a className="rd-btn grad sm" href="/billing/paywall" onClick={e=>e.stopPropagation()}
          title="Pick a plan and this channel starts again" style={{width:'100%',marginTop:'var(--s-2)',textDecoration:'none',justifyContent:'center'}}>
          <Icon name="radio" size={12}/>Pick a plan to keep watching</a>}
      {/* Out of this week's watching hours (Free): the way back is hours. */}
      {s.status==='paused' && s.hold==='hours' &&
        <button className="rd-btn grad sm" onClick={e=>{e.stopPropagation();openBuyHours();}}
          title="Buy watching hours to start this channel again" style={{width:'100%',marginTop:'var(--s-2)'}}>
          <Icon name="radio" size={12}/>Buy hours to keep watching</button>}
      {/* ABOVE THE SCORE, not under the stats (owner, 2026-09-19: "make this
          go to the top I need users to see this"). While a channel is
          calibrating the trigger score is pinned at 0 and the card is
          otherwise a wall of numbers that have not settled — this is the one
          thing on it that explains the other twelve, so it goes first. */}
      {calibrating &&
        <div className="rd-calbox">
          <div className="rd-cal">
            <span className="dot"/>
            {/* Percentage and count travel together: the row wraps on a
                narrow card, and split across two spans the "23/60" dropped
                onto a line of its own looking orphaned. */}
            <span>Calibrating · {Math.round(calPct)}% <span className="rd-cal-n">{samples}/{calTarget}</span></span>
            <span className="rd-calbar">
              <i style={{transform:'scaleX(' + Math.max(.02, Math.min(1, calPct/100)) + ')'}}/>
            </span>
          </div>
          <div className="rd-cal-note">
            Learning what normal looks like here — {s.platform==='youtube' ? 'chat pace and viewers' : 'chat pace, audio and viewers'}.
            Nothing is clipped until it knows, so the first few minutes are quiet
            on purpose.
          </div>
        </div>}

      <div className="rd-score">
        <div className="rd-score-top">
          <span className="lbl">Trigger score</span>
          <span className="val" style={{color:scoreColor(score)}}>{score.toFixed(1)}</span>
        </div>
        <div className="rd-track">
          <div className="rd-fill" style={{width:score+'%',background:scoreFill(score)}}/>
          {breakdown._threshold!=null&&<div className="rd-thr" style={{left:Math.min(breakdown._threshold,99)+'%'}} title={'Fires at '+breakdown._threshold}/>}
        </div>
        <div className="rd-sigs" style={{marginTop:4}}>{(()=>{
          const live = s.status==='live';
          const chips = [];
          if (staleSecs===null) chips.push(<span className="rd-sig" key="hb" style={{color:'var(--fg-3)'}}>&#9679; engine — waiting for first update…</span>);
          else if (staleSecs<=10) chips.push(<span className="rd-sig" key="hb" style={{color:'var(--live)'}}>&#9679; engine live</span>);
          else if (!live) chips.push(<span className="rd-sig" key="hb" style={{color:'var(--fg-3)'}}>&#9679; engine idle — stream {s.status}</span>);
          else chips.push(<span className="rd-sig" key="hb" style={{background:'rgba(255,90,120,.14)',color:'var(--danger)'}}>&#9679; engine — no updates for {staleSecs}s</span>);
          if (breakdown._chat_vps!=null) {
            const last = breakdown._last_chat_s;
            const col = last<0 ? 'var(--danger)' : last<30 ? 'var(--live)' : last<120 ? 'var(--pending)' : 'var(--danger)';
            const fresh = last<0 ? 'no chat received yet' : 'last msg '+(last<=1?'just now':last+'s ago');
            chips.push(<span className="rd-sig" key="chat" style={{color:col}}>CHAT {breakdown._chat_vps}/s{breakdown._chat_base_vps>0?' (base '+breakdown._chat_base_vps+')':''} &middot; {fresh}</span>);
          }
          if (breakdown._threshold!=null) chips.push(<span className="rd-sig" key="thr" style={{color:'var(--fg-2)'}}>fires at {breakdown._threshold}</span>);
          return chips;
        })()}</div>
        <div className="rd-sigs">{Object.entries(breakdown).filter(([k])=>!k.startsWith('_')).map(([k,v])=>{
          const active=typeof v==='number'&&v>0.05;
          return <span className="rd-sig" key={k} style={active?{background:'rgba(184,106,220,.18)',color:'var(--fg-1)'}:{}}>{k}: {typeof v==='number'?v.toFixed(2):v}</span>;
        })}</div>
        <div className="rd-sigs" style={{marginTop:4}}>{[
          breakdown._audio_db!=null&&<span className="rd-sig" key="adb" style={{color:breakdown._audio_db>-50?'var(--live)':'var(--fg-3)'}}>AUDIO {breakdown._audio_db}dB peak {breakdown._audio_peak_db}dB (base {breakdown._audio_base_db}dB)</span>,
          breakdown._viewers!=null&&<span className="rd-sig" key="vc" style={{color:'var(--fg-2)'}}>VIEWERS {breakdown._viewers} (base {breakdown._viewer_base})</span>,
        ].filter(Boolean)}</div>
      </div>
      <div className="rd-profile">
        <div className="rd-pgrid">
          <div className="rd-pcell"><div className="k">Threshold</div><div className="v">{p.trigger_threshold?p.trigger_threshold.toFixed(0):'—'}</div></div>
          <div className="rd-pcell"><div className="k">Velocity</div><div className="v">{p.avg_velocity>0?p.avg_velocity.toFixed(1):'—'}<span style={{fontSize:12,color:'var(--fg-3)',fontWeight:500}}> m/s</span></div></div>
          <div className="rd-pcell"><div className="k">Clips</div><div className="v">{p.total_clips||0}</div></div>
          <div className="rd-pcell"><div className="k">Approval</div>
            <div className="v" style={{color:!p.total_clips?'var(--fg)':p.approval_rate>=0.7?'var(--live)':p.approval_rate>=0.4?'var(--pending)':'var(--danger)'}}>
              {p.total_clips>0?Math.round(p.approval_rate*100)+'%':'—'}
            </div>
          </div>
        </div>
        {/* Only the finished state lives down here. While it is happening it
            is a banner at the TOP of the card — see below the header. */}
        {!calibrating &&
          <div className="rd-learn" style={{color:'var(--live)'}}>
            <Icon name="check" size={12}/>Calibrated · {samples} checks
          </div>}
      </div>
    </div>
  );
}

/* THE AUDIENCE BADGE'S WORDING. One label said "Audience spike" on every card,
   which is accurate and completely flat down a queue of twenty. These say the
   same thing in the voice a streamer would use.

   TWO TIERS, because the word has to stay TRUE. clipper_count is the number of
   distinct viewers who clipped that moment, and the badge already only renders
   above 1 — but "Huge clip" on a moment two people caught is a claim the data
   does not support. Five or more gets the loud half; below that, and the VOD
   scanner (which carries no count at all, only viewer_clipped), gets the calm
   half. The tooltip states the measurement precisely either way.

   DETERMINISTIC, not random. Math.random() here would deal a new word on every
   re-render — and this grid re-renders on every websocket message, so badges
   would visibly reshuffle while you read them. Hashing the clip's own id means
   a given clip keeps its word for as long as it exists, and the queue still
   reads varied because ids differ. */
const SPIKE_CALM = ['Trending','Chat noticed','Crowd pick','Getting clipped','Worth a look'];
const SPIKE_LOUD = ['Blowing up','Huge clip','Everyone clipped this','Big moment'];
function spikeLabel(clip){
  const pool = (clip.clipper_count||0) >= 5 ? SPIKE_LOUD : SPIKE_CALM;
  const key = String(clip.id || clip.slug || '');
  let h = 0;
  for (let i = 0; i < key.length; i++) h = (h * 31 + key.charCodeAt(i)) | 0;
  return pool[Math.abs(h) % pool.length];
}

function RdClip({ clip, onApprove, onReject, onDelete, onOpen, onEdit, onPost, libraryMode }) {
  const score = Math.round(clip.score||clip.trigger_score||0);  // VOD clips carry 'score'; both are 0-100
  const dur = fmtDur(clip.duration_seconds);
  const time = fmtTime(clip.created_at);
  const title = clip.clip_title||clip.stream_title||'Live Stream';
  const pic = clipPic(clip);
  const thumb = clip.thumbnail_url || pic;
  const twHref = clip.twitch_url || '';
  // A Kick clip has no hosted clip page; it links to the channel instead.
  const outHref = twHref || clip.platform_url || '';
  const outName = platLabel(clip.platform);
  // A Twitch moment Twitch would not clip, kept as the video Highlightz
  // recorded (TWITCH_FILE_FALLBACK). There is no clip on Twitch to open, so
  // its link says what it really opens: the channel.
  const recorded = !!clip.file_only && clip.platform !== 'kick';
  const openTitle = recorded ? 'Open the channel on Twitch' : 'Open on ' + outName;
  // A moment viewers clipped, surfaced with the score deliberately never
  // consulted (src/trigger/suggested_clips.py). It is a different KIND of card,
  // not a decorated one, so it gets its own badge and suppresses the trigger
  // badge entirely — see below.
  const sug = !!clip.suggested;
  // Present on EVERY plan. The editor and scheduler are Pro, but a clip the
  // product caught for you is yours to keep — see get_clip_file. Absent until
  // the capture finishes, which is a few seconds after the card appears, and
  // the clip_file_ready event is what makes it turn up without a refresh.
  // LABELLED, not a bare glyph. It used to be a 13px download icon with no
  // word next to it, in a row of buttons that all had words — findable only if
  // you already knew it was there, which is not the same as being offered.
  //
  // `file_state` is the server's answer to "why can this not be downloaded",
  // and 'pending' is the common case people read as broken: the cut runs after
  // the moment's tail has been broadcast and buffered, so the card exists for
  // ~20s before its file does. Saying so beats showing nothing and letting
  // them conclude the feature does not work. The clip_file_ready event swaps
  // this for the real button with no refresh.
  const fileState = clip.file_state || (clip.has_file ? 'ready' : 'missed');
  const dlBtn = fileState === 'ready' ? (
    <a href={'/clips/'+clip.id+'/file?download=1'} download className="rd-btn sm"
       title="Download this clip as an MP4" onClick={e=>e.stopPropagation()}
       style={{textDecoration:'none'}}><Icon name="download" size={13}/>Download</a>
  ) : fileState === 'pending' ? (
    <span className="rd-btn sm rd-dl-wait" title="Highlightz is cutting the video for this clip"
       style={{cursor:'default'}}><Icon name="download" size={13}/>Preparing</span>
  ) : fileState === 'fetching' ? (
    <span className="rd-btn sm rd-dl-wait" title={'Getting the video from ' + outName}
       style={{cursor:'default'}}><Icon name="download" size={13}/>Fetching</span>
  ) : clip.fetchable ? (
    // No file, but one can be had: the same Download button, and pressing it
    // fetches the clip from Twitch. Sent up to App over the in-page event
    // channel rather than threaded through five render sites as a prop — App
    // owns the clip state, the request and the download that follows.
    <button className="rd-btn sm" title={'Download this clip as an MP4 (fetched from ' + outName + ')'}
       onClick={e=>{e.stopPropagation();window.dispatchEvent(new CustomEvent('hz_fetch_clip',{detail:{id:clip.id,download:true}}))}}>
      <Icon name="download" size={13}/>Download</button>
  ) : null;
  // Straight into the editor, no download-then-reupload. `onEdit` is only
  // passed when the Editor is actually reachable for this account, so the
  // button cannot appear next to a tab the user does not have — the endpoint
  // enforces the same thing, this just stops offering a dead end.
  //
  // Offered for a FETCHABLE clip too: the editor route fetches the file from
  // Twitch inline when there is none, so Edit stays one click either way.
  const edBtn = ((clip.has_file || clip.fetchable) && onEdit) ? (
    <button className="rd-btn sm" title="Edit this clip" style={{flex:'0 0 auto'}}
       onClick={e=>{e.stopPropagation();onEdit(clip)}}><Icon name="sliders" size={13}/></button>
  ) : null;
  // Straight to a connected account, no queue first. `onPost` is only passed
  // when the Scheduler is reachable for this account, like onEdit. The hint
  // names no platform: which ones are open differs by account and by day
  // (PUBLIC_PLATFORMS), and it used to promise Instagram to everybody.
  const postBtn = ((clip.has_file || clip.fetchable) && onPost) ? (
    <button className="rd-btn sm grad" title="Post this clip now"
       style={{flex:'0 0 auto'}} onClick={e=>{e.stopPropagation();onPost(clip)}}>
      <Icon name="upload" size={13}/>Post</button>
  ) : null;
  return (
    <div className={'rd-clip'+(sug?' suggested':'')}>
      <div className="rd-media" style={{cursor:'pointer'}} onClick={()=>onOpen&&onOpen(clip)}>
        {/* Keyed on both sources: thumbFallback edits the element directly,
            so a frame that becomes available later needs a fresh element. */}
        {thumb
          ? <img key={thumb + '|' + pic} src={hiResThumb(thumb)} loading="lazy" decoding="async" data-orig={hiResThumb(thumb)!==thumb?thumb:''}
              data-local={pic && pic!==thumb ? pic : ''} alt="" onError={e=>thumbFallback(e, clip.channel)} style={{position:'absolute',inset:0,width:'100%',height:'100%',objectFit:'cover'}}/>
          : <div className="rd-thumb" style={{background:thumbFor(clip.channel)}}/>}
        <div className="rd-play"><span className="ring"><Icon name="play" size={20}/></span></div>
        {/* BOTH badges say what they are. Every card carried two bare
            percentages — "43% viral" top-left and a naked "47%" top-right —
            the same shape, the same size, one of them unlabelled, and nothing
            anywhere saying which number was which. The Sort menu offers
            "Trigger score" and "Virality" and the cards gave you no way to tell
            which badge you had just ordered them by.

            Labelled rather than reduced to one: they measure different things
            (what the detector MEASURED vs how shareable it looks) and the two
            disagreeing is the interesting case — a 95 trigger at 20% viral is
            worth seeing as both numbers, not as whichever one you sorted by. */}
        {/* THE TRIGGER BADGE IS SUPPRESSED ON A SUGGESTION, and that is a
            correctness fix rather than a style choice. A suggested clip carries
            trigger_score 0 because no score was consulted to surface it, so the
            unconditional badge rendered "0% trigger" — which does not read as
            "not scored", it reads as "the detector looked at this and rated it
            worthless". On the one card type whose entire purpose is to carry
            moments the detector MISSED, that is the exact opposite of the
            truth, and it sat next to an Approve button. The virality badge
            needs no such guard: it is already conditional on > 0. */}
        {sug
          ? <span className="rd-sugbadge" title="Highlightz flagged this from a spike in audience interest, outside the usual scoring.">
              <Icon name="trending" size={12}/>Highlight
            </span>
          : <span className="rd-scorebadge" title="Trigger score — what the detector measured at that moment">
              <span className="pip" style={{background:scoreColor(score)}}/>{score}% trigger</span>}
        {!sug && clip.virality_score>0 && <span className={'rd-viralbadge'+(clip.virality_score>=65?' hot':clip.virality_score>=35?' warm':'')} title="Virality — how shareable this moment looks">
          <Icon name="trending" size={12}/>{Math.round(clip.virality_score)}% viral
        </span>}
        {/* ONE VOCABULARY FOR BOTH DETECTORS. A crowd suggestion and a VOD
            moment that the audience also reacted to are the same finding —
            Highlightz measured a spike of interest at this timestamp — so they
            say the same thing. They used to read "2 viewers clipped it" and
            "412 clipped it", which credited the audience with the find and
            made the product look like it had outsourced the work. The strength
            of the signal is what a reviewer can act on; who supplied it is not,
            and it is still on the record either way. */}
        {sug && clip.clipper_count>1 && <span className="rd-clippedbadge" style={{top:10}}
          title="Highlightz measured unusually high audience interest at this moment">
          <Icon name="trending" size={11}/>{spikeLabel(clip)}
        </span>}
        {clip.viewer_clipped && <span className="rd-clippedbadge"
          title="Highlightz measured unusually high audience interest at this moment">
          <Icon name="trending" size={11}/>{spikeLabel(clip)}
        </span>}
        {/* Visible BEFORE the card is opened, because that is when it changes
            what you do: a gated clip cannot be reviewed inline, and on a plan
            with a weekly keep limit it is worth knowing before you spend a
            slot on something you have to leave the site to watch. */}
        {clip.autopilot && clip.autopilot.status && <span className={'rd-apbadge ' + clip.autopilot.status}
          title={clip.autopilot.status === 'failed' ? ('Autopilot: ' + (clip.autopilot.error || 'failed'))
               : clip.autopilot.status === 'scheduled' ? 'Autopilot: on the calendar' + (clip.autopilot.due_at ? ' for ' + qWhen(clip.autopilot.due_at) : '')
               : clip.autopilot.status === 'rendering' ? 'Autopilot: rendering now' : 'Autopilot: waiting for the video file'}>
          <Icon name="zap" size={11}/>{{scheduled:'Autopilot', rendering:'Rendering…', failed:'Autopilot failed', waiting_file:'Autopilot · waiting'}[clip.autopilot.status] || 'Autopilot'}
        </span>}
        {clip.age_restricted && <span className="rd-agebadge"
          title={clip.platform === 'kick'
            ? 'This channel is flagged mature on Kick. The clip is a file Highlightz captured and plays here.'
            : recorded
            ? 'This channel is flagged mature on Twitch. The clip is a file Highlightz recorded and plays here.'
            : 'This channel is flagged mature on Twitch. The clip plays on Twitch, not in this player.'}>
          <Icon name="zap" size={11}/>Age-restricted
        </span>}
        {dur && <span className="rd-dur">{dur}</span>}
      </div>
      <div className="rd-clip-body">
        <div className="rd-clip-head">
          <span className="rd-clip-ch"><span className="av">{initials(clip.channel)}</span>{clip.channel}</span>
          <span className={'rd-status '+clip.status}>{clip.status}</span>
        </div>
        <div className="rd-clip-title">{title}</div>
        <div className="rd-clip-meta">
          {time && <span className="rd-tag">{time}</span>}
          {clip.game && <span className="rd-tag">{clip.game}</span>}
        </div>
        <div className="rd-clip-actions">
          {clip.status==='pending' ? <>
            {/* Guarded: the library no longer passes these, and an unguarded
                call on a clip that slipped through would white-screen the app. */}
            <button className="rd-btn live sm" onClick={e=>{e.stopPropagation();onApprove&&onApprove(clip.id)}}><Icon name="check" size={14}/>Approve</button>
            <button className="rd-btn danger sm" onClick={e=>{e.stopPropagation();onReject&&onReject(clip.id)}}><Icon name="x" size={14}/>Reject</button>
            {outHref && <a href={outHref} target="_blank" rel="noopener" className="rd-btn sm" style={{textDecoration:'none',flex:'0 0 auto'}} title={openTitle} onClick={e=>e.stopPropagation()}><Icon name="play" size={13}/></a>}
            {dlBtn}
            {edBtn}
          </> : libraryMode && clip.status==='approved' ? <>
            {outHref && <a href={outHref} target="_blank" rel="noopener" className="rd-btn grad sm" style={{textDecoration:'none'}} onClick={e=>e.stopPropagation()}><Icon name="play" size={13}/>{recorded ? 'Channel on Twitch' : <>Open on {outName}</>}</a>}
            {dlBtn}
            {edBtn}
            {postBtn}
            {onDelete && <button className="rd-btn sm" style={{flex:'0 0 auto',background:'rgba(255,90,120,.1)',color:'var(--danger)',borderColor:'rgba(255,90,120,.2)'}} title="Remove from library" onClick={e=>{e.stopPropagation();onDelete(clip.id)}}><Icon name="trash" size={13}/></button>}
          </> : <span className="rd-resolved">
            <Icon name={clip.status==='approved'?'check':'x'} size={14} style={{color:clip.status==='approved'?'var(--live)':'var(--danger)'}}/>
            {clip.status==='approved'?'Approved':'Rejected'}
            {outHref && <a href={outHref} target="_blank" rel="noopener" className="rd-btn sm" style={{marginLeft:4,textDecoration:'none',flex:'0 0 auto'}} title={openTitle} onClick={e=>e.stopPropagation()}><Icon name="play" size={13}/></a>}
            {dlBtn}
            {edBtn}
            {clip.status==='approved' && postBtn}
          </span>}
        </div>
      </div>
    </div>
  );
}

function UndoToast({ entry, onUndo, onDismiss }) {
  // Counts down so the offer visibly has a deadline, rather than lingering as a
  // button whose behaviour silently changes when the server-side window lapses.
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, [entry && entry.id]);
  if (!entry) return null;
  const left = Math.max(0, Math.round((entry.expires_at * 1000 - now) / 1000));
  if (left <= 0) return null;
  const mins = Math.floor(left / 60);
  return (
    <div className="rd-undo">
      <span className="ico"><Icon name="trash" size={13}/></span>
      <span className="msg">{entry.label}</span>
      <button className="act" onClick={onUndo}>Undo</button>
      <span className="left">{mins > 0 ? mins + 'm' : left + 's'}</span>
      <button className="x" onClick={onDismiss} aria-label="Dismiss">×</button>
    </div>
  );
}

function RdToast({ msg }) {
  return <div className={'rd-toast'+(msg?' show':'')}><span className="ico"><Icon name="sparkles" size={13}/></span>{msg}</div>;
}

function Spinner() {
  return <span style={{display:'inline-block',width:13,height:13,border:'2px solid rgba(255,255,255,.3)',borderTopColor:'#fff',borderRadius:'50%',animation:'spin 0.7s linear infinite',marginRight:4,verticalAlign:'middle'}}/>;
}

function fmtSecs(s) {
  if (!s && s!==0) return '';
  const m = Math.floor(s/60), sec = Math.floor(s%60);
  return `${m}:${String(sec).padStart(2,'0')}`;
}

function parseSecs(str) {
  str = (str||'').trim();
  if (str.includes(':')) {
    const [m,s] = str.split(':');
    return parseInt(m||0,10)*60 + parseFloat(s||0);
  }
  return parseFloat(str)||0;
}

// Marks the page as "a clip player is on screen" for as long as `open` is true.
// The stylesheet uses body.hz-player to drop every backdrop-filter the page is
// still maintaining behind the player — see the long note beside that rule for
// the measurements. Clips judder windowed and are smooth in fullscreen because
// fullscreen stops the page underneath being painted at all; this is how the
// windowed case gets the same frame budget.
//
// REF-COUNTED, not a boolean. Two players can be up at once (the review modal
// over the library, the import lightbox over the editor), and a plain
// add/remove would have the first one to close strip the class while the other
// is still playing — the bug would come back for exactly the case where two
// things are on screen and the machine is busiest.
let _hzPlayers = 0;
function usePlayerOpen(open) {
  useEffect(()=>{
    if(!open) return;
    _hzPlayers += 1;
    document.body.classList.add('hz-player');
    return ()=>{
      _hzPlayers = Math.max(0, _hzPlayers - 1);
      if(_hzPlayers === 0) document.body.classList.remove('hz-player');
    };
  }, [open]);
}

// The two onboarding questions, asked once after a Twitch account is
// attached. The first sets the Autopilot mode. Since 2026-09-23 both modes
// post ONE clip per video (owner: "keep it only to one clip"), so it no
// longer changes the cut, and nothing here says it does. The second is for
// the owner's knowledge and is entirely optional — hence Skip.
//
// NOTHING HERE GATES CLIPS. Highlights keep arriving for every Twitch user
// whatever is answered, and whether or not it is ever answered; a modal that
// could switch somebody's clips off would be a bad modal to show.
// What the bot will actually do with the answer, in the words a user would
// use. Shown as a toast the moment it is saved, so somebody who was just
// made to answer two questions sees what they bought with them.
//
// IT HAS TO BE TRUE. plan.build makes every post from ONE clip, played
// whole, whichever mode is saved — so both messages say exactly that, and
// neither promises a length. The GOALS change nothing, so no message here
// claims they do; saying otherwise would be telling users the survey tunes
// something it does not touch.
const ONB_EXPECT = {
  clipper:  'Saved. Each post will be one of your best clips, edited vertical.',
  streamer: 'Saved. Each post will be one moment from your stream, edited vertical.',
};

const ONB_GOALS = [
  ['more_clips',   'More clips'],
  ['automation',   'Clips edited and posted for me'],
  ['better_edits', 'Edits that look professional'],
  ['save_time',    'Spend less time editing'],
  ['grow_channel', 'Grow my own channel'],
  ['earn_money',   'Make money posting clips'],
];

function OnboardingModal({ onDone, preview = false }) {
  const [step, setStep]   = useState(1);
  const [useCase, setUse] = useState('');
  const [goals, setGoals] = useState([]);
  const [busy, setBusy]   = useState(false);
  const [err, setErr]     = useState('');

  const toggleGoal = g => setGoals(p => p.includes(g) ? p.filter(x=>x!==g) : [...p, g]);
  const restart = () => { setStep(1); setUse(''); setGoals([]); setErr(''); setBusy(false); };
  const box = useRef(null);

  // THE QUESTIONS CANNOT BE SKIPPED (owner, 2026-09-21). The backdrop already
  // covers the page and has no close, so the mouse cannot get past it — but a
  // keyboard could Tab straight through to the app behind, which is both a way
  // out and an accessibility bug. Focus starts inside and Tab cycles within.
  // Escape is deliberately not handled: there is nothing to escape to.
  useEffect(() => {
    if (preview) return;                 // the admin preview is not a gate
    const el = box.current;
    if (el) { const f = el.querySelector('button'); if (f) f.focus(); }
    const onKey = e => {
      if (e.key !== 'Tab' || !box.current) return;
      const items = box.current.querySelectorAll('button:not([disabled])');
      if (!items.length) return;
      const first = items[0], last = items[items.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
      else if (!box.current.contains(document.activeElement)) { e.preventDefault(); first.focus(); }
    };
    document.addEventListener('keydown', onKey, true);
    return () => document.removeEventListener('keydown', onKey, true);
  }, [preview, step]);

  const save = async () => {
    // Admin preview (GET /onboarding): show what WOULD be sent and offer
    // another lap. Saving here would move the admin's own Autopilot mode
    // every time they looked at their own onboarding screen.
    if (preview) { setStep(3); return; }
    setBusy(true); setErr('');
    try {
      const r = await fetch('/onboarding', {
        method: 'POST', headers: {'Content-Type':'application/json'},
        body: JSON.stringify({ use_case: useCase, goals }),
      });
      if (!r.ok) throw new Error((await r.json().catch(()=>({}))).detail || 'Could not save');
      const d = await r.json();
      onDone(d.prefs || null, ONB_EXPECT[useCase] || '');
    } catch (e) {
      // Left on screen with the error rather than closed: a failed save that
      // dismissed itself would look like it worked and the answer would be
      // lost. The modal reappears next session anyway, but not silently.
      setErr(String(e.message || e));
      setBusy(false);
    }
  };

  if (step === 3) {
    return (
      <div className="rd-ann-bg" role="dialog" aria-modal="true">
        <div className="rd-onb glass">
          <div className="rd-ann-k"><Icon name="sliders" size={13}/>Preview — nothing was saved</div>
          <h3>This is what a real answer would send</h3>
          <div className="sub">POST /onboarding, which sets the Autopilot mode from use_case and stores goals for the growth report.</div>
          <pre className="rd-onb-pre">{JSON.stringify({ use_case: useCase, goals }, null, 2)}</pre>
          <div className="rd-onb-foot">
            <span className="rd-onb-step">{useCase === 'clipper'
              ? 'Clipper: posts filled to 60s from up to 4 clips'
              : 'Streamer: one clip, whatever length it runs'}</span>
            <button className="rd-btn grad" onClick={restart}>Start over</button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="rd-ann-bg" role="dialog" aria-modal="true" aria-labelledby="rd-onb-title">
      <div className="rd-onb glass" ref={box}>
        <div className="rd-ann-k"><Icon name={preview?'sliders':'sparkles'} size={13}/>
          {preview ? 'Preview — nothing is saved' : 'One quick thing'}</div>
        {step === 1 ? <>
          <h3 id="rd-onb-title">What are you here for?</h3>
          <div className="sub">This tells us how you use Highlightz. Change it later in Settings.</div>
          <div className="rd-onb-cards">
            <button className={'rd-onb-card'+(useCase==='clipper'?' on':'')}
              onClick={()=>setUse('clipper')} aria-pressed={useCase==='clipper'}>
              <span className="t">Clipping other streamers</span>
              <span className="d">Clips of the streamers you follow, one clip per post.</span>
            </button>
            <button className={'rd-onb-card'+(useCase==='streamer'?' on':'')}
              onClick={()=>setUse('streamer')} aria-pressed={useCase==='streamer'}>
              <span className="t">Promoting my own channel</span>
              <span className="d">Moments from your own stream, one per post.</span>
            </button>
          </div>
          <div className="rd-onb-foot">
            {/* The expectation, the moment they choose — so the answer is
                visibly doing something before they commit to it. */}
            <span className="rd-onb-step">{useCase ? 'One clip per post' : 'Step 1 of 2'}</span>
            <button className="rd-btn grad" disabled={!useCase} onClick={()=>setStep(2)}>Continue</button>
          </div>
        </> : <>
          <h3 id="rd-onb-title">What do you want out of it?</h3>
          <div className="sub">Pick everything that fits. This tells us what to build next.</div>
          <div className="rd-onb-goals">
            {ONB_GOALS.map(([key,label]) => (
              <button key={key} className={'rd-onb-goal'+(goals.includes(key)?' on':'')}
                onClick={()=>toggleGoal(key)} aria-pressed={goals.includes(key)}>{label}</button>
            ))}
          </div>
          {err && <div className="rd-onb-err">{err}</div>}
          <div className="rd-onb-foot">
            <span className="rd-onb-step">{goals.length
              ? 'Step 2 of 2'
              : 'Pick at least one'}</span>
            <button className="rd-btn grad" disabled={busy || !goals.length} onClick={save}>
              {busy?'Saving…':'Finish'}</button>
          </div>
        </>}
      </div>
    </div>
  );
}

// "Where did you find us?" (owner, 2026-10-26: "When new users sign up with a
// free account lets make them take a quick like 1 or 2 question quiz asking
// them where they found us before they can continue in the process"). The
// server marks an account at sign-up, so only accounts created since then are
// asked, and they are asked FIRST: in front of Add a channel, the onboarding
// questions and any announcement. One answer, then an optional line in their
// own words; only "Somewhere else" needs the line. NOTHING in the product
// branches on it: it is counted in the admin Onboarding tab.
//
// IT CANNOT BE SKIPPED, the same way the onboarding questions cannot: no close
// button, no Escape, a backdrop with no click handler, Continue disabled until
// there is an answer, and focus kept inside. The keys are users.FOUND_VIA; a
// test holds the two lists together.
const FOUND_VIA = [
  ['tiktok',    'TikTok',                'Which account or video?'],
  ['youtube',   'YouTube',               'Which channel or video?'],
  ['instagram', 'Instagram',             'Which account or post?'],
  ['twitter',   'X (Twitter)',           'Which account or post?'],
  ['reddit',    'Reddit',                'Which subreddit?'],
  ['discord',   'Discord',               'Which server?'],
  ['twitch',    'Twitch',                'Which streamer?'],
  ['google',    'Google search',         'What did you search for?'],
  ['ai',        'ChatGPT or another AI', 'Which one?'],
  ['friend',    'A friend',              'Who sent you?'],
  ['other',     'Somewhere else',        'Where did you find us?'],
];

function FoundUsModal({ onDone, preview = false }) {
  const [source, setSource] = useState('');
  const [detail, setDetail] = useState('');
  const [busy, setBusy]     = useState(false);
  const [err, setErr]       = useState('');
  const [sent, setSent]     = useState(null);   // the admin preview's "would send"
  const box = useRef(null);
  const row = FOUND_VIA.find(r => r[0] === source);
  const needsLine = source === 'other';
  const ready = !!source && (!needsLine || detail.trim().length >= 2);

  // Focus starts inside and Tab cycles within, as in OnboardingModal: the
  // backdrop stops a mouse, and without this a keyboard tabs straight out to
  // the page behind. Escape is deliberately not handled.
  useEffect(() => {
    if (preview) return;                 // the admin preview is not a gate
    const el = box.current;
    if (el) { const f = el.querySelector('button'); if (f) f.focus(); }
    const onKey = e => {
      if (e.key !== 'Tab' || !box.current) return;
      const items = box.current.querySelectorAll('button:not([disabled]), input');
      if (!items.length) return;
      const first = items[0], last = items[items.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
      else if (!box.current.contains(document.activeElement)) { e.preventDefault(); first.focus(); }
    };
    document.addEventListener('keydown', onKey, true);
    return () => document.removeEventListener('keydown', onKey, true);
  }, [preview]);

  const save = async () => {
    if (!ready || busy) return;
    const body = { source, detail: detail.trim() };
    // Admin preview (GET /onboarding): show what WOULD be sent, save nothing.
    if (preview) { setSent(body); return; }
    setBusy(true); setErr('');
    try {
      const r = await fetch('/onboarding/source', {
        method: 'POST', headers: {'Content-Type':'application/json'},
        body: JSON.stringify(body),
      });
      if (!r.ok) throw new Error((await r.json().catch(()=>({}))).detail || 'Could not save');
      onDone();
    } catch (e) {
      // Left open with the error: closing on a failed save would lose the
      // answer and look like it worked.
      setErr(String(e.message || e));
      setBusy(false);
    }
  };

  if (sent) {
    return (
      <div className="rd-ann-bg" role="dialog" aria-modal="true">
        <div className="rd-onb glass">
          <div className="rd-ann-k"><Icon name="sliders" size={13}/>Preview: nothing was saved</div>
          <h3>This is what a real answer would send</h3>
          <div className="sub">POST /onboarding/source. It is counted in the admin Onboarding tab and changes nothing else.</div>
          <pre className="rd-onb-pre">{JSON.stringify(sent, null, 2)}</pre>
          <div className="rd-onb-foot">
            <button className="rd-btn" onClick={()=>{ setSent(null); setSource(''); setDetail(''); }}>Start over</button>
            <button className="rd-btn grad" onClick={onDone}>Next: the onboarding questions</button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="rd-ann-bg" role="dialog" aria-modal="true" aria-labelledby="rd-fu-title">
      <div className="rd-onb glass" ref={box}>
        <div className="rd-ann-k"><Icon name={preview?'sliders':'sparkles'} size={13}/>
          {preview ? 'Preview: nothing is saved' : 'Quick question'}</div>
        <h3 id="rd-fu-title">Where did you hear about Highlightz?</h3>
        <div className="sub">One question before you start. It helps us find more people like you.</div>
        <div className="rd-onb-goals">
          {FOUND_VIA.map(([key, label]) => (
            <button key={key} className={'rd-onb-goal'+(source===key?' on':'')}
              onClick={()=>{ setSource(key); setErr(''); }} aria-pressed={source===key}>{label}</button>
          ))}
        </div>
        {row && <div className="rd-fu-more">
          <label htmlFor="rd-fu-line">{row[2]}{needsLine ? '' : ' (optional)'}</label>
          <input id="rd-fu-line" className="rd-input" maxLength={120} value={detail} autoComplete="off"
            onChange={e=>setDetail(e.target.value)} onKeyDown={e=>{ if (e.key === 'Enter') save(); }}/>
        </div>}
        {err && <div className="rd-onb-err">{err}</div>}
        <div className="rd-onb-foot">
          <span className="rd-onb-step">{!source ? 'Pick one' : (needsLine && !ready ? 'Tell us where' : 'All set')}</span>
          <button className="rd-btn grad" disabled={busy || !ready} onClick={save}>
            {busy ? 'Saving…' : 'Continue'}</button>
        </div>
      </div>
    </div>
  );
}

// Why they cancelled (owner, 2026-11-18: "When users end their subscription
// make them take a survey"). Cancelling happens on Stripe's page; the server
// hears of it from Stripe, marks the account due (/me.cancel_survey_due) and
// the question is here when Stripe sends them back. Like FoundUsModal IT
// CANNOT BE SKIPPED: no close button, no Escape, a backdrop with no click
// handler, Send disabled until there is an answer. Only "Something else"
// needs the line. The keys are users.CANCEL_REASONS; a test holds the lists
// together. Nothing in the product branches on the answer.
const CANCEL_REASONS = [
  ['too_expensive',   'It costs too much',              'What price would have worked?'],
  ['not_using',       'I was not using it enough',      'What got in the way?'],
  ['clips_quality',   'The clips were not good enough', 'What was wrong with them?'],
  ['missing_feature', 'It is missing something I need', 'What is missing?'],
  ['technical',       'It did not work properly',       'What went wrong?'],
  ['hard_to_use',     'It was too hard to use',         'Which part?'],
  ['switched',        'I moved to another tool',        'Which one?'],
  ['temporary',       'I only needed it for a while',   'Anything that would bring you back?'],
  ['other',           'Something else',                 'What was it?'],
];

function CancelSurveyModal({ due, onDone }) {
  const [reason, setReason] = useState('');
  const [detail, setDetail] = useState('');
  const [busy, setBusy]     = useState(false);
  const [err, setErr]       = useState('');
  const box = useRef(null);
  const row = CANCEL_REASONS.find(r => r[0] === reason);
  const needsLine = reason === 'other';
  const ready = !!reason && (!needsLine || detail.trim().length >= 2);
  const ends = Number((due || {}).ends_at) || 0;
  const plan = (due || {}).plan || '';
  const until = ends * 1000 > Date.now()
    ? 'Your ' + (plan ? plan + ' ' : '') + 'plan stays on until ' + new Date(ends * 1000).toLocaleDateString(undefined, {month:'long', day:'numeric'}) + '.'
    : 'Your ' + (plan ? plan + ' ' : '') + 'plan has been cancelled.';

  useEffect(() => {
    const el = box.current;
    if (el) { const f = el.querySelector('button'); if (f) f.focus(); }
    const onKey = e => {
      if (e.key !== 'Tab' || !box.current) return;
      const items = box.current.querySelectorAll('button:not([disabled]), input, a');
      if (!items.length) return;
      const first = items[0], last = items[items.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
      else if (!box.current.contains(document.activeElement)) { e.preventDefault(); first.focus(); }
    };
    document.addEventListener('keydown', onKey, true);
    return () => document.removeEventListener('keydown', onKey, true);
  }, []);

  const save = async () => {
    if (!ready || busy) return;
    setBusy(true); setErr('');
    try {
      const r = await fetch('/billing/cancel-survey', {
        method: 'POST', headers: {'Content-Type':'application/json'},
        body: JSON.stringify({ reason, detail: detail.trim() }),
      });
      if (!r.ok) throw new Error((await r.json().catch(()=>({}))).detail || 'Could not save');
      onDone(true);
    } catch (e) {
      // Left open with the error: closing on a failed save would lose the
      // answer and look like it worked.
      setErr(String(e.message || e));
      setBusy(false);
    }
  };

  return (
    <div className="rd-ann-bg" role="dialog" aria-modal="true" aria-labelledby="rd-cx-title">
      <div className="rd-onb glass" ref={box}>
        <div className="rd-ann-k"><Icon name="chat" size={13}/>One question</div>
        <h3 id="rd-cx-title">What made you cancel?</h3>
        <div className="sub">{until} One answer before you carry on. It tells us what to fix.</div>
        <div className="rd-onb-goals">
          {CANCEL_REASONS.map(([key, label]) => (
            <button key={key} className={'rd-onb-goal'+(reason===key?' on':'')}
              onClick={()=>{ setReason(key); setErr(''); }} aria-pressed={reason===key}>{label}</button>
          ))}
        </div>
        {row && <div className="rd-fu-more">
          <label htmlFor="rd-cx-line">{row[2]}{needsLine ? '' : ' (optional)'}</label>
          <input id="rd-cx-line" className="rd-input" maxLength={500} value={detail} autoComplete="off"
            onChange={e=>setDetail(e.target.value)} onKeyDown={e=>{ if (e.key === 'Enter') save(); }}/>
        </div>}
        {err && <div className="rd-onb-err">{err}</div>}
        <div className="rd-onb-foot">
          <span className="rd-onb-step">{!reason ? 'Pick one' : (needsLine && !ready ? 'Tell us what' : 'All set')}
            {ends * 1000 > Date.now() && <> · <a href="/billing/portal" style={{color:'var(--acc)'}}>Changed your mind? Keep your plan</a></>}</span>
          <button className="rd-btn grad" disabled={busy || !ready} onClick={save}>
            {busy ? 'Sending…' : 'Send'}</button>
        </div>
      </div>
    </div>
  );
}

// An announcement from the operator. In FRONT of everything — above the clip
// modal and the editor — because the whole point is that it cannot be
// missed. One at a time, oldest first when several are waiting; dismissing
// one reveals the next. Plain text with line breaks kept; React escapes it,
// so nothing the operator types can become markup.
// An announcement can carry a campaign (owner, 2026-10-25: a mass announcement
// about the clipping campaign): "See the campaign" dismisses it and opens that
// campaign's page. `onOpenCampaign` is null for an account that cannot see the
// marketplace, which then just gets Got it.
function AnnouncementModal({ a, onSeen, onOpenCampaign }) {
  useEffect(() => {
    const k = e => { if (e.key === 'Escape') onSeen(a.id); };
    window.addEventListener('keydown', k);
    return () => window.removeEventListener('keydown', k);
  }, [a.id]);
  const go = !!(a.campaign_id && onOpenCampaign);
  return (
    <div className="rd-ann-bg" role="dialog" aria-modal="true" aria-labelledby="rd-ann-title">
      <div className="rd-ann glass">
        <div className="rd-ann-k"><Icon name={a.kind==='update'?'zap':'bell'} size={13}/>{a.kind==='update'?'Update':'Announcement'}</div>
        <h3 id="rd-ann-title">{a.title}</h3>
        <div className="rd-ann-body">{a.body}</div>
        {go
          ? <div style={{display:'flex',gap:8,flexWrap:'wrap',justifyContent:'center'}}>
              <button className="rd-btn grad" onClick={()=>{ onSeen(a.id); onOpenCampaign(a.campaign_id); }} autoFocus>
                <Icon name="trophy" size={14}/>See the campaign</button>
              <button className="rd-btn" onClick={()=>onSeen(a.id)}>Got it</button>
            </div>
          : <button className="rd-btn grad" onClick={()=>onSeen(a.id)} autoFocus>Got it</button>}
      </div>
    </div>
  );
}

// A PERSONAL DISCOUNT an admin gave this account (owner, 2026-09-30). Shown on
// their next visit until they claim it, press Not now, or subscribe. Claim goes
// straight to Stripe Checkout with the code already applied; the server only
// applies it because it is this account's own offer. Same look as an
// announcement, behind one if both are waiting.
// Plan keys to the names on the pricing page. Starter is no longer sold
// (2026-11-03) but old offers and subscribers can still name it.
const PLAN_NAME = p => ({starter: 'Starter', pro: 'Pro', studio: 'Studio'})[p] || 'Pro';

function OfferModal({ offer, onDismiss }) {
  const plan = PLAN_NAME(offer.plan);
  const what = offer.headline || 'a discount';
  return (
    <div className="rd-ann-bg" role="dialog" aria-modal="true" aria-labelledby="rd-offer-title">
      <div className="rd-ann glass">
        <div className="rd-ann-k"><Icon name="sparkles" size={13}/>Just for you</div>
        <h3 id="rd-offer-title">{what} on {plan}</h3>
        <div className="rd-ann-body">Thanks for using Highlightz! Here is a little something from us.
          Code <b>{offer.code}</b> is already applied when you check out.</div>
        <div style={{display:'flex',gap:8,flexWrap:'wrap',justifyContent:'center'}}>
          <a className="rd-btn grad" href={'/billing/checkout?plan=' + (offer.plan || 'pro') + '&offer=1'}
            style={{textDecoration:'none'}} autoFocus>Claim it</a>
          <button className="rd-btn" onClick={onDismiss}>Not now</button>
        </div>
      </div>
    </div>
  );
}

// THE NOTIFICATIONS BELL (owner, 2026-10-14): "a little notification tab ...
// in like the top of the screen somewhere that displays all announcements,
// discount code offers, updates and things of that sort so users can see
// those things again if they want". The popups above are unchanged; this is
// where what they said can be found again after Got it or Not now.
//
// The list and the unread count come from GET /inbox — the server decides
// what is read. Opening the panel marks everything read. Whatever was unread
// when it opened keeps a New tag until it closes, so marking it read does not
// make the highlight vanish while it is being looked at.
const INBOX_KINDS = {
  announcement: ['bell', 'Announcement'],
  update:       ['zap', 'Update'],
  offer:        ['sparkles', 'Offer'],
  // A note to this account alone, e.g. what the admin clean-up did to it.
  notice:       ['alert', 'Notice'],
};
const inboxWhen = ts => {
  if (!ts) return '';
  const s = Math.max(0, Date.now()/1000 - ts);
  if (s < 3600)   return Math.max(1, Math.round(s/60)) + 'm ago';
  if (s < 86400)  return Math.round(s/3600) + 'h ago';
  if (s < 604800) return Math.round(s/86400) + 'd ago';
  return new Date(ts*1000).toLocaleDateString([], {month:'short', day:'numeric'});
};

function InboxItem({ item, fresh, onOpenCampaign }) {
  const [icon, label] = INBOX_KINDS[item.kind] || INBOX_KINDS.announcement;
  const offer = item.kind === 'offer';
  // An offer reads the way its popup does: "50% off your first month on Pro".
  const title = offer
    ? (item.headline || 'A discount') + ' on ' + PLAN_NAME(item.plan)
    : item.title;
  return (
    <li className={'rd-inbox-item' + (fresh ? ' fresh' : '')}>
      <div className="rd-inbox-k">
        <Icon name={icon} size={12}/><span>{label}</span>
        {fresh && <span className="rd-inbox-new">New</span>}
        <span className="rd-inbox-when">{inboxWhen(item.at)}</span>
      </div>
      <div className="rd-inbox-t">{title}</div>
      {offer
        ? <>
            <div className="rd-inbox-b">Code <b>{item.code}</b> is already applied when you check out.</div>
            <a className="rd-btn grad rd-inbox-cta"
              href={'/billing/checkout?plan=' + (item.plan || 'pro') + '&offer=1'}>Claim it</a>
          </>
        : <>
            <div className="rd-inbox-b">{item.body}</div>
            {item.campaign_id && onOpenCampaign &&
              <button className="rd-btn grad rd-inbox-cta" onClick={() => onOpenCampaign(item.campaign_id)}>See the campaign</button>}
          </>}
    </li>
  );
}

function InboxBell({ inbox, onRead, onOpenCampaign }) {
  const [open, setOpen] = useState(false);
  const [fresh, setFresh] = useState([]);
  const wrap = useRef(null);
  const bell = useRef(null);
  const items = (inbox && inbox.items) || [];
  const unread = (inbox && inbox.unread) || 0;
  // Open means read — including something that arrives while it is open,
  // which is being looked at. Tagged New all the same.
  useEffect(() => {
    if (!open || unread <= 0) return;
    const ids = items.filter(i => !i.read).map(i => i.id);
    setFresh(f => f.concat(ids.filter(id => !f.includes(id))));
    onRead();
  }, [open, unread]);
  useEffect(() => { if (!open) setFresh([]); }, [open]);
  // Closed by Escape (focus back on the bell), a click or tap outside it, or
  // the bell again.
  useEffect(() => {
    if (!open) return;
    const away = e => { if (wrap.current && !wrap.current.contains(e.target)) setOpen(false); };
    const esc = e => { if (e.key === 'Escape') { setOpen(false); if (bell.current) bell.current.focus(); } };
    document.addEventListener('mousedown', away);
    document.addEventListener('touchstart', away);
    window.addEventListener('keydown', esc);
    return () => {
      document.removeEventListener('mousedown', away);
      document.removeEventListener('touchstart', away);
      window.removeEventListener('keydown', esc);
    };
  }, [open]);
  return (
    <div className="rd-inbox" ref={wrap}>
      <button ref={bell} className={'rd-iconbtn rd-bell' + (open ? ' on' : '')} title="Notifications"
        aria-label={unread ? 'Notifications, ' + unread + ' new' : 'Notifications'}
        aria-haspopup="dialog" aria-expanded={open} onClick={() => setOpen(o => !o)}>
        <Icon name="bell" size={17}/>
        {unread > 0 && <span className="rd-bell-n" aria-hidden="true">{unread > 9 ? '9+' : unread}</span>}
      </button>
      {open &&
        <div className="rd-inbox-panel" role="dialog" aria-label="Notifications">
          <div className="rd-inbox-head">
            <b>Notifications</b>
            <button className="rd-inbox-x" aria-label="Close notifications" onClick={() => setOpen(false)}>
              <Icon name="x" size={14}/></button>
          </div>
          {items.length === 0
            ? <div className="rd-inbox-empty">Nothing here yet. Announcements, updates and offers
                from Highlightz will show up here.</div>
            : <ul className="rd-inbox-list">
                {items.map(i => <InboxItem key={i.id} item={i} fresh={fresh.includes(i.id)}
                  onOpenCampaign={onOpenCampaign ? (id => { setOpen(false); onOpenCampaign(id); }) : null}/>)}
              </ul>}
        </div>}
    </div>
  );
}

// AUTO-EDIT ON A CLIP, admin test (owner, 2026-09-23). FULLY AUTOMATIC since
// 2026-09-28: the manual hook picker that used to live here is gone ("I want it
// to be fully auto after a user accepts a clip"). One button renders the same
// edit Autopilot makes, with the template chosen in Autopilot > Auto Edit
// settings, into the library and posts nothing.
//
// LIVE: each render step arrives as clip_updated, which App already applies to
// the card and to this window — this component keeps no copy, it re-reads `clip`.
function AutoEditPanel({ clip }) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const post = async (url, body) => {
    setBusy(true); setErr('');
    try {
      const r = await fetch(url, {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body || {})});
      if (!r.ok) { const j = await r.json().catch(()=>({})); setErr(j.detail || ('Failed (' + r.status + ')')); }
    } catch (e) { setErr('Could not reach the server.'); }
    setBusy(false);
  };
  const ae = clip.auto_edit || {};
  const rendering = ae.status === 'rendering';
  return (
    <div style={{marginTop:24,paddingTop:16,borderTop:'1px solid rgba(255,255,255,.08)'}}>
      <div className="rd-eyebrow" style={{marginBottom:12}}>Auto-edit · admin test</div>
      <div style={{display:'flex',gap:16,alignItems:'center',flexWrap:'wrap'}}>
        <button className="rd-btn grad sm" disabled={busy || rendering}
          onClick={()=>post('/clips/' + clip.id + '/auto-edit', {captions: true})}>
          <Icon name="sparkles" size={13}/>{rendering ? 'Rendering…' : ae.status === 'ready' ? 'Make it again' : 'Make auto-edit'}</button>
        <div style={{fontSize:12,color:'var(--fg-3)',lineHeight:1.5,flex:1,minWidth:200}}>
          Edited automatically with your Auto Edit template. Nothing to pick.
        </div>
      </div>
      {err && <div className="rd-dl-note" style={{color:'var(--danger)'}}>{err}</div>}
      {rendering && <div className="rd-dl-note"><b>Rendering on the server.</b> A few minutes —
        started {new Date(ae.at * 1000).toLocaleTimeString()}. It lands here and in your library on its own.</div>}
      {ae.status === 'failed' && <div className="rd-dl-note"><b>That render failed.</b> {ae.error || ''}</div>}
      {ae.status === 'ready' && ae.upload_id && <div style={{marginTop:16,display:'flex',gap:16,alignItems:'flex-start',flexWrap:'wrap'}}>
        <video key={ae.upload_id} src={'/uploads/' + ae.upload_id + '/file'} controls playsInline preload="metadata"
          style={{width:220,aspectRatio:'9/16',background:'#000',borderRadius:8,display:'block'}}/>
        <div style={{fontSize:12,color:'var(--fg-2)',lineHeight:1.6,flex:1,minWidth:160}}>
          <div style={{color:'var(--fg)',fontWeight:600,marginBottom:4}}>Your auto-edit</div>
          {ae.seconds ? <div>{ae.seconds}s{ae.captions ? ', ' + ae.captions + ' captions' : ''}.</div> : null}
          {ae.note ? <div style={{color:'var(--pending)'}}>{ae.note}</div> : null}
          <div>Saved to your library — nothing was posted.</div>
          <a href={'/uploads/' + ae.upload_id + '/file?download=1'} download className="rd-btn sm"
            style={{textDecoration:'none',marginTop:8,display:'inline-flex'}}><Icon name="download" size={13}/>Download</a>
        </div>
      </div>}
    </div>
  );
}

function ClipModal({ clip, onClose, onApprove, onReject, onEdit, onPost, isAdmin, featured, onFeature }) {
  // Retry counter for the Twitch iframe. Declared BEFORE the null-clip early
  // return: hooks must run on every render or React errors when the modal
  // opens (same trap documented on the VOD plan gate).
  const [playerTry, setPlayerTry] = useState(0);
  useEffect(()=>{ setPlayerTry(0); },[clip&&clip.id]);
  // Above the early return for the same reason playerTry is: this component is
  // always mounted and renders null when there is no clip, so a hook below the
  // return would run on some renders and not others.
  usePlayerOpen(!!clip);
  // A KICK HIGHLIGHT PLAYS ONLY FROM OUR COPY. It is a viewer's clip on Kick,
  // and Kick offers no player to embed, so opening one whose video is not on
  // our disk (the first fetch failed, or the file was cleared to make room)
  // asks for it. Once per opening: after a failure the "Get it from Kick"
  // button below is the retry, not a loop. Above the early return, as hooks
  // must be.
  // A CLIP CUT FROM A VOD (2026-12-18) likewise: its video was cleared to make
  // room, so opening it cuts the same stretch again rather than falling back
  // to the whole stream.
  // THE FILE THE TAB BELIEVES IN MAY BE GONE (2026-12-23). `has_file` is what
  // the server said when the clip arrived; the size cap clears unreviewed
  // videos later, and until that day nothing told the tab, so the player
  // asked for a file that was not there and sat dead at 0:00 with Download,
  // Edit and Post beside it. Tabs are told now (clip_updated), and this is
  // the belt to that pair of braces: a video that will not load is taken off
  // the screen at once, in favour of the platform's own player when there is
  // one, and the server is asked what is true of this clip (hz_clip_check,
  // owned by App). When it answers "no file", the lines below do what they
  // always did: a VOD cut is cut again, a Twitch clip plays from Twitch.
  // Once per file: a video that is there and still will not play is not
  // asked for again and again.
  const [fileFailed, setFileFailed] = useState(false);
  const checkedFile = useRef('');
  useEffect(()=>{ setFileFailed(false); },[clip&&clip.id, clip&&clip.file_state]);
  const onFileError = ()=>{
    if(!clip) return;
    setFileFailed(true);
    if(checkedFile.current === clip.id) return;
    checkedFile.current = clip.id;
    window.dispatchEvent(new CustomEvent('hz_clip_check',{detail:{id:clip.id}}));
  };
  useEffect(()=>{ if(!clip) checkedFile.current = ''; },[clip&&clip.id]);
  const askedFetch = useRef('');
  useEffect(()=>{
    if(!clip){ askedFetch.current = ''; return; }
    const refetch = (clip.platform==='kick' && clip.suggested) || !!clip.vod_cut;
    if(!refetch || clip.has_file || !clip.fetchable) return;
    if(clip.file_state==='fetching' || askedFetch.current===clip.id) return;
    askedFetch.current = clip.id;
    window.dispatchEvent(new CustomEvent('hz_fetch_clip',{detail:{id:clip.id}}));
  },[clip&&clip.id, clip&&clip.has_file, clip&&clip.fetchable, clip&&clip.file_state]);
  if (!clip) return null;
  const score = Math.round(clip.score||clip.trigger_score||0);  // VOD clips carry 'score'; both are 0-100
  const dur = fmtDur(clip.duration_seconds);
  const time = fmtTime(clip.created_at);
  const title = clip.clip_title||clip.stream_title||'Live Stream';
  const embed = clip.embed_url || '';
  const twHref = clip.twitch_url || '';
  const pic = clipPic(clip);
  const thumb = clip.thumbnail_url || pic;
  // Inline playback everywhere, phones included. (The old ≤700px thumbnail
  // fallback dated from Twitch's autoplay-related #4000 mobile error; with
  // autoplay=false + tap-to-play the embed works on modern mobile browsers,
  // and the "Player not loading? Watch on Twitch" link below stays as the
  // escape hatch for any device that still refuses.)
  // AGE-RESTRICTED CLIPS GET NO IFRAME AT ALL.
  //
  // Twitch gates mature content behind an age confirmation, and inside a
  // third-party frame it cannot make one: the viewer's Twitch session is a
  // third-party cookie, which browsers block, so the player has no way to know
  // who is watching and refuses. The clip is fine — it plays on Twitch, where
  // that session is first-party. What we were rendering was a black box with a
  // play button that could never work.
  //
  // So do not render it. Send them where it plays, and say why in one line.
  const gated = !!clip.age_restricted;
  // A YOUTUBE MOMENT (2026-12-23) is not a clip and has no file: it is a
  // second in the broadcast, and its embed is YouTube's own player starting
  // there. Nothing below about files, fetching or Twitch applies to it.
  const yt = clip.platform === 'youtube';
  // A VOD scan's clip plays as the file it was cut into, never as the whole
  // broadcast (owner, 2026-12-18: "I want it to send an actual clip"). Its
  // embed, if any, is only for when that file is gone.
  const vodFile = !!clip.is_vod_moment && !!clip.has_file && !fileFailed;
  // Being cut again from its VOD right now: one line says so, in place of
  // the platform's own "no video" lines.
  const vodRecut = !!clip.vod_cut && (clip.file_state==='fetching' || clip.file_state==='pending');
  const embedSrc = (embed && !gated && !vodFile)
    ? (yt ? embed : embed + (embed.indexOf('?')>=0?'&':'?') + 'parent=' + location.hostname + '&autoplay=false')
    : '';
  // With no inline embed (no embed_url stored) the clip can only play on
  // Twitch — make the whole media area a tap target so it opens even when the
  // thumbnail image is broken (the old absolutely-positioned play link was an
  // unreliable hit target on mobile once the broken <img> collapsed).
  // Which now includes every gated clip, so the whole media area opens Twitch.
  // A Kick clip has no embed and no clip page: it is the file Highlightz cut
  // from live capture, played right here, and it links out to the channel.
  const fileSrc = (!embedSrc && clip.has_file && !fileFailed) ? '/clips/' + clip.id + '/file' : '';
  const outHref = twHref || clip.platform_url || '';
  const outName = platLabel(clip.platform);
  // A KICK CLIP IS NEVER ON KICK. It exists only as the file Highlightz cut, so
  // with no file there is nothing to open: no tap-through, no play ring, and
  // never the "plays on Kick" line. Until 2026-11-10 a mature-flagged Kick
  // channel got the gated banner above in the minute between the clip being
  // caught and its video landing, and the user followed "Watch on Kick" to a
  // channel page with no clip on it (sexylexy____, r2m_world: "it says it's
  // not available and to watch it on kick. Then you go on kick and it's not
  // there either"). Every one of that channel's clips had its file.
  const kick = clip.platform === 'kick';
  // THE SAME IS TRUE OF A TWITCH MOMENT TWITCH WOULD NOT CLIP. It was kept as
  // the video Highlightz recorded (file_only, TWITCH_FILE_FALLBACK), so it is
  // not on Twitch: no tap-through, no "plays on Twitch", and its own line
  // under the player saying what it is.
  const fileOnly = kick || !!clip.file_only;
  const canLinkOut = !embedSrc && !fileSrc && !!outHref && !fileOnly;
  const openClip = () => { if (outHref) window.open(outHref, '_blank', 'noopener'); };
  const sigMap = {};
  for (const s of (clip.trigger_signals||[])) {
    const k = (s.type||'').replace('SignalType.','');
    sigMap[k] = (s.value||0)*100;
  }
  // A YouTube moment is found from chat alone: there is no sound to measure.
  const sigKeys = ['CHAT_VELOCITY','KEYWORD','SENTIMENT'].concat(clip.platform === 'youtube' ? [] : ['AUDIO_SPIKE']);
  const sug = !!clip.suggested;

  return (
    <div className="rd-modal-bg" onClick={onClose}>
      <div className="rd-modal" onClick={e=>e.stopPropagation()}>
        <div className="rd-modal-media" style={canLinkOut?{cursor:'pointer'}:undefined} onClick={canLinkOut?openClip:undefined}>
          {embedSrc
            ? <iframe key={playerTry} src={embedSrc+'&_r='+playerTry} allow="autoplay; fullscreen; encrypted-media; picture-in-picture" allowFullScreen frameBorder="0" scrolling="no" style={{position:'absolute',inset:0,width:'100%',height:'100%',background:'#000'}}/>
            : fileSrc
              ? <video src={fileSrc} poster={pic || undefined} controls playsInline preload="metadata" onError={onFileError} style={{position:'absolute',inset:0,width:'100%',height:'100%',background:'#000',objectFit:'contain'}}/>
            : thumb
              ? <><img key={thumb + '|' + pic} src={hiResThumb(thumb)} data-orig={hiResThumb(thumb)!==thumb?thumb:''} data-local={pic && pic!==thumb ? pic : ''} alt="" onError={e=>thumbFallback(e, clip.channel)} style={{position:'absolute',inset:0,width:'100%',height:'100%',objectFit:'cover'}}/>{canLinkOut&&<div className="rd-modal-play"><span className="ring"><Icon name="play" size={26}/></span></div>}</>
              : <><div className="thumb" style={{background:thumbFor(clip.channel)}}/>{canLinkOut&&<div className="rd-modal-play"><span className="ring"><Icon name="play" size={26}/></span></div>}</>}
          <button className="rd-modal-close" onClick={e=>{e.stopPropagation();onClose();}}><Icon name="x" size={16}/></button>
          {sug
            ? <span className="rd-sugbadge" style={{top:14,right:60}}><Icon name="trending" size={12}/>Highlight</span>
            : <span className="rd-scorebadge" style={{top:14,right:60}}><span className="pip" style={{background:scoreColor(score)}}/>{score}% trigger</span>}
        </div>

        {vodRecut && !fileSrc &&
          <div style={{padding:'8px 12px',fontSize:12,textAlign:'center',background:'rgba(99,102,241,.10)',borderBottom:'1px solid rgba(255,255,255,.06)'}}>
            <span style={{color:'var(--fg-3)'}}><b style={{color:'var(--fg)'}}>Cutting this clip from the VOD.</b> It plays here in a few seconds, no need to refresh.</span>
          </div>}
        {/* Only when the flag actually stops playback: a Twitch clip with no
            local file. A Kick clip is a file Highlightz cut and plays right
            here, mature flag or not — "plays on Twitch" under a Kick clip
            was a real bug report (2026-09-15). */}
        {!vodRecut && fileOnly && !fileSrc && <div style={{display:'flex',alignItems:'center',justifyContent:'center',flexWrap:'wrap',gap:12,padding:'8px 12px',fontSize:12,background:(clip.file_state === 'pending' || (kick && sug)) ? (kick ? 'rgba(83,252,24,.08)' : 'rgba(99,102,241,.10)') : 'rgba(255,255,255,.05)',borderBottom:'1px solid rgba(255,255,255,.06)'}}>
          {/* A Kick Highlight is a viewer's clip that Kick hosts: its video is
              fetched, never cut, so none of the lines below are true of it. */}
          {kick && clip.is_vod_moment && !sug
            ? <><span style={{color:'var(--fg-3)'}}><b style={{color:'var(--fg)'}}>At {clip.timestamp} in the VOD.</b> Kick has no player we can show here, so it plays on Kick.</span>
                {outHref && <a href={outHref} target="_blank" rel="noopener" className="rd-btn sm" style={{textDecoration:'none',flexShrink:0}}>Open the VOD on Kick ↗</a>}</>
            : kick && sug
            ? ((clip.file_state === 'fetching' || clip.file_state === 'pending')
              ? <span style={{color:'var(--fg-3)'}}><b style={{color:'var(--fg)'}}>Getting the video from Kick.</b> A viewer clipped this on Kick. It plays here in a few seconds, no need to refresh.</span>
              : clip.fetchable
              ? <><span style={{color:'var(--fg-3)'}}><b style={{color:'var(--fg)'}}>The video isn't here yet.</b> A viewer clipped this on Kick.</span>
                  <button className="rd-btn sm" onClick={()=>window.dispatchEvent(new CustomEvent('hz_fetch_clip',{detail:{id:clip.id}}))}>Get it from Kick</button></>
              : <span style={{color:'var(--fg-3)'}}><b style={{color:'var(--fg)'}}>No video for this clip.</b> A viewer clipped this on Kick, and Highlightz can't get its video right now.</span>)
            : clip.file_state === 'pending'
            ? <span style={{color:'var(--fg-3)'}}><b style={{color:'var(--fg)'}}>Cutting the video now.</b> It plays here the moment it lands, usually within a minute or two. No need to refresh.</span>
            : kick
            ? <span style={{color:'var(--fg-3)'}}><b style={{color:'var(--fg)'}}>No video for this clip.</b> A Kick clip exists only as the file Highlightz recorded, so it is not on Kick either.</span>
            : <span style={{color:'var(--fg-3)'}}><b style={{color:'var(--fg)'}}>No video for this clip.</b> Twitch would not make this clip, so it exists only as the file Highlightz recorded, and it is not on Twitch either.</span>}
        </div>}
        {gated && !fileOnly && !fileSrc && <div style={{display:'flex',alignItems:'center',justifyContent:'center',gap:12,padding:'8px 12px',fontSize:12,background:'rgba(250,204,21,.10)',borderBottom:'1px solid rgba(250,204,21,.22)'}}>
          <span style={{color:'var(--pending)',fontWeight:600,display:'inline-flex',alignItems:'center',gap:4}}>
            <Icon name="zap" size={13}/>Age-restricted on {outName}
          </span>
          <span style={{color:'var(--fg-3)'}}>It cannot play here, but it plays on {outName}.</span>
          {outHref && <a href={outHref} target="_blank" rel="noopener" className="rd-btn sm"
            style={{textDecoration:'none',flexShrink:0}}>Watch on {outName} ↗</a>}
        </div>}
        {yt && <div style={{display:'flex',alignItems:'center',justifyContent:'center',flexWrap:'wrap',gap:12,padding:'8px 12px',fontSize:12,background:'rgba(255,90,82,.10)',borderBottom:'1px solid rgba(255,255,255,.06)'}}>
          <span style={{color:'var(--fg-3)'}}>{clip.start_seconds >= 0
            ? <><b style={{color:'var(--fg)'}}>A moment in the broadcast, played by YouTube.</b> It starts where chat took off.</>
            : <><b style={{color:'var(--fg)'}}>YouTube did not say where in the broadcast this was.</b> The player opens the broadcast itself.</>}</span>
          {embedSrc && <button className="rd-btn sm" onClick={()=>setPlayerTry(t=>t+1)}>Reload player</button>}
          {outHref && <a href={outHref} target="_blank" rel="noopener" style={{color:'var(--acc)',textDecoration:'none',fontWeight:600}}>Open on YouTube ↗</a>}
        </div>}
        {embedSrc && !yt && <div style={{display:'flex',alignItems:'center',justifyContent:'center',gap:12,padding:'8px 12px',fontSize:12,background:'rgba(99,102,241,.10)',borderBottom:'1px solid rgba(255,255,255,.06)'}}>
          <span style={{color:'var(--fg-3)'}}>Player showing an error?</span>
          <button className="rd-btn sm" onClick={()=>setPlayerTry(t=>t+1)}>Reload player</button>
          {twHref && <a href={twHref} target="_blank" rel="noopener" style={{color:'var(--acc)',textDecoration:'none',fontWeight:600}}>Watch on Twitch ↗</a>}
        </div>}
        {fileSrc && clip.platform === 'kick' && <div style={{display:'flex',alignItems:'center',justifyContent:'center',gap:12,padding:'8px 12px',fontSize:12,background:'rgba(83,252,24,.08)',borderBottom:'1px solid rgba(255,255,255,.06)'}}>
          <span style={{color:'var(--fg-3)'}}>{sug ? 'A viewer clipped this on Kick. It downloads, edits and posts like any clip.' : 'Captured by Highlightz from the live broadcast.'}</span>
          {outHref && <a href={outHref} target="_blank" rel="noopener" style={{color:'#53fc18',textDecoration:'none',fontWeight:600}}>Open channel on Kick ↗</a>}
        </div>}
        {fileSrc && !kick && clip.file_only && <div style={{display:'flex',alignItems:'center',justifyContent:'center',flexWrap:'wrap',gap:12,padding:'8px 12px',fontSize:12,background:'rgba(99,102,241,.10)',borderBottom:'1px solid rgba(255,255,255,.06)'}}>
          <span style={{color:'var(--fg-3)'}}>Twitch would not make this clip, so this is the video Highlightz recorded from the live broadcast. It downloads, edits and posts like any clip.</span>
          {outHref && <a href={outHref} target="_blank" rel="noopener" style={{color:'var(--acc)',textDecoration:'none',fontWeight:600}}>Open channel on Twitch ↗</a>}
        </div>}

        <div className="rd-modal-body">
          <div className="rd-modal-head">
            <span className="av">{initials(clip.channel)}</span>
            <div style={{flex:1}}><h3>{title}</h3><div className="mt">{clip.channel} · {clip.game||'stream'} · {time}</div></div>
            <span className={'rd-status '+clip.status}>{clip.status}</span>
          </div>
          <div className="rd-modal-grid">
            <div>
              {/* A suggestion did NOT fire, so it has no signals — sigKeys is
                  a fixed list of four and would have rendered four bars at 0%
                  under a heading claiming this is why the detector triggered.
                  That is a fabricated explanation of a decision nothing made.
                  The honest panel says what actually put the clip here. */}
              <div className="rd-eyebrow" style={{marginBottom:12}}>{sug?'Why it is here':'Why it fired'}</div>
              {sug
                ? <div style={{fontSize:12,lineHeight:1.65,color:'var(--fg-2)'}}>
                    {/* WHAT HIGHLIGHTZ DID, not who else was involved. This
                        panel used to name the viewer whose clip it is and end
                        on "Highlightz did not create it" — accurate about the
                        file, and it made the product sound like a middleman on
                        the one screen where it is doing its most distinctive
                        work. The detection IS ours: a second detector watching
                        audience behaviour instead of chat and audio. That is
                        what this now says. */}
                    <p style={{margin:'0 0 8px'}}>
                      <b style={{color:'var(--fg)'}}>Highlightz flagged this moment</b>
                      {clip.clipper_count>1
                        ? <> from an unusually strong spike in audience interest.</>
                        : <> from a spike in audience interest.</>}
                    </p>
                    <p style={{margin:'0 0 8px'}}>
                      {/* NOT "every signal on the left" — on a suggestion this
                          text replaces the signal bars, so there is no left to
                          point at. Caught by looking at the rendered modal. */}
                      It did not come from the usual score. Chat volume,
                      keywords and audio are proxies for whether a moment landed
                      with the people watching; this detector measures that
                      directly, so it catches moments the formula rates low.
                    </p>
                    <p style={{margin:0,color:'var(--fg-3)'}}>
                      Approving it keeps it in your library like any other clip.
                    </p>
                  </div>
                : sigKeys.map(k=>{
                    const v=sigMap[k]||0;
                    return <div className="rd-sigbar" key={k}>
                      <div className="sh"><span className="sk">{signalLabel(k)}</span><span className="sv" style={{color:scoreColor(v)}}>{v.toFixed(0)}%</span></div>
                      <div className="st"><div className="sf" style={{width:v+'%'}}/></div>
                    </div>;
                  })}
            </div>
            <div>
              <div className="rd-eyebrow" style={{marginBottom:12}}>Details</div>
              <div className="rd-meta-row"><span className="mk">Duration</span><span className="mv">{dur||'—'}</span></div>
              <div className="rd-meta-row"><span className="mk">Platform</span><span className="mv">{platLabel(clip.platform)}</span></div>
              <div className="rd-meta-row"><span className="mk">Game</span><span className="mv">{clip.game||'—'}</span></div>
              <div className="rd-meta-row"><span className="mk">Captured</span><span className="mv">{time}</span></div>
              {/* The clipper count reframed as what it is to a reviewer: how
                  strong the signal was. The raw number named other people's
                  actions; the word names our measurement, and it is the part
                  that actually helps somebody decide. */}
              {sug && clip.clipper_count>0 && <div className="rd-meta-row"><span className="mk">Audience signal</span>
                <span className="mv" style={{color:'var(--pending)'}}>{clip.clipper_count>2?'Very strong':clip.clipper_count>1?'Strong':'Detected'}</span></div>}
              {clip.virality_score>0 && <div className="rd-meta-row"><span className="mk">Virality</span><span className="mv">{Math.round(clip.virality_score)}%</span></div>}
              {twHref && <a href={twHref} target="_blank" rel="noopener" className="rd-btn grad sm" style={{textDecoration:'none',marginTop:12,width:'100%',justifyContent:'center'}}><Icon name="play" size={14}/>Open on Twitch</a>}
              {/* The file Highlightz captured. Free plans included — the
                  paywall is on editing and scheduling, not on keeping a clip
                  the product caught for you.

                  ALWAYS SAYS SOMETHING. This is the screen a person opens
                  because they want the file, so "no button" is the one answer
                  it must never give: it reads as a broken feature rather than
                  as an absent file, and there is no way to tell from the
                  outside which it was. The card can stay quiet — a grid of
                  dead controls is noise — but here there is room to name the
                  reason.

                  Nothing here points at Twitch. These clips are of OTHER
                  people's channels, and Twitch's own download is a
                  broadcaster's control in their Creator Dashboard — telling a
                  clipper to go and get it there sends them somewhere the
                  button does not exist. */}
              {yt
                ? <>
                    {outHref && <a href={outHref} target="_blank" rel="noopener" className="rd-btn grad sm"
                      style={{textDecoration:'none',marginTop:12,width:'100%',justifyContent:'center'}}>
                      <Icon name="play" size={14}/>Open on YouTube</a>}
                    <div className="rd-dl-note" style={{marginTop:8}}><b>A moment, not a file.</b> YouTube
                      does not let Highlightz record its streams, so this plays on YouTube and cannot
                      be downloaded, edited or posted from here. To share it, use the Clip button
                      under the video on YouTube.</div>
                  </>
                : clip.file_state === 'pending'
                ? <div className="rd-dl-note"><b>Preparing the download…</b> Highlightz cuts
                    the video a few seconds after the moment ends. This turns into a
                    download button on its own — no need to reload.</div>
                : clip.file_state === 'fetching'
                ? <div className="rd-dl-note"><b>Getting the video from {outName}…</b> A few
                    seconds. The download starts by itself when it lands.</div>
                : clip.has_file
                ? <a href={'/clips/'+clip.id+'/file?download=1'} download
                    className="rd-btn sm" style={{textDecoration:'none',marginTop:8,width:'100%',justifyContent:'center'}}>
                  <Icon name="download" size={14}/>Download clip</a>
                : clip.fetchable
                ? <>
                    {/* No file, but one can be had. Same button, and it fetches
                        the clip from Twitch first — see the hz_fetch_clip
                        listener in App. The reasons below only apply to clips
                        that cannot be fetched at all. */}
                    <button className="rd-btn sm"
                      style={{marginTop:8,width:'100%',justifyContent:'center'}}
                      onClick={()=>window.dispatchEvent(new CustomEvent('hz_fetch_clip',{detail:{id:clip.id,download:true}}))}>
                      <Icon name="download" size={14}/>Download clip</button>
                    <div className="rd-dl-note" style={{marginTop:8}}>Highlightz fetches
                      this one from {outName} when you ask — a few seconds, then it downloads.</div>
                  </>
                : <div className="rd-dl-note">
                    {clip.is_vod_moment
                      ? <><b>No video for this moment.</b> It is a point in a past stream that
                          the VOD scan found, at {clip.timestamp}; it plays in the VOD.</>
                      : clip.file_state === 'off'
                      ? <><b>No file for this clip.</b> Highlightz was not holding video when
                          this moment was caught, so there is nothing to download. Clips caught
                          from here on come with an MP4.</>
                      : clip.file_state === 'expired' && clip.platform === 'kick'
                      ? <><b>This clip's video is gone.</b> A Kick clip exists only as the file
                          Highlightz recorded from the live stream, and videos are held for a
                          limited time to make room for new ones. Download or post the ones you
                          want soon after they land; approved clips are kept the longest.</>
                      : clip.file_only && clip.file_state !== 'off'
                      ? <><b>This clip's video is gone.</b> Twitch would not make this clip, so
                          it existed only as the file Highlightz recorded from the live stream,
                          and videos are held for a limited time to make room for new ones.
                          Download or post the ones you want soon after they land; approved
                          clips are kept the longest.</>
                      : clip.file_state === 'expired' && clip.file_cleared_at
                      ? <><b>This video was cleared.</b> After a week away, saved clip videos
                          on Free are cleared to free up space. The clip itself is still
                          here — only the downloadable file is gone.</>
                      : clip.file_state === 'expired'
                      ? <><b>This download has expired.</b> Video is held for a few days
                          and then cleared to make room for new clips, so grab the ones you
                          want soon after they land. The clip itself is unaffected — only
                          the downloadable file is gone.</>
                      : <><b>No file for this clip.</b> Highlightz keeps the video only for
                          moments it captured live, and the buffer did not cover this one —
                          usually a stream reconnect, or monitoring that had just started.
                          Later clips on this channel should download normally.</>}
                  </div>}
              {/* The other half of "never leave the site": the file is already
                  on our disk, so this hands it to the editor without a
                  download and a re-upload. Only rendered when the Editor is
                  reachable for this account — see the onEdit gate in App. */}
              {(clip.has_file || clip.fetchable) && onEdit && <button className="rd-btn grad sm"
                  style={{marginTop:8,width:'100%',justifyContent:'center'}}
                  onClick={()=>{onEdit(clip);onClose()}}>
                <Icon name="sliders" size={14}/>Edit clip</button>}
              {(clip.has_file || clip.fetchable) && onPost && <button className="rd-btn sm"
                  style={{marginTop:8,width:'100%',justifyContent:'center'}}
                  onClick={()=>{onPost(clip);onClose()}}>
                <Icon name="upload" size={14}/>Post now</button>}
              {clip.status==='pending' && <div className="rd-modal-actions">
                <button className="rd-btn live sm" onClick={()=>{onApprove(clip.id);onClose()}}><Icon name="check" size={14}/>Approve</button>
                <button className="rd-btn danger sm" onClick={()=>{onReject(clip.id);onClose()}}><Icon name="x" size={14}/>Reject</button>
              </div>}
              {isAdmin && clip.status==='approved' && clip.platform==='twitch' && onFeature &&
                <button className="rd-btn sm" style={{marginTop:8,width:'100%',justifyContent:'center',
                    background:featured?'rgba(255,194,92,.14)':'rgba(184,106,220,.14)',
                    border:featured?'1px solid rgba(255,194,92,.35)':'1px solid rgba(184,106,220,.35)',
                    color:featured?'var(--pending)':'var(--acc)'}}
                  onClick={()=>onFeature(clip.id)}>
                  <Icon name="sparkles" size={13}/>{featured?'Remove from landing page':'Feature on landing page'}
                </button>}
            </div>
          </div>
          {isAdmin && clip.has_file && <AutoEditPanel clip={clip}/>}
        </div>
      </div>
    </div>
  );
}


function CullPanel({ clips, activePlatform = 'twitch', onDone }) {
  const [thresh, setThresh] = React.useState(50);
  const [busy, setBusy]     = React.useState(false);
  // The SAME set the endpoint acts on, or the preview is a lie about what the
  // button is going to do. Pending only (approved clips are the library, not
  // the inbox) and never crowd suggestions, which carry score 0 because nothing
  // scored them — counting them here would promise to delete every one of them
  // at any threshold above zero.
  const clipsArr = Object.values(clips).filter(c => c.status === 'pending' && !c.suggested);
  const clipScore = c => parseFloat(c.score||0) || parseFloat(c.trigger_score||0);
  const keep   = clipsArr.filter(c => clipScore(c) >= thresh).length;
  const remove = clipsArr.filter(c => clipScore(c) < thresh).length;
  const run = async () => {
    if (!remove) return;
    setBusy(true);
    // THE PLATFORM TRAVELS WITH IT. `clips` here is already the active
    // platform's, so the preview count was right while the server culled
    // both sides -- the number and the deletion disagreed.
    await fetch('/clips/bulk-cull', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({min_score: thresh, platform: activePlatform})});
    setBusy(false);
    onDone();
  };
  return (
    <div className="cull-panel glass">
      <div className="cull-row">
        <span className="cull-lbl">Keep clips scoring above</span>
        <span className="cull-val" style={{color:scoreColor(thresh)}}>{thresh}</span>
      </div>
      <input type="range" min="0" max="100" value={thresh} onChange={e=>setThresh(+e.target.value)} className="cull-slider"/>
      <div className="cull-preview">
        <span style={{color:'var(--live)'}}>✓ {keep} kept</span>
        <span style={{color:'var(--danger)'}}>✕ {remove} removed</span>
      </div>
      {remove > 0
        ? <button className="rd-btn danger sm" onClick={run} disabled={busy} style={{width:'100%',justifyContent:'center'}}>
            {busy ? 'Removing…' : `Remove ${remove} clip${remove===1?'':'s'}`}
          </button>
        : <div style={{fontSize:12,color:'var(--fg-2)',textAlign:'center'}}>All clips meet this threshold</div>}
    </div>
  );
}

/* Adding a streamer lives on Live Streams, not Clip Review. Review is for
   judging clips; putting the add box there meant the two jobs shared one
   screen and neither tab said what it was for. Lifted verbatim so the
   suggestion dropdown keeps its exact focus/blur/escape behaviour. */
/* FREE'S WATCHING HOURS (owner, 2026-11-19: "the free tiers only getting 5
   hours a week and they can pay for more and lets have it be 1$ an hour").
   `wh` is /me.watch_hours (src/billing/watch_hours.py), kept current by the
   `watch_hours` event once a minute while a channel is live, on a purchase
   and on a pause, and by refetchAll on every reconnect. Null on a plan with
   no meter, and then none of this renders. */
function fmtHours(s) {
  s = Math.max(0, Math.round(s || 0));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60);
  return h ? h + 'h' + (m ? ' ' + m + 'm' : '') : m + 'm';
}
// What is left NOW: once the reset has passed the week's free hours are back,
// even before the server has said so (an open tab across Monday 00:00 UTC).
function whLeft(wh, nowMs) {
  const reset = nowMs / 1000 >= wh.resets_at;
  const free = reset ? wh.free_s : wh.free_left_s;
  return {free, paid: wh.paid_left_s || 0, total: free + (wh.paid_left_s || 0),
          resetsAt: reset ? wh.resets_at + 7 * 86400 : wh.resets_at};
}
function openBuyHours() { window.dispatchEvent(new CustomEvent('hz_buy_hours')); }
function WatchHoursMeter({ wh }) {
  if (!wh) return null;
  const l = whLeft(wh, Date.now());
  const out = l.total <= 0;
  const pct = wh.free_s ? Math.max(0, Math.min(100, l.free / wh.free_s * 100)) : 0;
  const reset = new Date(l.resetsAt * 1000).toLocaleString([], {weekday: 'short', hour: 'numeric', minute: '2-digit'});
  return (
    <div className={'rd-wh' + (out ? ' out' : '')}>
      <div className="rd-wh-top">
        <span><b>{fmtHours(l.free)}</b> of {Math.round(wh.free_s / 3600)}h free watching left this week
          {l.paid > 0 && <> · <b>{fmtHours(l.paid)}</b> bought</>}</span>
        <button className="rd-btn sm grad" onClick={openBuyHours}>Buy hours</button>
      </div>
      <div className="rd-wh-bar"><i style={{width: pct + '%'}}/></div>
      <div className="rd-wh-sub">{out
        ? 'Out of hours, so your channel is paused. Buy hours to keep watching, or it starts again ' + reset + '.'
        : 'Counts only while a channel is live. The free hours reset ' + reset + '.'}</div>
    </div>);
}
// FREE'S WATCHING LEFT, in the top bar on every screen (owner, 2026-11-20:
// "make sure new users will have a counter on the top as well showing how
// much time they have to use left"). Only for an account the meter counts:
// me.watch_hours is null for every other one (paid, trial, staff, and the
// accounts grandfathered in), so they see nothing. It moves with the
// watch_hours event (once a minute while one of their channels is live, and
// on every pause, purchase and restart) and with /me in refetchAll, so it is
// right after a reconnect too. A press opens Buy hours.
// THE END OF FREE (owner, 2026-12-26: "give the people using it 2 weeks to keep
// it free after that they have to pay"). /me.free says where this account
// stands (plans.free_state): inside its two weeks, past them, or never had
// Free. On every screen until it picks a plan. The date is in the viewer's own
// clock and the days are counted here, so a tab left open for a week is right;
// App re-reads /me at the moment the two weeks end.
function FreeEndBar({ free }) {
  if (!free) return null;
  const entry = free.entry || {};
  const offer = (entry.label || 'Basic') + ' is ' + (entry.price_words || '$5 a month');
  let lead, rest;
  if (free.ends_at) {
    const day = new Date(free.ends_at * 1000).toLocaleDateString(undefined, {month: 'long', day: 'numeric'});
    const d = Math.max(0, Math.ceil((free.ends_at * 1000 - Date.now()) / 86400000));
    lead = 'The Free plan ends on ' + day + (d <= 1 ? ', today or tomorrow.' : ', in ' + d + ' days.');
    rest = 'After that you need a plan to keep clipping. ' + offer + '.';
  } else if (free.ended_at) {
    lead = 'Your Free plan has ended.';
    rest = 'Your channels are paused, not removed, and your clips are still here. Pick a plan to carry on: ' + offer + '.';
  } else {
    lead = 'Pick a plan to start clipping.';
    rest = offer + '.';
  }
  return (
    <div className="rd-freebar">
      <span>{lead} <span className="rd-freebar-rest">{rest}</span></span>
      <a href="/billing/paywall" className="rd-freebar-go">See plans</a>
    </div>);
}
function HoursPill({ wh }) {
  if (!wh) return null;
  const l = whLeft(wh, Date.now());
  const out = l.total <= 0;
  const reset = new Date(l.resetsAt * 1000).toLocaleString([], {weekday: 'short', hour: 'numeric', minute: '2-digit'});
  const says = out
    ? 'Out of watching hours for this week. Buy hours, or they come back ' + reset + '.'
    : fmtHours(l.free) + ' of free watching left this week'
      + (l.paid > 0 ? ', plus ' + fmtHours(l.paid) + ' bought' : '') + '. Resets ' + reset + '. Press to buy more.';
  return (
    <button className={'rd-hours' + (out ? ' out' : '')} onClick={openBuyHours} title={says} aria-label={says}>
      <Icon name="clock" size={14}/>
      <span className="rd-hours-l">{out ? 'Out of hours' : fmtHours(l.total) + ' left'}</span>
      <span className="rd-hours-s">{out ? '0m' : fmtHours(l.total)}</span>
    </button>);
}
function BuyHoursDialog({ wh, nxt = null, onClose }) {
  const [busy, setBusy] = useState(0);
  const [err, setErr] = useState('');
  const price = (wh.price_cents || 100) / 100;
  const buy = async (hours) => {
    if (busy) return;
    setBusy(hours); setErr('');
    try {
      const r = await fetch('/billing/hours/checkout', {method: 'POST', headers: {'Content-Type': 'application/json'},
                                                       body: JSON.stringify({hours})});
      const d = await r.json().catch(() => ({}));
      if (!r.ok || !d.url) { setErr(d.detail || 'Could not start the payment.'); setBusy(0); return; }
      window.location.href = d.url;               // Stripe Checkout; back to /billing/hours/paid
    } catch (e) { setErr('Could not reach the server.'); setBusy(0); }
  };
  return (
    <div>
      <div className="wk-pick-bg" onClick={onClose}/>
      <div className="wk-pick" role="dialog" aria-label="Buy watching hours">
        <div>
          <h4>Buy watching hours</h4>
          <div className="wk-pick-sub">${price % 1 ? price.toFixed(2) : price} an hour. Bought hours are used after your
            {' '}{Math.round(wh.free_s / 3600)} free hours each week, and they never expire.</div>
        </div>
        <div className="rd-packs">
          {(wh.packs || []).map(h => (
            <button key={h} className="rd-pack" onClick={() => buy(h)} aria-busy={busy === h ? 'true' : 'false'}
              disabled={!!busy}>
              <b>{h} hours</b><span>{busy === h ? 'Opening Stripe…' : '$' + (h * price).toFixed(h * price % 1 ? 2 : 0)}</span>
            </button>))}
        </div>
        {err && <div className="ed-warn">{err}</div>}
        {nxt && <div className="sc-sub">{nxt.label} watches without a limit, {nxt.max_streams} channels at once, for
          {nxt.price_text || ('$' + nxt.price + ' a month')}. <a href="/billing/paywall">See plans</a></div>}
        <button className="rd-btn sm" onClick={onClose} disabled={!!busy}>Cancel</button>
      </div>
    </div>);
}

function AddStreamPanel({ streams, scores, profiles, activePlatform, onAdd, onRemove, onForce,
                          selected, onSelect, me = null, prefill = null, onPrefillUsed = null }) {
  const [ch, setCh] = useState('');
  // An account that signed up with Kick has no Twitch login, and a Twitch
  // clip is made under the user's own login, so the Twitch box says what to
  // do instead of letting the add fail. Admins (password sign-in) are exempt,
  // as the API is. Kick needs nothing beyond the account.
  const needsTwitch = activePlatform === 'twitch' && !!(me && me.platforms && me.platforms.kick && !me.platforms.twitch && !me.is_admin);
  const [preset, setPreset] = useState('default');
  // Settings → "Preset for new channels": the box starts on it, and follows
  // a change made in Settings until the user picks one here themselves.
  const presetTouched = useRef(false);
  const defaultPreset = me && me.prefs && me.prefs.default_preset;
  useEffect(()=>{ if(defaultPreset && !presetTouched.current) setPreset(defaultPreset); },[defaultPreset]);
  // Streamer suggestions: zero state = recently monitored + popular-now;
  // typing = partial-name search (debounced). Per platform: Helix on
  // Twitch, Kick's search + live list on Kick (same row shapes).
  const [sugg, setSugg] = useState(null);
  const [suggOpen, setSuggOpen] = useState(false);
  const [adding, setAdding] = useState(false);
  const suggT = useRef(null);
  const inputRef = useRef(null);
  const canSugg = activePlatform === 'twitch' || activePlatform === 'kick';
  const platName = platLabel(activePlatform);
  // YouTube has no search or "live now" list here: the box takes the
  // channel's @name or its address, and the server says if it is not one.
  const onYouTube = activePlatform === 'youtube';
  // A list fetched for one platform must not be shown under the other.
  useEffect(()=>{ setSugg(null); setSuggOpen(false); }, [activePlatform]);
  const fetchSugg = (q) => {
    fetch('/streams/suggest?platform=' + encodeURIComponent(activePlatform) + (q ? '&q=' + encodeURIComponent(q) : ''))
      .then(r => r.ok ? r.json() : null).then(d => { if(d) setSugg(d); }).catch(()=>{});
  };
  const onChInput = (v) => {
    setCh(v);
    if (!canSugg) return;
    setSuggOpen(true);
    clearTimeout(suggT.current);
    suggT.current = setTimeout(() => fetchSugg(v.trim()), v.trim() ? 250 : 0);
  };
  // Re-open the list after an add, but ONLY if the caret is still in the box.
  // Suggestions are picked on mousedown with preventDefault, so the input never
  // loses focus — and an already-focused input fires no onFocus when you click
  // it again. Closing the dropdown on pick therefore left it shut with no way
  // to reopen except clicking away and clicking back in, which is exactly what
  // adding a second channel used to require. Guarded on activeElement so the
  // "Monitor stream" button (which does move focus) doesn't pop an orphaned
  // dropdown, and so a user who clicks elsewhere during the request is left
  // alone when it finishes.
  const reopenIfFocused = () => {
    if (!canSugg) return;
    if (inputRef.current && document.activeElement === inputRef.current) {
      setSuggOpen(true);
      fetchSugg('');
    }
  };
  // AWAIT the add before refreshing: /streams/suggest filters against the
  // channels the server already has, so refetching first would re-offer the one
  // just picked and the next click would 409. `adding` swallows repeat clicks
  // while that request is in flight — the list stays open, so the same row is
  // still under the cursor.
  // Sent here by "Find" on a campaign card: the name typed in, the search
  // run, the box focused, for the user to pick the right channel.
  useEffect(() => {
    if (!prefill || !prefill.q) return;
    onChInput(prefill.q);
    if (inputRef.current) inputRef.current.focus();
    if (onPrefillUsed) onPrefillUsed();
  }, [prefill]);
  const addChannel = async (login) => {
    if (adding || !login) return;
    setAdding(true);
    setCh('');
    try { await onAdd(login, preset, activePlatform); }
    finally { setAdding(false); }
    reopenIfFocused();
  };
  const add = () => { if(ch.trim()){ setSuggOpen(false); addChannel(ch.trim()); } };
  const pick = (login) => addChannel(login);
  // Clearing a recent suggestion. Optimistic: the row disappears on click and
  // the server confirms after, because waiting on a round-trip to remove a
  // thing you just dismissed feels broken even when it is fast. The refetch on
  // completion is what corrects the list if the request actually failed.
  const clearRecent = async (login) => {
    setSugg(s => s ? {...s, recent:(s.recent||[]).filter(r=>r!==login)} : s);
    try { await fetch('/streams/suggest/recent/' + encodeURIComponent(login), {method:'DELETE'}); }
    finally { if(!ch.trim()) fetchSugg(''); }
  };
  const clearAllRecent = async () => {
    setSugg(s => s ? {...s, recent:[]} : s);
    try { await fetch('/streams/suggest/recent', {method:'DELETE'}); }
    finally { if(!ch.trim()) fetchSugg(''); }
  };
  // Another tab cleared the list — mirror it here. The dropdown is fetched on
  // open rather than on mount, so a stale open dropdown is the one case a
  // reconnect refetch would not reach.
  useEffect(()=>{
    const onCleared = () => { if(!ch.trim()) fetchSugg(''); };
    window.addEventListener('hz_suggestions_cleared', onCleared);
    return () => window.removeEventListener('hz_suggestions_cleared', onCleared);
  }, [ch]);
  const fmtViewers = (v) => v >= 1000 ? (v/1000).toFixed(v >= 10000 ? 0 : 1) + 'k' : '' + v;
  const streamsArr = Object.values(streams);
  return (
    <aside className="rd-col" style={{minHeight:0}}>
        {/* overflow visible + zIndex: the suggestion dropdown must escape this
            short rail (.rd-rail clips by default) and paint over the rail
            below it (both are backdrop-filter stacking contexts, so DOM order
            would otherwise put the later rail on top). */}
        <div className="rd-rail glass" style={{flex:'0 0 auto',overflow:'visible',position:'relative',zIndex:5}}>
          <div className="rd-eyebrow">Add a stream</div>
          {needsTwitch && <div className="ed-warn" style={{marginBottom:8}}>
            Connect your Twitch account to clip Twitch channels: a Twitch clip is made under your own Twitch login.{' '}
            <a href="/auth/twitch?intent=link" style={{color:'inherit',fontWeight:700}}>Connect Twitch</a>
          </div>}
          {onYouTube && <div className="ed-warn" style={{marginBottom:8}}>
            YouTube gives <b>moments</b>, not clip files. Highlightz watches the chat, marks the second, and it
            plays in YouTube's own player: nothing to download, edit or post.
          </div>}
          <div className="rd-addrow">
            <div className="rd-suggwrap">
              <input className="rd-input" placeholder={onYouTube ? '@name or youtube.com/@name' : 'search a streamer'} value={ch}
                ref={inputRef}
                onChange={e=>onChInput(e.target.value)}
                onFocus={()=>{ if(canSugg){ setSuggOpen(true); fetchSugg(ch.trim()); } }}
                /* onFocus does not fire on an already-focused input, so a click
                   into the box after dismissing the list (Escape, or an add)
                   would otherwise do nothing. */
                onClick={()=>{ if(canSugg && !suggOpen){ setSuggOpen(true); fetchSugg(ch.trim()); } }}
                onBlur={()=>setTimeout(()=>setSuggOpen(false),150)}
                onKeyDown={e=>{ if(e.key==='Enter') add(); if(e.key==='Escape') setSuggOpen(false); }}/>
              {suggOpen && sugg && (
                <div className="rd-sugg">
                  {ch.trim() ? (
                    (sugg.results||[]).length
                      ? (sugg.results||[]).map(r=>(
                          <div key={r.login} className="rd-suggitem" onMouseDown={e=>{e.preventDefault();pick(r.login);}}>
                            {r.avatar ? <img src={r.avatar} alt="" style={{width:22,height:22,borderRadius:'50%',flexShrink:0}}/> : <span style={{width:22,flexShrink:0}}/>}
                            <div style={{minWidth:0,flex:1}}>
                              <div style={{display:'flex',alignItems:'center',gap:4}}>
                                <span style={{fontWeight:600,overflow:'hidden',textOverflow:'ellipsis',whiteSpace:'nowrap'}}>{r.name||r.login}</span>
                                {r.is_live && <span className="rd-sugglive">LIVE</span>}
                              </div>
                              {r.game ? <div className="meta2">{r.game}</div> : null}
                            </div>
                          </div>))
                      : <div className="rd-suggempty">No channels found</div>
                  ) : (
                    <>
                      {(sugg.recent||[]).length > 0 && <>
                        <div className="rd-sugglabelrow">
                          <div className="rd-sugglabel">Recently monitored</div>
                          {/* onMouseDown, not onClick: the input's onBlur closes
                              this dropdown on a 150ms timer, and preventDefault
                              here is what stops the click from taking focus and
                              starting that close before the handler runs. */}
                          <button type="button" className="rd-suggclear" title="Clear all recently monitored"
                            onMouseDown={e=>{e.preventDefault();e.stopPropagation();clearAllRecent();}}>Clear</button>
                        </div>
                        {(sugg.recent||[]).map(c=>(
                          <div key={'r'+c} className="rd-suggitem" onMouseDown={e=>{e.preventDefault();pick(c);}}>
                            <Icon name="clock" size={13}/><span style={{fontWeight:600}}>{c}</span>
                            {/* stopPropagation is load-bearing: without it the
                                dismiss click bubbles to the row and ADDS the
                                stream it was meant to remove. */}
                            <button type="button" className="rd-suggx" aria-label={'Remove ' + c + ' from recently monitored'}
                              onMouseDown={e=>{e.preventDefault();e.stopPropagation();clearRecent(c);}}>
                              <Icon name="x" size={12}/>
                            </button>
                          </div>))}
                      </>}
                      {(sugg.popular||[]).length > 0 && <>
                        <div className="rd-sugglabel">Popular right now</div>
                        {(sugg.popular||[]).map(p=>(
                          <div key={'p'+p.login} className="rd-suggitem" onMouseDown={e=>{e.preventDefault();pick(p.login);}}>
                            <div style={{minWidth:0,flex:1}}>
                              <div style={{display:'flex',alignItems:'center',gap:4}}>
                                <span style={{fontWeight:600,overflow:'hidden',textOverflow:'ellipsis',whiteSpace:'nowrap'}}>{p.name||p.login}</span>
                                <span className="rd-sugglive">LIVE</span>
                              </div>
                              <div className="meta2">{fmtViewers(p.viewers)} watching · {p.game||''}</div>
                            </div>
                          </div>))}
                      </>}
                      {!(sugg.recent||[]).length && !(sugg.popular||[]).length &&
                        <div className="rd-suggempty">Type a channel name to search {platName}</div>}
                    </>
                  )}
                </div>
              )}
            </div>
            <select className="rd-select" value={preset} onChange={e=>{ presetTouched.current = true; setPreset(e.target.value); }}>
              <option value="default">Default</option>
              <option value="small">Small streamer</option>
              <option value="fps">FPS</option>
              <option value="moba">MOBA</option>
              <option value="chess">Chess / Strategy</option>
              <option value="casino">Casino / Gambling</option>
              <option value="irl">IRL / Outdoor</option>
              <option value="variety">Variety / Just Chatting</option>
              <option value="sports">Sports</option>
            </select>
          </div>
          <div style={{display:'flex',alignItems:'center',gap:4,marginTop:4,padding:'4px 8px',borderRadius:8,background:'rgba(255,255,255,.04)',border:'1px solid var(--hair)'}}>
            <span style={{width:7,height:7,borderRadius:'50%',background:'var(--acc)',boxShadow:'0 0 6px var(--acc)',flexShrink:0}}/>
            <span style={{fontSize:12,fontWeight:600,color:'var(--fg-2)'}}>{platLabel(activePlatform)}</span>
          </div>
          <button className="rd-btn grad" onClick={add} style={{marginTop:8}}><Icon name="plus" size={15}/>Monitor stream</button>
        </div>
        <div className="rd-rail glass" style={{flex:1,minHeight:0}}>
          <div className="rd-rail-head">
            <span className="rd-eyebrow">Monitored streams</span>
            <span className="rd-count">{streamsArr.length}</span>
          </div>
          <WatchHoursMeter wh={me && me.watch_hours}/>
          <div className="rd-streams">
            {streamsArr.length===0
              ? <div className="rd-empty"><span className="ic"><Icon name="radio" size={26}/></span>No streams yet.<br/>Add one to start monitoring.</div>
              : streamsArr.map(s=>(
                  <div key={s.channel} onClick={()=>onSelect&&onSelect(s.channel)}
                    className={onSelect?'rd-streampick'+(s.channel===selected?' on':''):''}>
                    <RdStream s={s} scoreData={scores[s.channel]} profile={profiles[s.channel]}
                      onRemove={onRemove} onForce={onForce}
                      ahead={!!(me && me.plan_limits && me.plan_limits.ahead)}/>
                  </div>))}
          </div>
        </div>
    </aside>
  );
}

function ClearQueueButton({ pending, activePlatform = 'twitch' }) {
  // Two-step, not window.confirm: a native dialog is unstyleable, blocks the
  // whole tab, and reads as a browser warning rather than part of the app.
  // Arming inline also lets the count sit in the confirm text, which is the
  // one number that decides whether someone actually wants to do this.
  const [armed, setArmed] = useState(false);
  const [busy, setBusy]   = useState(false);
  useEffect(() => {
    if (!armed) return;
    // Disarm on its own so a half-pressed destructive button never sits
    // waiting to be hit by a stray click minutes later.
    const t = setTimeout(()=>setArmed(false), 6000);
    return () => clearTimeout(t);
  }, [armed]);

  const run = async () => {
    setBusy(true);
    try {
      // Scoped to the side of the switch the user is looking at: `pending`
      // counts only this platform, so clearing both made the button's own
      // label a lie about what it deleted.
      await fetch('/clips/clear-pending?platform=' + encodeURIComponent(activePlatform), {method:'POST'});
      // No local state surgery: the server broadcasts clip_removed per clip and
      // the existing handler drops each one, so every open tab converges the
      // same way. Mutating here as well would race that.
    } catch (e) { /* the socket resync on reconnect is the backstop */ }
    setBusy(false); setArmed(false);
  };

  if (!armed) {
    return (
      <button className="rd-btn sm" onClick={()=>setArmed(true)}
        title="Empty the review queue without rejecting anything"
        style={{background:'rgba(255,255,255,.06)',border:'1px solid var(--hair)',color:'var(--fg-2)'}}>
        <Icon name="trash" size={13}/>Clear queue
      </button>
    );
  }
  return (
    <span style={{display:'inline-flex',gap:4,alignItems:'center'}}>
      <span style={{fontSize:12,color:'var(--fg-2)',fontWeight:600}}>
        Clear {pending} clip{pending===1?'':'s'}?
      </span>
      <button className="rd-btn sm" disabled={busy} onClick={run}
        style={{background:'rgba(255,90,120,.16)',border:'1px solid rgba(255,90,120,.5)',color:'var(--danger)'}}>
        {busy ? 'Clearing…' : 'Yes, clear'}
      </button>
      <button className="rd-btn sm" disabled={busy} onClick={()=>setArmed(false)}
        style={{background:'rgba(255,255,255,.06)',border:'1px solid var(--hair)',color:'var(--fg-2)'}}>
        Cancel
      </button>
    </span>
  );
}

// A dropdown that can actually be styled. A native <select> cannot: the popup
// is drawn by the operating system, so its background, font and highlight
// ignore every rule on this page and it lands as a grey system menu in the
// middle of a dark app. This is the same control the streamer filter and the
// sort field both use, so they match.
//
// Closes on outside click and on Escape, and only binds those listeners while
// it is open — a dozen of these each holding a permanent document listener is
// how a long-lived tab starts feeling slow.
function RdMenu({ label, value, options, onChange, icon, align }) {
  const [open, setOpen] = useState(false);
  const ref = useRef(null);
  useEffect(()=>{
    if(!open) return;
    const onDoc = e => { if(ref.current && !ref.current.contains(e.target)) setOpen(false); };
    const onKey = e => { if(e.key === 'Escape') setOpen(false); };
    document.addEventListener('mousedown', onDoc);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDoc);
      document.removeEventListener('keydown', onKey);
    };
  }, [open]);
  // Falls back to the first option rather than rendering blank: the selected
  // streamer can disappear mid-session when their last clip is culled.
  const cur = options.find(o => o.v === value) || options[0] || {l:''};
  return (
    <div className="rd-menu" ref={ref}>
      <button className={'rd-menu-btn' + (open ? ' open' : '')}
        onClick={()=>setOpen(v=>!v)} aria-haspopup="listbox" aria-expanded={open}>
        {icon && <Icon name={icon} size={13}/>}
        {label && <span className="rd-menu-lbl">{label}</span>}
        <span className="rd-menu-val">{cur.l}</span>
        <span className={'rd-menu-caret' + (open ? ' open' : '')}>
          <Icon name="chevron" size={13}/>
        </span>
      </button>
      {open && <div className={'rd-menu-pop' + (align === 'right' ? ' right' : '')} role="listbox">
        {options.map(o =>
          <button key={o.v} role="option" aria-selected={o.v === value}
            className={'rd-menu-item' + (o.v === value ? ' on' : '')}
            onClick={()=>{ onChange(o.v); setOpen(false); }}>
            <span className="rd-menu-item-l">{o.l}</span>
            {o.sub && <span className="rd-menu-item-s">{o.sub}</span>}
            {o.v === value && <span className="rd-menu-tick"><Icon name="check" size={13}/></span>}
          </button>)}
      </div>}
    </div>
  );
}

// The controls row both clip screens use: streamer filter, sort field, and the
// direction toggle welded to it. `children` is whatever that screen puts first
// — Review passes its status chips, the Library has none.
//
// Shared for the same reason the comparator is: these two screens show one set
// of cards, and every time only one of them was updated the product grew a
// second way of doing the same thing.
// One half of a split queue: a heading, its own sort, its own grid.
//
// Renders NOTHING when it holds nothing. With a streamer filter on, one of the
// two halves is routinely empty, and a heading over no clips reads as a bug —
// the count on the toolbar already says how much is on screen.
function ClipSection({ title, clips, sorts, sortBy, setSortBy, sortDir, setSortDir,
                       onApprove, onReject, onOpen, onEdit }) {
  if(!clips.length) return null;
  return (
    /* No class on the wrapper: it groups, it does not style, and the gap
       between sections comes from .rd-sects. A class name with no rule behind
       it reads as meaningful and is not. */
    <div>
      <div className="rd-sect-h">
        <span className="rd-sect-t">{title}</span>
        <span className="rd-sect-n">{clips.length}</span>
        <SortPicker compact sorts={sorts} sortBy={sortBy} setSortBy={setSortBy}
          sortDir={sortDir} setSortDir={setSortDir}/>
      </div>
      <div className="rd-sect-g">
        {clips.map(c=><RdClip key={c.id} clip={c} onApprove={onApprove}
          onReject={onReject} onOpen={onOpen} onEdit={onEdit}/>)}
      </div>
    </div>
  );
}

function ClipControls({ sorts, sortBy, setSortBy, sortDir, setSortDir,
                        channels, chan, setChan, kind, setKind,
                        hasHighlights, group, setGroup, hideSort, children }) {
  return (
    <div className="rd-controls">
      {children}
      {/* Only worth a control when there is more than one streamer to pick
          between — a menu whose every option is the same thing is furniture. */}
      {channels.length>1 && <RdMenu
        label="Streamer" icon="radio" value={chan} onChange={setChan}
        options={[{v:'all', l:'All streamers'}].concat(channels.map(c=>({v:c, l:c})))}/>}
      {/* Same rule as the streamer menu: with nothing but detected clips on
          screen, "Highlights only" selects an empty set and "Detected only"
          selects everything, so the control is three ways of saying the same
          thing. It appears the moment a highlight lands over the WS. */}
      {hasHighlights && <RdMenu
        label="Show" icon="sparkles" value={kind} onChange={setKind}
        options={CLIP_KINDS}/>}
      {/* Queue only. The Library has no grouping to turn off. */}
      {setGroup && hasHighlights && <RdMenu
        label="Order" icon="grid" value={group} onChange={setGroup}
        options={CLIP_GROUPS}/>}
      {!hideSort && <SortPicker sorts={sorts} sortBy={sortBy} setSortBy={setSortBy}
        sortDir={sortDir} setSortDir={setSortDir}/>}
    </div>
  );
}

// The sort menu and its direction button, on their own, because the queue can
// now show two independently sorted sections and each needs one. Extracted
// rather than copied: two copies of this is how one list ends up sortable by
// something the other is not, which is the exact drift the shared comparator
// was pulled out to end.
function SortPicker({ sorts, sortBy, setSortBy, sortDir, setSortDir, compact }) {
  const dir = dirLabelFor(sortBy, sortDir);
  return (
    <div className={'rd-sortwrap' + (compact ? ' compact' : '')}>
      <RdMenu label={compact ? '' : 'Sort'} icon="sliders" value={sortBy} onChange={setSortBy}
        options={sorts.map(v=>({v, l:CLIP_SORTS[v].l}))}/>
      <button className="rd-dir" onClick={()=>setSortDir(d=>d==='desc'?'asc':'desc')}
        title={'Currently ' + dir.toLowerCase() + ' — click to reverse'}>
        <Icon name={sortDir==='desc'?'arrowdown':'arrowup'} size={13}/>
        <span>{dir}</span>
      </button>
    </div>
  );
}

// PENDING ONLY. This screen is an inbox: the question it answers is "what is
// waiting on me", and a decision you have already made is not waiting on you.
// It used to carry All / Pending / Approved chips, so the default view mixed
// clips needing a verdict with clips that had one — and the Clip Library is
// already the place approved clips live, in full, sorted by when you kept them.
// Nothing is lost by dropping them from here; the two screens stop overlapping.
// What Twitch is actually refusing, in the user's terms, and WHO CAN FIX IT.
//
// That last part is the whole value of the notice. Every one of these is the
// broadcaster's setting — not the user's account, not ours — so a user staring
// at an empty queue needs to be told the thing is working and where the wall
// actually is. Kept as one map beside the banner so the wording is in one
// place; the admin table has its own, blunter copy, because an operator wants
// the cause and a customer wants to know whether to keep waiting.
// `rec` is said INSTEAD of `who` while Highlightz is keeping its own
// recording of each moment (TWITCH_FILE_FALLBACK; the server sends
// `recording` with the row). Then the queue is not empty and the channel is
// not stopped, and a notice that still said so would be wrong twice.
const REFUSAL_COPY = {
  classification: {
    what: 'Twitch has not determined this channel’s content rating, and it will not create clips until it does.',
    who: 'The streamer needs to set their Content Classification Labels. Clipping resumes on its own once they do.',
    rec: 'Until the streamer sets their Content Classification Labels, Highlightz keeps its own recording of each moment, and it lands in your queue like any clip.'
  },
  title_automod: {
    what: 'The stream title did not pass Twitch’s automod, and Twitch refuses to clip while it stands.',
    who: 'It clears by itself when the streamer renames their stream — we keep trying in the background.',
    rec: 'Until the streamer renames their stream, Highlightz keeps its own recording of each moment, and it lands in your queue like any clip.'
  },
  not_authorized: {
    what: 'This broadcaster has clipping restricted on Twitch (often to followers or subscribers) or turned off.',
    who: 'Following or subscribing to the channel on Twitch may lift it; add the channel again if it does. We stopped monitoring it to free the slot.',
    rec: 'Highlightz keeps its own recording of each moment instead, and it lands in your queue like any clip. Following or subscribing to the channel on Twitch may lift the restriction, and Twitch clips come back by themselves if it does.'
  },
};

/* AUTOPILOT, NAMED WHERE CLIPS ARE DECIDED AND EDITED (owner, 2026-11-19: "i
   need the autopilot to be labeled in the clip review tab and the editor so
   people use it more"). It had one door, its own tab; somebody approving
   clips or cutting one by hand was never told that the product does the edit
   and the scheduling for them.

   ONE reading of the state for both places, from what the App already holds
   (`autopilot` is kept live by autopilot_changed and refetchAll, `me` by
   refetchAll), so the label cannot say "off" beside a switch that is on:
     null  : say nothing. The feature is held back (UPLOADS_ENABLED off, the
             Editor says "coming soon"), or its settings have not
             arrived yet. A label for something nobody can open is noise.
     'pro' : the plan does not include it. Named anyway: this is the person a
             label is most use to, and the Editor says what it costs.
     'on' / 'off' : the switch.
   Pressing it OPENS the Autopilot section of the Editor (openAutopilot). It
   does not flip the switch: turning Autopilot on starts it through every clip
   already approved, and that is a decision for the section that says so. The
   Editor's own line became that section (2026-12-09). */
function autopilotState(me, ap, uploadsOn) {
  if (!uploadsOn || !me) return null;
  if (me.plan_limits && !me.plan_limits.uploads && !me.is_admin) return 'pro';
  if (!ap || !ap.config) return null;
  return ap.config.enabled ? 'on' : 'off';
}
const AP_LABEL = {
  on:  {chip: 'Autopilot on', act: 'Open Autopilot',
        tip: 'Autopilot is on: every clip you approve is edited for vertical and added to the Scheduler by itself.'},
  off: {chip: 'Autopilot off · turn on', act: 'Turn on Autopilot',
        tip: 'Autopilot is off. Turn it on and every clip you approve is edited for vertical and added to the Scheduler for you.'},
  pro: {chip: 'Autopilot · Pro', act: 'See Autopilot',
        tip: 'Autopilot edits every clip you approve and adds it to the Scheduler for you. It is included with Pro.'},
};
// Clip Review: a pill in the title line.
function AutopilotChip({ me, ap, uploadsOn, onOpen }) {
  const st = autopilotState(me, ap, uploadsOn);
  if (!st) return null;
  return (
    <button type="button" className={'rd-apchip ' + st} onClick={onOpen||undefined}
      title={AP_LABEL[st].tip} aria-label={AP_LABEL[st].tip}>
      <Icon name="zap" size={12}/>{AP_LABEL[st].chip}
    </button>);
}
function ReviewScreen({ streams, scores, clips, onApprove, onReject, onOpen, onEdit, lost, me, onDismissLost, refusals, onDismissRefusal, onGoTutorial, activePlatform = 'twitch', autopilot = null, uploadsOn = false, onOpenAutopilot = null, profiles = {}, onWatch = null }) {
  const [showCull, setShowCull] = useState(false);
  const [sortBy, setSortBy] = useState('newest');
  const [sortDir, setSortDir] = useState('desc');
  const [chanFilter, setChanFilter] = useState('all');
  const [kind, setKind] = useState('all');
  const [group, setGroup] = useState('highlights');
  // The second sort, for the non-highlight half when the queue is split. It
  // starts where the primary one starts, so switching into split mode changes
  // the LAYOUT and nothing about the order until you actually pick something.
  const [restBy, setRestBy] = useState('newest');
  const [restDir, setRestDir] = useState('desc');
  const clipsArr = Object.values(clips).filter(c=>c.status==='pending');
  const pending = clipsArr.length;
  // Only to tell "you are caught up" apart from "you have never had a clip" in
  // the empty state — two very different things that read identically if the
  // screen only knows about its own queue.
  const approvedElsewhere = Object.values(clips).filter(c=>c.status==='approved').length;
  const streamsArr = Object.values(streams);
  const avgScore = streamsArr.length ? Math.round(streamsArr.reduce((a,s)=>a+(scores[s.channel]?.score||0),0)/streamsArr.length) : 0;
  // Channels being watched, and channels paused because the queue is full.
  const watchedN = streamsArr.filter(s=>s.status!=='paused').length;
  const heldN = streamsArr.filter(s=>s.status==='paused'&&s.hold==='queue_full').length;
  // Streamer filter options come from the clips themselves, so the moment a
  // new streamer gets clipped (clip_ready over the WS) they become filterable.
  // If the selected streamer's clips all disappear (culled/removed), fall back
  // to 'all' rather than pinning the grid to an empty, invisible filter.
  const channels = [...new Set(clipsArr.map(c=>c.channel).filter(Boolean))].sort();
  const effChan = channels.includes(chanFilter) ? chanFilter : 'all';
  const hasHighlights = clipsArr.some(c=>c.suggested);
  // If the last highlight leaves the queue while "Highlights only" is selected,
  // fall back to all rather than pinning the screen to an empty view whose
  // control has just been hidden — the same self-correction the streamer
  // filter makes, and the reason both are computed rather than trusted.
  const effKind = (kind!=='all' && !hasHighlights) ? 'all' : kind;
  const filtered = filterClips(clipsArr, effChan, effKind);

  // Split needs both kinds actually present to mean anything: filtered to one
  // of them, or with no highlights in the queue at all, there is no second
  // section and the mode would render one list under a redundant heading.
  const split = group === 'split' && hasHighlights && effKind === 'all';
  const hiClips = split ? sortClips(filtered.filter(c=>c.suggested),
                                    sortBy, sortDir, 'strict') : [];
  const restClips = split ? sortClips(filtered.filter(c=>!c.suggested),
                                      restBy, restDir, 'strict') : [];
  // One `shown` either way, so the count and all three empty states keep
  // working off a single list rather than growing a split-mode branch each.
  const shown = split ? hiClips.concat(restClips)
                      : sortClips(filtered, sortBy, sortDir, group);
  const SORTS = ['newest', 'trigger', 'virality', 'audience', 'length',
                 'channel'];
  // The cap now REFUSES the new moment rather than deleting an old clip, so
  // "we did not clip this" is finally the accurate wording. The clip is never
  // created on Twitch either — the processor checks before spending the Helix
  // call — so there is no orphan for the user to find and contradict us with.
  const lostN = lost ? (lost.missed_24h || lost.lost_24h || 1) : 0;
  const nextPlan = lost && lost.next_plan;
  // THE WEEKLY LIBRARY ALLOWANCE, counted here rather than fetched.
  //
  // Every approved clip is already in `clips`, so the browser can answer "how
  // many did I keep this week" from what it is holding. That is not a
  // shortcut — a number pushed from the server would need its own event and
  // could drift out of step with the list on screen; this one is recomputed
  // from the same data the user is looking at and cannot disagree with it.
  // Only the CEILING comes from /me. Approving re-renders, so the meter moves
  // the moment a clip lands, without a refresh.
  const libCap  = (me && me.plan_limits && me.plan_limits.max_library_week) || 0;
  const libSince = Date.now()/1000 - 7*24*60*60;
  const libKept = Object.values(clips).filter(c =>
    c.status === 'approved' && (c.approved_at || c.created_at || 0) >= libSince).length;
  // The sentinel is a real number in JSON, so it has to be recognised rather
  // than printed — "0 of 1000000000 kept" reads as a bug. Same guard the queue
  // notice above uses.
  const libCapped = libCap > 0 && libCap < 1000000000;
  const libLeft = Math.max(0, libCap - libKept);
  return (
    <div className="rd-body rd-body-full" style={{flex:1}}>
      <section className="rd-main">
        {/* ABOVE the queue-full notice on purpose. Both answer "why am I not
            getting clips", and this one is the answer that is not the user's
            fault and that they cannot act on — reading it first stops them
            upgrading a plan to fix a broadcaster's setting.

            The server has already scoped these to this account and stripped
            the ones they dismissed, so everything that arrives is rendered. */}
        {(refusals||[]).map(r => {
          const copy = REFUSAL_COPY[r.reason] || {what:'Twitch is refusing to create clips on this channel.', who:''};
          return <div className="rd-lost rd-refused" key={r.channel}>
            <span className="ic"><Icon name="alert" size={16}/></span>
            <div className="tx">
              <b>Twitch will not clip {r.channel}.</b>{' '}
              {copy.what}{(r.recording && copy.rec) ? ' ' + copy.rec : (copy.who ? ' ' + copy.who : '')}
              {' '}Nothing is wrong with your account.
            </div>
            <button className="rd-lost-x" onClick={()=>onDismissRefusal(r.channel)}
              title="Dismiss" aria-label={'Dismiss the notice for ' + r.channel}>×</button>
          </div>;
        })}
        {lostN > 0 && <div className="rd-lost">
          <span className="ic"><Icon name="zap" size={16}/></span>
          <div className="tx">
            {/* The cap is only named when it is a real number. The admin cap is
                a large sentinel, and "full at 1000000000 clips" both reads as a
                bug and asserts a state that account cannot reach. The server
                suppresses this notice entirely for an uncapped queue; this is
                the second line of defence, so the sentinel cannot print raw
                whichever path put it here. */}
            <b>Your review queue is full{lost.limit && lost.limit < 1000000000 ? ' at ' + lost.limit + ' clips' : ''}.</b>{' '}
            {lostN === 1
              ? 'A highlight was not clipped, because there was no room left in your queue.'
              : lostN + ' highlights were not clipped in the last 24 hours, because there was no room left in your queue.'}
            {nextPlan
              ? ' ' + PLAN_NAME(nextPlan) + ' holds '
                + lost.next_limit + ' — ' + (lost.next_price_text || ('$' + lost.next_price + ' a month')) + '.'
              : ' Review or clear some to make room.'}
            {/* Free only (plan_limits.pauses_when_idle). A full queue pauses
                the channel: within minutes with Highlightz closed, and after
                15 minutes with nothing accepted or rejected even with it
                open. Said here, where the queue is full and they are still
                looking at it, with the way out. */}
            {me && me.plan_limits && me.plan_limits.pauses_when_idle && nextPlan
              ? ' While your queue is full nothing more can be clipped. If it stays full for 15 minutes with nothing accepted or rejected, or you close Highlightz, your channel pauses until you make room. ' + PLAN_NAME(nextPlan) + ' keeps watching either way.'
              : ''}
          </div>
          {nextPlan && <a className="rd-btn grad" href="/billing/paywall"
            style={{textDecoration:'none',flexShrink:0}}>See plans</a>}
          <button className="rd-lost-x" onClick={onDismissLost} title="Dismiss"
            aria-label="Dismiss">×</button>
        </div>}
        {/* TWO ROWS, and that is the organisation. The title line carries the
            actions that CHANGE things — culling and clearing, both
            destructive. The line below carries the controls that only change
            what you are looking at. They used to be one run of five controls
            with no grouping, so a bulk delete sat inches from a sort toggle.

            THERE USED TO BE A THIRD ROW ABOVE THESE: four big stat tiles, 130px
            of it. Two of them ("Pending review", "Approved") counted exactly
            what the filter chips below already select, and the other two are
            about STREAMS, on the screen for clips. Between those tiles, a
            duplicate "Clip review" heading under the one already in the page
            header, and the trial banner, 365px stood between the top of the
            window and the first clip — 52% of a 1366x700 laptop, on which
            precisely zero clips were fully visible.

            The numbers did not go away, they went to the control that uses
            them: the counts are on the filter chips you press to see them, and
            the stream context sits on the title line. Nothing is stated twice
            and the first clip starts far higher up. */}
        <div className="rd-toolbar">
          <span className="rd-toolbar-count">
            {shown.length === clipsArr.length
              ? shown.length + (shown.length === 1 ? ' clip' : ' clips')
              : shown.length + ' of ' + clipsArr.length}
          </span>
          {/* Only when there is something to say. "0 live · avg trigger 0" is
              four words to tell somebody nothing is happening, and it was two
              of the four tiles. */}
          {/* A paused channel is not "live". Since 2026-11-18 a Free channel
              can be paused for a full queue WHILE this screen is open, and
              this is the screen that ends it, so it says so here instead of
              counting the paused channel as live beside the notice above. */}
          {watchedN > 0 &&
            <span className="rd-toolbar-meta">
              <Icon name="radio" size={12}/>
              {watchedN} live
              {avgScore > 0 && <> · avg trigger {avgScore}</>}
            </span>}
          {heldN > 0 &&
            <span className="rd-toolbar-meta warn"
              title="Your review queue is full, so there is no room for another clip. Accept or reject one and it starts again.">
              <Icon name="radio" size={12}/>
              {heldN} paused · queue full
            </span>}
          {/* Shown before it bites, not after. A limit a user only meets by
              being refused reads as the product breaking; a counter they have
              watched climb all week reads as a limit. Turns amber for the last
              five so the wall is never a surprise. */}
          {libCapped &&
            <span className={'rd-toolbar-meta'+(libLeft<=5?' warn':'')}
              title={'Your plan keeps ' + libCap + ' clips a week. Approving is paused once you reach it; the clips stay here until your week rolls over or you upgrade.'}>
              <Icon name="film" size={12}/>
              {libLeft > 0
                ? libKept + ' of ' + libCap + ' kept this week'
                : 'Weekly limit reached · ' + libCap + ' kept'}
            </span>}
          {/* At the wall, the way past it, to the page that offers BOTH plans
              rather than straight to Pro (owner, 2026-09-30). */}
          {libCapped && libLeft <= 0 &&
            <a className="rd-toolbar-meta warn" href="/billing/paywall" style={{textDecoration:'none'}}>See plans</a>}
          <AutopilotChip me={me} ap={autopilot} uploadsOn={uploadsOn} onOpen={onOpenAutopilot}/>
          <div className="rd-toolbar-acts">
            {clipsArr.length > 0 && (
              <div style={{position:'relative'}}>
                <button className={'rd-btn sm'+(showCull?' active':'')} onClick={()=>setShowCull(v=>!v)} style={{background:showCull?'rgba(184,106,220,.18)':'rgba(255,255,255,.06)',border:'1px solid',borderColor:showCull?'var(--acc)':'var(--hair)',color:showCull?'var(--acc)':'var(--fg-2)'}}>
                  <Icon name="sparkles" size={13}/>Cull clips
                </button>
                {showCull && <CullPanel clips={clips} activePlatform={activePlatform} onDone={()=>setShowCull(false)}/>}
              </div>
            )}
            {pending > 0 && <ClearQueueButton pending={pending} activePlatform={activePlatform}/>}
          </div>
        </div>
        {/* The status chips are gone with the statuses. All / Pending /
            Approved over a list that is now pending by definition would be one
            live chip and two that select nothing — and an "Approved" chip on
            this screen is a second, worse doorway to the Clip Library. The
            streamer filter and the sort stay: those still narrow a real set. */}
        <ClipControls sorts={SORTS} sortBy={sortBy} setSortBy={setSortBy}
          sortDir={sortDir} setSortDir={setSortDir}
          channels={channels} chan={effChan} setChan={setChanFilter}
          kind={effKind} setKind={setKind} hasHighlights={hasHighlights}
          group={group} setGroup={setGroup}
          /* Split mode moves the sort into the section headings. Leaving it
             here too would put two controls on screen for one job, and the
             toolbar one would silently drive only the Highlights half. */
          hideSort={split}/>
        {/* THE SPLIT VIEW IS NOT INSIDE .rd-grid, and that is load-bearing.
            .rd-grid is `display:grid` with `repeat(auto-fill,minmax(310px,1fr))`
            columns AND its own `overflow-y:auto`. Nesting the sections in it
            made them ONE grid item: the whole two-section view was crushed
            into a single 310px column with the sort control clipped mid-word
            and four fifths of the screen empty, inside a second scrollbar.
            Every test still passed; the render is what caught it. The branches
            are siblings now, so split mode never enters the grid at all. */}
        {split && shown.length > 0
          ? <div className="rd-sects">
              <ClipSection title="Highlights" clips={hiClips} sorts={SORTS}
                sortBy={sortBy} setSortBy={setSortBy}
                sortDir={sortDir} setSortDir={setSortDir}
                onApprove={onApprove} onReject={onReject} onOpen={onOpen} onEdit={onEdit}/>
              <ClipSection title="Everything else" clips={restClips} sorts={SORTS}
                sortBy={restBy} setSortBy={setRestBy}
                sortDir={restDir} setSortDir={setRestDir}
                onApprove={onApprove} onReject={onReject} onOpen={onOpen} onEdit={onEdit}/>
            </div>
          : <div className="rd-grid">
          {/* EMPTY MEANS TWO DIFFERENT THINGS NOW, and they need different
              words. Before this screen dropped approved clips, an empty grid
              could only mean "you have never had a clip". It can now also mean
              "you have reviewed everything" — and telling somebody with 200
              clips in their library to go add a channel reads as the app having
              lost their work. The channel filter makes a third case: the queue
              is not empty, this streamer's slice of it is. */}
          {shown.length===0
            ? (clipsArr.length > 0
                ? <div className="rd-grid-empty"><div className="ic"><Icon name="film" size={42}/></div>
                    <div className="big">Nothing from {effChan}</div>
                    <div>Your queue has {clipsArr.length} clip{clipsArr.length===1?'':'s'} waiting from other streamers.</div>
                    <button className="rd-emptylink" onClick={()=>setChanFilter('all')}>Show every streamer →</button></div>
              : approvedElsewhere > 0
                ? <div className="rd-grid-empty"><div className="ic"><Icon name="check" size={42}/></div>
                    <div className="big">You are all caught up</div>
                    <div>Nothing is waiting on you. New highlights land here the moment they fire — the {approvedElsewhere} clip{approvedElsewhere===1?'':'s'} you kept {approvedElsewhere===1?'is':'are'} in your Clip Library.</div></div>
              : <div className="rd-grid-empty"><div className="ic"><Icon name="film" size={42}/></div><div className="big">Waiting for clips</div><div>{streamsArr.length ? 'Clips appear here the moment a highlight fires.' : 'Add a channel on the Live Streams tab — clips appear here the moment a highlight fires.'}</div>
                  {onWatch && <FirstClipWait streams={streams} scores={scores} profiles={profiles} me={me} onWatch={onWatch} activePlatform={activePlatform}/>}
                  {/* New here? This is the one screen a first-time user reliably
                      lands on with nothing to do, so it is where the walkthrough
                      belongs. It used to open /tutorial in a NEW TAB, because the
                      dashboard is a long-lived SPA holding a live socket and
                      navigating away throws that state out. The walkthrough now
                      has its own tab in here, so the socket survives and nobody
                      has to read instructions about this screen in a window that
                      is not this screen. */}
                  <button className="rd-emptylink" onClick={()=>onGoTutorial()}>Read the walkthrough →</button></div>)
            : shown.map(c=><RdClip key={c.id} clip={c} onApprove={onApprove} onReject={onReject} onOpen={onOpen} onEdit={onEdit}/>)}
            </div>}
      </section>
    </div>
  );
}

// Per-channel clip performance. It used to be a card on the SETTINGS screen,
// which is a drawer for things you change, not for numbers you read — and the
// screen's own subtitle promised "triggers, storage & workflow" while a normal
// user got presets and analytics. Channels are what this measures, so it lives
// on the screen about channels.
//
// EVERY channel, not just the monitored ones: /stats is derived from clips, so
// a streamer you have stopped watching still has a history worth reading, and
// moving this must not be the thing that quietly deletes access to it.
function ChannelPerformance() {
  const [stats, setStats] = useState(null);
  useEffect(()=>{
    const load = ()=> fetch('/stats').then(r=>r.json()).then(setStats).catch(()=>{});
    load();
    // Derived from clips, so it refreshes whenever one is created / approved /
    // rejected (forwarded on the in-page hz_ws channel) — approval rate, totals
    // and "clips this week" stay live with no refresh.
    const onWs = e=>{ try{ const m=JSON.parse(e.detail);
      if(['clip_ready','clip_updated','clip_removed'].includes(m.event)) load();
    }catch{} };
    window.addEventListener('hz_ws', onWs);
    // Rule 3 of the realtime contract: re-pull on reconnect/deploy so it
    // self-heals instead of staling behind an open tab.
    window.addEventListener('hz_refetch', load);
    return ()=>{ window.removeEventListener('hz_ws', onWs); window.removeEventListener('hz_refetch', load); };
  },[]);
  if(!stats || !stats.length) return null;
  return (
    <div className="rd-card glass" style={{marginTop:16}}>
      <h3><span className="si"><Icon name="trending" size={15}/></span>Channel performance</h3>
      <div className="desc">All time, per channel — including streamers you no longer monitor.</div>
          {stats.map(r=><div key={r.channel} style={{borderBottom:'1px solid var(--hair)',paddingBottom:16,marginBottom:16}}>
            <div style={{display:'flex',justifyContent:'space-between',alignItems:'center',marginBottom:12}}>
              <span style={{fontSize:14,fontWeight:700,color:'var(--acc)'}}>{r.channel}</span>
              <span style={{fontSize:12,color:'var(--fg-3)'}}>{r.clips_this_week} clips this week</span>
            </div>
            <div style={{display:'grid',gridTemplateColumns:'repeat(3,1fr)',gap:8}}>
              {[['Total clips',r.total_clips,'var(--fg)'],['Approval rate',r.approval_rate+'%',r.approval_rate>=60?'var(--live)':r.approval_rate>=30?'var(--pending)':'var(--danger)'],
                ['Avg score',r.avg_score,'var(--fg)'],['Avg virality',r.avg_virality,'var(--acc)'],['Pending',r.pending,'var(--pending)'],['Top signal',r.top_signal,'var(--fg)']
              ].map(([k,v,c])=><div key={k} style={{background:'rgba(255,255,255,.03)',borderRadius:12,padding:'12px 12px'}}>
                <div style={{fontSize:12,color:'var(--fg-3)',marginBottom:4}}>{k}</div>
                <div style={{fontSize:17,fontWeight:700,color:c}}>{v}</div>
              </div>)}
            </div>
          </div>)}
    </div>
  );
}

/* THE RETURNING STATES were going to get a TodayHeader here: the queue count
   at display size with one action beside it, on the Live Streams screen.

   IT WAS NOT BUILT, because rendering the app showed the plan had the wrong
   screen. The default route is Clip Review, not Live Streams — a returning
   user never sees Live Streams first — and Clip Review's toolbar already
   carries all three facts the header was going to lead with: how many clips
   are waiting, how many channels are live, and how many of the week's keeps
   are used, the last of which already turns amber for the final five. A
   header on a screen nobody lands on, repeating numbers that are already on
   the screen they DO land on, would have been a third copy of the same data.

   What was actually wrong is that the count sits at 12px in a toolbar. So the
   count is promoted below, and nothing is duplicated. */
function StreamsScreen({ streams, scores, profiles, histories, clips, activePlatform, onAdd, onRemove, onForce, me = null, clipMarks = {},
                        prefill = null, onPrefillUsed = null, focus = null, onFocusUsed = null,
                        onApprove = null, onReject = null, onOpen = null, onEdit = null, onGoReview = null }) {
  const streamsArr = Object.values(streams);
  const [sel, setSel] = useState(null);
  useEffect(()=>{ if(!sel&&streamsArr.length>0) setSel(streamsArr[0].channel); },[streamsArr.length]);
  // Sent here for one channel (Watch on a campaign card): select it once it
  // is in the list, which, after a switch to its side, is a moment later.
  useEffect(()=>{ if(focus && streams[focus]){ setSel(focus); if(onFocusUsed) onFocusUsed(); } },[focus, streams]);
  const active = streams[sel]||streamsArr[0];
  // With no streams the add panel MUST still render — this is now the only
  // place a channel can be added, so an early return here would leave a new
  // user with nowhere to start.
  if(!active) return (
    <div className="rd-streams-layout">
      <AddStreamPanel {...{streams,scores,profiles,activePlatform,onAdd,onRemove,onForce,me,prefill,onPrefillUsed}}/>
      <div className="rd-detail">
        <div className="rd-grid-empty" style={{padding:'64px 0'}}>
          <div className="ic"><Icon name="radio" size={42}/></div>
          <div className="big">No streams monitored yet</div>
          <div>Search a streamer on the left to start watching for highlights.</div>
        </div>
        <ChannelPerformance/>
      </div>
    </div>
  );
  const p = profiles[active.channel]||{};
  const sd = scores[active.channel]||{score:0,breakdown:{}};
  const hist = histories[active.channel]||[sd.score];
  // ACCEPT OR REJECT HERE (owner, 2026-11-23: "make it so you can accept or
  // reject clips in the live streams tab"). The cards always showed Approve
  // and Reject on a waiting clip, but this screen handed them empty
  // functions, so they did nothing, and neither did opening the clip. Now
  // they are the App's own approveClip / rejectClip / setModalClip, the same
  // ones Clip Review uses, so the two screens cannot disagree and a decision
  // here leaves Clip Review at once (one clips state; other tabs follow the
  // server's clip events as they always did). Waiting clips come first.
  const newest = (a,b)=>(b.created_at||0)-(a.created_at||0);
  const mine = Object.values(clips).filter(c=>c.channel===active.channel);
  const waiting = mine.filter(c=>c.status==='pending').sort(newest);
  const RECENT_SHOWN = 8;
  const recent = [...waiting, ...mine.filter(c=>c.status!=='pending').sort(newest)].slice(0, RECENT_SHOWN);
  const moreWaiting = Math.max(0, waiting.length - RECENT_SHOWN);
  const WK=['CHAT_VELOCITY','KEYWORD','SENTIMENT','AUDIO_SPIKE','VIEWER_SPIKE','SILENCE_BURST'];
  const sw = p.signal_weights||{};
  const statusColor = active.status==='live'?'var(--live)':(active.status==='reconnecting'||active.status==='queued')?'var(--pending)':'var(--fg-2)';
  const statusLabel = active.status==='queued' ? 'waiting for a slot' : active.status==='paused' ? (active.hold==='billing' ? 'paused · payment failed' : active.hold==='plan' ? 'paused · pick a plan' : active.hold==='queue_full' ? 'paused · review queue full' : active.hold==='hours' ? 'paused · out of watching hours' : 'paused · 2 hours away') : active.status;
  return (
    <div className="rd-streams-layout">
      <AddStreamPanel {...{streams,scores,profiles,activePlatform,onAdd,onRemove,onForce,me,prefill,onPrefillUsed}}
        selected={active.channel} onSelect={setSel}/>
      <div className="rd-detail">
        <div className="rd-detail-head">
          <span className="av">{initials(active.channel)}</span>
          <div>
            <h2>{active.channel}</h2>
            <div className="mt"><span className="rd-chip">{active.platform}</span><span className="rd-chip">{active.preset}</span>
              <span style={{color:statusColor,fontWeight:600}}>● {statusLabel}</span></div>
          </div>
          <div className="sp"/>
          <button className="rd-btn ghost-force" onClick={()=>onForce(active.channel)}><Icon name="zap" size={14}/>Force clip</button>
        </div>
        <div className="rd-card2 glass rd-chart-card">
          {(()=>{
            // The bar the score has to cross: the learned threshold with the
            // Settings dial applied, exactly as trigger/engine.py computes it.
            const bar = p.trigger_threshold ? p.trigger_threshold * (1 - 0.08 * (p.sensitivity || 0)) : 0;
            const ratio = bar ? sd.score / bar : 0;
            const phrase = !bar ? 'learning this channel' : ratio >= 1 ? 'over the bar' : ratio >= .85 ? 'close to the bar' : ratio >= .5 ? 'building' : 'quiet';
            return (
              <div className="rd-chart-head">
                <div>
                  <span className="lbl">Trigger score · live</span>
                  <span className={'rd-chart-state' + (ratio >= 1 ? ' hot' : '')}>{phrase[0].toUpperCase() + phrase.slice(1)}{bar ? ' · bar ' + Math.round(bar) : ''}</span>
                </div>
                <span className="big" style={{color:scoreColor(sd.score)}}>{sd.score.toFixed(1)}</span>
              </div>
            );
          })()}
          <RdScoreChart data={hist}
            threshold={p.trigger_threshold ? p.trigger_threshold * (1 - 0.08 * (p.sensitivity || 0)) : 0}
            marks={clipMarks[active.channel] || []}/>
        </div>
        <div className="rd-metrics">
          <div className="rd-metric glass"><div className="k">Threshold</div><div className="v">{p.trigger_threshold?p.trigger_threshold.toFixed(0):'—'}</div></div>
          <div className="rd-metric glass"><div className="k">Avg velocity</div><div className="v">{p.avg_velocity>0?p.avg_velocity.toFixed(1):'—'}<span style={{fontSize:12,color:'var(--fg-3)'}}> m/s</span></div></div>
          <div className="rd-metric glass"><div className="k">Approval rate</div>
            <div className="v" style={{color:p.approval_rate>=.7?'var(--live)':p.approval_rate>=.4?'var(--pending)':'var(--danger)'}}>
              {p.total_clips?Math.round(p.approval_rate*100)+'%':'—'}
            </div>
          </div>
          {/* "Reviewed", not "Total clips" (2026-10-13): this counts approve +
              reject decisions, never new detections, and a user with an empty
              queue read "22 clips" here as 22 clips gone missing. */}
          <div className="rd-metric glass" title="Clips from this channel you have approved or rejected. Clips still waiting in Clip Review are not counted."><div className="k">Reviewed</div><div className="v">{p.total_clips||0}</div></div>
        </div>
        {Object.keys(sw).length>0 && <div className="rd-card2 glass">
          <h3 style={{fontSize:14,fontWeight:700,marginBottom:16,display:'flex',alignItems:'center',gap:8}}><Icon name="sliders" size={15} style={{color:'var(--acc)'}}/>Learned signal weights</h3>
          {WK.filter(k=>sw[k]!=null).map(k=>{const v=sw[k]||1;const pct=Math.min(100,(v/2.5)*100);return <div className="rd-weight" key={k}>
            <span className="wl">{signalLabel(k)}</span>
            <span className="wt"><span className="wf" style={{width:pct+'%'}}/></span>
            <span className="wv" style={{color:v>1.1?'var(--live)':v<0.9?'var(--fg-2)':'var(--fg)'}}>{v.toFixed(2)}x</span>
          </div>;})}
        </div>}
        <div>
          <div className="rd-eyebrow rd-recent-h">
            <span>Recent clips · {active.channel}</span>
            {waiting.length>0 && <span className="rd-recent-n">{waiting.length} waiting for you</span>}
            {moreWaiting>0 && onGoReview &&
              <button className="rd-btn sm" onClick={()=>onGoReview()}>{moreWaiting} more in Clip Review</button>}
          </div>
          {recent.length===0
            ? <div className="rd-empty" style={{padding:24}}>No clips captured yet.</div>
            : <div className="rd-grid" style={{overflow:'visible',paddingRight:0}}>
                {recent.map(c=><RdClip key={c.id} clip={c} onOpen={onOpen} onApprove={onApprove} onReject={onReject} onEdit={onEdit} libraryMode/>)}
              </div>}
        </div>
        <ChannelPerformance/>
      </div>
    </div>
  );
}

// The library is the ARCHIVE: approved clips only. An undecided clip belongs in
// Clip Review and nowhere else — showing it in both places let people approve
// from here and then wonder why the review queue still had work in it, and it
// buried the clips they had actually kept under a pile of ones they hadn't
// looked at yet.
//
// That is also why there is no status filter row any more. Pending is gone from
// this screen by definition, and a rejected clip is DELETED server-side (see
// /clips/{id}/reject) rather than kept with a status — so "Rejected" could never
// match anything, and "All" and "Approved" were the same button twice. The
// streamer filter stays: it is the one that still narrows a real list.
// EDITED CLIPS IN THE CLIP LIBRARY (owner, 2026-11-21: "Edited posts dont
// show up in the clip library we need to make it show in the clip library").
// An edit is a render in the uploads library (source 'render'): the editor's
// export and Autopilot's both write one. Until this, the Clip Library listed
// approved clips only, so an edit lived in the Clip Editor's list and the
// Scheduler and nowhere a person looks for "my clips".
//
// Realtime: fetched on mount and on every reconnect (hz_refetch), and kept
// current by the same upload_added / upload_removed events the Clip Editor
// screen follows (forwarded as hz_ws). Only for accounts that can open the
// editor: /uploads refuses everyone else, so asking would be a failing
// request on every load.
function useEdits(on) {
  const [edits, setEdits] = useState([]);
  const load = useCallback(()=>{
    if(!on){ setEdits([]); return; }
    fetch('/uploads').then(r=>r.ok?r.json():null).then(d=>{
      if(d) setEdits((d.uploads||[]).filter(u=>u.source==='render'));
    }).catch(()=>{});
  },[on]);
  useEffect(()=>{
    load();
    window.addEventListener('hz_refetch', load);
    return ()=>window.removeEventListener('hz_refetch', load);
  },[load]);
  useEffect(()=>{
    const onWs = e=>{
      try{
        const m = JSON.parse(e.detail);
        if(m.event==='upload_added' && m.upload && m.upload.source==='render')
          setEdits(p=>p.some(u=>u.id===m.upload.id)?p:[m.upload,...p]);
        else if(m.event==='upload_removed')
          setEdits(p=>p.filter(u=>u.id!==m.upload_id));
      }catch{}
    };
    window.addEventListener('hz_ws', onWs);
    return ()=>window.removeEventListener('hz_ws', onWs);
  },[]);
  return [...edits].sort((a,b)=>(b.created_at||0)-(a.created_at||0));
}

// Where an edit went, from its Scheduler item (the queue is App state, kept
// live by schedule_added/updated/removed and refetchAll).
function editStatus(item) {
  if(!item) return [];
  const name = k => PITCH_NAMES[k] || k;
  const res = item.results || {};
  const tags = [];
  Object.entries(res).forEach(([k, r])=>{
    if(r && r.status==='posted') tags.push({cls:'ok', text:'Posted to ' + name(k), href:r.url || ''});
  });
  if(item.status==='failed') tags.push({cls:'bad', text:'Post failed'});
  else if(item.status==='posting') tags.push({cls:'wait', text:'Posting…'});
  else if(item.status==='pending' && !tags.length)
    tags.push({cls:'wait', text: item.scheduled
      ? 'Scheduled ' + new Date(item.due_at*1000).toLocaleString([], {weekday:'short', month:'short', day:'numeric', hour:'numeric', minute:'2-digit'})
      : 'In the Scheduler'});
  return tags;
}

function EditedCard({ up, item, onEdit }) {
  const tags = editStatus(item);
  const made = up.created_at ? new Date(up.created_at*1000).toLocaleDateString([], {month:'short', day:'numeric'}) : '';
  return (
    <div className="rd-up rd-edit">
      <video src={up.url} controls playsInline preload="metadata"/>
      <div className="ub">
        <div style={{minWidth:0,flex:1}}>
          <div className="un" title={up.filename}>{up.filename}</div>
          <div className="um">
            {made && <span>{made}</span>}
            <span className="edp-tag">Edited</span>
            {tags.map(t=>t.href
              ? <a key={t.text} className={'edp-tag '+t.cls} href={t.href} target="_blank" rel="noopener">{t.text} ↗</a>
              : <span key={t.text} className={'edp-tag '+t.cls}>{t.text}</span>)}
          </div>
        </div>
        {onEdit && <button className="rd-btn sm" onClick={()=>onEdit(up)} title="Open in the Editor">Edit</button>}
        <a className="rd-btn sm" href={up.url + '?download=1'} title="Download the edited video" aria-label="Download the edited video">
          <Icon name="download" size={13}/>
        </a>
      </div>
    </div>
  );
}

const EDITS_SHOWN = 6;
function EditedShelf({ edits, queue = [], onEdit }) {
  const [all, setAll] = useState(false);
  if(!edits.length) return null;
  const byUpload = {};
  (queue||[]).forEach(i=>{ if(i && i.upload_id) byUpload[i.upload_id] = i; });
  const shown = all ? edits : edits.slice(0, EDITS_SHOWN);
  return (
    <section className="rd-edits" aria-label="Edited clips">
      <div className="rd-edits-h">
        <Icon name="sliders" size={14}/>Edited <span className="n">{edits.length}</span>
        {edits.length > EDITS_SHOWN &&
          <button className="rd-btn sm" onClick={()=>setAll(v=>!v)}>{all ? 'Show fewer' : 'Show all ' + edits.length}</button>}
      </div>
      <div className="rd-lib-grid" style={{marginTop:12}}>
        {shown.map(u=><EditedCard key={u.id} up={u} item={byUpload[u.id]} onEdit={onEdit}/>)}
      </div>
    </section>
  );
}

function LibraryScreen({ clips, onOpen, onDelete, onEdit, onPost, onGoReview, banner = null,
                         uploadsOn = false, editorOn = uploadsOn, queue = [], onEditUpload = null }) {
  // Only an account that can open the editor has edits to show: /uploads
  // refuses everyone else (audit, 2026-11-24).
  const edits = useEdits(uploadsOn && editorOn);
  const [chanFilter, setChanFilter] = useState('all');
  // Defaults to newest APPROVAL, not newest capture. The library is the record
  // of what you decided to keep, so approving a clip puts it at the top even if
  // it was captured days ago and had been sitting in the queue since. Ordering
  // by capture time meant a clip you had just kept could appear pages down,
  // which reads as "my approval did nothing".
  //
  // It is a CHOICE now rather than the only possibility: this screen had no
  // sort at all while Review had three, so the same clips could be ordered on
  // one screen and not on the other.
  const [sortBy, setSortBy] = useState('approved');
  const [sortDir, setSortDir] = useState('desc');
  const [kind, setKind] = useState('all');
  const all = Object.values(clips);
  const approved = all.filter(c=>c.status==='approved');
  // Filterable streamers derive from the clips themselves — a newly-approved
  // streamer is selectable the moment their first clip lands over the WS.
  const channels = [...new Set(approved.map(c=>c.channel).filter(Boolean))].sort();
  const effChan = channels.includes(chanFilter) ? chanFilter : 'all';
  const hasHighlights = approved.some(c=>c.suggested);
  const effKind = (kind!=='all' && !hasHighlights) ? 'all' : kind;
  const clipsArr = sortClips(
    filterClips(approved, effChan, effKind),
    // Never grouped: nothing pending is listed here, and an approved highlight
    // should not outrank the rest of the library forever just for being one.
    sortBy, sortDir, 'strict');
  // Pending clips are not listed here, but their existence is worth surfacing —
  // otherwise hiding them reads as "my clips vanished" rather than "they are one
  // tab over waiting on you".
  const pendingCount = all.filter(c=>c.status==='pending').length;
  // A page at a time (2026-12-07). With a library of several thousand clips
  // this screen built every card at once (on a test library: about 165,000
  // elements and 3,000 picture downloads in four seconds), enough to crash a
  // browser tab. The first 60 cards are drawn; more are added as the end of
  // the grid scrolls near (and by the button). A new sort or filter starts
  // again at the top; a clip arriving over the socket does not, so scrolling
  // is never thrown back.
  const PAGE = 60;
  const [shown, setShown] = useState(PAGE);
  const viewKey = effChan + '|' + effKind + '|' + sortBy + '|' + sortDir;
  useEffect(() => { setShown(PAGE); }, [viewKey]);
  const moreRef = useRef(null);
  const hasMore = clipsArr.length > shown;
  useEffect(() => {
    const el = moreRef.current;
    if (!el || !hasMore || typeof IntersectionObserver === 'undefined') return;
    const io = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) setShown(n => n + PAGE); },
                                        { rootMargin: '1200px 0px' });
    io.observe(el);
    return () => io.disconnect();
  }, [hasMore, shown]);
  return (
    <div className="rd-scroll">
      {banner}
      <EditedShelf edits={edits} queue={queue} onEdit={onEditUpload}/>
      {/* Same two rows as Clip Review, in the same order and out of the same
          components: what you can DO on the title line, what you are LOOKING at
          below it. The screen name is not repeated here — the page header two
          inches above already says it. */}
      <div className="rd-cliphead">
      <div className="rd-toolbar">
        <span className="rd-toolbar-count">
          {clipsArr.length === approved.length
            ? approved.length + ' approved'
            : clipsArr.length + ' of ' + approved.length}
        </span>
        <div className="rd-toolbar-acts">
          {pendingCount>0 && <button className="rd-btn sm" onClick={()=>onGoReview&&onGoReview()}
            title="Undecided clips live in Clip Review"
            style={{background:'rgba(250,204,21,.12)',color:'var(--pending)',border:'1px solid rgba(250,204,21,.25)'}}>
            <Icon name="grid" size={13}/>{pendingCount} waiting in Clip Review
          </button>}
        </div>
      </div>
      {approved.length>0 && <ClipControls
        sorts={['approved','newest','trigger','virality','audience','length',
                'channel']}
        sortBy={sortBy} setSortBy={setSortBy} sortDir={sortDir} setSortDir={setSortDir}
        channels={channels} chan={effChan} setChan={setChanFilter}
        kind={effKind} setKind={setKind} hasHighlights={hasHighlights}/>}
      </div>
      {clipsArr.length===0
        ? <div className="rd-grid-empty"><div className="ic"><Icon name="film" size={42}/></div><div className="big">{edits.length ? 'No approved clips yet' : 'Nothing here yet'}</div><div>{pendingCount>0?'Approve a clip in Clip Review and it is archived here.':'Clips you approve are archived in the library.'}</div></div>
        : <div className="rd-grid" style={{overflow:'visible',paddingRight:0}}>
            {clipsArr.slice(0, shown).map(c=><RdClip key={c.id} clip={c} onOpen={onOpen} onDelete={onDelete} onEdit={onEdit} onPost={onPost} libraryMode/>)}
          </div>}
      {hasMore && <div ref={moreRef} style={{display:'flex',justifyContent:'center',padding:'16px 0 24px'}}>
        <button className="rd-btn sm" onClick={()=>setShown(n=>n+PAGE)}>Show more ({(clipsArr.length - shown).toLocaleString()} more)</button>
      </div>}
    </div>
  );
}

// Settings: things you CHANGE (owner, 2026-09-16: "this settings tab basically
// does nothing"). Per-channel preset + sensitivity (PATCH /streams/{channel}),
// account preferences (PUT /prefs), browser notifications, and the preset
// descriptions folded away as reference. State is the App's: streams,
// profiles and me.prefs all arrive over the socket and refetchAll, so a
// change made in another tab shows up here without a reload.
// The account's language (prefs.language, src/language.py): what auto-captions
// are written in and the titles on auto-edits. ONE setting, offered wherever
// captions are made as well as in Settings, because the person looking for it
// looks there (luclips, 2026-10-20: "I have checked the subtitle settings in
// the editor, but I haven't found an option to select Spanish"). Saved through
// /prefs, whose prefs_changed broadcast updates every tab, this one included.
function langName(me, code) {
  const row = ((me && me.languages) || []).find(([k]) => k === code);
  return row ? row[1] : 'English';
}
function LanguagePicker({ me, label = 'Language' }) {
  const langs = (me && me.languages) || [['en', 'English']];
  const cur = ((me && me.prefs) || {}).language || 'en';
  const [val, setVal] = useState(cur);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  useEffect(() => { setVal(cur); }, [cur]);
  const pick = async (code) => {
    setVal(code); setBusy(true); setErr('');
    try {
      const r = await fetch('/prefs', {method: 'PUT', headers: {'Content-Type': 'application/json'},
                                       body: JSON.stringify({language: code})});
      if (!r.ok) { setVal(cur); setErr('Could not save the language'); }
    } catch { setVal(cur); setErr('Could not reach the server'); }
    finally { setBusy(false); }
  };
  return (
    <div className="lang-pick">
      <label><span>{label}</span>
        <select className="rd-select" value={val} disabled={busy} onChange={e => pick(e.target.value)}>
          {langs.map(([k, n]) => <option key={k} value={k}>{n}</option>)}
        </select>
      </label>
      {err && <div className="ed-warn">{err}</div>}
    </div>
  );
}

function SettingsScreen({ streams, profiles = {}, me = null, activePlatform = 'twitch', embedded = false }) {
  const prefs = (me && me.prefs) || {};
  const canEditor = canPublishFor(me);
  const [saving, setSaving] = useState({});     // channel or pref key -> true while in flight
  const [err, setErr] = useState('');
  const platName = platLabel(activePlatform);
  const rows = Object.values(streams).filter(s => (s.platform || 'twitch') === activePlatform)
    .sort((a, b) => String(a.channel).localeCompare(String(b.channel)));

  const patchStream = async (channel, body) => {
    setSaving(p => ({...p, [channel]: true})); setErr('');
    try {
      const r = await fetch('/streams/' + encodeURIComponent(channel), {method: 'PATCH',
        headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
      if (!r.ok) { let d = 'Could not save'; try { d = (await r.json()).detail || d; } catch {} setErr(d); }
    } catch { setErr('Could not reach the server'); }
    finally { setSaving(p => { const n = {...p}; delete n[channel]; return n; }); }
  };
  const putPref = async (patch) => {
    const k = Object.keys(patch)[0];
    setSaving(p => ({...p, [k]: true})); setErr('');
    try {
      const r = await fetch('/prefs', {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(patch)});
      if (!r.ok) setErr('Could not save that setting');
    } catch { setErr('Could not reach the server'); }
    finally { setSaving(p => { const n = {...p}; delete n[k]; return n; }); }
  };

  // Browser notifications need permission, which only a click can ask for.
  const [notifPerm, setNotifPerm] = useState(() => (typeof Notification !== 'undefined' ? Notification.permission : 'unsupported'));
  const toggleNotify = async () => {
    if (prefs.notify_clips) { putPref({notify_clips: false}); return; }
    if (typeof Notification === 'undefined') return;
    let perm = Notification.permission;
    if (perm === 'default') { try { perm = await Notification.requestPermission(); } catch { perm = 'denied'; } }
    setNotifPerm(perm);
    if (perm === 'granted') putPref({notify_clips: true});
  };

  const SENS_LABEL = {'-3': 'Far fewer clips', '-2': 'Fewer clips', '-1': 'A little fewer', '0': 'As learned',
                      '1': 'A little more', '2': 'More clips', '3': 'Far more clips'};
  const Toggle = ({k, label, sub, on, onClick}) => (
    <div className="rd-field" style={{alignItems: 'center'}}>
      <div style={{flex: 1, minWidth: 0}}>
        <div className="fl">{label}</div>
        {sub && <div style={{fontSize: 12, color: 'var(--fg-3)', marginTop: 4}}>{sub}</div>}
      </div>
      <button className={'rd-btn sm' + (on ? ' grad' : '')} disabled={!!saving[k]} onClick={onClick}
        role="switch" aria-checked={!!on} style={{minWidth: 64}}>{on ? 'On' : 'Off'}</button>
    </div>
  );

  const PRESETS=[
    {name:'default',  emoji:'', desc:'General-purpose baseline. Good starting point for any stream type.'},
    {name:'small',    emoji:'', desc:'Small / growing streamers (<1k viewers). Lower thresholds catch moments that the default preset misses.'},
    {name:'fps',      emoji:'', desc:'FPS games (Valorant, CS2, Warzone, Apex). Shorter pre-roll, fast-action keywords, tighter cooldown.'},
    {name:'moba',     emoji:'',  desc:'MOBAs (League of Legends, Dota 2, SMITE). Pentakill, teamfight, and outplay keywords tuned in.'},
    {name:'chess',    emoji:'',  desc:'Chess and strategy games. Very sparse chat — only large eruptions fire. Cooldown extended to avoid duplicates.'},
    {name:'casino',   emoji:'', desc:'Casino, gambling and case-opening streams. Sensitive to win reactions; captures the moment and its aftermath.'},
    {name:'irl',      emoji:'', desc:'IRL / outdoor streams. Audio spikes and crowd reactions weighted higher than chat velocity.'},
    {name:'variety',  emoji:'', desc:'Just Chatting, reaction and variety content. Balanced settings with broad hype-word detection.'},
    {name:'sports',   emoji:'', desc:'Sports co-streams. Sensitive to goal/score spikes; longer post-roll captures the celebration.'},
  ];
  return (
    <div className={embedded ? undefined : 'rd-scroll'}>
      <div className="rd-settings">
        {err && <div className="ed-warn">{err}</div>}

        {/* ── Your channels: the preset and the sensitivity dial, per channel. */}
        <div className="rd-card glass">
          <h3><span className="si"><Icon name="radio" size={15}/></span>Your {platName} channels</h3>
          <div className="desc">Each channel learns its own bar. The preset sets the rules it starts from; the dial moves the bar up or down from what it has learned.</div>
          {rows.length === 0
            ? <div className="rd-grid-empty" style={{padding: '24px 0'}}>
                <div>No {platName} channels yet. Add one on the Live Streams tab and tune it here.</div>
              </div>
            : rows.map(s => {
                const prof = profiles[s.channel] || {};
                const sens = Number(prof.sensitivity || 0);
                const busy = !!saving[s.channel];
                return (
                  <div key={s.channel} className="rd-chan-row">
                    <div className="rd-chan-name">
                      <b>{s.channel}</b>
                      <span>{s.status || 'starting'}{prof.trigger_threshold ? ' · bar ' + Math.round(prof.trigger_threshold) : ''}</span>
                    </div>
                    <label className="rd-chan-ctl">
                      <span>Preset</span>
                      <select className="rd-select" value={s.preset || 'default'} disabled={busy}
                        onChange={e => patchStream(s.channel, {preset: e.target.value})}>
                        {PRESETS.map(p => <option key={p.name} value={p.name}>{p.name}</option>)}
                      </select>
                    </label>
                    <label className="rd-chan-ctl rd-chan-sens">
                      <span>Sensitivity · {SENS_LABEL[String(sens)] || 'As learned'}</span>
                      <input type="range" min="-3" max="3" step="1" value={sens} disabled={busy}
                        onChange={e => patchStream(s.channel, {sensitivity: +e.target.value})}
                        aria-label={'Sensitivity for ' + s.channel}/>
                      <div className="rd-chan-ends"><i>Fewer clips</i><i>More clips</i></div>
                    </label>
                  </div>
                );
              })}
        </div>

        {/* ── Defaults and behaviour: account-wide switches. */}
        <div className="rd-card glass">
          <h3><span className="si"><Icon name="cog" size={15}/></span>Defaults</h3>
          <div className="desc">How new channels start and where clips go.</div>
          <div className="rd-field" style={{alignItems: 'center'}}>
            <div style={{flex: 1, minWidth: 0}}>
              <div className="fl">Preset for new channels</div>
              <div style={{fontSize: 12, color: 'var(--fg-3)', marginTop: 4}}>What the add-channel box starts on. You can still pick another each time.</div>
            </div>
            <select className="rd-select" value={prefs.default_preset || 'default'} disabled={!!saving.default_preset}
              onChange={e => putPref({default_preset: e.target.value})}>
              {PRESETS.map(p => <option key={p.name} value={p.name}>{p.name}</option>)}
            </select>
          </div>
          {/* Only for accounts that can use the Clip Editor — the same rule as
              the server's _require_upload_access (plan includes it, and it is
              released or they are an admin). Free and Starter users, and Pro
              while the editor is held back, were shown a switch for a feature
              they do not have (2026-09-30 audit). Follows /me, so an upgrade
              shows it without a reload. */}
          {canEditor && <Toggle k="auto_editor" label="Send approved clips to the Editor"
            sub="Approving a clip also puts its file in the editor library. Off means the Edit button on the card is the only way in."
            on={prefs.auto_editor !== false} onClick={() => putPref({auto_editor: prefs.auto_editor === false})}/>}
          <Toggle k="reduce_motion" label="Reduce motion"
            sub="Skip the platform-switch sweep and the wake-up animation when a channel is added."
            on={!!prefs.reduce_motion} onClick={() => putPref({reduce_motion: !prefs.reduce_motion})}/>
        </div>

        {/* ── Language: captions and auto-edit titles (src/language.py). */}
        <div className="rd-card glass">
          <h3><span className="si"><Icon name="chat" size={15}/></span>Language</h3>
          <div className="desc">What auto-captions are written in, and the titles on your auto-edits. Pick the language of the streamers you clip.</div>
          <div className="rd-field" style={{alignItems: 'center'}}>
            <div style={{flex: 1, minWidth: 0}}>
              <div className="fl">Captions and titles</div>
              <div style={{fontSize: 12, color: 'var(--fg-3)', marginTop: 4}}>Clips already captioned in another language are captioned again the next time they are edited.</div>
            </div>
            <select className="rd-select" value={prefs.language || 'en'} disabled={!!saving.language}
              onChange={e => putPref({language: e.target.value})}>
              {((me && me.languages) || [['en', 'English']]).map(([k, n]) => <option key={k} value={k}>{n}</option>)}
            </select>
          </div>
        </div>

        {/* ── Notifications: a browser notification when a clip lands. */}
        <div className="rd-card glass">
          <h3><span className="si"><Icon name="zap" size={15}/></span>Notifications</h3>
          <div className="desc">A desktop notification the moment a clip lands in your review queue, from any tab where Highlightz is open in the background.</div>
          <Toggle k="notify_clips" label="Notify me when a clip fires"
            sub={notifPerm === 'unsupported' ? 'This browser has no notifications.'
               : notifPerm === 'denied' ? 'Blocked in this browser. Allow notifications for this site to turn it on.'
               : 'Only while this tab is open somewhere; nothing is sent by email.'}
            on={!!prefs.notify_clips && notifPerm === 'granted'} onClick={toggleNotify}/>
        </div>

        {/* ── The preset descriptions, as reference, folded away. */}
        <details className="rd-card glass rd-details">
          <summary><h3 style={{margin: 0}}><span className="si"><Icon name="film" size={15}/></span>What each preset does</h3></summary>
          <div className="rd-preset-grid" style={{marginTop: 12}}>
            {PRESETS.map(p=><div className="rd-preset" key={p.name}>
              <div className="pn">
                <span>{p.name}</span>
                {p.name==='default'&&<span className="badge2">base</span>}
              </div>
              <div className="pr" style={{marginTop:8}}><span style={{color:'var(--fg-2)',fontSize:12,lineHeight:1.5}}>{p.desc}</span></div>
            </div>)}
          </div>
        </details>
      </div>
    </div>
  );
}

// ── Tutorial ─────────────────────────────────────────────────────────────────
// The same walkthrough as /tutorial, rendered inside the app instead of in a
// second tab. It cannot be a link: the dashboard is a long-lived SPA holding a
// live socket, and navigating away throws that state out — which is exactly why
// the old link opened a new window, and exactly why reading it meant flipping
// between two windows to follow steps about the one you left.
//
// Content comes from /tutorial/content, serialised from the same dataclasses
// the public page renders. Transcribing it here would guarantee the two drift.

// **like this** -> <b>like this</b>. Split on the delimiter rather than a
// regex: this file is a Python string and a backslash in it is a bug waiting
// to happen.
function tutBold(text){
  const parts = String(text||'').split('**');
  return parts.map((p,i)=> i%2 ? <b key={i}>{p}</b> : <React.Fragment key={i}>{p}</React.Fragment>);
}

function TutMedia({ m }){
  if(!m) return null;
  // A missing screenshot draws a labelled box, never a broken-image icon —
  // the same choice the public page makes, so the two agree about what a
  // not-yet-captured slot looks like.
  if(!m.exists) return (
    <div className="tut-ph" role="img" aria-label={m.alt}>
      <span className="tut-ph-k">{m.kind==='video'?'Video':'Screenshot'} coming soon</span>
      <span className="tut-ph-a">{m.alt}</span>
    </div>
  );
  if(m.kind==='video') return (
    <figure className="tut-fig">
      <video className="tut-media" controls playsInline preload="none" poster={m.poster} width={m.width} height={m.height}>
        <source src={m.src}/>
      </video>
      {m.caption && <figcaption className="tut-cap">{m.caption}</figcaption>}
    </figure>
  );
  return (
    <figure className="tut-fig">
      {/* loading="lazy" matters here: the tab holds a dozen full-width
          screenshots and eager-loading them all stalls the first paint. */}
      <img className="tut-media" src={m.src} alt={m.alt} width={m.width} height={m.height} loading="lazy"/>
    </figure>
  );
}

function TutSection({ s }){
  return (
    <section className="tut-sec" id={'tut-' + s.id}>
      <h3 className="tut-h">{s.title}{s.plan && <span className="tut-plan">{s.plan}</span>}</h3>
      {s.body && <p className="tut-body">{tutBold(s.body)}</p>}
      {s.steps.length > 0 && <ol className="tut-steps">
        {s.steps.map((t,i)=><li key={i}>{tutBold(t)}</li>)}
      </ol>}
      {s.note && <p className="tut-note">{tutBold(s.note)}</p>}
      <TutMedia m={s.media}/>
      {s.tip && <aside className="tut-tip"><span className="tut-tip-k">Tip</span><p>{tutBold(s.tip)}</p></aside>}
    </section>
  );
}

function TutorialScreen({ doc, onGo }){
  const [openFaq, setOpenFaq] = useState(-1);
  const [active, setActive] = useState('');
  const bodyRef = useRef(null);

  // The contents rail, built once so the scroll spy and the links agree on
  // exactly which sections are targets.
  const toc = doc ? [{id:'tut-top', nav:'Overview'}, {id:'tut-quickstart', nav:'Get started'}]
    .concat(doc.features.map(f=>({id:'tut-'+f.id, nav:f.nav})))
    .concat([{id:'tut-plans', nav:'Plans'}, {id:'tut-faq', nav:'Questions'}]) : [];

  // Which section the reader is actually looking at, so the rail can say so.
  //
  // Scroll listener on the SCROLLING ELEMENT, not the window: this screen
  // scrolls inside .rd-scroll and window scroll never fires.
  //
  // Only TOC TARGETS count. Every step of the quickstart is a .tut-sec too but
  // none of them are in the rail, so matching on all sections left the rail
  // blank for the whole first third of the page — highlighting nothing exactly
  // where a new reader is.
  useEffect(()=>{
    const el = bodyRef.current; if(!el || !doc) return;
    const ids = toc.map(t=>t.id);
    const onScroll = ()=>{
      const top = el.getBoundingClientRect().top;
      let cur = ids[0] || '';
      for(const id of ids){
        const sec = document.getElementById(id);
        if(sec && sec.getBoundingClientRect().top - top <= 90) cur = id;
      }
      setActive(cur);
    };
    onScroll();
    el.addEventListener('scroll', onScroll, {passive:true});
    return ()=>el.removeEventListener('scroll', onScroll);
  },[doc]);

  if(!doc) return (
    <div className="rd-scroll"><div className="rd-tut">
      <div className="rd-empty" style={{padding:32}}>Loading the walkthrough…</div>
    </div></div>
  );

  const jump = id => {
    const el = document.getElementById(id);
    if(el) el.scrollIntoView({behavior:'smooth', block:'start'});
  };

  return (
    <div className="rd-scroll" ref={bodyRef}>
      <div className="rd-tut">
        <aside className="tut-toc">
          <div className="tut-toc-k">On this page</div>
          {toc.map(t=>
            <button key={t.id} className={'tut-toc-l' + (active===t.id?' on':'')}
              onClick={()=>jump(t.id)}>{t.nav}</button>)}
          {/* The printable copy still exists and some people want it on a
              second screen while they work. Not the primary path any more. */}
          <a className="tut-toc-out" href="/tutorial" target="_blank" rel="noopener">
            Open as a page ↗
          </a>
        </aside>

        <div className="tut-main">
          <section className="tut-sec" id="tut-top">
            <h2 className="tut-title">{doc.hero.title}</h2>
            <p className="tut-lead">{doc.hero.lead}</p>
            <TutMedia m={doc.hero.media}/>
          </section>

          <section className="tut-sec" id="tut-quickstart">
            <h2 className="tut-title">{doc.quickstart.title}</h2>
            <p className="tut-lead">{doc.quickstart.lead}</p>
          </section>
          {doc.quickstart.sections.map(s=><TutSection key={s.id} s={s}/>)}

          {doc.features.map(s=><TutSection key={s.id} s={s}/>)}

          <section className="tut-sec" id="tut-plans">
            <h2 className="tut-title">{doc.plans.title}</h2>
            <div className="tut-tablewrap">
              <table className="tut-table">
                <thead><tr>{doc.plans.rows[0].map((c,i)=><th key={i}>{c}</th>)}</tr></thead>
                <tbody>
                  {doc.plans.rows.slice(1).map((r,i)=>
                    <tr key={i}>{r.map((c,j)=>j===0?<th key={j}>{c}</th>:<td key={j}>{c}</td>)}</tr>)}
                </tbody>
              </table>
            </div>
          </section>

          <section className="tut-sec" id="tut-faq">
            <h2 className="tut-title">{doc.faq.title}</h2>
            <p className="tut-lead">{doc.faq.lead}</p>
            <div className="tut-faq">
              {doc.faq.items.map((f,i)=>
                <div className={'tut-q' + (openFaq===i?' on':'')} key={i}>
                  <button className="tut-q-h" onClick={()=>setOpenFaq(openFaq===i?-1:i)}
                    aria-expanded={openFaq===i}>
                    <span>{f.q}</span><span className="tut-q-c">{openFaq===i?'−':'+'}</span>
                  </button>
                  {/* Answers carry <b> and <a> from the content file. It is our
                      own copy, not user input, and it never reaches this
                      component from anywhere else. */}
                  {openFaq===i && <div className="tut-q-a" dangerouslySetInnerHTML={{__html: f.a}}/>}
                </div>)}
            </div>
          </section>

          <section className="tut-sec">
            <h2 className="tut-title">{doc.support.title}</h2>
            {/* The public page tells readers to use the Feedback tab. They are
                already inside the app, so the tab is one click away — make it
                a button rather than an instruction. */}
            <p className="tut-body">Ask us directly and it comes straight through.</p>
            <button className="rd-btn grad" onClick={()=>onGo('feedback')}>
              <Icon name="chat" size={14}/>Open Feedback
            </button>
          </section>
        </div>
      </div>
    </div>
  );
}

const NAV=[{id:'streams',label:'Live Streams',icon:'radio'},{id:'review',label:'Clip Review',icon:'grid'},{id:'library',label:'Clip Library',icon:'film'},{id:'vod',label:'VOD Scanner',icon:'video'},{id:'uploads',label:'Editor',icon:'upload'},{id:'schedule',label:'Scheduler',icon:'clock'},{id:'marketplace',label:'Marketplace',icon:'trophy',marketOnly:true},{id:'training',label:'Training',icon:'sparkles',labelerOnly:true},{id:'landing',label:'Landing Page',icon:'trending',adminOnly:true},{id:'tutorial',label:'Tutorial',icon:'book'},{id:'settings',label:'Settings',icon:'cog'},{id:'feedback',label:'Feedback',icon:'chat'}];
// Tabs that close on Kick WHEN `kickOpen` (in the app) is false. Kick
// monitoring went live on 2026-09-15 (chat + audio + viewers, clips cut from
// live capture — no Kick-hosted clip, no Highlight clips) as an admin-only
// beta and opened to everyone on 2026-09-16, so today nothing is blocked;
// the list stays so Kick can be closed again with one flag. Used by BOTH
// the route dispatch and the nav, so a blocked tab is greyed out and
// unclickable rather than looking live and then dead-ending; Account,
// Feedback, the platform switch and Sign out always stay live so Kick is
// never a trap.
const KICK_BLOCKED=['review','streams','library','vod','uploads','schedule','settings'];
// YOUTUBE (2026-12-23). A YouTube moment has no video file: YouTube refuses
// the server the stream, so a moment is a second in the broadcast, played in
// YouTube's own player. The screens that work on a clip's video are closed on
// that side, for the route and the nav alike (as KICK_BLOCKED is).
const YT_BLOCKED=['vod','uploads','schedule'];
const PLAT_NAMES={twitch:'Twitch',kick:'Kick',youtube:'YouTube'};
const platLabel=p=>PLAT_NAMES[p]||'Twitch';
// The server's refusal as a sentence. A 422 carries a list, and the sentence
// written for the person sits in its first entry, after "Value error, ".
const errText=e=>{
  const d=e&&e.detail;
  if(Array.isArray(d)) return String((d[0]&&d[0].msg)||'failed').replace('Value error, ','');
  return d||'failed';
};
// How long the platform-switch sweep runs. Mirrors the .plat-wipe animation
// duration in the stylesheet; the screen swaps at the halfway point.
const PLAT_SWEEP_MS=800;
const HEAD={streams:['Live Streams','Add channels and watch them score in real time'],review:['Clip Review','Approve or reject the highlights the bot caught'],library:['Clip Library','Every clip you have approved, and every edit'],vod:['VOD Scanner','Find highlight moments in finished streams'],uploads:['Editor','Edit clips for vertical, or let Autopilot do it for every clip you accept'],schedule:['Scheduler','Your clips, posted for you at the time you set'],marketplace:['Marketplace','Campaigns to clip for prizes and pay, or one to fund for your stream'],training:['Training Studio','Blind-score clips to calibrate the formula'],landing:['Landing Page','Curate the example clips visitors see'],tutorial:['Tutorial','How every screen works, start to finish'],settings:['Settings','Your channels, defaults, plan and connected accounts'],feedback:['Feedback','Questions, bugs & suggestions']};

function TrainingScreen() {
  // Blind scoring studio: the queue endpoint strips every bot judgment
  // (scores, signals, even the generated title), so the human rates the clip
  // with zero anchoring. The server pairs each submission with the bot's
  // hidden signal vector at save time. Only dimensions a human can honestly
  // judge from watching: chat velocity and keyword sliders were removed —
  // guessing at message rates just polluted the dataset.
  const DIMS = [
    ['sentiment','Sentiment','How emotionally charged?'],
    ['audio','Audio spike','How loud / reactive was it?'],
    ['virality','Virality','Would this travel — shareable, meme-able, clip-worthy?'],
  ];
  const FRESH = {sentiment:5,audio:5,virality:5};
  const [queue, setQueue] = useState(null);
  const [stats, setStats] = useState(null);
  const [agree, setAgree] = useState(null);
  // 'own'       — your account's clips, nobody has scored them.
  // 'agreement' — clips a TEAMMATE already scored, that you have not. The
  //               only way to find out whether the thing we call "human
  //               virality" is a shared judgement or one person's taste.
  const [mode, setMode] = useState('own');
  const [idx, setIdx] = useState(0);
  const [vals, setVals] = useState({...FRESH});
  const [busy, setBusy] = useState(false);
  const [playerTry, setPlayerTry] = useState(0);
  const loadStats = ()=>fetch('/training/stats').then(r=>r.ok?r.json():null).then(setStats).catch(()=>{});
  const loadAgree = ()=>fetch('/training/agreement').then(r=>r.ok?r.json():null).then(setAgree).catch(()=>{});
  // useCallback + [mode]: `load` is read by the effect below AND by submit, so
  // a stale closure here would keep refetching the queue you just left.
  const load = useCallback(()=>{
    fetch('/training/queue?mode=' + mode).then(r=>r.ok?r.json():[])
      .then(q=>{setQueue(q);setIdx(0);setPlayerTry(0);}).catch(()=>setQueue([]));
    loadStats(); loadAgree();
  }, [mode]);
  useEffect(()=>{
    setQueue(null);   // show Loading rather than the previous mode's clips
    load();
    // Realtime: a freshly-fired clip joins the blind queue live, teammates'
    // submissions tick the counter live, and the screen self-heals on
    // reconnect/deploy like every other data source.
    const onWs = e => { try {
      const m = JSON.parse(e.detail);
      if(m.event==='clip_ready') load();
      else if(m.event==='training_scored'){
        setStats(s=>({...(s||{by_labeler:{}}), total: m.total}));
        loadStats();   // refresh the per-trainer breakdown too
        loadAgree();   // a completed pair moves the agreement number
        // Someone else just scored this clip. In cross-rate mode that does not
        // remove it — a second opinion is the entire point — but in your OWN
        // queue it is gone, and leaving it on screen means submitting into a
        // 409 after watching thirty seconds of video.
        if(mode === 'own' && m.clip_id)
          setQueue(q=>Array.isArray(q)?q.filter(c=>c.id!==m.clip_id):q);
      }
    } catch {} };
    window.addEventListener('hz_refetch', load);
    window.addEventListener('hz_ws', onWs);
    return ()=>{ window.removeEventListener('hz_refetch', load); window.removeEventListener('hz_ws', onWs); };
  },[load, mode]);
  const cur = queue && queue.length ? queue[Math.min(idx, queue.length-1)] : null;
  // Score first, then (optionally) resolve the clip in the same click —
  // trainers never need to visit Clip Review, which keeps them blind.
  const submit = async (verdict)=>{
    if(!cur || busy) return;
    setBusy(true);
    try{
      const r = await fetch('/training/score',{method:'POST',headers:{'Content-Type':'application/json'},
        body: JSON.stringify({clip_id: cur.id, ...vals})});
      if(r.ok || r.status===409){
        // Only ever resolve YOUR OWN clip. In cross-rate mode the clip belongs
        // to another account and approving it is not yours to do.
        // The weekly library cap cannot refuse this one: /training/* is behind
        // _require_labeler, and get_plan resolves every labeler to pro, which
        // has no library ceiling. If that ever changes, a 403 here would leave
        // the clip pending in Clip Review rather than losing it — recoverable,
        // but it would need a message instead of this silent catch.
        if(mode==='own' && (verdict==='approve'||verdict==='reject')){
          await fetch(`/clips/${cur.id}/${verdict}`,{method:'POST'}).catch(()=>{});
        }
        setQueue(q=>q.filter(c=>c.id!==cur.id)); setIdx(0); setVals({...FRESH});
        setPlayerTry(0); loadStats(); loadAgree();
      }
    } catch {} finally { setBusy(false); }
  };
  const skip = ()=>{ if(queue&&queue.length) { setIdx(i=>(i+1)%queue.length); setVals({...FRESH}); setPlayerTry(0); } };
  // Inline playback on every screen size — trainers score from their phones
  // too. Tap-to-play (autoplay=false) works on modern mobile browsers; the
  // Twitch link under the player is the escape hatch, never the only path.
  const embedSrc = cur && cur.embed_url
    ? cur.embed_url + (cur.embed_url.indexOf('?')>=0?'&':'?') + 'parent=' + location.hostname + '&autoplay=false'
    : '';
  return (
    <div className="rd-scroll">
      <div className="rd-settings">
        <div className="rd-section-title">
          <span className="cnt">{queue===null?'Loading…':queue.length+' clip'+(queue.length===1?'':'s')+' waiting for you'}{stats?` · ${stats.total} scored by the team`:''}</span>
        </div>
        <div className="rd-filters" style={{marginBottom:12,alignSelf:'flex-start'}}>
          {[['own','My queue'],['agreement','Cross-rate']].map(([m,label])=>(
            <button key={m} className={'rd-filter'+(mode===m?' active':'')}
              onClick={()=>setMode(m)}
              title={m==='own'
                ? 'Clips from your own channels that nobody has scored yet'
                : 'Clips a teammate already scored — rate them blind so we can measure whether people agree'}>
              {label}
            </button>))}
        </div>
        {mode==='agreement' &&
          <div className="rd-card glass" style={{marginBottom:12,padding:'12px 16px'}}>
            <div style={{display:'flex',gap:8,alignItems:'center',flexWrap:'wrap',marginBottom:agree&&agree.clips_rated_twice?10:0}}>
              <Icon name="sparkles" size={15}/>
              <span style={{flex:1,minWidth:240,fontSize:12,color:'var(--fg-2)'}}>
                <b style={{color:'var(--fg)'}}>Somebody already rated these.</b> You will
                not be shown what they said — an anchored second opinion measures
                suggestibility, not agreement. Rate what YOU saw.
              </span>
            </div>
            {agree && agree.clips_rated_twice > 0 &&
              <div style={{display:'flex',gap:8,flexWrap:'wrap',alignItems:'center'}}>
                <span className="rd-tag" style={{background:'rgba(184,106,220,.16)',color:'var(--acc)',fontWeight:800,fontSize:12}}>
                  {agree.clips_rated_twice} rated twice
                </span>
                {agree.agreement!==null && <span className="rd-tag">
                  agreement {agree.agreement>=0?'+':''}{agree.agreement}
                </span>}
                {agree.median_gap!==null && <span className="rd-tag">
                  typical gap {agree.median_gap} of 10
                </span>}
                {agree.within_two!==null && <span className="rd-tag">
                  {agree.within_two}% within 2 points
                </span>}
                {Object.entries(agree.by_pair||{}).map(([who,d])=>
                  <span key={who} className="rd-tag" style={{color:'var(--fg-3)'}}>{who}: {d.n}</span>)}
              </div>}
            {agree && !agree.clips_rated_twice &&
              <div style={{fontSize:12,color:'var(--fg-3)'}}>
                No clip has two ratings yet — the first few you score here create the
                very first measurement of whether this team agrees with itself.
              </div>}
          </div>}
        <div className="rd-card glass" style={{marginBottom:12,padding:'12px 16px',fontSize:12,color:'var(--fg-2)',display:'flex',gap:8,alignItems:'center',flexWrap:'wrap'}}>
          <Icon name="sparkles" size={15}/>
          <span style={{flex:1,minWidth:220}}><b style={{color:'var(--fg)'}}>You're scoring blind.</b> The bot's numbers are hidden on purpose — rate what YOU saw, 1 (nothing) to 10 (insane). Your scores get paired with the bot's hidden read to recalibrate the formula.</span>
          {stats && <span style={{display:'flex',gap:4,alignItems:'center',flexWrap:'wrap'}}>
            <span className="rd-tag" style={{background:'rgba(184,106,220,.16)',color:'var(--acc)',fontWeight:800,fontSize:12}}>{stats.total} trained</span>
            {Object.entries(stats.by_labeler||{}).sort((a,b)=>b[1]-a[1]).map(([name,n])=>
              <span key={name} className="rd-tag">{name}: {n}</span>)}
          </span>}
        </div>
        {!cur
          ? <div className="rd-card glass" style={{textAlign:'center',padding:'48px 24px'}}>
              <div style={{marginBottom:12,color:'var(--acc)'}}><Icon name="check" size={36}/></div>
              <h3 style={{fontSize:17,justifyContent:'center'}}>Queue clear</h3>
              <div className="desc">{mode==='agreement'
                ? 'Nothing left that a teammate has rated and you have not. Score some in My queue — every one you do becomes cross-rateable for somebody else.'
                : 'New clips land here automatically as the bot captures them.'}</div>
            </div>
          : <div className="rd-card glass">
              <div style={{display:'flex',justifyContent:'space-between',alignItems:'baseline',flexWrap:'wrap',gap:8,marginBottom:12}}>
                <h3 style={{margin:0}}>{cur.channel}<span style={{fontSize:12,color:'var(--fg-3)',fontWeight:500,marginLeft:8}}>{cur.game||''}</span></h3>
                <span style={{fontSize:12,color:'var(--fg-3)'}}>{new Date((cur.created_at||0)*1000).toLocaleString()}</span>
              </div>
              {embedSrc
                ? <>
                    <div style={{position:'relative',paddingBottom:'56.25%',borderRadius:12,overflow:'hidden',background:'#000'}}>
                      <iframe key={playerTry} src={embedSrc+'&_r='+playerTry} style={{position:'absolute',inset:0,width:'100%',height:'100%',border:0}} allow="autoplay; fullscreen; encrypted-media; picture-in-picture" allowFullScreen scrolling="no" title="Clip"/>
                    </div>
                    <div style={{display:'flex',alignItems:'center',gap:12,marginTop:8,fontSize:12,color:'var(--fg-3)'}}>
                      <span>Player showing an error?</span>
                      <button className="rd-btn sm" onClick={()=>setPlayerTry(t=>t+1)}>Reload player</button>
                      {cur.twitch_url && <a href={cur.twitch_url} target="_blank" rel="noopener" style={{color:'var(--acc)',textDecoration:'none',fontWeight:600}}>Watch on Twitch ↗</a>}
                    </div>
                  </>
                : <a href={cur.twitch_url||'#'} target="_blank" rel="noopener" className="rd-btn sm" style={{textDecoration:'none'}}>Watch on Twitch ↗</a>}
              <div style={{marginTop:16,display:'flex',flexDirection:'column',gap:12}}>
                {DIMS.map(([key,label,hint])=>(
                  <div key={key} className="tr-dim">
                    <div className="tr-dim-head">
                      <span className="tr-dim-label">{label}<span className="tr-dim-hint">{hint}</span></span>
                      <span className="tr-dim-val">{vals[key]}</span>
                    </div>
                    <input type="range" min="1" max="10" step="1" value={vals[key]}
                           onChange={e=>setVals(v=>({...v,[key]:parseInt(e.target.value,10)}))}
                           className="tr-slider"/>
                  </div>
                ))}
              </div>
              <div style={{display:'flex',gap:8,marginTop:16,flexWrap:'wrap',alignItems:'center'}}>
                {/* Approve/Reject belong to the clip's OWNER. In cross-rate mode
                    it is somebody else's clip, so scoring is the whole job. */}
                {mode==='own' ? <>
                  <button className="rd-btn live" disabled={busy} onClick={()=>submit('approve')} style={{opacity:busy?0.6:1}}>
                    <Icon name="check" size={14}/>{busy?'Saving…':'Score & Approve'}
                  </button>
                  <button className="rd-btn danger" disabled={busy} onClick={()=>submit('reject')} style={{opacity:busy?0.6:1}}>
                    <Icon name="x" size={14}/>Score & Reject
                  </button>
                  <button className="rd-btn sm" disabled={busy} onClick={()=>submit(null)} title="Save the sliders and leave the clip pending for later review">Score only</button>
                </> : (
                  <button className="rd-btn grad" disabled={busy} onClick={()=>submit(null)} style={{opacity:busy?0.6:1}}>
                    <Icon name="check" size={14}/>{busy?'Saving…':'Save my score'}
                  </button>
                )}
                {queue.length>1&&<button className="rd-btn sm" onClick={skip}>Skip</button>}
              </div>
            </div>}
      </div>
    </div>
  );
}

function LandingScreen({ clips, featured, onToggle, onMove, onGrab, onPlace, myUrls }) {
  // Admin-only curation of the landing page. Featured entries come from
  // /landing/showcase — the same payload visitors get — so what is listed here
  // is literally what the site is showing.
  //
  // ONE LIST, TWO DESTINATIONS. The hero wall shows four channels being scored
  // and wants variety ACROSS channels; the examples grid is a spread of the
  // best clips and can repeat a channel happily. They used to be the same
  // list, so tuning one wrecked the other.
  const [q, setQ] = useState('');
  const max = 8;
  const inHero    = featured.filter(f=>f.hero    !== false);
  const inGallery = featured.filter(f=>f.gallery !== false);
  // The wall draws four tiles (two on a phone). Fewer than four and it repeats
  // channels, which argues against the thing the section exists to show.
  const heroShort = inHero.length > 0 && inHero.length < 4;
  const heroChannels = new Set(inHero.map(f=>(f.channel||'').toLowerCase()));
  const featuredIds = featured.map(f=>f.id);
  const eligible = Object.values(clips)
    .filter(c=>c.status==='approved' && c.platform==='twitch' && c.twitch_url && !featuredIds.includes(c.id))
    .filter(c=>!q.trim() || (c.channel||'').toLowerCase().includes(q.trim().toLowerCase()))
    .sort((a,b)=>(b.virality_score||0)-(a.virality_score||0));
  const full = featured.length >= max;
  const thumb = (c)=> c.thumbnail_url
    ? <img src={c.thumbnail_url} alt="" style={{width:96,height:54,objectFit:'cover',borderRadius:8,flexShrink:0,background:'var(--rd-bg-2)'}}/>
    : <div style={{width:96,height:54,borderRadius:8,flexShrink:0,background:'linear-gradient(135deg,#2a1840,#3a1a4d)'}}/>;
  const row = (c, right)=>(
    <div key={c.id} style={{display:'flex',alignItems:'center',gap:12,padding:'8px 12px',borderRadius:12,
      background:'rgba(255,255,255,.03)',border:'1px solid var(--hair)',minWidth:0}}>
      {thumb(c)}
      <div style={{minWidth:0,flex:1}}>
        <div style={{fontWeight:700,fontSize:14,overflow:'hidden',textOverflow:'ellipsis',whiteSpace:'nowrap'}}>
          {c.clip_title||c.stream_title||'Clip'}</div>
        <div style={{fontSize:12,color:'var(--fg-3)',marginTop:4}}>
          {/* Same suppression as the review card: a crowd suggestion has no
              trigger score, and "0% trigger" here would read as a rating. */}
          {c.channel}{c.game?' · '+c.game:''} · {c.suggested?'highlight':Math.round(c.score||c.trigger_score||0)+'% trigger'}</div>
      </div>
      <div style={{display:'flex',gap:4,flexShrink:0}}>{right}</div>
    </div>
  );
  return (
    <div className="rd-scroll">
      <div className="rd-settings">
        <div className="rd-section-title">
          <h2>On the landing page</h2>
          <span className="cnt">{featured.length} of {max} slots · {inHero.length} in the hero · {inGallery.length} in the examples</span>
        </div>
        {heroShort && <div className="rd-card glass" style={{padding:'8px 16px',marginBottom:12,fontSize:12,color:'var(--pending)'}}>
          The hero wall draws four tiles and only {inHero.length} clip{inHero.length===1?' is':'s are'} set
          to Hero, so it will repeat {inHero.length===1?'that one':'them'}. Add {4-inHero.length} more.
        </div>}
        {inHero.length >= 4 && heroChannels.size < 4 && <div className="rd-card glass"
          style={{padding:'8px 16px',marginBottom:12,fontSize:12,color:'var(--pending)'}}>
          The hero clips come from only {heroChannels.size} channel{heroChannels.size===1?'':'s'}. The wall
          is meant to show several channels being watched at once, so it currently argues the opposite —
          feature a clip from {4-heroChannels.size} more channel{4-heroChannels.size===1?'':'s'}.
        </div>}
        {inGallery.length === 0 && featured.length > 0 && <div className="rd-card glass"
          style={{padding:'8px 16px',marginBottom:12,fontSize:12,color:'var(--pending)'}}>
          Nothing is set to Examples, so the sample clips section is hidden on the landing page.
        </div>}
        <div className="rd-card glass" style={{marginBottom:12,padding:'12px 16px',fontSize:12,color:'var(--fg-2)',
          display:'flex',gap:8,alignItems:'center',flexWrap:'wrap'}}>
          <Icon name="trending" size={15}/>
          <span style={{flex:1,minWidth:220}}>These are the real clips visitors see at
            highlightz.app. <b>Hero</b> puts a clip in the animated wall at the top —
            it needs four, from four different channels, or the wall repeats itself.
            <b> Examples</b> puts it in the sample clips grid further down. Order here
            is the order they appear in both. <b>Grab</b> copies one into your own Clip
            Library so the team can trade clips — it links to the same Twitch clip,
            nothing is re-hosted.</span>
          <a href="/" target="_blank" rel="noopener" className="rd-btn sm" style={{textDecoration:'none'}}>View live page ↗</a>
        </div>
        {featured.length===0
          ? <div className="rd-card glass" style={{textAlign:'center',padding:'32px 24px',marginBottom:24}}>
              <div className="desc">No clips featured yet — add a few from the list below and the
                examples section appears on the landing page.</div>
            </div>
          : <div style={{display:'flex',flexDirection:'column',gap:8,marginBottom:24}}>
              {featured.map((c,i)=>{
                // Already in your library? Say so rather than offering a
                // button that errors — the server refuses a duplicate, and a
                // dead button is worse than no button.
                const mine = myUrls.has(c.twitch_url);
                const h = c.hero !== false, g = c.gallery !== false;
                const chip = (on,label,where,tip)=>(
                  <button className={'rd-btn sm'+(on?' live':'')} title={tip}
                    onClick={()=>onPlace(c.id, where, !on)}>{on?'✓ ':''}{label}</button>
                );
                return row(c,<>
                  {chip(h,'Hero','hero','Show this clip in the animated wall at the top')}
                  {chip(g,'Examples','gallery','Show this clip in the sample clips grid')}
                  <button className="rd-btn sm" disabled={mine} onClick={()=>onGrab(c.id)}
                    title={mine?'Already in your clips':'Copy this clip into your own library'}>
                    {mine ? 'In yours' : 'Grab'}
                  </button>
                  <button className="rd-btn sm" disabled={i===0} onClick={()=>onMove(c.id,'up')} title="Move up">↑</button>
                  <button className="rd-btn sm" disabled={i===featured.length-1} onClick={()=>onMove(c.id,'down')} title="Move down">↓</button>
                  <button className="rd-btn sm danger" onClick={()=>onToggle(c.id)}>Remove</button>
                </>);
              })}
            </div>}

        <div className="rd-section-title">
          <h2>Approved clips you can add</h2>
          <span className="cnt">{eligible.length} available</span>
        </div>
        <div style={{margin:'8px 0 12px'}}>
          <input className="rd-input" placeholder="filter by streamer" value={q} onChange={e=>setQ(e.target.value)}
            style={{maxWidth:280}}/>
        </div>
        {full && <div className="rd-card glass" style={{padding:'8px 16px',marginBottom:12,fontSize:12,color:'var(--pending)'}}>
          All {max} slots are full — remove one above to add another.</div>}
        {eligible.length===0
          ? <div className="rd-card glass" style={{textAlign:'center',padding:'32px 24px'}}>
              <div className="desc">{q.trim()?'No approved clips from that streamer.':'Approve some Twitch clips first — approved clips show up here.'}</div>
            </div>
          : <div style={{display:'flex',flexDirection:'column',gap:8}}>
              {eligible.slice(0,40).map(c=>row(c,
                <button className="rd-btn sm live" disabled={full} onClick={()=>onToggle(c.id)}>Add</button>))}
            </div>}
      </div>
    </div>
  );
}

/* Tiles for the accounts Highlightz posts to, in the same shape as the Twitch
   and Kick rows on the Account screen. Plain marks, no external images. */
const POST_BRAND = {
  tiktok:    {bg:'rgba(255,255,255,.10)', fill:'#ffffff', text:'#ffffff',
              path:<path d="M16.6 3c.3 2.4 1.7 3.9 4 4.1v3.1c-1.5.1-2.8-.4-4-1.2v6.3c0 4-3.3 6.2-6.4 5.6-2.4-.5-4.2-2.6-4.2-5.1 0-3.2 2.9-5.6 6.2-5v3.3c-1.6-.5-3.1.5-3.1 2 0 1.2 1 2.1 2.2 2.1 1.4 0 2.2-1 2.2-2.4V3z"/>},
  instagram: {bg:'rgba(225,48,108,.16)', fill:'none', stroke:'#e1306c', text:'#e1306c',
              path:<><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.3" cy="6.7" r=".6" fill="#e1306c"/></>},
  youtube:   {bg:'rgba(255,0,51,.14)', fill:'#ff0033', text:'#ff4d6a',
              path:<path d="M21.6 7.2a2.5 2.5 0 0 0-1.8-1.8C18.2 5 12 5 12 5s-6.2 0-7.8.4A2.5 2.5 0 0 0 2.4 7.2C2 8.8 2 12 2 12s0 3.2.4 4.8a2.5 2.5 0 0 0 1.8 1.8C5.8 19 12 19 12 19s6.2 0 7.8-.4a2.5 2.5 0 0 0 1.8-1.8c.4-1.6.4-4.8.4-4.8s0-3.2-.4-4.8zM10 15V9l5.2 3z"/>},
  x:         {bg:'rgba(255,255,255,.10)', fill:'#ffffff', text:'#ffffff',
              path:<path d="M17.6 3h3.1l-6.8 7.8L22 21h-6.3l-4.9-6.4L5.2 21H2.1l7.3-8.3L1.7 3h6.4l4.4 5.9zm-1.1 16.2h1.7L7.2 4.7H5.4z"/>},
  other:     {bg:'rgba(255,255,255,.10)', fill:'#ffffff', text:'#ffffff', path:<circle cx="12" cy="12" r="6"/>},
};

function AccountScreen({ me, connections = [], accountsOn = false, embedded = false }) {
  const [deleting, setDeleting]   = useState(false);
  const [confirmDel, setConfirmDel] = useState(false);
  const [delErr, setDelErr]       = useState('');
  // The posting accounts (TikTok, Instagram, YouTube) sit in the same card as
  // Twitch and Kick. They come from the App's `connections` state, which
  // publish_connections_changed and refetchAll keep current, so a connect, a
  // disconnect or a dead token shows here with no refresh.
  const [dropping, setDropping]   = useState('');
  const [acctErr, setAcctErr]     = useState('');
  const POST_ORDER = ['tiktok', 'instagram', 'youtube', 'x'];
  const postable = (connections || []).filter(c => c.connected || c.configured)
    .sort((a, b) => POST_ORDER.indexOf(a.id) - POST_ORDER.indexOf(b.id));
  const dropAccount = async (c) => {
    if (dropping) return;
    setDropping(c.id); setAcctErr('');
    try {
      const r = await fetch('/publish/connections/' + c.id, {method:'DELETE'});
      if (!r.ok) setAcctErr('Could not disconnect ' + c.label);
    } catch { setAcctErr('Could not reach the server'); }
    setDropping('');
  };
  const sub        = me.subscription_status || 'none';
  const trialDays  = me.trial_days_left || 0;
  const isTrial    = sub === 'trialing';
  // FREE IS A PLAN, NOT THE ABSENCE OF ONE. This row used to read
  // "No subscription" in the dim/inactive colour for everyone on the free
  // tier — so a new signup opened Account and the most prominent line on the
  // screen told them they had nothing, which reads as the product being
  // broken rather than as the tier working. The wording predates the free
  // tier, when no subscription really did mean no access. Lapsed states say
  // where the user landed for the same reason: they still have the product.
  // FREE HAS CLOSED (2026-12-26): an account with no plan (me.plan 'locked')
  // is told so, in the words of how it got there, and an account inside its
  // two weeks is told the day they end. Before the close, and for everyone
  // on a plan, the labels are what they were.
  const noPlan = me.plan === 'locked';
  const freeEnds = me.free && me.free.ends_at
    ? new Date(me.free.ends_at * 1000).toLocaleDateString(undefined, {month: 'long', day: 'numeric'}) : '';
  const subLabel   = isTrial ? `Free trial — ${trialDays} day${trialDays===1?'':'s'} left`
    : noPlan ? ({past_due:'Payment failed — plan paused', expired:'Trial ended — no plan',
        canceled:'Canceled — no plan', inactive:'Canceled — no plan',
        none: me.free && me.free.ended_at ? 'Free plan ended — no plan' : 'No plan yet'}[sub] || 'No plan')
    : ({active:'Active', past_due:'Payment failed — on Free', expired:'Trial ended — on Free',
        canceled:'Canceled — on Free', inactive:'Canceled — on Free',
        none: freeEnds ? 'Free plan — ends ' + freeEnds : 'Free plan — active'}[sub] || sub);
  const subColor   = (sub==='active'||sub==='trialing') ? 'var(--live)'
    : sub==='past_due' ? 'var(--pending)'
    // Free and lapsed are working states, not warnings. Only a genuine billing
    // problem gets the alarm colour.
    : 'var(--fg-2)';
  const isSubscribed = sub==='active'||sub==='trialing';

  // Either-or sign-in (2026-09-16): an account holds a Twitch identity, a
  // Kick identity, or both. /me says which; the rows below offer the other.
  const plats      = me.platforms || {twitch: !!me.twitch_login, kick: !!me.kick_slug};
  const hasTwitch  = !!plats.twitch;
  const hasKick    = !!plats.kick;
  const signedInWith = hasTwitch && hasKick ? 'Twitch and Kick' : hasKick ? 'Kick' : 'Twitch';

  const deleteAccount = async () => {
    setDeleting(true); setDelErr('');
    try {
      const r = await fetch('/account', {method:'DELETE'});
      if (r.ok) { await edCacheClear(); window.location.href='/login'; return; }
      const d = await r.json().catch(()=>({}));
      setDelErr(d.detail||'Delete failed — try again');
    } catch { setDelErr('Network error — try again'); }
    setDeleting(false);
  };

  return (
    <div className={embedded ? undefined : 'rd-scroll'}>
      <div className="rd-settings">

        {/* Subscription */}
        <div className="rd-card glass">
          <h3><span className="si"><Icon name="card" size={15}/></span>Subscription</h3>
          <div className="desc">Your plan and billing.</div>
          <div className="rd-field">
            <div><div className="fl">Plan status</div></div>
            {/* No capitalize: the labels are written with the casing they
                should have, and title-casing them turns "Trial ended — on
                Free" into "Trial Ended — On Free". */}
            <span style={{fontWeight:700,color:subColor}}>{subLabel}</span>
          </div>
          {me.plan_label && <div className="rd-field">
            <div><div className="fl">Membership</div>
              {/* The admin cap is a large sentinel, not a real number, so it is
                  named rather than printed — "1000000000 pending clips" reads
                  as a bug, which is how anyone seeing it would report it. */}
              <div className="fd">{me.plan_limits ? `${me.plan_limits.max_streams} monitored stream${me.plan_limits.max_streams===1?'':'s'} · ${me.plan_limits.max_pending >= 1000000000 ? 'unlimited' : me.plan_limits.max_pending} pending clips · ${me.plan_limits.max_library_week >= 1000000000 ? 'unlimited clips kept' : me.plan_limits.max_library_week + ' clips kept a week'} · ${me.plan_limits.vod ? 'VOD scanner included' : me.vod_scans ? me.vod_scans.limit + ' VOD scans a month' : 'VOD scanner not included'}${me.plan_limits.priority ? ' · front of the line when the server is busy' : ''}${me.plan_limits.keep_files ? ` · clip videos kept ${me.plan_limits.keep_days || 30} days` : ''}${me.plan_limits.no_campaign_fee ? ' · no fee on campaigns you run' : ''}` : ''}</div>
            </div>
            <span style={{fontWeight:700,color:'var(--acc)'}}>{me.plan_label}</span>
          </div>}
          {sub==='active' && (me.plan==='starter' || me.plan==='basic') && <div className="rd-field">
            <div><div className="fl">Upgrade to Pro</div><div className="fd">10 streams, 200 pending clips, and the VOD scanner — {(me.was_prices||{}).pro && <><s className="was-price">{me.was_prices.pro}</s>{' '}</>}{(me.prices||{}).pro || '$25/month'}</div></div>
            <a href="/billing/change?plan=pro" className="rd-btn grad" style={{textDecoration:'none',display:'inline-flex',gap:8,alignItems:'center'}}>
              <Icon name="zap" size={14}/>Upgrade
            </a>
          </div>}
          {sub==='active' && me.plan==='pro' && <div className="rd-field">
            <div><div className="fl">Go Studio</div><div className="fd">30 streams, 1,000 pending clips, front of the line when the server is busy, clip videos kept {(me.plan_limits && me.plan_limits.keep_days) || 30} days, no fee on your campaigns and direct support — {(me.was_prices||{}).studio && <><s className="was-price">{me.was_prices.studio}</s>{' '}</>}{(me.prices||{}).studio || '$250'}</div></div>
            <a href="/billing/change?plan=studio" className="rd-btn grad" style={{textDecoration:'none',display:'inline-flex',gap:8,alignItems:'center'}}>
              <Icon name="zap" size={14}/>Upgrade
            </a>
          </div>}
          {me.plan_limits && me.plan_limits.direct_support && <div className="rd-field">
            <div><div className="fl">Direct support</div><div className="fd">Email business@highlightz.app with Studio in the subject and it comes straight to the founder.</div></div>
            <a href="mailto:business@highlightz.app?subject=Studio%20support" className="rd-btn sm" style={{textDecoration:'none'}}>Email us</a>
          </div>}
          {/* Two kinds of trial, opposite advice. A card-up-front trial is
              already a subscription and converts on its own — telling that
              user to subscribe would send them into a second checkout. An
              admin comp has no card and really does just stop. me.trial_converts
              is true only for the first. */}
          {isTrial && me.trial_converts && <div className="rd-field">
            <div><div className="fl">Billing</div><div className="fd">Your card is charged when the {trialDays===1?'last day':`${trialDays} days`} run out — cancel before then and you pay nothing.</div></div>
            <a href="/billing/portal" className="rd-btn sm" style={{textDecoration:'none'}}>Manage billing</a>
          </div>}
          {isTrial && !me.trial_converts && <div className="rd-field">
            <div><div className="fl">Keep your access</div><div className="fd">Subscribe before the trial ends and nothing stops — your clips and streams carry straight over</div></div>
            <a href="/billing/checkout" className="rd-btn grad" style={{textDecoration:'none',display:'inline-flex',gap:8,alignItems:'center'}}>
              <Icon name="zap" size={14}/>Subscribe
            </a>
          </div>}
          {sub==='active' && <div className="rd-field">
            <div><div className="fl">Billing</div><div className="fd">Manage or cancel via Stripe portal</div></div>
            <a href="/billing/portal" className="rd-btn sm" style={{textDecoration:'none'}}>Manage billing</a>
          </div>}
          {/* A failing card (2026-11-16). They still hold a subscription, so
              the answer is the portal, never a second checkout: the plan and
              the channels held meanwhile come back when the charge goes through. */}
          {sub==='past_due' && <div className="rd-field">
            <div><div className="fl">Payment failed</div><div className="fd">{noPlan ? 'Your last payment did not go through, so your plan is paused for now.' : 'Your last payment did not go through, so you are on the Free plan for now.'} Update your card and your plan and paused channels come straight back.</div></div>
            <a href="/billing/portal" className="rd-btn grad" style={{textDecoration:'none',display:'inline-flex',alignItems:'center',whiteSpace:'nowrap',flexShrink:0}}>Update card</a>
          </div>}
          {!isSubscribed && sub!=='trialing' && sub!=='past_due' && <div className="rd-field">
            <div><div className="fl">{noPlan ? 'Pick a plan' : 'Want more?'}</div>
              <div className="fd">
                {me.free && me.free.entry ? me.free.entry.label + ' is ' + me.free.entry.price + ' for 1 stream and 20 pending clips. ' : ''}
                Pro is {(me.was_prices||{}).pro && <><s className="was-price">{me.was_prices.pro}</s>{' '}</>}{(me.prices||{}).pro || '$25/month'} for 10 streams, 200 pending clips and the VOD scanner.
                Studio is {(me.was_prices||{}).studio && <><s className="was-price">{me.was_prices.studio}</s>{' '}</>}{(me.prices||{}).studio || '$250'} for 30 streams and the front of the line.
                <SaleLine me={me}/>
              </div></div>
            <a href="/billing/paywall" className="rd-btn grad" style={{textDecoration:'none',display:'inline-flex',gap:8,alignItems:'center'}}>
              <Icon name="zap" size={14}/>See plans
            </a>
          </div>}
        </div>

        {/* Profile & Connected Platforms */}
        <div className="rd-card glass">
          <h3><span className="si"><Icon name="user" size={15}/></span>Profile &amp; Platforms</h3>
          <div className="desc">{accountsOn && postable.length ? 'Your account, the streaming platforms you clip from, and the accounts Highlightz posts to for you.' : 'Your account and connected streaming platforms.'}</div>

          {/* Avatar + display name + sign out */}
          <div style={{display:'flex',alignItems:'center',gap:12,padding:'12px 0 16px',borderBottom:'1px solid rgba(255,255,255,.07)'}}>
            {me.avatar_url
              ? <img src={me.avatar_url} alt={me.username} style={{width:48,height:48,borderRadius:'50%',objectFit:'cover',flexShrink:0}}/>
              : <span style={{width:48,height:48,borderRadius:'50%',background:'var(--grad)',display:'grid',placeItems:'center',fontWeight:700,color:'#14021c',fontSize:17,flexShrink:0}}>{(me.username||'?')[0].toUpperCase()}</span>}
            <div style={{flex:1,minWidth:0}}>
              <div style={{fontWeight:700,fontSize:14,overflow:'hidden',textOverflow:'ellipsis',whiteSpace:'nowrap'}}>{me.username||'—'}</div>
              <div style={{fontSize:12,color:'var(--fg-3)',marginTop:4}}>Signed in with {signedInWith}</div>
            </div>
            <button className="rd-btn sm danger" style={{flexShrink:0}}
              onClick={()=>Promise.all([edCacheClear(), fetch('/logout',{method:'POST'})]).then(()=>{location.href='/login';})}>
              Sign out
            </button>
          </div>

          {/* Twitch row */}
          <div style={{display:'flex',alignItems:'center',gap:12,padding:'12px 0',borderBottom:'1px solid rgba(255,255,255,.07)'}}>
            <span style={{width:32,height:32,borderRadius:8,background:'rgba(145,71,255,.18)',display:'grid',placeItems:'center',flexShrink:0}}>
              <svg width="16" height="16" viewBox="0 0 24 24" fill="#9146ff"><path d="M11.571 4.714h1.715v5.143H11.57zm4.715 0H18v5.143h-1.714zM6 0L1.714 4.286v15.428h5.143V24l4.286-4.286h3.428L22.286 12V0zm14.571 11.143l-3.428 3.428h-3.429l-3 3v-3H6.857V1.714h13.714z"/></svg>
            </span>
            <div style={{flex:1,minWidth:0}}>
              <div style={{fontWeight:600,fontSize:12}}>Twitch</div>
              {hasTwitch
                ? <div style={{fontSize:12,color:'var(--fg-3)',marginTop:4}}>@{me.twitch_login}</div>
                : <div style={{fontSize:12,color:'var(--fg-3)',marginTop:4}}>Not connected</div>}
            </div>
            {hasTwitch
              ? <span style={{fontSize:12,color:'#9146ff',fontWeight:600,flexShrink:0}}>✓ Connected</span>
              : <a href="/auth/twitch?intent=link" className="rd-btn sm" style={{textDecoration:'none',flexShrink:0}}
                  title="Twitch clips are made under your own Twitch login">Connect</a>}
          </div>
          {!hasTwitch && <div style={{fontSize:12,color:'var(--fg-3)',padding:'8px 0 0'}}>
            Connect Twitch to clip Twitch channels: a Twitch clip is made under your own Twitch login.
          </div>}

          {/* Kick row */}
          <div style={{display:'flex',alignItems:'center',gap:12,padding:accountsOn && postable.length ? '12px 0' : '12px 0 4px',borderBottom:accountsOn && postable.length ? '1px solid rgba(255,255,255,.07)' : 'none'}}>
            <span style={{width:32,height:32,borderRadius:8,background:'rgba(83,252,24,.12)',display:'grid',placeItems:'center',flexShrink:0}}>
              <svg width="16" height="16" viewBox="0 0 24 24" fill="#53fc18"><path d="M2 2h4v8l6-8h5l-7 9 7 9h-5l-6-8v8H2z"/></svg>
            </span>
            {/* Kick sign-in (2026-09-16): identity only, no Kick token is
                kept, and monitoring Kick channels never needed an account.
                So "Connect" here is about signing in with Kick next time,
                not about unlocking anything. */}
            <div style={{flex:1,minWidth:0}}>
              <div style={{fontWeight:600,fontSize:12}}>Kick</div>
              {hasKick
                ? <div style={{fontSize:12,color:'var(--fg-3)',marginTop:4}}>@{me.kick_slug || me.kick_username}</div>
                : <div style={{fontSize:12,color:'var(--fg-3)',marginTop:4}}>
                    {me.kick_signin ? 'Not connected. Kick channels work either way.' : 'No account needed. Switch to Kick and add a channel.'}
                  </div>}
            </div>
            {hasKick
              ? <span style={{fontSize:12,color:'#53fc18',fontWeight:600,flexShrink:0}}>✓ Connected</span>
              : me.kick_signin
                ? <a href="/auth/kick?intent=link" className="rd-btn sm" style={{textDecoration:'none',flexShrink:0}}
                    title="Sign in with Kick next time too">Connect</a>
                : <span style={{fontSize:12,color:'#53fc18',fontWeight:600,flexShrink:0}}>Live</span>}
          </div>

          {/* Posting accounts: where Highlightz uploads finished clips. Same row
              as Twitch and Kick — brand tile, name, handle, status — with a
              Disconnect, because unlike a streaming login these hold a token
              that only this user should be able to revoke. */}
          {accountsOn && postable.map((c, i) => {
            const brand = POST_BRAND[c.id] || POST_BRAND.other;
            const bad = c.connected && !!c.last_error;
            return (
              <div key={c.id} style={{display:'flex',alignItems:'center',gap:12,padding:i === postable.length - 1 ? '12px 0 4px' : '12px 0',
                  borderBottom:i === postable.length - 1 ? 'none' : '1px solid rgba(255,255,255,.07)'}}>
                <span style={{width:32,height:32,borderRadius:8,background:brand.bg,display:'grid',placeItems:'center',flexShrink:0}}>
                  <svg width="16" height="16" viewBox="0 0 24 24" fill={brand.fill} stroke={brand.stroke || 'none'} strokeWidth="2"
                    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{brand.path}</svg>
                </span>
                <div style={{flex:1,minWidth:0}}>
                  <div style={{fontWeight:600,fontSize:12}}>{c.label}</div>
                  <div style={{fontSize:12,color:bad ? 'var(--danger)' : 'var(--fg-3)',marginTop:4,overflow:'hidden',textOverflow:'ellipsis'}}>
                    {!c.connected ? 'Not connected'
                      : bad ? 'Needs reconnecting: ' + c.last_error
                      : (c.account_name && c.account_name !== c.label ? c.account_name : 'Connected')}
                  </div>
                </div>
                {c.connected && !bad && <span style={{fontSize:12,color:brand.text,fontWeight:600,flexShrink:0}}>✓ Connected</span>}
                {(bad || !c.connected) &&
                  <a href={'/publish/connect/' + c.id} className={'rd-btn sm' + (bad ? ' grad' : '')}
                    style={{textDecoration:'none',flexShrink:0}}>{bad ? 'Reconnect' : 'Connect'}</a>}
                {c.connected &&
                  <button className="rd-btn sm" style={{flexShrink:0}} disabled={dropping === c.id}
                    onClick={() => dropAccount(c)} aria-label={'Disconnect ' + c.label}>
                    {dropping === c.id ? 'Removing…' : 'Disconnect'}</button>}
              </div>);
          })}
          {accountsOn && acctErr && <div style={{fontSize:12,color:'var(--danger)',paddingTop:8}}>{acctErr}</div>}
        </div>

        {/* Legal links */}
        <div className="rd-card glass">
          <h3><span className="si"><Icon name="database" size={15}/></span>Legal</h3>
          <div className="desc">Terms, privacy, and cookie information.</div>
          {[['Terms of Service','/tos'],['Privacy Policy','/privacy'],['Cookie Policy','/cookies']].map(([lbl,href])=>(
            <div key={href} className="rd-field">
              <div className="fl">{lbl}</div>
              <a href={href} target="_blank" rel="noopener" className="rd-btn sm" style={{textDecoration:'none'}}>View ↗</a>
            </div>
          ))}
        </div>

        {/* The affiliate programme (owner, 2026-12-16): the people already
            using it are the best ones to recommend it. A new tab, so the
            dashboard's live socket survives. */}
        <div className="rd-card glass">
          <h3><span className="si"><Icon name="zap" size={15}/></span>Earn with Highlightz</h3>
          <div className="desc">Share your link and earn {((me&&me.affiliate_terms)||{}).pct||30}% of every subscription you bring in, every month for each account’s first {((me&&me.affiliate_terms)||{}).months||12} months.</div>
          <div className="rd-field">
            <div className="fl">Affiliate program</div>
            <div style={{display:'flex',gap:8,flexWrap:'wrap'}}>
              <a href="/affiliates" target="_blank" rel="noopener" className="rd-btn sm" style={{textDecoration:'none'}}>How it works ↗</a>
              <a href="/portal" target="_blank" rel="noopener" className="rd-btn grad sm" style={{textDecoration:'none'}}>Get your link ↗</a>
            </div>
          </div>
        </div>

        {/* Danger zone */}
        <div className="rd-card glass" style={{border:'1px solid rgba(255,90,120,.22)'}}>
          <h3><span className="si" style={{background:'rgba(255,90,120,.14)',color:'var(--danger)'}}><Icon name="trash" size={15}/></span>Danger zone</h3>
          <div className="desc">Permanently delete your account and all data — clips, streams, and settings. This cannot be undone.</div>
          {isSubscribed && <div style={{fontSize:12,color:'var(--pending)',marginBottom:12,padding:'8px 12px',background:'rgba(255,194,92,.08)',borderRadius:10,border:'1px solid rgba(255,194,92,.2)'}}>
            You have an active subscription. Cancel it via <a href="/billing/portal" style={{color:'var(--pending)'}}>Manage billing</a> before deleting your account so you are not charged again.
          </div>}
          {delErr && <div style={{fontSize:12,color:'var(--danger)',marginBottom:8}}>{delErr}</div>}
          {!confirmDel
            ? <button className="rd-btn danger" onClick={()=>setConfirmDel(true)}>Delete my account</button>
            : <div style={{display:'flex',flexDirection:'column',gap:8}}>
                <div style={{fontSize:12,color:'var(--danger)',fontWeight:600}}>This will delete all your clips, streams, and account data. Continue?</div>
                <div style={{display:'flex',gap:8,flexWrap:'wrap'}}>
                  <button className="rd-btn danger" onClick={deleteAccount} disabled={deleting} style={{flex:'1 1 auto'}}>
                    {deleting ? 'Deleting…' : 'Yes, delete everything'}
                  </button>
                  <button className="rd-btn" onClick={()=>{setConfirmDel(false);setDelErr('');}} style={{flex:'0 0 auto'}}>Cancel</button>
                </div>
              </div>}
        </div>

        <div style={{textAlign:'center',fontSize:12,color:'var(--fg-3)',paddingBottom:24}}>
          &copy; 2026 ANTI Technology LLC — All rights reserved.
        </div>
      </div>
    </div>
  );
}

function FeedbackScreen({ onSeen }) {
  const CATEGORIES = ['General','Bug report','Feature request','Question'];
  // The user's own threads. Fetched on mount and again whenever a reply
  // arrives over the socket, so an open tab updates without a refresh.
  const [threads, setThreads] = useState([]);
  const [replyTo, setReplyTo]   = useState('');   // thread id being answered
  const [replyMsg, setReplyMsg] = useState('');
  const [replyErr, setReplyErr] = useState('');
  const sendReply = async (id) => {
    const msg = replyMsg.trim();
    if(!msg){ setReplyErr('Write something first.'); return; }
    setReplyErr('');
    try {
      const r = await fetch('/feedback/' + encodeURIComponent(id) + '/reply', {
        method:'POST', headers:{'Content-Type':'application/json'},
        body: JSON.stringify({ message: msg }),
      });
      if(!r.ok){ const d = await r.json().catch(()=>({})); setReplyErr(d.detail||'Failed to send.'); return; }
      setReplyMsg(''); setReplyTo(''); loadThreads();
    } catch { setReplyErr('Network error — try again.'); }
  };
  const loadThreads = useCallback(()=>{
    fetch('/feedback/mine').then(r=>r.ok?r.json():null)
      .then(d=>{ if(Array.isArray(d)) setThreads(d); }).catch(()=>{});
  }, []);
  useEffect(()=>{
    loadThreads();
    // Opening the tab IS reading them — clear the badge, then tell the shell so
    // the nav count drops without waiting for the next poll.
    fetch('/feedback/mark-read', {method:'POST'})
      .then(()=>{ if(onSeen) onSeen(); }).catch(()=>{});
    const onReply = ()=>{ loadThreads(); };
    window.addEventListener('hz_fb_reply', onReply);
    // Rule 3 of the realtime contract, which this screen was the only one
    // missing. hz_fb_reply covers a reply that arrives while the socket is UP;
    // it cannot cover one posted while it was DOWN, because no event is
    // delivered for the gap. So across a deploy the nav badge lit — loadFbUnread
    // is in refetchAll — while the thread the user was reading stayed exactly
    // as it was. Being told you have a reply by a badge, on the screen that is
    // supposed to be showing it to you, is worse than not being told.
    window.addEventListener('hz_refetch', loadThreads);
    return ()=>{
      window.removeEventListener('hz_fb_reply', onReply);
      window.removeEventListener('hz_refetch', loadThreads);
    };
  }, [loadThreads, onSeen]);
  const [category, setCategory] = useState('General');
  const [message, setMessage]   = useState('');
  const [sending, setSending]   = useState(false);
  const [sent, setSent]         = useState(false);
  const [err, setErr]           = useState('');

  const submit = async () => {
    const msg = message.trim();
    if (!msg) { setErr('Please enter a message.'); return; }
    setSending(true); setErr('');
    try {
      const r = await fetch('/feedback', {
        method: 'POST',
        headers: {'Content-Type':'application/json'},
        body: JSON.stringify({ message: msg, category }),
      });
      if (!r.ok) { const d = await r.json().catch(()=>({})); setErr(d.detail||'Failed to send — try again.'); }
      else { setSent(true); setMessage(''); }
    } catch { setErr('Network error — try again.'); }
    setSending(false);
  };

  return (
    <div className="rd-scroll">
      <div className="rd-settings">
        <div className="rd-card glass">
          <h3><span className="si"><Icon name="chat" size={15}/></span>Send feedback</h3>
          <div className="desc">Questions, suggestions, bug reports — we read everything.</div>
          {sent ? (
            <div style={{padding:'24px 0',textAlign:'center'}}>
              <div style={{fontSize:30,marginBottom:12}}>✓</div>
              <div style={{fontWeight:700,marginBottom:8}}>Thanks for your feedback!</div>
              <div style={{fontSize:12,color:'var(--fg-3)',marginBottom:16}}>We'll review it shortly.</div>
              <button className="rd-btn" onClick={()=>{setSent(false);loadThreads();}}>Send another</button>
            </div>
          ) : (
            <>
              <div style={{marginBottom:12}}>
                <div style={{fontSize:12,fontWeight:600,color:'var(--fg-3)',textTransform:'uppercase',letterSpacing:'.04em',marginBottom:8}}>Category</div>
                <div style={{display:'flex',gap:8,flexWrap:'wrap'}}>
                  {CATEGORIES.map(c=>(
                    <button key={c} onClick={()=>setCategory(c)} style={{
                      padding:'4px 12px',borderRadius:99,fontSize:12,fontWeight:600,cursor:'pointer',border:'1px solid',transition:'var(--dur-fast)',
                      background: category===c ? 'rgba(184,106,220,.2)' : 'rgba(255,255,255,.05)',
                      borderColor: category===c ? 'rgba(184,106,220,.5)' : 'rgba(255,255,255,.09)',
                      color: category===c ? 'var(--acc)' : 'var(--fg-3)',
                    }}>{c}</button>
                  ))}
                </div>
              </div>
              <div style={{marginBottom:12}}>
                <div style={{fontSize:12,fontWeight:600,color:'var(--fg-3)',textTransform:'uppercase',letterSpacing:'.04em',marginBottom:8}}>Message</div>
                <textarea
                  value={message}
                  onChange={e=>setMessage(e.target.value)}
                  placeholder="Tell us what's on your mind…"
                  maxLength={2000}
                  rows={6}
                  style={{width:'100%',background:'rgba(255,255,255,.04)',border:'1px solid rgba(255,255,255,.09)',borderRadius:12,color:'var(--fg)',padding:'12px 12px',fontSize:14,resize:'vertical',outline:'none',fontFamily:'inherit',lineHeight:1.6}}
                />
                <div style={{textAlign:'right',fontSize:12,color:'var(--fg-3)',marginTop:4}}>{message.length}/2000</div>
              </div>
              {err && <div style={{color:'var(--danger)',fontSize:12,marginBottom:12,padding:'8px 12px',background:'rgba(255,90,120,.08)',borderRadius:9,border:'1px solid rgba(255,90,120,.2)'}}>{err}</div>}
              <button className="rd-btn grad" onClick={submit} disabled={sending} style={{opacity:sending?.6:1}}>
                <Icon name="chat" size={14}/>{sending ? 'Sending…' : 'Send feedback'}
              </button>
            </>
          )}
        </div>

        {threads.length > 0 &&
          <div className="rd-card glass" style={{marginTop:16}}>
            <h3><span className="si"><Icon name="chat" size={15}/></span>Your messages</h3>
            <div className="desc">Your conversations with us — anything you have sent, anything we have sent you, and every reply either way.</div>
            <div style={{display:'flex',flexDirection:'column',gap:12,marginTop:12}}>
              {threads.map(t=>(
                <div key={t.id} style={{border:'1px solid var(--hair)',borderRadius:10,padding:'12px 12px',
                    background:t.reply_unread?'rgba(184,106,220,.07)':'transparent'}}>
                  <div style={{display:'flex',alignItems:'center',gap:8,marginBottom:4}}>
                    <span style={{fontFamily:'ui-monospace,monospace',fontSize:12,letterSpacing:'.12em',
                      textTransform:'uppercase',color:t.from_admin_start?'var(--acc)':'var(--fg-3)'}}>
                      {t.from_admin_start ? 'From Highlightz' : t.category}</span>
                    <span style={{fontSize:12,color:'var(--fg-3)'}}>{fmtTime(t.created_at)}</span>
                    {t.reply_unread && <span className="navbadge" style={{position:'static'}}>new</span>}
                  </div>
                  {/* A thread WE opened has no opening message from them, so
                      there is nothing to draw here — the first thing in it is
                      our message, which the replies below already render with
                      the right name and colour. Without this guard it drew an
                      empty bubble above every message we send. */}
                  {!t.from_admin_start &&
                    <div style={{fontSize:14,lineHeight:1.55,whiteSpace:'pre-wrap'}}>{t.message}</div>}
                  {(t.replies||[]).map((r,ri)=>(
                    <div key={ri} style={{marginTop:8,paddingLeft:12,
                        borderLeft:'2px solid '+(r.from_admin===false?'var(--hair-2)':'var(--acc)')}}>
                      <div style={{fontSize:12,fontWeight:700,marginBottom:4,
                          color:r.from_admin===false?'var(--fg-3)':'var(--acc)'}}>
                        {r.from_admin===false?'You':'Highlightz'}</div>
                      <div style={{fontSize:14,lineHeight:1.55,whiteSpace:'pre-wrap'}}>{r.message}</div>
                      <div style={{fontSize:12,color:'var(--fg-3)',marginTop:4}}>{fmtTime(r.at)}</div>
                    </div>
                  ))}
                  {replyTo===t.id ? (
                    <div style={{marginTop:12}}>
                      <textarea className="rd-input" rows={3} value={replyMsg} autoFocus
                        onChange={e=>setReplyMsg(e.target.value)}
                        placeholder="Write your reply…"
                        style={{width:'100%',resize:'vertical',fontFamily:'inherit',fontSize:14}}/>
                      {replyErr && <div style={{fontSize:12,color:'var(--bad)',marginTop:4}}>{replyErr}</div>}
                      <div style={{display:'flex',gap:8,marginTop:8}}>
                        <button className="rd-btn grad" onClick={()=>sendReply(t.id)}>Send reply</button>
                        <button className="rd-btn" onClick={()=>{setReplyTo('');setReplyMsg('');setReplyErr('');}}>Cancel</button>
                      </div>
                    </div>
                  ) : (
                    <button className="rd-btn" style={{marginTop:12}}
                      onClick={()=>{setReplyTo(t.id);setReplyMsg('');setReplyErr('');}}>Reply</button>
                  )}
                </div>
              ))}
            </div>
          </div>}
      </div>
    </div>
  );
}

function fmtBytes(n){
  if(!n) return '0 MB';
  const mb = n/1048576;
  return mb >= 1024 ? (mb/1024).toFixed(1)+' GB' : (mb<10?mb.toFixed(1):Math.round(mb))+' MB';
}

function TwitchImport() {
  const [clips, setClips]   = useState([]);
  const [cursor, setCursor] = useState('');
  const [loading, setLoad]  = useState(false);
  const [started, setStart] = useState(false);
  const [err, setErr]       = useState('');
  const [sort, setSort]     = useState('views');
  const [play, setPlay]     = useState(null);
  // This lightbox is the worse of the two cases: .ed-bg blurs the whole
  // viewport and .tw-box blurs the player's own container, so the blur is an
  // ANCESTOR of the video rather than merely behind it.
  usePlayerOpen(!!play);

  const fetchPage = useCallback(async (cur) => {
    setLoad(true); setErr('');
    try {
      const r = await fetch('/twitch/clips' + (cur ? '?cursor=' + encodeURIComponent(cur) : ''));
      if (!r.ok) {
        let d = 'Could not load your clips';
        try { d = (await r.json()).detail || d; } catch {}
        setErr(d); return;
      }
      const data = await r.json();
      // De-dupe by id: Helix pages by view count, and a clip whose count
      // changes mid-paging can legitimately appear on two pages.
      setClips(prev => {
        const seen = new Set(prev.map(c => c.id));
        return [...prev, ...(data.clips || []).filter(c => !seen.has(c.id))];
      });
      setCursor(data.cursor || '');
      // Only on success. Setting this in `finally` made a FAILED first load
      // look like a completed one: the retry button vanished and the user got
      // an error sitting next to "No clips on your channel yet" — two
      // contradictory messages and no way forward. A failed first load must
      // leave the button exactly where it was.
      setStart(true);
    } catch { setErr('Could not reach the server'); }
    finally { setLoad(false); }
  }, []);

  const shown = [...clips].sort((a, b) =>
    sort === 'views' ? (b.view_count || 0) - (a.view_count || 0)
                     : String(b.created_at || '').localeCompare(String(a.created_at || '')));

  return (
    <div className="rd-card glass">
      <h3><span className="si"><Icon name="download" size={15}/></span>Your Twitch clips</h3>
      <div className="desc">
        Every clip on your channel — the ones you made and the ones your viewers made.
        Browse and watch them here; Twitch doesn't let apps download clip files, so
        to edit one, download it from your Twitch Creator Dashboard and drop it in above.
      </div>

      {!started
        ? <button className="rd-btn grad" disabled={loading} onClick={()=>fetchPage('')}>
            {loading ? 'Loading…' : 'Load my Twitch clips'}
          </button>
        : <>
            <div style={{display:'flex',alignItems:'center',gap:8,flexWrap:'wrap',marginBottom:12}}>
              <span style={{fontSize:12,color:'var(--fg-3)'}}>
                {clips.length} clip{clips.length===1?'':'s'} loaded
              </span>
              <div className="rd-filters" style={{marginLeft:'auto'}}>
                {[['views','Most viewed'],['recent','Newest']].map(([k,label])=>(
                  <button key={k} className={'rd-filter'+(sort===k?' active':'')}
                    onClick={()=>setSort(k)}>{label}</button>
                ))}
              </div>
            </div>

            {clips.length===0 && !loading &&
              <div className="rd-grid-empty" style={{padding:'32px 0'}}>
                <div className="ic"><Icon name="film" size={38}/></div>
                <div className="big">No clips on your channel yet</div>
                <div>Clips you or your viewers create on Twitch will show up here.</div>
              </div>}

            {clips.length>0 &&
              <div style={{display:'grid',gridTemplateColumns:'repeat(auto-fill,minmax(240px,1fr))',gap:12}}>
                {shown.map(c=>(
                  <div className="rd-tw" key={c.id}>
                    <button className="tw-thumb" onClick={()=>setPlay(c)} title="Play clip">
                      {c.thumbnail_url
                        ? <img src={c.thumbnail_url} alt="" loading="lazy"/>
                        : <span className="tw-noimg"><Icon name="film" size={26}/></span>}
                      <span className="tw-play"><Icon name="play" size={16}/></span>
                      <span className="tw-dur">{Math.round(c.duration||0)}s</span>
                    </button>
                    <div className="tw-meta">
                      <div className="tw-title" title={c.title}>{c.title || 'Untitled clip'}</div>
                      <div className="tw-sub">
                        {(c.view_count||0).toLocaleString()} view{c.view_count===1?'':'s'}
                        {c.creator_name ? ' · by ' + c.creator_name : ''}
                      </div>
                    </div>
                  </div>
                ))}
              </div>}

            {cursor &&
              <button className="rd-btn" style={{marginTop:12}} disabled={loading}
                onClick={()=>fetchPage(cursor)}>
                {loading ? 'Loading…' : 'Load more'}
              </button>}
          </>}

      {err && <div style={{marginTop:12,fontSize:12,color:'var(--danger)'}}>{err}</div>}

      {/* Playback in a lightbox, not in the card. Twitch's embed draws its own
          title, avatar and controls over the video; at ~300px of grid cell
          they overlap the picture and it reads as broken. The player needs
          real width, so give it the screen. */}
      {play && <div className="ed-bg" onMouseDown={e=>{ if(e.target===e.currentTarget) setPlay(null); }}>
        <div className="tw-box glass">
          <div className="ed-head">
            <span style={{color:'var(--acc)'}}><Icon name="film" size={18}/></span>
            <h3>{play.title || 'Clip'}</h3>
            <button className="rd-btn sm" onClick={()=>setPlay(null)}>Close</button>
          </div>
          <div className="tw-frame">
            <iframe src={play.embed_url + '&parent=' + location.hostname + '&autoplay=true'}
              allow="autoplay; fullscreen; encrypted-media; picture-in-picture" allowFullScreen title={play.title||'Clip'}/>
          </div>
          <div className="ed-note" style={{marginTop:8}}>
            {(play.view_count||0).toLocaleString()} views
            {play.creator_name ? ' · clipped by ' + play.creator_name : ''} ·{' '}
            <a href={play.url} target="_blank" rel="noopener noreferrer"
               style={{color:'var(--acc)',fontWeight:600}}>Open on Twitch</a>
          </div>
        </div>
      </div>}
    </div>
  );
}

/* ── Clip editor ────────────────────────────────────────────────────────────
   Everything runs in the USER'S browser. The clip is already on our disk from
   the upload, but the decode, the compositing and the encode all happen on
   their machine — the droplet has 1 vCPU already saturated by audio meters for
   every monitored channel, and a 30s 1080p re-encode there would starve live
   clip detection to serve a side feature.

   Two encode paths, chosen at runtime:
     WebCodecs      fast (a 30s clip in seconds), real H.264. Chrome/Edge,
                    Safari 16.4+, Firefox 130+.
     MediaRecorder  everywhere else. Real-time (a 30s clip takes 30s) because
                    it records playback rather than encoding frames directly.

   Both draw the same canvas, so the picture is identical either way. Only the
   speed and the container differ.                                          */

const HAS_WEBCODECS = typeof window !== 'undefined'
  && typeof window.VideoEncoder === 'function'
  && typeof window.VideoFrame === 'function';

// Preferred MediaRecorder types, best first. H.264 in an MP4 is what TikTok and
// Instagram accept; WebM is the last resort and needs a server-side convert
// before it can be published anywhere.
//
// EVERY ENTRY THAT NAMES A VIDEO CODEC ALSO NAMES AN AUDIO ONE. A type string
// listing video alone is a request for a video-only container on some builds,
// which silently drops the audio track we hand the recorder.
// The video-only variants ('...codecs=avc1.42E01E' on its own) are gone: the
// bare container below each one matches every browser they did and lets the
// browser choose an audio codec too, which is the whole point.
// Profile order matters for the picture: High (avc1.64) and Main (avc1.4D)
// get CABAC and B-frames, so the same bitrate buys visibly more detail than
// Baseline (avc1.42), which is listed last as the compatibility floor.
const REC_TYPES = [
  'video/mp4;codecs=avc1.640028,mp4a.40.2',
  'video/mp4;codecs=avc1.4D401F,mp4a.40.2',
  'video/mp4;codecs=avc1.42E01E,mp4a.40.2',
  'video/mp4',
  'video/webm;codecs=h264,opus',
  'video/webm;codecs=vp9,opus',
  'video/webm',
];

function pickRecorderType() {
  if (typeof MediaRecorder === 'undefined') return '';
  return REC_TYPES.find(t => { try { return MediaRecorder.isTypeSupported(t); } catch { return false; } }) || '';
}

/* ── Export, frame-accurate (WebCodecs) ──────────────────────────────────────
   WHY A SECOND EXPORT PATH. MediaRecorder records the canvas in REAL TIME:
   it keeps whatever frames the encoder finishes before the next one arrives
   and drops the rest, and it spends bitrate on its own schedule. Measured in
   software-rendered Chromium on the real paint path (blur fill + caption):
   captureStream(30) landed 10.8 fps in the file and captureStream(60) landed
   11.6, at 1.5 Mbps against 16 asked for. A laptop GPU does better, but the
   mechanism is the same — smoothness depends on the machine, and 60 fps is
   never guaranteed. That is "the export is not smooth".

   This path encodes EVERY frame the source presents, at its own media time,
   with the encoder allowed to fall behind: requestVideoFrameCallback hands
   over each decoded frame, the canvas is painted for exactly that time, the
   frame is queued to a VideoEncoder, and if the queue backs up playback is
   PAUSED until it drains rather than frames being lost. If the video element
   itself starts skipping (presentedFrames jumps), playback rate is halved so
   it stops. Audio is decoded offline from the source file and encoded
   separately, so it cannot drift or stall. The result is deterministic:
   source fps in, source fps out, the bitrate that was asked for, and no
   "playback stalled" failure mode. It runs at roughly real time on a slow
   machine and faster than real time on a fast one.

   The container is written by a vendored muxer (/static/vendor): the raw
   encoder output is an elementary stream nobody can open, which is the reason
   this was not wired in before. MP4 (H.264 + AAC) where the browser has those
   encoders, else WebM (VP9 + Opus); the MediaRecorder path stays as the
   fallback for browsers with neither WebCodecs nor a muxer-compatible codec.

   Same paintFrame, same opts. There is still exactly one draw path. */

function _haveMuxers() {
  return typeof Mp4Muxer !== 'undefined' || typeof WebMMuxer !== 'undefined';
}

// Which encoders THIS browser has for THIS output. null means "use the
// recorder". Probed with the real dimensions: H.264 level 4.0 is only rated to
// 1080p30, so 1080x1920 at 60 asks for 4.2 first and lets the browser say no.
async function frameAccurateSupport(w, h, fps) {
  if (typeof VideoEncoder === 'undefined' || typeof AudioEncoder === 'undefined') return null;
  if (!('requestVideoFrameCallback' in HTMLVideoElement.prototype)) return null;
  if (!_haveMuxers()) return null;
  const tryV = async (codec) => {
    try { return (await VideoEncoder.isConfigSupported({ codec, width: w, height: h, bitrate: 16e6, framerate: fps })).supported; }
    catch (e) { return false; }
  };
  const tryA = async (codec) => {
    try { return (await AudioEncoder.isConfigSupported({ codec, sampleRate: 48000, numberOfChannels: 2, bitrate: 160e3 })).supported; }
    catch (e) { return false; }
  };
  if (typeof Mp4Muxer !== 'undefined' && await tryA('mp4a.40.2')) {
    for (const c of ['avc1.64002A', 'avc1.640028', 'avc1.4D402A', 'avc1.4D401F', 'avc1.42E01F']) {
      if (await tryV(c)) return { ext: 'mp4', mime: 'video/mp4', vcodec: c, acodec: 'mp4a.40.2', mux: 'mp4', label: 'MP4 (H.264)' };
    }
  }
  if (typeof WebMMuxer !== 'undefined' && await tryA('opus') && await tryV('vp09.00.10.08')) {
    return { ext: 'webm', mime: 'video/webm', vcodec: 'vp09.00.10.08', acodec: 'opus', mux: 'webm', label: 'WebM (VP9)' };
  }
  return null;
}

function _makeMuxer(sup, w, h, fps, audio) {
  const a = audio ? { sampleRate: audio.sampleRate, numberOfChannels: audio.channels } : null;
  if (sup.mux === 'mp4') {
    return new Mp4Muxer.Muxer({
      target: new Mp4Muxer.ArrayBufferTarget(),
      video: { codec: 'avc', width: w, height: h, frameRate: fps },
      audio: a ? { codec: 'aac', ...a } : undefined,
      // The index at the front, so the file plays before it has fully
      // downloaded — the same reason the ffmpeg cut uses +faststart.
      fastStart: 'in-memory',
      firstTimestampBehavior: 'offset',
    });
  }
  return new WebMMuxer.Muxer({
    target: new WebMMuxer.ArrayBufferTarget(),
    video: { codec: 'V_VP9', width: w, height: h, frameRate: fps },
    audio: a ? { codec: 'A_OPUS', ...a } : undefined,
    firstTimestampBehavior: 'offset',
  });
}

// THE AAC SETUP BYTES, as an MP4 needs them (luclips, 2026-10-22: "After
// downloading them, the video files have no sound").
//
// mp4-muxer writes the encoder's `description` verbatim as the track's
// AudioSpecificConfig: two bytes that say "AAC-LC, 48 kHz, stereo" (11 90).
// Chrome's AudioEncoder hands over exactly that. WebKit's (Safari, and every
// browser on an iPhone, Chrome included) hands over the whole MPEG-4
// ES_Descriptor those two bytes sit inside: WebKit bug 302253, fixed upstream
// on 2026-10-22 and in no shipping iOS yet. Written as-is, the first byte is
// the descriptor tag 03, which reads as audio object type 0. ffmpeg will not
// open it ("Audio object type 0 is not implemented"; the track reads 22050 Hz,
// 0 channels), and neither will a phone, an editor or an upload pipeline. So
// every export made on an iPhone carried a sound track nothing could play,
// while the preview, which plays the source file, still had its sound.
//
// A description that IS an AudioSpecificConfig passes untouched, so Chrome is
// unchanged byte for byte. One wrapped in descriptors is unwrapped the way
// WebKit's own fix does it. Anything else is dropped, and the muxer keeps the
// config it built itself from what the encoder was asked for (AAC-LC, 48 kHz,
// the channel count).
function aacAudioSpecificConfig(desc) {
  let b;
  try { b = ArrayBuffer.isView(desc) ? new Uint8Array(desc.buffer, desc.byteOffset, desc.byteLength) : new Uint8Array(desc); }
  catch (e) { return null; }
  // The object type is the top 5 bits (0 is invalid, and a descriptor tag
  // lands there), then a 4-bit rate index: 0-12 name a rate, 15 says the rate
  // follows in 24 bits.
  const isAsc = x => {
    if (x.length < 2 || !(x[0] >> 3)) return false;
    const rate = ((x[0] & 7) << 1) | (x[1] >> 7);
    return rate <= 12 || (rate === 15 && x.length >= 5);
  };
  if (isAsc(b)) return b;
  let i = 0;
  // ISO 14496-1 8.3.3: a size is 1 to 4 bytes of 7 bits each, high bit = more.
  const size = () => {
    let n = 0;
    for (let k = 0; k < 4 && i < b.length; k++) {
      const v = b[i++];
      n = n * 128 + (v & 127);
      if (v < 128) return n;
    }
    return -1;
  };
  if (b[i] === 3) {                          // ES_Descriptor
    i++;
    if (size() < 0 || i + 3 > b.length) return null;
    const flags = b[i + 2];
    i += 3;                                  // ES_ID, flags
    if (flags & 128) i += 2;                 // dependsOn_ES_ID
    if (flags & 64) i += 1 + (b[i] || 0);    // URL length, URL
    if (flags & 32) i += 2;                  // OCR_ES_Id
  }
  if (b[i] === 4) {                          // DecoderConfigDescriptor
    i++;
    if (size() < 0) return null;
    i += 13;                                 // object and stream type, buffer size, two bitrates
  }
  if (b[i] !== 5) return null;               // DecoderSpecificInfo: the config itself
  i++;
  const n = size();
  if (n < 2 || i + n > b.length) return null;
  const asc = b.slice(i, i + n);
  return isAsc(asc) ? asc : null;
}

// An encoder chunk's metadata with its description made into what the MP4
// needs (see above). Without a usable one the key goes entirely: absent, it
// leaves the muxer's own config in place, where `undefined` would overwrite
// it with nothing.
function aacExportMeta(meta) {
  const dc = meta && meta.decoderConfig;
  if (!dc || !dc.description) return meta;
  const { description, ...rest } = dc;
  const asc = aacAudioSpecificConfig(description);
  return { ...meta, decoderConfig: asc ? { ...rest, description: asc } : rest };
}

// An export that loses its sound must not lose it quietly. The journal gets a
// client_error line; before, nothing anywhere said the sound was gone.
function _reportExportAudio(stage, e) {
  try {
    if (window.hzReport) window.hzReport('export_audio', stage + ': ' + (e && e.name ? e.name + ' ' : '') + ((e && e.message) || String(e)),
                                         (e && e.stack) || '', 'editor');
  } catch (x) {}
}

// The clip's own sound for the edit, encoded OFFLINE: fetch the source,
// decode it, render each piece of the edit (the hook, then the cut — see
// editSegments) at its place to 48 kHz through an OfflineAudioContext, and
// feed that to an AudioEncoder in 1024-frame pieces. Nothing here is real
// time, so it cannot drift against the picture or stall behind it. A source
// we cannot fetch (cross-origin) exports silent, as the recorder path did.
// `srcUrl` may be the editor's downloaded copy itself (a Blob): read directly,
// no second download and no fetch of a blob: URL for the page's CSP to refuse.
async function _encodeAudioOffline(sup, srcUrl, segs, sfx) {
  let decoded = null;
  try {
    const ab = await (srcUrl instanceof Blob ? srcUrl.arrayBuffer() : (await fetch(srcUrl)).arrayBuffer());
    const actx = new (window.AudioContext || window.webkitAudioContext)();
    try { decoded = await actx.decodeAudioData(ab); } finally { actx.close().catch(() => {}); }
  } catch (e) { decoded = null; _reportExportAudio('decode', e); }
  if (decoded && !decoded.numberOfChannels) decoded = null;
  const haveSfx = !!(sfx && sfx.length);
  if (!decoded && !haveSfx) return null;
  const sr = 48000, ch = decoded ? Math.min(2, decoded.numberOfChannels) : 2;
  const len = Math.ceil(Math.max(0.05, editLength(segs)) * sr);
  const off = new OfflineAudioContext(ch, len, sr);
  if (decoded) {
    // One source per piece, started at the piece's place in the finished
    // video. With a hook each piece gets a 10 ms ramp at both ends, so the
    // join is a cut, not a click; a single piece plays exactly as before.
    segs.forEach(s => {
      const secs = Math.max(0.05, s.b - s.a);
      const src = off.createBufferSource();
      src.buffer = decoded;
      if (segs.length > 1) {
        const g = off.createGain();
        g.gain.setValueAtTime(0, s.at); g.gain.linearRampToValueAtTime(1, s.at + 0.01);
        g.gain.setValueAtTime(1, s.at + secs - 0.01); g.gain.linearRampToValueAtTime(0, s.at + secs);
        src.connect(g); g.connect(off.destination);
      } else src.connect(off.destination);
      src.start(s.at, Math.max(0, s.a), secs);
    });
  }
  // The sound effects go into the SAME offline render as the clip's own
  // audio, at the same offsets the preview scheduled them at. The context
  // starts at 0 = the finished video's start, so base is 0.
  if (haveSfx) scheduleSfx(off, off.destination, sfx, 0);
  const pcm = await off.startRendering();
  const chunks = [];
  let err = null;
  const enc = new AudioEncoder({ output: (chunk, meta) => chunks.push([chunk, meta]), error: e => { err = e; } });
  enc.configure({ codec: sup.acodec, sampleRate: sr, numberOfChannels: ch, bitrate: 160e3 });
  const N = 1024;
  for (let i = 0; i < len; i += N) {
    const n = Math.min(N, len - i);
    const planar = new Float32Array(n * ch);
    for (let k = 0; k < ch; k++) planar.set(pcm.getChannelData(k).subarray(i, i + n), k * n);
    const ad = new AudioData({ format: 'f32-planar', sampleRate: sr, numberOfFrames: n, numberOfChannels: ch,
                               timestamp: Math.round(i / sr * 1e6), data: planar });
    enc.encode(ad); ad.close();
    if (err) break;
  }
  await enc.flush(); enc.close();
  if (err) throw err;
  return { chunks, sampleRate: sr, channels: ch };
}

// Every frame, at its own time. See the block comment above.
//   v, c    the editor's video and canvas (canvas already at outW x outH)
//   paint   (t, seg) => paints the canvas for media time t inside piece seg
//   segs    the pieces in play order (editSegments): the hook, then the cut
//   onPct   progress 0..99
//   cancel  a ref; true aborts
async function exportFrameAccurate(sup, { v, c, paint, segs, outW, outH, fps, hd, srcUrl, onPct, cancel, sfx }) {
  const audio = await _encodeAudioOffline(sup, srcUrl, segs, sfx).catch(e => { _reportExportAudio('encode', e); return null; });
  if (cancel.current) return null;
  const muxer = _makeMuxer(sup, outW, outH, fps, audio);
  if (audio) for (const [chunk, meta] of audio.chunks) muxer.addAudioChunk(chunk, sup.mux === 'mp4' ? aacExportMeta(meta) : meta);

  let encErr = null;
  const enc = new VideoEncoder({
    output: (chunk, meta) => { try { muxer.addVideoChunk(chunk, meta); } catch (e) { encErr = e; } },
    error: e => { encErr = e; },
  });
  const cfg = { codec: sup.vcodec, width: outW, height: outH, bitrate: hd ? 16e6 : 10e6,
                framerate: fps, latencyMode: 'quality' };
  if (sup.mux === 'mp4') cfg.avc = { format: 'avc' };
  enc.configure(cfg);

  const total = Math.max(0.1, editLength(segs));
  const frameDur = Math.round(1e6 / fps);
  let n = 0, lastTs = -1;
  v.playbackRate = 1;

  // THE PIECES IN PLAY ORDER. Each is played through and encoded on its own,
  // its frames stamped at the piece's place in the finished video (`base`),
  // so the file is one continuous timeline while the element jumps between
  // the hook and the cut. Without a hook there is one piece, the cut, at 0.
  for (const seg of segs) {
    if (cancel.current || encErr) break;
    const inPt = seg.a, outPt = seg.b, base = Math.round(seg.at * 1e6);
    let lastPresented = null, lastFrameAt = Date.now(), first = true;
    // Park at the piece's start. Assigning the current time fires no 'seeked'.
    v.pause();
    if (Math.abs(v.currentTime - inPt) > 0.01) {
      v.currentTime = inPt;
      await new Promise(res => { const h = () => { v.removeEventListener('seeked', h); res(); };
                                 v.addEventListener('seeked', h); setTimeout(h, 3000); });
    }

    let onEnded = null;
    await new Promise((res, rej) => {
      let finished = false;
      const done = (e) => { if (finished) return; finished = true; e ? rej(e) : res(); };
      const onFrame = (_now, md) => {
        if (finished) return;
        if (cancel.current) return done();
        if (encErr) return done(encErr);
        lastFrameAt = Date.now();
        const mt = md.mediaTime;
        if (mt >= outPt - 1e-4) return done();
        // The ELEMENT skipped a frame (it decodes on its own clock and a busy
        // tab can fall behind). Slow it down AND go back for what it skipped:
        // seek to the last frame that was encoded, so the skipped ones are
        // presented again on the slower pass. The `ts > lastTs` guard below
        // makes the re-presented frames harmless, and the timestamps stay
        // media time, so the file is identical to a pass that never skipped.
        // Measured without the seek-back: 5 frames lost in the first 100 ms
        // while the rate ramped 1 -> 0.5 -> 0.25, then none. This closes that.
        if (lastPresented !== null && md.presentedFrames - lastPresented > 1) {
          if (v.playbackRate > 0.25) v.playbackRate = v.playbackRate / 2;
          if (lastTs >= base) {
            lastPresented = null;              // the seek re-presents; not a skip
            v.currentTime = inPt + (lastTs - base) / 1e6;
            v.requestVideoFrameCallback(onFrame);
            return;
          }
        }
        lastPresented = md.presentedFrames;
        if (mt >= inPt - 1e-4) {
          const ts = base + Math.round((mt - inPt) * 1e6);
          if (ts > lastTs) {                 // a re-presented frame after a pause
            paint(mt, seg);
            const frame = new VideoFrame(c, { timestamp: ts, duration: frameDur });
            // A keyframe opens every piece, so the join is a clean cut.
            try { enc.encode(frame, { keyFrame: first || n % (fps * 2) === 0 }); } finally { frame.close(); }
            n++; lastTs = ts; first = false;
          }
        }
        onPct(Math.min(99, ((seg.at + mt - inPt) / total) * 100));
        // Backpressure: the encoder is behind. Hold the picture until it has
        // caught up — that is the whole difference from the recorder path,
        // which would have thrown these frames away.
        if (enc.encodeQueueSize > 6 && !v.paused) {
          v.pause();
          (async () => {
            while (enc.encodeQueueSize > 2 && !finished && !cancel.current) await new Promise(r => setTimeout(r, 15));
            if (!finished && !cancel.current) v.play().catch(e => done(e));
          })();
        }
        v.requestVideoFrameCallback(onFrame);
      };
      onEnded = () => done();
      v.addEventListener('ended', onEnded, { once: true });
      v.requestVideoFrameCallback(onFrame);
      // A stall guard on real time, like the recorder's: no frame for 10s is
      // stuck, not slow.
      const guard = setInterval(() => {
        if (finished) return clearInterval(guard);
        if (Date.now() - lastFrameAt > 10000) { clearInterval(guard); done(new Error('Playback stalled during the export. Try again, or trim a shorter section.')); }
      }, 1000);
      v.play().catch(e => done(e));
    });
    if (onEnded) v.removeEventListener('ended', onEnded);
    v.pause();
  }
  v.playbackRate = 1;
  if (cancel.current) { try { enc.close(); } catch (e) {} return null; }
  await enc.flush();
  enc.close();
  if (encErr) throw encErr;
  if (!n) throw new Error('Export produced no frames.');
  muxer.finalize();
  return { blob: new Blob([muxer.target.buffer], { type: sup.mime }), ext: sup.ext, frames: n };
}

/* ── Export audio ────────────────────────────────────────────────────────────
   WHY THIS EXISTS. The export records canvas.captureStream(), and a canvas has
   no sound — so the recorded stream carried a video track and nothing else,
   and every exported clip came out silent. Reproduced in Chromium: the shipped
   path wrote a file with no audio stream at all.

   The fix is to hand the recorder the video element's audio as a second track.
   WebAudio rather than v.captureStream() because it also solves the problem
   that made the old code mute the element: createMediaElementSource REROUTES
   the element's sound into the graph, so what the user hears is whatever we
   connect to ctx.destination. Turning the monitor gain down makes the export
   silent in the room while the recorded track stays hot. Setting v.muted for
   that — which is what the code used to do — mutes the captured track too, so
   it would defeat the fix.

   ONE GRAPH PER ELEMENT, FOREVER: createMediaElementSource throws if it is
   called twice for the same element, and the routing it installs is permanent.
   Hence the WeakMap. */
const AUDIO_GRAPHS = typeof WeakMap === 'function' ? new WeakMap() : null;

// A media element whose audio WebAudio is allowed to read. A cross-origin
// source without CORS is not: createMediaElementSource does not throw on one,
// it silently yields silence — and because the routing is permanent, that
// would take the PREVIEW's sound with it. Same-origin and blob: only, so the
// worst case is the silent-export behaviour we already had.
function canReadAudio(url) {
  if (!url) return false;
  if (url.indexOf('blob:') === 0 || url.indexOf('data:') === 0) return true;
  try { return new URL(url, location.href).origin === location.origin; }
  catch (e) { return false; }
}

function audioGraph(v, url) {
  if (!AUDIO_GRAPHS || !v || !canReadAudio(url)) return null;
  var g = AUDIO_GRAPHS.get(v);
  if (g !== undefined) return g;            // null is cached too: do not retry
  var AC = window.AudioContext || window.webkitAudioContext;
  if (!AC) { AUDIO_GRAPHS.set(v, null); return null; }
  try {
    var ctx = new AC();
    var src = ctx.createMediaElementSource(v);
    var monitor = ctx.createGain();                  // what the room hears
    var dest = ctx.createMediaStreamDestination();   // what gets recorded
    src.connect(monitor); monitor.connect(ctx.destination);
    src.connect(dest);
    // Sound effects feed the same two outputs, so a preview hears them and a
    // recorder export records them. Through `monitor` for the room, which an
    // export turns down, and straight to `dest` for the recording.
    var sfx = ctx.createGain();
    sfx.connect(monitor); sfx.connect(dest);
    g = { ctx: ctx, monitor: monitor, dest: dest, sfx: sfx };
  } catch (e) {
    g = null;                     // no audio track, or the browser said no
  }
  AUDIO_GRAPHS.set(v, g);
  return g;
}

const RATIOS = [
  ['9:16', 9 / 16, 'Vertical'],
  ['1:1',  1,      'Square'],
  ['16:9', 16 / 9, 'Original'],
];

function edTime(s) {
  // Counted in whole tenths, with a hair of slack: 22.4 % 1 is
  // 0.3999999999999986 in floating point, and flooring that printed 22.3.
  const d = Math.floor(Math.max(0, s || 0) * 10 + 1e-6);
  return `${Math.floor(d / 600)}:${String(Math.floor(d / 10) % 60).padStart(2, '0')}.${d % 10}`;
}

/* Draw one frame of the edit. Single source of truth for how the output looks —
   the preview and BOTH encoders call this, so what the user sees while
   scrubbing is exactly what gets exported. */
/* How long a cue stays up after its own end, when nothing has replaced it yet.
   Speech has small gaps between words and cues break on them, so without this
   the caption strobes off and back on several times a second. It is BOUNDED on
   purpose: if a transcript ends early, the screen goes clean instead of
   freezing on the last line forever and looking broken. */
const CAP_HOLD_S = 0.8;

/* ── Transitions ─────────────────────────────────────────────────────────────
   Small, and pure functions of media time, which is the only way they can be
   right: paintFrame draws one frame for one `t`, so a transition is just what
   the frame looks like at that distance from the cut's start or end. The
   preview and both exporters get the identical picture for free. */
const TRANS_DUR = 0.45;
const ease = x => 1 - Math.pow(1 - Math.min(1, Math.max(0, x)), 3);   // ease-out cubic

function activeCaption(segs, t) {
  if (!segs || !segs.length) return null;
  // Linear scan: a clip is seconds long and has a handful of segments, so this
  // is cheaper than the bookkeeping a binary search would need per frame.
  let held = null;
  for (const s of segs) {
    if (t >= s.start && t <= s.end) return s;
    // Segments are in order, so the last one that qualifies here is the most
    // recent cue — that is the one worth holding through a short gap.
    if (s.end < t && t - s.end <= CAP_HOLD_S) held = s;
  }
  return held;
}

/* Canvas filter support, probed once. The blur backdrop does not depend on it
   any more (see blurBackdrop) — where it exists it only smooths the last of
   the upscale, where it does not the picture is still blurred. */
let _CTX_FILTER = null;
function ctxCanFilter(ctx) {
  if (_CTX_FILTER === null) {
    try { ctx.filter = 'blur(2px)'; _CTX_FILTER = ctx.filter !== 'none'; ctx.filter = 'none'; }
    catch { _CTX_FILTER = false; }
  }
  return _CTX_FILTER;
}

/* ── Blur backdrop ───────────────────────────────────────────────────────────
   Two offscreen downscales (1/4, then 1/16 of the output) and one scaled-up
   draw: the upscale's bilinear filtering IS the blur. It costs a fraction of
   ctx.filter over a full 720x1280 frame every tick, which is what the first
   version did during playback AND export, and it works on every canvas —
   filter or not. Where ctx.filter exists a small radius on the tiny canvas
   takes the blockiness out of the upscale. The two canvases are reused
   across frames and resized only when the output shape changes. */
const _BG = [null, null];
function bgCanvas(i, w, h) {
  let c = _BG[i];
  if (!c) { c = document.createElement('canvas'); _BG[i] = c; }
  if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
  return c;
}
function blurBackdrop(ctx, video, w, h, vw, vh, over) {
  const a = bgCanvas(0, Math.max(4, Math.round(w / 4)), Math.max(4, Math.round(h / 4)));
  const b = bgCanvas(1, Math.max(2, Math.round(w / 16)), Math.max(2, Math.round(h / 16)));
  const ac = a.getContext('2d'), bc = b.getContext('2d');
  // Cover the small canvas with an overscanned copy so the softened edges
  // never fade to black inside the frame.
  const s = Math.max(a.width / vw, a.height / vh) * over;
  ac.drawImage(video, (a.width - vw * s) / 2, (a.height - vh * s) / 2, vw * s, vh * s);
  // The one filter pass happens on the 1/16 canvas — a few thousand pixels,
  // not a million. Putting it on the final upscaled draw instead costs a
  // full-frame blur every tick, which is exactly the bill this avoids.
  bc.save();
  if (ctxCanFilter(ctx)) bc.filter = 'blur(1.5px)';
  bc.drawImage(a, 0, 0, b.width, b.height);
  bc.restore();
  ctx.save();
  ctx.imageSmoothingEnabled = true;
  try { ctx.imageSmoothingQuality = 'high'; } catch (e) {}
  const o = 1.08;   // draw past the edges so the softened border stays outside the frame
  ctx.drawImage(b, -w * (o - 1) / 2, -h * (o - 1) / 2, w * o, h * o);
  ctx.restore();
}

/* ── Captions ────────────────────────────────────────────────────────────────
   Short-form style: a heavy sans, white, either a thick dark outline with a
   soft shadow or a dark plate per line, wrapped to the frame, and the word
   being spoken lit in the brand orange when the cue carries word timings.
   Inter is the dashboard's own self-hosted face, so it is the one guaranteed
   to be loaded when a frame is drawn — the first version asked for Sora,
   which this page never loads, and silently drew the fallback. */
const CAP_FONT = 'Inter, system-ui, -apple-system, sans-serif';
const CAP_ACCENT = '#F7A745';
// CAPTION LOOKS (owner, 2026-12-18: "super smooth and simple"): the caption
// knobs as four one-tap looks, the way Submagic and Opus Clip offer themes.
// Position and size stay adjustable under More options.
const CAP_LOOKS = [
  { id: 'bold',  name: 'Bold',  set: { capHi: false, capUpper: true,  capWord: true,  capSize: 0.06 } },
  { id: 'boxed', name: 'Boxed', set: { capHi: true,  capUpper: true,  capWord: true,  capSize: 0.055 } },
  { id: 'clean', name: 'Clean', set: { capHi: false, capUpper: false, capWord: false, capSize: 0.05 } },
  { id: 'big',   name: 'Big',   set: { capHi: true,  capUpper: true,  capWord: true,  capSize: 0.075 } },
];
// YOUR LAST STYLE: what the last export used, kept in this browser and put
// back when the editor opens, so a clipper working one streamer does not set
// the camera window and the captions again on every clip.
const ED_STYLE_KEY = 'hz_ed_style';
const ED_STYLE_KEYS = ['ratio', 'layout', 'fill', 'zoom', 'offX', 'offY', 'capPos', 'capHi', 'capUpper', 'capWord',
  'capSize', 'textPos', 'textSize', 'transIn', 'transOut', 'textAnim', 'sfxIn', 'sfxOut'];
const ED_FRESH = { ratio: '9:16', layout: 'single', fill: 'crop', zoom: 1, offX: 0, offY: 0, capPos: 'bottom',
  capHi: false, capUpper: false, capWord: true, capSize: 0.055, textPos: 'bottom', textSize: 0.075,
  transIn: 'none', transOut: 'none', textAnim: true, sfxIn: 'none', sfxOut: 'none' };
// Which tab typed a caption fix, so it can skip the echo of its own save.
const ED_TAB_ID = Math.random().toString(36).slice(2, 10);
// A caption line with new text: the browser's copy of transcribe.retime, so
// the preview shows the fix before the server has it. Same rule: unchanged
// text keeps its timings, changed words share the line's span evenly.
function retimeCue(c, text) {
  const t = String(text || '').split(' ').filter(Boolean).join(' ').slice(0, 200);
  if (t === c.text) return c;
  const out = { ...c, text: t };
  if (c.words && c.words.length) {
    const ws = t ? t.split(' ') : [];
    const step = ws.length ? (c.end - c.start) / ws.length : 0;
    out.words = ws.map((w, i) => [c.start + i * step, c.start + (i + 1) * step, w]);
  }
  return out;
}

/* ── Templates ───────────────────────────────────────────────────────────────
   The five layouts streamer clips actually ship in, copied from what is on
   TikTok, Shorts and Reels right now, each one a set of the editor's own
   knobs. One click applies it; every knob stays adjustable afterwards, so a
   template is a starting point rather than a lock. `tab` is where the panel
   lands, on the control the template most wants a human to check. */
const SPLIT_TOP = 0.4;   // facecam panel height as a fraction of the frame
const TEMPLATES = [
  { id: 'camgame', name: 'Cam + Game',
    desc: 'Facecam on top, gameplay under it: the streamer-clip standard. Drag the preview to put the window on the camera.',
    tab: 'frame',
    set: { ratio: '9:16', layout: 'split', fill: 'blur', zoom: 2.4, offX: -0.3, offY: -0.2,
           capPos: 'low', capHi: true, capUpper: true, capWord: true, capSize: 0.045,
           transIn: 'zoom', transOut: 'fade', textAnim: true, sfxIn: 'whoosh', sfxOut: 'none' } },
  { id: 'full', name: 'Full Frame',
    desc: 'A centred vertical crop with clean outlined captions. IRL and just-chatting clips.',
    tab: 'trim',
    set: { ratio: '9:16', layout: 'single', fill: 'crop', zoom: 1, offX: 0, offY: 0,
           capPos: 'bottom', capHi: false, capUpper: false, capWord: true, capSize: 0.055,
           transIn: 'fade', transOut: 'fade', textAnim: true, sfxIn: 'none', sfxOut: 'none' } },
  { id: 'blur', name: 'Blur Bars',
    desc: 'The whole 16:9 frame kept, blurred fill above and below, boxed captions under it. Gameplay where the HUD matters.',
    tab: 'captions',
    // Captions at 'bottom', above where the apps draw their buttons (they sat
    // at 'low', inside that zone, until the app-buttons overlay showed it).
    set: { ratio: '9:16', layout: 'single', fill: 'blur', zoom: 1, offX: 0, offY: 0,
           capPos: 'bottom', capHi: true, capUpper: true, capWord: true, capSize: 0.05,
           transIn: 'fade', transOut: 'fade', textAnim: true, sfxIn: 'whoosh', sfxOut: 'none' } },
  { id: 'punch', name: 'Punch In',
    desc: 'Zoomed on the reaction with big boxed captions. Reaction and rage clips.',
    tab: 'frame',
    set: { ratio: '9:16', layout: 'single', fill: 'crop', zoom: 1.35, offX: 0, offY: 0,
           capPos: 'bottom', capHi: true, capUpper: true, capWord: true, capSize: 0.07,
           transIn: 'zoom', transOut: 'none', textAnim: true, sfxIn: 'hit', sfxOut: 'none' } },
  { id: 'hook', name: 'Hook Title',
    desc: 'A bold line at the top for the first three seconds of attention, captions below. Type the hook in the Title box.',
    tab: 'text',
    set: { ratio: '9:16', layout: 'single', fill: 'crop', zoom: 1, offX: 0, offY: 0,
           capPos: 'bottom', capHi: false, capUpper: false, capWord: true, capSize: 0.055,
           textPos: 'top', textSize: 0.09,
           transIn: 'none', transOut: 'fade', textAnim: true, sfxIn: 'pop', sfxOut: 'none' } },
  // AUTO EDIT (owner, 2026-09-24): the server's auto-edit, not a browser
  // preset. The whole video on the blurred frame, sliding in and out with a
  // whoosh, captions, and optionally opening on a 5-10s hook the user picks.
  // `server` marks it: the side panel becomes the hook choice and Export
  // becomes "Make auto-edit". The knobs below only make the PREVIEW look like
  // the result (blurred frame, no browser effects); the server renders it.
  { id: 'auto', name: 'Auto Edit', server: true,
    desc: 'Our auto-edit, fully automatic: your Auto Edit template (the suggested one unless you changed it), with captions. Set a hook below if you want it to open on one moment.',
    tab: 'frame',
    set: { ratio: '9:16', layout: 'single', fill: 'blur', zoom: 1, offX: 0, offY: 0,
           capPos: 'low', capHi: true, capUpper: true, capWord: true, capSize: 0.05,
           transIn: 'none', transOut: 'none', textAnim: false, sfxIn: 'none', sfxOut: 'none' } },
];

// The Auto Edit style's side panel. It asks for NOTHING (owner, 2026-09-28:
// "I want it to be fully auto after a user accepts a clip"): the hook picker
// that lived here is gone. It says what will happen and where the template is
// chosen.
function AutoEditSide() {
  return (
    <div className="ed-quick">
      <div className="ed-sec-t">Fully automatic</div>
      <div className="ed-note">
        Press <b>Make auto-edit</b> and Highlightz edits the whole clip for you. The look comes
        from <b>Autopilot &rarr; Settings &rarr; Auto Edit settings</b>, on the Editor page.
      </div>
    </div>
  );
}

function capWrap(ctx, words, maxW) {
  const lines = [];
  let cur = [];
  const width = (arr) => ctx.measureText(arr.map(x => x.w).join(' ')).width;
  for (const wd of words) {
    if (cur.length && width(cur.concat([wd])) > maxW) { lines.push(cur); cur = [wd]; }
    else cur.push(wd);
  }
  if (cur.length) lines.push(cur);
  return lines.slice(-3);
}

/* ── Sound effects, synthesized ──────────────────────────────────────────────
   WHY SYNTHESIZED AND NOT SAMPLE FILES. A sample needs an asset with a licence
   we would have to vouch for, a fetch the dashboard's script rules would have
   to allow, and a file that plays identically in a live AudioContext and in
   the OfflineAudioContext the export renders through. A few oscillators and a
   noise burst need none of that: the same function schedules the same nodes
   whether the destination is the speakers or an offline render, so the
   preview and the exported file carry the identical sound. The noise is
   seeded, so two renders of one clip are byte-identical.

   Each effect is (ctx, dest, at, vol): schedule yourself at time `at` on
   `ctx`, feeding `dest`. `at` is already in the context's clock. */
const SFX_KINDS = [['none', 'None'], ['whoosh', 'Whoosh'], ['hit', 'Hit'], ['pop', 'Pop'], ['riser', 'Riser'], ['ding', 'Ding']];
const _NOISE = typeof WeakMap === 'function' ? new WeakMap() : null;
function _noise(ctx) {
  let b = _NOISE && _NOISE.get(ctx);
  if (b) return b;
  const sr = ctx.sampleRate, n = Math.floor(sr * 1.2);
  b = ctx.createBuffer(1, n, sr);
  const d = b.getChannelData(0);
  let s = 12345;                                  // seeded: deterministic renders
  for (let i = 0; i < n; i++) { s = (s * 1664525 + 1013904223) >>> 0; d[i] = (s / 4294967296) * 2 - 1; }
  if (_NOISE) _NOISE.set(ctx, b);
  return b;
}
function _env(ctx, dest, at, attack, decay, peak) {
  const g = ctx.createGain();
  g.gain.setValueAtTime(0.0001, at);
  g.gain.exponentialRampToValueAtTime(Math.max(0.0002, peak), at + attack);
  g.gain.exponentialRampToValueAtTime(0.0001, at + attack + decay);
  g.connect(dest);
  return g;
}
const SFX = {
  whoosh(ctx, dest, at, vol) {
    const src = ctx.createBufferSource(); src.buffer = _noise(ctx);
    const f = ctx.createBiquadFilter(); f.type = 'bandpass'; f.Q.value = 1.2;
    f.frequency.setValueAtTime(300, at); f.frequency.exponentialRampToValueAtTime(3200, at + 0.32);
    // 3.6, not ~1: a bandpass on noise sheds most of its energy. Measured
    // offline at 0.9 the whoosh peaked at 0.10 against the hit's 0.60.
    src.connect(f); f.connect(_env(ctx, dest, at, 0.06, 0.34, 3.6 * vol));
    src.start(at); src.stop(at + 0.45);
  },
  hit(ctx, dest, at, vol) {
    const o = ctx.createOscillator(); o.type = 'sine';
    o.frequency.setValueAtTime(140, at); o.frequency.exponentialRampToValueAtTime(38, at + 0.28);
    o.connect(_env(ctx, dest, at, 0.005, 0.3, 1.0 * vol)); o.start(at); o.stop(at + 0.35);
    const n = ctx.createBufferSource(); n.buffer = _noise(ctx);
    const f = ctx.createBiquadFilter(); f.type = 'lowpass'; f.frequency.value = 1800;
    n.connect(f); f.connect(_env(ctx, dest, at, 0.003, 0.05, 0.5 * vol)); n.start(at); n.stop(at + 0.08);
  },
  pop(ctx, dest, at, vol) {
    const o = ctx.createOscillator(); o.type = 'sine';
    o.frequency.setValueAtTime(760, at); o.frequency.exponentialRampToValueAtTime(320, at + 0.07);
    o.connect(_env(ctx, dest, at, 0.004, 0.09, 0.8 * vol)); o.start(at); o.stop(at + 0.12);
  },
  riser(ctx, dest, at, vol) {
    // Builds for 0.8s and lands AT `at`; clamped so it never starts in the past.
    const st = Math.max(ctx.currentTime || 0, at - 0.8);
    const src = ctx.createBufferSource(); src.buffer = _noise(ctx);
    const f = ctx.createBiquadFilter(); f.type = 'bandpass'; f.Q.value = 2;
    f.frequency.setValueAtTime(250, st); f.frequency.exponentialRampToValueAtTime(4200, at);
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.0001, st); g.gain.exponentialRampToValueAtTime(1.6 * vol, at);   // same bandpass loss as the whoosh
    g.gain.exponentialRampToValueAtTime(0.0001, at + 0.06); g.connect(dest);
    src.connect(f); f.connect(g); src.start(st); src.stop(at + 0.1);
  },
  ding(ctx, dest, at, vol) {
    [[1320, 0.6], [2640, 0.25]].forEach(([hz, a]) => {
      const o = ctx.createOscillator(); o.type = 'sine'; o.frequency.value = hz;
      o.connect(_env(ctx, dest, at, 0.004, 0.6, a * vol)); o.start(at); o.stop(at + 0.7);
    });
  },
};
// A plan is [{kind, at, gain}] with `at` in seconds from the cut's start.
// `base` is the context time the cut's start corresponds to.
function scheduleSfx(ctx, dest, plan, base) {
  (plan || []).forEach(p => {
    const f = SFX[p.kind];
    if (!f) return;
    try { f(ctx, dest, Math.max(ctx.currentTime || 0, base + p.at), p.gain == null ? 0.6 : p.gain); } catch (e) {}
  });
}
// The editor's choices as a plan, in seconds of the finished video: one sound
// where it starts, a whoosh across the join when it opens on a hook (the
// server's Auto Edit does the same: "slide + whoosh"), one landing just
// before it ends. `span` is the cut; `hookLen` the hook in front of it.
function sfxPlanFor(span, sfxIn, sfxOut, gain, hookLen = 0) {
  const plan = [];
  if (sfxIn && sfxIn !== 'none') plan.push({ kind: sfxIn, at: 0, gain });
  if (hookLen > 0) plan.push({ kind: 'whoosh', at: Math.max(0, hookLen - 0.15), gain });
  if (sfxOut && sfxOut !== 'none') plan.push({ kind: sfxOut, at: Math.max(0, hookLen + span - 0.35), gain });
  return plan;
}

// The plan's sounds that belong to piece i (`at` inside it; the last piece
// takes everything to the end). The preview and the recorder schedule each
// piece's sounds as that piece starts: the jump between pieces is a seek
// whose length nobody knows in advance. The offline export needs none of
// this — it has the whole plan on one clock.
function sfxWithin(plan, segs, i) {
  const s = segs[i], end = s.at + (s.b - s.a), last = i === segs.length - 1;
  return (plan || []).filter(p => p.at >= s.at - 1e-6 && (last || p.at < end));
}

function drawCaption(ctx, cue, o) {
  const { w, h } = o;
  const fs = Math.round(h * (o.capSize || 0.055));
  const t = o.t || 0;
  // Words with an on/off flag. A cue without timings is one line of words
  // that are never "on"; the layout is the same either way.
  let words;
  if (cue.words && cue.words.length) {
    let idx = -1;
    cue.words.forEach((x, i) => { if (t >= x[0] - 0.05) idx = i; });
    words = cue.words.map((x, i) => ({ w: x[2], on: o.capWord && i === idx, st: x[0] }));
  } else {
    words = String(cue.text || '').split(' ').filter(Boolean).map(x => ({ w: x, on: false }));
  }
  if (!words.length) return;
  if (o.capUpper) words = words.map(x => ({ w: x.w.toUpperCase(), on: x.on }));
  ctx.font = `800 ${fs}px ${CAP_FONT}`;
  ctx.textAlign = 'left';
  ctx.textBaseline = 'middle';
  const lines = capWrap(ctx, words, w * 0.86);
  const capPos = o.capPos || 'bottom';
  // 0.78 keeps captions clear of the platform's own bottom chrome; 'low'
  // (0.88) is for people who want them under the action, and 'top' for when
  // the interesting part of the frame is at the bottom.
  const baseY = h * (capPos === 'top' ? 0.16 : capPos === 'middle' ? 0.5
                   : capPos === 'low' ? 0.88 : 0.78);
  const lh = fs * 1.22;
  const space = ctx.measureText(' ').width;
  lines.forEach((ln, i) => {
    const ly = baseY + (i - (lines.length - 1) / 2) * lh;
    const widths = ln.map(x => ctx.measureText(x.w).width);
    const lineW = widths.reduce((a, b) => a + b, 0) + space * (ln.length - 1);
    let x = (w - lineW) / 2;
    if (o.capHighlight) {
      // A solid plate behind the words. Reads on any background, where a
      // stroke alone can still disappear into busy gameplay.
      const padX = fs * 0.36, padY = fs * 0.2;
      const rx = x - padX, ry = ly - fs * 0.6 - padY, rw = lineW + padX * 2, rh = fs * 1.2 + padY * 2;
      ctx.fillStyle = 'rgba(0,0,0,.74)';
      if (ctx.roundRect) { ctx.beginPath(); ctx.roundRect(rx, ry, rw, rh, fs * 0.24); ctx.fill(); }
      else ctx.fillRect(rx, ry, rw, rh);
    }
    ln.forEach((wd, j) => {
      // Word pop: the word that just lit up lands from 1.14x to 1x over 90 ms.
      // Scaled about its own centre so the line does not shift. Needs the
      // word's start time, which only timed cues carry.
      const pop = (wd.on && o.capPop !== false && wd.st != null) ? Math.max(0, 1 - (t - wd.st) / 0.09) : 0;
      ctx.save();
      if (pop > 0) {
        const cx = x + widths[j] / 2, s = 1 + 0.14 * pop;
        ctx.translate(cx, ly); ctx.scale(s, s); ctx.translate(-cx, -ly);
      }
      if (!o.capHighlight) {
        // Outline plus a soft shadow: the outline holds the letterforms, the
        // shadow lifts them off a bright frame where a stroke alone looks thin.
        ctx.save();
        ctx.shadowColor = 'rgba(0,0,0,.55)';
        ctx.shadowBlur = fs * 0.28;
        ctx.shadowOffsetY = fs * 0.06;
        ctx.lineWidth = Math.max(2, fs * 0.19);
        ctx.strokeStyle = 'rgba(0,0,0,.92)';
        ctx.lineJoin = 'round';
        ctx.strokeText(wd.w, x, ly);
        ctx.restore();
      }
      ctx.fillStyle = wd.on ? CAP_ACCENT : '#fff';
      ctx.fillText(wd.w, x, ly);
      ctx.restore();
      x += widths[j] + space;
    });
  });
}

function paintFrame(ctx, video, o) {
  const { w, h, zoom, offX, offY, text, textSize, textPos, caption } = o;
  const fill = o.fill || 'crop';
  // Every crop scales the source: a 16:9 frame reframed to 9:16 is drawn at
  // 1.78x, and the default resampler for that is bilinear. 'high' costs
  // nothing measurable per frame and is the difference between a soft
  // upscale and a clean one.
  ctx.imageSmoothingEnabled = true;
  try { ctx.imageSmoothingQuality = 'high'; } catch (e) {}
  ctx.fillStyle = '#000';
  ctx.fillRect(0, 0, w, h);

  const vw = video.videoWidth || 16, vh = video.videoHeight || 9;
  const layout = o.layout || 'single';

  // Time from the cut's start and to its end. Both are Infinity when the
  // caller gave no cut, which disables every transition below without a
  // special case anywhere. `o.settled` (the PAUSED preview) forces the same:
  // a paused editor sits at the in-point, and a template whose transIn is a
  // fade is 100% black there, its title still below the frame — so picking
  // Full Frame or Blur Bars showed a black stage until play was pressed
  // (owner, 2026-09-16: "the formats are just making the screen black").
  // Paused = show the picture as it will look once the transition is over;
  // playback and export still run every transition.
  const tin  = (!o.settled && o.inPt  != null && o.t != null) ? (o.t - o.inPt)  : Infinity;
  const tout = (!o.settled && o.outPt != null && o.t != null) ? (o.outPt - o.t) : Infinity;
  // Zoom punch: the whole picture settles from 1.12x to 1x over TRANS_DUR.
  // A transform around the video block, so every layout gets it the same way.
  const punch = (o.transIn === 'zoom' && tin < TRANS_DUR) ? 1 + 0.12 * (1 - ease(tin / TRANS_DUR)) : 1;
  ctx.save();
  if (punch !== 1) { ctx.translate(w / 2, h / 2); ctx.scale(punch, punch); ctx.translate(-w / 2, -h / 2); }

  if (layout === 'split') {
    // Facecam on top, gameplay under it: the streamer-clip standard. The top
    // panel is a window into the source, cut around the camera (zoom is the
    // window's tightness, offX/offY where it sits); the bottom keeps the
    // whole frame at full width. Blurred fill behind both so nothing is
    // ever a hard black bar.
    blurBackdrop(ctx, video, w, h, vw, vh, 1.12);
    ctx.fillStyle = 'rgba(0,0,0,.35)';
    ctx.fillRect(0, 0, w, h);
    const topH = Math.round(h * SPLIT_TOP);
    let rw = vw / Math.max(1, zoom), rh = rw * topH / w;
    if (rh > vh) { rh = vh; rw = rh * w / topH; }
    const sx = Math.max(0, Math.min(vw - rw, (0.5 + offX) * vw - rw / 2));
    const sy = Math.max(0, Math.min(vh - rh, (0.5 + offY) * vh - rh / 2));
    ctx.drawImage(video, sx, sy, rw, rh, 0, 0, w, topH);
    const bh = h - topH, gs = Math.min(w / vw, bh / vh), gw = vw * gs, gh = vh * gs;
    ctx.drawImage(video, (w - gw) / 2, topH + (bh - gh) / 2, gw, gh);
    ctx.fillStyle = 'rgba(0,0,0,.5)';
    ctx.fillRect(0, topH - 2, w, 4);                 // the seam
  } else if (fill === 'blur') {
    // Contain the video and put a blurred, over-scaled copy behind it. Nothing
    // is cropped off the sides, which is the point — a 16:9 clip forced into
    // 9:16 by cover loses most of the frame. The backdrop is a cover-scaled
    // copy (Math.max(w / vw, h / vh)) drawn through the downscale pipeline.
    blurBackdrop(ctx, video, w, h, vw, vh, 1.12);
    ctx.fillStyle = 'rgba(0,0,0,.28)';             // hold the foreground forward
    ctx.fillRect(0, 0, w, h);
    const cs = Math.min(w / vw, h / vh) * zoom;
    const cw = vw * cs, ch = vh * cs;
    const cx = (w - cw) / 2 + offX * w, cy = (h - ch) / 2 + offY * h;
    // A soft shadow under the picture separates it from a backdrop that is
    // made of the same colours. Drawn as a rect, which is cheap; the video
    // covers it.
    ctx.save();
    ctx.shadowColor = 'rgba(0,0,0,.6)';
    ctx.shadowBlur = Math.round(w * 0.04);
    ctx.shadowOffsetY = Math.round(w * 0.01);
    ctx.fillStyle = '#000';
    ctx.fillRect(cx, cy, cw, ch);
    ctx.restore();
    ctx.drawImage(video, cx, cy, cw, ch);
  } else {
    // Cover: fill the frame, crop the overflow. Letterboxing a vertical export
    // would defeat the point of reframing for a phone screen.
    const scale = Math.max(w / vw, h / vh) * zoom;
    const dw = vw * scale, dh = vh * scale;
    ctx.drawImage(video, (w - dw) / 2 + offX * w, (h - dh) / 2 + offY * h, dw, dh);
  }
  ctx.restore();                              // end of the zoom-punch transform

  // Auto-caption first, so a manual title drawn at the same spot sits on top
  // rather than being hidden behind it.
  if (caption) drawCaption(ctx, caption, o);

  if (text) {
    const fs = Math.round(h * textSize);
    ctx.font = `900 ${fs}px ${CAP_FONT}`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    const y = textPos === 'top' ? h * 0.12 : textPos === 'middle' ? h * 0.5 : h * 0.88;
    // The title rises into place over the first 0.35s and fades in with it.
    // Off with textAnim:false; off automatically when there is no cut.
    const rise = (o.textAnim !== false && tin < 0.35) ? 1 - ease(tin / 0.35) : 0;
    // NOTE: this whole script lives inside a Python triple-quoted string, so a
    // bare backslash-n here would be parsed by PYTHON into a real newline and
    // break the JS string literal. Split on a character code instead — no
    // escape, nothing for Python to eat.
    const lines = String(text).split(String.fromCharCode(10)).slice(0, 3);
    ctx.save();
    if (rise > 0) ctx.globalAlpha = 1 - rise;
    lines.forEach((ln, i) => {
      const ly = y + (i - (lines.length - 1) / 2) * fs * 1.15 + rise * fs * 1.2;
      ctx.save();
      ctx.shadowColor = 'rgba(0,0,0,.5)';
      ctx.shadowBlur = fs * 0.25;
      ctx.lineWidth = Math.max(2, fs * 0.16);
      ctx.strokeStyle = 'rgba(0,0,0,.85)';
      ctx.lineJoin = 'round';
      ctx.strokeText(ln, w / 2, ly);      // outline first, so text reads on any background
      ctx.restore();
      ctx.fillStyle = '#fff';
      ctx.fillText(ln, w / 2, ly);
    });
    ctx.restore();
  }

  // Fades last, over everything: a fade to black that left the captions lit
  // would look like a bug, not a transition.
  const fadeIn  = (o.transIn  === 'fade' && tin  < TRANS_DUR) ? 1 - ease(tin  / TRANS_DUR) : 0;
  const fadeOut = (o.transOut === 'fade' && tout < TRANS_DUR) ? 1 - ease(tout / TRANS_DUR) : 0;
  const fade = Math.max(fadeIn, fadeOut);
  if (fade > 0.001) {
    ctx.fillStyle = 'rgba(0,0,0,' + fade.toFixed(3) + ')';
    ctx.fillRect(0, 0, w, h);
  }
}

/* Mirrors src/publish/platforms.py check_fit. Only the COMPARISON is here —
   every number comes from the spec the server sent, so the limits cannot drift
   between the two. Ordered worst-first: a hard rejection matters more than
   losing Shorts eligibility, which matters more than a crop. */
/* Epoch seconds -> the user's own local time. Times are stored UTC precisely
   so this conversion happens once, here, in the browser that knows the zone. */
/* Epoch seconds -> the value a datetime-local input expects, which is LOCAL
   wall-clock with no zone. toISOString() would hand it UTC and silently shift
   every displayed time by the user's offset. */
function toLocalInput(ts) {
  const d = new Date(ts * 1000);
  const p = n => String(n).padStart(2, '0');
  return d.getFullYear() + '-' + p(d.getMonth()+1) + '-' + p(d.getDate())
       + 'T' + p(d.getHours()) + ':' + p(d.getMinutes());
}

function qWhen(ts) {
  const d = new Date(ts * 1000);
  const now = new Date();
  const sameDay = d.toDateString() === now.toDateString();
  const t = d.toLocaleTimeString([], {hour:'numeric', minute:'2-digit'});
  return sameDay ? t : d.toLocaleDateString([], {month:'short', day:'numeric'}) + ' ' + t;
}

function fitIssues(pf, secs, ratio, caption, fmt) {
  const out = [];
  // Format first: a hard refusal at the upload page, and trimming cannot fix
  // it. MediaRecorder falls back to WebM on browsers with no H.264 encoder.
  const f = String(fmt||'').toLowerCase().replace(/^[.]/,'');
  if (f && (pf.formats||[]).indexOf(f) === -1)
    out.push(pf.label + ' will not accept a .' + f + ' file — it needs ' +
             (pf.formats||[]).map(x=>'.'+x).join(' or ') +
             '. Your browser could not make MP4; try Chrome, Edge or Safari.');
  if (secs > pf.hard_max_s)
    out.push(Math.round(secs) + 's is over ' + pf.label + "'s " +
             Math.round(pf.hard_max_s) + 's limit — it will be rejected.');
  else if (secs > pf.ideal_max_s)
    out.push(pf.id === 'youtube'
      ? Math.round(secs) + 's is over the ' + Math.round(pf.ideal_max_s) +
        's Shorts cutoff — posts as a normal video, not a Short.'
      : Math.round(secs) + 's is over ' + Math.round(pf.ideal_max_s) +
        's, where ' + pf.label + ' reach usually drops off.');
  if (ratio && pf.preferred_ratio && ratio !== pf.preferred_ratio)
    out.push(pf.label + ' expects ' + pf.preferred_ratio + '; ' + ratio +
             ' gets cropped or letterboxed.');
  if (caption && caption.length > pf.caption_max)
    out.push('Caption is ' + caption.length + ' characters; ' + pf.label +
             ' allows ' + pf.caption_max + '.');
  return out;
}

/* ── Thumbnails for the timeline ─────────────────────────────────────────────
   A second, silent video element seeks through the clip and paints one small
   frame per slot. Its own element rather than the editor's: seeking the
   preview video to build a filmstrip would visibly scrub the stage. Delivered
   in batches so the strip fills in as it is built rather than appearing all at
   once several seconds later. */
const THUMB_N = 16;

function buildThumbs(url, dur, onBatch, isGone) {
  const tv = document.createElement('video');
  tv.muted = true; tv.preload = 'auto'; tv.crossOrigin = 'anonymous'; tv.playsInline = true;
  // ON THE PAGE, invisibly: Chrome can hand drawImage a black frame from a
  // hardware-decoded video that is not in the document.
  tv.style.cssText = 'position:fixed;left:0;top:0;width:2px;height:2px;opacity:0;pointer-events:none';
  document.body.appendChild(tv);
  tv.src = url;
  const c = document.createElement('canvas');
  c.width = 128; c.height = 72;
  const ctx = c.getContext('2d');
  const out = new Array(THUMB_N).fill('');
  const seekTo = (t) => new Promise(res => {
    let done = false;
    const fin = () => { if (done) return; done = true; tv.removeEventListener('seeked', fin); res(); };
    tv.addEventListener('seeked', fin);
    setTimeout(fin, 1500);                    // never hang the strip on a lost event
    tv.currentTime = t;
  });
  const run = async () => {
    await new Promise(res => {
      if (tv.readyState >= 1) return res();
      tv.addEventListener('loadedmetadata', res, { once: true });
      tv.addEventListener('error', res, { once: true });
      setTimeout(res, 4000);
    });
    for (let i = 0; i < THUMB_N; i++) {
      if (isGone()) break;
      await seekTo(Math.min(dur - 0.05, (i + 0.5) / THUMB_N * dur));
      // No decoded frame yet (a slow seek hit the timeout): leave this tile
      // plain rather than drawing an empty video as a black thumbnail.
      if (tv.readyState < 2) continue;
      try {
        const vw = tv.videoWidth || 16, vh = tv.videoHeight || 9;
        const s = Math.max(c.width / vw, c.height / vh);
        ctx.fillStyle = '#000'; ctx.fillRect(0, 0, c.width, c.height);
        ctx.drawImage(tv, (c.width - vw * s) / 2, (c.height - vh * s) / 2, vw * s, vh * s);
        out[i] = c.toDataURL('image/jpeg', 0.6);
      } catch (e) { break; }               // a tainted canvas: leave the strip plain
      if (i % 4 === 3 || i === THUMB_N - 1) onBatch(out.slice());
    }
    tv.removeAttribute('src'); try { tv.load(); } catch (e) {}
    tv.remove();
  };
  run();
}

/* iPhones and iPads. Every browser there is WebKit (Chrome on an iPhone is
   WebKit underneath), and WebKit deals with a tab that uses too much memory
   by killing it and loading the page again: a black screen, then the
   dashboard from the top. That fits luclips' reloads (2026-10-21, Chrome on
   iOS 26). iPadOS reports itself as a Mac, so touch points decide there. */
const IS_IOS = /iPad|iPhone|iPod/.test(navigator.userAgent || '')
  || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
// The exports that get the light profile below: iOS, and Android phones,
// whose tabs are killed for memory the same way.
const LIGHT_EXPORT = IS_IOS || /Android.+Mobile/i.test(navigator.userAgent || '');

/* Output size per shape: 1080x1920, 1080x1080 or 1920x1080 for any source of
   720p and up, the 720 class only below that. This DOES upscale a 720p clip,
   on purpose: TikTok, Shorts and Reels re-encode every upload to 1080x1920
   with their own scaler, and a 720x1280 file handed to that pipeline comes
   out visibly softer than the same picture delivered at 1080x1920 — the
   scaling happens either way; doing it here with a high-quality resampler
   keeps it out of theirs. Even dimensions, always — H.264 refuses odd ones.

   `light` (a phone, LIGHT_EXPORT) takes the 720 class at 30 fps whatever the
   source. The export holds the whole file in memory while it is written, and
   a 1080p60 export is more than twice the pixels at twice the rate: this is
   half the frames, under half the pixels and about 60% of the bytes. A
   slightly softer upload beats a tab that dies at 80%. */
function outputSize(ratio, vw, vh, light = false) {
  const aspect = (RATIOS.find(r => r[0] === ratio) || RATIOS[0])[1];
  const srcShort = Math.min(vw || 1080, vh || 1920);
  const hd = !light && srcShort >= 720;
  let w, h;
  if (aspect < 1)       { h = hd ? 1920 : 1280; w = h * aspect; }
  else if (aspect === 1){ h = hd ? 1080 : 720;  w = h; }
  else                  { h = hd ? 1080 : 720;  w = h * aspect; }
  return { w: Math.round(w / 2) * 2, h: Math.round(h / 2) * 2, hd };
}

/* ── The hook ────────────────────────────────────────────────────────────────
   Owner, 2026-12-08: "I want people to be able to select a moment during the
   video they can show in the beginning to grab the viewers attention make it
   so they can set a hook and have it played at the beginning." (The editor
   had one for Auto Edit only, removed 2026-09-28; this one is every style's.)

   The finished video is PIECES played back to back: the hook (5-10s from
   anywhere in the clip), then the cut [inPt, outPt]. A piece is
   {a, b, at, hook}: its span in the source and where it starts in the
   finished video. The preview, both exporters, the sound effects and every
   length shown read these, so they cannot disagree about what plays when.
   5-10s is the server's own rule (src/autopilot/plan.py HOOK_MIN_S /
   HOOK_MAX_S), so the same hook goes to Auto Edit unchanged. */
const HOOK_MIN = 5, HOOK_MAX = 10, HOOK_LENS = [5, 8, 10];

// The hook as a window that can be played, or null. A clip shorter than
// HOOK_MIN has none; a hook longer than the clip is cut to the clip.
function hookWindow(hook, dur) {
  if (!hook || !(dur >= HOOK_MIN)) return null;
  const len = Math.max(HOOK_MIN, Math.min(HOOK_MAX, +hook.len || HOOK_MIN, dur));
  const start = Math.max(0, Math.min(dur - len, +hook.start || 0));
  return { start, end: start + len, len };
}

function editSegments(inPt, outPt, hw) {
  const segs = [];
  if (hw) segs.push({ a: hw.start, b: hw.end, at: 0, hook: true });
  segs.push({ a: inPt, b: Math.max(inPt + 0.1, outPt), at: hw ? hw.len : 0, hook: false });
  return segs;
}

function editLength(segs) {
  const s = segs[segs.length - 1];
  return s.at + (s.b - s.a);
}

// The piece a phase names: 'hook' is the first when there is one; anything
// else is the cut, always the last.
function segIndex(segs, phase) {
  return (phase === 'hook' && segs[0].hook) ? 0 : segs.length - 1;
}

// Where Play starts: -1 means from the top. The piece that was playing if
// the playhead is still in it, else whichever piece holds the playhead (the
// cut first: a hook is usually a moment from inside it). Parked on the cut's
// first frame with a hook in front of it is the top too — the editor sits
// there after opening, a trim or an export, and Play there means "play the
// video", which opens on the hook.
function pickSeg(segs, t, cur) {
  const last = segs.length - 1;
  const inside = i => i >= 0 && i <= last && t >= segs[i].a - 0.02 && t < segs[i].b - 0.02;
  if (last > 0 && Math.abs(t - segs[last].a) < 0.05 && !(cur === 0 && inside(0))) return -1;
  if (inside(cur)) return cur;
  for (let i = last; i >= 0; i--) if (inside(i)) return i;
  return -1;
}

// How a piece is painted. The hook opens the video, so it takes the opening
// transition and the title's rise, and has no ending: the cut follows
// straight on. The cut after a hook opens on a zoom punch with its title
// already up — the same video carrying on, not a second start. Without a
// hook the cut is painted exactly as it always was.
function segLook(seg, hooked, transIn, textAnim) {
  if (seg.hook) return { inPt: seg.a, outPt: null, transIn, textAnim };
  if (hooked) return { inPt: seg.a, outPt: seg.b, transIn: 'zoom', textAnim: false };
  return { inPt: seg.a, outPt: seg.b, transIn, textAnim };
}

/* ── Timeline ────────────────────────────────────────────────────────────────
   Three things on it, each in its own place with its own look (owner,
   2026-12-08): TRIM is the filmstrip row with its two handles; the HOOK has
   its own row under it (press anywhere in the row to put the hook there,
   drag it to move it, drag its right edge for the length); the PLAYHEAD is
   the white line through both with a knob above. What a press takes is
   decided by WHERE it lands (the row, then the distance to a handle), never by
   which element is drawn on top: on open the playhead sat on the start handle
   and a press there scrubbed instead of trimming. The line above the rows
   names the three and, during a drag, says what is moving and to where,
   written straight to the DOM so a drag does not re-render the editor.
   Pointer capture keeps a drag alive when the finger leaves the strip. */
// How near a trim handle a press has to land to take it: a thumb's width.
const HANDLE_GRAB_PX = 18;
// How long a seek waits before the storyboard frame stands in for it.
const SB_AFTER_MS = 120;
// How near the hook's right edge counts as its length grip.
const HOOK_EDGE_PX = 14;

function EdTimeline({ dur, inPt, outPt, thumbs, headRef, disabled, onIn, onOut, onSeek, onDragState,
                      whole = false, hook = null, hookOn = false, onHook, onHookLen, onHookDone, onHookAt }) {
  const ref = useRef(null);        // the rows: x -> time
  const hookRowRef = useRef(null);
  const sayRef = useRef(null);
  const drag = useRef(null);
  const grab = useRef(0);          // where on the thing the finger took hold
  const lenRef = useRef(8);        // the hook's length during a drag
  const pct = (t) => (dur ? Math.max(0, Math.min(1, t / dur)) * 100 : 0);
  const timeAt = (clientX) => {
    const r = ref.current.getBoundingClientRect();
    return Math.max(0, Math.min(dur, (clientX - r.left) / r.width * dur));
  };
  // What a press at this point takes.
  const kindAt = (e) => {
    const r = ref.current.getBoundingClientRect();
    const x = e.clientX - r.left, px = (t) => (dur ? t / dur * r.width : 0);
    const hr = hookRowRef.current && hookRowRef.current.getBoundingClientRect();
    if (hookOn && hr && e.clientY >= hr.top - 4) {
      if (!hook) return 'hooknew';
      const xs = px(hook.start), xe = px(hook.start + hook.len);
      if (Math.abs(x - xe) <= HOOK_EDGE_PX) return 'hooklen';
      return (x >= xs && x <= xe) ? 'hook' : 'hookjump';
    }
    if (!whole) {
      const di = Math.abs(x - (px(inPt) + 6)), dO = Math.abs(x - (px(outPt) - 6));
      if (Math.min(di, dO) <= HANDLE_GRAB_PX) return di <= dO ? 'in' : 'out';
    }
    return 'seek';
  };
  const CURSOR = { in: 'ew-resize', out: 'ew-resize', hooklen: 'ew-resize', hook: 'grab',
                   hookjump: 'copy', hooknew: 'copy', seek: 'pointer' };
  const say = (mode, text) => {
    const el = sayRef.current;
    if (!el) return;
    if (!mode) { delete el.dataset.mode; return; }
    el.dataset.mode = mode;
    const now = el.querySelector('.now b');
    if (now && now.textContent !== text) now.textContent = text;
  };
  const down = (e) => {
    if (disabled || !dur) return;
    let kind = kindAt(e);
    const t = timeAt(e.clientX);
    if (kind === 'hooknew' || kind === 'hookjump') {
      // A press in the hook row puts the hook there, centred on the finger,
      // and the same press goes on dragging it.
      const len = hook ? hook.len : 8;
      const st = Math.max(0, Math.min(dur - len, t - len / 2));
      if (onHookAt) onHookAt(st, len);
      lenRef.current = len; grab.current = t - st; kind = 'hook';
    } else if (kind === 'hook') { lenRef.current = hook.len; grab.current = t - hook.start; }
    else if (kind === 'hooklen') { lenRef.current = hook.len; grab.current = 0; }
    // Where on the handle the finger took hold, so a press does not jump the
    // cut point to the finger.
    else if (kind === 'in') grab.current = t - inPt;
    else if (kind === 'out') grab.current = t - outPt;
    drag.current = kind;
    try { e.currentTarget.setPointerCapture(e.pointerId); } catch (x) {}
    e.currentTarget.style.cursor = kind === 'hook' ? 'grabbing' : (CURSOR[kind] || 'pointer');
    onDragState(true);
    move(e);
    e.preventDefault();
  };
  const move = (e) => {
    if (!drag.current) {
      // Hovering: the cursor says what a press would take.
      if (ref.current && !disabled && dur) ref.current.style.cursor = CURSOR[kindAt(e)] || 'pointer';
      return;
    }
    const t = timeAt(e.clientX);
    const k = drag.current;
    if (k === 'in') {
      const x = Math.max(0, Math.min(t - grab.current, outPt - 0.3));
      onIn(x); say('trim', 'Trimming the start · ' + edTime(x));
    } else if (k === 'out') {
      const x = Math.min(dur, Math.max(t - grab.current, inPt + 0.3));
      onOut(x); say('trim', 'Trimming the end · ' + edTime(x));
    } else if (k === 'hook') {
      // Move the block, keeping the finger where it took hold; the preview
      // follows the block's first frame so you see what the video opens on.
      const st = Math.max(0, Math.min(dur - lenRef.current, t - grab.current));
      onHook(st); onSeek(st);
      say('hook', 'Moving the hook · ' + edTime(st) + ' – ' + edTime(st + lenRef.current));
    } else if (k === 'hooklen' && hook) {
      const n = Math.max(HOOK_MIN, Math.min(HOOK_MAX, dur - hook.start, t - hook.start));
      lenRef.current = n; onHookLen(n);
      say('hook', 'Hook length · ' + n.toFixed(1) + 's');
    } else {
      onSeek(t); say('head', 'Playhead · ' + edTime(t));
    }
  };
  const up = (e) => {
    if (!drag.current) return;
    const was = drag.current;
    drag.current = null;
    try { e.currentTarget.releasePointerCapture(e.pointerId); } catch (x) {}
    e.currentTarget.style.cursor = '';
    say(null);
    onDragState(false);
    // Let go of the hook and it plays, so checking it takes no extra step.
    if ((was === 'hook' || was === 'hooklen') && onHookDone) onHookDone();
  };
  return (
    <div className={'ed-tlw' + (disabled ? ' off' : '')}>
      <div className="ed-say" ref={sayRef} aria-live="polite">
        {!whole && <span className="lg trim"><i/>Trim: drag the handles</span>}
        {hookOn && <span className="lg hook"><i/>Hook: press or drag in the pink row</span>}
        <span className="lg head"><i/>Playhead: drag anywhere on the strip</span>
        <span className="now"><i/><b/></span>
      </div>
      <div className="ed-rows" ref={ref}
        onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up}>
        <div className="ed-tl">
          <div className="ed-film" aria-hidden="true">
            {thumbs.map((src, i) => src
              ? <img key={i} src={src} alt="" draggable="false"/>
              : <span key={i}/>)}
          </div>
          {!whole && <>
            <div className="ed-dim l" style={{width: pct(inPt) + '%'}}/>
            <div className="ed-dim r" style={{width: (100 - pct(outPt)) + '%'}}/>
            <div className="ed-sel" style={{left: pct(inPt) + '%', width: (pct(outPt) - pct(inPt)) + '%'}}/>
            <div className="ed-hd l" data-h="in" style={{left: pct(inPt) + '%'}} title="Drag to trim the start"><i data-h="in"/></div>
            <div className="ed-hd r" data-h="out" style={{left: pct(outPt) + '%'}} title="Drag to trim the end"><i data-h="out"/></div>
          </>}
        </div>
        {hookOn && <div className="ed-hrow" ref={hookRowRef} title="The hook: press where it should be, drag to move it">
          {hook
            ? <div className="ed-hook" data-h="hook"
                style={{left: pct(hook.start) + '%', width: (pct(hook.start + hook.len) - pct(hook.start)) + '%'}}>
                <b>HOOK · {Math.round(hook.len * 2) / 2}s</b><i data-h="hooklen"/>
              </div>
            : <span className="ed-hrow-hint">Hook: press here on the moment to open the video with</span>}
        </div>}
        <div className="ed-ph" ref={headRef} data-h="head" style={{left: 0}}><u/><b data-h="head"/></div>
      </div>
    </div>
  );
}

// THE WHOLE VIDEO, LOCAL (owner, 2026-12-08, after the storyboard shipped:
// "still taking too long to load"). Each seek on the server's copy is a fresh
// byte-range request and a wait for the network; on a big file that is the
// "Loading the video…" pause every time a bar moves. So the editor plays from
// a copy in the browser, where a seek is only a decode. Then "it still takes
// a long time to download": production showed an idle 8-CPU server and small
// files (about 52 MB for 3 minutes), so the time is the transfer itself. So a
// video is downloaded at most once:
//   - one just uploaded from this tab IS the file the server stored (byte for
//     byte, src/uploads/library.py save_stream): the editor plays that File,
//     nothing to download;
//   - a downloaded one is kept in the browser's Cache Storage (most recently
//     opened first, up to a cap), so opening it again, even another day, is
//     instant; cleared on sign-out and when the upload is deleted;
//   - the first download goes in 8 MB pieces, three at a time, which is
//     faster than one stream on many connections, and is read into Blobs
//     piece by piece, so the page never holds the file twice in memory.
// A phone, a weak device or Data Saver keeps lower ceilings, and the server's
// copy always works meanwhile.
const ED_LOCAL_CAP = 700e6, ED_LOCAL_CAP_SMALL = 160e6;
const ED_LOCAL_FOLD = 8 << 20;
const ED_PIECE = 8 << 20, ED_AT_ONCE = 3;
const ED_CACHE = 'hz-editor-videos-v1', ED_CACHE_IDX = 'hz_ed_videos';
const ED_MEM = new Map();     // upload id -> {blob, how}: a File uploaded here, or a download; this tab

function edLocalCap() {
  try {
    if (navigator.connection && navigator.connection.saveData) return 0;
    const small = (window.matchMedia && matchMedia('(pointer: coarse)').matches)
                  || (navigator.deviceMemory && navigator.deviceMemory < 4);
    return small ? ED_LOCAL_CAP_SMALL : ED_LOCAL_CAP;
  } catch (e) { return ED_LOCAL_CAP_SMALL; }
}

function edMemPut(id, blob, how) {
  ED_MEM.delete(id); ED_MEM.set(id, { blob, how });
  const keep = edLocalCap() === ED_LOCAL_CAP ? 3 : 1;
  while (ED_MEM.size > keep) ED_MEM.delete(ED_MEM.keys().next().value);
}

// Cache Storage, with a small index in localStorage for "oldest first out".
// Every step is best effort: a browser without either just downloads again.
const edKey = id => '/uploads/' + id + '/file';
function edIdx() { try { return JSON.parse(localStorage.getItem(ED_CACHE_IDX) || '[]'); } catch (e) { return null; } }
function edIdxSave(a) { try { localStorage.setItem(ED_CACHE_IDX, JSON.stringify(a)); return true; } catch (e) { return false; } }
function edCacheCap() { const c = edLocalCap(); return c === ED_LOCAL_CAP ? 2e9 : (c ? 400e6 : 0); }

async function edCacheGet(id) {
  try {
    if (!window.caches) return null;
    const idx = edIdx();
    if (!idx || !idx.some(e => e.id === id)) return null;
    const r = await (await caches.open(ED_CACHE)).match(edKey(id));
    if (!r) return null;
    const blob = await r.blob();
    edIdxSave(idx.map(e => e.id === id ? { ...e, at: Date.now() } : e));
    return blob.size ? blob : null;
  } catch (e) { return null; }
}

async function edCachePut(id, blob) {
  try {
    const cap = edCacheCap();
    if (!window.caches || !cap || !blob || blob.size > cap / 2) return;
    let idx = edIdx();
    if (!idx) return;
    idx = idx.filter(e => e.id !== id).sort((x, y) => x.at - y.at);
    const c = await caches.open(ED_CACHE);
    let total = idx.reduce((n, e) => n + e.size, 0) + blob.size;
    while (idx.length && total > cap) { const old = idx.shift(); total -= old.size; await c.delete(edKey(old.id)); }
    await c.put(edKey(id), new Response(blob, { headers: { 'Content-Type': blob.type || 'video/mp4' } }));
    idx.push({ id, size: blob.size, at: Date.now() });
    if (!edIdxSave(idx)) await c.delete(edKey(id));
  } catch (e) {}
}

function edCacheForget(id) {
  ED_MEM.delete(id);
  try {
    const idx = edIdx();
    if (idx) edIdxSave(idx.filter(e => e.id !== id));
    if (window.caches) caches.open(ED_CACHE).then(c => c.delete(edKey(id))).catch(() => {});
  } catch (e) {}
}

// Sign-out: nothing of this account's videos stays in the browser.
function edCacheClear() {
  ED_MEM.clear();
  try { localStorage.removeItem(ED_CACHE_IDX); } catch (e) {}
  try { return window.caches ? caches.delete(ED_CACHE).catch(() => {}) : Promise.resolve(); }
  catch (e) { return Promise.resolve(); }
}

// One response read to the end, folded into Blobs every few MB. `tick` gets
// each chunk's size; false if cut short or the editor went away.
async function edReadBody(r, want, tick, stop) {
  const reader = r.body.getReader();
  const parts = []; let buf = [], bufN = 0, len = 0;
  for (;;) {
    if (stop()) { reader.cancel().catch(() => {}); tick(-len); return null; }
    const { done, value } = await reader.read();
    if (done) break;
    buf.push(value); bufN += value.length; len += value.length; tick(value.length);
    if (bufN >= ED_LOCAL_FOLD) { parts.push(new Blob(buf)); buf = []; bufN = 0; }
  }
  parts.push(new Blob(buf));
  if (want && len !== want) { tick(-len); return null; }
  return new Blob(parts);
}

// One line to the server per step (POST /editor-stat, logged `editor_local`):
// how this browser got its copy and how long it took, which is otherwise
// invisible from the server.
function edStat(o) {
  try {
    fetch('/editor-stat', { method: 'POST', keepalive: true,
      headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(o) }).catch(() => {});
  } catch (e) {}
}

// SEEKS FIRST (owner, 2026-12-08: "Still seeing this loading video problem as
// soon as I start trimming the video"). The download starts as the editor
// opens, which is when trimming starts, and three pieces in flight took most
// of the connection from the seek the user was waiting on. So while `busy()`
// (a seek out, or a bar held) the pieces in flight are dropped, not paused:
// a paused reader still lets the connection's buffers fill, a dropped one
// frees the line at once. Each resumes from the byte it reached once the
// seeks have been quiet for ED_CALM_MS.
const ED_CALM_MS = 300;

async function edFetchWhole(url, onPct, gone, busy, info) {
  info = info || {};
  busy = busy || (() => false);
  const cap = edLocalCap();
  if (!cap || !window.ReadableStream || !window.AbortController) { info.why = cap ? 'browser' : 'limit'; return null; }
  const ac0 = new AbortController();
  // The first piece also tells the size (Content-Range).
  const first = await fetch(url, { headers: { Range: 'bytes=0-' + (ED_PIECE - 1) }, signal: ac0.signal });
  if (!first.ok || !first.body) { info.why = 'HTTP ' + first.status; return null; }
  const type = first.headers.get('content-type') || 'video/mp4';
  // "bytes 0-8388607/184451565": the size is after the slash (no regex:
  // this page is a Python string, where a backslash is a bug).
  const cr = first.headers.get('content-range') || '';
  const whole = parseInt(cr.slice(cr.lastIndexOf('/') + 1), 10);
  const total = first.status === 206 ? (whole > 0 ? whole : 0) : +(first.headers.get('content-length') || 0);
  if (!total || total > cap) { ac0.abort(); info.why = total ? 'limit' : 'no size'; return null; }
  let got = 0, shown = -1, failed = false;
  const tick = k => {
    got += k;
    const pct = Math.max(0, Math.min(99, Math.floor(got / total * 100)));
    if (pct !== shown) { shown = pct; onPct(pct); }
  };
  const stop = () => failed || gone();
  if (first.status !== 206) {
    // The server sent the whole file: one stream, as before.
    const b = await edReadBody(first, total, tick, stop);
    return b && !gone() ? new Blob([b], { type }) : null;
  }
  info.pieces = Math.ceil(total / ED_PIECE); info.held = 0; info.holds = 0;
  const yieldToSeeks = async () => {
    if (!busy()) return;
    info.holds++;
    const t0 = performance.now();
    let calm = 0;
    while (!stop() && calm < ED_CALM_MS && performance.now() - t0 < 15000) {
      await new Promise(r => setTimeout(r, 50));
      calm = busy() ? 0 : calm + 50;
    }
    info.held += performance.now() - t0;
  };
  const n = info.pieces, parts = new Array(n);
  const span = i => [i * ED_PIECE, Math.min(total, (i + 1) * ED_PIECE) - 1];
  const piece = async (i, res) => {
    const [a, z] = span(i), want = z - a + 1, chunks = [];
    let have = 0, fails = 0;
    while (have < want) {
      if (!res) await yieldToSeeks();
      if (stop()) { if (res) res.ac.abort(); return null; }
      const ac = res ? res.ac : new AbortController();
      let dropped = false;
      try {
        const r = res ? res.r : await fetch(url, { headers: { Range: 'bytes=' + (a + have) + '-' + z }, signal: ac.signal });
        if (r.status !== 206) throw new Error('HTTP ' + r.status);
        const reader = r.body.getReader();
        for (;;) {
          if (stop()) { ac.abort(); return null; }
          if (busy()) { dropped = true; ac.abort(); break; }
          const { done, value } = await reader.read();
          if (done) break;
          chunks.push(value); have += value.length; tick(value.length);
        }
      } catch (e) {
        if (!dropped && !stop() && ++fails > 2) { info.why = String((e && e.message) || e).slice(0, 40); return null; }
      }
      res = null;
    }
    return have === want ? new Blob(chunks) : null;
  };
  let next = 1;
  const keep = (i, b) => { if (b) parts[i] = b; else failed = true; };
  const worker = async () => {
    while (!stop() && next < n) { const i = next++; keep(i, await piece(i)); }
  };
  const jobs = [piece(0, { ac: ac0, r: first }).then(b => keep(0, b))];
  for (let k = 1; k < ED_AT_ONCE; k++) jobs.push(worker());
  await Promise.all(jobs);
  if (failed || gone() || parts.some(x => !x)) return null;
  return new Blob(parts, { type });
}

function ClipEditor({ clip, onClose, onExported, captionsOn = false, platforms = [], schedulerOn = false, autoEditOn = false, me = null, onOpenScheduler = null }) {
  // captionsOn is the RELEASE flag, not a plan gate. With it false the panel is
  // hidden entirely rather than rendered as a button that 503s on every click —
  // a visible control that always fails is the Kick-tab mistake again, and this
  // one shipped to paying users while CAPTIONS_ENABLED was unset on prod.
  // The editor paints frames into .ed-stage's canvas, and it sits inside
  // .ed-bg, which blurs the whole viewport. Same cost as a player, so it
  // counts as one for as long as the editor is open.
  usePlayerOpen(true);
  const [dur, setDur]       = useState(0);
  const [srcDims, setDims]  = useState([0, 0]);
  const [inPt, setIn]       = useState(0);
  const [outPt, setOut]     = useState(0);
  const [ratio, setRatio]   = useState('9:16');
  const [zoom, setZoom]     = useState(1);
  const [offX, setOffX]     = useState(0);
  const [offY, setOffY]     = useState(0);
  const [text, setText]     = useState('');
  const [textSize, setTS]   = useState(0.075);
  const [textPos, setTP]    = useState('bottom');
  const [fill, setFill]     = useState('crop');
  const [layout, setLayout] = useState('single');
  const [tpl, setTpl]       = useState('');
  const [capSize, setCapSize] = useState(0.055);
  const [capPos, setCapPos]   = useState('bottom');
  const [capHi, setCapHi]     = useState(false);
  const [capUpper, setCapUpper] = useState(false);
  const [capWord, setCapWord]   = useState(true);
  // Effects: small transitions and synthesized sound effects. Templates set
  // these too; the Effects tab exposes them.
  const [transIn, setTransIn]   = useState('none');     // 'none' | 'fade' | 'zoom'
  const [transOut, setTransOut] = useState('none');     // 'none' | 'fade'
  const [textAnim, setTextAnim] = useState(true);
  const [sfxIn, setSfxIn]       = useState('none');
  const [sfxOut, setSfxOut]     = useState('none');
  const [sfxGain, setSfxGain]   = useState(0.6);
  const sfxCtxRef = useRef(null);   // preview sound when the clip's own graph is unavailable
  // THE HOOK: {start, len} in source seconds, or null (see hookWindow). Not
  // part of any style, so switching styles keeps it.
  const [hook, setHook]         = useState(null);
  // Which piece the preview is playing, 'hook' or 'main'. A ref: the paint
  // loop flips it at the join, sixty times a second is no job for state.
  const phaseRef = useRef('main');
  const [playing, setPlay]  = useState(false);
  const [busy, setBusy]     = useState(false);
  const [pct, setPct]       = useState(0);
  const [err, setErr]       = useState('');
  const [done, setDone]     = useState('');
  const [tab, setTab]       = useState('trim');
  // "More options" is closed until asked for: style, title and captions are
  // the whole editor for most clips.
  const [showMore, setShowMore] = useState(false);
  const [thumbs, setThumbs] = useState(() => new Array(THUMB_N).fill(''));
  const [hint, setHint]     = useState(true);
  // Where TikTok, Reels and Shorts draw their buttons, over the preview only
  // (never in the export). Remembered in this browser.
  const [safe, setSafe]     = useState(() => { try { return localStorage.getItem('hz_ed_safe') === '1'; } catch (e) { return false; } });
  const [fixWords, setFixWords] = useState(false);
  const [usedSaved, setUsedSaved] = useState(false);
  const capSaveRef = useRef(0);

  // The exported file is KEPT, not just downloaded. Handing it to the native
  // share sheet is the whole "post to TikTok/IG/YouTube" story: one tap on a
  // phone, into the real app, with no OAuth and no platform app-review. Dropping
  // the blob after download would force a re-export to share.
  const [outFile, setOutFile] = useState(null);  // {blob, ext, name}
  // AN EXPORT IS NOT A POST (owner, 2026-12-24: "dont make it auto upload to
  // the scheduler when you download a clip"). Export used to add every render
  // to the Scheduler's queue by itself, so downloading a clip to keep left an
  // item waiting there that nobody had asked for. Now it is a button, pressed
  // or not: '' not asked, 'adding', 'added'.
  const [sched, setSched] = useState('');

  // Auto Edit: the server's job for this upload. FULLY AUTOMATIC (owner,
  // 2026-09-28) — there is no hook to choose; the template comes from
  // Autopilot > Auto Edit settings. The job is the SERVER'S, read on open and
  // on every reconnect and followed live over upload_auto_edit — see the
  // effect below.
  const [aeJob, setAeJob]         = useState(null);   // {status, at, result, seconds, error}
  const [aeErr, setAeErr]         = useState('');
  const aeSent = useRef(0);                           // when this tab pressed Make

  const [caps, setCaps]     = useState(null);   // [{start,end,text}]
  const [capOn, setCapOn]   = useState(true);
  // The language the captions on screen were made in, against the account's:
  // captions from before a language change say so and offer ↻.
  const [capLang, setCapLang] = useState('');
  const accountLang = ((me && me.prefs) || {}).language || 'en';
  const [capJob, setCapJob] = useState(null);   // {status,pct} while running
  const [capErr, setCapErr] = useState('');

  const videoRef = useRef(null);
  const canvRef  = useRef(null);
  const stageRef = useRef(null);
  const rootRef  = useRef(null);
  const rafRef   = useRef(0);
  const cancelRef = useRef(false);
  // The playhead and the clock are driven from the animation loop, NOT from
  // render. The loop paints the canvas imperatively and changes no state, so
  // React does not re-render while the video plays — anything positioned from
  // `videoRef.current.currentTime` during render is frozen at wherever it was
  // when the last state change happened. Calling setState 60x/second instead
  // would re-render the whole editor every frame, which is the wrong trade.
  const headRef  = useRef(null);
  const clockRef = useRef(null);
  // The loop reads everything through ONE ref that render refreshes, so it is
  // registered once and never sees a stale closure. `dirty` is the other half
  // of that design: a paused editor paints only when something changed, not
  // sixty times a second, so a phone does not cook while someone reads the
  // caption settings.
  const latest   = useRef({});
  const dirtyRef = useRef(true);
  const dragging = useRef(false);
  const pendingSeek = useRef(null);
  // THE SCRUB PREVIEW (owner, 2026-12-08: "you have to wait so long for the
  // video to load each time you try to move the hook or try to move any of
  // the other bars"). `targetRef` is where the playhead was last sent, which
  // the playhead, the clock and the picture follow at once; the video
  // catches up behind it. While it has not (a big file fetching that part),
  // the stage shows the nearest small frame from the storyboard
  // (src/uploads/storyboard.py), and the exact frame replaces it on arrival.
  const targetRef = useRef(null);
  const seekAtRef = useRef(0);
  const sbRef = useRef(null);       // {fps, tw, th, cols, rows, count, imgs}
  const sbCanvas = useRef(null);
  const sbPainted = useRef(-1);
  // The local copy (edFetchWhole): its blob URL once downloaded, and the
  // switch over to it, {t, at}, while the element reloads from it.
  const localUrl = useRef(null);
  const localBlob = useRef(null);
  const swapRef = useRef(null);
  const [localPct, setLocalPct] = useState(null);
  // Just uploaded from this tab, or downloaded already in it: start on that.
  const [startSrc] = useState(() => {
    const m = ED_MEM.get(clip.id);
    if (!m) return clip.url;
    localBlob.current = m.blob; localUrl.current = URL.createObjectURL(m.blob);
    edStat({ how: m.how === 'upload' ? 'upload' : 'tab', mb: m.blob.size / 1e6 });
    return localUrl.current;
  });
  const sbShowing = useRef(false);   // a storyboard frame is on the stage now
  const pinch = useRef(null);

  const out = outputSize(ratio, srcDims[0], srcDims[1], LIGHT_EXPORT);
  const outW = out.w, outH = out.h;

  const hw = hookWindow(hook, dur);
  const segs = editSegments(inPt, outPt, hw);

  const opts = () => ({ w: outW, h: outH, zoom, offX, offY, text, textSize, textPos,
    fill, layout, capSize, capPos, capHighlight: capHi, capUpper, capWord, transOut, capPop: true,
    t: videoRef.current ? videoRef.current.currentTime : 0,
    caption: capOn ? activeCaption(caps, videoRef.current ? videoRef.current.currentTime : 0) : null,
    // Transitions are functions of where `t` sits inside the piece playing:
    // the hook, or the cut (segLook).
    ...segLook(segs[segIndex(segs, phaseRef.current)], segs.length > 1, transIn, textAnim) });

  // The sound plan for this edit, and how the PREVIEW plays it: scheduled on
  // the clip's own audio graph (so it mixes with the clip and is what a
  // recorder export records), or on a spare context when the clip's audio
  // cannot be routed. `i` is the piece playing and `fromMediaTime` where in
  // it playback is right now, so the plan lands at the right offsets whether
  // play started at the top or mid-cut; sounds already behind that point are
  // simply not scheduled, and the next piece's wait until it starts.
  const sfxPlan = sfxPlanFor(Math.max(0.1, outPt - inPt), sfxIn, sfxOut, sfxGain, hw ? hw.len : 0);
  const fireSfx = (i, fromMediaTime) => {
    const L = latest.current, seg = L.segs && L.segs[i];
    const plan = seg ? sfxWithin(L.sfx, L.segs, i) : null;
    if (!plan || !plan.length) return;
    const v = videoRef.current;
    const g = v ? audioGraph(v, clip.url) : null;
    let ctx, dest;
    if (g) { ctx = g.ctx; dest = g.sfx; }
    else {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      if (!sfxCtxRef.current) sfxCtxRef.current = new AC();
      ctx = sfxCtxRef.current; dest = ctx.destination;
    }
    if (ctx.state === 'suspended') ctx.resume().catch(() => {});
    const base = ctx.currentTime - (seg.at + Math.max(0, fromMediaTime - seg.a));
    scheduleSfx(ctx, dest, plan.filter(p => base + p.at >= ctx.currentTime - 0.02), base);
  };

  latest.current = { opts, dur, inPt, outPt, playing, busy, outW, outH, layout, zoom, sfx: sfxPlan, fireSfx, tpl, segs,
                     capAt: (tt) => (capOn ? activeCaption(caps, tt) : null) };
  // Anything that changes the picture marks the frame dirty. Cheaper than
  // diffing: the loop paints once and clears it.
  useEffect(() => { dirtyRef.current = true; },
    [outW, outH, zoom, offX, offY, text, textSize, textPos, fill, layout, capSize, capPos, capHi, capUpper, capWord, capOn, caps, inPt, outPt, hook]);

  // The caption and title faces must be resident before the first paint and
  // before an export starts, or the first frames go out in the fallback font.
  useEffect(() => {
    if (!(document.fonts && document.fonts.load)) return;
    Promise.all([document.fonts.load('800 40px Inter'), document.fonts.load('900 40px Inter')])
      .then(() => { dirtyRef.current = true; }).catch(() => {});
  }, []);

  // Existing captions on open, plus live progress for a run started in another
  // tab — transcription happens on the server, so it is not tied to this one.
  //
  // This ALSO re-syncs on every WebSocket reconnect (hz_refetch), and it has to.
  // A deploy restarts the server: the asyncio task running the transcription
  // dies, the in-memory job record goes with it, and captions_ready is never
  // sent because there is nobody left to send it. Without this listener the
  // panel sat on "Transcribing... 40%" forever and the only way out was a
  // manual page refresh — which is exactly what the realtime rule forbids.
  useEffect(()=>{
    let gone = false;
    const load = ()=>{
      fetch('/uploads/'+clip.id+'/captions').then(r=>r.ok?r.json():null).then(d=>{
        if(gone||!d) return;
        if(d.captions){ setCaps(d.captions.segments||[]); setCapLang(d.captions.language||'en'); }
        const live = d.job && d.job.status==='running';
        if(live) setCapJob(d.job);
        else setCapJob(prev=>{
          if(!prev) return prev;
          // The server says nothing is running. Believe it only if our own job
          // has been up long enough that the POST must have registered — a
          // reconnect landing in the gap between the optimistic setCapJob and
          // the request arriving would otherwise cancel a perfectly good job.
          if(Date.now() - (prev.startedAt||0) < 6000) return prev;
          setCapErr('Captioning stopped — the server restarted. Press Generate to run it again.');
          return null;
        });
      }).catch(()=>{});
    };
    load();
    const onWs = e=>{
      try{
        const m = JSON.parse(e.detail);
        if(m.upload_id !== clip.id) return;
        if(m.event==='captions_progress') setCapJob(p=>({status:'running',pct:m.pct,startedAt:(p&&p.startedAt)||Date.now()}));
        else if(m.event==='captions_ready'){
          if(m.tab && m.tab === ED_TAB_ID) return;
          setCaps((m.captions&&m.captions.segments)||[]); setCapLang((m.captions&&m.captions.language)||'en');
          setCapJob(null); setCapErr('');
        }
        else if(m.event==='captions_failed'){ setCapJob(null); setCapErr(m.message||'Captioning failed'); }
      }catch{}
    };
    window.addEventListener('hz_ws', onWs);
    window.addEventListener('hz_refetch', load);
    return ()=>{
      gone=true;
      window.removeEventListener('hz_ws', onWs);
      window.removeEventListener('hz_refetch', load);
    };
  },[clip.id]);

  // The Auto Edit job, the captions way: GET on open and on reconnect, live
  // events in between. A job this tab started that the server no longer
  // knows about (it restarted mid-render) is reported, not left spinning.
  useEffect(()=>{
    if (!autoEditOn) return;
    let gone = false;
    const load = ()=>{
      fetch('/uploads/'+clip.id+'/auto-edit').then(r=>r.ok?r.json():null).then(d=>{
        if (gone || !d) return;
        if (d.status) { setAeJob(d); return; }
        setAeJob(prev=>{
          if (!prev || prev.status !== 'rendering') return prev;
          if (Date.now() - aeSent.current < 6000) return prev;
          return {status:'failed', error:'The render stopped: the server restarted. Make it again.'};
        });
      }).catch(()=>{});
    };
    load();
    const onWs = e=>{
      try{
        const m = JSON.parse(e.detail);
        if (m.event === 'upload_auto_edit' && m.upload_id === clip.id) setAeJob(m.job);
      }catch{}
    };
    window.addEventListener('hz_ws', onWs);
    window.addEventListener('hz_refetch', load);
    return ()=>{ gone = true; window.removeEventListener('hz_ws', onWs); window.removeEventListener('hz_refetch', load); };
  },[clip.id, autoEditOn]);

  const makeAutoEdit = async () => {
    setAeErr('');
    aeSent.current = Date.now();
    try{
      // The hook, when one is set: the server opens the edit on it (5-10s,
      // the same rule hookWindow keeps). Nothing set, nothing sent.
      const hk = latest.current.segs[0].hook ? latest.current.segs[0] : null;
      const r = await fetch('/uploads/'+clip.id+'/auto-edit', {method:'POST',
        headers:{'Content-Type':'application/json'},
        body: JSON.stringify({captions: true, hook: hk ? {start: hk.a, end: hk.b} : null})});
      if (r.ok) setAeJob(await r.json());
      else { let d = 'Could not start the auto-edit'; try{ d = (await r.json()).detail || d; }catch{} setAeErr(d); }
    }catch{ setAeErr('Could not reach the server'); }
  };

  const makeCaptions = async () => {
    setCapErr(''); setCapJob({status:'running',pct:0,startedAt:Date.now()});
    try{
      const r = await fetch('/uploads/'+clip.id+'/captions',{method:'POST'});
      if(!r.ok){
        let d='Could not start captioning';
        try{ d=(await r.json()).detail||d; }catch{}
        setCapErr(d); setCapJob(null);
      }
    }catch{ setCapErr('Could not reach the server'); setCapJob(null); }
  };

  // The stage's size in device pixels, kept current by a ResizeObserver so
  // the paint loop never has to read layout on a tick.
  const stageSizeRef = useRef([0, 0]);
  useEffect(() => {
    const el = stageRef.current;
    if (!el || typeof ResizeObserver === 'undefined') return;
    const measure = () => {
      const r = el.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
      stageSizeRef.current = [Math.round(r.width * dpr), Math.round(r.height * dpr)];
      dirtyRef.current = true;
    };
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  // ── The paint loop: registered once, reads `latest`. ──
  useEffect(() => {
    const draw = () => {
      const v = videoRef.current, c = canvRef.current;
      const L = latest.current;
      if (v && c && L.opts) {
        // THE PREVIEW IS PAINTED AT THE SIZE IT IS SHOWN, not at the export
        // size. paintFrame draws everything relative to w/h, so a stage 420
        // CSS px tall on a 2x display gets an 840px-tall bitmap rather than a
        // 1920px one — measured identical on screen (Laplacian variance 1374
        // vs 1376 on the same frame) at about a fifth of the pixels per tick.
        // That fifth is what makes scrubbing and playback smooth on a laptop
        // GPU or a phone, where painting two megapixels per frame plus the
        // blur pipeline was the stutter. Never larger than the output, so a
        // huge monitor does not upscale the picture past what export gets.
        //
        // An export paints at the real output size: exportRecorder sizes the
        // canvas itself before it starts recording, and `busy` holds it there.
        // Never resize mid-export: assigning canvas.width resets the surface
        // and invalidates the MediaRecorder capture track, so a shape change
        // landing during a render would truncate the file.
        let tw = L.outW, th = L.outH;
        if (!L.busy) {
          const [sw, sh] = stageSizeRef.current;
          if (sw > 0 && sh > 0) {
            const s = Math.min(1, sw / L.outW, sh / L.outH);
            tw = Math.max(2, Math.round(L.outW * s / 2) * 2);
            th = Math.max(2, Math.round(L.outH * s / 2) * 2);
          }
        }
        if ((c.width !== tw || c.height !== th) && !L.busy) {
          // Resizing a canvas clears it. When the video has no frame ready
          // (a big file still fetching the part the playhead moved to), the
          // stage went black until it did. Keep the last picture, scaled to
          // cover, until a real frame replaces it.
          let snap = null;
          if (v.readyState < 2 && c.width > 2 && c.height > 2) {
            snap = document.createElement('canvas');
            snap.width = c.width; snap.height = c.height;
            snap.getContext('2d').drawImage(c, 0, 0);
          }
          c.width = tw; c.height = th; dirtyRef.current = true;
          if (snap) {
            const k = Math.max(tw / snap.width, th / snap.height);
            c.getContext('2d').drawImage(snap, (tw - snap.width * k) / 2, (th - snap.height * k) / 2,
                                         snap.width * k, snap.height * k);
          }
        }
        // Over to the local copy once it is downloaded (edFetchWhole), at a
        // quiet moment: not exporting, not mid-drag, no seek in flight.
        // The playhead and the picture stay where they are: the reload is
        // queued as a seek back to here, and nothing is painted until the
        // local copy shows this frame (a stuck switch gives up). Playing is
        // not waited out, since the preview loops (placing the hook starts
        // it): it carries on from the same spot after a blink.
        if (localUrl.current && !swapRef.current && v.src !== localUrl.current
            && !L.busy && !dragging.current && !v.seeking
            && pendingSeek.current == null && v.readyState >= 2) {
          const at = targetRef.current != null ? targetRef.current : v.currentTime;
          swapRef.current = { t: at, at: performance.now(), resume: !v.paused };
          targetRef.current = at; pendingSeek.current = at;
          v.src = localUrl.current;
        }
        if (swapRef.current && performance.now() - swapRef.current.at > 8000) {
          swapRef.current = null; dirtyRef.current = true;
        }
        // Where the playhead was sent, until the video gets there.
        const pending = pendingSeek.current != null || v.seeking;
        const tgt = targetRef.current;
        const t = (pending && tgt != null) ? tgt : v.currentTime;
        const live = L.playing || L.busy || !v.paused;
        // The storyboard stands in once a seek has waited a moment (on a
        // quick connection the real frame wins and nothing flickers).
        const sb = (!L.busy && !swapRef.current && pending && tgt != null && L.sbFrame
                    && performance.now() - seekAtRef.current > SB_AFTER_MS) ? L.sbFrame(tgt) : null;
        if (sb && (dirtyRef.current || sbPainted.current !== sb.idx)) {
          const o = { ...L.opts(), t: tgt, caption: L.capAt ? L.capAt(tgt) : null, settled: true };
          if (c.width !== o.w || c.height !== o.h) { o.w = c.width; o.h = c.height; }
          paintFrame(c.getContext('2d'), sb, o);
          sbPainted.current = sb.idx;
          dirtyRef.current = false;
        }
        if (!sb) sbPainted.current = -1;
        sbShowing.current = !!sb;
        // Painting a paused frame again is wasted work; a busy export must
        // paint every tick so captureStream has a fresh frame to record.
        if (!sb && (dirtyRef.current || live)) {
          if (v.readyState >= 2 && !swapRef.current) {
            // A paused preview is drawn settled (no fade, no title rise): see
            // paintFrame. Playback and export paint the transitions.
            const o = { ...L.opts(), settled: !live };
            if (c.width !== o.w || c.height !== o.h) { o.w = c.width; o.h = c.height; }
            paintFrame(c.getContext('2d'), v, o);
          }
          dirtyRef.current = false;
        }
        if (headRef.current)
          headRef.current.style.left = (L.dur ? Math.min(t, L.dur) / L.dur * 100 : 0) + '%';
        if (clockRef.current) {
          const s = edTime(t);
          if (clockRef.current.textContent !== s) clockRef.current.textContent = s;
        }
        // Preview plays the edit as it will export: the hook, then the cut,
        // then round again. Checking a trim means watching the ends, and a
        // preview that stops dead at the out-point makes you press play
        // again for every look. Without a hook it loops inside the cut.
        if (L.playing && !L.busy && L.segs) {
          const i = segIndex(L.segs, phaseRef.current), s = L.segs[i];
          if (t >= s.b - 0.02) {
            const nx = (i + 1) % L.segs.length;
            phaseRef.current = L.segs[nx].hook ? 'hook' : 'main';
            targetRef.current = null; pendingSeek.current = null;
            v.currentTime = L.segs[nx].a;
            if (v.paused) v.play().catch(() => {});   // a piece that ran to the file's end stopped it
            if (L.fireSfx) L.fireSfx(nx, L.segs[nx].a);   // each piece starts its own sounds
          }
        }
      }
      rafRef.current = requestAnimationFrame(draw);
    };
    rafRef.current = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(rafRef.current);
  }, []);

  // WAITING FOR THE VIDEO. A big file fetches the part the playhead moved to
  // before it can show it, which can take seconds; the stage said nothing
  // and looked frozen. After a short grace (most seeks are instant), a
  // "Loading the video…" pill shows until a frame is ready.
  const [waiting, setWaiting] = useState(false);
  useEffect(() => {
    const v = videoRef.current;
    if (!v) return;
    let timer = 0;
    const start = () => {
      clearTimeout(timer);
      // Not while a storyboard frame stands in: the stage already shows the
      // moment, and a "Loading" pill over it read as broken (owner, 2026-12-08).
      const check = () => {
        if (!(v.seeking || v.readyState < 3)) return;
        if (sbShowing.current) { timer = setTimeout(check, 250); return; }
        setWaiting(true);
      };
      timer = setTimeout(check, 300);
    };
    const stop = () => { clearTimeout(timer); setWaiting(false); };
    const evs = [['seeking', start], ['waiting', start], ['seeked', stop], ['canplay', stop],
                 ['playing', stop], ['loadeddata', stop], ['error', stop]];
    evs.forEach(([n, f]) => v.addEventListener(n, f));
    return () => { clearTimeout(timer); evs.forEach(([n, f]) => v.removeEventListener(n, f)); };
  }, []);

  // A seek lands a new decoded frame AFTER currentTime changes; without this
  // a scrub painted the previous frame and looked a step behind the finger.
  useEffect(() => {
    const v = videoRef.current;
    if (!v) return;
    const mark = () => {
      dirtyRef.current = true;
      // A scrub queues at most one seek at a time — the next target waits
      // for this one to land, so the decoder is never flooded.
      if (pendingSeek.current != null && !v.seeking) {
        const t = pendingSeek.current; pendingSeek.current = null; v.currentTime = t;
      } else if (!v.seeking) {
        targetRef.current = null;          // the video is where it was sent
        const sw = swapRef.current;
        swapRef.current = null;            // and a switch to the local copy is done
        if (sw && v.src === localUrl.current) edStat({ how: 'switch', ms: performance.now() - sw.at });
        if (sw && sw.resume && latest.current.playing && !latest.current.busy) v.play().catch(() => {});
      }
    };
    v.addEventListener('seeked', mark);
    v.addEventListener('loadeddata', mark);
    v.addEventListener('pause', mark);
    return () => { v.removeEventListener('seeked', mark); v.removeEventListener('loadeddata', mark); v.removeEventListener('pause', mark); };
  }, []);

  const onMeta = () => {
    const v = videoRef.current;
    if (!v || swapRef.current) return;     // the local copy: same video, keep the edit
    const settle = (d) => {
      setDur(d); setIn(0); setOut(d); setDims([v.videoWidth || 0, v.videoHeight || 0]);
      v.currentTime = 0; dirtyRef.current = true;
    };
    if (isFinite(v.duration) && v.duration > 0) { settle(v.duration); return; }
    // A WebM written by MediaRecorder carries NO duration in its header, so
    // the browser reports Infinity until it has scanned the file. Bailing here
    // (the first version did) leaves the editor with a 0s clip, a black canvas
    // and an empty export — and browser-recorded WebM is exactly the kind of
    // file a user uploads. Seeking far past the end forces the scan.
    const onSeek = () => {
      v.removeEventListener('timeupdate', onSeek);
      settle(isFinite(v.duration) && v.duration > 0 ? v.duration : 0);
    };
    v.addEventListener('timeupdate', onSeek);
    v.currentTime = 1e101;
  };

  // Filmstrip, once the length is known. CUT ON THE SERVER first (owner,
  // 2026-09-24: "the bottom bar on the clip editor is just a black screen"):
  // drawing it in the browser from a hidden, hardware-decoded video can give
  // black frames. The browser way is the fallback, for when the server cannot.
  useEffect(() => {
    if (!dur) return;
    let gone = false;
    const local = () => buildThumbs(clip.url, dur, t => { if (!gone) setThumbs(t); }, () => gone);
    fetch('/uploads/' + clip.id + '/thumbs').then(r => r.ok ? r.json() : null).then(d => {
      if (gone) return;
      const t = d && d.thumbs;
      if (t && t.length === THUMB_N && t.some(Boolean)) setThumbs(t);
      else local();
    }).catch(() => { if (!gone) local(); });
    return () => { gone = true; };
  }, [dur, clip.url, clip.id]);

  // The storyboard, once the length is known: a few sprite sheets, fetched
  // once and decoded in the background (src/uploads/storyboard.py).
  useEffect(() => {
    if (!dur) return;
    let gone = false;
    fetch('/uploads/' + clip.id + '/storyboard').then(r => r.ok ? r.json() : null).then(d => {
      if (gone || !d || !d.sheets || !d.sheets.length) return;
      const imgs = d.sheets.map(src => { const im = new Image(); im.decoding = 'async'; im.src = src; return im; });
      sbRef.current = { ...d, imgs };
    }).catch(() => {});
    return () => { gone = true; sbRef.current = null; };
  }, [dur, clip.id]);

  // The local copy, once the first frame is up (so it never delays that):
  // from the browser's store when it was opened before, else downloaded
  // (edFetchWhole) and kept. The server's copy keeps working meanwhile.
  useEffect(() => {
    if (!dur || localUrl.current) return;
    let gone = false;
    // Seeks first: a seek out or a bar held puts the download aside.
    const v = videoRef.current;
    const busy = () => !!v && (v.seeking || pendingSeek.current != null || dragging.current);
    let pct = 0;
    (async () => {
      const t0 = performance.now(), info = {};
      let blob = await edCacheGet(clip.id), how = blob ? 'store' : 'download';
      if (!blob && !gone) {
        setLocalPct(0);
        blob = await edFetchWhole(clip.url, p => { pct = p; if (!gone) setLocalPct(p); }, () => gone, busy, info)
          .catch(e => { info.why = String((e && e.message) || e).slice(0, 40); return null; });
        if (blob && !gone) { edMemPut(clip.id, blob, 'download'); edCachePut(clip.id, blob); }
      }
      const secs = (performance.now() - t0) / 1000;
      const stat = { how: blob ? how : (gone ? 'closed' : 'none'), why: info.why || '', secs, pct,
                     mb: blob ? blob.size / 1e6 : 0, rate: blob && how === 'download' ? blob.size / 1e6 / secs : 0,
                     held: (info.held || 0) / 1000, holds: info.holds || 0 };
      edStat(stat);
      if (gone) return;
      setLocalPct(null);
      if (!blob || localUrl.current) return;
      localBlob.current = blob; localUrl.current = URL.createObjectURL(blob);
    })();
    return () => { gone = true; };
  }, [dur, clip.id]);
  // The editor's own URL for it goes with the editor; the Blob stays kept.
  useEffect(() => () => { if (localUrl.current) URL.revokeObjectURL(localUrl.current); }, []);
  // A local copy the browser will not play: back to the server's copy, at
  // the same spot, and never try the local one again for this video.
  useEffect(() => {
    const v = videoRef.current;
    if (!v) return;
    const onErr = () => {
      const bad = localUrl.current;
      if (!bad || v.src !== bad) return;
      localUrl.current = null; localBlob.current = null;
      edCacheForget(clip.id);                // and do not keep a copy that will not play
      edStat({ how: 'play_error', why: 'media error ' + ((v.error && v.error.code) || '?') });
      const at = swapRef.current ? swapRef.current.t : (targetRef.current != null ? targetRef.current : 0);
      swapRef.current = { t: at, at: performance.now() };
      targetRef.current = at; pendingSeek.current = at;
      v.src = clip.url;
    };
    v.addEventListener('error', onErr);
    return () => v.removeEventListener('error', onErr);
  }, [clip.url]);

  const seek = (t, clampToCut) => {
    const v = videoRef.current;
    if (!v) return;
    const L = latest.current;
    let x = Math.max(0, Math.min(L.dur || 0, t));
    if (clampToCut) x = Math.max(L.inPt, Math.min(L.outPt, x));
    targetRef.current = x; dirtyRef.current = true;
    if (v.seeking || swapRef.current) pendingSeek.current = x;
    else { v.currentTime = x; seekAtRef.current = performance.now(); }
  };

  // The storyboard frame for time t, as a small canvas paintFrame can frame
  // like the video (it reads videoWidth/videoHeight), or null if not loaded.
  const sbFrame = (t) => {
    const sb = sbRef.current;
    if (!sb) return null;
    const idx = Math.max(0, Math.min(sb.count - 1, Math.floor(t * sb.fps + 1e-6)));
    const per = sb.cols * sb.rows, img = sb.imgs[Math.floor(idx / per)];
    if (!img || !img.complete || !img.naturalWidth) return null;
    let c = sbCanvas.current;
    if (!c) c = sbCanvas.current = document.createElement('canvas');
    if (c.width !== sb.tw || c.height !== sb.th) { c.width = sb.tw; c.height = sb.th; c.idx = -1; }
    if (c.idx !== idx) {
      const cell = idx % per;
      c.getContext('2d').drawImage(img, (cell % sb.cols) * sb.tw, Math.floor(cell / sb.cols) * sb.th,
                                   sb.tw, sb.th, 0, 0, sb.tw, sb.th);
      c.idx = idx; c.videoWidth = sb.tw; c.videoHeight = sb.th;
    }
    return c;
  };
  // Defined below `latest` is filled in, so added to it here: in the object
  // above it would be read before this line and be undefined.
  latest.current.sbFrame = sbFrame;

  // Where the playhead is: where it was sent while the video catches up
  // (a seek, or the switch to the local copy, when the element reads 0).
  const nowT = () => {
    const v = videoRef.current;
    return targetRef.current != null ? targetRef.current : (v ? v.currentTime : 0);
  };
  const pause = () => { const v = videoRef.current; if (v) v.pause(); setPlay(false); };
  const play = () => {
    const v = videoRef.current;
    if (!v) return;
    const L = latest.current, segs = L.segs;
    // A scrub's queued seek is overtaken by playing from here.
    if (targetRef.current != null && pendingSeek.current != null) v.currentTime = targetRef.current;
    pendingSeek.current = null; targetRef.current = null;
    // Carry on in the piece under the playhead, or play the edit from the
    // top: the hook when there is one, else the in-point (pickSeg).
    let i = pickSeg(segs, v.currentTime, segIndex(segs, phaseRef.current));
    if (i < 0) { i = 0; v.currentTime = segs[0].a; }
    phaseRef.current = segs[i].hook ? 'hook' : 'main';
    v.play().catch(() => {});
    if (L.fireSfx) L.fireSfx(i, v.currentTime);
    setPlay(true);
  };
  const togglePlay = () => { if (busy) return; latest.current.playing ? pause() : play(); };

  // ── The hook's controls ──
  // Drop the hook at what is on screen, a second early so the build-up is in
  // it (people press a beat after they see the moment). Playback carries on.
  const hookHere = () => {
    const v = videoRef.current, L = latest.current;
    if (!v || L.busy || !(L.dur >= HOOK_MIN)) return;
    setHook(h => {
      const len = Math.min(h ? h.len : 8, L.dur);
      return { start: Math.round(Math.max(0, Math.min(L.dur - len, nowT() - 1)) * 10) / 10, len };
    });
  };
  // Play the finished video from the top: the hook, then the cut.
  const playHook = () => {
    const v = videoRef.current, L = latest.current;
    if (!v || L.busy) return;
    phaseRef.current = L.segs[0].hook ? 'hook' : 'main';
    v.currentTime = L.segs[0].a;
    play();
  };
  const setHookLen = (n) => setHook(h => h
    ? { start: Math.max(0, Math.min(h.start, (latest.current.dur || n) - n)), len: n } : h);
  const clearHook = () => { setHook(null); phaseRef.current = 'main'; };

  const setInAt = (t) => {
    const L = latest.current;
    const x = Math.max(0, Math.min(t, L.outPt - 0.3));
    setIn(x); seek(x);
  };
  const setOutAt = (t) => {
    const L = latest.current;
    const x = Math.min(L.dur, Math.max(t, L.inPt + 0.3));
    setOut(x); seek(x);
  };
  const step = (secs) => { const v = videoRef.current; if (v) seek(v.currentTime + secs); };
  const resumeAfterDrag = useRef(false);
  const onDragState = (on) => {
    dragging.current = on;
    if (on && latest.current.playing) {
      // In Auto Edit, a scrub while watching goes back to playing when the
      // finger lifts: the user is looking for the moment, not editing.
      resumeAfterDrag.current = latest.current.tpl === 'auto';
      pause();
    } else if (!on && resumeAfterDrag.current) {
      resumeAfterDrag.current = false;
      play();
    }
  };

  // Keyboard: the shortcuts every cutting tool shares. Ignored while typing
  // in a field and while an export is running.
  useEffect(() => {
    const onKey = (e) => {
      const tag = (e.target && e.target.tagName) || '';
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
      const L = latest.current;
      if (e.key === 'Escape') { if (!L.busy) onClose(); return; }
      if (L.busy) return;
      const v = videoRef.current;
      if (e.key === ' ' || e.key === 'k') { e.preventDefault(); togglePlay(); }
      else if (e.key === 'ArrowLeft')  { e.preventDefault(); step(e.shiftKey ? -1 : -1 / 30); }
      else if (e.key === 'ArrowRight') { e.preventDefault(); step(e.shiftKey ? 1 : 1 / 30); }
      else if (e.key === 'i' || e.key === 'I') { if (v) setInAt(nowT()); }
      else if (e.key === 'o' || e.key === 'O') { if (v) setOutAt(nowT()); }
      else if (e.key === 'h' || e.key === 'H') hookHere();
      else if (e.key === 'Home') { e.preventDefault(); seek(L.inPt); }
      else if (e.key === 'End')  { e.preventDefault(); seek(L.outPt - 0.05); }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  useEffect(() => { if (rootRef.current) rootRef.current.focus(); }, []);

  const textRef = useRef(null);
  const wantText = useRef(false);
  const SETTERS = { ratio: setRatio, layout: setLayout, fill: setFill, zoom: setZoom, offX: setOffX, offY: setOffY,
                    capPos: setCapPos, capHi: setCapHi, capUpper: setCapUpper, capWord: setCapWord, capSize: setCapSize,
                    textPos: setTP, textSize: setTS,
                    transIn: setTransIn, transOut: setTransOut, textAnim: setTextAnim,
                    sfxIn: setSfxIn, sfxOut: setSfxOut };
  const applyTemplate = (t) => {
    if (busy) return;
    Object.keys(t.set).forEach(k => { if (SETTERS[k]) SETTERS[k](t.set[k]); });
    // Auto Edit uses the whole video, so the trim goes back to all of it.
    if (t.id === 'auto') { setIn(0); setOut(dur || 0); }
    setTpl(t.id);
    setTab(t.tab);
    setHint(true);
    // The hook template is nothing without its line, so land in the box.
    if (t.id === 'hook' && !text) wantText.current = true;
  };
  useEffect(() => {
    if (tab === 'text' && wantText.current && textRef.current) { textRef.current.focus(); wantText.current = false; }
  }, [tab]);
  useEffect(() => {
    let saved = null;
    try { saved = JSON.parse(localStorage.getItem(ED_STYLE_KEY) || 'null'); } catch (e) { saved = null; }
    if (!saved || typeof saved !== 'object' || saved.tpl === 'auto') return;
    ED_STYLE_KEYS.forEach(k => { if (k in saved && SETTERS[k]) SETTERS[k](saved[k]); });
    setTpl(saved.tpl || '');
    setUsedSaved(true);
  }, []);
  const rememberStyle = () => {
    const keep = { tpl, ratio, layout, fill, zoom, offX, offY, capPos, capHi, capUpper, capWord, capSize,
                   textPos, textSize, transIn, transOut, textAnim, sfxIn, sfxOut };
    try { localStorage.setItem(ED_STYLE_KEY, JSON.stringify(keep)); } catch (e) {}
  };
  const forgetStyle = () => {
    if (busy) return;
    Object.keys(ED_FRESH).forEach(k => { if (SETTERS[k]) SETTERS[k](ED_FRESH[k]); });
    setTpl('');
    setUsedSaved(false);
    try { localStorage.removeItem(ED_STYLE_KEY); } catch (e) {}
  };
  const toggleSafe = () => setSafe(v => {
    try { localStorage.setItem('hz_ed_safe', v ? '0' : '1'); } catch (e) {}
    return !v;
  });
  // A caption look is four knobs at once.
  const look = (CAP_LOOKS.find(L => L.set.capHi === capHi && L.set.capUpper === capUpper && L.set.capWord === capWord
                                   && Math.abs(L.set.capSize - capSize) < 0.003) || {}).id || '';
  const setLook = (L) => { if (!busy) Object.keys(L.set).forEach(k => SETTERS[k](L.set[k])); };
  // Fix words: the line changes on screen at once and is saved a moment
  // after typing stops, for every tab and for the export.
  const editCap = (i, value) => {
    if (!caps) return;
    const next = caps.map((c, j) => j === i ? retimeCue(c, value) : c);
    setCaps(next);
    clearTimeout(capSaveRef.current);
    capSaveRef.current = setTimeout(() => {
      fetch('/uploads/' + clip.id + '/captions', { method: 'PUT', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ texts: next.map(c => c.text), tab: ED_TAB_ID }) })
        .then(r => r.ok ? r.json() : r.json().then(d => { throw new Error(d.detail || 'Could not save that change.'); }))
        .then(() => setCapErr(''))
        .catch(e => setCapErr(e.message || 'Could not save that change.'));
    }, 700);
  };
  useEffect(() => () => clearTimeout(capSaveRef.current), []);

  // ── Framing by hand: drag the picture, wheel or pinch to zoom. ──
  const stageDown = (e) => {
    if (busy) return;
    const el = stageRef.current;
    try { el.setPointerCapture(e.pointerId); } catch (x) {}
    const p = pinch.current || (pinch.current = { pts: new Map() });
    p.pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
    p.startX = offX; p.startY = offY; p.startZoom = zoom;
    p.ox = e.clientX; p.oy = e.clientY;
    if (p.pts.size === 2) {
      const a = [...p.pts.values()];
      p.dist0 = Math.hypot(a[0].x - a[1].x, a[0].y - a[1].y) || 1;
    }
    setHint(false);
    e.preventDefault();
  };
  const stageMove = (e) => {
    const p = pinch.current;
    if (!p || !p.pts.has(e.pointerId)) return;
    p.pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
    const r = stageRef.current.getBoundingClientRect();
    if (p.pts.size >= 2) {
      const a = [...p.pts.values()];
      const d = Math.hypot(a[0].x - a[1].x, a[0].y - a[1].y) || 1;
      setZoom(Math.max(1, Math.min(4, +(p.startZoom * d / p.dist0).toFixed(3))));
      return;
    }
    // offX/offY are fractions of the OUTPUT frame, so a finger crossing a
    // tenth of the displayed picture moves it a tenth of the frame: a direct
    // 1:1 drag. The picture is the canvas bitmap letterboxed (object-fit)
    // inside the stage, so its on-screen size is derived, not read.
    const L = latest.current;
    const s = Math.min(r.width / L.outW, r.height / L.outH);
    const cw = Math.max(1, L.outW * s), ch = Math.max(1, L.outH * s);
    // In the split layout the drag moves the camera WINDOW over the source,
    // so the picture follows the finger the same way: dragging right shows
    // what is further right, which means the window's centre moves left by
    // the window's own share of the frame.
    const split = L.layout === 'split';
    const k = split ? -1 / Math.max(1, L.zoom) : 1;
    setOffX(Math.max(-0.5, Math.min(0.5, p.startX + (e.clientX - p.ox) / cw * k)));
    setOffY(Math.max(-0.5, Math.min(0.5, p.startY + (e.clientY - p.oy) / ch * k)));
  };
  const stageUp = (e) => {
    const p = pinch.current;
    if (!p) return;
    p.pts.delete(e.pointerId);
    try { stageRef.current.releasePointerCapture(e.pointerId); } catch (x) {}
    if (!p.pts.size) pinch.current = null;
    else { const a = [...p.pts.values()]; p.ox = a[0].x; p.oy = a[0].y; p.startX = offX; p.startY = offY; }
  };
  // Wheel zoom needs a non-passive listener to stop the page scrolling, and
  // React attaches wheel passively — so it is wired by hand.
  useEffect(() => {
    const el = stageRef.current;
    if (!el) return;
    const onWheel = (e) => {
      if (latest.current.busy) return;
      e.preventDefault();
      setZoom(z => Math.max(1, Math.min(4, +(z * (1 - Math.sign(e.deltaY) * 0.06)).toFixed(3))));
      setHint(false);
    };
    el.addEventListener('wheel', onWheel, { passive: false });
    return () => el.removeEventListener('wheel', onWheel);
  }, []);

  const download = (blob, ext) => {
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = (clip.filename || 'clip').replace(RE_EXT, '') + `-${ratio.replace(':', 'x')}.${ext}`;
    document.body.appendChild(a); a.click(); a.remove();
    // Revoke late: revoking immediately can cancel the download in some browsers.
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  };

  // The iPhone's Save video (see runExport). The share sheet has to open from
  // the tap itself, so nothing is awaited before navigator.share. Where the
  // sheet cannot take a file, the server's copy downloads instead, as a real
  // attachment; the blob download is the last resort, for a save that never
  // reached the server.
  const saveToPhone = async () => {
    if (!outFile) return;
    setErr('');
    let f = null;
    try { f = new File([outFile.blob], outFile.name, { type: outFile.blob.type || 'video/mp4' }); } catch (e) {}
    if (f && navigator.share && navigator.canShare && navigator.canShare({ files: [f] })) {
      try { await navigator.share({ files: [f] }); }
      catch (e) {
        if (!e || e.name !== 'AbortError')       // AbortError: they closed the sheet
          setErr('Could not open the share sheet' + (e && e.message ? ' (' + e.message + ')' : '') + '.');
      }
      return;
    }
    if (outFile.id) window.location.assign('/uploads/' + outFile.id + '/file?download=1');
    else download(outFile.blob, outFile.ext);
  };

  // Add to Scheduler: the one way an export reaches the queue. The render is
  // already on the server (outFile.id), so this sends its id and what it is.
  // The server announces schedule_added, which is what puts it in the queue
  // of every open tab; nothing is added to local state here.
  const addToScheduler = async () => {
    if (!outFile || !outFile.id || sched) return;
    setSched('adding'); setErr('');
    try {
      const r = await fetch('/publish/schedule', { method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ upload_id: outFile.id, caption: '', platforms: [], due_at: 0,
                               duration_s: outFile.secs, ratio: outFile.ratio, fmt: outFile.ext }) });
      if (!r.ok) throw new Error((await r.json().catch(()=>({}))).detail || 'the server refused it');
      setSched('added');
    } catch (e) {
      setSched('');
      setErr('Could not add it to your Scheduler' + (e && e.message ? ' (' + e.message + ')' : '') + '.');
    }
  };

  // Every wait in the export is time-boxed. The first version awaited a
  // 'seeked' that never came and an AudioContext.resume() that could stall,
  // and an export that hangs at 0% with a Cancel button is the worst outcome
  // this screen can produce.
  const waitFor = (target, ev, ms) => new Promise(res => {
    const h = () => { target.removeEventListener(ev, h); res(); };
    target.addEventListener(ev, h);
    setTimeout(h, ms);
  });

  // ── Export: MediaRecorder path ──
  // Records the canvas while the video plays, so it runs in real time.
  const exportRecorder = async () => {
    const v = videoRef.current, c = canvRef.current;
    const type = pickRecorderType();
    if (!type) throw new Error('This browser cannot export video. Try Chrome.');
    const hd = out.hd;
    // The preview canvas is sized to the stage, not to the export. Size it to
    // the real output HERE, synchronously, before captureStream — the paint
    // loop would do it on its next tick, but by then the capture track would
    // already be attached to the small surface, and resizing a canvas resets
    // it and invalidates that track. `busy` is already set, so the loop
    // leaves it alone from here on.
    if (c.width !== outW || c.height !== outH) { c.width = outW; c.height = outH; }
    if (v.readyState >= 2) paintFrame(c.getContext('2d'), v, opts());
    // 60 for an HD source: Twitch delivers 60 fps and the platforms take it.
    // What the encoder actually keeps is machine-dependent — this is the
    // ceiling, not a promise; the frame-accurate path is the promise.
    const stream = c.captureStream(hd ? 60 : 30);
    // The canvas gives picture only. Add the clip's own audio, or the export
    // is silent — which is exactly what it used to be.
    const g = audioGraph(v, clip.url);
    if (g) {
      try { await Promise.race([g.ctx.resume(), new Promise(r => setTimeout(r, 1000))]); } catch (e) {}
      const at = g.dest.stream.getAudioTracks()[0];
      if (at) stream.addTrack(at);
    }
    const chunks = [];
    // The budget is deliberately generous: a Twitch clip arrives at 6-8 Mbps
    // for 1080p60, and re-encoding the same picture in real time at less than
    // that is where the softness in "my export looks blurry" came from.
    // Real-time encoders spend what they are given; a 30s clip at 16 Mbps is
    // 60 MB, well inside the upload cap.
    const rec = new MediaRecorder(stream, { mimeType: type, videoBitsPerSecond: hd ? 16e6 : 10e6,
                                            audioBitsPerSecond: 160e3 });
    rec.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
    const finished = new Promise(res => { rec.onstop = res; });

    // The pieces of the edit (the hook, then the cut). The paint loop draws
    // the piece phaseRef names, so it is set before each one plays.
    const segs = latest.current.segs, total = Math.max(0.1, editLength(segs));
    phaseRef.current = segs[0].hook ? 'hook' : 'main';
    // Seek to the first piece's start. Assigning the CURRENT time fires no
    // 'seeked' event in most browsers, so waiting unconditionally would hang
    // forever on a clip whose playhead is already parked there.
    if (Math.abs(v.currentTime - segs[0].a) > 0.01) {
      v.currentTime = segs[0].a;
      await waitFor(v, 'seeked', 3000);
    }
    dirtyRef.current = true;

    rec.start(200);
    // Give the recorder a beat to latch onto the track before playback starts.
    // Without it a short trim can finish before the first timeslice is emitted
    // and the export lands empty — which is exactly how this failed the first
    // time it was driven.
    await new Promise(r => setTimeout(r, 150));

    let stalled = false;
    for (let k = 0; k < segs.length && !cancelRef.current && !stalled; k++) {
      const seg = segs[k], inPt = seg.a, outPt = seg.b;
      if (k > 0) {
        // Between pieces the recorder is PAUSED, so the seek to the next one is
        // not in the file: the hook ends and the cut starts on the next frame.
        try { rec.pause(); } catch (e) {}
        v.pause();
        phaseRef.current = seg.hook ? 'hook' : 'main';
        v.currentTime = inPt;
        await waitFor(v, 'seeked', 3000);
        dirtyRef.current = true;
        await new Promise(r => setTimeout(r, 80));   // the paint loop draws the new piece first
        try { rec.resume(); } catch (e) {}
      }
      await v.play().catch(() => {});
      // Sound effects into the recorded track, at this piece's offsets. Only
      // possible when the clip's audio graph exists — it is the graph's `dest`
      // the recorder is listening to. (The frame-accurate path renders them
      // offline and needs none of this.)
      if (g) scheduleSfx(g.ctx, g.sfx, sfxWithin(latest.current.sfx, segs, k), g.ctx.currentTime - (seg.at + v.currentTime - inPt));
      const span = Math.max(0.1, outPt - inPt);
      const started = Date.now();
      await new Promise(res => {
        const tick = () => {
          if (cancelRef.current) return res();
          // A minimum wall-clock floor guarantees at least one timeslice lands
          // even for a very short trim.
          const enough = Date.now() - started >= 400;
          if (enough && (v.currentTime >= outPt || v.ended)) return res();
          // Real time plus a margin: playback that has not reached the out
          // point well after it should have is stuck, not slow.
          if (Date.now() - started > span * 1000 + 6000) { stalled = true; return res(); }
          setPct(Math.min(99, ((seg.at + v.currentTime - inPt) / total) * 100));
          setTimeout(tick, 100);
        };
        tick();
      });
    }
    v.pause();
    // Flush whatever is buffered before stopping; some builds only emit the
    // tail on request.
    try { rec.requestData(); } catch {}
    await new Promise(r => setTimeout(r, 120));
    rec.stop();
    await Promise.race([finished, new Promise(r => setTimeout(r, 4000))]);
    if (stalled) throw new Error('Playback stalled during the export. Try again, or trim a shorter section.');
    return { blob: new Blob(chunks, { type }), ext: type.includes('mp4') ? 'mp4' : 'webm' };
  };

  // Which export this browser gets. Probed once per output size, async,
  // because isConfigSupported is; null until it answers, and null for good on
  // a browser without WebCodecs or a usable codec — then the recorder runs.
  const [faSup, setFaSup] = useState(null);
  useEffect(() => {
    let gone = false;
    frameAccurateSupport(outW, outH, out.hd ? 60 : 30).then(s => { if (!gone) setFaSup(s); }).catch(() => {});
    return () => { gone = true; };
  }, [outW, outH, out.hd]);

  const runExport = async () => {
    // Exporting while the preview is playing was the reliable way to hang the
    // old editor at 0%: two things driving the same element. Stop the preview
    // first, always.
    pause();
    setErr(''); setDone(''); setBusy(true); setPct(0); cancelRef.current = false;
    latest.current.busy = true;
    const v = videoRef.current;
    // Exporting should not blast the clip across the room — but it MUST still
    // record the sound. With the WebAudio graph in place those are different
    // knobs: turn the monitor down and the recorded track is untouched.
    // v.muted is the fallback for a source we cannot route (see canReadAudio),
    // where the export stays silent exactly as it was before.
    const g = audioGraph(v, clip.url);
    const wasMuted = v.muted;
    const wasGain = g ? g.monitor.gain.value : 0;
    if (g) g.monitor.gain.value = 0;
    else v.muted = true;
    try {
      // Frame-accurate WebCodecs export where the browser can do it (every
      // source frame, the bitrate asked for, no real-time race — see the
      // block comment on exportFrameAccurate); the MediaRecorder path is the
      // fallback, which produces a playable container on every browser.
      const c = canvRef.current;
      if (c.width !== outW || c.height !== outH) { c.width = outW; c.height = outH; }
      let result;
      if (faSup) {
        // Paint for an EXACT media time, not whatever currentTime reads on
        // this tick: the frame being encoded is the one rVFC just presented.
        // And for the piece it belongs to: the hook and the cut are painted
        // differently at their starts (segLook).
        const paintAt = (t, seg) => paintFrame(c.getContext('2d'), v,
          { ...opts(), t, caption: capOn ? activeCaption(caps, t) : null,
            ...segLook(seg, segs.length > 1, transIn, textAnim) });
        result = await exportFrameAccurate(faSup, {
          v, c, paint: paintAt, segs, outW, outH, fps: out.hd ? 60 : 30, hd: out.hd,
          srcUrl: localBlob.current || clip.url, onPct: setPct, cancel: cancelRef, sfx: latest.current.sfx });
      } else {
        result = await exportRecorder();
      }
      if (cancelRef.current || !result) { setDone(''); return; }
      const { blob, ext } = result;
      if (!blob.size) throw new Error('Export produced an empty file.');
      const name = (clip.filename || 'clip').replace(RE_EXT, '')
                   + '-' + ratio.replace(':', 'x') + '.' + ext;
      setOutFile({ blob, ext, name, ratio, secs: editSecs });
      setSched('');
      rememberStyle();
      // NOT ON AN iPHONE. A blob download clicked by script is unreliable
      // there: depending on the browser it is dropped, asks first, or takes
      // the tab to the file, and it would happen while the save below is
      // still uploading. The phone gets a Save video button instead
      // (saveToPhone): the share sheet, opened by a tap, where Save Video
      // puts the file in Photos.
      if (!IS_IOS) download(blob, ext);
      setPct(100);
      // The render goes to the server as well as to the downloads folder. Not
      // for our benefit — it is what lets the user's PHONE get the edited
      // clip, and what Add to Scheduler below sends on. A blob living in one
      // tab's memory is unreachable from the device that has the TikTok app
      // on it. It is saved to the Editor library and NOWHERE ELSE: nothing is
      // added to the Scheduler unless Add to Scheduler is pressed.
      const where = 'Editor library';
      setDone('Exported. Saving to your ' + where + '…');
      try {
        const fd = new FormData();
        fd.append('file', new File([blob], name, { type: blob.type || 'video/mp4' }));
        const ur = await fetch('/uploads?source=render', { method: 'POST', body: fd });
        if (!ur.ok) throw new Error((await ur.json().catch(()=>({}))).detail || 'save failed');
        const saved = await ur.json();
        // The server's copy is Save video's fallback on a phone whose share
        // sheet cannot take a file.
        setOutFile(f => (f && f.blob === blob) ? { ...f, id: saved.id } : f);
        setDone('Exported and saved to your Editor library.'
                + (IS_IOS ? ' Tap Save video to keep it on this phone.' : ''));
      } catch (e) {
        // The user still HAS the file: in their downloads, or on an iPhone
        // behind Save video. Say what did and did not happen rather than
        // reporting a failed export.
        setDone('');
        setErr((IS_IOS ? 'Exported' : 'Exported to your downloads') + ', but saving it to the ' + where + ' failed'
               + (e && e.message ? ' (' + e.message + ')' : '') + '.'
               + (IS_IOS ? ' Tap Save video to keep it.' : ''));
      }
      if (onExported) onExported(blob, ext);
    } catch (e) {
      setErr(e && e.message ? e.message : 'Export failed.');
    } finally {
      if (g) g.monitor.gain.value = wasGain;
      else v.muted = wasMuted;
      setBusy(false); setPlay(false);
      latest.current.busy = false;
      dirtyRef.current = true;
      phaseRef.current = 'main';
      seek(latest.current.inPt);
    }
  };

  const clipSecs = Math.max(0, outPt - inPt);
  // The finished video's length: the cut plus the hook in front of it.
  const editSecs = clipSecs + (hw ? hw.len : 0);
  const recType = pickRecorderType();
  // Frame-accurate where the browser can, the recorder where it cannot; the
  // button is live if either path exists.
  const canExport = (!!faSup || !!recType) && dur > 0;
  const eta = Math.max(1, Math.round(editSecs));
  const fmtOut = faSup ? (faSup.ext === 'mp4' ? 'MP4' : 'WebM') : (recType.includes('mp4') ? 'MP4' : 'WebM');
  const framed = zoom !== 1 || offX !== 0 || offY !== 0;
  const shape = RATIOS.find(r => r[0] === ratio) || RATIOS[0];

  const TABS = [['trim', 'Shape & length'], ['frame', 'Framing'], ['text', 'Title style'], ['fx', 'Effects']];
  if (captionsOn) TABS.push(['captions', 'Caption style']);

  return (
    <div className="ed-bg" onMouseDown={e => { if (e.target === e.currentTarget && !busy) onClose(); }}>
      <div className="ed glass" ref={rootRef} tabIndex={-1}>
        <div className="ed-head">
          <span className="ed-ico"><Icon name="film" size={18}/></span>
          <div className="ed-title">
            <h3>{clip.filename || 'Edit clip'}</h3>
            <div className="ed-sub">
              {dur ? edTime(dur) : '…'}{srcDims[1] ? ' · ' + srcDims[0] + '×' + srcDims[1] : ''}
            </div>
          </div>
          <button className="ed-x" onClick={onClose} disabled={busy} aria-label="Close editor"><Icon name="x" size={16}/></button>
        </div>

        <div className="ed-body">
          <div className="ed-main">
            <div className={'ed-stage' + (busy ? ' busy' : '')} ref={stageRef}
              style={{aspectRatio: ratio.replace(':', ' / ')}}
              onPointerDown={stageDown} onPointerMove={stageMove} onPointerUp={stageUp} onPointerCancel={stageUp}>
              {/* No width/height here: React rewriting them on a shape change
                  cleared the canvas before the paint loop could keep the
                  picture (the black stage on a big video). The loop sizes it. */}
              <canvas ref={canvRef}/>
              {!dur && <div className="ed-loading"><span/>Loading clip…</div>}
              {dur > 0 && waiting && !busy && <div className="ed-loading wait"><b><span/>Loading the video…</b></div>}
              {dur > 0 && hint && !busy &&
                <div className="ed-hint">{layout === 'split' ? 'Drag to move the camera window · scroll or pinch to tighten it' : 'Drag to reposition · scroll or pinch to zoom'}</div>}
              {busy && <div className="ed-hint on">Rendering {Math.round(pct)}%</div>}
              {safe && ratio === '9:16' && dur > 0 && !busy && <div className="ed-safe" aria-hidden="true">
                <i className="t"/><i className="r"/><i className="b"/><span>App buttons</span>
              </div>}
            </div>

            <video ref={videoRef} src={startSrc} onLoadedMetadata={onMeta} playsInline preload="auto"
              crossOrigin="anonymous" style={{display:'none'}}/>

            <div className="ed-strip">
            <div className="ed-transport">
              <button className={'ed-play' + (playing ? ' on' : '')} onClick={togglePlay} disabled={busy || !dur}
                aria-label={playing ? 'Pause' : 'Play'} title="Space">
                {playing ? <span className="ed-pause"/> : <Icon name="play" size={16}/>}
              </button>
              <button className="ed-step" onClick={()=>step(-1/30)} disabled={busy || !dur} title="Back one frame (←)">‹</button>
              <button className="ed-step" onClick={()=>step(1/30)} disabled={busy || !dur} title="Forward one frame (→)">›</button>
              <span className="ed-clock"><b ref={clockRef}>{edTime(0)}</b><span className="dim"> / {edTime(dur)}</span></span>
              {localPct != null && <span className="ed-dl" title="The video is downloading once in the background. When it finishes, moving the playhead, the trim handles or the hook shows the frame straight away.">
                <i/>Instant editing{localPct > 0 ? ' in a moment · ' + localPct + '%' : ' in a moment'}</span>}
              {ratio === '9:16' && <button className={'ed-mark ed-safe-t' + (safe ? ' on' : '')} onClick={toggleSafe}
                aria-pressed={safe} title="Shade where TikTok, Reels and Shorts put their buttons. Not part of the export.">
                {safe ? 'Hide app buttons' : 'Show app buttons'}</button>}
              {tpl !== 'auto' && <span className="ed-cut">
                <button className="ed-mark" onClick={()=>setInAt(nowT())} disabled={busy || !dur} title="Set start here (I)">Set start</button>
                <button className="ed-mark" onClick={()=>setOutAt(nowT())} disabled={busy || !dur} title="Set end here (O)">Set end</button>
              </span>}
            </div>

            <EdTimeline dur={dur} inPt={inPt} outPt={outPt} thumbs={thumbs} headRef={headRef}
              disabled={busy || !!(aeJob && aeJob.status === 'rendering' && tpl === 'auto')}
              onIn={setInAt} onOut={setOutAt} onSeek={t=>seek(t)} onDragState={onDragState}
              whole={tpl === 'auto'}
              hook={hw ? {start: hw.start, len: hw.len} : null}
              hookOn={dur >= HOOK_MIN}
              onHookAt={(s0, len)=>setHook({start: Math.round(s0 * 10) / 10, len})}
              onHook={s0=>setHook(h=>h ? {...h, start: Math.round(s0 * 10) / 10} : h)}
              onHookLen={n=>setHook(h=>h ? {...h, len: Math.round(n * 2) / 2} : h)}
              onHookDone={playHook}/>

            {tpl === 'auto'
              ? <div className="ed-tlinfo">
                  <span><i>Whole clip</i> {edTime(dur)}</span>
                  <span className="mid">{hw ? 'Opens on the hook' : 'Edited automatically'}</span>
                </div>
              : <div className="ed-tlinfo">
                  <span><i>Start</i> {edTime(inPt)}</span>
                  <span className="mid"><i>Cut</i> {clipSecs.toFixed(1)}s{hw ? ' + ' + hw.len.toFixed(1) + 's hook' : ''}</span>
                  <span><i>End</i> {edTime(outPt)}</span>
                </div>}
            </div>
          </div>

          <div className="ed-side">
            {/* Three things a user does, in the order they do them, always in
                view: pick a style, type a title, add captions. Everything
                else is behind "More options" (owner, 2026-09-16: "still a
                little too confusing, make it even simpler"). */}
            <div className="ed-tpls">
              <div className="ed-sec-t">Style{usedSaved && tpl !== 'auto' &&
                <span className="ed-saved">Your last style <button onClick={forgetStyle} disabled={busy}>Start fresh</button></span>}</div>
              {autoEditOn && TEMPLATES.filter(t => t.server).map(t => (
                <button key={t.id} className={'ed-tpl ed-tpl-feat' + (tpl === t.id ? ' on' : '')} disabled={busy}
                  onClick={() => applyTemplate(t)} title={t.desc}>
                  <span className="ed-feat-ic" aria-hidden="true"><Icon name="sparkles" size={18}/></span>
                  <span className="ed-feat-tx">
                    <span className="ed-tpl-n">{t.name}<span className="ed-feat-new">New</span></span>
                    <span className="ed-feat-d">One click, fully automatic: your Auto Edit template, with captions.</span>
                  </span>
                </button>
              ))}
              <div className="ed-tpl-row">
                {TEMPLATES.filter(t => !t.server).map(t => (
                  <button key={t.id} className={'ed-tpl' + (tpl === t.id ? ' on' : '')} disabled={busy}
                    onClick={() => applyTemplate(t)} title={t.desc}>
                    <span className={'ed-tpl-ic ' + t.id} aria-hidden="true"><i/><b/></span>
                    <span className="ed-tpl-n">{t.name}</span>
                  </button>
                ))}
              </div>
            </div>

            {/* THE HOOK (owner, 2026-12-08): a few seconds from anywhere in
                the clip, played FIRST to grab attention, then the clip.
                Every style has it, Auto Edit included. Watch, press Hook
                here at the moment, check it with Play hook; the pink box on
                the timeline moves it and its right edge sets the length. */}
            <div className="ed-quick">
              <div className="ed-sec-t">Hook</div>
              {!hw && dur >= HOOK_MIN && <div className="ed-note">
                Open on the best moment. Press <b>Hook here</b> when it happens.
              </div>}
              {dur > 0 && dur < HOOK_MIN && <div className="ed-note">This clip is too short for a hook.</div>}
              <div className="ed-row">
                <button className="rd-btn sm ed-wide" disabled={busy || !(dur >= HOOK_MIN)}
                  onClick={hookHere} title="Hook here (H)">
                  <Icon name="zap" size={13}/>&nbsp;{hw ? 'Move hook here' : 'Hook here'}
                </button>
                {hw && <button className="rd-btn sm ed-wide" disabled={busy} onClick={playHook}>
                  <Icon name="play" size={13}/>&nbsp;Play hook
                </button>}
              </div>
              {hw && <>
                <div className="ed-row">
                  <span className="ed-note" style={{flex:1,fontVariantNumeric:'tabular-nums'}}>
                    {edTime(hw.start)} – {edTime(hw.end)} plays first
                  </span>
                  <button className="rd-btn sm" disabled={busy} onClick={clearHook}>Remove</button>
                </div>
                <div className="ed-seg ed-seg-sm">
                  {HOOK_LENS.filter(n => n <= dur).map(n => (
                    <button key={n} className={Math.abs(hw.len - n) < 0.05 ? 'on' : ''} disabled={busy}
                      onClick={()=>setHookLen(n)}>{n}s</button>
                  ))}
                </div>
                <div className="ed-note">Drag the pink block to move it; its right edge sets the length.</div>
              </>}
            </div>

            {tpl === 'auto' ? <AutoEditSide/> : <>
            <div className="ed-quick">
              <div className="ed-sec-t">Title</div>
              <textarea className="ed-in" rows="2" value={text} disabled={busy} ref={textRef}
                placeholder={tpl==='hook' ? 'Your hook, e.g. HE ACTUALLY DID IT' : 'Optional. Shows on the clip.'} maxLength={120}
                onChange={e=>setText(e.target.value)}/>
              {text && <div className="ed-seg ed-seg-sm">
                {['top','middle','bottom'].map(p=>(
                  <button key={p} className={textPos===p?'on':''} disabled={busy}
                    onClick={()=>setTP(p)}>{p}</button>
                ))}
              </div>}
            </div>

            {captionsOn && <div className="ed-quick">
              <div className="ed-sec-t">Captions</div>
              <LanguagePicker me={me}/>
              {!caps && !capJob &&
                <button className="rd-btn sm ed-wide" onClick={makeCaptions} disabled={busy}>
                  <Icon name="sparkles" size={13}/>&nbsp;Add captions
                </button>}
              {capJob && <>
                <div className="ed-prog"><i style={{transform:'scaleX(' + ((capJob.pct||0)/100) + ')'}}/></div>
                <div className="ed-note">Listening to the clip… {capJob.pct||0}%</div>
              </>}
              {caps && !capJob &&
                <div className="ed-row">
                  <button className={'rd-btn sm ed-wide'+(capOn?' on':'')} disabled={busy}
                    onClick={()=>setCapOn(v=>!v)} aria-pressed={capOn}>
                    {caps.length ? (capOn ? 'Captions on · ' + caps.length + ' lines' : 'Captions off') : 'No speech found'}
                  </button>
                  <button className="rd-btn sm" onClick={makeCaptions} disabled={busy} title="Listen again">↻</button>
                </div>}
              {caps && !capJob && capLang && capLang !== accountLang &&
                <div className="ed-note">These captions are in {langName(me, capLang)}. Press ↻ to make them in {langName(me, accountLang)}.</div>}
              {capErr && <div className="ed-warn">{capErr}</div>}
              {caps && !capJob && capOn && caps.length > 0 && <>
                <div className="ed-looks" role="radiogroup" aria-label="Caption look">
                  {CAP_LOOKS.map(L => (
                    <button key={L.id} role="radio" aria-checked={look === L.id} disabled={busy}
                      className={'ed-look ' + L.id + (look === L.id ? ' on' : '')} onClick={() => setLook(L)}>
                      <span className="ed-look-s"><em>{L.set.capUpper ? 'WOW' : 'Wow'}</em></span>
                      <span className="ed-look-n">{L.name}</span>
                    </button>
                  ))}
                </div>
                <button className={'rd-btn sm ed-wide' + (fixWords ? ' on' : '')} disabled={busy}
                  onClick={() => setFixWords(v => !v)} aria-expanded={fixWords}>
                  {fixWords ? 'Done fixing words' : 'Fix words'}
                </button>
                {fixWords && <div className="ed-fix">
                  {caps.map((c, i) => (
                    <label key={i} className="ed-fix-r">
                      <span>{edTime(c.start)}</span>
                      <input className="ed-in" value={c.text} maxLength={200} disabled={busy}
                        onFocus={() => seek(c.start)} onChange={e => editCap(i, e.target.value)}/>
                    </label>
                  ))}
                  <div className="ed-note">Saved as you type, for this clip's exports.</div>
                </div>}
              </>}
            </div>}

            {/* ── More options: the accordion, one section open at a time.
                   `tab` is the open section (a template opens the one it
                   cares about, so expanding this lands on it). TABS is the
                   section list; caption style joins it only when the
                   feature is on. */}
            <button className={'ed-more' + (showMore ? ' open' : '')} onClick={()=>setShowMore(v=>!v)}
              aria-expanded={showMore}>
              <span className="ed-sec-l">More options</span>
              <span className="ed-sec-s">{showMore ? '' : 'shape, framing, effects' + (captionsOn ? ', caption style' : '')}</span>
              <span className="ed-sec-c" aria-hidden="true">›</span>
            </button>
            {showMore && <div className="ed-panel" role="tablist">
              {TABS.map(([k,l])=>{
                const open = tab === k;
                const sums = {
                  trim: shape[2] + ' ' + ratio + ' · ' + ((inPt===0 && outPt===dur) ? 'whole clip' : clipSecs.toFixed(1) + 's'),
                  frame: (layout==='split' ? 'Cam + game' : (fill==='crop' ? 'Crop' : 'Blur')) + ' · ' + zoom.toFixed(1) + '×',
                  text: text ? '“' + text.slice(0, 22) + (text.length > 22 ? '…' : '') + '” · ' + textPos : 'None',
                  fx: (transIn==='none' && transOut==='none' ? 'No transitions' : [transIn!=='none' ? transIn + ' in' : '', transOut!=='none' ? transOut + ' out' : ''].filter(Boolean).join(', '))
                      + ' · ' + ((sfxIn!=='none' || sfxOut!=='none') ? 'sound on' : 'no sound'),
                  captions: caps ? (capOn ? caps.length + ' lines · ' + capPos : 'Off') : (capJob ? 'Transcribing…' : 'Not generated'),
                };
                return (
                  <div key={k} className={'ed-sec' + (open ? ' open' : '')}>
                    <button className="ed-sec-h" role="tab" aria-selected={open} aria-expanded={open}
                      onClick={()=>setTab(open ? '' : k)}>
                      <span className="ed-sec-l">{l}</span>
                      <span className="ed-sec-s">{sums[k]}</span>
                      <span className="ed-sec-c" aria-hidden="true">›</span>
                    </button>
                    {open && <div className="ed-sec-b">

              {k==='trim' && <>
                <div className="ed-grp">
                  <label>Shape</label>
                  <div className="ed-seg">
                    {RATIOS.map(([kk,,name])=>(
                      <button key={kk} className={ratio===kk?'on':''} disabled={busy}
                        onClick={()=>setRatio(kk)}>{name}<br/><small>{kk}</small></button>
                    ))}
                  </div>
                </div>
                <div className="ed-grp">
                  <label>Length</label>
                  <div className="ed-note">
                    Drag the handles under the video, or park the playhead and press
                    <kbd>I</kbd> for start, <kbd>O</kbd> for end.
                  </div>
                  <div className="ed-row">
                    <button className="rd-btn sm" disabled={busy||!dur||(inPt===0&&outPt===dur)}
                      onClick={()=>{setIn(0);setOut(dur);seek(0);}}>Use the whole clip</button>
                  </div>
                </div>
              </>}

              {k==='frame' && <>
                <div className="ed-grp">
                  <label>Layout</label>
                  <div className="ed-seg">
                    <button className={layout==='single'?'on':''} disabled={busy}
                      onClick={()=>setLayout('single')}>Single<br/><small>one picture</small></button>
                    <button className={layout==='split'?'on':''} disabled={busy}
                      onClick={()=>{setLayout('split'); if(zoom<1.5) setZoom(2.4);}}>Cam + game<br/><small>facecam on top</small></button>
                  </div>
                  {layout==='split' && <div className="ed-note">
                    Drag the preview to put the top window on the camera; zoom to tighten it.
                  </div>}
                </div>
                {layout==='single' && <div className="ed-grp">
                  <label>Fill</label>
                  <div className="ed-seg">
                    <button className={fill==='crop'?'on':''} disabled={busy}
                      onClick={()=>setFill('crop')}>Crop<br/><small>fills the frame</small></button>
                    <button className={fill==='blur'?'on':''} disabled={busy}
                      onClick={()=>setFill('blur')}>Blur<br/><small>keeps it all</small></button>
                  </div>
                </div>}
                <div className="ed-grp">
                  <label>{layout==='split' ? 'Camera window' : 'Zoom'}</label>
                  <div className="ed-row">
                    <input type="range" min="1" max="4" step="0.01" value={zoom} disabled={busy}
                      onChange={e=>setZoom(+e.target.value)}/>
                    <span className="ed-num">{zoom.toFixed(2)}×</span>
                  </div>
                  <div className="ed-note">Drag the preview to move the picture. Scroll or pinch to zoom.</div>
                </div>
                <div className="ed-grp">
                  <div className="ed-row">
                    <span className="ed-num" style={{textAlign:'left',minWidth:16}}>X</span>
                    <input type="range" min="-0.5" max="0.5" step="0.01" value={offX} disabled={busy}
                      onChange={e=>setOffX(+e.target.value)}/>
                  </div>
                  <div className="ed-row">
                    <span className="ed-num" style={{textAlign:'left',minWidth:16}}>Y</span>
                    <input type="range" min="-0.5" max="0.5" step="0.01" value={offY} disabled={busy}
                      onChange={e=>setOffY(+e.target.value)}/>
                  </div>
                  <button className="rd-btn sm" disabled={busy||!framed}
                    onClick={()=>{setZoom(1);setOffX(0);setOffY(0);}}>Reset framing</button>
                </div>
              </>}

              {k==='text' && <div className="ed-grp">
                {!text && <div className="ed-note">Type the title in the Title box above; this is how it looks.</div>}
                <div className="ed-row">
                  <span className="ed-num" style={{textAlign:'left',minWidth:32}}>Size</span>
                  <input type="range" min="0.04" max="0.14" step="0.005" value={textSize} disabled={busy}
                    onChange={e=>setTS(+e.target.value)}/>
                </div>
                <div className="ed-row">
                  <button className={'rd-btn sm'+(textAnim?' on':'')} disabled={busy}
                    onClick={()=>setTextAnim(v=>!v)} style={{flex:1}}>
                    {textAnim ? 'Title rises in' : 'Title static'}
                  </button>
                </div>
                <div className="ed-note">Up to three lines, burned into the export.</div>
              </div>}

              {k==='fx' && <div className="ed-grp">
                <label>Transitions</label>
                <div className="ed-row">
                  <span className="ed-num" style={{textAlign:'left',minWidth:32}}>In</span>
                  <div className="ed-seg" style={{flex:1}}>
                    {[['none','None'],['fade','Fade'],['zoom','Zoom']].map(([kk,l2])=>(
                      <button key={kk} className={transIn===kk?'on':''} disabled={busy} onClick={()=>setTransIn(kk)}>{l2}</button>
                    ))}
                  </div>
                </div>
                <div className="ed-row">
                  <span className="ed-num" style={{textAlign:'left',minWidth:32}}>Out</span>
                  <div className="ed-seg" style={{flex:1}}>
                    {[['none','None'],['fade','Fade']].map(([kk,l2])=>(
                      <button key={kk} className={transOut===kk?'on':''} disabled={busy} onClick={()=>setTransOut(kk)}>{l2}</button>
                    ))}
                  </div>
                </div>
                <label style={{marginTop:8}}>Sound</label>
                <div className="ed-row">
                  <span className="ed-num" style={{textAlign:'left',minWidth:32}}>Start</span>
                  <select className="ed-in" value={sfxIn} disabled={busy} onChange={e=>setSfxIn(e.target.value)}>
                    {SFX_KINDS.map(([kk,l2])=><option key={kk} value={kk}>{l2}</option>)}
                  </select>
                </div>
                <div className="ed-row">
                  <span className="ed-num" style={{textAlign:'left',minWidth:32}}>End</span>
                  <select className="ed-in" value={sfxOut} disabled={busy} onChange={e=>setSfxOut(e.target.value)}>
                    {SFX_KINDS.map(([kk,l2])=><option key={kk} value={kk}>{l2}</option>)}
                  </select>
                </div>
                <div className="ed-row">
                  <span className="ed-num" style={{textAlign:'left',minWidth:32}}>Vol</span>
                  <input type="range" min="0" max="1" step="0.05" value={sfxGain} disabled={busy}
                    onChange={e=>setSfxGain(+e.target.value)}/>
                </div>
                <div className="ed-note">Press play to hear them. The export carries exactly what you hear.</div>
              </div>}

              {k==='captions' && captionsOn && <div className="ed-grp">
                {!caps && <div className="ed-note">Press Add captions above first; the style lives here.</div>}
                {caps && !capJob && <>
                  <div className="ed-seg">
                    {[['top','Top'],['middle','Middle'],['bottom','Bottom'],['low','Low']].map(([kk,l2])=>(
                      <button key={kk} className={capPos===kk?'on':''} disabled={busy}
                        onClick={()=>setCapPos(kk)}>{l2}</button>
                    ))}
                  </div>
                  <div className="ed-row">
                    <span className="ed-num" style={{textAlign:'left',minWidth:32}}>Size</span>
                    <input type="range" min="0.035" max="0.09" step="0.005" value={capSize}
                      disabled={busy} onChange={e=>setCapSize(+e.target.value)}/>
                  </div>
                  <div className="ed-seg">
                    <button className={!capHi?'on':''} disabled={busy} onClick={()=>setCapHi(false)}>Outline</button>
                    <button className={capHi?'on':''} disabled={busy} onClick={()=>setCapHi(true)}>Boxed</button>
                  </div>
                  <div className="ed-row">
                    <button className={'rd-btn sm'+(capUpper?' on':'')} disabled={busy}
                      onClick={()=>setCapUpper(v=>!v)} style={{flex:1}}>
                      {capUpper ? 'ALL CAPS' : 'Sentence case'}
                    </button>
                    {caps.some(c=>c.words&&c.words.length) &&
                      <button className={'rd-btn sm'+(capWord?' on':'')} disabled={busy}
                        onClick={()=>setCapWord(v=>!v)} style={{flex:1}}>
                        {capWord ? 'Word pop on' : 'Word pop off'}
                      </button>}
                  </div>
                  <div className="ed-note">
                    Boxed reads on busy gameplay. "Low" sits where TikTok and Reels draw their buttons.
                  </div>
                </>}
                {capErr && <div className="ed-warn">{capErr}</div>}
              </div>}

                    </div>}
                  </div>
                );
              })}
            </div>}
            </>}

          </div>
        </div>
        <div className="ed-foot">
          {tpl === 'auto' ? (()=>{
            const rendering = !!(aeJob && aeJob.status === 'rendering');
            // The server's join overlaps the hook and the clip by half a second.
            const secs = Math.min(dur || 0, 170) + (hw ? hw.len - 0.5 : 0);
            return <>
              <button className="rd-btn grad ed-export" onClick={makeAutoEdit} disabled={rendering || !dur}>
                <Icon name="sparkles" size={14}/>&nbsp;{rendering ? 'Rendering…' : 'Make auto-edit · 9:16 · ' + secs.toFixed(1) + 's'}
              </button>
              {!rendering && !aeErr && (!aeJob || aeJob.status !== 'failed') &&
                <div className="ed-note">Made on our server from the whole video{hw ? ', opening on your hook' : ''} — a few minutes. It lands in your library; nothing is posted.</div>}
              {rendering && <div className="ed-note">Rendering on the server{aeJob.stage && AE_STAGE[aeJob.stage] ? ' (' + AE_STAGE[aeJob.stage] + ')' : ''}, started {new Date((aeJob.at || Date.now()/1000) * 1000).toLocaleTimeString()}. You can close this; the Editor list shows how it is going, and it lands there on its own.</div>}
              {aeErr && <div className="ed-warn">{aeErr}</div>}
              {aeJob && aeJob.status === 'failed' && <div className="ed-warn">{aeJob.error || 'That render failed.'}</div>}
              {aeJob && aeJob.status === 'ready' && aeJob.result && <div className="ed-row" style={{alignItems:'flex-start'}}>
                <video key={aeJob.result.id} src={'/uploads/' + aeJob.result.id + '/file'} controls playsInline preload="metadata"
                  style={{width:96,aspectRatio:'9/16',background:'#000',borderRadius:6}}/>
                <div style={{flex:1}}>
                  <div className="ed-note ok">Your auto-edit is ready — {aeJob.seconds}s{aeJob.captions ? ', ' + aeJob.captions + ' captions' : ''}. It is in your library.</div>
                  {aeJob.note && <div className="ed-note">{aeJob.note}</div>}
                  <a className="rd-btn sm" href={'/uploads/' + aeJob.result.id + '/file?download=1'} download
                    style={{textDecoration:'none',display:'inline-flex',marginTop:8}}><Icon name="download" size={13}/>&nbsp;Download</a>
                </div>
              </div>}
            </>;
          })() : <>
          {busy && <div className="ed-grp">
            <div className="ed-prog"><i style={{transform:'scaleX(' + (pct/100) + ')'}}/></div>
            <div className="ed-row">
              <span className="ed-note" style={{flex:1}}>Rendering {edTime(Math.min(editSecs, editSecs*pct/100))} of {edTime(editSecs)}</span>
              <button className="rd-btn sm danger" onClick={()=>{cancelRef.current=true;}}>Cancel</button>
            </div>
          </div>}

          {!busy && <button className="rd-btn grad ed-export" onClick={runExport} disabled={!canExport}>
            <Icon name="download" size={14}/>&nbsp;Export · {shape[2]} {ratio} · {editSecs.toFixed(1)}s
          </button>}

          {!canExport && dur > 0 &&
            <div className="ed-warn">This browser can't export video. Use Chrome, Edge or Safari.</div>}
          {canExport && !busy && !done && !err &&
            <div className="ed-note">{outW}×{outH} {fmtOut} · about {eta}s on your machine. Keep this tab open.</div>}
          {done && <div className="ed-note ok">{done}</div>}
          {err && <div className="ed-warn">{err}</div>}
          {outFile && !busy && <div className="ed-row">
            {IS_IOS
              ? <button className="rd-btn sm grad" onClick={saveToPhone}><Icon name="download" size={13}/>&nbsp;Save video</button>
              : <button className="rd-btn sm" onClick={()=>download(outFile.blob, outFile.ext)}>Download again</button>}
            {/* Posting lives in the Scheduler, and an export goes there only
                when this is pressed. Until the save to the server has
                finished there is nothing to send, so it waits. */}
            {schedulerOn && (sched === 'added'
              ? (onOpenScheduler
                  ? <button className="rd-btn sm" onClick={() => { onClose(); onOpenScheduler(); }}>In your Scheduler. Open it</button>
                  : <span className="ed-note">Added to your Scheduler.</span>)
              : <button className="rd-btn sm" disabled={!outFile.id || sched === 'adding'} onClick={addToScheduler}
                  title={!outFile.id ? 'Still saving the video' : 'Put this video in your Scheduler to caption and post'}>
                  {sched === 'adding' ? 'Adding…' : 'Add to Scheduler'}</button>)}
          </div>}
          </>}
        </div>
      </div>
    </div>
  );
}


/* ── Scheduler ────────────────────────────────────────────────────────────────
   One row of account chips, a tray of exports with no time yet, a month
   calendar, the selected day as a list, and a drawer for one clip. The
   calendar IS the schedule: drag a clip onto a day (it keeps its time of day,
   or gets 6 PM), open it to set the exact time, caption and platforms.

   It POSTS (2026-09-15): an account connected in the chip row is posted to by
   the server at the clip's time (src/publish/poster.py), and the drawer shows
   each platform's outcome as it happens. A platform that is NOT connected
   still gets the reminder + share path. The drawer says which is which — the
   "Auto" tag on a platform chip — because a queue that looks manual where it
   is not posts something the user did not expect. */
/* ── Review prompt ────────────────────────────────────────────────────────────
   Appears after 25 approved clips. Three things it must get right:

   1. "Not now" and "don't ask again" are REAL. A prompt that comes back after
      someone declined is the fastest way to make people resent the product.
   2. Publishing is opt-in and separate from rating. Someone giving 5 stars has
      not agreed to appear on a marketing page under their own name. It is
      asked as a CHOICE of two send buttons (owner, 2026-12-26: "why do they
      have to tick the box no one has ticked it yet"): the box was small,
      unticked and worded like a warning, so nobody ever ticked it. Either
      button is an answer; neither is chosen for them.
   3. It never asks for sentiment first. Showing this only to happy users is
      review gating — prohibited by Google and Trustpilot, and Trustpilot pulls
      profiles over it. Everyone at 25 clips gets the same prompt. */
// ASKED AFTERWARDS (owner, 2026-12-26). Somebody sent a review privately and
// the owner would like to show it: /admin asks, and this is the question, with
// their own stars and words in front of them. Yes is their consent (and the
// name on it is theirs to choose); no keeps it private for good and it is
// never asked again. Closing the card is not an answer: it is there the next
// time. /me.review_publish_ask is the state; the event of the same name and
// refetchAll keep every tab in step.
function ReviewPublishAsk({ ask, onDone, onClose }) {
  const [name, setName] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr]   = useState('');
  const send = async (yes) => {
    setBusy(true); setErr('');
    try {
      const r = await fetch('/reviews/consent', {method:'POST', headers:{'Content-Type':'application/json'},
        body: JSON.stringify({id: ask.id, yes, display_name: yes ? name : ''})});
      if(!r.ok){ let d='Could not send that'; try{ d=(await r.json()).detail||d; }catch{}
        setErr(d); setBusy(false); return; }
    } catch { setErr('Could not reach the server'); setBusy(false); return; }
    setBusy(false); onDone(yes);
  };
  return (
    <div className="ed-bg" onMouseDown={e=>{ if(e.target===e.currentTarget) onClose(); }}>
      <div className="rv glass">
        <h3>Can we show your review on our site?</h3>
        <p className="rv-sub">You sent us this a while ago. We would like to put it on the Highlightz site. It is only shown if you say yes.</p>
        <div className="rv-stars" aria-label={ask.stars + ' out of 5 stars'}>
          {[1,2,3,4,5].map(n=><span key={n} className={'rv-star'+(ask.stars>=n?' on':'')} style={{cursor:'default'}}>★</span>)}
        </div>
        <blockquote className="rv-quote">{ask.comment}</blockquote>
        <input className="ed-in" value={name} maxLength={60}
          placeholder="Name to show (leave blank to stay anonymous)"
          onChange={e=>setName(e.target.value)}/>
        {err && <div className="ed-warn">{err}</div>}
        <div className="rv-actions">
          <button className="rd-btn grad" onClick={()=>send(true)} disabled={busy}>Yes, show it</button>
          <button className="rd-btn" onClick={()=>send(false)} disabled={busy}>No, keep it private</button>
        </div>
      </div>
    </div>
  );
}
function ReviewPrompt({ clips, onClose }) {
  const [stars, setStars]   = useState(0);
  const [hover, setHover]   = useState(0);
  const [comment, setCom]   = useState('');
  const [name, setName]     = useState('');
  const [busy, setBusy]     = useState(false);
  const [err, setErr]       = useState('');
  const [sent, setSent]     = useState(false);

  const post = async (payload) => {
    setBusy(true); setErr('');
    try {
      const r = await fetch('/reviews', {method:'POST',
        headers:{'Content-Type':'application/json'}, body: JSON.stringify(payload)});
      if(!r.ok){ let d='Could not send that'; try{ d=(await r.json()).detail||d; }catch{}
        setErr(d); setBusy(false); return false; }
    } catch { setErr('Could not reach the server'); setBusy(false); return false; }
    setBusy(false); return true;
  };

  const submit = async (consent) => {
    if(!stars) { setErr('Pick a rating first.'); return; }
    if(await post({stars, comment, publish_consent: !!consent, display_name: consent ? name : ''})) {
      setSent(true);
      setTimeout(onClose, 1800);
    }
  };
  const later = async () => { await post({action:'snooze'}); onClose(); };
  const never = async () => { await post({action:'never'}); onClose(); };

  return (
    <div className="ed-bg" onMouseDown={e=>{ if(e.target===e.currentTarget) later(); }}>
      <div className="rv glass">
        {sent
          ? <div className="rv-done">
              <Icon name="sparkles" size={22}/>
              <h3>Thank you — that genuinely helps.</h3>
            </div>
          : <>
            <h3>How is Highlightz working out?</h3>
            <p className="rv-sub">
              You have approved {clips} clips. However it is going, we would
              rather hear it than not.
            </p>

            <div className="rv-stars" onMouseLeave={()=>setHover(0)}>
              {[1,2,3,4,5].map(n=>(
                <button key={n} className={'rv-star'+((hover||stars)>=n?' on':'')}
                  onMouseEnter={()=>setHover(n)} onClick={()=>setStars(n)}
                  aria-label={n+' star'+(n>1?'s':'')}>★</button>
              ))}
            </div>

            <textarea className="ed-in" rows="4" value={comment} maxLength={1500}
              placeholder="What is working, and what is not? (optional)"
              onChange={e=>setCom(e.target.value)}/>

            <input className="ed-in" value={name} maxLength={60}
              placeholder="Name to show on the site (leave blank to stay anonymous)"
              onChange={e=>setName(e.target.value)}/>
            <div className="ed-note">
              Can we show this on the Highlightz site? It only goes there if you
              press the first button, and we read it first. Send it privately
              and it only ever reaches us.
            </div>

            {err && <div className="ed-warn">{err}</div>}

            <div className="rv-actions">
              <button className="rd-btn grad" onClick={()=>submit(true)} disabled={busy||!stars}>
                Send and show it on the site
              </button>
              <button className="rd-btn" onClick={()=>submit(false)} disabled={busy||!stars}>
                Send privately
              </button>
            </div>
            <div className="rv-actions">
              <button className="rd-btn sm" onClick={later} disabled={busy}>Not now</button>
              <button className="rd-btn sm" onClick={never} disabled={busy}>
                Don't ask again
              </button>
            </div>
          </>}
      </div>
    </div>
  );
}

/* Calendar helpers. Days are keyed by LOCAL date ('YYYY-MM-DD') because the
   browser is the only place that knows the zone; due_at stays epoch seconds
   on the wire (see toLocalInput / the datetime-local handler). */
/* Half-hour slots, numbered 0..47 from midnight. The grid is the scheduler
   now, so a clip always lands on a real time — there is no "dropped on a day
   with no time" case left to invent a default hour for. */
const WK_SLOT_MIN = 30;
const WK_SLOTS = (24 * 60) / WK_SLOT_MIN;
const WK_SLOT_PX = 28;        // must match .wk-cell height
const WK_OPEN_SLOT = 16;      // 08:00 — where an empty week opens
function weekStartOf(d) {
  const s = new Date(d.getFullYear(), d.getMonth(), d.getDate());
  s.setDate(s.getDate() - s.getDay());
  return s;
}
function slotOf(ts) {
  const d = new Date(ts * 1000);
  return d.getHours() * 2 + (d.getMinutes() >= WK_SLOT_MIN ? 1 : 0);
}
function slotTime(day, slot) {
  return new Date(day.getFullYear(), day.getMonth(), day.getDate(),
                  Math.floor(slot / 2), (slot % 2) * WK_SLOT_MIN);
}
const slotLabel = slot =>
  slotTime(new Date(2000, 0, 1), slot).toLocaleTimeString([], {hour:'numeric', minute:'2-digit'});
function dayKey(d) {
  const p = n => String(n).padStart(2, '0');
  return d.getFullYear() + '-' + p(d.getMonth()+1) + '-' + p(d.getDate());
}
function scState(it) {
  if (it.status === 'posting') return 'posting';
  if (it.status === 'posted' || it.status === 'skipped') return 'posted';
  if (it.status === 'failed') return 'failed';
  if (it.missed) return 'missed';
  if (it.due) return 'due';
  return 'pending';
}
const SC_LABEL = {posting:'Posting…', posted:'Posted', failed:'Needs attention',
                  missed:'Missed', due:'Due now', pending:'Scheduled'};
const scTime = ts => new Date(ts * 1000).toLocaleTimeString([], {hour:'numeric', minute:'2-digit'});

/* CAN THIS ACCOUNT POST THERE RIGHT NOW? Connected, healthy, and OPEN to it.
   `held` is the server's word for "not open to this account yet"
   (PUBLIC_PLATFORMS; Instagram until Meta approves). Every picker asked only
   "connected and healthy", so an account holding a connection from before a
   platform was closed could still tick it, and was then refused by the
   server ("coming soon") or, in the queue and in Autopilot, silently not
   posted. Found 2026-11-19 checking that Instagram is off. One function, so
   the pickers cannot disagree with each other or with the server. */
function canPostTo(c) { return !!(c && c.connected && !c.held && !c.last_error); }

/* The three accounts a clip can be posted to, as one row of chips: connected
   (with the account name and a disconnect ×), broken (reconnect), not yet
   connected (Connect), or not set up by the operator (soon). */
function AccountChips({ me, connections = [] }) {
  const disconnect = (id) => fetch('/publish/connections/'+id, {method:'DELETE'}).catch(()=>{});
  return (
    <div>
      <div className="sc-top-row">
        {(connections||[]).map(c=>{
          // Held for this account: "soon", whatever it once connected.
          if (c.held) return (
            <span key={c.id} className="sc-acct off" title="Coming soon">
              <i className="dot"/>{c.label} · soon
            </span>);
          if (canPostTo(c)) return (
            <span key={c.id} className="sc-acct on" title={'Highlightz posts to ' + (c.account_name||c.label) + ' for you'}>
              <i className="dot"/>{c.label} · {c.account_name || 'connected'}
              <button onClick={()=>disconnect(c.id)} aria-label={'Disconnect ' + c.label} title={'Disconnect ' + c.label}>
                <Icon name="x" size={12}/>
              </button>
            </span>);
          if (c.connected) return (
            <a key={c.id} className="sc-acct err" href={'/publish/connect/'+c.id} title={c.last_error}>
              <i className="dot"/>{c.label} · reconnect
            </a>);
          if (c.configured) return (
            <a key={c.id} className="sc-acct" href={'/publish/connect/'+c.id}>
              <Icon name="plus" size={12}/>Connect {c.label}
            </a>);
          return (
            <span key={c.id} className="sc-acct off"
              title={me && me.is_admin ? 'Add this platform’s app keys to .env (see HANDOFF)' : 'Coming soon'}>
              <i className="dot"/>{c.label} · soon
            </span>);
        })}
      </div>
      <p className="sc-hint">
        Connected {autoPosting(connections).and} accounts are posted to for you; TikTok goes out when you press Post. Only the clips you choose, only while the account is connected.{autoPosting(connections).soonLine}
        {autoPosting(connections).note ? ' ' + autoPosting(connections).note : ''}
      </p>
      {/* Admin-only setup card (2026-09-17): each platform that has no app
          keys yet, with the exact callback URL its console needs and the
          .env keys to fill. Derived server-side from PUBLIC_BASE_URL, so what
          is shown here is what the server will actually send. */}
      {me && me.is_admin && (connections||[]).some(c=>!c.configured) &&
        <details className="sc-setup">
          <summary>Set up posting: {(connections||[]).filter(c=>!c.configured).map(c=>c.label).join(', ')} not configured</summary>
          {(connections||[]).filter(c=>!c.configured).map(c=>(
            <div key={c.id} className="sc-setup-row">
              <b>{c.label}</b>
              <div>Callback URL to register: <code>{c.redirect_uri}</code>
                <button className="rd-btn sm" onClick={()=>{ try{navigator.clipboard.writeText(c.redirect_uri);}catch{} }}>Copy</button></div>
              <div>Then in <code>.env</code>: {(c.env_keys||[]).map(k=><code key={k}>{k}=…</code>)} and restart.</div>
            </div>
          ))}
          <div className="sc-setup-note">Step-by-step for each console is in docs/HANDOFF.md under “Posting: platform setup”.</div>
        </details>}
    </div>
  );
}

/* Exported clips with no time yet. Drag one onto a day, or open it. */
function InboxTray({ items, onOpen }) {
  if (!items.length) return null;
  return (
    <div className="rd-card glass sc-inbox">
      <div className="sc-inbox-head">
        <Icon name="download" size={13}/>
        {items.length} exported, not scheduled yet
        <span className="sc-sub">· drag one onto a time below, or click any empty slot</span>
      </div>
      <div className="sc-tray">
        {items.map(it=>(
          <div key={it.id} className="sc-tile" draggable title="Drag onto a half hour in the week below"
            onDragStart={e=>{ e.dataTransfer.setData('text/plain', it.id); e.dataTransfer.effectAllowed = 'move'; }}
            onClick={()=>onOpen(it)}>
            <b>{it.filename}</b>
            <span>{Math.round(it.duration_s||0)}s · {(it.platforms||[]).length
              ? (it.platforms||[]).length + ' platform' + ((it.platforms||[]).length > 1 ? 's' : '')
              : 'no platform yet'}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

/* THE WEEK. One column per day, one row per half hour, times down the side —
   the shape people already read in Outlook or Google Calendar. It replaced a
   month grid plus a day list: the month had room for three chips a day and
   no times at all, so "when today does this go out" needed a second card to
   answer, and scheduling meant opening a clip and typing into a datetime
   field. Here the empty slot IS the control — click 2:30 PM on Thursday and
   pick a clip.

   The 30-minute step is the schedule's resolution on purpose: it is enough
   control to miss a rival's upload or hit an evening, and few enough rows
   that a whole day fits in one scroll. */
function WeekCalendar({ weekStart, onWeek, items, onOpen, onMove, onSlot }) {
  const [over, setOver] = useState('');
  const body = useRef(null);

  const days = [];
  for (let i = 0; i < 7; i++) { const d = new Date(weekStart); d.setDate(weekStart.getDate() + i); days.push(d); }

  // Keyed by day + slot so a cell is one lookup rather than a filter per cell
  // (7 x 48 = 336 cells, and a filter in each is a re-render of the whole
  // grid every time one item moves).
  const byCell = {};
  (items || []).forEach(it => {
    if (!it.due_at) return;
    const k = dayKey(new Date(it.due_at * 1000)) + '#' + slotOf(it.due_at);
    (byCell[k] = byCell[k] || []).push(it);
  });
  Object.values(byCell).forEach(l => l.sort((a, b) => a.due_at - b.due_at));

  const todayKey = dayKey(new Date());
  const weekKeys = days.map(dayKey);

  // Open where the week actually is, not at midnight: the earliest thing
  // scheduled, else 08:00. An hour of padding above it so the first item is
  // not flush against the header and reading as the top of the day.
  useEffect(() => {
    if (!body.current) return;
    const mine = (items || []).filter(it => it.due_at && weekKeys.indexOf(dayKey(new Date(it.due_at * 1000))) >= 0);
    const first = mine.length ? Math.min.apply(null, mine.map(it => slotOf(it.due_at))) : WK_OPEN_SLOT;
    body.current.scrollTop = Math.max(0, first - 2) * WK_SLOT_PX;
  }, [weekStart.getTime(), (items || []).length]);

  const shift = n => { const d = new Date(weekStart); d.setDate(weekStart.getDate() + n * 7); onWeek(d); };
  // Composed by hand. toLocaleDateString with a partial options object does
  // NOT drop the fields you left out — asking for {day, year} inside one week
  // printed "2026 (day: 19)". Only the tail varies, so only the tail is asked
  // for, and the month name still comes from the locale.
  const last = days[6];
  const md = d => d.toLocaleDateString([], {month:'short', day:'numeric'});
  const range = md(weekStart) + ' – '
              + (weekStart.getMonth() === last.getMonth() ? last.getDate() : md(last))
              + ', ' + last.getFullYear();

  return (
    <div className="rd-card glass sc-cal">
      <div className="sc-cal-head">
        <h3>{range}</h3>
        <button className="rd-btn sm" onClick={()=>onWeek(weekStartOf(new Date()))}>Today</button>
        <button className="sc-cal-nav" onClick={()=>shift(-1)} aria-label="Previous week">‹</button>
        <button className="sc-cal-nav" onClick={()=>shift(1)} aria-label="Next week">›</button>
      </div>

      <div className="wk-dow">
        <span className="wk-gut"/>
        {days.map(d=>(
          <span key={dayKey(d)} className={'wk-dh' + (dayKey(d) === todayKey ? ' is-today' : '')}>
            <b>{d.toLocaleDateString([], {weekday:'short'})}</b><i>{d.getDate()}</i>
          </span>
        ))}
      </div>

      <div className="wk-body" ref={body}>
        {Array.from({length: WK_SLOTS}, (_, s) => (
          <div className={'wk-row' + (s % 2 ? ' half' : '')} key={s}>
            <span className="wk-gut">{slotLabel(s)}</span>
            {days.map(d=>{
              const k = dayKey(d) + '#' + s;
              const list = byCell[k] || [];
              const it = list[0];
              const st = it ? scState(it) : '';
              const cls = 'wk-cell' + (dayKey(d) === todayKey ? ' is-today' : '')
                        + (over === k ? ' is-over' : '') + (it ? '' : ' free');
              return (
                <div key={k} className={cls}
                  title={it ? it.filename + ' · ' + SC_LABEL[st] : 'Schedule a clip at ' + slotLabel(s)}
                  onClick={()=>{ if (!it) onSlot(d, s); }}
                  onDragOver={e=>{ e.preventDefault(); if (over !== k) setOver(k); }}
                  onDragLeave={()=>{ if (over === k) setOver(''); }}
                  onDrop={e=>{ e.preventDefault(); setOver('');
                    const id = e.dataTransfer.getData('text/plain');
                    if (id) onMove(id, d, s); }}>
                  {it && (
                    <div className={'sc-chip ' + st}
                      draggable={st !== 'posting' && st !== 'posted'}
                      onDragStart={e=>{ e.dataTransfer.setData('text/plain', it.id); e.dataTransfer.effectAllowed = 'move'; }}
                      onClick={e=>{ e.stopPropagation(); onOpen(it); }}>
                      <i/><span>{it.filename}</span>
                    </div>
                  )}
                  {list.length > 1 && <span className="wk-n">+{list.length - 1}</span>}
                </div>
              );
            })}
          </div>
        ))}
      </div>
    </div>
  );
}

/* ANY CLIP, straight into the posting queue. The Scheduler used to be fed
   only by the editor's export, which made the editor a toll gate: a clip you
   were already happy with had to be opened and exported unchanged before it
   could be posted (owner, 2026-09-19). The server takes the same road the
   Edit button takes — it fetches the video if the clip has none and reuses an
   existing copy rather than spending the upload quota twice.

   Not filtered by the Twitch/Kick switch, unlike Clip Review: the queue below
   already shows both platforms, so hiding half the clips in a picker sitting
   above it would be the odd one out. */
function AddClipPicker({ clips, items, onClose, mode = 'add', onPick = null }) {
  const [busy, setBusy] = useState('');
  const [err, setErr]   = useState('');
  const [q, setQ]       = useState('');

  // Every clip, queued before or not (owner, 2026-12-07: "make it so I can
  // post the same clip as many times as I would like in the scheduler"). It
  // used to hide a clip that was already in the queue.
  const all = Object.values(clips || {})
    .filter(c => (c.file_state === 'ready' || c.fetchable))
    .sort((a, b) => (b.created_at || 0) - (a.created_at || 0));
  const needle = q.trim().toLowerCase();
  const list = needle
    ? all.filter(c => ((c.channel || '') + ' ' + (c.clip_title || c.stream_title || ''))
                        .toLowerCase().indexOf(needle) >= 0)
    : all;

  const add = async (c) => {
    if (mode === 'now' && onPick) { onPick(c); return; }
    setBusy(c.id); setErr('');
    try {
      const r = await fetch('/publish/schedule', {method:'POST',
        headers:{'Content-Type':'application/json'},
        body: JSON.stringify({clip_id: c.id})});
      if (!r.ok) {
        let d = 'Could not add that clip.';
        try { d = (await r.json()).detail || d; } catch (e) {}
        setErr(d); return;
      }
      // No local state surgery: the server broadcasts schedule_added and the
      // existing handler drops it into the queue, so every open tab converges.
      onClose();
    } catch (e) { setErr('Could not reach the server.'); }
    finally { setBusy(''); }
  };

  return (
    <div>
      <div className="wk-pick-bg" onClick={onClose}/>
      <div className="wk-pick" role="dialog" aria-label="Add a clip to the queue">
        <div>
          <h4>{mode === 'now' ? 'Post a clip now' : 'Add a clip'}</h4>
          <div className="wk-pick-sub">{mode === 'now'
            ? 'Pick the clip, then choose where it goes.'
            : 'Anything Highlightz caught for you. It does not need to go through the editor first.'}</div>
        </div>
        {all.length > 8 &&
          <input className="ed-in" placeholder="Filter by channel or title"
            value={q} onChange={e=>setQ(e.target.value)}/>}
        {err && <div className="ed-warn">{err}</div>}
        {list.length === 0
          ? <div className="wk-pick-empty">
              {all.length === 0
                ? 'No clips with a video yet. Clips Highlightz captures live land here automatically.'
                : 'No clips match that.'}
            </div>
          : <div className="wk-pick-list">
              {list.map(c=>(
                <button key={c.id} className="wk-pick-row" disabled={!!busy}
                  onClick={()=>add(c)}>
                  <b>{c.channel} &middot; {c.clip_title || c.stream_title || 'Highlight'}</b>
                  <span>{busy === c.id ? 'adding…'
                        : (c.file_state === 'ready' ? 'ready' : 'fetch')}</span>
                </button>
              ))}
            </div>}
        <button className="rd-btn sm" onClick={onClose}>Cancel</button>
      </div>
    </div>
  );
}

/* POST NOW, for one clip. Owner, 2026-09-28: "make [post now] a thing in the
   scheduler and also make it a thing in the clip library. Make sure there is
   the option to have it post to tiktok or instagram."

   Opened from a clip card, the clip popup, and the Scheduler. It asks where,
   with every platform visible: connected ones can be ticked, the rest say why
   they cannot (Connect / Reconnect / not set up). NOTHING IS PRE-TICKED — a
   post goes to exactly the accounts the person chose. One call to
   POST /publish/post-now does the rest, and this dialog then follows the queue
   item over the socket (the `queue` prop is the App's live state), so the
   result appears here without a refresh and the Scheduler shows the same
   card. Closing it does not stop the upload. */
/* A clip that is ALREADY IN THE QUEUE (an export, or one Autopilot made), in
   the shape the dialog takes. The Scheduler's own "Post now" opens the dialog
   with this whenever the server has nothing it can post by itself, which for
   a TikTok clip is always: TikTok's choices are the person's, every time, and
   this dialog is where they are made. `upload_id` is what the server is sent
   in place of a clip id; the caption and the accounts already ticked on the
   card come with it. `queued` is what the dialog goes by, never the mere
   presence of a field a caught clip might one day also carry. */
function queuedAsClip(item, caption) {
  return {queued: true, id: '', upload_id: item.upload_id, channel: '', clip_title: item.filename || 'Your clip',
          caption: caption != null ? caption : (item.caption || ''), picked: item.platforms || [],
          duration_seconds: item.duration_s || 0, ratio: item.ratio || '', fmt: item.fmt || '',
          file: '/uploads/' + item.upload_id + '/file'};
}
function PostNowDialog({ clip, platforms = [], connections = [], queue = [], onClose,
                        campaigns = [], initialCampaign = '' }) {
  const ORDER = ['tiktok', 'instagram', 'youtube', 'x'];
  const specs = [...(platforms || [])].sort((a, b) => ORDER.indexOf(a.id) - ORDER.indexOf(b.id));
  const conn = {}; (connections || []).forEach(c => { conn[c.id] = c; });
  // Nothing is pre-ticked for a clip. A QUEUED clip arrives with the accounts
  // its owner already ticked on its card; those they can post to stay ticked.
  const [picked, setPicked] = useState(() => new Set((clip.queued ? clip.picked || [] : []).filter(id => canPostTo(conn[id]))));
  const [cap, setCap] = useState(() => clip.queued ? String(clip.caption || '')
    : String(clip.clip_title || clip.stream_title || '').slice(0, 150));
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const [itemId, setItemId] = useState('');
  // POSTING FOR A CAMPAIGN (the marketplace). Picking one fills the caption
  // from its template with its required hashtags and mentions, limits the
  // platforms to the ones it counts on, and blocks Post while a required tag
  // is missing — the same check the server makes. `campaigns` is live ones only.
  const [campId, setCampId] = useState(() => campaigns.some(c => c.id === initialCampaign) ? initialCampaign : '');
  const camp = campId ? campaigns.find(c => c.id === campId) || null : null;
  useEffect(() => { if (camp) setCap(campaignCaption(camp, clip)); }, []);
  const pickCampaign = (id) => {
    setCampId(id);
    const c = campaigns.find(x => x.id === id);
    if (c) {
      setCap(campaignCaption(c, clip));
      setPicked(p => new Set([...p].filter(x => c.platforms.includes(x))));
    }
  };
  const campMissing = camp ? campaignMissing(camp, cap) : [];
  // TikTok's Direct Post rules put these choices on the PERSON, on this screen:
  // who can view (no default), comments/duets/stitches (all off until ticked),
  // and a commercial-content declaration. Nothing here is pre-filled.
  const [tt, setTt] = useState({state: 'idle', data: null, err: ''});   // creator_info
  const [ttPriv, setTtPriv] = useState('');
  const [ttCom, setTtCom] = useState(false);
  const [ttDuet, setTtDuet] = useState(false);
  const [ttStitch, setTtStitch] = useState(false);
  const [ttDisc, setTtDisc] = useState(false);
  const [ttBrand, setTtBrand] = useState(false);
  const [ttBranded, setTtBranded] = useState(false);
  const item = itemId ? (queue || []).find(i => i.id === itemId) : null;
  const results = (item && item.results) || {};
  const working = busy || (!!item && (item.status === 'posting'
                            || (item.status === 'pending' && Object.keys(results).length === 0)));
  const sent = !!itemId;

  const ready = id => canPostTo(conn[id]) && (!camp || camp.platforms.includes(id));
  const toggle = id => {
    if (sent || !ready(id)) return;
    setPicked(p => { const n = new Set(p); n.has(id) ? n.delete(id) : n.add(id); return n; });
  };
  const chosen = specs.filter(pf => picked.has(pf.id));
  const issues = chosen.map(pf => fitIssues(pf, clip.duration_seconds || 0, clip.ratio || '16:9', cap, clip.fmt || 'mp4')[0]).filter(Boolean);

  // TikTok: read the ACCOUNT once, the first time TikTok is ticked.
  const tiktokOn = picked.has('tiktok');
  useEffect(() => {
    if (!tiktokOn || tt.state !== 'idle') return;
    setTt({state: 'loading', data: null, err: ''});
    fetch('/publish/tiktok/creator').then(async r => {
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(d.detail || 'Could not read your TikTok account.');
      setTt({state: 'ok', data: d, err: ''});
    }).catch(e => setTt({state: 'err', data: null, err: (e && e.message) || 'Could not read your TikTok account.'}));
  }, [tiktokOn]);
  const td = tt.data || {};
  const LEVELS = [['PUBLIC_TO_EVERYONE', 'Everyone'], ['FOLLOWER_OF_CREATOR', 'Followers'],
                  ['MUTUAL_FOLLOW_FRIENDS', 'Friends'], ['SELF_ONLY', 'Only me']];
  const offered = LEVELS.filter(([k]) => (td.privacy_level_options || []).includes(k));
  const brandedPrivate = ttDisc && ttBranded;
  const ttOver = !!(td.max_video_post_duration_sec && (clip.duration_seconds || 0) > td.max_video_post_duration_sec);
  const ttWhy = tt.state !== 'ok' ? (tt.state === 'err' ? tt.err : 'Reading your TikTok account…')
    : ttOver ? 'This clip is longer than TikTok allows for this account (' + Math.round(td.max_video_post_duration_sec) + 's).'
    : !ttPriv ? 'Choose who can view this video.'
    : (ttDisc && !ttBrand && !ttBranded) ? 'You need to indicate if your content promotes yourself, a third party, or both.'
    : (brandedPrivate && td.audited === false) ? 'Branded content cannot be posted until TikTok has approved Highlightz.'
    : '';
  const canPost = picked.size > 0 && (!tiktokOn || !ttWhy) && campMissing.length === 0;

  const post = async () => {
    if (!canPost || busy) return;
    setBusy(true); setErr('');
    const options = tiktokOn ? {tiktok: {privacy_level: ttPriv, allow_comment: ttCom, allow_duet: ttDuet,
      allow_stitch: ttStitch, commercial: ttDisc, your_brand: ttDisc && ttBrand,
      branded_content: ttDisc && ttBranded, consent: true}} : {};
    try {
      const r = await fetch('/publish/post-now', {method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({...(clip.queued ? {upload_id: clip.upload_id} : {clip_id: clip.id}),
                              platforms: [...picked], caption: cap, options,
                              campaign_id: camp ? camp.id : undefined})});
      let d = {};
      try { d = await r.json(); } catch (e) {}
      if (!r.ok) { setErr(d.detail || 'Could not start posting.'); return; }
      setItemId(d.item && d.item.id ? d.item.id : '');
    } catch (e) { setErr('Could not reach the server.'); }
    finally { setBusy(false); }
  };

  const label = id => (specs.find(pf => pf.id === id) || {}).label || id;
  return (
    <div>
      <div className="wk-pick-bg" onClick={onClose}/>
      <div className={'wk-pick' + (tiktokOn ? ' wide' : '')} role="dialog" aria-label="Post this clip now">
        <div>
          <h4>Post now</h4>
          <div className="wk-pick-sub">{clip.channel ? clip.channel + ' \u00b7 ' : ''}{clip.clip_title || clip.stream_title || 'Highlight'}</div>
        </div>

        {campaigns.length > 0 && <div className="pn-camp">
          <div className="sc-lbl" style={{marginTop:0}}>Post for a campaign</div>
          <select className="rd-select" value={campId} disabled={sent} onChange={e => e.target.value ? pickCampaign(e.target.value) : setCampId('')}>
            <option value="">No campaign</option>
            {campaigns.map(c => <option key={c.id} value={c.id}>{c.title}</option>)}
          </select>
          {camp && <>
            <div className="sc-sub" style={{marginTop:0}}>Counts on {camp.platforms.map(p => CAMP_PLAT[p] || p).join(', ')}. {camp.judging_text}.</div>
            {(camp.hashtags.length + camp.mentions.length) > 0 && <div className="pn-req">
              {[...camp.hashtags.map(t => '#' + t), ...camp.mentions.map(h => '@' + h)].map(t =>
                <span key={t} className={campMissing.includes(t) ? 'miss' : ''}>{campMissing.includes(t) ? '✗ ' : '✓ '}{t}</span>)}
            </div>}
            {campMissing.length > 0 && <div className="pub-warn">Add {campMissing.join(', ')} to the caption, or this post will not count.</div>}
          </>}
        </div>}

        <div className="sc-lbl">Post to</div>
        <div className="sc-pchips">
          {specs.map(pf => {
            const c = conn[pf.id];
            const on = picked.has(pf.id);
            if (camp && !camp.platforms.includes(pf.id)) return (
              <span key={pf.id} className="sc-pchip" style={{opacity: .5, cursor: 'default'}}
                title="This campaign does not count posts here">{pf.label}<small>Not in campaign</small></span>);
            if (ready(pf.id)) return (
              <button key={pf.id} className={'sc-pchip' + (on ? ' on' : '')} onClick={() => toggle(pf.id)} disabled={sent}>
                {on ? '✓ ' : ''}{pf.label}
                {c.account_name && c.account_name !== c.label && <small>{c.account_name}</small>}
              </button>);
            // Not open to this account yet: no Connect, no Reconnect, no tick.
            if (c && c.held) return (
              <span key={pf.id} className="sc-pchip" style={{opacity: .5, cursor: 'default'}}
                title="Posting here is coming soon">{pf.label}<small>Soon</small></span>);
            if (c && c.connected) return (
              <a key={pf.id} className="sc-pchip" href={'/publish/connect/' + pf.id} title={c.last_error}
                style={{textDecoration: 'none'}}>{pf.label}<small>Reconnect</small></a>);
            if (c && c.configured) return (
              <a key={pf.id} className="sc-pchip" href={'/publish/connect/' + pf.id}
                style={{textDecoration: 'none'}}>{pf.label}<small>Connect</small></a>);
            return <span key={pf.id} className="sc-pchip" style={{opacity: .5, cursor: 'default'}}
              title="Not set up on this server yet">{pf.label}<small>Not set up</small></span>;
          })}
        </div>
        {!sent && picked.size === 0 &&
          <div className="sc-sub">Choose where this goes. Nothing is posted until you press Post now.</div>}

        <div className="sc-lbl">Caption</div>
        <textarea className="ed-in" rows="3" value={cap} disabled={sent}
          placeholder="Caption + hashtags" onChange={e => setCap(e.target.value)}/>
        {issues.map((t, i) => <div key={i} className="pub-warn">{t}</div>)}

        {tiktokOn && <div className="tt-box">
          <div className="tt-l">TikTok</div>
          {tt.state === 'loading' && <div className="sc-sub">Reading your TikTok account…</div>}
          {tt.state === 'err' && <div className="ed-warn">{tt.err}</div>}
          {tt.state === 'ok' && <>
            <div className="tt-who">
              {td.avatar_url ? <img src={td.avatar_url} alt=""/> : null}
              <span>Posting as <b>{td.nickname || td.username || 'your TikTok account'}</b>{td.username && td.nickname ? ' (@' + td.username + ')' : ''}</span>
            </div>
            <video className="tt-vid" src={clip.queued ? clip.file : ('/clips/' + clip.id + '/file')} controls playsInline preload="metadata"/>
            <div className="tt-f">
              <label htmlFor="tt-priv" className="tt-l">Who can view this video</label>
              <select id="tt-priv" className="ed-in" value={ttPriv} disabled={sent}
                onChange={e => setTtPriv(e.target.value)}>
                <option value="">Select…</option>
                {offered.map(([k, l]) => (
                  <option key={k} value={k} disabled={k === 'SELF_ONLY' && brandedPrivate}
                    title={k === 'SELF_ONLY' && brandedPrivate ? 'Branded content visibility cannot be set to private.' : ''}>{l}</option>))}
              </select>
              {td.audited === false && <div className="sc-sub">Highlightz is waiting for TikTok's approval, so this post will be private
                (only you can see it) whatever you choose here.</div>}
            </div>
            <div className="tt-f">
              <span className="tt-l">Allow people to</span>
              <label className="tt-chk"><input type="checkbox" checked={ttCom} disabled={sent || td.comment_disabled}
                onChange={e => setTtCom(e.target.checked)}/>Comment
                {td.comment_disabled && <small>Turned off in your TikTok settings</small>}</label>
              <label className="tt-chk"><input type="checkbox" checked={ttDuet} disabled={sent || td.duet_disabled}
                onChange={e => setTtDuet(e.target.checked)}/>Duet
                {td.duet_disabled && <small>Turned off in your TikTok settings</small>}</label>
              <label className="tt-chk"><input type="checkbox" checked={ttStitch} disabled={sent || td.stitch_disabled}
                onChange={e => setTtStitch(e.target.checked)}/>Stitch
                {td.stitch_disabled && <small>Turned off in your TikTok settings</small>}</label>
            </div>
            <div className="tt-f">
              <label className="tt-chk"><input type="checkbox" checked={ttDisc} disabled={sent}
                onChange={e => { setTtDisc(e.target.checked); if (!e.target.checked) { setTtBrand(false); setTtBranded(false); } }}/>
                Disclose commercial content</label>
              <div className="sc-sub">Turn this on if the video promotes yourself, a brand, a product or a service.</div>
              {ttDisc && <>
                <label className="tt-chk"><input type="checkbox" checked={ttBrand} disabled={sent}
                  onChange={e => setTtBrand(e.target.checked)}/>Your brand
                  <small>You are promoting yourself or your own business</small></label>
                <label className="tt-chk"><input type="checkbox" checked={ttBranded} disabled={sent}
                  onChange={e => { setTtBranded(e.target.checked); if (e.target.checked && ttPriv === 'SELF_ONLY') setTtPriv(''); }}/>Branded content
                  <small>You are promoting another brand or a third party</small></label>
              </>}
            </div>
            <div className="tt-decl">
              {ttDisc && ttBranded
                ? <>By posting, you agree to TikTok's <a href="https://www.tiktok.com/legal/page/global/bc-policy/en" target="_blank" rel="noopener noreferrer">Branded Content Policy</a> and <a href="https://www.tiktok.com/legal/page/global/music-usage-confirmation/en" target="_blank" rel="noopener noreferrer">Music Usage Confirmation</a>.</>
                : <>By posting, you agree to TikTok's <a href="https://www.tiktok.com/legal/page/global/music-usage-confirmation/en" target="_blank" rel="noopener noreferrer">Music Usage Confirmation</a>.</>}
            </div>
          </>}
        </div>}
        {!sent && !clip.queued && <div className="sc-sub">Posts the clip as Highlightz caught it (widescreen). For a vertical
          9:16 version, close this and use Edit first.</div>}

        {err && <div className="ed-warn">{err}</div>}
        {sent && <div className="sc-res">
          {Object.keys(results).length === 0
            ? <div><span className="pub-ok">Starting…</span></div>
            : Object.entries(results).map(([p, res]) => (
              <div key={p}>
                <b>{label(p)}</b>
                {res.status === 'posted'
                  ? <span className="pub-ok">Posted{res.url ? <> &middot; <a href={res.url} target="_blank" rel="noopener noreferrer">View</a></> : ''}{res.note ? <span className="sc-note"> {res.note}</span> : null}</span>
                  : res.status === 'posting'
                    ? <span className="pub-ok">Uploading…</span>
                    : <span className="pub-warn">{res.error}</span>}
              </div>))}
        </div>}
        {sent && working && <div className="sc-sub">You can close this. It keeps posting, and the Scheduler shows the result.</div>}
        {sent && tiktokOn && <div className="sc-sub">TikTok can take a few minutes to process the video before it shows on your profile.</div>}
        {!sent && tiktokOn && ttWhy && tt.state === 'ok' && <div className="sc-sub">{ttWhy}</div>}

        <div style={{display: 'flex', gap: 8, flexWrap: 'wrap'}}>
          {!sent && <button className="rd-btn sm grad" onClick={post} disabled={!canPost || busy}
            title={tiktokOn && ttWhy ? ttWhy : ''}>
            <Icon name="upload" size={13}/>&nbsp;{busy ? 'Starting…'
              : picked.size ? 'Post now to ' + chosen.map(pf => pf.label).join(' + ') : 'Post now'}
          </button>}
          <button className="rd-btn sm" onClick={onClose}>{sent && !working ? 'Done' : sent ? 'Close' : 'Cancel'}</button>
        </div>
      </div>
    </div>
  );
}

/* Which clip goes in the slot that was just clicked. Only exports with no
   time yet are offered: a clip that is already on the calendar is moved by
   dragging it, and offering it here would silently take it off its day. */
function SlotPicker({ at, items, onPick, onClose }) {
  if (!at) return null;
  const when = slotTime(at.day, at.slot);
  return (
    <div>
      <div className="wk-pick-bg" onClick={onClose}/>
      <div className="wk-pick" role="dialog" aria-label="Schedule a clip">
        <div>
          <h4>Schedule a clip</h4>
          <div className="when">{when.toLocaleDateString([], {weekday:'long', month:'long', day:'numeric'})} at {slotLabel(at.slot)}</div>
        </div>
        {items.length === 0
          ? <div className="wk-pick-empty">
              Nothing waiting to be scheduled. Press Add a clip, or Add to Scheduler
              after exporting in the Editor, and it lands here, ready to drop on a time.
            </div>
          : <div className="wk-pick-list">
              {items.map(it=>(
                <button key={it.id} className="wk-pick-row" onClick={()=>onPick(it, when)}>
                  <b>{it.filename}</b>
                  <span>{Math.round(it.duration_s||0)}s</span>
                </button>
              ))}
            </div>}
        <button className="rd-btn sm" onClick={onClose}>Cancel</button>
      </div>
    </div>
  );
}
/* One clip, in a drawer: caption, where it goes, when, and what happened.
   Everything saves as you go (PATCH on blur/change), and the drawer follows
   the item over the socket, so a post in progress updates in place. */
function ScheduleDrawer({ item, platforms, connections = [], onClose, onDrop, onPostNow = null }) {
  const [cap, setCap]     = useState(item.caption || '');
  const [when, setWhen]   = useState(item.due_at ? toLocalInput(item.due_at) : '');
  const [picked, setPicked] = useState(new Set(item.platforms || []));
  const [copied, setCopied] = useState(false);
  const [busyErr, setBusyErr] = useState('');
  const [shareable, setShareable] = useState(false);

  // Follow the item when it changes underneath us (a drag on the calendar, a
  // result arriving) — but never the caption mid-edit.
  useEffect(()=>{
    setPicked(new Set(item.platforms || []));
    setWhen(item.due_at ? toLocalInput(item.due_at) : '');
  }, [item.id, item.due_at, (item.platforms || []).join(',')]);

  // Only offer the share sheet if this browser can actually take a file. It is
  // absent on most desktops, so the download + upload-page path below is the
  // real path there, not a fallback apology.
  useEffect(()=>{
    try {
      const probe = new File([new Blob([1])], 'x.mp4', {type:'video/mp4'});
      setShareable(!!(navigator.canShare && navigator.share && navigator.canShare({files:[probe]})));
    } catch { setShareable(false); }
  },[]);

  // Which chosen platforms the SERVER will post to (connected, healthy) and
  // which the user still posts by hand. Same split the poster makes.
  // TikTok is never posted for them (see poster.auto_platforms), so it is never
  // "Auto" here: it is the one they post by hand from the clip's Post button.
  const connected = new Set((connections||[]).filter(c=>canPostTo(c) && c.id !== 'tiktok').map(c=>c.id));
  // Neither YouTube nor Instagram can be connected by this account yet
  // (PUBLIC_PLATFORMS) — do not tell them to tick one.
  const autoHeld = (connections||[]).length > 0 && !(connections||[]).some(c=>c.id !== 'tiktok' && c.configured);
  const ap = autoPosting(connections);
  const results = item.results || {};
  const auto   = [...picked].filter(p=>connected.has(p));
  const manual = [...picked].filter(p=>!connected.has(p));
  const posting = item.status === 'posting';
  const done    = item.status === 'posted';
  const st = scState(item);

  const save = async (patch) => {
    setBusyErr('');
    try {
      const r = await fetch('/publish/schedule/'+item.id, {method:'PATCH',
        headers:{'Content-Type':'application/json'}, body: JSON.stringify(patch)});
      if(!r.ok){ let d='Could not save'; try{ d=(await r.json()).detail||d; }catch{} setBusyErr(d); }
    } catch { setBusyErr('Could not reach the server'); }
  };

  const toggle = (id) => {
    if (posting) return;
    const next = new Set(picked);
    next.has(id) ? next.delete(id) : next.add(id);
    setPicked(next);
    save({platforms:[...next]});
  };

  // Post now / Retry. The server clears failed platforms, keeps posted ones,
  // and uploads in the background; the drawer follows over the socket.
  const postNow = async () => {
    setBusyErr('');
    try {
      const r = await fetch('/publish/schedule/'+item.id+'/post', {method:'POST'});
      if(!r.ok){ let d='Could not start posting'; try{ d=(await r.json()).detail||d; }catch{} setBusyErr(d); }
    } catch { setBusyErr('Could not reach the server'); }
  };
  // NOTHING THE SERVER CAN POST BY ITSELF (nothing ticked, or only TikTok,
  // which is never automatic): the button used to be switched off here, while
  // looking exactly as it does when it works. For every account whose only
  // open platform is TikTok that was every clip in the queue. It now opens
  // the Post dialog for THIS clip: where it goes, TikTok's own choices, Post.
  const choosePost = () => {
    setBusyErr('');
    if (!onPostNow) { setBusyErr('Posting is not available on this account yet.'); return; }
    onPostNow(queuedAsClip(item, cap));
    onClose();
  };

  const share = async () => {
    setBusyErr('');
    try {
      const r = await fetch('/uploads/'+item.upload_id+'/file');
      if(!r.ok) throw new Error('clip is no longer on the server');
      const blob = await r.blob();
      const f = new File([blob], item.filename || 'clip.mp4',
                         {type: blob.type || 'video/mp4'});
      if(!(navigator.canShare && navigator.canShare({files:[f]})))
        throw new Error('this browser cannot share files');
      await navigator.share({files:[f], text: cap || ''});
    } catch(e){
      if(e && e.name === 'AbortError') return;   // user backed out of the sheet
      setBusyErr(e && e.message ? 'Could not share: ' + e.message : 'Could not share.');
    }
  };

  const copy = async () => {
    try { await navigator.clipboard.writeText(cap||''); setCopied(true); setTimeout(()=>setCopied(false),1600); }
    catch { setBusyErr('Could not copy — select the text and copy it.'); }
  };

  const issues = (platforms||[]).filter(pf=>picked.has(pf.id))
    .map(pf=>fitIssues(pf, item.duration_s||0, item.ratio||'', cap, item.fmt||'')[0]).filter(Boolean);
  const byId = {}; (platforms||[]).forEach(pf=>{ byId[pf.id] = pf; });

  return (
    <>
      <div className="sc-drawer-bg" onMouseDown={onClose}/>
      <div className="sc-drawer" role="dialog" aria-label="Scheduled clip">
        <div className="sc-dr-head">
          <b>{item.filename}</b>
          <span className={'sc-state ' + st}>{SC_LABEL[st]}</span>
          <button className="sc-cal-nav" onClick={onClose} aria-label="Close"><Icon name="x" size={14}/></button>
        </div>
        <div className="sc-dr-body">
          <video src={'/uploads/'+item.upload_id+'/file'} controls playsInline preload="metadata"/>

          <div className="sc-lbl">Caption</div>
          <textarea className="ed-in" rows="3" value={cap} disabled={posting}
            placeholder="Caption + hashtags — written once, used everywhere"
            onChange={e=>setCap(e.target.value)} onBlur={()=>save({caption:cap})}/>

          <div className="sc-lbl">Post to</div>
          <div className="sc-pchips">
            {(platforms||[]).map(pf=>{
              const on = picked.has(pf.id);
              const isAuto = on && connected.has(pf.id);
              return (
                <button key={pf.id} className={'sc-pchip' + (on ? ' on' : '')} onClick={()=>toggle(pf.id)} disabled={posting}>
                  {on ? '✓ ' : ''}{pf.label}{isAuto && <small title="Highlightz posts this one for you">Auto</small>}
                </button>
              );
            })}
          </div>
          {issues.map((t,i)=><div key={i} className="pub-warn">{t}</div>)}
          {!posting && !done && auto.length === 0 && (autoHeld
            // YouTube/Instagram not open to this account yet: only TikTok.
            ? <div className="sc-sub">Press <b>Post now</b> below to post it to TikTok. Automatic posting to YouTube and Instagram is coming soon.</div>
            : <div className="sc-sub">To have it posted for you at its time, tick {ap.or} above (connect it in <b>Settings</b>).
              To post it yourself now, TikTok included, press <b>Post now</b> below.</div>)}
          <div className="sc-sub">
            Connected {ap.and} accounts are posted to for you at this time; TikTok and the rest get a reminder and one-tap share.{ap.note ? ' ' + ap.note : ''}
            {manual.length > 0 && <> Open: {manual.map((p,i)=>(
              <span key={p}>{i ? ', ' : ' '}<a href={(byId[p]||{}).upload_url} target="_blank" rel="noopener noreferrer">{(byId[p]||{}).label || p}</a></span>
            ))}</>}
          </div>

          <div className="sc-lbl">{auto.length ? 'Posts at' : 'Remind at'}</div>
          <input className="ed-in" type="datetime-local" value={when} disabled={posting}
            onChange={e=>{ setWhen(e.target.value);
              const t = e.target.value ? Math.floor(new Date(e.target.value).getTime()/1000) : 0;
              save({due_at: t}); }}/>

          {Object.keys(results).length > 0 && <>
            <div className="sc-lbl">Results</div>
            <div className="sc-res">
              {Object.entries(results).map(([p, res])=>(
                <div key={p}>
                  <b>{(byId[p]||{}).label || p}</b>
                  {res.status === 'posted'
                    ? <span className="pub-ok">Posted{res.url ? <> · <a href={res.url} target="_blank" rel="noopener noreferrer">View</a></> : ''}{res.note ? <span className="sc-note"> {res.note}</span> : null}</span>
                    : res.status === 'posting'
                      ? <span className="pub-ok">Uploading…</span>
                      : <span className="pub-warn">{res.error}</span>}
                </div>
              ))}
            </div>
          </>}
          {busyErr && <div className="ed-warn">{busyErr}</div>}
        </div>
        <div className="sc-dr-foot">
          {/* ALWAYS THERE unless it is already posting or done. It was hidden until
              an account was picked AND connected, so the drawer of a new clip
              had no Post now at all (owner, 2026-09-28: "I have no post now
              button"). With nothing to post to it is disabled and says why. */}
          {!posting && !done &&
            <button className="rd-btn sm grad" onClick={auto.length ? postNow : choosePost}
              title={auto.length ? '' : 'Choose where it goes, then post it'}>
              <Icon name="upload" size={13}/>&nbsp;{st === 'failed' ? 'Retry' : 'Post now'}
            </button>}
          {shareable && manual.length > 0 && <button className="rd-btn sm" onClick={share}>
            <Icon name="upload" size={13}/>&nbsp;Share to an app
          </button>}
          <a className="rd-btn sm" href={'/uploads/'+item.upload_id+'/file?download=1'}
             download={item.filename}>Download</a>
          <button className="rd-btn sm" onClick={copy} disabled={!cap}>
            {copied ? 'Copied' : 'Copy caption'}
          </button>
          {!done && !posting && manual.length > 0 &&
            <button className="rd-btn sm" onClick={()=>save({status:'posted'})}>Mark posted</button>}
          <button className="rd-btn sm danger" onClick={()=>{ onDrop(item.id); onClose(); }} disabled={posting}>Remove</button>
        </div>
      </div>
    </>
  );
}


/* AUTOPILOT, a section of the Editor (owner, 2026-12-09: "combine autopilot
   with the editor call it editor and just have a section where you can turn on
   autopilot and mess with the settings there"). It had its own tab from
   2026-09-28 until then.

   The switch, the counts and the two actions are always in view at the top of
   the Editor; "Settings" opens the rest (where and when it posts, the caption,
   the activity list, and the Auto Edit look). Switching it on makes the server
   start on the accepted clips at once (PUT /autopilot, off -> on); the counts
   are read from the App's `clips` state, so every step arrives as that clip's
   own clip_updated with no refresh, and `ap` is refreshed by autopilot_changed
   and refetchAll. Every button that used to open the Autopilot tab opens the
   Editor with this section open and scrolled into view (openAutopilot).

   FULLY AUTOMATIC: nothing here asks for anything per clip. */
const APT_LABEL = {rendering:'Editing…', scheduled:'Added to the Scheduler', failed:'Needs attention',
                   waiting_file:'Waiting for its video', skipped:'Removed'};
// A slow step is SEEN: the server marks each stage, so a clip on captions says
// "Writing captions…" instead of sitting on a bare "Editing…".
const aptLabel = c => {
  const a = c.autopilot || {};
  if (!a.status) return 'Waiting its turn';
  if (a.status === 'rendering') return a.stage === 'captions' ? 'Writing captions…' : a.stage === 'render' ? 'Rendering…' : 'Editing…';
  return APT_LABEL[a.status] || a.status;
};

// ── The holiday sale, inside the app (audit, 2026-11-24) ─────────────────
// The landing page is the one page a signed-in account never sees, so free
// accounts, the likeliest buyers, never saw the sale. /me.sale is there only
// for an account that could use it and only while the sale runs
// (src/dashboard/holiday_sale.py); /me is in refetchAll, so a reconnect brings
// a new or ended sale, and a tab left open past the end hides it by itself.
function useSale(me) {
  const sale = me && me.sale;
  const [now, setNow] = useState(Date.now());
  useEffect(()=>{
    if(!sale) return;
    const id = setInterval(()=>setNow(Date.now()), 60000);
    return ()=>clearInterval(id);
  }, [sale && sale.ends_ms]);
  return sale && now < sale.ends_ms ? sale : null;
}
function SaleLine({ me, plan = 'pro' }) {
  const sale = useSale(me);
  // The holiday strip's new-prices form (2026-12-08: "keep the christmas
  // theme just advertise the new prices instead").
  if (sale && sale.kind === 'prices') {
    const q = (sale.plans || []).find(x => x.key === plan);
    // The prices go back up (owner, 2026-12-21); bought before then, a plan
    // keeps its price. "For good" until that day it stopped being true.
    if (q && sale.rise) return <div className="hz-saleline"><b>{q.now} until {sale.rise.day_short}:</b> then {q.was}. Subscribe now and keep {q.now}.</div>;
    return q ? <div className="hz-saleline"><b>Holiday price drop:</b> <s className="hz-was">{q.was}</s> {q.now}</div> : null;
  }
  const p = sale && (sale.plans || []).find(x => x.key === plan);
  // No code to advertise (2026-12-08: "advertise the new pricing" instead):
  // the plan's new, lower price with the old one struck, while it is lower.
  if (!p) {
    const was = ((me && me.was_prices) || {})[plan], now = ((me && me.prices) || {})[plan];
    return was && now ? <div className="pn-line"><b>New lower price:</b> <s className="was-price">{was}</s> {now}</div> : null;
  }
  return <div className="hz-saleline"><b>Holiday sale:</b> {p.sale} your first {p.per} with code <b>{sale.code}</b>, until {sale.last_day}.</div>;
}
function SaleStrip({ me }) {
  const sale = useSale(me);
  // What "hide" remembers: the code, or the new prices (which have none).
  // A rise is news of its own: hiding the price drop does not hide it.
  const code = sale ? (sale.code || ('prices:' + (sale.plans || []).map(p => p.now).join(',')
                                     + (sale.rise ? ':rise:' + sale.rise.day : ''))) : '';
  const readHidden = () => { try { return !!code && localStorage.getItem('hz_sale_hidden') === code; } catch { return false; } };
  const [hidden, setHidden] = useState(readHidden);
  useEffect(()=>{ setHidden(readHidden()); }, [code]);
  const [copied, setCopied] = useState(false);
  if (!sale || hidden) return null;
  const copy = async () => {
    try { await navigator.clipboard.writeText(sale.code); setCopied(true); setTimeout(()=>setCopied(false), 1600); } catch {}
  };
  const hide = () => { try { localStorage.setItem('hz_sale_hidden', code); } catch {} setHidden(true); };
  if (sale.kind === 'prices' && sale.rise) return (
    <div className="hz-salestrip" role="region" aria-label={'Prices go up ' + sale.rise.day}>
      <span className="hz-salestrip-t"><b>Prices go up {sale.rise.day}:</b> {(sale.plans || []).map((p, i) =>
        <span key={p.key}>{i ? ' · ' : ''}{p.label} <b>{p.now}</b>, then {p.was}</span>)}. The free plan ends that day, and the smallest plan becomes {sale.rise.free_next}. Subscribe before then to keep today&rsquo;s price.</span>
      <a className="rd-btn sm grad" href="/billing/paywall" style={{textDecoration:'none'}}>See plans</a>
      <button className="hz-salestrip-x" aria-label="Hide the price notice" onClick={hide}>×</button>
    </div>
  );
  if (sale.kind === 'prices') return (
    <div className="hz-salestrip" role="region" aria-label="Holiday price drop">
      <span className="hz-salestrip-t"><b>Holiday price drop:</b> {(sale.plans || []).map((p, i) =>
        <span key={p.key}>{i ? ' · ' : ''}{p.label} <s className="hz-was">{p.was}</s> <b>{p.now}</b></span>)}.</span>
      <a className="rd-btn sm grad" href="/billing/paywall" style={{textDecoration:'none'}}>See plans</a>
      <button className="hz-salestrip-x" aria-label="Hide the holiday price drop" onClick={hide}>×</button>
    </div>
  );
  return (
    <div className="hz-salestrip" role="region" aria-label="Holiday sale">
      <span className="hz-salestrip-t"><b>Holiday sale:</b> {sale.headline} with code <b className="hz-salestrip-code">{sale.code}</b> at checkout, until {sale.last_day}.</span>
      <button className="rd-btn sm" onClick={copy}>{copied ? 'Copied' : 'Copy code'}</button>
      <a className="rd-btn sm grad" href="/billing/paywall" style={{textDecoration:'none'}}>See plans</a>
      <button className="hz-salestrip-x" aria-label="Hide the holiday sale" onClick={hide}>×</button>
    </div>
  );
}

function AutopilotSection({ me, ap, onSaved, clips = {}, connections = [], captionsOn = false,
                           uploadsOn = true, onOpenScheduler = null, queue = [],
                           focus = 0, onFocused = null }) {
  const cfg = (ap && ap.config) || null;
  const [tab, setTab]   = useState('autopilot');     // 'autopilot' | 'edit'
  // Settings open or closed: this viewer's own choice, kept between visits.
  const [open, setOpen] = useState(()=>{ try { return localStorage.getItem('hz_ap_open') === '1'; } catch { return false; } });
  const toggleOpen = () => setOpen(v => { try { localStorage.setItem('hz_ap_open', v ? '0' : '1'); } catch {} return !v; });
  const secRef = useRef(null);
  // Sent here by a button that used to open the Autopilot tab (the chip on
  // Clip Review, the Scheduler): open the settings and bring the section into
  // view, then hand the parent its 0 back so coming back later does not scroll.
  useEffect(()=>{
    if (!focus) return;
    setOpen(true);
    setTimeout(()=>{ if (secRef.current) secRef.current.scrollIntoView({behavior:'smooth', block:'start'});
                     if (onFocused) onFocused(); }, 80);
  }, [focus]);
  const [busy, setBusy] = useState(false);
  const [ran, setRan]   = useState('');
  const [cap, setCap]   = useState(cfg ? cfg.caption_text : '');
  const [confirmClear, setConfirmClear] = useState(false);
  const [showAll, setShowAll] = useState(false);
  const [rowBusy, setRowBusy] = useState('');
  const [msg, setMsg] = useState('');
  // Somebody else's tab saved a new caption: follow it.
  useEffect(() => { if (cfg) setCap(cfg.caption_text); }, [cfg ? cfg.caption_text : '']);
  const isAdmin = !!(me && me.is_admin);

  // Held back with the Scheduler it feeds (/autopilot answers 503 while
  // UPLOADS_ENABLED is off), or not in this plan: the Editor around it already
  // says "coming soon" or shows the Pro card, so the section says nothing.
  // Admins are always through (uploadsOn).
  if (!uploadsOn) return null;
  if (me && me.plan_limits && !me.plan_limits.uploads && !isAdmin) return null;
  if (!cfg) return (
    <section className="apx apx-embed" id="editor-autopilot" ref={secRef} aria-label="Autopilot">
      <div className="apx-hero"><div className="hint">Loading Autopilot…</div></div>
    </section>);

  const on = !!cfg.enabled;
  // TikTok is not offered: its rules need the person to choose who can view,
  // the interactions and the disclosure, and agree, for EACH post, so it is
  // always posted by hand from the clip's Post button.
  const connected = (connections||[]).filter(c=>canPostTo(c) && c.id !== 'tiktok');
  const hasTiktok = (connections||[]).some(c=>c.id === 'tiktok' && c.connected);
  // Neither YouTube nor Instagram can be connected by this account yet.
  const autoHeld = (connections||[]).length > 0 && !(connections||[]).some(c=>c.id !== 'tiktok' && c.configured);
  const save = async (patch) => {
    setBusy(true);
    try {
      const r = await fetch('/autopilot', {method:'PUT', headers:{'Content-Type':'application/json'},
        body: JSON.stringify({...cfg, ...patch, tz_offset_min: -new Date().getTimezoneOffset()})});
      if (r.ok && onSaved) onSaved((await r.json()).config);
    } catch {}
    setBusy(false);
  };
  const call = async (url, key) => {
    setRowBusy(key); setMsg('');
    try {
      const r = await fetch(url, {method: 'POST'});
      const d = await r.json().catch(() => ({}));
      if (!r.ok) setMsg(d.detail || 'That did not work.');
      return r.ok ? d : null;
    } catch { setMsg('Could not reach the server.'); return null; }
    finally { setRowBusy(''); }
  };
  const removeClip = (c) => call('/autopilot/clips/' + c.id + '/remove', c.id);
  const restoreClip = (c) => call('/autopilot/clips/' + c.id + '/restore', c.id);
  // Retry a failed edit. The clip flips back to "Editing…" over the socket.
  const retryClip = (c) => call('/autopilot/clips/' + c.id + '/retry', c.id);
  const retryAll = async () => {
    const d = await call('/autopilot/retry-failed', 'retry');
    if (d) setMsg(d.retrying ? 'Retrying ' + d.retrying + ' clip' + (d.retrying === 1 ? '' : 's') + '.' : 'Nothing to retry.');
  };
  const clearQueue = async () => {
    const d = await call('/autopilot/clear', 'all');
    setConfirmClear(false);
    if (d) setMsg(d.removed ? 'Cleared ' + d.removed + ' clip' + (d.removed === 1 ? '' : 's') + '.' + (d.kept_posted ? ' ' + d.kept_posted + ' already posted, left as they are.' : '') : 'Nothing to clear.');
  };
  const runNow = async () => {
    setRan('');
    try { const r = await fetch('/autopilot/run', {method:'POST'}); setRan(r.ok ? 'Started. Watch the activity list.' : 'Could not start.'); }
    catch { setRan('Could not reach the server.'); }
  };

  // What Autopilot is doing to the clips you have ACCEPTED, from live state.
  const st = c => (c.autopilot && c.autopilot.status) || '';
  const accepted = Object.values(clips || {}).filter(c => c.status === 'approved');
  const editing   = accepted.filter(c => st(c) === 'rendering');
  const scheduled = accepted.filter(c => st(c) === 'scheduled');
  const failed    = accepted.filter(c => st(c) === 'failed');
  const waiting   = accepted.filter(c => (!st(c) || st(c) === 'waiting_file') && c.has_file);
  // What it has touched (newest first), then what is still WAITING its turn
  // (oldest first, the order a pass takes them) so any of them can be X'd out.
  const touchedAll = [
    ...accepted.filter(c => st(c)).sort((a, b) => ((b.autopilot||{}).at || 0) - ((a.autopilot||{}).at || 0)),
    ...waiting.slice().sort((a, b) => (a.approved_at || 0) - (b.approved_at || 0))];
  const touched   = showAll ? touchedAll.slice(0, 80) : touchedAll.slice(0, 8);
  // Posted or posting: it has gone out (or is going), so it has no X. The queue
  // is the App's live state, so this follows the poster with no refresh.
  const itemOf = c => (queue || []).find(i => i.id === (c.autopilot || {}).item_id);
  const sentOut = c => { const i = itemOf(c); return !!i && (i.status === 'posted' || i.status === 'posting'); };
  const clearable = waiting.length + editing.length + failed.length
    + scheduled.filter(c => !sentOut(c)).length;
  const total = editing.length + scheduled.length + failed.length + waiting.length;
  const pct = total ? Math.round(100 * (scheduled.length + failed.length) / total) : 0;
  const working = editing.length > 0;
  const n = waiting.length;

  const heroLine = working ? 'Editing your accepted clips now. Each finished one lands in the Scheduler on its own.'
    : on ? (n ? 'Picking up your accepted clips…' : 'Every clip you accept is edited and added to the Scheduler automatically.')
    : n ? 'Turn it on and Highlightz will edit your ' + n + ' accepted clip' + (n === 1 ? '' : 's') + ' and add ' + (n === 1 ? 'it' : 'them') + ' to the Scheduler.'
    : 'Turn it on and every clip you accept is edited and added to the Scheduler automatically.';

  // The caption as it will read, from the newest accepted clip (or an example).
  // Braces are matched with [{] / [}] classes: this page is a Python string, so
  // the script keeps to no backslashes at all.
  const sample = accepted[0] || {clip_title: 'Insane 1v4 ace', channel: 'yourchannel', game: ''};
  const preview = String(cap || '')
    .replace(/[{]title[}]/g, sample.clip_title || sample.stream_title || '')
    .replace(/[{]channel[}]/g, sample.channel || '')
    .replace(/[{]game[}]/g, String(sample.game || '').replace(/ /g, ''))
    .replace(/ +/g, ' ').trim();
  const addTag = (tag) => { const v = (cap ? cap.replace(/ +$/, '') + ' ' : '') + tag; setCap(v); save({caption_text: v}); };

  // No slide in or out and no whoosh on any template (owner, 2026-09-30), so
  // the old "Clean" (which only took those away) is now just Suggested.
  const TPL = [['suggested','Suggested'],['fill','Fill the screen']];
  const TPL_DESC = {suggested:'The whole clip over a blurred backdrop, with captions.',
                    fill:'The clip cropped to fill the vertical frame, with captions.'};
  const WHEN = [['now','Right away','As soon as each clip is edited'],
                ['spaced','Spread out','One every few hours'],
                ['daily','Once a day','At the time you pick']];

  return (
    <section className="apx apx-embed" id="editor-autopilot" ref={secRef} aria-label="Autopilot">
          <div className={'apx-hero' + (on ? ' on' : '')}>
            <div className="apx-hero-top">
              <span className="apx-ico"><Icon name="zap" size={24}/></span>
              <div className="apx-hero-tx">
                <h2>Autopilot <span className={'apx-pill ' + (working ? 'work' : on ? 'on' : 'off')}>{working ? 'Working' : on ? 'On' : 'Off'}</span></h2>
                <p>{heroLine}</p>
              </div>
              <button className={'ap-switch' + (on ? ' on' : '')} role="switch" aria-checked={on} disabled={busy}
                onClick={()=>save({enabled: !on})} aria-label="Autopilot on or off"><i/></button>
            </div>
            <div className="apx-flow">
              <div className="apx-step"><b>{waiting.length}</b><span>Accepted, ready</span></div>
              <span className="apx-arrow"><Icon name="chevron" size={16}/></span>
              <div className="apx-step work"><b>{editing.length}</b><span>Being edited</span></div>
              <span className="apx-arrow"><Icon name="chevron" size={16}/></span>
              <div className="apx-step done"><b>{scheduled.length}</b><span>In the Scheduler</span></div>
            </div>
            {on && total > 0 && <div className="apt-bar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow={pct}><i style={{transform: 'scaleX(' + (pct / 100) + ')'}}/></div>}
            {failed.length > 0 && <div className="apx-fail">
              <span>{failed.length} clip{failed.length === 1 ? '' : 's'} could not be edited. The reason is in the activity list.</span>
              <button className="rd-btn sm" disabled={rowBusy === 'retry'} onClick={retryAll}>Retry {failed.length === 1 ? 'it' : 'all'}</button>
            </div>}
            <div className="apx-actions">
              <button className={'rd-btn sm' + (open ? ' on' : '')} onClick={toggleOpen}
                aria-expanded={open} aria-controls="editor-autopilot-more">
                <Icon name="cog" size={13}/>&nbsp;{open ? 'Hide settings' : 'Settings'}</button>
              <button className="rd-btn sm" onClick={runNow} disabled={busy}
                title="Every clip accepted in the last 30 days that has a video and is not in the Scheduler yet">
                Go through my accepted clips now
              </button>
              {ran && <span className="sc-sub">{ran}</span>}
              {!confirmClear && <button className="rd-btn sm danger" onClick={()=>setConfirmClear(true)} disabled={busy || !clearable}
                title="Take every clip Autopilot has not finished out of the queue">Clear queue</button>}
            </div>
            {confirmClear && <div className="apx-confirm" role="alertdialog">
              <span>Clear {clearable} clip{clearable === 1 ? '' : 's'}? They will not be edited, and posts Autopilot queued that have not gone out are removed from the Scheduler. Anything already posted is left alone.</span>
              <button className="rd-btn sm danger" onClick={clearQueue} disabled={rowBusy === 'all'}>{rowBusy === 'all' ? 'Clearing…' : 'Yes, clear it'}</button>
              <button className="rd-btn sm" onClick={()=>setConfirmClear(false)}>Keep</button>
            </div>}
            {msg && <div className="sc-sub">{msg}</div>}
          </div>

        {open && <div className="apx-more" id="editor-autopilot-more">
        <div className="apx-tabs" role="tablist">
          <button className={tab==='autopilot'?'on':''} role="tab" aria-selected={tab==='autopilot'} onClick={()=>setTab('autopilot')}>
            <Icon name="zap" size={14}/>Posting and activity</button>
          <button className={tab==='edit'?'on':''} role="tab" aria-selected={tab==='edit'} onClick={()=>setTab('edit')}>
            <Icon name="sparkles" size={14}/>Auto Edit settings</button>
        </div>

        {tab === 'autopilot' &&
          <div className="apx-cols">
            <div className="apx-card">
              <h3>Setup</h3>
              <section className="apx-sec">
                <span className="apx-n">1</span>
                <div className="apx-sb">
                  <h4>Where should it post?</h4>
                  {connected.length === 0
                    ? (autoHeld
                      // YouTube/Instagram not open to this account yet
                      // (PUBLIC_PLATFORMS): do not send them to a "soon" chip.
                      ? <div className="hint">Automatic posting to YouTube and Instagram is coming soon. Until then Autopilot edits each clip and puts it in the Scheduler, ready for you to post to TikTok with one press.</div>
                      : <div className="hint">No account connected yet. Connect {autoPosting(connections).or} in Settings. Until then Autopilot still edits each clip and puts it in the Scheduler as a reminder.{autoPosting(connections).soonLine}</div>)
                    : <div className="sc-pchips">
                        {connected.map(c=>{ const picked = cfg.platforms.includes(c.id); return (
                          <button key={c.id} className={'sc-pchip'+(picked?' on':'')} disabled={busy}
                            onClick={()=>save({platforms: picked ? cfg.platforms.filter(p=>p!==c.id) : [...cfg.platforms, c.id]})}>
                            {picked ? '✓ ' : ''}{c.label}
                          </button>); })}
                      </div>}
                  {hasTiktok && <div className="hint">TikTok is posted by you, not by Autopilot: TikTok asks you to choose who can view each video and agree to its terms every time. Use <b>Post</b> on any clip in the Clip Library.</div>}
                </div>
              </section>
              <section className="apx-sec">
                <span className="apx-n">2</span>
                <div className="apx-sb">
                  <h4>When should it post?</h4>
                  <div className="apx-opts" role="radiogroup" aria-label="When to post">
                    {WHEN.map(([k,l,d])=>(
                      <button key={k} role="radio" aria-checked={cfg.timing===k} className={'apx-opt' + (cfg.timing===k ? ' on' : '')}
                        disabled={busy} onClick={()=>save({timing:k})}><b>{l}</b><span>{d}</span></button>
                    ))}
                  </div>
                  {cfg.timing==='spaced' && <div className="ap-row">
                    <span>Post one every</span>
                    <select className="ed-in" value={cfg.spacing_h} disabled={busy} onChange={e=>save({spacing_h:+e.target.value})}>
                      {[1,2,3,4,6,8,12,24].map(h=><option key={h} value={h}>{h} hour{h>1?'s':''}</option>)}
                    </select>
                  </div>}
                  {cfg.timing==='daily' && <div className="ap-row">
                    <span>Post at</span>
                    <input className="ed-in" type="time" value={cfg.daily_at} disabled={busy} onChange={e=>save({daily_at:e.target.value})}/>
                    <span className="sc-sub">your local time</span>
                  </div>}
                </div>
              </section>
              <section className="apx-sec">
                <span className="apx-n">3</span>
                <div className="apx-sb">
                  <h4>What should the caption say?</h4>
                  <input className="ed-in" value={cap} disabled={busy} maxLength={2200} onChange={e=>setCap(e.target.value)}
                    onBlur={()=>{ if (cap !== cfg.caption_text) save({caption_text: cap}); }}/>
                  <div className="apx-tags">
                    <span className="hint">Add:</span>
                    {['{title}','{channel}','{game}'].map(t=>(
                      <button key={t} className="sc-pchip" disabled={busy} onClick={()=>addTag(t)}>{t}</button>))}
                  </div>
                  <div className="apx-prev-l">How it will read</div>
                  <div className="apx-prev">{preview || 'Your caption is empty.'}</div>
                </div>
              </section>
            </div>

            <div className="apx-card">
              <div className="apx-card-h"><h3>Activity</h3>
                {onOpenScheduler && <button className="rd-btn sm" onClick={onOpenScheduler}>Open the Scheduler</button>}</div>
              {touched.length === 0
                ? <div className="apx-empty">
                    <span><Icon name="film" size={24}/></span>
                    <b>Nothing yet</b>
                    <span>Accept a clip in Clip Review, or switch Autopilot on to go through the ones you already have.</span>
                  </div>
                : <div className="apt-list">
                    {touched.map(c=>(
                      <div key={c.id} className="apt-row">
                        <b>{c.channel} &middot; {c.clip_title || c.stream_title || 'Highlight'}</b>
                        <span className="apt-act">
                          <span className={'apt-pill ' + st(c)}>{sentOut(c) ? (itemOf(c).status === 'posting' ? 'Posting…' : 'Posted') : aptLabel(c)}</span>
                          {st(c) === 'failed' &&
                            <button className="rd-btn sm" disabled={rowBusy === c.id} onClick={()=>retryClip(c)}>Retry</button>}
                          {st(c) === 'skipped'
                            ? <button className="rd-btn sm" disabled={rowBusy === c.id} onClick={()=>restoreClip(c)}>Add back</button>
                            : !sentOut(c) && <button className="apt-x" disabled={rowBusy === c.id} onClick={()=>removeClip(c)}
                                aria-label="Remove this clip from Autopilot" title="Remove from Autopilot"><Icon name="x" size={14}/></button>}
                        </span>
                        {st(c) === 'failed' && c.autopilot.error && <em>{c.autopilot.error}</em>}
                        {st(c) === 'scheduled' && c.autopilot.note && <em className="note">{c.autopilot.note}</em>}
                      </div>))}
                    {touchedAll.length > 8 && <button className="rd-btn sm" style={{marginTop:12}} onClick={()=>setShowAll(v=>!v)}>
                      {showAll ? 'Show fewer' : 'Show all ' + touchedAll.length}</button>}
                  </div>}
            </div>
          </div>}

        {tab === 'edit' && <div className="apx-card">
          <div className="apx-card-h"><div>
            <h3 style={{marginBottom:4}}>Auto Edit</h3>
            <div className="hint">How every automatic edit looks. Nothing to pick per clip: it is fully automatic once a clip is accepted.</div>
          </div></div>
          {isAdmin
            ? <div className="apt-tpls" role="radiogroup" aria-label="Auto Edit template">
                {TPL.map(([k,l])=>(
                  <button key={k} role="radio" aria-checked={cfg.edit_template===k} disabled={busy}
                    className={'apt-tpl' + (cfg.edit_template===k ? ' on' : '')} onClick={()=>save({edit_template:k})}>
                    <span className={'apt-prev ' + k}><i/></span>
                    <b>{l}{k==='suggested' && <small>Recommended</small>}</b>
                    <span>{TPL_DESC[k]}</span>
                  </button>))}
              </div>
            : <div className="apx-sb" style={{marginTop:16}}>
                <h4>Style</h4>
                <div className="apx-opts">
                  {[['full','Full Frame'],['blur','Blur Bars'],['punch','Punch In'],['hook','Hook Title']].map(([k,l])=>(
                    <button key={k} className={'apx-opt' + (cfg.template===k ? ' on' : '')} disabled={busy} onClick={()=>save({template:k})}><b>{l}</b></button>
                  ))}
                </div>
              </div>}
          <section className="apx-sec" style={{marginTop:24}}>
            <div className="apx-sb">
              <h4>Extras</h4>
              <div className="sc-pchips">
                {/* Auto Edit's own switches for the plan-based edit (admins); the
                    legacy ones for everybody else. Captions sit at the BOTTOM of
                    the frame, the title (if you want one) at the top. */}
                <button className={'sc-pchip'+((isAdmin ? cfg.edit_title : cfg.title)?' on':'')} disabled={busy}
                  onClick={()=>save(isAdmin ? {edit_title:!cfg.edit_title} : {title:!cfg.title})}>
                  {(isAdmin ? cfg.edit_title : cfg.title) ? '✓ ' : ''}Title at the top
                </button>
                {(captionsOn || isAdmin) && <button className={'sc-pchip'+((isAdmin ? cfg.edit_captions : cfg.captions)?' on':'')} disabled={busy}
                  onClick={()=>save(isAdmin ? {edit_captions:!cfg.edit_captions} : {captions:!cfg.captions})}>
                  {(isAdmin ? cfg.edit_captions : cfg.captions) ? '✓ ' : ''}Auto-captions at the bottom
                </button>}
              </div>
              {isAdmin && <div className="hint">Used by Autopilot and by Auto Edit in the Editor. Captions are on by default; the title is off.</div>}
              <LanguagePicker me={me} label="Captions and titles in"/>
              {isAdmin && cfg.edit_captions && ap && ap.captions_available === false && <div className="ed-warn">
                Captions are switched off on the server (CAPTIONS_ENABLED), so edits are made without them.</div>}
            </div>
          </section>
          {ap && ap.font_ok === false && <div className="ed-warn" style={{marginTop:16}}>The server has no font for titles and captions, so clips render without text. (Admin: set AUTOPILOT_FONT.)</div>}
        </div>}
        </div>}
    </section>
  );
}

// What the Pro card on the Scheduler may promise: only the posting platforms
// open to ordinary accounts (/me.features.posting, from PUBLIC_PLATFORMS). It
// used to promise YouTube and Instagram auto-posting to Free users while both
// were still "coming soon" (audit, 2026-10-20).
const PITCH_NAMES = {youtube: 'YouTube', instagram: 'Instagram', tiktok: 'TikTok', x: 'X'};
// The ones posted to with nobody in the loop. TikTok is never one. X joined
// on 2026-11-18 and is only in a list here when the server offers it.
const AUTO_IDS = ['youtube', 'instagram', 'x'];
function pitchList(xs) { return xs.length < 2 ? xs.join('') : xs.slice(0, -1).join(', ') + ' and ' + xs[xs.length - 1]; }
// The platforms Highlightz posts to BY ITSELF (never TikTok) that THIS account
// may connect, and the ones still "soon" for it (PUBLIC_PLATFORMS). Every
// line that names them reads from here: YouTube opened ahead of Instagram
// (2026-11-18) and "YouTube and Instagram" stopped being one fact. With
// neither open the old wording stands, as it did while only TikTok was.
function autoPosting(connections) {
  const cs = (connections || []).filter(c => AUTO_IDS.includes(c.id));
  const pick = ok => AUTO_IDS.filter(id => cs.some(c => c.id === id && ok(c))).map(id => PITCH_NAMES[id]);
  const open = pick(c => c.configured), soon = pick(c => !c.configured);
  return {open, soon,
          and: pitchList(open) || 'YouTube and Instagram',
          or: open.length ? open.join(' or ') : 'Instagram or YouTube',
          // "Instagram is coming soon." only once something else is open;
          // with nothing open the screens already say so in their own words.
          soonLine: open.length && soon.length ? ' ' + pitchList(soon) + (soon.length > 1 ? ' are' : ' is') + ' coming soon.' : '',
          // What YouTube does with an upload until it has audited the app.
          note: ((connections || []).find(c => c.id === 'youtube') || {}).private_note || ''};
}
function schedulerPitch(open) {
  const auto = AUTO_IDS.filter(p => open.includes(p)).map(p => PITCH_NAMES[p]);
  const tiktok = open.includes('tiktok');
  const soon = ['youtube', 'tiktok', 'instagram'].filter(p => !open.includes(p)).map(p => PITCH_NAMES[p]);
  let s;
  if (auto.length) s = 'Connect ' + pitchList(auto) + ' and have every clip you export posted for you at the time you pick' + (tiktok ? ', and post to TikTok with one press.' : '.');
  else if (tiktok) s = 'Give every clip you export a time and a caption, and post it to TikTok with one press.';
  else s = 'Give every clip you export a time and a caption, ready for when posting opens.';
  if (soon.length) s += ' ' + pitchList(soon) + (soon.length > 1 ? ' are' : ' is') + ' coming soon.';
  return s + ' Included with Pro, with the Editor and the VOD scanner.';
}

function ScheduleScreen({ me, queue = [], clips = {}, platforms = [], connections = [], uploadsOn = true, autopilot = null, onAutopilot = null, captionsOn = false, onPostNow = null, onOpenAutopilot = null }) {
  const [weekStart, setWeekStart] = useState(()=>weekStartOf(new Date()));
  const [openId, setOpenId] = useState(null);
  const [slotAt, setSlotAt] = useState(null);      // {day, slot} being filled
  const [adding, setAdding] = useState(false);    // the any-clip picker
  const [postingNow, setPostingNow] = useState(false);   // the pick-a-clip step of Post now
  const drop = (id) => fetch('/publish/schedule/'+id, {method:'DELETE'}).catch(()=>{});

  const items = queue || [];
  const inbox = items.filter(i=>!i.due_at && (i.status === 'pending' || i.status === 'failed'));
  // A clip posted straight away (Post now, from the Clip Library or here) has
  // no time slot, so it used to vanish from this screen once it went out
  // (owner, 2026-12-07). It sits on the week at the moment it was posted:
  // its last result's time, or when it was sent while it is still posting.
  // Display only: its chip cannot be dragged (posting and posted never can).
  const wentOutAt = i => Math.max(i.created_at || 0,
    ...Object.values(i.results || {}).map(r => (r && r.at) || 0));
  const scheduled = items
    .filter(i => i.due_at > 0 || i.status === 'posting' || i.status === 'posted')
    .map(i => i.due_at > 0 ? i : {...i, due_at: wentOutAt(i)});
  // Derived from the queue, not copied: a result arriving over the socket
  // updates the open drawer in place.
  const openItem = items.find(i=>i.id === openId) || null;

  // A drop lands on the half hour it was dropped on — the grid has a time
  // under every cell, so there is no time of day to preserve and no default
  // hour to guess. Local wall clock, resolved to an instant here; due_at is
  // epoch seconds on the wire and the browser is the only thing that knows
  // the user's zone.
  const at = async (id, when) => {
    await fetch('/publish/schedule/'+id, {method:'PATCH',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({due_at: Math.floor(when.getTime()/1000)})}).catch(()=>{});
  };
  const move = (id, d, slot) => at(id, slotTime(d, slot));
  const fillSlot = (it, when) => { setSlotAt(null); at(it.id, when); };

  // Held back with the Clip Editor it is fed by (the API answers 503 while
  // UPLOADS_ENABLED is off). The shared page, like the Clip Editor's and
  // Autopilot's; before the plan gate, as theirs are, so nobody is asked to pay
  // for something that is not open yet (2026-09-30 audit: Pro users saw the
  // full calendar with a warning and an "Add a clip" that could not work).
  if (!uploadsOn) {
    return (
      <div className="rd-scroll">
        <UnderConstruction theme="violet" icon="clock" title="Scheduler is coming soon">
          Connect YouTube and Instagram once, give each clip a time, and Highlightz posts it
          for you with your caption. TikTok you post yourself, from the clip. It is built and
          in testing — we'll switch it on together with the Clip Editor and Autopilot.
        </UnderConstruction>
      </div>
    );
  }

  // Plan gate mirrors the backend 403 with an upgrade card, the same shape
  // as the Clip Editor's. After every hook, so hook order stays stable.
  if (me && me.plan_limits && !me.plan_limits.uploads && !me.is_admin) {
    return (
      <div className="rd-scroll">
        <div className="rd-card glass" style={{textAlign:'center',padding:'48px 24px'}}>
          <div style={{marginBottom:12,color:'var(--acc)'}}><Icon name="clock" size={40}/></div>
          <h3 style={{fontSize:17,marginBottom:8,justifyContent:'center'}}>Scheduler is a Pro feature</h3>
          <div className="desc" style={{maxWidth:460,margin:'0 auto 20px'}}>
            {schedulerPitch((me.features || {}).posting || [])}
          </div>
          <a href="/billing/portal" className="rd-btn grad" style={{textDecoration:'none',display:'inline-flex',gap:8,alignItems:'center'}}>
            <Icon name="zap" size={14}/>Upgrade to Pro — {((me||{}).prices||{}).pro || '$25/month'}
          </a>
          <SaleLine me={me}/>
        </div>
      </div>
    );
  }

  return (
    // rd-scroll, NOT rd-wrap. `.rd-screen` is a fixed-height flex column with
    // overflow:hidden, so every screen brings its own scroller —
    // `.rd-scroll{flex:1;overflow-y:auto;min-height:0}` is the one they all
    // use. This screen was the only one on `rd-wrap`, which matches no rule
    // in the stylesheet at all, so it could never scroll. The month grid fit
    // inside the viewport and hid it; the taller week grid did not, and the
    // bottom of the Scheduler became unreachable (measured 2026-09-19: 1178px
    // of content in an 832px box).
    <div className="rd-scroll">
      {/* First run only: the three steps say where clips come from and what
          to do with them. Once there is a clip the calendar says it. */}
      {items.length === 0 && <div className="rd-how">
        {[['plus','1','Add a clip','Press Add a clip here, or Add to Scheduler after exporting in the Editor.'],
          ['chat','2','Write it once','One caption, reused for every platform. We check it fits before it goes out.'],
          ['clock','3','Post it','Click a half hour in the week, or drag a clip onto one. Connected ' + autoPosting(connections).and + ' accounts are posted to for you; TikTok and the rest get a reminder and one-tap share.']
        ].map(([icon,n,title,body])=>(
          <div className="rd-step" key={n}>
            <span className="sn">{n}</span>
            <div>
              <div className="st"><Icon name={icon} size={13}/> {title}</div>
              <div className="sb">{body}</div>
            </div>
          </div>
        ))}
      </div>}

      <AccountChips me={me} connections={connections}/>
      {autopilot && autopilot.config && <div className="sc-addrow">
        <span className="sc-sub">Autopilot is <b>{autopilot.config.enabled ? 'on' : 'off'}</b>.</span>
        {onOpenAutopilot && <button className="rd-btn sm" onClick={onOpenAutopilot}>
          <Icon name="zap" size={13}/>Open Autopilot</button>}
      </div>}

      {/* Always visible, unlike the tray below it, which hides when empty:
          the tray is where exports land, and this is how anything else gets
          in. A user with an empty queue is exactly who needs the button. */}
      <div className="sc-addrow">
        <button className="rd-btn sm grad" onClick={()=>setAdding(true)}>
          <Icon name="plus" size={13}/>Add a clip
        </button>
        {onPostNow && <button className="rd-btn sm" onClick={()=>setPostingNow(true)}>
          <Icon name="upload" size={13}/>Post a clip now
        </button>}
        <span className="sc-sub">Post any clip Highlightz caught &mdash; no trip through the editor needed.</span>
      </div>

      <InboxTray items={inbox} onOpen={it=>setOpenId(it.id)}/>
      <WeekCalendar weekStart={weekStart} onWeek={setWeekStart} items={scheduled}
        onOpen={it=>setOpenId(it.id)} onMove={move} onSlot={(day, slot)=>setSlotAt({day, slot})}/>

      <SlotPicker at={slotAt} items={inbox} onPick={fillSlot} onClose={()=>setSlotAt(null)}/>
      {adding && <AddClipPicker clips={clips} items={items} onClose={()=>setAdding(false)}/>}
      {postingNow && <AddClipPicker clips={clips} items={items} mode="now"
        onPick={c=>{ setPostingNow(false); onPostNow && onPostNow(c); }} onClose={()=>setPostingNow(false)}/>}
      {openItem && <ScheduleDrawer item={openItem} platforms={platforms} connections={connections}
        onClose={()=>setOpenId(null)} onDrop={drop} onPostNow={onPostNow}/>}
    </div>
  );
}

// One line on a Clip Editor card while its Auto Edit renders on the server,
// and once it has finished or failed (owner, 2026-12-07: you could not see the
// progress of an edit after closing the editor).
const AE_STAGE = { captions: 'writing captions', render: 'rendering the video' };
function AutoEditLine({ job }) {
  if (!job || !job.status) return null;
  const at = job.at ? new Date(job.at * 1000).toLocaleTimeString([], {hour: 'numeric', minute: '2-digit'}) : '';
  if (job.status === 'rendering')
    return <div className="ae-line working"><span className="ae-dot"/>Auto-editing: {AE_STAGE[job.stage] || 'getting ready'}{at ? ' · started ' + at : ''}</div>;
  if (job.status === 'ready')
    return <div className="ae-line ok">Auto-edit ready{at ? ' at ' + at : ''}. It is the Edited clip in this list.</div>;
  if (job.status === 'failed')
    return <div className="ae-line bad" title={job.error || ''}>Auto-edit failed{job.error ? ': ' + job.error : ''}</div>;
  return null;
}

function UploadScreen({ me, uploadsOn = true, importOn = false, captionsOn = false, platforms = [],
                        openUpload = null, onOpened = null, autopilotSection = null, onOpenScheduler = null }) {
  const [uploads, setUploads] = useState([]);
  const [quota, setQuota]     = useState(null);
  const [over, setOver]       = useState(false);
  const [prog, setProg]       = useState({});   // localId -> {name, pct, err}
  const [err, setErr]         = useState('');
  const fileRef = useRef(null);
  const [editing, setEditing] = useState(null);
  const [showHow, setShowHow] = useState(false);

  const load = useCallback(()=>{
    // Don't call an endpoint that is deliberately 503ing: when only the import
    // half is live this screen still mounts, and a pointless failing request
    // on every reconnect is noise in the logs for no gain. Nor one that 403s:
    // a plan without the editor sees the upgrade card, and /uploads refuses it
    // (audit, 2026-11-24).
    if(!uploadsOn) return;
    if(me && me.plan_limits && !me.plan_limits.uploads && !me.is_admin) return;
    fetch('/uploads').then(r=>r.ok?r.json():null).then(d=>{
      if(!d) return;
      setUploads(d.uploads||[]);
      setQuota(d.quota||null);
    }).catch(()=>{});
  },[uploadsOn, !!(me && ((me.plan_limits && me.plan_limits.uploads) || me.is_admin))]);

  // Mount + every WS reconnect (deploy, sleep, network blip). Without the
  // hz_refetch listener the library would silently go stale after a restart.
  useEffect(()=>{
    load();
    window.addEventListener('hz_refetch', load);
    return ()=>window.removeEventListener('hz_refetch', load);
  },[load]);

  // Arriving from a clip card's "Edit clip". The parent has already copied the
  // file into the library and switched the route here; this is the last step —
  // open the editor on it, and hand the parent back its null so navigating
  // away and returning does not re-open the same clip.
  //
  // Also inserts the record directly rather than waiting for `load()`: this
  // screen mounts at the same moment, and opening the editor on an upload the
  // list has not fetched yet would otherwise race.
  useEffect(()=>{
    if(!openUpload) return;
    setUploads(p=>p.some(u=>u.id===openUpload.id)?p:[openUpload,...p]);
    setEditing(openUpload);
    onOpened && onOpened();
  },[openUpload]);

  // Auto Edit renders, so one that keeps going after the editor is closed
  // still shows on its card (owner, 2026-12-07). Read on open and on every
  // reconnect (hz_refetch); followed live over upload_auto_edit in between.
  const [aeJobs, setAeJobs] = useState({});    // upload id -> {status, stage, at, error}
  // Only for an account the Editor is open to, like load() above: a plan
  // without it was refused (403) on every open and every reconnect (site
  // audit, 2026-12-14; the November audit's rule, broken on 2026-12-07).
  const editorOpen = !!(uploadsOn && me && ((me.plan_limits && me.plan_limits.uploads) || me.is_admin));
  useEffect(()=>{
    if(!editorOpen) return;
    let gone = false;
    const loadJobs = ()=>{
      fetch('/uploads/auto-edits').then(r=>r.ok?r.json():null)
        .then(d=>{ if(!gone && d) setAeJobs(d.jobs || {}); }).catch(()=>{});
    };
    loadJobs();
    window.addEventListener('hz_refetch', loadJobs);
    return ()=>{ gone = true; window.removeEventListener('hz_refetch', loadJobs); };
  },[editorOpen]);

  // Live updates from the user's OTHER tabs — upload on your laptop, see it
  // appear on your phone without a refresh.
  useEffect(()=>{
    const onWs = e=>{
      try{
        const m = JSON.parse(e.detail);
        if(m.event==='upload_added'){
          setUploads(p=>p.some(u=>u.id===m.upload.id)?p:[m.upload,...p]);
          if(m.quota) setQuota(m.quota);
        } else if(m.event==='upload_removed'){
          edCacheForget(m.upload_id);
          setUploads(p=>p.filter(u=>u.id!==m.upload_id));
          setAeJobs(p=>{ if(!p[m.upload_id]) return p; const n = {...p}; delete n[m.upload_id]; return n; });
          if(m.quota) setQuota(m.quota);
        } else if(m.event==='upload_auto_edit' && m.upload_id){
          setAeJobs(p=>({...p, [m.upload_id]: m.job || {}}));
        }
      }catch{}
    };
    window.addEventListener('hz_ws', onWs);
    return ()=>window.removeEventListener('hz_ws', onWs);
  },[]);

  // XHR rather than fetch: fetch gives no upload progress, and these files are
  // big enough that a silent 60-second wait reads as a broken page.
  const sendOne = (file) => new Promise(resolve=>{
    const localId = Math.random().toString(36).slice(2);
    setProg(p=>({...p,[localId]:{name:file.name,pct:0}}));
    const fd = new FormData();
    fd.append('file', file);
    const xhr = new XMLHttpRequest();
    xhr.open('POST','/uploads');
    xhr.upload.onprogress = ev=>{
      if(!ev.lengthComputable) return;
      const pct = Math.round(ev.loaded/ev.total*100);
      setProg(p=>p[localId]?{...p,[localId]:{...p[localId],pct}}:p);
    };
    xhr.onload = ()=>{
      if(xhr.status>=200 && xhr.status<300){
        // The WS event also delivers this; de-dupe by id so the optimistic
        // insert and the broadcast can't produce two cards.
        try{
          const up = JSON.parse(xhr.responseText);
          // The server keeps these exact bytes: the editor plays this File
          // instead of downloading it back (edFetchWhole).
          edMemPut(up.id, file, 'upload'); edCachePut(up.id, file);
          setUploads(p=>p.some(u=>u.id===up.id)?p:[up,...p]);
          // Open the editor on the clip that just landed. Uploading is a means
          // to editing, so making the user find a button afterwards is pure
          // friction. Only the first of a batch opens, so dropping five files
          // doesn't fight the user for the screen.
          setEditing(prev => prev || up);
        }catch{}
        setProg(p=>{const n={...p};delete n[localId];return n;});
        load();
      } else {
        let msg = 'Upload failed';
        try{ msg = JSON.parse(xhr.responseText).detail || msg; }catch{}
        setProg(p=>p[localId]?{...p,[localId]:{...p[localId],err:msg}}:p);
        setErr(msg);
      }
      resolve();
    };
    xhr.onerror = ()=>{
      setProg(p=>p[localId]?{...p,[localId]:{...p[localId],err:'Network error'}}:p);
      resolve();
    };
    xhr.send(fd);
  });

  // Sequential, not parallel: the box has 1 vCPU and a 2 GB RAM ceiling, and
  // three concurrent 300 MB uploads is how you starve the clipping workers.
  const send = async (files) => {
    setErr('');
    for(const f of Array.from(files)) await sendOne(f);
  };

  const onDrop = e=>{
    e.preventDefault(); setOver(false);
    if(e.dataTransfer.files?.length) send(e.dataTransfer.files);
  };

  const del = async id=>{
    const r = await fetch('/uploads/'+id,{method:'DELETE'});
    if(r.ok){ edCacheForget(id); setUploads(p=>p.filter(u=>u.id!==id)); load(); }
  };

  // Plan gate mirrors the backend 403 with an upgrade card rather than a form
  // that errors. After every hook, so hook order stays stable while /me loads.
  if (me && me.plan_limits && !me.plan_limits.uploads) {
    return (
      <div className="rd-scroll">
        <div className="rd-settings">
          <div className="rd-section-title"><h2>Editor</h2></div>
          <div className="rd-card glass" style={{textAlign:'center',padding:'48px 24px'}}>
            <div style={{marginBottom:12,color:'var(--acc)'}}><Icon name="upload" size={40}/></div>
            <h3 style={{fontSize:17,marginBottom:8,justifyContent:'center'}}>The Editor is a Pro feature</h3>
            <div className="desc" style={{maxWidth:460,margin:'0 auto 20px'}}>
              Edit clips for vertical here, or switch on Autopilot and every clip you accept is
              edited and added to the Scheduler for you. Included with Pro, along with the VOD
              scanner, 10 monitored streams and a 200-clip queue.
            </div>
            <a href="/billing/portal" className="rd-btn grad" style={{textDecoration:'none',display:'inline-flex',gap:8,alignItems:'center'}}>
              <Icon name="zap" size={14}/>Upgrade to Pro — {((me||{}).prices||{}).pro || '$25/month'}
            </a>
            <SaleLine me={me}/>
          </div>
        </div>
      </div>
    );
  }

  const pct = quota && quota.limit ? Math.min(100, Math.round(quota.used/quota.limit*100)) : 0;
  const running = Object.entries(prog);
  const hasClips = uploads.length>0;
  const pickFile = ()=>fileRef.current&&fileRef.current.click();

  // One screen, three things on it: a header with two buttons, a place to
  // drop a file, and the clips. The walkthrough lives behind "How it works"
  // (owner, 2026-09-16: "I dont want the tut on the top I want it to be a
  // button to tell people if they need it").
  return (
    <div className="rd-scroll">
      <div className="rd-settings edp">
        {/* No second "Clip Editor" heading: the page header above already says
            it. The bar carries what is HERE (how many clips) and the two things
            to do. */}
        <div className="edp-bar rd-lib-head">
          <div className="edp-count">
            <span className="edp-ic"><Icon name="film" size={16}/></span>
            <div>
              <b>{uploadsOn && hasClips ? uploads.length + ' clip' + (uploads.length===1?'':'s') : 'Your clips'}</b>
              <span>{hasClips ? 'Pick one to edit it, or add another.' : 'Add a clip to open the editor.'}</span>
            </div>
          </div>
          <div className="rd-lib-actions">
            <button className={'rd-btn'+(showHow?' on':'')} onClick={()=>setShowHow(v=>!v)}
              aria-expanded={showHow} title="A three-step walkthrough">
              <Icon name="book" size={14}/>&nbsp;How it works
            </button>
            {uploadsOn &&
              <button className="rd-btn grad" onClick={pickFile}>
                <Icon name="plus" size={14}/>&nbsp;Add a clip
              </button>}
          </div>
        </div>

        {/* Autopilot does this screen's job by itself, so it lives here: the
            switch and what it is doing always in view, its settings one press
            away (AutopilotSection, built by the App with the live state). */}
        {autopilotSection}

        {/* Admins bypass the release flags to exercise features on prod. Say
            so plainly, and name the exact flag still off — previewing a hidden
            feature looks identical to a launched one, and that is how
            something ships by accident. */}
        {me && me.is_admin && me.features && !(me.features.uploads && me.features.clip_import) &&
          <div className="rd-lib-admin">
            <Icon name="cog" size={13}/>
            <span>Admin preview: parts of this screen are hidden from your users. Set{' '}
              {!me.features.clip_import && <code>CLIP_IMPORT_ENABLED=true</code>}
              {!me.features.clip_import && !me.features.uploads && ' and '}
              {!me.features.uploads && <code>UPLOADS_ENABLED=true</code>}
              {' '}to launch.</span>
          </div>}

        {/* The flow, on demand: what the editor does and where the result goes. */}
        {showHow && <div className="rd-howbox">
          <div className="rd-how">
          {[['upload','1','Add a clip','Drop a file in, or pick one you already uploaded.'],
            ['film','2','Edit it','Trim, reframe for TikTok or Reels, add a caption.'],
            ['download','3','Export','Renders on your device and saves to your downloads.']
          ].map(([icon,n,title,body])=>(
            <div className="rd-step" key={n}>
              <span className="sn">{n}</span>
              <div>
                <div className="st"><Icon name={icon} size={13}/> {title}</div>
                <div className="sb">{body}</div>
              </div>
            </div>
          ))}
          </div>
          <button className="rd-btn sm rd-howbox-x" onClick={()=>setShowHow(false)} title="Close">
            <Icon name="x" size={13}/>
          </button>
        </div>}

        {uploadsOn && <>
          {/* Big when the library is empty (it is the only thing to do), a
              slim strip once there are clips so the clips get the screen. */}
          <div className={'rd-drop'+(hasClips?' slim':'')+(over?' over':'')}
            onClick={pickFile}
            onDragOver={e=>{e.preventDefault();setOver(true);}}
            onDragLeave={()=>setOver(false)}
            onDrop={onDrop}>
            <div className="di"><Icon name="upload" size={hasClips?18:28}/></div>
            <div className="dt">Drop a clip here to open the editor</div>
            <div className="ds">or click to choose · MP4, MOV or WebM · up to {quota?fmtBytes(quota.max_file):'300 MB'}</div>
          </div>
          <input ref={fileRef} type="file" accept="video/mp4,video/quicktime,video/webm,.mp4,.mov,.webm"
            multiple style={{display:'none'}}
            onChange={e=>{ if(e.target.files?.length) send(e.target.files); e.target.value=''; }}/>

          {running.length>0 && <div className="rd-lib-prog">
            {running.map(([id,p])=>(
              <div className="rd-uprow" key={id}>
                <div style={{fontSize:12,fontWeight:600,maxWidth:180,overflow:'hidden',textOverflow:'ellipsis',whiteSpace:'nowrap'}}>{p.name}</div>
                <div className="pb"><i style={{width:(p.err?100:p.pct)+'%',background:p.err?'var(--danger)':undefined}}/></div>
                <div style={{fontSize:12,color:p.err?'var(--danger)':'var(--fg-3)',minWidth:76,textAlign:'right'}}>
                  {p.err ? p.err : (p.pct<100?p.pct+'%':'Processing...')}
                </div>
              </div>
            ))}
          </div>}

          {err && <div style={{marginTop:12,fontSize:12,color:'var(--danger)'}}>{err}</div>}

          {/* Every clip is one click from the editor: the card's Edit button.
              No second list, no chips, no card around the cards. */}
          {hasClips &&
            <div className="rd-lib-grid">
              {uploads.map(u=>(
                <div className="rd-up" key={u.id}>
                  <video src={u.url} controls playsInline preload="metadata"/>
                  <div className="ub">
                    <div style={{minWidth:0,flex:1}}>
                      <div className="un" title={u.filename}>{u.filename}</div>
                      <div className="um">
                        <span>{fmtBytes(u.size)}</span>
                        {u.source==='render' && <span className="edp-tag">Edited</span>}
                        {u.source==='clip' && <span className="edp-tag">From a clip</span>}
                      </div>
                      <AutoEditLine job={aeJobs[u.id]}/>
                    </div>
                    <button className="rd-btn grad sm" onClick={()=>setEditing(u)} title="Open in the editor">
                      Edit
                    </button>
                    <button className="rd-btn danger sm" onClick={()=>del(u.id)} title="Delete clip">
                      <Icon name="trash" size={13}/>
                    </button>
                  </div>
                </div>
              ))}
            </div>}

          {quota && hasClips && <div className="rd-lib-foot">
            <span className="edp-ql">Storage</span>
            <div className={'rd-quota'+(pct>=90?' rd-quota-full':'')}><i style={{width:pct+'%'}}/></div>
            <span>{fmtBytes(quota.used)} of {fmtBytes(quota.limit)} used</span>
          </div>}
        </>}

        {/* Import is complete on its own and ships independently of uploads. */}
        {importOn && <TwitchImport/>}
      </div>
      {editing && <ClipEditor clip={editing} onClose={()=>setEditing(null)} captionsOn={captionsOn} platforms={platforms}
        schedulerOn={!!(me && (me.plan_limits?.uploads || me.is_admin))} onOpenScheduler={onOpenScheduler}
        autoEditOn={!!(me && me.is_admin)} me={me}/>}
    </div>
  );
}

function ScanActivity({ job }) {
  // Ticks locally once a second. This is the part that actually answers "is it
  // hung?": the sweep and the percentage both come from the server, so if the
  // job or the socket died they would freeze together and look identical to a
  // slow scan. A counter driven by the browser's own clock keeps moving only
  // while the tab is alive, and stops the moment the job reports done.
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, []);

  // created_at (the server's own start time) wins, so reopening the tab or
  // reconnecting mid-scan shows how long the job has REALLY been running
  // instead of restarting the clock. started_at is only the fallback for a job
  // first seen over the socket, which carries no created_at.
  const startedAt = job.created_at ? job.created_at * 1000 : (job.started_at || now);
  const secs = Math.max(0, Math.floor((now - startedAt) / 1000));
  const mins = Math.floor(secs / 60);
  const elapsed = mins > 0 ? mins + 'm ' + (secs % 60) + 's' : secs + 's';

  // Named per phase because "Scanning chat…" through a multi-minute audio
  // decode is actively misleading — the user is told the wrong thing is slow.
  const LABEL = {
    fetch: 'Reading chat replay…',
    audio: 'Listening to the stream…',
    score: 'Scoring moments…',
    cut:   'Cutting the clips…',
  };
  const kick = job.platform === 'kick';
  const kickMins = kick && job.duration > 0 ? Math.max(1, Math.ceil(job.duration / 3600 * 5)) : 0;
  const label = (kick && job.phase === 'fetch') ? 'Reading Kick chat replay…'
    : (LABEL[job.phase] || 'Scoring moments…');
  const detail = job.phase === 'audio' && job.audio_seconds
    ? Math.floor(job.audio_seconds / 60) + ' min of audio decoded'
    : (job.phase === 'fetch' && job.messages
        ? job.messages.toLocaleString() + ' messages'
        : job.phase === 'cut' && job.cut_total
        ? Math.min(job.cut_total, (job.cut_done||0) + 1) + ' of ' + job.cut_total
        : '');

  return (
    <div style={{marginBottom:12}}>
      <div style={{display:'flex',justifyContent:'space-between',alignItems:'baseline',
                   fontSize:12,color:'var(--fg-2)',marginBottom:4,gap:8}}>
        <span style={{minWidth:0}}>
          <span className="rd-livedot"/>{label}
          {detail && <span style={{color:'var(--fg-3)'}}> · {detail}</span>}
        </span>
        <span style={{fontVariantNumeric:'tabular-nums',flexShrink:0,color:'var(--fg-3)'}}>
          {elapsed} · {Math.round(job.progress||0)}%
        </span>
      </div>
      <div className="rd-track working" style={{height:6}}>
        <div className="rd-fill" style={{width:(job.progress||0)+'%',background:'var(--grad)',
                                         transition:'width var(--dur-slow) ease'}}/>
      </div>
      {/* SAID EVERY TIME A SCAN RUNS (owner, 2026-12-08: "lets make it tell
          users it is scanning and can take awhile"): a Kick scan is minutes
          per hour of stream, and a bar that creeps reads as stuck unless the
          page says that is normal. The Kick estimate is the pace's own
          arithmetic (src/vod/kick_vod.py: ~2.5 requests a second, 5 s each). */}
      <div className="vod-wait">
        <b>Scanning this VOD. This can take a while.</b>{' '}
        {kick
          ? <>A Kick VOD takes about five minutes for every hour of stream, because Kick hands its chat over a few seconds at a time{kickMins ? <> (about {kickMins} minute{kickMins===1?'':'s'} for this one)</> : null}.</>
          : job.phase === 'audio'
          ? <>The stream is being listened to so loud moments are caught even when chat is quiet, which takes a few minutes.</>
          : <>Long streams with busy chats take longest.</>}
        {' '}You can leave this page: the moments land in Clip Review when it finishes, and this card updates by itself.
      </div>
    </div>
  );
}

function VodScreen({ clips = {}, me, streams = {}, onOpen }) {
  // Whether this box decodes VOD audio (VOD_AUDIO_ENABLED). It changes both what
  // a scan does and how long it takes, so the screen describes the scan it is
  // actually running rather than the chat-only one it used to be.
  const audioOn = !!(me && me.features && me.features.vod_audio);
  // Moments arrive as clips cut from the VOD (/me.features.vod_clips).
  const vodClips = !!(me && me.features && me.features.vod_clips);
  const [url, setUrl]         = useState('');
  const [preset, setPreset]   = useState('default');
  const [jobs, setJobs]       = useState([]);
  const [scanning, setScanning] = useState(false);
  const [err, setErr]         = useState('');
  // Where a scan error belongs: under the picker row whose Scan was pressed
  // (its link), or 'paste' for the paste card further down.
  const [errAt, setErrAt]     = useState('paste');
  const [activeJob, setActiveJob] = useState(null);
  const jobRef = useRef({});
  // Pick a past stream (owner, 2026-12-18: "can we build in VODs to the site so
  // people can just select past VODs"): any streamer's recent broadcasts from
  // /vod/list, fetched when asked for, so there is nothing to refetch on mount.
  const [pf, setPf]           = useState('twitch');
  const [who, setWho]         = useState('');
  const [past, setPast]       = useState(null);
  const [listing, setListing] = useState(false);
  const [listErr, setListErr] = useState('');
  // Names suggested while typing (owner, 2026-12-21: "it suggests streamers
  // when you start typing so you dont have to type out the full name"): the
  // Live Streams search (/streams/suggest), with channels you already watch
  // included (all=1), debounced. Only the answer to the latest text is shown.
  const [whoSugg, setWhoSugg] = useState(null);
  const [whoOpen, setWhoOpen] = useState(false);
  const [whoHi, setWhoHi] = useState(-1);
  const whoT = useRef(null);
  const whoQ = useRef('');
  const fetchWho = (q, platform) => {
    whoQ.current = platform + ':' + q;
    if(!q){ setWhoSugg(null); return; }
    fetch('/streams/suggest?all=1&platform=' + encodeURIComponent(platform) + '&q=' + encodeURIComponent(q))
      .then(r => r.ok ? r.json() : null)
      .then(d => { if(d && whoQ.current === platform + ':' + q){ setWhoSugg(d.results || []); setWhoHi(-1); } })
      .catch(()=>{});
  };
  const onWhoInput = (v) => {
    setWho(v); setWhoOpen(true);
    clearTimeout(whoT.current);
    const q = v.trim().replace(/^@/, '');
    whoT.current = setTimeout(() => fetchWho(q, pf), q ? 250 : 0);
  };
  // A list for one platform is never shown under the other.
  useEffect(()=>{ setWhoSugg(null); setWhoHi(-1); if(who.trim()) fetchWho(who.trim().replace(/^@/, ''), pf); }, [pf]);
  useEffect(()=>()=>clearTimeout(whoT.current), []);

  useEffect(()=>{
    const load = ()=>fetch('/vod/jobs').then(r=>r.ok?r.json():[]).then(j=>{ setJobs(j); j.forEach(jb=>{ jobRef.current[jb.id]=jb; }); }).catch(()=>{});
    load();
    // Re-pull on WS reconnect/deploy so an in-flight scan doesn't freeze stale.
    window.addEventListener('hz_refetch', load);
    return ()=>window.removeEventListener('hz_refetch', load);
  },[]);

  // Listen for VOD events from the parent WebSocket
  useEffect(()=>{
    const handler = e => {
      try {
        const msg = JSON.parse(e.detail);
        if(msg.event==='vod_progress'){
          setJobs(prev=>prev.map(j=>j.id===msg.job_id?{...j,progress:msg.progress,
            // phase/messages/audio_seconds ride along in the broadcast already
            // (api.py spreads **meta); they were being dropped here, which is
            // why the label always read "Scanning chat".
            ...(msg.phase?{phase:msg.phase}:{}),
            ...(msg.messages!==undefined?{messages:msg.messages}:{}),
            ...(msg.audio_seconds!==undefined?{audio_seconds:msg.audio_seconds}:{}),
            ...(msg.cut_total!==undefined?{cut_done:msg.cut_done,cut_total:msg.cut_total}:{}),
            // What the scan could not read of the chat (2026-12-21).
            ...(msg.chat_note?{chat_note:msg.chat_note}:{}),
            started_at: j.started_at || Date.now(),
            ...(msg.vod_title?{vod_title:msg.vod_title,channel:msg.channel,duration:msg.duration,game:msg.game}:{})}:j));
        } else if(msg.event==='vod_moment'){
          setJobs(prev=>prev.map(j=>j.id===msg.job_id?{...j,moments:[...(j.moments||[]),msg.moment]}:j));
        } else if(msg.event==='vod_done'){
          setJobs(prev=>prev.map(j=>j.id===msg.job_id?{...j,status:'done',progress:100}:j));
          setScanning(false);
        } else if(msg.event==='vod_cancelled'){
          // Cancelled here or in another tab: same result as cancelJob.
          setJobs(prev=>prev.filter(j=>j.id!==msg.job_id));
          setActiveJob(a=>{ if(a===msg.job_id){ setScanning(false); return null; } return a; });
        } else if(msg.event==='vod_error'){
          setJobs(prev=>prev.map(j=>j.id===msg.job_id?{...j,status:'failed',error:msg.error}:j));
          setErr(msg.error||'Analysis failed');
          setScanning(false);
        }
      } catch {}
    };
    window.addEventListener('hz_ws', handler);
    return ()=>window.removeEventListener('hz_ws', handler);
  },[]);

  const findPast = async (name, platform) => {
    const n = String(name || '').trim().replace(/^@/, '');
    if(!n){ setListErr('Type a streamer\u2019s name first'); return; }
    clearTimeout(whoT.current); setWhoOpen(false);
    setListErr(''); setListing(true); setPf(platform); setWho(n);
    try {
      const r = await fetch('/vod/list?platform=' + encodeURIComponent(platform) + '&channel=' + encodeURIComponent(n));
      const d = await r.json().catch(()=>({}));
      if(!r.ok){ setPast(null); setListErr(d.detail || 'Could not load their past streams'); }
      else {
        setPast(d);
        if(!(d.vods||[]).length) setListErr(d.channel + ' has no past streams to show. Twitch and Kick only keep them for a while, and some streamers turn them off.');
      }
    } catch { setListErr('Network error'); }
    setListing(false);
  };

  // A picked stream passes its link; the paste box passes nothing (or the click
  // event) and uses what was typed.
  const analyze = async (given) => {
    const picked = typeof given === 'string';
    const u = (picked ? given : url).trim();
    setErrAt(picked ? given : 'paste');
    if(!u){setErr('Paste a Twitch or Kick VOD link first');return;}
    setErr(''); setScanning(true);
    try {
      const r = await fetch('/vod/analyze', {
        method:'POST', headers:{'Content-Type':'application/json'},
        body: JSON.stringify({vod_url:u, preset}),
      });
      if(!r.ok){ const d=await r.json().catch(()=>({})); setErr(d.detail||'Failed to start'); setScanning(false); return; }
      const job = await r.json();
      setJobs(prev=>[job,...prev]);
      setActiveJob(job.id);
      if(!picked) setUrl('');
      // Its progress card is under both cards: bring it into view, or a
      // Scan pressed in a long list looks like it did nothing.
      else setTimeout(()=>{ const el=document.getElementById('vodjob-'+job.id); if(el) el.scrollIntoView({behavior:'smooth',block:'start'}); }, 80);
    } catch { setErr('Network error'); setScanning(false); }
  };

  const cancelJob = async (id) => {
    await fetch(`/vod/jobs/${id}`,{method:'DELETE'});
    setJobs(prev=>prev.filter(j=>j.id!==id));
    if(activeJob===id){setActiveJob(null);setScanning(false);}
  };

  const fmtDuration = s => {
    if(!s) return '';
    const h=Math.floor(s/3600), m=Math.floor((s%3600)/60);
    return h>0?`${h}h ${m}m`:`${m}m`;
  };

  const shown = activeJob ? jobs.filter(j=>j.id===activeJob) : jobs;
  const mine = Object.values(streams || {}).filter(s=>s && s.channel)
    .map(s=>({channel:s.channel, platform:s.platform||'twitch'})).slice(0, 8);
  const fmtWhen = t => t ? new Date(t*1000).toLocaleDateString(undefined,{month:'short',day:'numeric'}) : '';
  const PRESETS=['default','fps','chess','irl','small','variety','moba','casino','sports'];

  // Plan gate: the VOD scanner is Pro-only. The backend enforces this (403 on
  // /vod/analyze); the UI mirrors it with an upgrade card instead of a form
  // that errors. Checked here — after every hook — so hook order stays stable
  // while /me loads.
  const vodLocked = !!(me && me.plan_limits && !me.plan_limits.vod);
  const freeScan = vodLocked && !!(me && me.free_vod_scan);
  // BASIC SCANS 5 A MONTH (owner, 2026-12-26). /me.vod_scans says how many
  // are left and when the next one comes back; the `free_vod_changed` event
  // and refetchAll keep it current. With one left the scanner is the scanner;
  // with none, the card below says the day the next one returns.
  const vodMonth = vodLocked ? ((me && me.vod_scans) || null) : null;
  const monthLeft = vodMonth ? vodMonth.left : 0;
  const monthBack = vodMonth && vodMonth.next_at
    ? new Date(vodMonth.next_at * 1000).toLocaleDateString(undefined, {month: 'long', day: 'numeric'}) : '';
  // NO PLAN, NO SCAN (owner, 2026-12-27: "dont let them get a free scan").
  // An account with no plan is told which plans scan, Basic's count
  // included, and sent to the plans page rather than to "Upgrade to Pro".
  const noPlan = !!(me && me.plan === 'locked');
  const entry = (me && me.free && me.free.entry) || {};
  const planScans = (entry.vod_scans ? (entry.label || 'Basic') + ' has ' + entry.vod_scans + ' scans a month for ' + (entry.price_words || '$5 a month') + '. ' : '') + 'Pro and Studio scan without a limit.';
  if (noPlan && !freeScan && !vodMonth && jobs.length === 0) {
    return (
      <div className="rd-scroll">
        <div className="rd-settings">
          <div className="rd-section-title"><h2>Past Streams</h2></div>
          <div className="rd-card glass" style={{textAlign:'center',padding:'48px 24px'}}>
            <div style={{marginBottom:12,color:'var(--acc)',display:'flex',justifyContent:'center'}}><Icon name="film" size={40}/></div>
            <h3 style={{fontSize:17,marginBottom:8,justifyContent:'center'}}>Pick a plan to scan a past stream</h3>
            <div className="desc" style={{maxWidth:440,margin:'0 auto 20px'}}>
              The scanner runs the same formula over a stream that has finished and
              hands you its best moments as clips. {planScans}
            </div>
            <a href="/billing/paywall" className="rd-btn grad" style={{textDecoration:'none',display:'inline-flex',gap:8,alignItems:'center'}}>
              <Icon name="zap" size={14}/>See plans
            </a>
          </div>
        </div>
      </div>
    );
  }
  if (vodLocked && !freeScan && !vodMonth && jobs.length === 0) {
    return (
      <div className="rd-scroll">
        <div className="rd-settings">
          <div className="rd-section-title"><h2>Past Streams</h2></div>
          <div className="rd-card glass" style={{textAlign:'center',padding:'48px 24px'}}>
            <div style={{marginBottom:12,color:'var(--acc)',display:'flex',justifyContent:'center'}}><Icon name="film" size={40}/></div>
            <h3 style={{fontSize:17,marginBottom:8,justifyContent:'center'}}>VOD scanning is a Pro feature</h3>
            <div className="desc" style={{maxWidth:440,margin:'0 auto 20px'}}>
              Scan past broadcasts for highlights you missed — the formula replays the
              whole VOD's chat and surfaces the best moments. Included with Pro, along
              with 10 monitored streams and a 200-clip review queue.
            </div>
            <a href="/billing/portal" className="rd-btn grad" style={{textDecoration:'none',display:'inline-flex',gap:8,alignItems:'center'}}>
              <Icon name="zap" size={14}/>Upgrade to Pro — {((me||{}).prices||{}).pro || '$25/month'}
            </a>
            <SaleLine me={me}/>
          </div>
        </div>
      </div>
    );
  }
  return (
    <div className="rd-scroll">
      {/* .rd-vod: sized up (owner, 2026-09-16: "make this bigger too so its
          easier to read and use") — wider column, 16px copy, taller input
          and button; the rules live under .rd-vod in the stylesheet. */}
      <div className="rd-settings rd-vod">
        <div className="rd-section-title"><h2>Past Streams</h2><span className="cnt">Scan finished streams for highlights</span></div>

        {vodLocked && !freeScan && monthLeft <= 0
          ? <div className="rd-card glass" style={{textAlign:'center'}}>
              <h3 style={{justifyContent:'center'}}>{vodMonth ? 'That was your ' + vodMonth.limit + ' scans for this month' : noPlan ? 'Pick a plan to scan another stream' : 'That was your free scan'}</h3>
              <div className="desc" style={{maxWidth:440,margin:'0 auto 16px'}}>{vodMonth ? (monthBack ? 'The next one comes back on ' + monthBack + '. ' : '') + 'Pro scans every past stream without a limit, with 10 monitored streams and a 200-clip review queue.' : noPlan ? planScans : 'Pro scans every past stream, with 10 monitored streams and a 200-clip review queue.'}</div>
              {noPlan && !vodMonth
                ? <a href="/billing/paywall" className="rd-btn grad" style={{textDecoration:'none',display:'inline-flex',gap:8,alignItems:'center'}}>
                    <Icon name="zap" size={14}/>See plans</a>
                : <a href={vodMonth ? '/billing/change?plan=pro' : '/billing/portal'} className="rd-btn grad" style={{textDecoration:'none',display:'inline-flex',gap:8,alignItems:'center'}}>
                    <Icon name="zap" size={14}/>Upgrade to Pro — {((me||{}).prices||{}).pro || '$25/month'}</a>}
              {!(noPlan && !vodMonth) && <SaleLine me={me}/>}
            </div>
          : <>
          {/* vod-findcard: above the card after it, so the name suggestions
              paint over it (each glass card is its own stacking context). */}
          <div className="rd-card glass vod-findcard">
          <h3><span className="si"><Icon name="film" size={17}/></span>Pick a past stream</h3>
          {freeScan && <div className="desc" style={{color:'var(--fg)'}}><b>One free scan, on us.</b> Pick any past stream and its best moments land in your review queue. More scans come with Pro.</div>}
          {vodMonth && monthLeft > 0 && <div className="desc" style={{color:'var(--fg)'}}><b>{monthLeft} of {vodMonth.limit} scans left this month.</b> Each one comes back 30 days after you use it. Pro scans without a limit.</div>}
          <div className="desc">Any streamer on Twitch or Kick: type their name, pick one of their past streams, and scan it.</div>
          <div className="vod-find">
            <div className="vod-pf" role="group" aria-label="Platform">
              {['twitch','kick'].map(p=>(
                <button key={p} className={'rd-btn sm'+(pf===p?' grad':'')} aria-pressed={pf===p} onClick={()=>setPf(p)} disabled={listing}>{p==='twitch'?'Twitch':'Kick'}</button>
              ))}
            </div>
            <div className="rd-suggwrap vod-who">
              <input className="rd-input" placeholder="Start typing a streamer's name" value={who} aria-label="Streamer name"
                role="combobox" aria-autocomplete="list" aria-expanded={!!(whoOpen && whoSugg && who.trim())}
                aria-controls="vod-who-list" aria-activedescendant={whoHi >= 0 ? 'vod-who-' + whoHi : undefined}
                autoComplete="off" spellCheck={false}
                onChange={e=>onWhoInput(e.target.value)}
                onFocus={()=>{ if(who.trim()) setWhoOpen(true); }}
                onBlur={()=>setTimeout(()=>setWhoOpen(false),150)}
                onKeyDown={e=>{
                  const list = (whoOpen && whoSugg) || [];
                  if(e.key==='ArrowDown' && list.length){ e.preventDefault(); setWhoHi(i => (i + 1) % list.length); }
                  else if(e.key==='ArrowUp' && list.length){ e.preventDefault(); setWhoHi(i => (i <= 0 ? list.length : i) - 1); }
                  else if(e.key==='Escape'){ setWhoOpen(false); }
                  else if(e.key==='Enter' && !listing){
                    e.preventDefault();
                    findPast(whoHi >= 0 && list[whoHi] ? list[whoHi].login : who, pf);
                  }
                }} disabled={listing}/>
              {whoOpen && whoSugg && who.trim() && (
                <div className="rd-sugg" id="vod-who-list" role="listbox" aria-label="Streamers">
                  {whoSugg.length
                    ? whoSugg.map((r, i)=>(
                        <div key={r.login} id={'vod-who-' + i} role="option" aria-selected={i === whoHi}
                          className={'rd-suggitem' + (i === whoHi ? ' on' : '')}
                          onMouseEnter={()=>setWhoHi(i)}
                          onMouseDown={e=>{ e.preventDefault(); findPast(r.login, pf); }}>
                          {r.avatar ? <img src={r.avatar} alt="" style={{width:22,height:22,borderRadius:'50%',flexShrink:0}}/> : <span style={{width:22,flexShrink:0}}/>}
                          <div style={{minWidth:0,flex:1}}>
                            <div style={{display:'flex',alignItems:'center',gap:4}}>
                              <span style={{fontWeight:600,overflow:'hidden',textOverflow:'ellipsis',whiteSpace:'nowrap'}}>{r.name||r.login}</span>
                              {r.is_live && <span className="rd-sugglive">LIVE</span>}
                            </div>
                            {r.game ? <div className="meta2">{r.game}</div> : null}
                          </div>
                        </div>))
                    : <div className="rd-suggempty">No {pf === 'kick' ? 'Kick' : 'Twitch'} channels match. Press Show streams to look the name up as typed.</div>}
                </div>
              )}
            </div>
            <button className="rd-btn grad" onClick={()=>findPast(who, pf)} disabled={listing}>
              {listing?<><Spinner/>Loading…</>:<><Icon name="search" size={14}/>Show streams</>}
            </button>
          </div>
          {mine.length>0 && (
            <div className="vod-mine">
              <span className="rd-eyebrow">Yours</span>
              {mine.map(s=><button key={s.platform+':'+s.channel} className="rd-btn sm" onClick={()=>findPast(s.channel, s.platform)} disabled={listing}>{s.channel}</button>)}
            </div>
          )}
          {listErr && <div style={{marginTop:12,color:'var(--danger)',fontSize:14}}>{listErr}</div>}
          {past && (past.vods||[]).length>0 && (
            <div className="vod-list">
              <div className="rd-eyebrow">{past.channel} · {past.platform==='kick'?'Kick':'Twitch'} · {past.vods.length} past stream{past.vods.length===1?'':'s'}</div>
              {past.vods.map(v=>(
                <React.Fragment key={v.id}>
                <div className="vod-pick">
                  {v.thumbnail_url
                    ? <img src={v.thumbnail_url} alt="" loading="lazy" onError={e=>{e.target.style.visibility='hidden'}}/>
                    : <div className="vod-ph"><Icon name="video" size={18}/></div>}
                  <div className="vod-pick-txt">
                    <div className="t">{v.title || 'Untitled stream'}</div>
                    <div className="m">{[fmtWhen(v.created_at), fmtDuration(v.duration), v.views ? fmtViewers(v.views)+' views' : ''].filter(Boolean).join(' · ')}</div>
                  </div>
                  <button className="rd-btn sm grad" onClick={()=>analyze(v.url)} disabled={scanning}><Icon name="zap" size={13}/>Scan</button>
                </div>
                {err && errAt===v.url && <div role="alert" style={{padding:'12px 16px',borderRadius:10,background:'rgba(255,90,120,.08)',border:'1px solid rgba(255,90,120,.2)',color:'var(--danger)',fontSize:14}}>{err}</div>}
                </React.Fragment>
              ))}
            </div>
          )}
          </div>
          <div className="rd-card glass">
          <h3><span className="si"><Icon name="video" size={17}/></span>Or paste a VOD link</h3>
          <div className="desc">Paste a Twitch or Kick VOD link and the bot will scan it for highlight moments{audioOn?' — chat replay plus the stream\u2019s audio on Twitch.':' — no video download needed.'} A Kick VOD takes longer, about five minutes for every hour of stream: Kick hands its chat over a few seconds at a time.</div>
          <div style={{display:'flex',flexDirection:'column',gap:12,marginTop:4}}>
            <input
              className="rd-input"
              placeholder="twitch.tv/videos/123456789 or kick.com/channel/videos/…"
              value={url}
              onChange={e=>setUrl(e.target.value)}
              onKeyDown={e=>e.key==='Enter'&&!scanning&&analyze()}
              disabled={scanning}
            />
            <div style={{display:'flex',gap:8,alignItems:'center',flexWrap:'wrap'}}>
              <select className="rd-select" style={{height:40}} value={preset} onChange={e=>setPreset(e.target.value)} disabled={scanning}>
                {PRESETS.map(p=><option key={p} value={p}>{p[0].toUpperCase()+p.slice(1)}</option>)}
              </select>
              <button className="rd-btn grad" onClick={analyze} disabled={scanning} style={{opacity:scanning?.6:1}}>
                {scanning?<><Spinner/>Scanning…</>:<><Icon name="zap" size={14}/>Scan VOD</>}
              </button>
              {jobs.length>1 && <button className="rd-btn sm" onClick={()=>setActiveJob(null)} style={{marginLeft:'auto'}}>
                All scans ({jobs.length})
              </button>}
            </div>
          </div>
          {err && errAt==='paste' && <div style={{marginTop:8,padding:'12px 16px',borderRadius:10,background:'rgba(255,90,120,.08)',border:'1px solid rgba(255,90,120,.2)',color:'var(--danger)',fontSize:14}}>{err}</div>}
          <div style={{marginTop:16,padding:'12px 16px',borderRadius:12,background:'rgba(255,255,255,.03)',border:'1px solid var(--hair)',fontSize:14,color:'var(--fg-3)',lineHeight:1.6}}>
            <strong style={{color:'var(--fg-2)'}}>How it works:</strong> The bot pulls the VOD{audioOn?' chat replay and its audio track':' chat replay'}, then scans second-by-second with the same scoring engine as live monitoring — chat velocity, keywords, sentiment{audioOn?', and audio spikes':''}. When the score crosses the threshold, a moment is found. {vodClips?'Each moment is cut from the VOD as its own clip, 30 seconds to a minute with the lead-up, with a picture from the clip, and lands in your review queue. If a VOD\u2019s video cannot be reached, the moment links to its time in the VOD instead.':'Each moment links to that exact timestamp in the VOD, and lands in your review queue automatically.'}{audioOn?' Audio scans take a few minutes; nothing is recorded or stored — only loudness is measured.':''}
          </div>
        </div>
          </>}

        {shown.length>0 && shown.map(job=>(
          <div key={job.id} id={'vodjob-'+job.id} className="rd-card glass">
            <div style={{display:'flex',alignItems:'flex-start',gap:12,marginBottom:12}}>
              {job.thumbnail_url
                ? <img src={job.thumbnail_url} alt="" onError={e=>{e.target.style.display='none'}} style={{width:80,height:45,borderRadius:8,objectFit:'cover',flexShrink:0}}/>
                : <div style={{width:80,height:45,borderRadius:8,background:'var(--grad-soft)',flexShrink:0,display:'grid',placeItems:'center'}}><Icon name="video" size={18} style={{color:'var(--acc)'}}/></div>}
              <div style={{flex:1,minWidth:0}}>
                <div style={{fontWeight:700,fontSize:16,marginBottom:4,whiteSpace:'nowrap',overflow:'hidden',textOverflow:'ellipsis'}}>
                  {job.vod_title||`VOD ${job.vod_id}`}
                </div>
                <div style={{fontSize:14,color:'var(--fg-2)',display:'flex',gap:8,flexWrap:'wrap'}}>
                  {job.channel && <span>{job.channel}</span>}
                  {job.game && <span>{job.game}</span>}
                  {job.duration>0 && <span><Icon name="clock" size={11} style={{display:'inline',verticalAlign:'middle',marginRight:4}}/>{fmtDuration(job.duration)}</span>}
                </div>
              </div>
              <div style={{display:'flex',gap:4,alignItems:'center',flexShrink:0}}>
                {job.status==='running' && <button className="rd-btn sm danger" onClick={()=>cancelJob(job.id)}>Cancel</button>}
                {job.status==='done' && <button className="rd-btn sm" onClick={()=>cancelJob(job.id)} title="Remove"><Icon name="trash" size={13}/></button>}
              </div>
            </div>

            {job.status==='running' && <ScanActivity job={job}/>}

            {/* Part of the chat could not be read (2026-12-21: "I need them to
                be consistent"): said here, so a scan of part of a stream is
                never taken for a scan of all of it. */}
            {job.chat_note && job.status!=='failed' && (
              <div role="status" className="vod-chatnote">
                <Icon name="alert" size={14}/><span>{job.chat_note}</span>
              </div>
            )}

            {job.status==='failed' && (
              <div style={{padding:'12px 16px',borderRadius:10,background:'rgba(255,90,120,.08)',border:'1px solid rgba(255,90,120,.2)',color:'var(--danger)',fontSize:14,marginBottom:12}}>
                {job.error||'Analysis failed'}
              </div>
            )}

            {job.status==='done' && (
              <div style={{display:'flex',alignItems:'center',gap:8,fontSize:14,color:'var(--live)',fontWeight:600,marginBottom:12}}>
                <Icon name="check" size={16}/>
                {(job.moments||[]).length===0
                  ? 'No highlight moments found in this VOD.'
                  : `Found ${(job.moments||[]).length} highlight moment${(job.moments||[]).length===1?'':'s'} — added to your review queue`}
              </div>
            )}

            {(job.moments||[]).length>0 && (
              <div style={{display:'flex',flexDirection:'column',gap:8}}>
                <div className="rd-eyebrow" style={{marginBottom:4}}>Moments found · {(job.moments||[]).length}</div>
                {(job.moments||[]).map(m=>{
                  const sc = Math.round(m.score||0);
                  // A HIGHLIGHT CLIP, not "viewer clipped" (owner, 2026-12-08:
                  // "make it say highlight clip and make it sparkly and lit up
                  // more"). Saying who found it gave the mechanism away, which
                  // the public site never does; the name is the product's.
                  const hl = !!(m.suggested || m.viewer_clipped);
                  const sigs = (m.trigger_signals||[])
                    .filter(s=>s.value>0.1 && s.type!=='VIEWER_CLIPPED')
                    .map(s=>s.type.replace('CHAT_','').replace('_',' ')).join(' · ');
                  return (
                    <div key={m.id} className={'vod-row'+(hl?' vod-hl':'')}>
                      <span className={'vod-sc'+(hl?' hl':'')} style={hl ? undefined : {
                        background: sc>=75?'var(--live-soft)':sc>=50?'var(--pending-soft)':'var(--grad-soft)',
                        color: sc>=75?'var(--live)':sc>=50?'var(--pending)':'var(--acc)',
                      }}>{sc}</span>
                      <div style={{flex:1,minWidth:0}}>
                        <div style={{fontWeight:600,fontSize:14,display:'flex',alignItems:'center',gap:8,flexWrap:'wrap'}}>
                          {m.timestamp}
                          {hl && <span className="vod-hl-badge"><Icon name="sparkles" size={12}/>Highlight clip</span>}
                        </div>
                        {sigs && <div style={{fontSize:14,color:'var(--fg-3)',marginTop:4}}>{sigs}</div>}
                      </div>
                      {/* The clip itself, in the clip window (2026-12-18): what
                          the scan cut, not the whole stream from that time.
                          Out to the platform only once the clip has left the
                          queue (reviewed or deleted). */}
                      {onOpen && clips[m.id]
                        ? <button className={'rd-btn sm'+(hl?' vod-hl-btn':'')} style={{flexShrink:0}}
                            onClick={()=>onOpen(clips[m.id])}><Icon name="play" size={12}/>Watch</button>
                        : <a href={m.twitch_url || m.vod_url || m.platform_url} target="_blank" rel="noopener"
                            className={'rd-btn sm'+(hl?' vod-hl-btn':'')} style={{textDecoration:'none',flexShrink:0}}>
                            <Icon name="play" size={12}/>Watch
                          </a>}
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        ))}

        {/* Not while the card above says there is no scan to start: "pick a
            stream above" would point at a picker that is not there. */}
        {jobs.length===0 && !scanning && !(vodLocked && !freeScan && monthLeft <= 0) && (
          <div className="rd-grid-empty" style={{paddingTop:32}}>
            <div className="ic"><Icon name="video" size={42}/></div>
            <div className="big">No VOD scans yet</div>
            <div>Pick a streamer's past stream above, or paste a Twitch or Kick VOD link, to find its highlight moments.</div>
          </div>
        )}
      </div>
    </div>
  );
}

/* ── THE FIRST CLIP, PUSHED (owner, 2026-12-16) ──────────────────────────────
   A new account's first clip only comes from a channel that is live and busy,
   so these put live, busy channels one tap away (LivePicks), say so plainly
   when nothing watched is live, show the score climbing toward the clip line
   while they wait, and offer the one free VOD scan (FirstClipWait). */
// Two short soft notes. Best effort: a browser that will not play audio in a
// background tab simply stays quiet.
function hzPing(){
  try{
    const AC = window.AudioContext || window.webkitAudioContext; if(!AC) return;
    const ac = hzPing.ac || (hzPing.ac = new AC()); const t = ac.currentTime;
    [880, 1320].forEach((f,i)=>{ const o = ac.createOscillator(), g = ac.createGain(); o.type='sine'; o.frequency.value=f;
      g.gain.setValueAtTime(0.0001, t+i*.12); g.gain.exponentialRampToValueAtTime(0.16, t+i*.12+.02); g.gain.exponentialRampToValueAtTime(0.0001, t+i*.12+.35);
      o.connect(g); g.connect(ac.destination); o.start(t+i*.12); o.stop(t+i*.12+.4); });
  }catch{}
}
function fmtViewers(n){ n = Number(n)||0; return n>=1e6 ? (n/1e6).toFixed(1).replace('.0','')+'M' : n>=1e3 ? (n/1e3).toFixed(1).replace('.0','')+'K' : String(n); }
function LivePicks({ platforms = ['twitch'], per = {twitch: 6, kick: 6}, onPick, title = 'Live right now', busyName = '' }) {
  const [rows, setRows] = useState(null);
  const key = platforms.join(',');
  useEffect(()=>{
    let dead = false;
    const one = pf => fetch('/streams/suggest?platform=' + encodeURIComponent(pf))
      .then(r=>r.ok?r.json():{}).then(d=>((d&&d.popular)||[]).slice(0, per[pf]||6).map(r=>({...r, platform: pf})))
      .catch(()=>[]);
    const load = ()=>Promise.all(platforms.map(one)).then(lists=>{ if(!dead) setRows([].concat(...lists)); });
    setRows(null); load();
    // The list is "live right now": a reconnect after a sleep re-reads it.
    window.addEventListener('hz_refetch', load);
    return ()=>{ dead = true; window.removeEventListener('hz_refetch', load); };
  },[key]);
  if (!rows || rows.length === 0) return null;
  return (
    <div className="lp">
      <div className="lp-h">{title}</div>
      <div className="lp-grid">
        {rows.map(r=>(
          <button key={r.platform+r.login} type="button" className="lp-item" disabled={!!busyName}
            onClick={()=>onPick(r.login, r.platform)} title={'Watch '+(r.name||r.login)+' on '+(r.platform==='kick'?'Kick':'Twitch')}>
            <span className="lp-dot"/>
            <span className="lp-txt"><span className="lp-n">{r.name||r.login}</span>
              <span className="lp-g">{platforms.length > 1 && <span className={'lp-pf'+(r.platform==='kick'?' kick':'')}>{r.platform} · </span>}{[r.game, r.viewers ? fmtViewers(r.viewers)+' watching' : ''].filter(Boolean).join(' · ')}</span></span>
            <span className="lp-go">{busyName===r.login ? 'Starting…' : 'Watch'}</span>
          </button>))}
      </div>
    </div>
  );
}
/* Where a new account waits: the empty Clip Review. Each watched channel with
   its live score against the line it clips at (the same numbers as the Live
   Streams card), a plain "nothing you watch is live" with live channels to
   pick, the one free VOD scan, and a way to be told when the clip lands. */
function FirstClipWait({ streams, scores, profiles = {}, me, onWatch, activePlatform = 'twitch' }) {
  const arr = Object.values(streams||{});
  const live = arr.filter(s=>s.status==='live');
  const prefs = (me && me.prefs) || {};
  const [perm, setPerm] = useState(()=>typeof Notification!=='undefined' ? Notification.permission : 'unsupported');
  const [picking, setPicking] = useState('');
  const [scan, setScan] = useState({state:'idle', msg:''});
  const notifyOn = !!prefs.notify_clips && perm === 'granted';
  const askNotify = async ()=>{
    if (typeof Notification === 'undefined') return;
    let p = Notification.permission;
    if (p === 'default') { try { p = await Notification.requestPermission(); } catch { p = 'denied'; } }
    setPerm(p);
    // The pref is the user's; it rides /prefs and comes back as prefs_changed.
    if (p === 'granted') { try { await fetch('/prefs', {method:'PUT', headers:{'Content-Type':'application/json'}, body: JSON.stringify({notify_clips:true})}); } catch {} }
  };
  // A pick hands off to Live Streams (watchChannel, like a campaign card's
  // Watch): the channel is watched there and shown there, so adding channels
  // still lives on one screen.
  const pick = async (login, platform)=>{
    setPicking(login);
    try { await onWatch(login, platform); } finally { setPicking(''); }
  };
  // The free scan: the newest past stream of a channel they watch (offline
  // ones first, since a live one will clip on its own), one tap.
  const scanTarget = (arr.find(s=>s.status!=='live') || arr[0] || null);
  const freeScan = async ()=>{
    if (!scanTarget || scan.state==='busy') return;
    setScan({state:'busy', msg:''});
    try {
      const pf = scanTarget.platform || activePlatform;
      const r = await fetch('/vod/latest?platform=' + encodeURIComponent(pf) + '&channel=' + encodeURIComponent(scanTarget.channel));
      const v = await r.json().catch(()=>({}));
      if (!r.ok || !v.url) { setScan({state:'err', msg: v.detail || 'No past stream found for that channel.'}); return; }
      const a = await fetch('/vod/analyze', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({vod_url: v.url, preset: 'default'})});
      const d = await a.json().catch(()=>({}));
      if (!a.ok) { setScan({state:'err', msg: d.detail || 'Could not start the scan.'}); return; }
      setScan({state:'running', msg: (v.title ? '“'+v.title+'”' : 'Their last stream') + ' is being scanned. Clips land here as they are found.'});
    } catch { setScan({state:'err', msg:'Could not reach the server.'}); }
  };
  return (
    <div className="fw">
      {arr.slice(0, 4).map(s=>{
        const sc = (scores && scores[s.channel]) || {};
        const score = Number(sc.score)||0, thr = sc.breakdown && sc.breakdown._threshold;
        const p = profiles[s.channel] || {};
        const calibrating = s.status==='live' && !p.is_calibrated;
        const calPct = p.calibration_pct != null ? p.calibration_pct : 0;
        return (
          <div key={s.channel} className="fw-row">
            <div className="fw-top"><b>{s.channel}</b><span className={'fw-st'+(s.status==='live'?' live':'')}>{s.status==='live' ? 'LIVE' : (s.status||'offline')}</span></div>
            {s.status==='live' && (calibrating
              ? <><div className="fw-bar"><i style={{transform:'scaleX(' + Math.max(.02, Math.min(1, calPct/100)) + ')'}}/></div>
                  <div className="fw-note">Learning this channel’s normal · {Math.round(calPct)}%. Nothing clips until it knows, so the first few minutes are quiet on purpose.</div></>
              : <><div className="fw-bar"><i style={{transform:'scaleX(' + Math.max(.02, Math.min(1, score/100)) + ')'}}/>{thr!=null && <em style={{left:Math.min(thr, 99)+'%'}}/>}</div>
                  <div className="fw-note">Score {score.toFixed(0)}{thr!=null ? ' · clips at ' + Math.round(thr) : ''}. When chat, audio and viewers spike past the line, the clip lands here.</div></>)}
          </div>);
      })}
      {live.length === 0 && (
        <div className="fw-box">
          <b>{arr.length ? 'Nothing you watch is live right now.' : 'You are not watching a channel yet.'}</b> Clips only come from live streams, so a busy live channel gets you your first one fastest.
          <LivePicks platforms={[activePlatform]} onPick={pick} busyName={picking} title="Live right now · one tap to watch"/>
        </div>)}
      {me && (me.free_vod_scan || (me.vod_scans && me.vod_scans.left > 0)) && scanTarget && scan.state!=='running' && (
        <div className="fw-box">
          <b>Or get clips right now: scan {scanTarget.channel}’s last stream.</b> {me.free_vod_scan ? 'One free scan, on us.' : 'It uses one of your ' + me.vod_scans.left + ' scans left this month.'} It finds the best moments of their most recent past stream and puts them here.
          <div className="fw-acts"><button className="rd-btn grad sm" onClick={freeScan} disabled={scan.state==='busy'}>
            <Icon name="zap" size={13}/>{scan.state==='busy' ? 'Starting…' : me.free_vod_scan ? 'Scan their last stream free' : 'Scan their last stream'}</button></div>
          {scan.state==='err' && <div className="fw-err">{scan.msg}</div>}
        </div>)}
      {scan.state==='running' && <div className="fw-box">{scan.msg}</div>}
      {perm !== 'unsupported' && !notifyOn && perm !== 'denied' && (
        <div className="fw-acts" style={{justifyContent:'center'}}>
          <button className="rd-btn sm" onClick={askNotify}><Icon name="bell" size={13}/>Notify me when my first clip lands</button>
        </div>)}
    </div>
  );
}

/* ONE INPUT, ONE BUTTON. See the .fr note in the stylesheet for what this
   replaced and why. It deliberately renders INSTEAD of the app shell rather
   than inside it: a nav rail and a platform switch are answers to questions
   somebody with no channels has not asked yet.

   It calls the same onAdd the normal panel calls, so there is one add path and
   no second copy of the validation to drift. */
function FirstRun({ onAdd, promoteHref, campaignsHref }) {
  const [ch, setCh] = useState('');
  const [busy, setBusy] = useState(false);
  const [picking, setPicking] = useState('');
  const [err, setErr] = useState('');
  const inputRef = useRef(null);
  useEffect(()=>{ if(inputRef.current) inputRef.current.focus(); },[]);
  // One tap on a live channel: the same add path as typing a name.
  const pick = async (login, platform) => {
    setPicking(login); setErr('');
    const ok = await onAdd(login, 'default', platform);
    if (ok === false) setErr('Could not start watching that channel.');
    setPicking('');
  };
  const submit = async (e) => {
    if (e) e.preventDefault();
    // A kick.com link means Kick; anything else is a Twitch name or link.
    // No platform switch on this screen (it answers a question somebody with
    // no channels has not asked), so the one input takes either.
    const kcut = ch.trim().lastIndexOf('kick.com/');
    if (kcut >= 0) {
      const raw = ch.trim().slice(kcut + 9).split('/')[0].split('?')[0];
      const kname = Array.from(raw).filter(c =>
        (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
        (c >= '0' && c <= '9') || c === '_' || c === '-').join('');
      if (!kname) { setErr('Enter a Kick channel name.'); return; }
      setBusy(true); setErr('');
      const ok = await onAdd(kname, 'default', 'kick');
      if (ok === false) setErr('Could not start watching that channel.');
      setBusy(false);
      return;
    }
    // Deliberately written without a regex. This whole file is a Python
    // triple-quoted string, so a JS regex literal escaping a dot is an
    // invalid PYTHON escape — today a warning, and slated to become a
    // SyntaxError that stops the module importing. String operations do the
    // same job and cannot trip it.
    let raw = ch.trim();
    const cut = raw.lastIndexOf('twitch.tv/');
    if (cut >= 0) raw = raw.slice(cut + 10);
    const name = Array.from(raw).filter(c =>
      (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
      (c >= '0' && c <= '9') || c === '_').join('');
    if (!name) { setErr('Enter a Twitch channel name.'); return; }
    setBusy(true); setErr('');
    try { await onAdd(name, 'default', 'twitch'); }
    catch { setErr('Could not start watching that channel.'); }
    setBusy(false);
  };
  return (
    <div className="fr">
      <div className="fr-in">
        <img className="fr-mark" src="/static/logo-mark.png" alt="Highlightz"/>
        <h1>Add a channel to watch.</h1>
        <p className="fr-sub">Any live Twitch channel, or paste a kick.com link. Yours, or someone else&rsquo;s.</p>
        <form className="fr-row" onSubmit={submit}>
          <input ref={inputRef} className="rd-input" value={ch} placeholder="twitch.tv/"
            onChange={e=>setCh(e.target.value)} aria-label="Twitch channel name or Kick link"
            autoComplete="off" spellCheck="false"/>
          <button className="rd-btn grad" type="submit" disabled={busy||!ch.trim()}>
            <Icon name="zap" size={15}/>{busy?'Starting':'Watch'}
          </button>
        </form>
        {err && <div className="fr-err">{err}</div>}
        <div className="fr-note">Scoring starts within seconds of the channel going live.</div>
        <LivePicks platforms={['twitch', 'kick']} per={{twitch: 4, kick: 2}} onPick={pick} busyName={picking}
          title="Or pick one that is live now · busy streams clip fastest"/>
        {/* A link, not a second button: this screen still does one thing.
            It is the way out for a streamer who came to fund a campaign. */}
        {promoteHref && <a className="fr-alt" href={promoteHref}>
          <Icon name="megaphone" size={14}/>Here to promote your own stream? Run a clipping campaign</a>}
        {/* The same kind of way out, for a clipper who signed up to enter a
            campaign: they may never add a channel at all. */}
        {campaignsHref && <a className="fr-alt" href={campaignsHref}>
          <Icon name="trophy" size={14}/>Here to clip for a prize? See the campaigns</a>}
      </div>
    </div>
  );
}

/* THE 1.5s WAKE. Three beats, driven by class not by keyframes, so every step
   is transform and opacity and reduced-motion can flatten the whole thing to
   its final frame by disabling one transition rule.

   The numeral counts from zero to whatever the channel is actually scoring.
   It is tabular and min-width:3ch so the box cannot resize as digits land —
   a counter that reflows its own container is the jitter this project already
   fixed once on the landing page. */
function WakeSequence({ channel, platform = 'twitch', score, onDone, reduceMotion = false }) {
  const [beat, setBeat] = useState(0);
  const [n, setN] = useState(0);
  const reduced = reduceMotion || (typeof matchMedia === 'function' &&
    matchMedia('(prefers-reduced-motion: reduce)').matches);
  // Plays on EVERY channel added (owner, 2026-09-15: "pop up every time …
  // a person can just skip it by clicking"), so it has to get out of the way
  // on demand: a click anywhere, Escape or Enter ends it. `finished` makes
  // onDone fire once whichever of the timer and the click comes first.
  const finished = useRef(false);
  const done = () => { if (finished.current) return; finished.current = true; onDone(); };
  useEffect(()=>{
    const onKey = (e) => { if (e.key === 'Escape' || e.key === 'Enter' || e.key === ' ') done(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  },[]);
  useEffect(()=>{
    if (reduced) { setBeat(3); setN(score||0); const t=setTimeout(done,300); return ()=>clearTimeout(t); }
    const ts = [setTimeout(()=>setBeat(1), 30),
                setTimeout(()=>setBeat(2), 400),
                setTimeout(()=>setBeat(3), 900),
                setTimeout(done, 1500)];
    return ()=>ts.forEach(clearTimeout);
  },[]);
  useEffect(()=>{
    if (beat < 3 || reduced) return;
    const target = score||0; const started = Date.now();
    const id = setInterval(()=>{
      const t = Math.min(1,(Date.now()-started)/520);
      setN(Math.round(target*t));
      if (t>=1) clearInterval(id);
    }, 40);
    return ()=>clearInterval(id);
  },[beat]);
  const cls = 'wake' + (beat>=1?' b1':'') + (beat>=2?' b2':'') + (beat>=3?' b3':'');
  const platName = platLabel(platform);
  return (
    <div className={cls} role="status" aria-live="polite" onClick={done} title="Click to skip">
      <div className="wake-in">
        <span className="wake-chip"><span className="dot"/>{channel} · {platName}</span>
        <div className="wake-frame">
          <span className="wake-score">{n}</span>
          <div className="wake-rule"/>
          <div className="wake-lab">live score &middot; watching</div>
          <div className="wake-status">Watching {channel} on {platName}. Clips appear the moment one fires.</div>
        </div>
        <div className="wake-skip">Click anywhere to skip</div>
      </div>
    </div>
  );
}

/* WelcomeOverlay lived here: a fixed-inset blurred modal with a logo, a
   heading, a lead paragraph, five numbered steps and a CTA — about 250 words
   standing between a new account and the product it had just signed up for.
   Nothing in it was untrue and nothing in it was needed: every claim is on the
   landing page and in the walkthrough, both of which the user has already had
   the chance to read, and the one claim that matters — that a score moves and
   crosses a line — is now shown rather than described, 1.5 seconds after they
   type a channel name.

   Its render was removed with the rest of phase 4; the component is deleted
   here so it cannot be reinstated by uncommenting one line. */

// Shared "not ready yet" screen. Two callers with different palettes: Kick
// (green) and held-back features like Clip Editor (the app's purple), so the
// screen reads as part of whatever the user was looking at.
const UC_THEME = {
  kick:   { a:'#53fc18', b:'#39b515' },
  violet: { a:'var(--acc)', b:'#b86adc' },
};

function UnderConstruction({ theme='kick', title='Kick is coming soon', children, note, icon='cog' }) {
  const { a, b } = UC_THEME[theme] || UC_THEME.kick;
  const tint = (o)=>theme==='kick'?`rgba(83,252,24,${o})`:`rgba(184,106,220,${o})`;
  return (
    <div style={{display:'flex',flexDirection:'column',alignItems:'center',justifyContent:'center',
                 textAlign:'center',minHeight:'70vh',padding:'32px 24px',gap:24}}>
      <div style={{width:96,height:96,borderRadius:26,display:'grid',placeItems:'center',color:a,
                   background:tint(.1),border:'1px solid '+tint(.32),
                   boxShadow:'0 12px 40px -14px '+tint(.45)}}><Icon name={icon} size={44}/></div>
      <div style={{display:'inline-flex',alignItems:'center',gap:8,padding:'8px 16px',borderRadius:999,
                   background:tint(.12),border:'1px solid '+tint(.35),
                   color:a,fontWeight:800,fontSize:12,letterSpacing:'.14em',textTransform:'uppercase'}}>
        <span style={{width:8,height:8,borderRadius:'50%',background:a,boxShadow:'0 0 10px '+a}}/>
        Under Construction
      </div>
      <h1 style={{margin:0,fontSize:44,fontWeight:900,letterSpacing:'-.02em',
                  background:`linear-gradient(135deg,${a},${b})`,
                  WebkitBackgroundClip:'text',WebkitTextFillColor:'transparent',backgroundClip:'text'}}>
        {title}
      </h1>
      <p style={{margin:0,maxWidth:560,fontSize:16,lineHeight:1.6,color:'var(--fg-2)'}}>
        {children}
      </p>
      <p style={{margin:0,fontSize:12,color:'var(--fg-3)'}}>
        {note || "Thanks for your patience — we'll flip this on the moment it's solid."}
      </p>
    </div>
  );
}

function KickUnderConstruction() {
  return (
    <UnderConstruction theme="kick" title="Kick is coming soon">
      We're building fully-automated Kick clipping to the same standard as our Twitch detection.
      It isn't ready yet, so this section is temporarily closed off. In the meantime, switch back to
      <b style={{color:'var(--fg)'}}> Twitch</b> to keep capturing highlights.
    </UnderConstruction>
  );
}

function YouTubeNoFile() {
  return (
    <UnderConstruction theme="violet" title="Not for YouTube moments" icon="film">
      A YouTube moment plays on YouTube and has no video file, so there is nothing here to scan, edit or
      schedule. Your moments are in <b style={{color:'var(--fg)'}}>Clip Review</b> and
      <b style={{color:'var(--fg)'}}> Clip Library</b>. Switch to Twitch or Kick to use this screen.
    </UnderConstruction>
  );
}

function UploadsUnderConstruction() {
  return (
    <UnderConstruction theme="violet" title="The Editor is coming soon">
      Bring your own clips in to edit, reframe for vertical, and publish straight to
      TikTok and Instagram. The upload side is built — we're finishing the editing and
      publishing half before switching it on, because half a feature is worse than none.
    </UnderConstruction>
  );
}

// ── CAMPAIGNS: the clipping marketplace (owner, 2026-09-30) ─────────────────
// Every campaign that is running or coming up: dates, streamers, prize pool and
// how it is split, how entries are judged, the posting rules and the full rules.
// Created in the admin page; this is the showcase. Admins always see it; others
// once CAMPAIGNS_ENABLED is on. Live: App holds the list, refetchAll re-reads it
// on every reconnect and `campaigns_changed` on every admin edit.
function canCampaignsFor(me) {
  return !!(me && (me.is_admin || (me.features || {}).campaigns));
}
const CAMP_PLAT = {tiktok:'TikTok', instagram:'Instagram', youtube:'YouTube Shorts'};
const campMoney = n => '$' + Number(n || 0).toLocaleString(undefined, {maximumFractionDigits: 2});
const campOrdinal = i => { const n = i + 1, t = n % 100; return n + ((t > 10 && t < 14) ? 'th' : ({1:'st',2:'nd',3:'rd'})[n % 10] || 'th'); };
const campDate = ts => new Date(ts * 1000).toLocaleString(undefined, {month:'short', day:'numeric', hour:'numeric', minute:'2-digit'});
// upcoming -> live (posting open) -> counting (a grace period, if the campaign
// has one: posting closed, the entries keep gaining views until views_until)
// -> ended (the winners can be picked). The status comes from the server and
// moves on the clock: the campaign clock sends campaigns_changed when it does.
const CAMP_STATUS = {live: 'Live', upcoming: 'Upcoming', counting: 'Counting views', ended: 'Ended'};
const campSpan = s => { const d = Math.floor(s / 86400), h = Math.floor((s % 86400) / 3600);
  return d > 0 ? d + ' day' + (d === 1 ? '' : 's') : h > 0 ? h + ' hour' + (h === 1 ? '' : 's') : 'under an hour'; };
function campWhen(c) {
  const now = Date.now() / 1000;
  if (c.status === 'live') return (c.views_until ? 'Posting closes in ' : 'Ends in ') + campSpan(c.end_at - now);
  if (c.status === 'upcoming') return 'Starts in ' + campSpan(c.start_at - now);
  if (c.status === 'counting') return 'Final view count in ' + campSpan(c.views_until - now);
  return 'Ended ' + new Date(Math.max(c.end_at, c.views_until || 0) * 1000).toLocaleDateString(undefined, {month:'short', day:'numeric'});
}
// The caption a campaign post starts with: the template with {title} and
// {streamer} filled from the clip, then any required hashtag or mention the
// template left out. The person can still edit it (TikTok requires that).
function campaignCaption(c, clip) {
  const title = (clip && (clip.clip_title || clip.stream_title)) || '';
  let cap = String(c.caption_template || '{title}')
    .replace(/[{]title[}]/g, title).replace(/[{]streamer[}]/g, (clip && clip.channel) || '').trim();
  const need = campaignMissing(c, cap);
  return (cap + (need.length ? ' ' + need.join(' ') : '')).trim();
}
// The same test as the server's caption_problems: a tag counts only as a whole
// word (#cup does not satisfy #cupfinal).
function campaignMissing(c, cap) {
  const low = String(cap || '').toLowerCase();
  const has = (tok, tail) => { let i = low.indexOf(tok);
    while (i >= 0) { if (!tail.test(low.charAt(i + tok.length))) return true; i = low.indexOf(tok, i + 1); }
    return false; };
  return [...(c.hashtags || []).filter(t => !has('#' + t.toLowerCase(), /[a-z0-9_]/)).map(t => '#' + t),
          ...(c.mentions || []).filter(h => !has('@' + h.toLowerCase(), /[a-z0-9_.]/)).map(h => '@' + h)];
}

// ── LEADERBOARD AND PRIZES (owner, 2026-10-23: "lets add 3 and 4") ──────────
// Every campaign in the listing carries `board`, its leaderboard as this
// viewer sees it (src/campaigns/results.board): names and scores, their own
// row, and once the winners stand, the winners and the viewer's own prize. It
// rides in the listing, so campaigns_changed (counts saved, winners picked, a
// prize sent) and refetchAll on a reconnect both bring it with them.
const CAMP_PAYOUT = {paypal: ['PayPal', 'Your PayPal email'], venmo: ['Venmo', 'Your Venmo @username'],
  cashapp: ['Cash App', 'Your $cashtag'], bank: ['Bank transfer', 'An email we can reach you at for your bank details'],
  other: ['Other', 'How you would like to be paid']};
const campNum = n => Number(n || 0).toLocaleString();
// How many clippers have joined a campaign (everyone sees it; kept live by
// campaign_join_count).
const campJoinedCount = n => campNum(n) + (n === 1 ? ' clipper' : ' clippers') + ' joined';
function campAgo(ts) {
  const s = Math.max(0, Date.now() / 1000 - ts);
  if (s < 60) return 'just now';
  if (s < 3600) return Math.round(s / 60) + ' min ago';
  if (s < 86400) return Math.round(s / 3600) + ' h ago';
  return new Date(ts * 1000).toLocaleDateString(undefined, {month: 'short', day: 'numeric'});
}

function CampaignWinners({ b }) {
  if (!b.winners.length) return <p className="cmp-muted">No prizes were won. They go back to the streamer.</p>;
  return (
    <ol className="cmp-split">
      {b.winners.map(w => <li key={w.place}><span>{campOrdinal(w.place - 1)} place: <b>{w.name}</b>
        {w.paid && <span className="cmp-paid">Paid</span>}</span><b>{campMoney(w.amount)}</b></li>)}
    </ol>
  );
}

function CampaignBoard({ c }) {
  const b = c.board;
  const row = (r, key) => (
    <li key={key} className={'cmp-row' + (r.you ? ' you' : '') + (r.rank <= (c.payouts || []).length ? ' top' : '')}>
      <span className="cmp-rank">{r.rank}</span>
      <span className="cmp-who"><b>{r.name}{r.you && <em className="cmp-you">You</em>}</b>
        <small>{r.clips} clip{r.clips === 1 ? '' : 's'}{r.counted < r.clips ? ', ' + (r.clips - r.counted) + ' not counted yet' : ''}</small></span>
      <span className="cmp-score">{campNum(r.score)}<small>{b.metric === 'engagement' ? 'engagement' : 'views'}</small></span>
    </li>);
  const mine = b.you && !b.rows.some(r => r.you);
  return (
    <section className="cmp-sec">
      <h3>{b.confirmed ? 'Final standings' : 'Leaderboard'}</h3>
      <p className="cmp-board-sub">
        {b.custom ? 'The organisers pick the winners of this one. The board ranks total views as a guide.'
          : 'Ranked by ' + c.judging_text.charAt(0).toLowerCase() + c.judging_text.slice(1) + '.'}
        {b.updated_at > 0 && ' Counts updated ' + campAgo(b.updated_at) + '.'}</p>
      {c.status === 'upcoming' ? <p className="cmp-muted">The leaderboard opens when the campaign starts.</p>
        : b.rows.length === 0 ? <p className="cmp-muted">{c.status === 'live'
            ? (c.links_required ? 'No entries yet. Post a clip for this campaign, add its link under Your entries, and you are on the board.'
              : 'No entries yet. Post a clip for this campaign and you are on the board.')
            : c.status === 'counting' ? 'Posting closed with no entries.' : 'This campaign ended with no entries.'}</p>
        : <ol className="cmp-rows">
            {b.rows.map(r => row(r, r.rank))}
            {mine && <li className="cmp-gap" aria-hidden="true">...</li>}
            {mine && row({...b.you, you: true}, 'you')}
          </ol>}
      {b.entrants > b.rows.length + (mine ? 1 : 0) && <p className="cmp-muted">{b.entrants} clippers in all.</p>}
      {c.status !== 'upcoming' && !b.confirmed && <p className="cmp-muted">Highlightz counts each entry's {b.metric === 'engagement'
        ? 'views, likes and comments' : 'views'} from the post itself. A new entry shows 0 until it is counted.</p>}
    </section>
  );
}

// A winner's own prize: where to send it, then that it was sent. Their payout
// details are seen only by them and Highlightz (results.board leaves them out
// of everyone else's).
function CampaignPrize({ c, flash, onRefresh }) {
  const p = c.board.prize;
  const [editing, setEditing] = useState(false);
  const [method, setMethod] = useState('paypal');
  const [address, setAddress] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  useEffect(() => { setErr(''); }, [method, address]);
  const asking = !p.paid && (!p.payee || editing);
  const startEdit = () => { setMethod(p.payee.method); setAddress(p.payee.address); setEditing(true); };
  const save = async e => {
    e.preventDefault();
    setBusy(true);
    setErr('');
    try {
      const res = await fetch('/campaigns/' + c.id + '/payout-details', {method: 'POST',
        headers: {'Content-Type': 'application/json'}, body: JSON.stringify({method, address})});
      const d = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(typeof d.detail === 'string' ? d.detail : 'That did not save. Try again.');
      setEditing(false);
      flash('Saved. We will send your prize there.');
      onRefresh();
    } catch (x) { setErr(String(x.message || x)); }
    setBusy(false);
  };
  return (
    <div className="cmp-box cmp-prize">
      <span className="cmp-k">Your prize</span>
      <b className="cmp-big">{campMoney(p.amount)}</b>
      <p>You won {campOrdinal(p.place - 1)} place in this campaign.</p>
      {p.paid ? <p className="cmp-won">Sent by {p.paid.method} on {new Date(p.paid.at * 1000).toLocaleDateString(undefined, {month: 'short', day: 'numeric'})}.</p>
        : asking ? <form className="cmp-pay" onSubmit={save}>
            <span className="cmp-k">Where should we send it?</span>
            <select className="ed-in" value={method} onChange={e => setMethod(e.target.value)} aria-label="How to pay you">
              {Object.keys(CAMP_PAYOUT).map(k => <option key={k} value={k}>{CAMP_PAYOUT[k][0]}</option>)}
            </select>
            <input className="ed-in" value={address} onChange={e => setAddress(e.target.value)} maxLength={200}
              placeholder={CAMP_PAYOUT[method][1]} aria-label={CAMP_PAYOUT[method][1]}/>
            <small>Never type a card or bank account number here. Only you and Highlightz see this.</small>
            {err && <small className="bad">{err}</small>}
            <button className="rd-btn grad" disabled={busy || address.trim().length < 3}>{busy ? 'Saving…' : 'Save'}</button>
            {editing && <button type="button" className="rd-btn sm" onClick={() => setEditing(false)}>Cancel</button>}
          </form>
        : <><p>We will send it by {(CAMP_PAYOUT[p.payee.method] || ['Other'])[0]} to <b>{p.payee.address}</b>.</p>
            <button className="rd-btn sm" onClick={startEdit}>Change</button></>}
    </div>
  );
}

function CampaignCard({ c, onOpen }) {
  const b = c.board || {};
  return (
    <button className="cmp-card hz" onClick={() => onOpen(c.id)}>
      <div className="cmp-img">{c.image_url ? <img src={c.image_url} alt="" loading="lazy"/> : <Icon name="trophy" size={32}/>}
        <span className={'cmp-status ' + c.status}>{CAMP_STATUS[c.status] || c.status}</span>
        {!c.published && <span className="cmp-status draft">Draft</span>}
        <span className="cmp-hz-badge"><Icon name="sparkles" size={12}/>Highlightz</span>
      </div>
      <div className="cmp-body">
        <b className="cmp-title">{c.title}</b>
        {c.summary && <span className="cmp-sum">{c.summary}</span>}
        <div className="cmp-meta">
          <span className="cmp-pool">{campMoney(c.prize_pool)}</span>
          <span>{c.winners ? c.winners + ' winner' + (c.winners === 1 ? '' : 's') : 'Prize pool'}</span>
          <span className="cmp-dot"/>
          <span>{campWhen(c)}</span>
          {c.joined_count > 0 && <><span className="cmp-dot"/><span>{campJoinedCount(c.joined_count)}</span></>}
          {b.prize ? <><span className="cmp-dot"/><span className="cmp-won">You won {campMoney(b.prize.amount)}</span></>
            : b.you && c.status !== 'upcoming' ? <><span className="cmp-dot"/><span>You are #{b.you.rank}</span></>
            : c.joined && (c.status === 'live' || c.status === 'upcoming') ? <><span className="cmp-dot"/><span className="cmp-joined">You joined</span></>
            : null}
        </div>
        {c.streamers.length > 0 && <div className="cmp-streamers">
          {c.streamers.slice(0, 4).map(st => <span key={st.platform + st.name} className="cmp-chip">{st.name}</span>)}
          {c.streamers.length > 4 && <span className="cmp-chip">+{c.streamers.length - 4}</span>}
        </div>}
      </div>
    </button>
  );
}

// JOIN TO SEE THE FULL DETAILS (owner, 2026-10-25). Until someone joins an
// upcoming or live campaign (`c.locked`), its page is the overview: picture,
// dates, prize, how winners are picked, streamers, platforms. The server sends
// the rules, the tags and caption a post needs and the leaderboard only once
// they have joined (src/campaigns/joins.py), and posting for it needs a join.
// The join's reply re-reads the list here; campaigns_changed, sent to this
// account alone, opens it in their other tabs.
function CampaignJoin({ c, flash, onRefresh }) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const join = async () => {
    setBusy(true);
    setErr('');
    try {
      const res = await fetch('/campaigns/' + c.id + '/join', {method: 'POST'});
      const d = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(typeof d.detail === 'string' ? d.detail : 'That did not work. Try again.');
      flash('You joined ' + c.title + '. The rules and what to post are on the page now.');
      onRefresh();
    } catch (x) { setErr(String(x.message || x)); }
    setBusy(false);
  };
  return (
    <div className="cmp-join">
      <div className="cmp-join-tx">
        <b>Join to see the full details</b>
        <span>The rules, the hashtags and caption your post needs, and the live leaderboard.
          {c.status === 'upcoming' ? ' Join now and be ready when it starts.' : ''}</span>
        <span className="cmp-join-n">{c.joined_count > 0 ? campJoinedCount(c.joined_count) + ' so far.' : 'Be the first to join.'}</span>
        {err && <small className="bad">{err}</small>}
      </div>
      <button className="rd-btn grad" disabled={busy} onClick={join}><Icon name="trophy" size={14}/>{busy ? 'Joining…' : 'Join campaign'}</button>
    </div>
  );
}

// Once they have joined (owner, 2026-10-25: "put a counter that tells people
// the current amount of people that joined inside the page after they hit
// join"), where the Join panel was. joined_count is kept live by
// campaign_join_count; the number is keyed on its value, so it bumps when
// it changes.
function CampaignJoinedCount({ c }) {
  const n = c.joined_count || 0;
  return (
    <div className="cmp-count" aria-live="polite">
      <b className="cmp-count-n" key={n}>{campNum(n)}</b>
      <div className="cmp-count-tx">
        <span className="cmp-k">{n === 1 ? 'Clipper joined' : 'Clippers joined'}</span>
        <span>You're in. This number updates live as more clippers join.</span>
      </div>
    </div>
  );
}

// THEIR ENTRIES, AND ENTRY LINKS (owner, 2026-10-25: "let them post their
// entry links if they want ... so it makes it easier to grade and score
// people ... dont make it forced"). Every entry of theirs (board.mine: posted
// from Highlightz or added by its link), whether it counts, and its views.
// While the campaign is live, anyone who joined, free accounts included, can
// enter a post they made themselves by pasting its link. Optional: posting
// from Highlightz enters by itself. Their own links only; the leaderboard
// shows nobody else's. EXCEPT where every clip needs its link (owner,
// 2026-12-04: "every clip needs to have a link submitted in order for it to
// count"; c.links_required): then every clip is entered here, and a post made
// from Highlightz waits as "Add its link to count", with a button that adds
// that post's own link.
const campShortUrl = u => String(u || '').replace(/^https?:[/][/](www[.])?/, '').slice(0, 56);
function CampaignMyEntries({ c, flash, onRefresh }) {
  const mine = (c.board && c.board.mine) || [];
  const live = c.status === 'live';
  const [url, setUrl] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  useEffect(() => { setErr(''); }, [url]);
  const tags = [...(c.hashtags || []).map(t => '#' + t), ...(c.mentions || []).map(h => '@' + h)];
  const where = c.platforms.map(p => CAMP_PLAT[p] || p).join(', ');
  const send = async (method, path, body) => {
    const res = await fetch(path, {method, headers: {'Content-Type': 'application/json'},
      body: body ? JSON.stringify(body) : undefined});
    const d = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(typeof d.detail === 'string' ? d.detail : 'That did not work. Try again.');
    return d;
  };
  const need = !!c.links_required;
  const add = async e => {
    e.preventDefault();
    setBusy(true);
    try {
      await send('POST', '/campaigns/' + c.id + '/entries', {url: url.trim()});
      setUrl('');
      flash('Added. Highlightz counts its views from the post.');
      onRefresh();
    } catch (x) { setErr(String(x.message || x)); }
    setBusy(false);
  };
  const addOwn = async en => {
    setBusy(true);
    try {
      await send('POST', '/campaigns/' + c.id + '/entries', {url: en.url});
      flash('Link added. This clip counts now.');
      onRefresh();
    } catch (x) { flash(String(x.message || x)); }
    setBusy(false);
  };
  const waiting = e => e.needs_link && e.why_not === 'link not added';
  const remove = async key => {
    if (!window.confirm('Remove this entry? It stops counting.')) return;
    try {
      await send('DELETE', '/campaigns/' + c.id + '/entries/' + encodeURIComponent(key));
      flash('Removed.');
      onRefresh();
    } catch (x) { flash(String(x.message || x)); }
  };
  const state = e => waiting(e) ? 'Add its link to count'
    : !e.eligible ? 'Not counting: ' + e.why_not
    : e.counted ? campNum(e.views) + ' views' : 'Not counted yet';
  return (
    <section className="cmp-sec">
      <h3>Your entries</h3>
      {mine.length > 0
        ? <ul className="cmp-mine">
            {mine.map(e => <li key={e.key}>
              <span className="cmp-chip">{CAMP_PLAT[e.platform] || e.platform}</span>
              <span className="cmp-mine-l">
                {e.url ? <a href={e.url} target="_blank" rel="noopener noreferrer">{campShortUrl(e.url)}</a> : <span>Posting now</span>}
                <small>{e.source === 'link' ? 'Added by link' : 'Posted from Highlightz'}</small>
              </span>
              <span className={'cmp-mine-s' + (!e.eligible ? ' off' : e.counted ? '' : ' wait')}>{state(e)}</span>
              {e.removable && <button className="rd-btn sm" onClick={() => remove(e.key)}>Remove</button>}
              {live && waiting(e) && e.url && <button className="rd-btn sm grad" disabled={busy} onClick={() => addOwn(e)}>Add its link</button>}
            </li>)}
          </ul>
        : <p className="cmp-muted">{live ? (need ? 'No entries yet. Add the link to every clip you post.' : 'No entries yet.')
            : c.status === 'upcoming' ? 'No entries yet. Entries open when the campaign starts.'
            : 'You had no entries in this campaign.'}</p>}
      {live && <form className="cmp-add" onSubmit={add}>
        <span className="cmp-k">{need ? 'Add the link to every clip' : 'Posted it yourself? Add the link'}</span>
        <div className="cmp-add-row">
          <input className="ed-in" value={url} onChange={e => setUrl(e.target.value)} maxLength={400} inputMode="url"
            placeholder={'Link to your ' + where + ' post'} aria-label="Link to your post"/>
          <button className="rd-btn grad" disabled={busy || url.trim().length < 8}>{busy ? 'Adding…' : 'Add entry'}</button>
        </div>
        <small>{need ? 'Every clip needs its link added here to count, clips posted from Highlightz included. ' : 'Optional. '}It has to be
          your own post, made while this campaign runs{tags.length ? ', with ' + tags.join(' ') + ' in the caption' : ''}.
          Highlightz counts its views from the post.</small>
        {err && <small className="bad">{err}</small>}
      </form>}
    </section>
  );
}

function CampaignPage({ c, onBack, onPostFor, canPost, postingOpen, flash, onRefresh }) {
  const tags = [...(c.hashtags || []).map(t => '#' + t), ...(c.mentions || []).map(h => '@' + h)];
  const b = c.board;
  const locked = !!c.locked;
  // While it can be joined, the count sits in a panel under the dates: the
  // Join panel before joining, the counter after. Otherwise in the header.
  const joinable = c.status === 'live' || c.status === 'upcoming';
  const counter = !locked && c.joined && joinable;
  // Platforms this viewer cannot post to from Highlightz yet (the server's
  // `held`: Instagram until Meta approves). They read "soon" and the Post
  // button needs one that is open; a post made there by hand still enters
  // by its link.
  const held = c.held || [];
  const postable = c.platforms.filter(p => !held.includes(p));
  const names = ps => ps.map(p => CAMP_PLAT[p] || p).join(' and ');
  return (
    <div className="cmp-page">
      <button className="rd-btn sm cmp-back" onClick={onBack}><Icon name="chevron" size={14} style={{transform:'rotate(90deg)'}}/>All campaigns</button>
      <div className="cmp-hero">
        {c.image_url ? <img src={c.image_url} alt=""/> : <div className="cmp-hero-ph"><Icon name="trophy" size={48}/></div>}
      </div>
      <div className="cmp-cols">
        <div className="cmp-main">
          <div className="cmp-head">
            <span className={'cmp-status ' + c.status}>{CAMP_STATUS[c.status] || c.status}</span>
            {c.joined && (c.status === 'live' || c.status === 'upcoming') && <span className="cmp-status joined">Joined</span>}
            {!c.published && <span className="cmp-status draft">Draft, only admins can see it</span>}
            <span className="cmp-when">{campWhen(c)}</span>
            {!locked && !counter && c.joined_count > 0 && <><span className="cmp-dot"/><span className="cmp-when">{campJoinedCount(c.joined_count)}</span></>}
          </div>
          <h2>{c.title}</h2>
          {c.summary && <p className="cmp-lede">{c.summary}</p>}
          <div className="cmp-dates">
            <div><span>Starts</span><b>{campDate(c.start_at)}</b></div>
            <div><span>{c.views_until ? 'Posting closes' : 'Ends'}</span><b>{campDate(c.end_at)}</b></div>
            {c.views_until > 0 && <div className="wide"><span>Views count until</span><b>{campDate(c.views_until)}</b>
              <small>Then the winners are picked.</small></div>}
          </div>
          {locked && <CampaignJoin c={c} flash={flash} onRefresh={onRefresh}/>}
          {counter && <CampaignJoinedCount c={c}/>}
          {b && b.confirmed && <section className="cmp-sec"><h3>Winners</h3><CampaignWinners b={b}/></section>}
          {b && <CampaignBoard c={c}/>}
          {!locked && c.joined && <CampaignMyEntries c={c} flash={flash} onRefresh={onRefresh}/>}
          {c.streamers.length > 0 && <section className="cmp-sec">
            <h3>Streamers</h3>
            <div className="cmp-streamers big">
              {c.streamers.map(st => (
                <a key={st.platform + st.name} className="cmp-chip" href={st.url} target="_blank" rel="noopener noreferrer">
                  {st.name}<small>{st.platform === 'kick' ? 'Kick' : 'Twitch'}</small>
                </a>))}
            </div>
          </section>}
          {!locked && <section className="cmp-sec">
            <h3>Rules</h3>
            {/* Owner, 2026-12-07: clips do not have to come from Highlightz. */}
            <p className="cmp-rule-key"><b>Clip it however you like.</b> A clip made with Highlightz or by hand
              (Twitch's Clip button, a screen recording, any editor) counts the same, as long as it follows the rules.</p>
            {c.links_required && <p className="cmp-rule-key"><b>Every clip needs its link added under Your entries to count.</b> A clip
              without its link does not count, even one posted from Highlightz.</p>}
            {c.rules ? <div className="cmp-rules">{c.rules}</div>
                     : <p className="cmp-muted">The full rules have not been posted yet.</p>}
          </section>}
        </div>
        <aside className="cmp-side">
          {b && b.prize && <CampaignPrize c={c} flash={flash} onRefresh={onRefresh}/>}
          <div className="cmp-box">
            <span className="cmp-k">Prize pool</span>
            <b className="cmp-big">{campMoney(c.prize_pool)}</b>
            {c.payouts.length > 0 && <ol className="cmp-split">
              {c.payouts.map((amt, i) => <li key={i}><span>{campOrdinal(i)} place</span><b>{campMoney(amt)}</b></li>)}
            </ol>}
          </div>
          <div className="cmp-box">
            <span className="cmp-k">How winners are picked</span>
            <p>{c.judging_text}</p>
            {c.views_until > 0 && <p className="cmp-muted">Views keep counting for {campSpan(c.views_until - c.end_at)} after
              posting closes, until {campDate(c.views_until)}, so a clip posted on the last day still has time to grow.</p>}
            {c.judging_note && <p className="cmp-muted cmp-pre">{c.judging_note}</p>}
          </div>
          <div className="cmp-box">
            <span className="cmp-k">Post it here</span>
            <div className="cmp-streamers">{c.platforms.map(p => <span key={p} className="cmp-chip">{CAMP_PLAT[p] || p}
              {held.includes(p) && <small>soon</small>}</span>)}</div>
            {held.length > 0 && (c.status === 'live' || c.status === 'upcoming') && <p className="cmp-muted">
              {'Posting to ' + names(held) + ' from Highlightz opens soon. You can post there yourself and add the link '
                + (locked ? 'once you join.' : 'under Your entries.')}</p>}
            {tags.length > 0 && <><span className="cmp-k">Your caption must include</span>
              <div className="cmp-streamers">{tags.map(t => <span key={t} className="cmp-chip tag">{t}</span>)}</div></>}
            {c.caption_template && <><span className="cmp-k">Suggested caption</span><p className="cmp-muted cmp-pre">{c.caption_template}</p></>}
            {c.links_required && (c.status === 'live' || c.status === 'upcoming') &&
              <p className="cmp-muted"><b>Every clip needs its link</b> added {locked ? 'on this page, once you join,' : 'under Your entries'} to count.</p>}
            {c.status === 'live' && canPost && postable.length > 0 && !locked &&
              <button className="rd-btn grad" onClick={() => onPostFor(c.id)}><Icon name="upload" size={14}/>Post a clip for this campaign</button>}
            {/* Two ways in: post it yourself and add the link (anyone who
                joined), or post it from Highlightz (Pro). */}
            {c.status === 'live' && !canPost && !locked && (postingOpen
              ? <><p className="cmp-muted">{c.links_required
                    ? 'Post your clip yourself and add its link under Your entries, or post it from Highlightz with Pro and add its link the same way.'
                    : 'Post your clip yourself and add its link under Your entries, or post it straight from Highlightz with Pro.'}</p>
                  <a className="rd-btn sm" href="/billing/paywall" style={{textDecoration:'none'}}>See plans</a></>
              : <p className="cmp-muted">Post your clip yourself and add its link under Your entries.</p>)}
            {c.status === 'upcoming' && <p className="cmp-muted">Entries open {campDate(c.start_at)}.</p>}
            {c.status === 'counting' && <p className="cmp-muted">Posting has closed. The entries keep gaining views
              until {campDate(c.views_until)}; then Highlightz picks the winners.</p>}
            {c.status === 'ended' && <p className="cmp-muted">{b && b.confirmed ? 'This campaign has ended and its winners are picked.'
              : 'This campaign has ended. Highlightz is judging the entries.'}</p>}
          </div>
        </aside>
      </div>
    </div>
  );
}

// The Marketplace's two halves (see the nav): shown on both screens when the
// account can use both, nothing when it can use one.
function MarketTabs({ tab, onGo, canCampaigns, canPromote }) {
  if (!(canCampaigns && canPromote) || !onGo) return null;
  return (
    <div className="mk-tabs" role="tablist" aria-label="Marketplace">
      <button role="tab" aria-selected={tab === 'campaigns'} className={tab === 'campaigns' ? 'on' : ''}
        onClick={() => onGo('campaigns')}><Icon name="trophy" size={14}/>Campaigns</button>
      <button role="tab" aria-selected={tab === 'promote'} className={tab === 'promote' ? 'on' : ''}
        onClick={() => onGo('promote')}><Icon name="megaphone" size={14}/>{/* One flex item: as two, the button's 8px gap opened up between the words. */}<span>Promote<span className="mk-long">&nbsp;your stream</span></span></button>
    </div>
  );
}

function CampaignsScreen({ campaigns, reach, watching, onWatch, onFind, onPostFor, canPost, postingOpen, flash, onRefresh, openRequest, onOpened, tabs = null }) {
  const [show, setShow] = useState('open');     // which statuses the grid lists
  const [openId, setOpenId] = useState(null);
  // Sent here to one campaign (an announcement's "See the campaign"): open
  // its page. If the list has not arrived yet it opens when it does.
  useEffect(() => { if (openRequest) { setOpenId(openRequest); onOpened(); } }, [openRequest]);
  const rows = campaigns || [];
  // Derived from the live list, so an admin's edit shows here as it happens and
  // a deleted campaign drops back to the grid rather than a stale page.
  const open = openId ? rows.find(c => c.id === openId) : null;
  if (campaigns === null) return <div className="rd-scroll"><div className="cmp">{tabs}<p className="cmp-muted">Loading campaigns…</p></div></div>;
  if (open) return <div className="rd-scroll"><CampaignPage c={open} onBack={() => setOpenId(null)} onPostFor={onPostFor} canPost={canPost}
    postingOpen={postingOpen} flash={flash} onRefresh={onRefresh}/></div>;
  // A prize waiting on its winner, above everything: an ended campaign is
  // under the Ended filter, where a winner would not think to look.
  const owed = rows.filter(c => c.board && c.board.prize && !c.board.prize.paid && !c.board.prize.payee);
  const counts = {open: rows.filter(c => c.status !== 'ended').length, live: rows.filter(c => c.status === 'live').length,
                  upcoming: rows.filter(c => c.status === 'upcoming').length, ended: rows.filter(c => c.status === 'ended').length};
  const shown = rows.filter(c => show === 'open' ? c.status !== 'ended' : c.status === show);
  const FILTERS = [['open', 'Live & upcoming'], ['live', 'Live'], ['upcoming', 'Upcoming'], ['ended', 'Ended']];
  return (
    <div className="rd-scroll">
      <div className="cmp">
        {tabs}
        <div className="cmp-top">
          <div>
            <h2>Campaigns</h2>
            <p className="cmp-muted">Clip the streamers in a campaign, post with its tags, and compete for the prize pool.</p>
          </div>
          <div className="apx-tabs">
            {FILTERS.map(([k, l]) => <button key={k} className={show === k ? 'on' : ''} onClick={() => setShow(k)}>{l}<small className="cmp-n">{counts[k]}</small></button>)}
          </div>
        </div>
        {owed.map(c => (
          <div key={c.id} className="cmp-banner">
            <Icon name="trophy" size={16}/>
            <span>You won <b>{campOrdinal(c.board.prize.place - 1)} place</b> in <b>{c.title}</b>: {campMoney(c.board.prize.amount)}. Say where to send it.</span>
            <button className="rd-btn sm" onClick={() => setOpenId(c.id)}>Open</button>
          </div>))}
        {shown.length === 0
          ? <div className="apx-empty"><span><Icon name="trophy" size={24}/></span><b>No campaigns here yet</b>
              <span>{rows.length ? 'Try another filter.' : 'New campaigns appear here the moment they are announced.'}</span></div>
          : <div className="cmp-grid">{shown.map(c => <CampaignCard key={c.id} c={c} onOpen={setOpenId}/>)}</div>}
        {(show === 'open' || show === 'live') && <ReachCampaigns data={reach} watching={watching} onWatch={onWatch} onFind={onFind}/>}
      </div>
    </div>
  );
}

// REACH, UNDER OURS (owner, 2026-12-08: "show people in the clipping
// marketplace current clipping campaigns that are going on in reach so people
// can clip them. This would help with showing people how they can earn money
// clipping"). Read from Reach's public pages and its Content Rewards page every
// 10 minutes on the server (src/campaigns/reach.py), newest first; nothing
// shows when that read is stale or empty. Each card goes to the campaign on
// Reach, or on Content Rewards where Reach's own page does not list it yet.
const reachPay = r => r.rate ? campMoney(r.rate) + (r.rate_to ? '–' + campMoney(r.rate_to) : '') + ' per 1,000 views'
  : r.pool ? 'Prize pool' : '';
const reachOnCR = r => ['https://contentrewards.com/', 'https://www.contentrewards.com/'].some(p => (r.url || '').startsWith(p));
function reachAgo(ts) {
  const m = Math.max(0, Math.round((Date.now() / 1000 - ts) / 60));
  return m < 2 ? 'just now' : m < 60 ? m + ' min ago' : Math.round(m / 60) + ' h ago';
}
// THE DAY IT WENT OUT (owner, 2026-12-24: "can we also put the date it was put
// out at if possible"). Reach's launch time for the campaign, from its list on
// Content Rewards or the campaign's own page (reach.published_at); a campaign
// neither dates shows none. The year only when it is not this one.
function reachDay(ts) {
  const d = new Date(ts * 1000);
  const o = d.getFullYear() === new Date().getFullYear() ? {month: 'short', day: 'numeric'}
    : {month: 'short', day: 'numeric', year: 'numeric'};
  return d.toLocaleDateString(undefined, o);
}
// FOR THE OWNER: how each of Reach's three lists last read from the server
// (admins only; /campaigns/reach sends `sources` to nobody else). A list at 0
// is why new campaigns are missing, and it says so here instead of in a log.
function reachSources(s) {
  if (!s || !s.at) return '';
  const notes = s.notes || {};
  const one = (k, label) => label + ' ' + (s[k] || 0) + (notes[k] ? ' (' + notes[k] + ')' : '');
  return 'Lists read ' + reachAgo(s.at) + ': ' + one('reach', "Reach's own") + ' · ' + one('store', 'storefront')
    + ' · ' + one('cr', 'Content Rewards');
}
// THE STREAMER, ONE PRESS AWAY (owner, 2026-12-08: "add a button under them for
// people to queue up the correct streamer connected to the campaign"). The
// channels come from the campaign's own page on Reach (reach.channels_in), so
// "Watch" adds exactly that channel, through the same add as Live Streams
// (plan limits, opt-outs and all). A campaign whose page links none offers
// "Find" instead: Live Streams, with its name typed into the add box, for the
// user to pick the right one. A channel already watched says so.
function ReachCampaigns({ data, watching, onWatch, onFind }) {
  const [busy, setBusy] = useState('');
  const rows = (data && data.rows) || [];
  if (!rows.length) return null;
  const watch = async (c) => {
    const k = c.platform + ':' + c.login;
    if (busy || !onWatch) return;
    setBusy(k);
    try { await onWatch(c.login, c.platform); } finally { setBusy(''); }
  };
  return (
    <section className="rch">
      <div className="cmp-top">
        <div>
          <h3>Paying now on Reach</h3>
          <p className="cmp-muted">Live clipping campaigns on Reach, another clipping marketplace. Watch the streamer with
            Highlightz, post the moments it catches, and submit your links on Reach.
            New to it? <a href="/learn" target="_blank" rel="noopener">The free Clipping School</a> teaches it.</p>
        </div>
        <span className="rch-when">{rows.length} live · checked {reachAgo(data.checked_at)}</span>
      </div>
      {/* Owner, 2026-12-08: first a highlighted box, then "That warning is too
          big I need it to be a small disclaimer ... just say something like make
          sure to check the rules when posting to these. dont highlight it". */}
      <p className="rch-note">Make sure to check each campaign's rules on Reach before you post to it.</p>
      {reachSources(data.sources) && <p className="rch-note">{reachSources(data.sources)}</p>}
      <div className="cmp-grid">
        {rows.map(r => (
          <div key={r.url} className="cmp-card rch-card">
            {/* The campaign's own picture, from Reach (src/campaigns/reach.py),
                loaded with no referrer; the plain header if it fails. */}
            <a className="cmp-img rch-img" href={r.url} target="_blank" rel="noopener noreferrer" tabIndex={-1} aria-hidden="true">
              <Icon name="trophy" size={32}/>
              {r.image && <img src={r.image} alt="" loading="lazy" decoding="async" referrerPolicy="no-referrer"
                onError={e => { e.currentTarget.style.display = 'none'; }}/>}
              <span className="cmp-status live">Live</span>
            </a>
            <div className="cmp-body">
              <span className="rch-on">On Reach{r.launched ? <span className="rch-day"> · Launched {reachDay(r.launched)}</span> : null}</span>
              <a className="cmp-title rch-title" href={r.url} target="_blank" rel="noopener noreferrer">{r.title}</a>
              <div className="cmp-meta">
                <span className="cmp-pool">{campMoney(r.budget)}</span>
                <span>{r.pool ? 'pool' : 'budget'}</span>
                {reachPay(r) && !r.pool && <><span className="cmp-dot"/><span>{reachPay(r)}</span></>}
                {r.paid != null && r.paid > 0 && <><span className="cmp-dot"/><span>{campMoney(r.paid)} paid out</span></>}
              </div>
              {r.name && <div className="cmp-streamers"><span className="cmp-chip">{r.name}</span></div>}
              <div className="rch-acts">
                {(r.channels || []).length
                  ? r.channels.map(c => {
                      const k = c.platform + ':' + c.login;
                      return watching && watching.has(k)
                        ? <button key={k} className="rch-watching" onClick={() => onWatch && onWatch(c.login, c.platform)}
                            title={'Open ' + c.login + ' in Live Streams (' + (c.platform === 'kick' ? 'Kick' : 'Twitch') + ')'}>
                            <Icon name="check" size={12}/>Watching {c.login}<small className="rch-plat">{c.platform === 'kick' ? 'Kick' : 'Twitch'}</small></button>
                        : <button key={k} className="rd-btn sm grad" disabled={!!busy} onClick={() => watch(c)}
                            title={'Add ' + c.login + ' (' + (c.platform === 'kick' ? 'Kick' : 'Twitch') + ') to your Live Streams'}>
                            <Icon name="plus" size={12}/>{busy === k ? 'Adding…' : 'Watch ' + c.login}
                            <small className="rch-plat">{c.platform === 'kick' ? 'Kick' : 'Twitch'}</small></button>;
                    })
                  : r.find && onFind
                    ? <button className="rd-btn sm" onClick={() => onFind(r.find)} title={'Search for ' + r.find + ' in Live Streams'}>
                        <Icon name="search" size={12}/>Find {r.find}</button>
                    : null}
                <a className="rch-go" href={r.url} target="_blank" rel="noopener noreferrer">{reachOnCR(r) ? 'Rules & join on Content Rewards' : 'Rules & join on Reach'} <Icon name="link" size={12}/></a>
              </div>
            </div>
          </div>))}
      </div>
    </section>
  );
}

// Above the Clip Library while someone is posting for a campaign: says which,
// and that the Post button fills the caption in. "Done" ends it.
function CampaignPostBanner({ c, onDone }) {
  return (
    <div className="cmp-banner">
      <Icon name="trophy" size={16}/>
      <span>Posting for <b>{c.title}</b>. Press <b>Post</b> on any clip: its caption and required tags are filled in.
        {c.links_required ? ' Then add its link on the campaign page: every clip needs its link to count.' : ''}</span>
      <button className="rd-btn sm" onClick={onDone}>Done</button>
    </div>
  );
}

// ── PROMOTE: streamers fund campaigns (owner, 2026-10-23) ─────────────────────
// "let the streamers be able to request a campaign for their streams after they
// sign up with an account (which they can do for free) ... they can also choose
// the amount of money they want to put into the campaign." A request is sent
// here, an admin approves it (or asks for changes, or declines), the streamer
// pays the quote through Stripe, and the payment publishes it to the Campaigns
// marketplace. Live: App holds the list (/campaign-requests), refetchAll re-reads
// it on every reconnect, and campaign_request_updated re-reads it and says what
// changed. Admins always see it; everyone else once CAMPAIGN_REQUESTS_ENABLED is on.
function canPromoteFor(me) {
  return !!(me && (me.is_admin || (me.features || {}).campaign_requests));
}
const PM_STATUS = {submitted: ['In review', 'work'], changes_requested: ['Changes requested', 'warn'],
  approved: ['Approved: ready to pay', 'ok'], published: ['Published', 'ok'],
  declined: ['Declined', 'off'], cancelled: ['Withdrawn', 'off']};
const PM_BUDGETS = [250, 500, 1000, 2500, 5000];
const pmMoney = n => '$' + Number(n || 0).toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2});
const pmCents = v => Math.round((Number(v) || 0) * 100);
const pmAmt = c => c % 100 === 0 ? String(c / 100) : (c / 100).toFixed(2);
const pmFeeText = pr => pr.fee_waived ? 'nothing, campaigns are free to run on Studio' :
  [pr.flat_fee ? campMoney(pr.flat_fee) + ' per campaign' : '',
  pr.fee_pct ? pr.fee_pct + '% of the budget' : ''].filter(Boolean).join(' plus ') || 'nothing';
// campaigns.requests.quote(), in whole cents with the percentage rounded half
// up, so the total shown is the total Stripe will be asked for.
function pmQuote(pr, budget) {
  const b = pmCents(budget), flat = pmCents(pr.flat_fee), bp = Math.round((Number(pr.fee_pct) || 0) * 100);
  const pct = Math.floor((b * bp + 5000) / 10000);
  return {budget: b, flat, pct, total: b + flat + pct};
}
// Prizes from a budget in cents. Shares are percentages; what rounding leaves
// over goes to first place, so the places always add up to the budget exactly.
function pmSplit(cents, shares) {
  const out = shares.map(s => Math.floor(cents * s / 100));
  out[0] += cents - out.reduce((a, b) => a + b, 0);
  return out.map(pmAmt);
}
function pmEven(cents, n) {
  n = Math.max(1, n || 1);
  const each = Math.floor(cents / n), out = Array(n).fill(each);
  out[0] += cents - each * n;
  return out.map(pmAmt);
}
// A channel as typed or pasted: twitch.tv/name, kick.com/name, @name or a name.
function pmChan(v) {
  let s = String(v || '').trim();
  const cut = s.lastIndexOf('/');
  if (cut >= 0) s = s.slice(cut + 1);
  while (s.charAt(0) === '@') s = s.slice(1);
  return s.split('?')[0].trim();
}
function pmLocalInput(ts) {
  if (!ts) return '';
  const d = new Date(ts * 1000), p = n => String(n).padStart(2, '0');
  return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()) + 'T' + p(d.getHours()) + ':' + p(d.getMinutes());
}
function pmBlank(pr, account) {
  const budget = Math.min(Math.max(Number(pr.min_budget) || 0, 500), Number(pr.max_budget) || 500);
  const chans = ((account && account.channels) || []).slice(0, 1);
  return {streamers: chans.length ? chans.map(c => ({platform: c.platform, name: c.name})) : [{platform: 'twitch', name: ''}],
    title: '', summary: '', brief: '', rules: '', budget: String(budget), payouts: pmSplit(budget * 100, [50, 30, 20]),
    judging: 'top_clip_views', judging_n: 3, judging_note: '', start_mode: 'asap', start_at: '', duration_days: 14,
    platforms: ['tiktok', 'youtube', 'instagram'], hashtags: '', mentions: '', caption_template: '',
    contact_email: (account && account.email) || '', contact_discord: '', agree: false};
}
function pmFromRow(r) {
  return {streamers: r.streamers.map(s => ({platform: s.platform, name: s.name})),
    title: r.title, summary: r.summary, brief: r.brief, rules: r.rules || '', budget: String(r.budget),
    payouts: r.payouts.map(p => pmAmt(pmCents(p))), judging: r.judging, judging_n: r.judging_n || 3,
    judging_note: r.judging_note || '', start_mode: r.start_mode, start_at: pmLocalInput(r.start_at),
    duration_days: r.duration_days, platforms: [...r.platforms],
    hashtags: (r.hashtags || []).map(t => '#' + t).join(' '), mentions: (r.mentions || []).map(h => '@' + h).join(' '),
    caption_template: r.caption_template || '', contact_email: r.contact_email || '',
    contact_discord: r.contact_discord || '', agree: true};
}
async function pmUpload(id, file) {
  const fd = new FormData();
  fd.append('file', file);
  const res = await fetch('/campaign-requests/' + id + '/image', {method: 'POST', body: fd});
  const d = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof d.detail === 'string' ? d.detail : 'The picture did not upload.');
  return d;
}

function PromoteEmpty({ onStart, canStart }) {
  const steps = [['Tell us what you want', 'Your channel, what to clip, your rules, where clips go, and your budget split into prizes.'],
    ['We review it', 'A person reads every request, usually within a day, and approves it or says what to change.'],
    ['Pay, and it goes live', 'Pay the budget plus the fee by card. The campaign goes into the marketplace for clippers.'],
    ['Winners get paid', 'When it ends we judge the entries your way and pay the whole prize pool to the winners.']];
  return (
    <div className="apx-card pm-empty">
      <h3 style={{margin: 0}}>How a campaign works</h3>
      <div className="pm-steps">{steps.map(([t, d], i) => <div key={t}><i>{'0' + (i + 1)}</i><b>{t}</b><span>{d}</span></div>)}</div>
      <div><button className="rd-btn grad" disabled={!canStart} onClick={onStart}><Icon name="plus" size={14}/>Request your first campaign</button></div>
    </div>
  );
}

// Sent, Approved, Paid, Live: where a request is, at a glance.
function PromoteTrack({ r, cs }) {
  const stage = {submitted: 1, changes_requested: 1, approved: 2, published: cs === 'upcoming' ? 3 : 4}[r.status] || 0;
  const warn = r.status === 'changes_requested';
  return (
    <div className="pm-track">
      {['Sent', 'Approved', 'Paid', 'Live'].map((label, i) => (
        <div key={label} className={i < stage ? 'done' : i === stage ? 'now' + (warn ? ' warn' : '') : ''}><i/>{label}</div>
      ))}
    </div>
  );
}

function PromoteDetails({ r }) {
  const tags = [...(r.hashtags || []).map(t => '#' + t), ...(r.mentions || []).map(h => '@' + h)];
  return (
    <div className="pm-det">
      <div className="wide"><span>What to clip</span><p>{r.brief}</p></div>
      {r.rules && <div className="wide"><span>Rules</span><p>{r.rules}</p></div>}
      <div><span>Prizes</span><ol className="cmp-split">{r.payouts.map((p, i) =>
        <li key={i}><span>{campOrdinal(i)} place</span><b>{pmMoney(p)}</b></li>)}</ol></div>
      <div><span>Winners picked by</span><p>{r.judging_text}</p>{r.judging_note && <p>{r.judging_note}</p>}</div>
      <div><span>Runs</span><p>{r.duration_days} day{r.duration_days === 1 ? '' : 's'}, {r.start_mode === 'date' && r.start_at
        ? 'from ' + campDate(r.start_at) : 'from payment'}</p></div>
      <div><span>Posted to</span><p>{r.platforms.map(p => CAMP_PLAT[p] || p).join(', ')}</p></div>
      {tags.length > 0 && <div><span>Every post must include</span><p>{tags.join(' ')}</p></div>}
      {r.caption_template && <div><span>Suggested caption</span><p>{r.caption_template}</p></div>}
      <div><span>Price</span><p>{pmMoney(r.quote.budget)} prize pool + {pmMoney(r.quote.fees)} fee = {pmMoney(r.quote.total)}</p></div>
      <div><span>Contact</span><p>{r.contact_email}</p>{r.contact_discord && <p>Discord: {r.contact_discord}</p>}</div>
    </div>
  );
}

// How a published campaign is doing, for the streamer who paid for it
// (src/campaigns/results.summary): entries, views, its best clips with their
// links, the winners, and any unwon prizes coming back. Kept current by
// campaigns_changed, which every count, pick and payment sends.
function PromoteResults({ s, live }) {
  const one = (n, word, many) => campNum(n) + ' ' + (n === 1 ? word : many);
  return (
    <div className="pm-res">
      <div className="pm-res-stats">
        <div><b>{campNum(s.entries)}</b><span>{s.entries === 1 ? 'entry' : 'entries'}</span></div>
        <div><b>{campNum(s.clippers)}</b><span>{s.clippers === 1 ? 'clipper' : 'clippers'}</span></div>
        <div><b>{campNum(s.views)}</b><span>views counted</span></div>
      </div>
      {s.entries === 0 ? <p className="pm-msg">{live ? 'No entries yet. Clips posted for your campaign show here with their views.'
          : 'Your campaign ended with no entries.'}</p>
        : s.counted < s.entries && <p className="pm-msg">{one(s.entries - s.counted, 'entry is', 'entries are')} not counted yet.</p>}
      {s.top.length > 0 && <>
        <span className="pm-res-k">Top clips</span>
        <ol>{s.top.map((t, i) => <li key={i}>
          {t.url ? <a href={t.url} target="_blank" rel="noopener noreferrer">{t.name}</a> : <span>{t.name}</span>}
          <small>{CAMP_PLAT[t.platform] || t.platform}</small><b>{one(t.views, 'view', 'views')}</b></li>)}</ol></>}
      {s.confirmed && <>
        <span className="pm-res-k">Winners</span>
        {s.winners.length ? <ol>{s.winners.map(w => <li key={w.place}><span>{campOrdinal(w.place - 1)}: <b>{w.name}</b></span>
          <small>{w.paid ? 'paid' : 'being paid'}</small><b>{pmMoney(w.amount)}</b></li>)}</ol>
          : <p className="pm-msg">No prizes were won.</p>}
        {s.unwon > 0 && <p className="pm-msg">{s.refund_status === 'refunded'
          ? 'We refunded the ' + pmMoney(s.unwon) + ' of prizes nobody won.'
          : pmMoney(s.unwon) + ' of prizes went unwon. We are refunding it to you.'}</p>}</>}
    </div>
  );
}

function PromoteCard({ r, busy, payments, onPay, onEdit, onWithdraw, canCampaigns, onOpenCampaigns }) {
  const [open, setOpen] = useState(false);
  const now = Date.now() / 1000, c = r.campaign;
  // From the clock, not the server's word at fetch time: a campaign that
  // starts while the tab is open reads Live on the next render. Counting is
  // its grace period: posting closed, the entries still gaining views.
  const cs = c ? (now < c.start_at ? 'upcoming' : now < c.end_at ? 'live'
    : now < (c.views_until || 0) ? 'counting' : 'ended') : '';
  const st = r.status === 'published'
    ? ({live: ['Live', 'ok'], upcoming: ['Paid: starts soon', 'ok'], counting: ['Counting views', 'ok'],
        ended: ['Ended', 'off']}[cs] || PM_STATUS.published)
    : (PM_STATUS[r.status] || [r.status, '']);
  const chans = r.streamers.map(s => s.name + (s.platform === 'kick' ? ' (Kick)' : '')).join(', ');
  const editable = r.status === 'submitted' || r.status === 'changes_requested';
  const live = c && cs === 'live', soon = c && cs === 'upcoming', over = c && cs === 'ended',
        counting = c && cs === 'counting';
  return (
    <div className={'pm-card ' + r.status}>
      <div className="pm-card-top">
        <div className="pm-pic">{r.image_url ? <img src={r.image_url} alt=""/> : <Icon name="megaphone" size={22}/>}</div>
        <div className="pm-card-tx">
          <div className="pm-card-h"><b>{r.title}</b><span className={'pm-pill ' + st[1]}>{st[0]}</span></div>
          <span className="pm-card-sub">{chans} &middot; {r.duration_days} day{r.duration_days === 1 ? '' : 's'} &middot; sent {new Date(r.created_at * 1000).toLocaleDateString(undefined, {month: 'short', day: 'numeric'})}</span>
        </div>
        <div className="pm-card-money"><b>{campMoney(r.budget)}</b><span>prize pool</span></div>
      </div>
      {r.status !== 'declined' && r.status !== 'cancelled' && <PromoteTrack r={r} cs={cs}/>}
      {r.status === 'submitted' && <p className="pm-msg">We are reviewing it. You will hear back right here, usually within a day.</p>}
      {r.status === 'changes_requested' && <div className="pm-note warn"><b>What to change</b><span>{r.admin_note}</span></div>}
      {r.status === 'approved' && r.admin_note && <div className="pm-note ok"><b>From Highlightz</b><span>{r.admin_note}</span></div>}
      {r.status === 'approved' && <p className="pm-msg">Approved. Pay <b>{pmMoney(r.quote.total)}</b> to publish it: {pmMoney(r.quote.budget)} prize
        pool and a {pmMoney(r.quote.fees)} fee.{payments ? '' : ' Card payments are not switched on yet; we will email you when you can pay.'}</p>}
      {r.status === 'published' && <p className="pm-msg">
        {live ? 'Live in the Marketplace until ' + campDate(c.end_at) + '. '
            + (c.views_until ? 'Views keep counting until ' + campDate(c.views_until) + '. ' : '')
          : soon ? 'It goes live in the marketplace ' + campDate(c.start_at) + '. '
          : counting ? 'Posting closed ' + campDate(c.end_at) + '. The entries keep gaining views until '
            + campDate(c.views_until) + ', then Highlightz picks the winners. '
          : over ? 'Ended ' + campDate(Math.max(c.end_at, c.views_until || 0)) + '. ' + (r.results && r.results.confirmed
            ? 'The winners are picked. ' : 'Highlightz judges the entries and pays the winners. ') : ''}
        {r.payment === 'stripe' ? 'Paid ' + pmMoney((r.amount_paid_cents || 0) / 100) + '.' : 'Published by Highlightz at no charge.'}</p>}
      {r.status === 'published' && r.results && (live || counting || over) && <PromoteResults s={r.results} live={live}/>}
      {r.status === 'declined' && <div className="pm-note off"><b>Declined</b><span>{r.admin_note || 'This request was declined.'}</span></div>}
      {r.status === 'cancelled' && <p className="pm-msg">You withdrew this request.</p>}
      <div className="pm-card-act">
        {r.status === 'approved' && payments &&
          <button className="rd-btn grad" disabled={busy} onClick={() => onPay(r)}><Icon name="card" size={14}/>{busy ? 'Opening checkout…' : 'Pay ' + pmMoney(r.quote.total)}</button>}
        {editable && <button className={'rd-btn' + (r.status === 'changes_requested' ? ' grad' : ' sm')} disabled={busy} onClick={() => onEdit(r)}>Edit</button>}
        {r.status === 'published' && canCampaigns &&
          <button className="rd-btn sm" onClick={onOpenCampaigns}><Icon name="trophy" size={13}/>See it in the Marketplace</button>}
        <button className="rd-btn sm" onClick={() => setOpen(o => !o)}>{open ? 'Hide details' : 'Details'}</button>
        {(editable || r.status === 'approved') && <button className="rd-btn sm" disabled={busy} onClick={() => onWithdraw(r)}>Withdraw</button>}
      </div>
      {open && <PromoteDetails r={r}/>}
    </div>
  );
}

function PromoteForm({ data, row, flash, onDone }) {
  const pr = data.pricing, lim = data.limits || {};
  const maxPlaces = lim.max_places || 20, maxChans = lim.max_streamers || 5;
  const daysMin = lim.days_min || 1, daysMax = lim.days_max || 60;
  const minPlace = Math.round((lim.min_place || 1) * 100);
  const [f, setF] = useState(() => row ? pmFromRow(row) : pmBlank(pr, data.account));
  // 'all' | 'top3' | 'top5' | 'even' follow the budget as it changes; typing a
  // prize makes the split 'custom', which nothing rewrites.
  const [split, setSplit] = useState(row ? 'custom' : 'top3');
  const [pic, setPic] = useState(null);            // a picture for a request not sent yet
  const [picUrl, setPicUrl] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  useEffect(() => () => { if (picUrl) URL.revokeObjectURL(picUrl); }, [picUrl]);
  // A refusal answers the form as it was sent; once they change it, it goes.
  useEffect(() => { setErr(''); }, [f]);
  const set = (k, v) => setF(o => ({...o, [k]: v}));
  // An admin's review can land while this is open: the row is the live one,
  // so the form says so instead of failing on save.
  const locked = !!row && row.status !== 'submitted' && row.status !== 'changes_requested';
  const q = pmQuote(pr, f.budget);
  const cents = f.payouts.map(pmCents);
  const sum = cents.reduce((a, b) => a + b, 0);
  const minB = pmCents(pr.min_budget), maxB = pmCents(pr.max_budget);
  const budgetBad = q.budget < minB ? 'The smallest budget is ' + campMoney(pr.min_budget) + '.'
    : q.budget > maxB ? 'The largest budget here is ' + campMoney(pr.max_budget) + '. Email us for a bigger campaign.' : '';
  const resplit = (b, mode, n) => mode === 'all' ? [pmAmt(b)] : mode === 'top3' ? pmSplit(b, [50, 30, 20])
    : mode === 'top5' ? pmSplit(b, [40, 25, 15, 12, 8]) : mode === 'even' ? pmEven(b, n) : null;
  const setBudget = v => setF(o => {
    const ps = resplit(pmCents(v), split, o.payouts.length);
    return ps ? {...o, budget: v, payouts: ps} : {...o, budget: v};
  });
  const pickSplit = mode => {
    setSplit(mode);
    const ps = resplit(q.budget, mode, Math.max(2, f.payouts.length));
    if (ps) set('payouts', ps);
  };
  const setPlace = (i, v) => { setSplit('custom'); setF(o => ({...o, payouts: o.payouts.map((p, j) => j === i ? v : p)})); };
  const addPlace = () => split === 'even' ? set('payouts', pmEven(q.budget, f.payouts.length + 1))
    : (setSplit('custom'), set('payouts', [...f.payouts, '']));
  const dropPlace = i => split === 'even' ? set('payouts', pmEven(q.budget, f.payouts.length - 1))
    : (setSplit('custom'), set('payouts', f.payouts.filter((_, j) => j !== i)));
  const firstFix = q.budget - sum + (cents[0] || 0);
  const fillFirst = () => { setSplit('custom'); set('payouts', [pmAmt(firstFix), ...f.payouts.slice(1)]); };
  const setChan = (i, patch) => setF(o => ({...o, streamers: o.streamers.map((s, j) => j === i ? {...s, ...patch} : s)}));
  const mine = ((data.account && data.account.channels) || []).some(c => f.streamers.some(s =>
    s.platform === c.platform && pmChan(s.name).toLowerCase() === String(c.name).toLowerCase()));
  const togglePlat = p => set('platforms', f.platforms.includes(p) ? f.platforms.filter(x => x !== p) : [...f.platforms, p]);
  const prizesOk = sum === q.budget && cents.every(c => c >= minPlace);

  const choosePic = async file => {
    if (!file) return;
    if (!['image/png', 'image/jpeg', 'image/webp'].includes(file.type)) { setErr('Use a PNG, JPEG or WebP picture.'); return; }
    if (file.size > 5 * 1024 * 1024) { setErr('The picture must be 5 MB or smaller.'); return; }
    setErr('');
    if (!row) { setPic(file); setPicUrl(URL.createObjectURL(file)); return; }
    setBusy(true);
    try { await pmUpload(row.id, file); flash('Picture saved.'); }
    catch (e) { setErr(String(e.message || e)); }
    setBusy(false);
  };

  const submit = async () => {
    setErr('');
    if (!f.agree) { setErr('Tick the box at the end to confirm you can promote these channels and agree to the campaign terms.'); return; }
    setBusy(true);
    const body = {...f, budget: q.budget / 100, payouts: cents.map(c => c / 100),
      streamers: f.streamers.filter(s => pmChan(s.name)).map(s => ({platform: s.platform, name: pmChan(s.name)})),
      judging_n: Number(f.judging_n) || 3, duration_days: Number(f.duration_days) || 0,
      start_at: f.start_mode === 'date' && f.start_at ? new Date(f.start_at).getTime() / 1000 : 0};
    let saved = null;
    try {
      const res = await fetch(row ? '/campaign-requests/' + row.id : '/campaign-requests',
        {method: row ? 'PUT' : 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
      const d = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(typeof d.detail === 'string' ? d.detail : 'Could not send it. Try again.');
      saved = d;
    } catch (e) { setErr(String(e.message || e)); setBusy(false); return; }
    if (pic) { try { await pmUpload(saved.id, pic); } catch (e) { flash(String(e.message || e)); } }
    setBusy(false);
    onDone();
  };

  const optional = <span style={{textTransform: 'none', letterSpacing: 0, fontWeight: 600}}> (optional)</span>;
  const picShown = picUrl || (row && row.image_url) || '';
  return (
    <div className="pm">
      <div>
        <button className="rd-btn sm cmp-back" onClick={onDone}><Icon name="chevron" size={14} style={{transform: 'rotate(90deg)'}}/>Your requests</button>
        <div className="cmp-top" style={{marginTop: 16}}>
          <div>
            <h2>{row ? 'Edit your campaign request' : 'Request a campaign'}</h2>
            <p className="cmp-muted">Tell clippers what you want. A person at Highlightz reviews every request before anything is charged.</p>
          </div>
        </div>
      </div>
      {locked && <div className="pm-lock">This request is {(PM_STATUS[row.status] || [row.status])[0].toLowerCase()} now, so it can no longer be changed here.</div>}
      <div className="pm-form">
        <div className="pm-secs">
          <section className="pm-sec">
            <div className="pm-sec-h"><span className="apx-n">1</span><div><h3>Your channel</h3>
              <p>The streams clippers will clip. Add up to {maxChans} if you stream as a group.</p></div></div>
            {f.streamers.map((s, i) => (
              <div className="pm-chan" key={i}>
                <select className="ed-in" value={s.platform} aria-label="Platform" onChange={e => setChan(i, {platform: e.target.value})}>
                  <option value="twitch">Twitch</option><option value="kick">Kick</option>
                </select>
                <input className="ed-in" value={s.name} placeholder="Channel name" maxLength={80} aria-label="Channel name"
                  autoComplete="off" spellCheck="false" onChange={e => setChan(i, {name: e.target.value})}
                  onBlur={e => setChan(i, {name: pmChan(e.target.value)})}/>
                {f.streamers.length > 1
                  ? <button type="button" className="pm-x" aria-label="Remove this channel" onClick={() => set('streamers', f.streamers.filter((_, j) => j !== i))}><Icon name="x" size={14}/></button>
                  : <span/>}
              </div>
            ))}
            {f.streamers.length < maxChans &&
              <div><button type="button" className="rd-btn sm" onClick={() => set('streamers', [...f.streamers, {platform: 'twitch', name: ''}])}><Icon name="plus" size={13}/>Add a channel</button></div>}
            <p className="cmp-muted">{mine ? 'You are signed in as this channel, so our reviewers see the request as verified.'
              : 'Asking for a channel that is not yours? That is fine with the streamer’s permission: say how you work with them in the brief below.'}</p>
          </section>

          <section className="pm-sec">
            <div className="pm-sec-h"><span className="apx-n">2</span><div><h3>The campaign</h3>
              <p>What clippers see on the campaign page.</p></div></div>
            <div className="pm-f"><label htmlFor="pm-title">Name</label>
              <input id="pm-title" className="ed-in" value={f.title} maxLength={120} placeholder="e.g. Clip my comeback week"
                onChange={e => set('title', e.target.value)}/></div>
            <div className="pm-f"><label htmlFor="pm-sum">One-line description</label>
              <input id="pm-sum" className="ed-in" value={f.summary} maxLength={300} placeholder="Shown on the campaign card in the marketplace"
                onChange={e => set('summary', e.target.value)}/></div>
            <div className="pm-f"><label htmlFor="pm-brief">What clippers should clip</label>
              <textarea id="pm-brief" className="ed-in" rows={5} value={f.brief} maxLength={4000}
                placeholder="The moments you want: clutch plays, reactions, a running bit, a new game. Anything clippers should know about you and your stream."
                onChange={e => set('brief', e.target.value)}/>
              <small className={f.brief.trim() && f.brief.trim().length < 20 ? 'bad' : ''}>
                {f.brief.trim().length < 20 ? 'A few sentences at least.' : f.brief.length + ' of 4,000 characters'}</small></div>
            <div className="pm-f"><label htmlFor="pm-rules">Rules{optional}</label>
              <textarea id="pm-rules" className="ed-in" rows={4} value={f.rules} maxLength={8000}
                placeholder="Clip length, language, anything off limits." onChange={e => set('rules', e.target.value)}/></div>
            <div className="pm-f"><span className="pm-lab">Picture{optional}</span>
              <div className="pm-picrow">
                <div className="pm-picbox">{picShown ? <img src={picShown} alt=""/> : <Icon name="megaphone" size={26}/>}</div>
                <div style={{display: 'flex', flexDirection: 'column', gap: 8, alignItems: 'flex-start'}}>
                  <span className="rd-btn sm pm-filebtn"><Icon name="upload" size={13}/>{picShown ? 'Change picture' : 'Choose a picture'}
                    <input type="file" accept="image/png,image/jpeg,image/webp" aria-label="Campaign picture" disabled={busy || locked}
                      onChange={e => { choosePic(e.target.files && e.target.files[0]); e.target.value = ''; }}/></span>
                  <span className="cmp-muted" style={{margin: 0, fontSize: 12}}>PNG, JPEG or WebP, up to 5 MB. 16:9 looks best on the card.</span>
                </div>
              </div></div>
          </section>

          <section className="pm-sec">
            <div className="pm-sec-h"><span className="apx-n">3</span><div><h3>Budget and prizes</h3>
              <p>Your budget is the prize pool, and all of it is paid to the winning clippers. Our fee is added on top.</p></div></div>
            <div className="pm-f"><label htmlFor="pm-budget">Budget</label>
              <span className="pm-money big"><i>$</i><input id="pm-budget" className="ed-in" type="number" inputMode="decimal"
                min={pr.min_budget} max={pr.max_budget} step="1" value={f.budget} onChange={e => setBudget(e.target.value)}/></span>
              <div className="pm-chips">{PM_BUDGETS.filter(v => v >= pr.min_budget && v <= pr.max_budget).map(v =>
                <button type="button" key={v} className={'pm-chipbtn' + (q.budget === v * 100 ? ' on' : '')} onClick={() => setBudget(String(v))}>{campMoney(v)}</button>)}</div>
              <small className={budgetBad ? 'bad' : ''}>{budgetBad || 'Any amount from ' + campMoney(pr.min_budget) + ' to ' + campMoney(pr.max_budget) + '.'}</small></div>
            <div className="pm-f"><span className="pm-lab">How the prizes are split</span>
              <div className="pm-chips">{[['all', 'Winner takes all'], ['top3', 'Top 3'], ['top5', 'Top 5'], ['even', 'Even split'], ['custom', 'My own']].map(([k, l]) =>
                <button type="button" key={k} className={'pm-chipbtn' + (split === k ? ' on' : '')} onClick={() => pickSplit(k)}>{l}</button>)}</div></div>
            <div className="pm-places">
              {f.payouts.map((p, i) => (
                <div className="pm-place" key={i}>
                  <span>{campOrdinal(i)}</span>
                  <span className="pm-money"><i>$</i><input className="ed-in" type="number" inputMode="decimal" min="1" step="0.01" value={p}
                    aria-label={campOrdinal(i) + ' place prize'} onChange={e => setPlace(i, e.target.value)}/></span>
                  {f.payouts.length > 1
                    ? <button type="button" className="pm-x" aria-label={'Remove ' + campOrdinal(i) + ' place'} onClick={() => dropPlace(i)}><Icon name="x" size={14}/></button>
                    : <span/>}
                </div>
              ))}
              {f.payouts.length < maxPlaces &&
                <div><button type="button" className="rd-btn sm" onClick={addPlace}><Icon name="plus" size={13}/>Add a place</button></div>}
            </div>
            <div className="pm-f">
              {prizesOk
                ? <small className="good">{f.payouts.length} winner{f.payouts.length === 1 ? '' : 's'}, adding up to the whole budget.</small>
                : <small className="bad">
                    {cents.some(c => c < minPlace) ? 'Every prize must be at least ' + campMoney(minPlace / 100) + '. ' : ''}
                    {sum !== q.budget ? 'The prizes add up to ' + pmMoney(sum / 100) + ', not the ' + pmMoney(q.budget / 100) + ' budget. ' : ''}</small>}
              {sum !== q.budget && firstFix >= minPlace &&
                <div><button type="button" className="pm-chipbtn" onClick={fillFirst}>Make 1st place {pmMoney(firstFix / 100)}</button></div>}
            </div>
          </section>

          <section className="pm-sec">
            <div className="pm-sec-h"><span className="apx-n">4</span><div><h3>Where and when</h3>
              <p>Where clips get posted, and how long the campaign runs.</p></div></div>
            <div className="pm-f"><span className="pm-lab">Clips are posted to</span>
              <div className="pm-checks">{(data.platforms || []).map(p => (
                <label key={p} className={'pm-check' + (f.platforms.includes(p) ? ' on' : '')}>
                  <input type="checkbox" checked={f.platforms.includes(p)} onChange={() => togglePlat(p)}/>{CAMP_PLAT[p] || p}</label>))}</div>
              {f.platforms.length === 0 && <small className="bad">Pick at least one.</small>}</div>
            <div className="pm-two">
              <div className="pm-f"><span className="pm-lab">Starts</span>
                <div className="ed-seg">
                  <button type="button" className={f.start_mode === 'asap' ? 'on' : ''} onClick={() => set('start_mode', 'asap')}>As soon as possible</button>
                  <button type="button" className={f.start_mode === 'date' ? 'on' : ''} onClick={() => set('start_mode', 'date')}>On a date</button>
                </div>
                {f.start_mode === 'date' && <input className="ed-in" type="datetime-local" value={f.start_at} min={pmLocalInput(Date.now() / 1000)}
                  aria-label="Start date and time" onChange={e => set('start_at', e.target.value)}/>}
                <small>{f.start_mode === 'asap' ? 'It starts the moment you pay, after we approve it.'
                  : 'If you pay after this date, it starts when you pay instead.'}</small></div>
              <div className="pm-f"><label htmlFor="pm-days">Runs for (days)</label>
                <input id="pm-days" className="ed-in" type="number" min={daysMin} max={daysMax} step="1" value={f.duration_days}
                  onChange={e => set('duration_days', e.target.value)}/>
                <div className="pm-chips">{[7, 14, 30].filter(d => d >= daysMin && d <= daysMax).map(d =>
                  <button type="button" key={d} className={'pm-chipbtn' + (Number(f.duration_days) === d ? ' on' : '')} onClick={() => set('duration_days', d)}>{d} days</button>)}</div>
                <small>{daysMin} to {daysMax} days.</small></div>
            </div>
          </section>

          <section className="pm-sec">
            <div className="pm-sec-h"><span className="apx-n">5</span><div><h3>What every post must carry</h3>
              <p>A clip posted for your campaign from Highlightz is refused until it includes these, so entries follow your rules.</p></div></div>
            <div className="pm-two">
              <div className="pm-f"><label htmlFor="pm-tags">Required hashtags</label>
                <input id="pm-tags" className="ed-in" value={f.hashtags} placeholder="#yourchannel #clips" onChange={e => set('hashtags', e.target.value)}/>
                <small>Letters, numbers and _ only, separated by spaces.</small></div>
              <div className="pm-f"><label htmlFor="pm-ments">Required mentions</label>
                <input id="pm-ments" className="ed-in" value={f.mentions} placeholder="@yourname" onChange={e => set('mentions', e.target.value)}/>
                <small>Your accounts on TikTok, YouTube or Instagram.</small></div>
            </div>
            <div className="pm-f"><label htmlFor="pm-cap">Suggested caption{optional}</label>
              <input id="pm-cap" className="ed-in" value={f.caption_template} maxLength={2200} placeholder="{title} | clipped from {streamer}"
                onChange={e => set('caption_template', e.target.value)}/>
              <small>{'{title}'} becomes the clip&rsquo;s title and {'{streamer}'} the channel name.</small></div>
          </section>

          <section className="pm-sec">
            <div className="pm-sec-h"><span className="apx-n">6</span><div><h3>How winners are picked</h3>
              <p>We judge the entries this way when the campaign ends.</p></div></div>
            <div className="pm-two">
              <div className="pm-f"><label htmlFor="pm-judge">Judged by</label>
                <select id="pm-judge" className="ed-in" value={f.judging} onChange={e => set('judging', e.target.value)}>
                  {Object.entries(data.judging || {}).map(([k, l]) =>
                    <option key={k} value={k}>{String(l).split('{n}').join(String(f.judging_n || 3))}</option>)}
                </select></div>
              {(f.judging === 'best_n_views' || f.judging === 'best_n_engagement') &&
                <div className="pm-f"><label htmlFor="pm-n">Best clips counted per clipper</label>
                  <input id="pm-n" className="ed-in" type="number" min="1" max="20" value={f.judging_n} onChange={e => set('judging_n', e.target.value)}/></div>}
            </div>
            <div className="pm-f"><label htmlFor="pm-jnote">{f.judging === 'custom' ? 'How should we pick the winners?' : 'Anything else about judging'}{f.judging === 'custom' ? null : optional}</label>
              <textarea id="pm-jnote" className="ed-in" rows={3} maxLength={1000} value={f.judging_note} onChange={e => set('judging_note', e.target.value)}/>
              {f.judging === 'custom' && !f.judging_note.trim() && <small className="bad">Describe how you want the winners picked.</small>}</div>
          </section>

          <section className="pm-sec">
            <div className="pm-sec-h"><span className="apx-n">7</span><div><h3>How we reach you</h3>
              <p>Only Highlightz sees these. Clippers never do.</p></div></div>
            <div className="pm-two">
              <div className="pm-f"><label htmlFor="pm-email">Email</label>
                <input id="pm-email" className="ed-in" type="email" value={f.contact_email} maxLength={254} placeholder="you@example.com"
                  onChange={e => set('contact_email', e.target.value)}/></div>
              <div className="pm-f"><label htmlFor="pm-discord">Discord{optional}</label>
                <input id="pm-discord" className="ed-in" value={f.contact_discord} maxLength={64} placeholder="yourname"
                  onChange={e => set('contact_discord', e.target.value)}/></div>
            </div>
            <label className="pm-agree"><input type="checkbox" checked={f.agree} onChange={e => set('agree', e.target.checked)}/>
              <span>I am the streamer of these channels or have their permission to promote them, and I agree to
                the <a href="/tos#campaigns" target="_blank" rel="noopener">campaign terms</a>: the whole budget is paid out as prizes, and the fee is not part of it.</span></label>
          </section>
        </div>

        <aside className="pm-bill">
          <span className="cmp-k">What it costs</span>
          <div className="pm-bill-row"><span>Prize pool, paid to clippers</span><b>{pmMoney(q.budget / 100)}</b></div>
          {q.flat > 0 && <div className="pm-bill-row"><span>Campaign fee</span><b>{pmMoney(q.flat / 100)}</b></div>}
          {q.pct > 0 && <div className="pm-bill-row"><span>Platform fee ({pr.fee_pct}%)</span><b>{pmMoney(q.pct / 100)}</b></div>}
          {pr.fee_waived && <div className="pm-bill-row"><span>Fee</span><b>Waived on Studio</b></div>}
          <div className="pm-bill-total"><span>Total</span><b>{pmMoney(q.total / 100)}</b></div>
          <p className="cmp-muted">Nothing is charged now. You pay after we approve the request, by card through Stripe.</p>
          {err && <div className="pm-err" role="alert">{err}</div>}
          <button type="button" className="rd-btn grad" disabled={busy || locked} onClick={submit}>
            {busy ? 'Sending…' : row ? 'Save and send for review' : 'Send for review'}</button>
          <button type="button" className="rd-btn sm" onClick={onDone}>Cancel</button>
        </aside>
      </div>
    </div>
  );
}

function PromoteScreen({ data, startNew, onStarted, onRefresh, flash, canCampaigns, onOpenCampaigns, tabs = null }) {
  const [editing, setEditing] = useState(null);     // null (the list), 'new', or a request id
  const [busy, setBusy] = useState('');             // the request an action is running on
  // ?view=promote&new=1 (back from signing up on /promote) opens the form.
  useEffect(() => { if (startNew && data) { setEditing('new'); if (onStarted) onStarted(); } }, [startNew, !!data]);
  if (!data) return <div className="rd-scroll"><div className="pm">{tabs}<p className="cmp-muted">Loading your campaign requests…</p></div></div>;
  const rows = data.rows || [];
  // The row being edited comes from the live list, so a review that lands
  // while the form is open is reflected in it at once.
  const row = editing && editing !== 'new' ? rows.find(r => r.id === editing) : null;
  const done = () => { setEditing(null); if (onRefresh) onRefresh(); };
  if (editing === 'new' || row) {
    return <div className="rd-scroll"><PromoteForm key={editing} data={data} row={row} flash={flash} onDone={done}/></div>;
  }
  const maxOpen = (data.limits || {}).max_open || 5;
  const openCount = rows.filter(r => r.status === 'submitted' || r.status === 'changes_requested' || r.status === 'approved').length;
  const canStart = openCount < maxOpen;
  const post = async (r, path) => {
    setBusy(r.id);
    try {
      const res = await fetch('/campaign-requests/' + r.id + path, {method: 'POST'});
      const d = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(typeof d.detail === 'string' ? d.detail : 'Something went wrong. Try again.');
      return d;
    } catch (e) { flash(String(e.message || e)); return null; }
    finally { setBusy(''); }
  };
  const pay = async r => {
    const d = await post(r, '/checkout');
    if (d && d.url) { setBusy(r.id); window.location.href = d.url; }
    else if (d && d.published) { flash('Already paid. Your campaign is in the marketplace.'); if (onRefresh) onRefresh(); }
  };
  const withdraw = async r => {
    if (!window.confirm('Withdraw "' + r.title + '"? Nothing has been charged, and you can send a new request any time.')) return;
    if (await post(r, '/withdraw') && onRefresh) onRefresh();
  };
  return (
    <div className="rd-scroll">
      <div className="pm">
        {tabs}
        <div className="cmp-top">
          <div>
            <h2>Promote your stream</h2>
            <p className="cmp-muted">Fund a clipping campaign. Clippers post the best moments of your streams, and your whole budget is paid to the winners.</p>
          </div>
          <button className="rd-btn grad" disabled={!canStart} title={canStart ? undefined : 'You have ' + openCount + ' requests open. Finish or withdraw one first.'}
            onClick={() => setEditing('new')}><Icon name="plus" size={14}/>New campaign request</button>
        </div>
        <div className="pm-fee"><Icon name="card" size={16}/>
          <span>Your budget is paid to clippers in full. Our fee is added on top: <b>{pmFeeText(data.pricing)}</b>. You pay only after we approve a request.</span>
          <a href="/promote" target="_blank" rel="noopener">How it works</a></div>
        {!canStart && <p className="cmp-muted">You have {openCount} requests open, the most at once. Finish or withdraw one to send another.</p>}
        {rows.length === 0
          ? <PromoteEmpty canStart={canStart} onStart={() => setEditing('new')}/>
          : <div className="pm-list">{rows.map(r => <PromoteCard key={r.id} r={r} busy={busy === r.id} payments={!!data.payments}
              onPay={pay} onEdit={() => setEditing(r.id)} onWithdraw={withdraw} canCampaigns={canCampaigns} onOpenCampaigns={onOpenCampaigns}/>)}</div>}
      </div>
    </div>
  );
}

// Whether this account can use the Clip Editor / posting / Autopilot. The
// client copy of the server's _require_upload_access: the plan includes it, and
// it is released or the account is an admin. One definition, used by App (which
// data to load) and Settings (which switches to show).
function canPublishFor(me) {
  return !!(me && me.plan_limits && me.plan_limits.uploads
            && ((me.features || {}).uploads || me.is_admin));
}

/* ── A crashed screen gets a way out ─────────────────────────────────────────
   React takes down everything under a component that throws while rendering.
   With nothing to catch it that was the whole app: a blank page, and nothing
   on our side to say why. There are two of these. One wraps the screen, keyed
   by the section, so a screen that breaks leaves the nav working and moving
   to another section starts fresh; the other wraps the whole app, for
   anything outside a screen. Each sends what broke to hzReport. "Try again"
   draws it again from scratch, which reloads that part's data. */
class ErrorBoundary extends React.Component {
  constructor(props) { super(props); this.state = { err: null }; }
  static getDerivedStateFromError(err) { return { err }; }
  componentDidCatch(err, info) {
    if (window.hzReport) window.hzReport('render', (err && err.message) || String(err),
      ((err && err.stack) || '') + ((info && info.componentStack) || ''), this.props.where);
  }
  render() {
    if (!this.state.err) return this.props.children;
    const onHome = this.props.onHome;
    return (
      <div className="rd-crash" role="alert">
        <h3>Something went wrong on this screen</h3>
        <p>Your clips, uploads and settings are saved on our server, so nothing there is lost. We have been sent the details.</p>
        <div className="rd-crash-row">
          <button className="rd-btn grad sm" onClick={()=>this.setState({ err: null })}>Try again</button>
          {onHome && <button className="rd-btn sm" onClick={()=>{ this.setState({ err: null }); onHome(); }}>Go to Clip Review</button>}
        </div>
      </div>
    );
  }
}

// The section this tab was on, so a reload comes back to it instead of to
// Clip Review. An iPhone reloads a tab on its own when it runs short of
// memory, and landing on Clip Review after one looks like the work is gone
// (luclips asked whether his clips and settings were safe, 2026-10-21). sessionStorage, so it is this tab's and nothing is kept
// between visits. Checked against HEAD, which every route has an entry in
// and the header reads, so a stale or edited value cannot reach a screen.
// Only the section: an editor that was open is NOT reopened, because if the
// editor is what used up the memory, reopening it would reload the tab again.
function savedRoute() {
  try {
    const r = sessionStorage.getItem('hz_route');
    if (r === 'campaigns' || r === 'promote') return 'marketplace';   // before the Marketplace (2026-12-08)
    // The Autopilot tab became a section of the Editor (2026-12-09). Kept as
    // 'autopilot' so RdApp's route effect opens that section and scrolls to it.
    if (r === 'autopilot') return 'autopilot';
    if (r && Object.prototype.hasOwnProperty.call(HEAD, r)) return r;
  } catch (e) {}
  return 'review';
}

function RdApp() {
  const [route, setRoute] = useState(savedRoute);
  useEffect(()=>{ try { sessionStorage.setItem('hz_route', route); } catch (e) {} }, [route]);
  // The Account tab became the lower half of Settings (2026-10-05). Anything
  // that used to open it opens Settings and scrolls to that half.
  const openAccount = useCallback(()=>{
    setRoute('settings');
    setTimeout(()=>{ const el = document.getElementById('settings-account');
                     if(el) el.scrollIntoView({behavior:'smooth', block:'start'}); }, 80);
  },[]);
  // The Autopilot tab became a section of the Editor (2026-12-09). Anything
  // that used to open it opens the Editor with that section open and in view.
  const [apFocus, setApFocus] = useState(0);
  const openAutopilot = useCallback(()=>{ setRoute('uploads'); setApFocus(Date.now()); },[]);
  // A route nobody should hold any more ('autopilot', from an old link) is
  // sent on, so the header and the nav never meet a section that is gone.
  useEffect(()=>{ if (route === 'autopilot') openAutopilot(); }, [route]);
  // Mobile nav drawer. Desktop CSS ignores the class entirely (the rail is
  // always visible there), so this state is inert above the breakpoint.
  const [navOpen, setNavOpen] = useState(false);
  // THE WELCOME MODAL IS RETIRED. It opened on a brand-new account with ~250
  // words and five numbered steps, blocking the product behind a document. The
  // first-run screen below replaces it: one input, one button. The localStorage
  // key is still read once, and only to decide whether somebody has been here
  // before — never to show the overlay again.
  const [wake, setWake] = useState(null);       // {channel, score} during the 1.5s wake
  const seenBefore = (()=>{ try { return !!localStorage.getItem('hz_welcome_seen'); } catch { return true; } })();
  const [streams, setStreams] = useState({});
  // The first /clips + /streams fetch has landed. Before it has, empty lists
  // mean "not loaded yet" rather than "nothing here", which is the difference
  // the first-run screen turns on.
  const [listsLoaded, setListsLoaded] = useState(false);
  const [scores, setScores] = useState({});
  const [profiles, setProfiles] = useState({});
  const [histories, setHistories] = useState({});
  // When a clip fired, per channel (ms timestamps), for the chart's markers.
  const [clipMarks, setClipMarks] = useState({});
  const [clips, setClips] = useState({});
  // The clips as last rendered, for the instant approve/reject below: they need
  // the record as it was, to put it back if the server refuses.
  const clipsRef = useRef(clips);
  clipsRef.current = clips;
  const [activePlatform, setActivePlatform] = useState(()=>{ try{return localStorage.getItem('hz_platform')||'twitch';}catch{return 'twitch';} });
  // The platform switch is a moment, not a repaint (owner, 2026-09-16: "the
  // only thing that changes is the color"). A band in the target platform's
  // colour sweeps across the app with its name on it, the screen swaps
  // underneath while it is covered, and the new screen settles in. State:
  // {to, n} while the sweep runs; `n` keys the overlay so a second switch
  // restarts it. Reduced motion skips the sweep and just swaps.
  const [platFx, setPlatFx] = useState(null);
  const platTimers = useRef([]);
  useEffect(()=>()=>platTimers.current.forEach(clearTimeout),[]);
  // The Settings tab's preferences, readable from socket handlers and event
  // callbacks without a stale closure. Kept in step with `me` below.
  const prefsRef = useRef({});
  // THE TAB TITLE AS A CALL-BACK (owner, 2026-12-16: the first clip, pushed).
  // A clip landing while this tab is in the background puts a count in the
  // title ("(1) New clip"), cleared the moment the tab is looked at, and a
  // soft ping for anyone who asked to be notified. Somebody who added a
  // channel and went to another tab is exactly who would otherwise miss it.
  const unseenRef = useRef(0);
  const baseTitleRef = useRef(typeof document!=='undefined' ? document.title : 'Highlightz');
  const bumpUnseen = useCallback(()=>{
    try{
      if(!document.hidden) return;
      unseenRef.current += 1;
      document.title = '(' + unseenRef.current + ') New clip · ' + baseTitleRef.current;
      if(prefsRef.current.notify_clips) hzPing();
    }catch{}
  },[]);
  useEffect(()=>{
    const onVis = ()=>{ if(!document.hidden && unseenRef.current){ unseenRef.current = 0; document.title = baseTitleRef.current; } };
    document.addEventListener('visibilitychange', onVis);
    return ()=>document.removeEventListener('visibilitychange', onVis);
  },[]);
  const switchPlatform = p => {
    if(p===activePlatform || (platFx && platFx.to===p)) return;
    try{localStorage.setItem('hz_platform',p);}catch{}
    const reduce = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches)
                   || !!prefsRef.current.reduce_motion;
    if(reduce){ setActivePlatform(p); return; }
    platTimers.current.forEach(clearTimeout);
    setPlatFx({to:p, n:Date.now()});
    // The band fully covers the screen from ~45% to ~55% of PLAT_SWEEP_MS;
    // the swap lands in that window so the old screen is never seen changing.
    platTimers.current = [
      setTimeout(()=>setActivePlatform(p), PLAT_SWEEP_MS*0.5),
      setTimeout(()=>setPlatFx(null), PLAT_SWEEP_MS),
    ];
  };
  const [toast, setToast] = useState('');
  const [modalClip, setModalClip] = useState(null);
  const [me, setMe] = useState({username:'', avatar_url:''});
  useEffect(()=>{ prefsRef.current = (me && me.prefs) || {}; },[me]);
  // YOUTUBE LIVE is offered by the admin's switch, per account (/me.features.
  // youtube_live), and can be taken away while this tab is open. Somebody on
  // the YouTube side when that happens (or whose browser remembers it from
  // before) is put back on Twitch, but only once /me has actually answered:
  // before it does, "not offered" just means "not known yet".
  const ytOn = !!(me && me.features && me.features.youtube_live);
  useEffect(()=>{
    if(activePlatform==='youtube' && me && me.features && !me.features.youtube_live){
      try{localStorage.setItem('hz_platform','twitch');}catch{}
      setActivePlatform('twitch');
    }
  },[activePlatform, me]);
  // Publishing targets + their limits, from the server so the editor's
  // fit-check and src/publish/platforms.py can never disagree.
  const [platforms, setPlatforms] = useState([]);
  // The posting queue, and the accounts the server can post to. Both are
  // server state that changes under an open tab (the poster writes results
  // as it uploads; a connect finishes in another tab), so both are pulled in
  // refetchAll and updated by their events.
  const [queue, setQueue] = useState([]);
  const [connections, setConnections] = useState([]);
  // "New: YouTube Shorts" bar, closed by this viewer (a convenience only: the
  // bar itself is derived from /me and the connections).
  // Which platforms' news this viewer has closed: 'youtube,x'. ('1' is what
  // the first day of this bar stored, when YouTube was the only news.)
  const [ytSeen, setYtSeen] = useState(()=>{ try { const v = localStorage.getItem('hz_yt_shorts_seen') || ''; return v === '1' ? 'youtube' : v; } catch { return ''; } });
  const closeYtNew = (ids)=>{ const v = [...new Set([...ytSeen.split(','), ...ids].filter(Boolean))].join(','); setYtSeen(v); try { localStorage.setItem('hz_yt_shorts_seen', v); } catch {} };
  const refetchConnections = useCallback(()=>{
    fetch('/publish/connections').then(r=>r.ok?r.json():null)
      .then(d=>{ if(d) setConnections(d.platforms||[]); }).catch(()=>{});
  },[]);
  // Autopilot settings: {config, font_ok, captions_available}. Null until
  // /autopilot answers (403 below Pro leaves it null and the card hidden).
  const [autopilot, setAutopilot] = useState(null);
  const refetchAutopilot = useCallback(()=>{
    fetch('/autopilot').then(r=>r.ok?r.json():null).then(d=>{ if(d) setAutopilot(d); }).catch(()=>{});
  },[]);
  // POSTING DATA, ONLY FOR ACCOUNTS THAT CAN POST. The four endpoints below all
  // refuse (503 while posting is held back, 403 below Pro) for everyone else, so
  // fetching them on every load and reconnect was four failing requests per
  // tab (2026-09-30 audit). Same rule as the server's _require_upload_access.
  // Called from refetchAll once /me says who this is — so it still re-syncs on
  // every reconnect — and by the effect below when access arrives mid-session.
  const refetchPublishing = useCallback(()=>{
    publishLoaded.current = true;
    fetch('/publish/platforms').then(r=>r.ok?r.json():null).then(d=>{ if(d) setPlatforms(d.platforms||[]); }).catch(()=>{});
    fetch('/publish/schedule').then(r=>r.ok?r.json():null).then(d=>{ if(d) setQueue(d.items||[]); }).catch(()=>{});
    refetchConnections();
    refetchAutopilot();
  },[refetchConnections, refetchAutopilot]);
  const publishLoaded = useRef(false);
  // The Campaigns marketplace. null until first loaded (so the screen can say
  // Loading rather than "none yet"); only fetched for accounts that can see it.
  const [campaigns, setCampaigns] = useState(null);
  const refetchCampaigns = useCallback(()=>{
    fetch('/campaigns').then(r=>r.ok?r.json():null).then(d=>{ if(d) setCampaigns(d.rows||[]); }).catch(()=>{});
  },[]);
  // Reach's live campaigns, shown under ours (src/campaigns/reach.py). Read
  // with the marketplace, in refetchAll, and again on reach_campaigns_changed.
  const [reachCamps, setReachCamps] = useState(null);
  const refetchReach = useCallback(()=>{
    fetch('/campaigns/reach').then(r=>r.ok?r.json():null).then(d=>{ if(d) setReachCamps(d); }).catch(()=>{});
  },[]);
  // Every channel this account watches, on either platform, for the
  // campaign cards' "Watching" (it follows streams, which is live).
  const watchingSet = new Set(Object.values(streams).map(s=>
    (s.platform||'twitch') + ':' + String(s.channel||'').toLowerCase()));
  // "Find" on a campaign card: Live Streams, with the name in the add box.
  const [addPrefill, setAddPrefill] = useState(null);
  const canCampaigns = canCampaignsFor(me);
  // The socket handler is created once; it reads access through this ref.
  const canCampaignsRef = useRef(false);
  canCampaignsRef.current = canCampaigns;
  useEffect(()=>{ if(canCampaigns && campaigns === null) refetchCampaigns(); },[canCampaigns]);
  useEffect(()=>{ if(canCampaigns && reachCamps === null) refetchReach(); },[canCampaigns]);
  // "See the campaign" on an announcement (popup or bell): the Campaigns tab,
  // opened on that campaign's page. Null for an account that cannot see the
  // marketplace, so those buttons are not offered to it.
  const [campOpen, setCampOpen] = useState('');
  // THE MARKETPLACE (owner, 2026-12-08: "combine the campaign and promote
  // pages and call it marketplace instead"): one tab, two halves. `marketTab`
  // is the half chosen; goMarket is the one way in, used by every link that
  // used to open either screen (?view=campaigns, ?view=promote, the /promote
  // sign-up, "See the campaign"). Only the section survives a reload (the
  // editor rule, test_iphone_black_screen), so a reload opens on Campaigns;
  // a tab last left on the old Promote screen opens on Promote.
  const [marketTab, setMarketTab] = useState(()=>{ try { return sessionStorage.getItem('hz_route') === 'promote' ? 'promote' : ''; } catch (e) { return ''; } });
  const goMarket = tab=>{ setMarketTab(tab); setRoute('marketplace'); };
  const openCampaign = canCampaigns ? (id=>{ setCampOpen(id); goMarket('campaigns'); }) : null;
  // Promote: this account's own campaign requests (streamers fund campaigns).
  // null until loaded; only fetched for accounts that can see the screen. In
  // refetchAll, re-read on campaign_request_updated, and on campaigns_changed
  // (a published request shows its campaign's dates).
  const [promo, setPromo] = useState(null);
  const refetchPromo = useCallback(()=>{
    fetch('/campaign-requests').then(r=>r.ok?r.json():null).then(d=>{ if(d) setPromo(d); }).catch(()=>{});
  },[]);
  const canPromote = canPromoteFor(me);
  const canPromoteRef = useRef(false);
  canPromoteRef.current = canPromote;
  useEffect(()=>{ if(canPromote && promo === null) refetchPromo(); },[canPromote]);
  // ?view=promote&new=1 (back from signing up on /promote): open the form.
  const [promoNew, setPromoNew] = useState(false);
  // "Post a clip for this campaign": the campaign whose rules the next Post
  // uses, shown as a banner over the Clip Library until they press Done.
  const [postFor, setPostFor] = useState('');
  // Access that arrives after the first load (an upgrade, an admin grant) —
  // the /me that carries it may come from an event rather than refetchAll.
  const canPublish = canPublishFor(me);
  useEffect(()=>{ if(canPublish && !publishLoaded.current) refetchPublishing(); },[canPublish]);
  // {clips} while the review prompt is open, null otherwise.
  const [reviewAsk, setReviewAsk] = useState(null);
  // "Can we show your review?": closed for this visit without an answer.
  const [publishAskClosed, setPublishAskClosed] = useState(false);
  // Clips DELETED by the pending cap. Not 'missed' — the new clip is kept
  // and the oldest unreviewed one is dropped, which is what the notice says.
  const [lostClips, setLostClips] = useState(null);
  // Channels Twitch is refusing to clip FOR THIS USER. Server-scoped and
  // server-filtered: it only ever contains this account's channels, and rows
  // the user dismissed are already gone by the time they arrive here.
  const [refusals, setRefusals] = useState([]);
  // Announcements from the operator, in front of everything until dismissed.
  // Server-filtered: only the ones this account has not closed arrive here.
  const [announcements, setAnnouncements] = useState([]);
  // The notifications bell: every announcement still showing and this
  // account's discount, dismissed or not, with the unread count. In
  // refetchAll, and re-read on every event that can change it (announcement,
  // announcement_retired, announcement_seen, offer_changed, inbox_changed).
  const [inbox, setInbox] = useState({items:[], unread:0});
  const refetchInbox = useCallback(()=>{
    fetch('/inbox').then(r=>r.ok?r.json():null)
      .then(d=>{ if(d) setInbox({items:d.items||[], unread:d.unread||0}); }).catch(()=>{});
  }, []);
  // Ask the onboarding questions once, and only after Twitch is attached —
  // the flow is "connect Twitch, then tell us what you are here for", and
  // before that there is nothing to configure. Derived from /me rather than
  // held in its own state, so it is already correct after a reconnect:
  // refetchAll re-reads /me, and prefs_changed carries the full prefs.
  // GET /onboarding is the admin preview: same page, same component, modal
  // forced open whatever the account has already answered. Admin-only at the
  // route, so a non-admin never gets this HTML in the first place.
  const onbPreview = typeof location !== 'undefined' && location.pathname === '/onboarding';
  const needsOnboarding = onbPreview || !!(me && me.user_id && me.platforms && me.platforms.twitch
                                           && me.prefs && !me.prefs.onboarded_at);
  // "Where did you find us?" comes FIRST for an account created since it
  // shipped (the server marks it at sign-up): before Add a channel, the
  // onboarding questions, an announcement or an offer. Derived from /me like
  // needsOnboarding, so a reconnect re-derives it and found_via_saved closes
  // it in every tab. The admin preview walks it first and saves nothing.
  const [fuPreviewDone, setFuPreviewDone] = useState(false);
  const needsFoundUs = onbPreview ? !fuPreviewDone : !!(me && me.user_id && me.found_via_due);
  // They cancelled and have not said why (/me.cancel_survey_due, set by the
  // server when Stripe reports the cancellation). Derived, so a reconnect
  // re-derives it; billing_changed raises it live and cancel_survey_saved
  // closes it in every tab. After "where did you find us", before the rest.
  const needsCancelSurvey = !onbPreview && !!(me && me.user_id && me.cancel_survey_due) && !needsFoundUs;
  const cancelSurveyDone = (thanks) => {
    setMe(m=>(m ? {...m, cancel_survey_due: null} : m));
    if (thanks) flash('Thank you. That helps.');
  };
  const foundUsDone = () => {
    if (onbPreview) setFuPreviewDone(true);
    else setMe(m=>(m ? {...m, found_via_due: false} : m));
  };
  // Full showcase entries (ordered) — the Landing Page screen renders these,
  // and the clip modal only needs the id set, so derive that from them.
  const [featured, setFeatured] = useState([]);
  const featuredIds = featured.map(f=>f.id);
  const toastTimer = useRef(null);

  const flash = useCallback(msg => {
    setToast(msg);
    clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(()=>setToast(''), 3000);
  }, []);

  // UNDO. Rather than every destructive button remembering to offer it, this
  // hangs off clip_removed — the one event all four of them (reject, delete,
  // cull, clear queue) already broadcast. One hook point, and any future
  // destructive action gets undo for free. Debounced because clearing a queue
  // emits one event per clip and the buffer only has one entry to report.
  // Unread FEEDBACK REPLIES for this user (for an admin the same endpoint
  // reports unanswered feedback instead — see the server).
  const [fbUnread, setFbUnread] = useState(0);
  const loadFbUnread = useCallback(()=>{
    fetch('/feedback/unread-count').then(r=>r.ok?r.json():null)
      .then(d=>{ if(d) setFbUnread(d.count||0); }).catch(()=>{});
  }, []);
  const [undoable, setUndoable] = useState(null);
  const undoTimer = useRef(null);
  const checkUndo = useCallback(() => {
    clearTimeout(undoTimer.current);
    undoTimer.current = setTimeout(() => {
      fetch('/clips/undo').then(r=>r.ok?r.json():null)
        .then(d => setUndoable(d && d.id ? d : null)).catch(()=>{});
    }, 400);
  }, []);
  const doUndo = useCallback(() => {
    const id = undoable && undoable.id;
    setUndoable(null);
    fetch('/clips/undo' + (id ? '?entry_id=' + encodeURIComponent(id) : ''), {method:'POST'})
      .then(r => r.ok ? r.json() : null)
      .then(d => { if (d) flash('Restored ' + d.restored + ' clip' + (d.restored===1?'':'s')); })
      .catch(()=>{});
  }, [undoable, flash]);

  // The walkthrough, shown on its own tab. Static content, but it is pulled in
  // refetchAll for the same reason the platform list is: a deploy that rewrites
  // a step has to reach an already-open tab, and a reconnect is the only moment
  // we get to notice one happened.
  const [tutorial, setTutorial] = useState(null);

  // Single source of truth for loading all live state. Called once on mount and
  // again on every WebSocket (re)connect so the UI fully self-heals after any
  // disconnect (laptop sleep, network blip, server restart on deploy) without a
  // manual page refresh — anything that changed during the gap is pulled fresh.
  const refetchAll = useCallback(()=>{
    loadFbUnread();
    Promise.all([fetch('/clips').then(r=>r.json()), fetch('/streams').then(r=>r.json())])
      .then(([ca,sa])=>{
        setClips(Object.fromEntries(ca.map(c=>[c.id,c])));
        setStreams(Object.fromEntries(sa.map(s=>[s.channel,s])));
        setListsLoaded(true);
      }).catch(()=>{});
    fetch('/profiles').then(r=>r.json()).then(arr=>{
      setProfiles(Object.fromEntries(arr.map(p=>[p.channel,p])));
    }).catch(()=>{});
    fetch('/me').then(r=>{
      // Signed out underneath us (account deleted while this tab slept, or
      // the session ended): go to sign-in instead of rendering an error body
      // as the account.
      if(r.status===401){ window.location.href='/login'; return null; }
      return r.json();
    }).then(data=>{
      if(!data) return;
      setMe(data);
      if(canPublishFor(data)) refetchPublishing();
      if(canCampaignsFor(data)) { refetchCampaigns(); refetchReach(); }
      if(canPromoteFor(data)) refetchPromo();
      // An account that signed up with Kick starts on Kick, unless it has
      // already chosen a platform in this browser.
      try{
        if(data && data.platforms && data.platforms.kick && !data.platforms.twitch && !localStorage.getItem('hz_platform'))
          switchPlatform('kick');
      }catch{}
      // The broadcast covers the live case; this covers a tab opened after
      // the milestone was crossed, and any reconnect.
      if(data && data.review_prompt) setReviewAsk(p=>p||{clips:0});
      // The event is the live nudge; this is the state, so the notice
      // survives a reload and a reconnect.
      // REPLACE, never `p=>p||...`. Keeping the first value meant a later
      // /me could not lower the count or clear the banner, so once it appeared
      // it stayed for the life of the tab — half of why it felt permanent.
      // The server counts only misses since the last dismissal, so this both
      // updates and clears correctly.
      if(data && data.clips_lost_24h > 0)
        setLostClips({missed_24h:data.clips_lost_24h, plan:data.plan,
                      limit:(data.plan_limits||{}).max_pending,
                      next_plan:(data.next_plan||{}).plan,
                      next_limit:(data.next_plan||{}).max_pending,
                      next_price:(data.next_plan||{}).price,
                      next_price_text:(data.next_plan||{}).price_text});
      else setLostClips(null);
    }).catch(()=>{});
    // Static config, but it still belongs here: refetchAll runs on every
    // reconnect, so a deploy that changes a platform limit reaches open
    // tabs without anyone being told to refresh.
    // In refetchAll, not just on mount: a channel can start or stop being
    // refused while the tab sits open, and a reconnect (sleep, deploy) is the
    // one moment we get to notice we missed the event that said so.
    fetch('/clip-refusals').then(r=>r.json()).then(d=>setRefusals(d.rows||[])).catch(()=>{});
    // Announcements: the socket event reaches tabs open at the moment of
    // sending; this reaches everyone else on their next open or reconnect.
    fetch('/announcements').then(r=>r.json()).then(d=>setAnnouncements(d.rows||[])).catch(()=>{});
    // The bell, for the same reason: anything sent, retired or read while
    // this tab was asleep or the server was restarting.
    refetchInbox();
    // (Posting data: from the /me reply above, and only if this account can post.)
    // Which clips are featured on the landing page (admin curation state).
    fetch('/landing/showcase').then(r=>r.json()).then(d=>setFeatured(d.clips||[])).catch(()=>{});
    fetch('/tutorial/content').then(r=>r.ok?r.json():null)
      .then(d=>{ if(d) setTutorial(d); }).catch(()=>{});
    // Tell screen-local data sources (VOD jobs, Settings stats) to re-pull too,
    // so they self-heal on reconnect/deploy instead of going stale.
    window.dispatchEvent(new CustomEvent('hz_refetch'));
  },[]);
  // THE TWO WEEKS OF FREE END BY THE CLOCK (2026-12-26), not by an event: the
  // server's answer to "what plan is this" changes at /me.free.ends_at with
  // nothing to broadcast for an account that is watching no channel. So the
  // tab re-reads everything a few seconds after that moment itself.
  const freeEndsAt = (me.free && me.free.ends_at) || 0;
  useEffect(()=>{
    if(!freeEndsAt) return;
    const ms = freeEndsAt * 1000 - Date.now() + 5000;
    if(ms > 2147000000) return;                    // further off than a timer can hold
    const t = setTimeout(refetchAll, Math.max(1000, ms));
    return ()=>clearTimeout(t);
  }, [freeEndsAt, refetchAll]);
  const wsBootstrapped = useRef(false);

  useEffect(()=>{
    refetchAll();
    // Surface Kick OAuth results from redirect params
    const _params = new URLSearchParams(location.search);
    if (_params.get('linked')) {
      // Back from /auth/<platform>?intent=link. /me is refetched by the
      // identity_linked broadcast; this lands them on the account half of Settings.
      const which = _params.get('linked')==='kick' ? 'Kick' : 'Twitch';
      flash(which + ' connected to your account.');
      openAccount();
      history.replaceState(null,'',location.pathname);
    } else if (_params.get('link_error')) {
      const why = {twitch_taken:'That Twitch account already has its own Highlightz account.',
                   kick_taken:'That Kick account already has its own Highlightz account.',
                   kick:'Kick did not complete the sign-in. Try again.'}[_params.get('link_error')]
                  || 'Could not connect that account.';
      flash(why);
      openAccount();
      history.replaceState(null,'',location.pathname);
    } else if (_params.get('connected')) {
      // Back from a YouTube/TikTok/Instagram consent screen. The connection
      // itself arrives over the socket; this just lands them on the tab.
      const which = {youtube:'YouTube', tiktok:'TikTok', instagram:'Instagram'}[_params.get('connected')] || 'Account';
      flash(which + ' connected — Highlightz can post there for you now.');
      setRoute('schedule');
      history.replaceState(null,'',location.pathname);
    } else if (_params.get('connect_error')) {
      flash('Could not connect ' + decodeURIComponent(_params.get('connect_error')));
      setRoute('schedule');
      history.replaceState(null,'',location.pathname);
    } else if (_params.get('view') === 'promote') {
      // Back from signing up on /promote (new=1 opens the request form), or
      // back from Stripe's checkout. The request's new state arrives over
      // the socket and from refetchAll; this lands them on the screen.
      goMarket('promote');
      if (_params.get('new')) setPromoNew(true);
      if (_params.get('campaign_paid')) flash('Payment received. Your campaign is in the marketplace.');
      else if (_params.get('campaign_pay') === 'pending') flash('Stripe has your payment. It shows here the moment it is confirmed.');
      else if (_params.get('campaign_pay') === 'cancelled') flash('Payment cancelled. Nothing was charged.');
      history.replaceState(null,'',location.pathname);
    } else if (_params.get('hours')) {
      // Back from buying watching hours. The hours arrive over the socket
      // (and /me, which refetchAll has just pulled); this says what happened.
      const h = _params.get('hours');
      flash(h === 'bought' ? 'Hours added. Thank you.'
        : h === 'cancelled' ? 'Payment cancelled. Nothing was charged.'
        : 'Stripe has your payment. Your hours show here the moment it is confirmed.');
      setRoute('streams');
      history.replaceState(null,'',location.pathname);
    } else if (_params.get('view') === 'campaigns') {
      // The landing page's "Browse the campaigns", through sign-in. The route
      // falls back to the review queue if the marketplace is closed to them.
      goMarket('campaigns');
      history.replaceState(null,'',location.pathname);
    } else if (['streams','review','library','vod','uploads','schedule'].includes(_params.get('view'))) {
      // A Clipping School lesson's "Do it in Highlightz" (/login?next=<screen>):
      // straight to the screen the lesson is about.
      setRoute(_params.get('view'));
      history.replaceState(null,'',location.pathname);
    }
  },[]);

  // Escape closes the nav drawer, and a resize up to desktop drops the open
  // state so returning to mobile doesn't reopen it unasked.
  useEffect(()=>{
    const onKey = e => { if(e.key==='Escape') setNavOpen(false); };
    const onResize = () => { if(window.innerWidth > 700) setNavOpen(false); };
    window.addEventListener('keydown', onKey);
    window.addEventListener('resize', onResize);
    return ()=>{ window.removeEventListener('keydown', onKey); window.removeEventListener('resize', onResize); };
  },[]);

  useEffect(()=>{
    const proto = location.protocol==='https:'?'wss':'ws';
    let ws;
    const connect = ()=>{
      ws = new WebSocket(`${proto}://${location.host}/ws`);
      // The very first open is covered by the mount fetch; every open after that
      // is a reconnect, so pull all state fresh to heal whatever was missed while
      // the socket was down. No manual refresh ever needed.
      ws.onopen = ()=>{ if(wsBootstrapped.current) refetchAll(); wsBootstrapped.current = true; };
      ws.onmessage = e=>{
        const msg = JSON.parse(e.data);
        // Re-broadcast on the in-page channel so other screens (e.g. Settings
        // usage stats) can react live to clip changes without their own socket.
        if(['clip_ready','clip_updated','clip_removed'].includes(msg.event))
          window.dispatchEvent(new CustomEvent('hz_ws',{detail:e.data}));
        if(msg.event==='clip_removed') checkUndo();
        // An answer to your feedback. Light the nav badge immediately and let
        // the Feedback screen pull the thread — it may not even be open.
        if(msg.event==='feedback_reply'){
          loadFbUnread();
          window.dispatchEvent(new CustomEvent('hz_fb_reply'));
          flash('You have a reply to your feedback');
        }
        // Us reaching out FIRST, on a thread they never opened. Same plumbing,
        // different words: telling somebody they have "a reply to your
        // feedback" when they never sent any reads as a bug in our product,
        // not as a message from us.
        if(msg.event==='feedback_message'){
          loadFbUnread();
          window.dispatchEvent(new CustomEvent('hz_fb_reply'));
          flash('New message from Highlightz');
        }
        // The other direction — a user answered on their thread. Only admins
        // receive this (it is fanned out by id, never broadcast to everyone).
        if(msg.event==='feedback_new'){
          loadFbUnread();
          window.dispatchEvent(new CustomEvent('hz_fb_reply'));
          flash((msg.username||'Someone') + ' replied to their feedback');
        }
        // A crowd suggestion arrives on the same event as a caught clip —
        // deliberately, so the realtime path needed no new wiring — but
        // "New clip from aceu" would credit the detector for a moment it
        // missed. The toast is the only notice a user watching another screen
        // gets, so it says which of the two just happened.
        if(msg.event==='clip_ready'){setClips(p=>({...p,[msg.clip.id]:msg.clip}));
          // Somebody waiting on another tab sees "(1) New clip" in the tab
          // strip, and hears a soft ping if they asked to be notified.
          bumpUnseen();
          if(msg.clip && msg.clip.channel) setClipMarks(p=>({...p,[msg.clip.channel]:[...(p[msg.clip.channel]||[]).slice(-19), Date.now()]}));
          // Settings → "Notify me when a clip fires": a desktop notification
          // only when this tab is in the background (a visible tab already
          // shows the card), and only with permission already granted.
          try{
            if(prefsRef.current.notify_clips && document.hidden && typeof Notification!=='undefined' && Notification.permission==='granted'){
              const c = msg.clip||{};
              const n = new Notification('Clip caught on '+(c.channel||'your channel'), {
                body: c.clip_title || c.stream_title || 'Waiting in your review queue', tag: 'hz-clip-'+c.id, silent: true });
              n.onclick = ()=>{ window.focus(); setRoute('review'); n.close(); };
            }
          }catch{}
          flash(msg.clip.suggested
            ? 'Highlight from '+msg.clip.channel
            : 'New clip from '+msg.clip.channel);}
        else if(msg.event==='clip_updated'){
          setClips(p=>({...p,[msg.clip.id]:msg.clip}));
          setModalClip(prev=>prev&&prev.id===msg.clip.id?msg.clip:prev);
        }
        else if(msg.event==='clip_removed'){setClips(p=>{const n={...p};delete n[msg.clip_id];return n;});}
        // The capture finished and the clip is now downloadable. It arrives
        // SECONDS AFTER clip_ready — the tail of the moment has to be
        // broadcast and buffered before it can be cut — so the card has
        // already been on screen without a Download button, and this is what
        // makes it appear without a refresh. Patching the one field rather
        // than refetching: the clip is otherwise unchanged, and a full pull
        // would fight an open review queue for no reason.
        else if(msg.event==='clip_file_ready'){
          // Both fields, not just has_file: the card reads file_state now, and
          // leaving it at 'pending' would keep saying "Preparing" over a file
          // that is sitting on disk ready to serve.
          const rdy = o => ({...o, has_file:true, file_state:'ready'});
          setClips(p=>p[msg.clip_id]?{...p,[msg.clip_id]:rdy(p[msg.clip_id])}:p);
          setModalClip(prev=>prev&&prev.id===msg.clip_id?rdy(prev):prev);
          // The same event also closes a fetch THIS tab asked for. If the
          // person pressed Download, the file is on disk now — start it, so
          // the button they already pressed does not need pressing again.
          if(wantDownload.current.delete(msg.clip_id))
            window.location.assign('/clips/'+msg.clip_id+'/file?download=1');
        }
        // A fetch from Twitch did not produce a file. Say so and put the
        // Download button back, or the card sits on "Fetching" forever.
        else if(msg.event==='clip_fetch_failed'){
          wantDownload.current.delete(msg.clip_id);
          setFileState(msg.clip_id, 'missed');
          flash(msg.message||'Could not fetch that clip from Twitch');
        }
        else if(msg.event==='stream_added'||msg.event==='stream_updated'){setStreams(p=>({...p,[msg.stream.channel]:msg.stream}));}
        else if(msg.event==='stream_removed'){setStreams(p=>{const n={...p};delete n[msg.channel];return n;});}
        else if(msg.event==='stream_status'){setStreams(p=>p[msg.channel]?{...p,[msg.channel]:{...p[msg.channel],status:msg.status}}:p);}
        else if(msg.event==='score_update'){
          // 'at' powers the per-card engine heartbeat: updates arrive ~1/s from
          // a running worker, so a growing gap means stalled, not quiet.
          setScores(p=>({...p,[msg.channel]:{score:msg.score,breakdown:msg.breakdown||{},at:Date.now()}}));
          setHistories(p=>{const h=[...(p[msg.channel]||[]),msg.score].slice(-40);return{...p,[msg.channel]:h};});
        }
        else if(msg.event==='profile_updated'){setProfiles(p=>({...p,[msg.profile.channel]:msg.profile}));}
        else if(msg.event==='showcase_updated'){
          // Landing-page curation changed (another admin tab, or this one) —
          // keep every open Landing Page screen and clip modal in sync.
          fetch('/landing/showcase').then(r=>r.json()).then(d=>setFeatured(d.clips||[])).catch(()=>{});
        }
        else if(msg.event==='youtube_live_changed'){
          // The admin changed who is offered YouTube Live (src/youtube_live.py).
          // /me says whether this account has it; the YouTube side of the
          // switch appears or goes with it, no reload and no toast.
          refetchAll();
        }
        else if(msg.event==='roles_updated'){
          // Admin granted/revoked a role (e.g. trainer) — re-pull /me so the
          // nav reflects it live, without a refresh.
          refetchAll();
          flash('Your account roles were updated.');
        }
        // A Free account away with a full review queue was paused, or is
        // back from that pause. The server writes the sentence (api.
        // _queue_pause_words) so the toast and the bell note cannot disagree;
        // the channels themselves arrive as stream_updated.
        else if(msg.event==='queue_pause'){if(msg.message)flash(msg.message);}
        // Free's watching hours: what is left, after a minute live, a
        // purchase or a pause. The meter reads /me.watch_hours.
        else if(msg.event==='watch_hours'){setMe(m=>m?({...m, watch_hours: msg.hours||null}):m); if(msg.message)flash(msg.message);}
        else if(msg.event==='streams_paused_idle'){flash('Paused after 2 hours without you using Highlightz. Press Resume watching to start again. Paid plans keep watching while you are away.');}
        // The row itself is already gone via stream_removed. This says WHY, and
        // that it is not permanent — a stream vanishing with no explanation is
        // indistinguishable from a bug to the person it happens to.
        else if(msg.event==='streams_stopped_by_admin'){
          flash(msg.channel
            ? 'Monitoring of ' + msg.channel + ' was stopped by an admin to free up server capacity. You can start it again from the Live Streams tab.'
            : (msg.count||0) + ' of your streams were stopped by an admin to free up server capacity. You can start them again from the Live Streams tab.');
        }
        else if(msg.event==='subscription_expired'){
          // Backend stopped this user's streams because their trial/subscription
          // lapsed. Pull fresh state so the account screen and stream list reflect
          // it live instead of waiting for a refresh.
          refetchAll();
          flash(msg.message||'Your subscription has expired — streams have been stopped.');
        }
        else if(msg.event==='subscription_active'){
          // Trial→paid, past_due recovery, or admin grant — refresh so the trial
          // banner / paywall clears and the account screen reflects access live.
          refetchAll();
          flash(msg.message||"Subscription active — you're all set.");
        }
        else if(msg.event==='clip_failed'){
          // A triggered/forced clip failed to capture — tell the user instead of
          // leaving them staring at a moment that never becomes a clip.
          flash(msg.message||'A clip could not be captured.');
        }
        else if(msg.event==='stream_error'){
          // A stream session hit a REAL error and is reconnecting. A channel
          // that is merely offline no longer comes through here at all — it
          // arrives as stream_status "offline", which is what it always was.
          // msg.error, not msg.message: the backend has only ever sent `error`,
          // so this always fell through to the generic string and the specific
          // reason was never shown to anyone.
          flash(msg.error||'A stream hit an error — reconnecting.');
        }
        // Forward VOD events to VodScreen via custom event
        // The account was deleted (by an admin, or by them in another tab).
        // Its session is dead server-side; leave rather than show a screen
        // whose every request now fails.
        else if(msg.event==='account_deleted'){
          window.location.href='/login?error=account_removed';
        }
        else if(['vod_progress','vod_moment','vod_done','vod_error','vod_cancelled'].includes(msg.event)){
          window.dispatchEvent(new CustomEvent('hz_ws',{detail:e.data}));
        }
        // Forward Clip Editor events so a second open tab (or your phone)
        // reflects an upload/delete live instead of after a refresh.
        else if(['upload_added','upload_removed'].includes(msg.event)){
          window.dispatchEvent(new CustomEvent('hz_ws',{detail:e.data}));
        }
        // Auto Edit runs on the SERVER; the editor that asked (or any other
        // tab with it open) follows the job here.
        else if(msg.event==='upload_auto_edit'){
          window.dispatchEvent(new CustomEvent('hz_ws',{detail:e.data}));
        }
        // Captioning runs on the SERVER, so its progress has to arrive over the
        // socket — the tab that started it may not even be the one watching.
        else if(['captions_progress','captions_ready','captions_failed'].includes(msg.event)){
          window.dispatchEvent(new CustomEvent('hz_ws',{detail:e.data}));
        }
        // Forward team scoring ticks to the Training screen's live counter
        else if(msg.event==='miss_notice_dismissed'){ setLostClips(null); }
        // A channel started or stopped being refused. Re-pull rather than
        // patching from the event: the server is the only thing that knows
        // which rows this user may see and which they have dismissed, and
        // duplicating that filter in the browser is how the two drift apart.
        // Fires on a refusal, on a dismissal in another tab, and on recovery —
        // so the banner appears and disappears without a refresh.
        else if(msg.event==='refusals_changed'){
          fetch('/clip-refusals').then(r=>r.json())
            .then(d=>setRefusals(d.rows||[])).catch(()=>{});
        }
        // An announcement from the operator: in front of everything, now.
        // Appended (deduplicated by id) rather than refetched — the payload
        // IS the announcement, and a fetch would only re-read it.
        else if(msg.event==='announcement' && msg.announcement){
          setAnnouncements(p=>p.some(a=>a.id===msg.announcement.id)?p:[...p, msg.announcement]);
          refetchInbox();
        }
        // Retired by the operator, or dismissed in one of this user's other
        // tabs. Either way it comes down here too — and the bell re-reads:
        // retired leaves it, dismissed stays in it, marked read.
        else if(msg.event==='announcement_retired' || msg.event==='announcement_seen'){
          setAnnouncements(p=>p.filter(a=>a.id!==msg.id));
          refetchInbox();
        }
        // The bell was opened in another of this user's tabs: badge clears.
        else if(msg.event==='inbox_changed'){
          refetchInbox();
        }
        // Clearing recents in one tab must clear them in every open tab. The
        // suggestion list lives inside AddStreamPanel and is fetched on open
        // rather than on mount, so there is no top-level state to update and
        // refetchAll() would not reach it — an in-page event is how the panel
        // hears about it wherever it happens to be mounted.
        else if(msg.event==='suggestions_cleared'){
          window.dispatchEvent(new CustomEvent('hz_suggestions_cleared'));
        }
        else if(msg.event==='clip_missed'){
          // Two different causes, two different messages. A backlog is not a
          // full queue: the upgrade banner would be telling them to buy a
          // bigger queue to fix something a bigger queue does not touch.
          if(msg.reason==='backlog'){
            flash('Too many moments at once — one on ' + (msg.channel||'your stream') + ' could not be captured in time');
          } else {
            setLostClips(msg);
            flash('Queue full — a highlight on ' + (msg.channel||'your stream') + ' was not clipped');
          }
        }
        else if(msg.event==='review_prompt'){ setReviewAsk({clips: msg.clips||0}); }
        else if(msg.event==='review_publish_ask'){
          // The owner asked whether a review may be shown, or it was answered
          // in another tab: /me says which, so the card appears or goes.
          setPublishAskClosed(false);
          fetch('/me').then(r=>r.json()).then(setMe).catch(()=>{});
        }
        else if(msg.event==='reviews_updated'){ /* landing page only; nothing to do here */ }
        else if(msg.event==='schedule_added'||msg.event==='schedule_updated'){
          setQueue(q=>{
            const rest = q.filter(i=>i.id!==msg.item.id);
            return [...rest, msg.item].sort((x,y)=>x.due_at-y.due_at);
          });
        }
        else if(msg.event==='schedule_removed'){
          setQueue(q=>q.filter(i=>i.id!==msg.item_id));
        }
        else if(msg.event==='autopilot_changed'){
          setAutopilot(a=>({...(a||{}), config: msg.config}));
        }
        else if(msg.event==='prefs_changed'){
          // Settings saved in any tab: the full prefs ride on the event.
          setMe(m=>({...(m||{}), prefs: msg.prefs||{}}));
        }
        else if(msg.event==='cancel_survey_saved'){
          // "What made you cancel?" answered in another tab of this account:
          // the question here closes too, with no refresh.
          setMe(m=>(m ? {...m, cancel_survey_due: null} : m));
        }
        else if(msg.event==='found_via_saved'){
          // "Where did you find us?" answered in another tab of this account:
          // the quiz here closes too, with no refresh.
          setMe(m=>(m ? {...m, found_via_due: false} : m));
        }
        else if(msg.event==='identity_linked'){
          // A Twitch or Kick identity was attached to this account in another
          // tab (the OAuth round trip lands wherever it started). /me carries
          // the platforms map, so the Account rows and the add-stream gate
          // follow without a reload.
          fetch('/me').then(r=>r.json()).then(setMe).catch(()=>{});
        }
        else if(msg.event==='free_vod_changed'){
          // The one free VOD scan was used here or in another tab, or given
          // back because it failed or was cancelled before finding anything.
          fetch('/me').then(r=>r.json()).then(setMe).catch(()=>{});
        }
        else if(msg.event==='billing_changed'){
          // The subscription's state changed and the plan did not: a card
          // started failing, or a failing one went through. Nothing is taken
          // away and nothing is announced; /me carries the status the Account
          // screen shows, so it follows without a reload.
          fetch('/me').then(r=>r.json()).then(setMe).catch(()=>{});
        }
        else if(msg.event==='campaigns_changed'){
          // An admin created, edited or deleted a campaign. Sent to every
          // socket with no payload; only accounts that can see the
          // marketplace re-read it.
          if(canCampaignsRef.current) refetchCampaigns();
          if(canPromoteRef.current) refetchPromo();
        }
        else if(msg.event==='reach_campaigns_changed'){
          // Reach's list was read again and something on it changed. Sent to
          // every socket with no payload; only accounts that can see the
          // marketplace re-read it.
          if(canCampaignsRef.current) refetchReach();
        }
        else if(msg.event==='campaign_join_count'){
          // Someone joined a campaign: the new number of clippers in it, for
          // its card and page. Sent to everyone, at most every 2 seconds per
          // campaign, so the list is patched in place, not re-read.
          if(canCampaignsRef.current && msg.campaign_id)
            setCampaigns(cs=>cs ? cs.map(c=>c.id===msg.campaign_id ? {...c, joined_count: msg.joined_count} : c) : cs);
        }
        else if(msg.event==='campaign_request_updated'){
          // One of this account's campaign requests moved: sent, edited,
          // reviewed, paid, withdrawn. Scoped to this account by the server.
          // The list is the state; the message says what happened, in words.
          if(canPromoteRef.current) refetchPromo();
          if(msg.message) flash(msg.message);
        }
        else if(msg.event==='campaign_notice'){
          // This account won a campaign prize, or its prize was sent. Scoped
          // to the winner. The prize rides on the campaign's board, so the
          // marketplace is re-read; the message says what happened.
          if(canCampaignsRef.current) refetchCampaigns();
          if(msg.message) flash(msg.message);
        }
        else if(msg.event==='offer_changed'){
          // An admin gave, changed or removed this account's discount, or it
          // was dismissed in another tab. /me carries it for the popup; the
          // bell lists it, Not now or not.
          fetch('/me').then(r=>r.json()).then(setMe).catch(()=>{});
          refetchInbox();
        }
        else if(msg.event==='publish_connections_changed'){
          // Sent on connect, disconnect, and when the poster finds a token
          // dead. The event carries nothing; the list is the state.
          refetchConnections();
        }
        else if(msg.event==='schedule_due'){
          // The list is the source of truth (`due` is derived from the clock on
          // every read), so this only nudges — a missed event cannot lose a
          // reminder, it just arrives on the next fetch instead.
          setQueue(q=>q.map(i=>i.id===msg.item.id?msg.item:i));
          flash('Time to post: ' + (msg.item.filename||'your clip'));
        }
        else if(msg.event==='training_scored'){
          window.dispatchEvent(new CustomEvent('hz_ws',{detail:e.data}));
        }
      };
      ws.onclose = ()=>setTimeout(connect,3000);
    };
    connect();
    const ping = setInterval(()=>ws?.readyState===1&&ws.send('ping'),30000);
    return ()=>{clearInterval(ping);ws?.close();};
  },[flash]);

  const addStream = async(channel,preset,platform='twitch')=>{
    try{
      const r=await fetch('/streams',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({channel,platform,preset})});
      if(!r.ok){const e=await r.json().catch(()=>({}));flash('Error: '+errText(e));return false;}
      const s=await r.json();
      // Use s.channel (backend-normalised, lowercased) as the key so the
      // subsequent WebSocket stream_added event doesn't create a duplicate entry.
      const first = Object.keys(streams).length === 0;
      setStreams(p=>({...p,[s.channel]:s}));
      // The wake plays on EVERY channel added, Twitch or Kick (owner,
      // 2026-09-15; it used to play only on the very first). It is skippable
      // with a click, which is what keeps it from being a wall in front of a
      // dashboard the user is already using. The first-run flag still only
      // flips on the first add: it gates the welcome overlay, not the wake.
      if (first) { try { localStorage.setItem('hz_welcome_seen','1'); } catch {} }
      setWake({channel:s.channel, platform:s.platform||platform, score:0});
      return true;
    }catch{flash('Failed to add stream'); return false;}
  };
  // WATCH, FROM A CAMPAIGN CARD (owner, 2026-12-08: "some of the streamers
  // stream on kick so make sure that redirects the user correctly to the kick
  // side of the site if that is the case"). Add the channel if it is not
  // watched yet, then go to it: the side it streams on (the platform switch,
  // Kick's colours and all) and Live Streams with it selected. A channel on
  // the other side would otherwise be added out of sight, since Live Streams
  // lists the side you are on.
  const [streamFocus, setStreamFocus] = useState(null);
  // Add from the first screen or a live pick, then show the side it streams
  // on, so a Kick pick made while on Twitch is not added out of sight.
  const addOnSide = async(login, preset, platform='twitch')=>{
    const ok = await addStream(login, preset, platform);
    if (ok && platform!==activePlatform) switchPlatform(platform);
    return ok;
  };
  const watchChannel = async(login, platform)=>{
    const ch = String(login||'').toLowerCase();
    const have = Object.values(streams).some(s=>(s.platform||'twitch')===platform && String(s.channel||'').toLowerCase()===ch);
    if(!have && !(await addStream(login, (me && me.prefs && me.prefs.default_preset) || 'default', platform))) return false;
    if(platform!==activePlatform) switchPlatform(platform);
    setStreamFocus(ch);
    setRoute('streams');
    return true;
  };
  const removeStream = async(channel)=>{
    await fetch(`/streams/${encodeURIComponent(channel)}`,{method:'DELETE'});
    // Remove both the normalised key and any stale mixed-case key the user may
    // have typed, so the card disappears immediately without a refresh.
    setStreams(p=>{const n={...p};delete n[channel];delete n[channel.toLowerCase()];return n;});
    setScores(p=>{const n={...p};delete n[channel];delete n[channel.toLowerCase()];return n;});
    flash('Removed '+channel);
  };
  const forceClip = async(channel)=>{
    const r=await fetch(`/streams/${encodeURIComponent(channel)}/force-clip`,{method:'POST'});
    flash(r.ok?'Test clip queued for '+channel:'Failed — is stream active?');
  };
  // ONE REQUEST PER CLIP AT A TIME. The card stays up until the server
  // answers, so a double tap on a phone sent the same request again: luclips'
  // journal has one reject four times in one second (a 200, then three 404s
  // that read like faults). Approve and Reject share the lock, because both
  // at once on one clip is the same race.
  const clipBusy = useRef(new Set());
  // INSTANT (owner, 2026-11-23: "there is some latency when clicking reject
  // or accept I dont want that to be the case"). The card used to change only
  // when the server answered, and the server rewrites the clip store, records
  // the decision for learning and moves the channel's threshold first (with
  // the split, by asking the worker), on the same loop that scores every live
  // channel: the whole of that was felt on every click. Now the decision is
  // shown the moment it is made, on every screen at once (one clips state),
  // and the server's answer confirms it. If it refuses, the clip is put back
  // as it was, with the reason; a clip another tab removed meanwhile is not
  // brought back.
  const libFull = ()=>{
    const cap = (me && me.plan_limits && me.plan_limits.max_library_week) || 0;
    if(!(cap > 0 && cap < 1000000000)) return false;
    const since = Date.now()/1000 - 7*24*60*60;
    return Object.values(clipsRef.current).filter(c =>
      c.status === 'approved' && (c.approved_at || c.created_at || 0) >= since).length >= cap;
  };
  const approveClip = async(id)=>{
    if(clipBusy.current.has(id)) return false;
    const before = clipsRef.current[id];
    clipBusy.current.add(id);
    // Not when the weekly keep limit is already reached: the server is going
    // to refuse, and approved-then-back-again would be worse than waiting for
    // its sentence.
    const shown = !!before && before.status !== 'approved' && !libFull();
    if(shown) setClips(p=>p[id]?{...p,[id]:{...p[id],status:'approved',approved_at:Date.now()/1000}}:p);
    const putBack = ()=>{ if(shown) setClips(p=>p[id]?{...p,[id]:before}:p); };
    try{
      const r=await fetch(`/clips/${id}/approve`,{method:'POST'});
      if(r.ok){const u=await r.json();setClips(p=>({...p,[id]:u}));return true;}
      putBack();
      // A 403 is the weekly library cap, and it is the one failure here that is
      // not an error: the clip is fine, it is still in review, and the server
      // already wrote the sentence explaining that. Showing "it may have been
      // removed. Refreshing..." would say the opposite of what happened and
      // throw away a queue position the user can still use.
      if(r.status===403){
        const d=await r.json().catch(()=>null);
        flash((d&&d.detail)||'You have kept all the clips your plan allows this week.');
        return false;
      }
      flash('Could not approve clip — it may have been removed. Refreshing...');refetchAll();
      return false;
    } catch {
      putBack();
      flash('Could not reach the server, so that clip is still waiting for you.');
      return false;
    } finally { clipBusy.current.delete(id); }
  };
  const rejectClip = async(id)=>{
    if(clipBusy.current.has(id)) return;
    const before = clipsRef.current[id];
    clipBusy.current.add(id);
    setClips(p=>{ if(!p[id]) return p; const n={...p}; delete n[id]; return n; });
    // Back where it was, unless something else (another tab, the socket) has
    // put a newer copy there meanwhile.
    const putBack = ()=>{ if(before) setClips(p=>p[id]?p:{...p,[id]:before}); };
    try{
      const r = await fetch(`/clips/${id}/reject`,{method:'POST'});
      // 404: already gone (another tab, or undone and gone again). Nothing to undo.
      if(!r.ok && r.status!==404){ putBack(); flash('Could not reject that clip. It is still waiting for you.'); }
    } catch {
      putBack();
      flash('Could not reach the server, so that clip is still waiting for you.');
    } finally { clipBusy.current.delete(id); }
  };
  // Which Twitch clips this admin already has, so the Grab button can say
  // "In yours" instead of offering an action the server will refuse.
  const myClipUrls = new Set(Object.values(clips).map(c=>c.twitch_url).filter(Boolean));

  const dismissMissNotice = ()=>{
    setLostClips(null);                       // instant; the POST is bookkeeping
    fetch('/me/dismiss-miss-notice',{method:'POST'}).catch(()=>{});
  };

  // One channel at a time, because one dismissal must not hide a different
  // channel breaking tomorrow. Removed locally first so the X is instant; the
  // POST persists it and its broadcast closes it in the user's other tabs.
  const dismissRefusal = (channel)=>{
    setRefusals(p=>p.filter(r=>r.channel!==channel));
    fetch('/clip-refusals/'+encodeURIComponent(channel)+'/dismiss',{method:'POST'})
      .catch(()=>{});
  };

  // "Got it" on an announcement. Removed locally so the modal closes at once
  // (revealing the next one, if any); the POST persists it on the account and
  // its broadcast closes the same modal in this user's other tabs.
  // "Not now" on a personal offer: gone here at once; the POST records it and
  // its offer_changed broadcast closes it in this user's other tabs.
  const dismissOffer = ()=>{
    setMe(m=>({...(m||{}), offer: null}));
    fetch('/offer/dismiss',{method:'POST'}).catch(()=>{});
  };

  // The bell was opened: all read here at once; the POST persists it, and
  // its inbox_changed broadcast clears the badge in this user's other tabs.
  const markInboxRead = ()=>{
    setInbox(b=>({items:b.items.map(i=>({...i, read:true})), unread:0}));
    fetch('/inbox/read',{method:'POST'}).catch(()=>{});
  };

  const dismissAnnouncement = (id)=>{
    setAnnouncements(p=>p.filter(a=>a.id!==id));
    fetch('/announcements/'+encodeURIComponent(id)+'/seen',{method:'POST'}).catch(()=>{});
  };

  // FETCH A CLIP'S VIDEO FROM TWITCH, on request. Cards and the modal ask for
  // it over the in-page event channel (hz_fetch_clip) rather than a prop
  // threaded through five render sites; this is the one place that owns it.
  //
  // Optimistic: the clip flips to 'fetching' immediately so the button cannot
  // be pressed twice, and the outcome arrives over the socket — clip_file_ready
  // (the same event a live capture emits) or clip_fetch_failed. If the person
  // pressed DOWNLOAD, the id is remembered so the file starts downloading by
  // itself when it lands; nobody should have to press the button twice.
  const wantDownload = useRef(new Set());
  const setFileState = (id, state)=>{
    setClips(p=>p[id]?{...p,[id]:{...p[id],file_state:state}}:p);
    setModalClip(prev=>prev&&prev.id===id?{...prev,file_state:state}:prev);
  };
  useEffect(()=>{
    const onFetch = async (e)=>{
      const {id, download} = (e.detail||{});
      if(!id) return;
      if(download) wantDownload.current.add(id);
      setFileState(id, 'fetching');
      try{
        const r = await fetch(`/clips/${id}/fetch`,{method:'POST'});
        if(r.ok){
          const d = await r.json().catch(()=>({}));
          // Already on disk: the socket will not say anything, so act now.
          if(d.file_state==='ready'){
            setClips(p=>p[id]?{...p,[id]:{...p[id],has_file:true,file_state:'ready'}}:p);
            setModalClip(prev=>prev&&prev.id===id?{...prev,has_file:true,file_state:'ready'}:prev);
            if(wantDownload.current.delete(id)) window.location.assign(`/clips/${id}/file?download=1`);
          }
          return;
        }
        let d='Could not fetch that clip';
        try{ d=(await r.json()).detail||d; }catch{}
        flash(d);
      }catch{ flash('Could not reach the server'); }
      wantDownload.current.delete(id);
      setFileState(id, 'missed');
    };
    window.addEventListener('hz_fetch_clip', onFetch);
    return ()=>window.removeEventListener('hz_fetch_clip', onFetch);
  },[]);
  // A clip window's video would not load (ClipModal, onFileError). Ask the
  // server for the clip as it is now and take its word: whether it has a
  // video, why not, and whether one can be had. A clip that is gone
  // altogether (404) leaves with its card.
  useEffect(()=>{
    const onCheck = async (e)=>{
      const id = (e.detail||{}).id;
      if(!id) return;
      try{
        const r = await fetch('/clips/'+encodeURIComponent(id), {headers:{'Accept':'application/json'}});
        if(r.status===404){
          setClips(p=>{ if(!p[id]) return p; const n={...p}; delete n[id]; return n; });
          setModalClip(prev=>prev&&prev.id===id?null:prev);
          return;
        }
        if(!r.ok) return;
        const c = await r.json();
        if(!c || c.id!==id) return;
        setClips(p=>p[id]?{...p,[id]:c}:p);
        setModalClip(prev=>prev&&prev.id===id?c:prev);
      }catch{}
    };
    window.addEventListener('hz_clip_check', onCheck);
    return ()=>window.removeEventListener('hz_clip_check', onCheck);
  },[]);

  const grabFeature = async (id)=>{
    try{
      const r = await fetch(`/admin/showcase/${id}/grab`, {method:'POST'});
      if(!r.ok){
        let d='Could not grab that clip';
        try{ d=(await r.json()).detail||d; }catch{}
        flash(d); return;
      }
      // The clip_ready broadcast puts it in the library; this is just the
      // confirmation that the click did something.
      flash('Added to your Clip Library');
    }catch{ flash('Could not reach the server'); }
  };

  const loadFeatured = ()=>fetch('/landing/showcase').then(r=>r.json())
    .then(d=>setFeatured(d.clips||[])).catch(()=>{});
  const toggleFeature = async(id)=>{
    const r=await fetch(`/admin/showcase/${id}`,{method:'POST'});
    if(!r.ok){
      const e=await r.json().catch(()=>({}));
      flash(e.detail||'Could not update landing page examples');return;
    }
    const d=await r.json();
    await loadFeatured();   // server owns order and the cap
    flash(d.featured ? 'Added to the landing page examples' : 'Removed from the landing page examples');
  };
  const moveFeature = async(id,dir)=>{
    const r=await fetch(`/admin/showcase/${id}/move?dir=${dir}`,{method:'POST'});
    if(r.ok) await loadFeatured();
  };
  // Where a featured clip appears: the hero wall, the examples grid, or both.
  const setPlacement = async(id,where,on)=>{
    const r=await fetch(`/admin/showcase/${id}/placement`,{
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({where, on})});
    if(!r.ok){
      const e=await r.json().catch(()=>({}));
      flash(e.detail||'Could not change where that clip appears');return;
    }
    await loadFeatured();
  };
  // Captured clip → editor, with no download and no re-upload in between. The
  // server copies the file it already holds into the upload library and hands
  // back the record; all this does is carry the user to the tab it landed on.
  //
  // Idempotent on the server: sending the same clip twice returns the upload
  // that already exists rather than spending the quota again, so a double
  // click is harmless and needs no guard here beyond the busy flag.
  const [editorTarget, setEditorTarget] = useState(null);
  const [editorBusy, setEditorBusy] = useState(false);
  const sendToEditor = async(clip)=>{
    if(editorBusy) return;
    setEditorBusy(true);
    // Copying tens of megabytes is not instant on a busy box, and a button
    // that does nothing visible for two seconds reads as broken.
    flash('Opening in the editor...');
    try{
      const r = await fetch(`/clips/${clip.id}/to-editor`,{method:'POST'});
      if(!r.ok){
        let d='Could not open that clip in the editor';
        try{ d=(await r.json()).detail||d; }catch{}
        flash(d); return;
      }
      const up = await r.json();
      setEditorTarget(up);
      setRoute('uploads');
    }catch{ flash('Could not reach the server'); }
    finally{ setEditorBusy(false); }
  };

  const deleteClip = async(id)=>{
    if(!confirm('Delete this clip? This cannot be undone.')) return;
    // True delete — housekeeping only. Never routes through /reject: deleting
    // is "clear this out", not "this was a bad clip", so it must not move the
    // channel's threshold or feed the training data.
    await fetch(`/clips/${id}`,{method:'DELETE'});
    setClips(p=>{const n={...p};delete n[id];return n;});
    flash('Clip deleted');
  };

  const platformStreams = Object.fromEntries(Object.entries(streams).filter(([,s])=>s.platform===activePlatform));
  const platformClips   = Object.fromEntries(Object.entries(clips).filter(([,c])=>c.platform===activePlatform));
  const pending = Object.values(platformClips).filter(c=>c.status==='pending').length;
  // Held-back feature: released for everyone, or an admin previewing it.
  // Default false while /me is still loading, so the tab never flashes the
  // real screen before the flag arrives.
  const uploadsOn = !!(me && (me.features?.uploads || me.is_admin));
  const importOn  = !!(me && (me.features?.clip_import || me.is_admin));
  // Same shape as the two above: release flag, admin bypass. Threaded into
  // the editor so the Auto-captions panel is hidden rather than dead when
  // CAPTIONS_ENABLED is off.
  const captionsOn = !!(me && (me.features?.captions || me.is_admin));
  // The tab is worth showing if EITHER half is live. Import is complete on its
  // own (browse every clip on your channel); uploads are what's held back.
  const clipTabOn = uploadsOn || importOn;
  // Tabs bounced to the review queue for non-admins. Both held-back tabs used
  // to be here — not gated on a release flag, because UPLOADS_ENABLED once
  // went true in production and handed every Pro subscriber a working Editor
  // and Scheduler before either was a decision.
  //
  // THE EDITOR LEFT THIS LIST ON 2026-09-15 ("open up the editor to pro users
  // now") and THE SCHEDULER FOLLOWED THE SAME DAY ("I need the scheduler to
  // be working and integrated now"). Both are gated the way the VOD scanner
  // is — the tab shows for everyone, the screen itself is the paywall for
  // anyone without `plan_limits.uploads`, and the endpoints refuse
  // independently. The list stays so the mechanism is here for the next
  // held-back screen.
  const adminOnlyTabs = [];
  // Whether a clip card may offer "Edit clip". It has to match what the user
  // can actually reach: the release flag (or the screen is
  // UploadsUnderConstruction) AND a plan that includes the editor (or an
  // admin), or the button walks them to the paywall. The endpoint refuses
  // independently — this only stops us offering a dead end.
  const editorOn = uploadsOn && !!(me && (me.plan_limits?.uploads || me.is_admin));
  const onEditClip = editorOn ? sendToEditor : null;
  // "Post now" from a clip card, the popup and the Scheduler. Same reachability
  // as the editor (release flag + a plan with the Scheduler, or an admin): the
  // endpoint refuses independently, this only stops us offering a dead end.
  const [postClip, setPostClip] = useState(null);
  // Buying watching hours (Free). Opened from the meter on Live Streams and
  // from a channel card paused for it, both by the hz_buy_hours event.
  const [buyHours, setBuyHours] = useState(false);
  useEffect(()=>{
    const open = ()=>setBuyHours(true);
    window.addEventListener('hz_buy_hours', open);
    return ()=>window.removeEventListener('hz_buy_hours', open);
  },[]);
  const onPostClip = editorOn ? setPostClip : null;
  // The screen actually rendered. The nav is one way in and savedRoute() is
  // the other (a reload comes back to the section it left), so normalise:
  // neither a future deep link nor a restored route may walk into one of
  // these. Falls back to the review queue.
  const view = (adminOnlyTabs.includes(route) && !(me && me.is_admin)) ? 'review'
             : (route === 'marketplace' && !canCampaigns && !canPromote) ? 'review'
             : route === 'autopilot' ? 'uploads' : route;
  // The Marketplace's half: the one chosen if this account can use it, else
  // the one it can (Campaigns first).
  const mTab = (marketTab === 'promote' && canPromote) || !canCampaigns ? 'promote' : 'campaigns';
  // Which section a crash report came from (hzReport, at the top of the page).
  useEffect(()=>{ window.hzWhere = view; }, [view]);

  // Over the Clip Library while posting for a campaign (see CampaignPostBanner).
  // Only a joined one (`!c.locked`): posting for a campaign needs a join.
  const postForCamp = postFor && (campaigns||[]).find(c=>c.id===postFor && c.status==='live' && !c.locked);
  const postForBanner = postForCamp ? <CampaignPostBanner c={postForCamp} onDone={()=>setPostFor('')}/> : null;

  const marketTabs = <MarketTabs tab={mTab} onGo={goMarket} canCampaigns={canCampaigns} canPromote={canPromote}/>;
  let screen;
  // Kick is open to everyone (owner, 2026-09-16: "open kick to all users";
  // it was an admin-only beta from 2026-09-15). `kickOpen` stays as the one
  // switch, shared with the nav below and with KICK_BLOCKED, so closing Kick
  // again is a one-line change and a tab can never be clickable-but-dead.
  const kickOpen = true;
  if(activePlatform==='kick' && !kickOpen && KICK_BLOCKED.includes(view)) screen=<KickUnderConstruction/>;
  else if(activePlatform==='youtube' && YT_BLOCKED.includes(view)) screen=<YouTubeNoFile/>;
  else if(view==='uploads' && !clipTabOn) screen=<UploadsUnderConstruction/>;
  else if(view==='review') screen=<ReviewScreen {...{streams:platformStreams,scores,profiles,onWatch:watchChannel,clips:platformClips,activePlatform,onApprove:approveClip,onReject:rejectClip,onOpen:setModalClip,onEdit:onEditClip,lost:lostClips,me,onDismissLost:dismissMissNotice,refusals,onDismissRefusal:dismissRefusal,onGoTutorial:()=>setRoute('tutorial'),autopilot,uploadsOn,onOpenAutopilot:openAutopilot}}/>;
  else if(view==='streams') screen=<StreamsScreen {...{streams:platformStreams,scores,profiles,histories,clips:platformClips,activePlatform,onAdd:addStream,onRemove:removeStream,onForce:forceClip,me,clipMarks,
      prefill:addPrefill,onPrefillUsed:()=>setAddPrefill(null),focus:streamFocus,onFocusUsed:()=>setStreamFocus(null),
      onApprove:approveClip,onReject:rejectClip,onOpen:setModalClip,onEdit:onEditClip,onGoReview:()=>setRoute('review')}}/>;
  else if(view==='library') screen=<LibraryScreen {...{clips:platformClips,onOpen:setModalClip,onDelete:deleteClip,onEdit:onEditClip,onPost:onPostClip,onGoReview:()=>setRoute('review'),banner:postForBanner,
      uploadsOn,editorOn,queue,onEditUpload:clipTabOn?(u=>{ setEditorTarget(u); setRoute('uploads'); }):null}}/>;
  else if(view==='marketplace' && mTab==='campaigns') screen=<CampaignsScreen campaigns={campaigns} reach={reachCamps} watching={watchingSet}
      onWatch={watchChannel}
      onFind={name=>{ setAddPrefill({q: name, at: Date.now()}); setRoute('streams'); }}
      canPost={!!onPostClip} postingOpen={uploadsOn}
      onPostFor={id=>{ setPostFor(id); setRoute('library'); }} flash={flash} onRefresh={refetchCampaigns}
      openRequest={campOpen} onOpened={()=>setCampOpen('')} tabs={marketTabs}/>;
  else if(view==='marketplace') screen=<PromoteScreen data={promo} startNew={promoNew} onStarted={()=>setPromoNew(false)}
      onRefresh={refetchPromo} flash={flash} canCampaigns={canCampaigns} onOpenCampaigns={()=>goMarket('campaigns')} tabs={marketTabs}/>;
  else if(view==='vod') screen=<VodScreen clips={platformClips} me={me} streams={streams} onOpen={setModalClip}/>;
  else if(view==='tutorial') screen=<TutorialScreen doc={tutorial} onGo={setRoute}/>;
  else if(view==='schedule') screen=<ScheduleScreen me={me} queue={queue} clips={clips} platforms={platforms} connections={connections} uploadsOn={uploadsOn}
      autopilot={autopilot} onAutopilot={cfg=>setAutopilot(a=>({...(a||{}), config:cfg}))} captionsOn={captionsOn}
      onPostNow={onPostClip} onOpenAutopilot={openAutopilot}/>;
  else if(view==='uploads') screen=<UploadScreen me={me} uploadsOn={uploadsOn} importOn={importOn} captionsOn={captionsOn} platforms={platforms}
      openUpload={editorTarget} onOpened={()=>setEditorTarget(null)} onOpenScheduler={()=>setRoute('schedule')}
      autopilotSection={<AutopilotSection me={me} ap={autopilot} clips={clips} connections={connections}
        uploadsOn={uploadsOn} captionsOn={captionsOn} onSaved={cfg=>setAutopilot(a=>({...(a||{}), config:cfg}))}
        onOpenScheduler={()=>setRoute('schedule')} queue={queue} focus={apFocus} onFocused={()=>setApFocus(0)}/>}/>;
  else if(view==='training') screen=<TrainingScreen/>;
  else if(view==='landing') screen=<LandingScreen clips={clips} featured={featured} onToggle={toggleFeature} onMove={moveFeature} onGrab={grabFeature} onPlace={setPlacement} myUrls={myClipUrls}/>;
  else if(view==='feedback') screen=<FeedbackScreen onSeen={loadFbUnread}/>;
  // ONE Settings tab (owner, 2026-10-05: "combine the settings and account
  // tabs and just call it settings"). Channel tuning and defaults first, then
  // plan, billing, connected accounts, legal, and delete-account last. The
  // old 'account' route is gone; openAccount() opens Settings scrolled to the
  // account half, so OAuth returns and the header chip still land there.
  else screen=(
    <div className="rd-scroll">
      <SettingsScreen {...{streams,profiles,me,activePlatform}} embedded/>
      <div id="settings-account" style={{marginTop:16}}>
        <AccountScreen me={me} connections={connections} accountsOn={uploadsOn} embedded/>
      </div>
    </div>);

  // FIRST RUN. Rendered INSTEAD of the shell, not inside it: a nav rail, a
  // platform switch and a live pill are answers to questions somebody with no
  // channels has not asked yet. The whole app appears the moment there is
  // something for it to hold.
  //
  // Gated on streams AND clips, not streams alone. Somebody who added a
  // channel, collected clips and later removed the channel is not a new user,
  // and dropping them onto a bare input would read as their account having
  // been wiped.
  // `me.user_id`, not `me.id`: /me has never had an `id`, so from 2026-08-28
  // until 2026-10-26 this screen never appeared at all (owner: "yes fix the
  // welcome screen too"). And `listsLoaded`, because /me is its own request
  // and can land before /clips and /streams; an empty pair before then means
  // "not loaded yet", and the screen must not flash at someone with channels.
  // Twitch accounts only: the screen adds a Twitch channel and nothing else,
  // and a Kick-only or password account cannot add one, so for them it would
  // be a wall with no way through. They land in the app as before.
  // Not on Promote, and not for an account that has asked for a campaign: a
  // streamer who signed up to fund one has no channels and is not here to
  // add one, so the request form must never sit behind "Add a channel".
  // Nor on Campaigns: a clipper sent there from the landing page looks at
  // the campaigns before choosing which channels to add, and the screen
  // links there for one who lands here instead.
  const promoting = route === 'marketplace'
    || !!(promo && promo.rows && promo.rows.length);
  if (me && me.user_id && listsLoaded && me.platforms && me.platforms.twitch
      && Object.keys(streams).length === 0
      && Object.keys(clips).length === 0 && !seenBefore && !promoting) {
    // The found-us question sits over this screen too: for a new account this
    // IS the first screen, and the question comes before it. The toast is
    // here because adding a channel reports its errors through flash(), and
    // without it a refused channel on this screen would fail in silence.
    return <>
      <FirstRun onAdd={addOnSide} promoteHref={canPromote ? '/?view=promote' : ''}
        campaignsHref={canCampaigns ? '/?view=campaigns' : ''}/>
      <RdToast msg={toast}/>
      {needsFoundUs && <FoundUsModal preview={onbPreview} onDone={foundUsDone}/>}
      {needsCancelSurvey && <CancelSurveyModal due={me.cancel_survey_due} onDone={cancelSurveyDone}/>}
    </>;
  }

  return (
    <div className={'rd-app'+(activePlatform==='kick'?' kick-theme':activePlatform==='youtube'?' yt-theme':'')} id="rd-app" data-grad="violet" data-density="comfortable" data-glow="on">

      <div className={'rd-navscrim'+(navOpen?' open':'')} onClick={()=>setNavOpen(false)}/>
      <nav className={'rd-nav'+(navOpen?' open':'')}>
        <span className="logo"><img src="/static/logo-mark.png" alt="Highlightz"/></span>
        {NAV.filter(n=>(!n.labelerOnly||(me&&(me.is_labeler||me.is_admin)))&&(!n.adminOnly||(me&&me.is_admin))&&(!n.marketOnly||canCampaignsFor(me)||canPromoteFor(me))).map(n=>{
          // On Kick every platform-specific tab is closed off, so the button is
          // genuinely disabled — not just visually dimmed. `disabled` is what
          // actually stops the click; the class only makes that visible.
          const ytBlocked = activePlatform==='youtube' && YT_BLOCKED.includes(n.id);
          const blocked = ytBlocked || (activePlatform==='kick' && !kickOpen && KICK_BLOCKED.includes(n.id));
          return (
          <button key={n.id} disabled={blocked} aria-disabled={blocked}
            title={ytBlocked?'A YouTube moment has no video file':blocked?'Not available on Kick yet':undefined}
            className={'rd-navitem'+(route===n.id?' active':'')+(blocked?' blocked':'')}
            onClick={()=>{ if(blocked) return; setRoute(n.id); setNavOpen(false); }}>
            {n.id==='review'&&pending>0&&!blocked&&<span className="navbadge">{pending}</span>}
            {n.id==='feedback'&&fbUnread>0&&<span className="navbadge">{fbUnread}</span>}
            <span className="ic"><Icon name={n.icon} size={22}/></span>
            <span>{n.label}</span>
          </button>
          );
        })}
        <span className="sp"/>
        <button className="rd-navitem" style={{background:'none',border:'none',cursor:'pointer',color:'inherit'}} title="Sign out" onClick={()=>Promise.all([edCacheClear(), fetch('/logout',{method:'POST'})]).then(()=>{location.href='/login';})}>
          <span className="ic"><Icon name="logout" size={18}/></span>
          <span>Out</span>
        </button>
      </nav>
      <div className="rd-frame">
        <header className="rd-header">
          <button className="rd-menubtn" aria-label="Menu" onClick={()=>setNavOpen(o=>!o)}><Icon name="menu" size={19}/></button>
          <div><div className="htitle">{(HEAD[view]||HEAD.review)[0]}</div><div className="hsub">{(HEAD[view]||HEAD.review)[1]}</div></div>
          <div className="spacer"/>
          <div className={'plat-switch'+(ytOn?' three':'')}>
            <div className={'plat-sw-pill '+(activePlatform==='kick'?'kick':activePlatform==='youtube'?'youtube':'twitch')}/>
            <button className={'plat-sw-btn '+(activePlatform==='twitch'?'sw-on-twitch':'sw-off')} onClick={()=>switchPlatform('twitch')}>Twitch</button>
            <button className={'plat-sw-btn '+(activePlatform==='kick'?'sw-on-kick':'sw-off')} onClick={()=>switchPlatform('kick')}>Kick</button>
            {ytOn && <button className={'plat-sw-btn '+(activePlatform==='youtube'?'sw-on-youtube':'sw-off')} onClick={()=>switchPlatform('youtube')}>YouTube</button>}
          </div>
          <span className="rd-live"><span className="dot"/>Live</span>
          <HoursPill wh={me.watch_hours}/>
          <InboxBell inbox={inbox} onRead={markInboxRead} onOpenCampaign={openCampaign}/>
          <button className="rd-user-chip" title="Settings" style={{border:'none',cursor:'pointer'}} onClick={()=>openAccount()}>
            {me.avatar_url
              ? <img src={me.avatar_url} alt={me.username}/>
              : <span className="uc-init">{(me.username||'?')[0].toUpperCase()}</span>}
            <span className="uc-name">{me.username||'Account'}</span>
          </button>
        </header>
        {me.subscription_status==='trialing' && <div style={{display:'flex',alignItems:'center',gap:8,padding:'8px 24px',background:'rgba(145,70,255,.1)',borderBottom:'1px solid rgba(145,70,255,.22)',fontSize:12,color:'var(--acc)',fontWeight:600}}>
          <span style={{width:7,height:7,borderRadius:'50%',background:'var(--live)',boxShadow:'0 0 8px var(--live)',flexShrink:0}}/>
          <span>Free trial — {me.trial_days_left||0} day{(me.trial_days_left||0)===1?'':'s'} left. <span style={{color:'var(--fg-2)',fontWeight:500}}>{me.trial_converts?'Your card is charged when it ends — cancel before then and you pay nothing.':'Subscribe to keep access when it ends.'}</span></span>
          <a href={me.trial_converts?'/billing/portal':'/billing/paywall'} style={{marginLeft:'auto',color:'#fff',background:'#9146ff',textDecoration:'none',padding:'4px 12px',borderRadius:8,fontWeight:700,whiteSpace:'nowrap'}}>{me.trial_converts?'Manage':'Subscribe'}</a>
        </div>}
        {/* A failing card (2026-11-16): on every screen until it is fixed.
            The palette's own warning colour, by token. */}
        {me.subscription_status!=='past_due' && me.subscription_status!=='trialing' && <FreeEndBar free={me.free}/>}
        {me.subscription_status==='past_due' && <div style={{display:'flex',alignItems:'center',flexWrap:'wrap',gap:8,padding:'8px 24px',background:'var(--pending-soft)',borderBottom:'1px solid var(--pending-soft)',fontSize:12,color:'var(--pending)',fontWeight:600}}>
          <span>Your payment did not go through. <span style={{color:'var(--fg-2)',fontWeight:500}}>{me.plan==='locked' ? 'Your plan and your channels are paused until it does.' : 'You are on the Free plan, and your extra channels are paused, until it does.'}</span></span>
          <a href="/billing/portal" style={{marginLeft:'auto',color:'#000',background:'var(--pending)',textDecoration:'none',padding:'4px 12px',borderRadius:8,fontWeight:700,whiteSpace:'nowrap'}}>Update card</a>
        </div>}
        {/* YouTube Shorts posting opened to accounts (2026-11-18): said on
            every screen until this account connects its channel or closes the
            bar. Derived from /me (features.posting follows PUBLIC_PLATFORMS)
            and the connections, both in refetchAll, so it appears on release
            and goes on connect with no reload. */}
        {(()=>{
          const f = me.features || {};
          if (me.subscription_status === 'past_due') return null;
          // The news: YouTube Shorts and X, whichever are open to accounts
          // and this viewer has not closed the bar for.
          const NEWS = {youtube: 'YouTube Shorts', x: 'X'};
          const seen = ytSeen.split(',');
          const live = Object.keys(NEWS).filter(p => (f.posting || []).includes(p));
          if (!live.some(p => !seen.includes(p))) return null;
          const pro = !!(me.plan_limits && me.plan_limits.uploads);
          // A Pro account: only once its connections have answered and one
          // of them is still to connect, so the bar never flashes at someone
          // who already did this. The button connects that one.
          const todo = (connections || []).find(c => live.includes(c.id) && c.configured && !c.connected);
          if (pro && !todo) return null;
          return (
            <div style={{display:'flex',alignItems:'center',flexWrap:'wrap',gap:8,padding:'8px 24px',background:'var(--grad-soft)',borderBottom:'1px solid var(--hair)',fontSize:12,color:'var(--fg)',fontWeight:600}}>
              <span>New: Highlightz posts your clips to {pitchList(live.map(p => NEWS[p]))} for you. <span style={{color:'var(--fg-2)',fontWeight:500}}>{pro ? 'Connect your account, then switch on Autopilot.' : 'Included with Pro, with the Editor and Autopilot.'}{f.youtube_note ? ' ' + f.youtube_note : ''}</span></span>
              <a href={pro ? '/publish/connect/' + todo.id : '/billing/paywall'} style={{marginLeft:'auto',color:'#fff',background:'#9146ff',textDecoration:'none',padding:'4px 12px',borderRadius:8,fontWeight:700,whiteSpace:'nowrap',flexShrink:0}}>{pro ? 'Connect ' + PITCH_NAMES[todo.id] : 'See Pro'}</a>
              <button onClick={()=>closeYtNew(live)} aria-label="Close" title="Close" style={{background:'none',border:'none',color:'var(--fg-3)',cursor:'pointer',fontSize:16,lineHeight:1,padding:'4px 8px'}}>&times;</button>
            </div>);
        })()}
        <main className={'rd-screen'+(platFx && platFx.to===activePlatform?' plat-in':'')}>
          <SaleStrip me={me}/>
          <ErrorBoundary key={view} where={view} onHome={view!=='review' ? ()=>setRoute('review') : null}>{screen}</ErrorBoundary>
        </main>
        {/* The platform-switch sweep. Keyed by n so a fresh switch restarts
            the animation; pointer-events none so nothing under it is blocked
            for longer than the band covers it. */}
        {platFx && <div key={platFx.n} className={'plat-wipe plat-wipe-'+platFx.to} aria-hidden="true">
          <div className="plat-wipe-band"/>
          <div className="plat-wipe-word">
            <span className="plat-wipe-k">Switching to</span>
            <b>{platLabel(platFx.to)}</b>
          </div>
        </div>}
      </div>
      {reviewAsk && <ReviewPrompt clips={reviewAsk.clips}
        onClose={()=>setReviewAsk(null)}/>}
      {!reviewAsk && me.review_publish_ask && !publishAskClosed &&
        <ReviewPublishAsk ask={me.review_publish_ask} onClose={()=>setPublishAskClosed(true)}
          onDone={yes=>{ setMe(m=>({...m, review_publish_ask: null}));
            flash(yes ? 'Thank you. It will be on the site once we have read it.' : 'Kept private. We will not ask again.'); }}/>}
      <UndoToast entry={undoable} onUndo={doUndo} onDismiss={()=>setUndoable(null)}/>
      <RdToast msg={toast}/>
      {/* The found-us question first; everything else that pops up waits
          for it, so a new account never sees two of these stacked. */}
      {needsFoundUs && <FoundUsModal preview={onbPreview} onDone={foundUsDone}/>}
      {/* The cancellation question goes in front of announcements, offers
          and the onboarding questions: one modal at a time, and this is the
          one they have to answer. */}
      {needsCancelSurvey && <CancelSurveyModal due={me.cancel_survey_due} onDone={cancelSurveyDone}/>}
      {announcements.length > 0 && !needsFoundUs && !needsCancelSurvey && <AnnouncementModal a={announcements[0]} onSeen={dismissAnnouncement}
        onOpenCampaign={openCampaign}/>}
      {announcements.length === 0 && !needsOnboarding && !needsFoundUs && !needsCancelSurvey && me && me.offer &&
        <OfferModal offer={me.offer} onDismiss={dismissOffer}/>}
      {/* After the wake, not over it: adding the first channel from the
          welcome screen plays the wake, and the questions covering it would
          hide the one thing that just happened. */}
      {needsOnboarding && !needsFoundUs && !needsCancelSurvey && !wake && <OnboardingModal preview={onbPreview}
        onDone={(p, expect)=>{
          setMe(m=>({...(m||{}), prefs: p || {...((m||{}).prefs||{}), onboarded_at: Date.now()/1000}}));
          // What the answer just bought them, in the words they used to give
          // it. Somebody who was made to answer two questions should see the
          // product change, not just the modal disappear.
          if (expect) flash(expect);
        }}/>}
      {buyHours && me && me.watch_hours && <BuyHoursDialog wh={me.watch_hours} nxt={me.next_plan}
        onClose={()=>setBuyHours(false)}/>}
      {postClip && <PostNowDialog clip={postClip} platforms={platforms} connections={connections} queue={queue}
        campaigns={(campaigns||[]).filter(c=>c.status==='live' && !c.locked)} initialCampaign={postFor}
        onClose={()=>setPostClip(null)}/>}
      <ClipModal clip={modalClip} onClose={()=>setModalClip(null)} onApprove={approveClip} onReject={rejectClip}
        onEdit={onEditClip} onPost={onPostClip}
        isAdmin={!!me.is_admin} featured={!!modalClip&&featuredIds.includes(modalClip.id)} onFeature={toggleFeature}/>
      {wake && <WakeSequence channel={wake.channel} platform={wake.platform} reduceMotion={!!(me&&me.prefs&&me.prefs.reduce_motion)}
        score={(scores[wake.channel]||{}).score||0}
        onDone={()=>{ setWake(null); flash('Monitoring '+wake.channel); }}/>}
    </div>
  );
}

ReactDOM.createRoot(document.getElementById('root')).render(<ErrorBoundary where="app"><RdApp/></ErrorBoundary>);
</script>
</body>
</html>"""

# TikTok app review and Direct Post audit: answers and demo script

**Status (2026-12-31).** The owner has the Direct Post approval. It is switched
on with `scripts/tiktok_public.py on`, which first asks TikTok for the request
it refuses while the audit is outstanding and changes nothing without a yes.
The answers below say what the app does now, scheduled posts included (added
2026-12-31); the note to send TikTok about them is the next section. **They bind
us:** nothing goes to TikTok without its owner's own choices for that video, and
Autopilot never posts there. Changing either means telling TikTok first.

## Update for TikTok: scheduled posts (2026-12-31)

> Highlightz (Content Posting API, Direct Post). We have added one thing: a user
> can now give a post a time. In our Scheduler they open one clip, tick TikTok,
> and see the same posting screen as when they post right away: their account
> name, a preview, the caption, who can view (from creator_info, nothing
> preselected), comments, duets and stitches (off by default), the commercial
> content disclosure (off by default) and the Music Usage Confirmation. They
> confirm that one video, and it is sent to TikTok at the time they set. Until
> then they can change or cancel it. Each post is chosen and confirmed one at a
> time by its owner; there is no bulk posting, and our automatic editing feature
> does not post to TikTok. If the visibility they chose is no longer offered, or
> they connect a different TikTok account, the post is not sent and they are asked
> to choose again.

**Status before that (2026-11-19).** The APP REVIEW passed on 2026-10-05 ("Your app is
approved!": real accounts can connect). The **Direct Post audit has NOT been
applied for**: the developer portal's Content Posting API panel still says
"Posted content will be subject to restrictions outlined in Direct Post API -
Developer Guidelines. To lift these restrictions, apply for an audit", with an
Apply link. Until that audit passes TikTok accepts only private posts, and
`TIKTOK_AUDITED` must be `false` on the server (with it `true`, every post asks
for the person's chosen visibility and TikTok refuses it with "Please review
our integration guidelines"). The answers below serve the audit form too.

App name: **Highlightz**. Web: https://highlightz.app. Terms: https://highlightz.app/tos.
Privacy: https://highlightz.app/privacy. Login Kit redirect URI:
https://highlightz.app/publish/connect/tiktok/callback.
Products: Login Kit, Content Posting API (Direct Post, FILE_UPLOAD).
Scopes: `user.info.basic`, `video.publish`.

## Short description (max 120 characters)
Highlightz catches Twitch and Kick stream highlights; you edit a clip and post it to your own TikTok.

## How each product / scope is used
- **Login Kit / user.info.basic:** the user connects their own TikTok account from
  the Account page. We show their TikTok name and avatar on the posting screen so
  they can see which account they are posting to.
- **Content Posting API, Direct Post / video.publish:** the user picks a clip in
  their Clip Library, presses Post, chooses TikTok, and sees the posting screen
  (their name, a preview, the title, who can view with no default, comments/duet/
  stitch off by default, the commercial-content toggle off by default, and the
  Music Usage Confirmation). They press Post, and the video is uploaded to TikTok;
  or, for a clip in the Scheduler, they make the same choices there, confirm, and
  it is uploaded at the time they set. **Every TikTok post is one person's own
  choices for one video. Nothing is posted in bulk, and Autopilot never posts to
  TikTok.**

## Behaviour we can state
- Posts go only to the connected user's own account, when they press Post or at
  the time they scheduled that clip for.
- A scheduled post carries the account it was confirmed for: connect another
  TikTok account and it is not sent until they choose again.
- Privacy level comes from `creator_info`; nothing is preselected.
- Comment/duet/stitch are off by default and greyed out when the creator's TikTok
  settings disable them.
- Commercial content is off by default; "Your brand" / "Branded content"; posting
  is blocked if it is on with neither chosen; branded content cannot be private.
- No watermark, logo or promotional text is added; the video is what the user edited.
- Processing notice shown after posting.
- Tokens are encrypted at rest, removed on Disconnect and on account deletion.
- Until the app is audited, posts are private (SELF_ONLY), and the screen says so.

## Demo video script (MP4/MOV, under 50 MB, on the real domain highlightz.app)
1. Log in at highlightz.app. Open **Account**: show TikTok connected (name shown).
2. Open **Clip Library**, pick a clip, press **Post**. Tick **TikTok**.
3. Walk the screen out loud: account name/avatar, preview, title, the Who-can-view
   dropdown (nothing preselected; pick one), the three interaction boxes (off),
   the commercial-content toggle (off; switch on and show Your brand / Branded
   content and the disabled Post, then switch off), the music-usage line.
4. Press **Post now**. Show the processing notice.
5. Open TikTok on the same account and show the post arriving (private until audit).
   Record this with `TIKTOK_AUDITED=false` on the server: with it `true` the post
   asks for the chosen visibility and TikTok refuses it, so there is nothing to show.
6. Open the **Scheduler**, open a clip, tick **TikTok**: the same choices, then
   **Schedule for TikTok** and the time it goes out. Say: every TikTok post is chosen
   and confirmed one video at a time; Autopilot does not post to TikTok.

Note for reviewers: posting is part of the paid plans (Pro and Studio). Autopilot
posts only to YouTube. The Scheduler posts a clip to TikTok only after its owner has
made the choices shown above for that clip.

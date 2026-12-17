# Local review workflow — anchored feedback without drift

The review room keeps user and editor on the same render, timestamp and named effect. It is a local review surface, not a second NLE or a publishing destination.

## Publish a version

```bash
./bin/studio review publish <project> --version 1 \
  --video /path/to/premiere-review-export.mp4 \
  --manifest /path/to/manifest.json --json
```

- Video is copied into `.studio/projects/<project>/reviews/v001/review.mp4`; manifest is validated and copied beside it. Publishing again with the same version is refused; revisions get version 2, 3, …
- `run.json` records the current version. A version is immutable once published.
- Comments persist at `.studio/projects/<project>/reviews/comments.json`; files are written atomically under a lock so concurrent notes do not corrupt them.

## Manifest contract (schema_version 1)

```json
{
  "title": "Human project title",
  "duration": 12.0,
  "fps": 30,
  "width": 540,
  "height": 960,
  "cuts": [
    {"id": "cut_01", "label": "Confession", "start": 0.0, "end": 3.1, "role": "hook", "source": "Presenter · close-up"}
  ],
  "effects": [
    {"id": "fx_title", "label": "‘hesitant’ kinetic title", "kind": "title", "start": 0.25, "end": 1.45, "target_id": "cut_01"}
  ],
  "markers": [{"time": 9.7, "label": "Emotional release"}]
}
```

- `duration` (seconds), `fps`, `width`, `height` are required positive values. Cuts/effects are optional lists but should accurately describe the exported cut.
- Each cut has unique safe `id`, `label`, `start`, `end` with `0 <= start < end <= duration` (small tolerance allowed). Optional `role`, `source`, `description`.
- Effects also require `kind`: `title`, `caption`, `sound`, `sfx`, `music`, `grade`, `transition`, `overlay`, `vfx`, `3d`, `other`. Optional `target_id` must be a named cut. Optional `note`, `layer`.
- IDs use letters, digits, `_`, `.`, `-`, starting alphanumeric, max 80 chars. Times are seconds in the exported render.
- The manifest should come from verified timeline readback + export checks. Do not publish planned ranges as if they were final timing.

## Start the server

```bash
./bin/studio review serve <project> --port 8765 [--version N]
```

- Prints `Review preview ready: http://127.0.0.1:8765`. Keep the process running while user reviews. Default selected version is the current latest or `--version`.
- Binds loopback only (`127.0.0.1`/`localhost`; non-loopback rejected). No outbound network/CDN/telemetry. Hosts the exported MP4 with byte-range requests so seeking works.

## What the user can do

- Play/pause, scrub/seek, step frames, previous/next cut, mute/volume/fullscreen. Shortcuts: `Space` play/pause, `←`/`→` step one frame (`Shift` = one second), `C` pin note at playhead, `[`/`]` previous/next cut, `M` mute.
- Click a cut block or a named effect block to pin the composer to that exact object; the player pauses on its start and shows the exact label/range. Click empty ruler/track to place a note at that time. `Note at playhead` or `C` creates a floating moment anchor at the current pause.
- Write a note and **Pin note** (⌘↵/Ctrl↵). It is saved only after the server confirms; network/validation errors leave the draft in the box and show the error. Nothing is inserted as HTML.
- Notes on the current cut appear as numbered pins on the timeline. Notes on earlier versions stay attached to their original version, are displayed under **Earlier cuts** with an outdated badge, and are never silently moved onto new timing.
- Filters: All/Open/Resolved; open notes can be edited/reopened/resolved; replies from the editor appear on local polling (~1.5s). History versions are read-only for new notes — switch to latest to add.

## HTTP API (loopback only)

| Method/path | Purpose |
|---|---|
| `GET /api/health` | Liveness + current version |
| `GET /api/state[?version=N]` | UI state: selected manifest (`video_url`), all comments (flagged `outdated`), versions, current_version, summary |
| `GET /api/comments?version=&status=` | Read comments (also `--open` CLI) |
| `POST /api/comments` | JSON `{version?, body, anchor?, parent_id?}`; author is forced to `user` |
| `PATCH /api/comments/<id>` | User edits `body`, changes `status`, or supplies `resolution_note`; JSON only |
| `GET /media/vNNN/review.mp4` | Range-capable `video/mp4` |

JSON writes require `Content-Type: application/json`, same-origin `Origin` if supplied, body ≤20,000 bytes; comment ≤4,000 chars. CSP/self-only assets, `nosniff`, `no-referrer`, `no-store` API. Cross-origin writes are rejected. This is a local single-user review tool, not an internet-facing service.

## Comment record

```json
{
  "id": "c_20261217T084244686981Z_3e62fdde",
  "version": 1,
  "parent_id": null,
  "author": "user",
  "body": "The keyboard click lands a hair late.",
  "anchor": {"kind": "cut", "start": 3.1, "end": 6.3, "target_id": "cut_02", "label": "The Turn"},
  "status": "open",
  "created_at": "2026-12-17T08:42:44Z",
  "updated_at": "2026-12-17T08:42:44Z",
  "resolution_note": null,
  "resolved_at": null
}
```

Anchor kinds: `moment` (`start`, `end`=start unless range, optional frame), `cut`/`effect` (`target_id`; range/label inferred from manifest), `general` (whole cut). Replies inherit the parent’s anchor/version and only attach to top-level comments; replies have no independent status. Resolution/wontfix preserves the original body, records note/time. `outdated` is computed relative to current latest, not stored on disk.

## Agent reading and answering feedback

```bash
./bin/studio review comments <project> --open --json
./bin/studio review reply <project> --id <comment_id> --text 'Retimed two frames earlier in v2.'
./bin/studio review resolve <project> --id <comment_id> --note 'Retimed two frames earlier in v2.'
# use --wontfix and a clear rationale when intentionally not changing
```

Read open notes with their version/anchor. Translate ‘cut_02, 00:03.10–00:06.30, keyboard click’ to that exact clip/effect in the Premiere build. If acting on an outdated note, first find its original version context; do not blindly reuse the timestamp on the latest. Reply when the change is published or when explaining an alternative. Resolve only after the actual new render is checked. Record a lesson if feedback reveals a reusable preference — scoped appropriately.

## Troubleshooting

- 404 version: publish that version before requesting it; list versions from `/api/state`.
- Blank/black video: ensure real browser can decode the export (H.264/AAC MP4 is safest); verify file with ffprobe and range request. Headless screenshots may show black until the video frame is actually presented.
- Pin overlap: pins at identical times offset horizontally; overlapping effect intervals stack into lanes automatically.
- Offline banner: the server process stopped or browser lost loopback; restart the same command and reload. Existing comments remain on disk.
- Browser caching: server sets `Cache-Control: no-store`; if developing assets, hard reload.

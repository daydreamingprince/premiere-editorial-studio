# Trimmed, gapped and layered Premiere assembly — live validation (2026-12-17)

Status: schema 2 shipped in `studio.assembly`; fake-bridge tests plus live validation on the disposable `Edit Lab.prproj` with the pinned MIT bridge and telemetry disabled.

## What schema 2 adds

```json
{
  "schema_version": 2,
  "sequence_name": "Trimmed Layered Automation",
  "shots": [
    {"source": "footage/shot-a.mp4", "source_in_s": 0.3, "source_out_s": 1.4},
    {"source": "footage/shot-b.mp4", "source_in_s": 0.5, "source_out_s": 1.5, "timeline_start_s": 1.3},
    {"source": "footage/shot-a.mp4", "source_in_s": 0.0, "source_out_s": 0.8, "track": 1, "timeline_start_s": 0.4, "link_audio": false}
  ]
}
```

- `source_in_s` / `source_out_s` are a half-open source range in seconds. Omitted bounds default to the full clip. Bounds are validated against FFprobe duration.
- `timeline_start_s` places a clip explicitly, allowing gaps or overlays. Omitted start appends at the current end of that track. Same-track overlaps are rejected rather than silently overwriting earlier plan clips.
- `track` defaults to 0 (V1). Higher tracks are video layers. `link_audio` defaults to true for track 0 and false for higher tracks; explicit true on an overlay places linked audio on the same-index audio track.
- Schema 1 remains strict append-only for compatibility.

## Execution and readback

For plans that need ranges/gaps/layers:
1. Import each unique source once through `import_media`.
2. Create a footage-derived scratch sequence from the first shot (`create_sequence_from_clips`) to inherit correct dimensions/frame rate/track layout.
3. List track clips via `list_sequence_tracks`, remove every original scratch clip from video and audio tracks, and re-list to confirm the template is empty.
4. Apply all planned placements in one `add_to_timeline_batch` overwrite call with `trackIndex`, `time`, `linkAudio`, `sourceInPoint`, `sourceOutPoint`.
5. Read back `get_sequence_structure`: verify every video clip's track/order/name/timeline start/end/duration AND source in/out points; verify audio tracks contain exactly the linked clips and no audio leaked from video-only overlays; verify overall sequence duration/dimensions.
6. Save only if all readback checks pass. Receipt: `.studio/projects/<project>/versions/assembly.json`.

Simple full-length single-track plans continue to use the original faster `create_sequence_from_clips` route.

## Live evidence

- Disposable project `/tmp/ve-premiere-edit/Edit Lab.prproj`, created via Computer Use. Original synthetic shots: shot-a 2.2 s, shot-b 2.0 s, 540×960, 30 fps.
- Shipped CLI dry run reported: A [0.3,1.4) → timeline 0.0–1.1 track0 audio-linked; B [0.5,1.5) → timeline 1.3–2.3 track0 leaving 0.2 s gap; A overlay [0.0,0.8) → timeline 0.4–1.2 track1 video-only. Overall duration 2.3 s.
- Shipped `./bin/studio --root /tmp/ve-studio-auto-workspace assemble auto-demo --plan trim-plan.json --project-file '/tmp/ve-premiere-edit/Edit Lab.prproj' --json` returned `success: true`, `readback_verified: true`, `saved: true`, sequence id `8f575ba2-281f-42ff-bbc3-895b5aaa0ed7`, name `Trimmed Layered Automation`, duration 2.3 s.
- Premiere screenshot visibly shows V1 with shot-a then a gap then shot-b, A1 with linked audio at matching times, and V2 with the video-only shot-a overlay while A2 is empty. Stronger than relying on success receipts.

![Trimmed and layered automated sequence in real Premiere](../../docs/assets/premiere-trimmed-layered.webp)

## Still not automated

Effects/transitions/grades, titles/captions, speed changes, audio levels/mixing, reframing, auto-opening/creating projects, and automatic source-range inference from an editorial brief remain future work or Computer Use operations. Schema 2 is deterministic timeline construction from a human/agent-authored edit plan, not an autonomous taste engine.

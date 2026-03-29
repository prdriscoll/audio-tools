"""
generate_patch.py — Generates polyrhythm-sequencer.maxpat

A self-contained sample-based drum instrument for testing in Max 8.
Each of the 8 tracks has its own sfplay~, a dropfile loader (shows filename,
drag-and-drop or click to browse), and a pan flonum for stereo placement.
Audio outputs directly to ezdac~ so you can test everything inside Max
without needing Ableton or a drum rack.

Run:   python generate_patch.py
Then:  Open polyrhythm-sequencer.maxpat in Max 8
       Click ezdac~ to start audio
       Drag audio files onto FILE widgets, or click them to browse
       Adjust PAN flonum per track (-1 = left, 0 = center, 1 = right)
       Set track lengths, mute toggles, and BPM (40–240)
       Toggle RUN to start the sequencer clock

To convert to M4L instrument later:
  - Replace ezdac~ with out~ 1 and out~ 2
  - Set classnamespace to "dsp.synth"
  - Save as .amxd
"""

import json

# ─── Presentation Layout Constants ────────────────────────────────────────────

CELL_W    = 22          # step cell width  → 16 × 22 = 352 px grid
CELL_H    = 24          # step cell height → 8 × 24  = 192 px grid
LABEL_W   = 68          # track name label
LABEL_PAD = 6
GRID_X    = LABEL_W + LABEL_PAD    # = 74
GRID_Y    = 36
GRID_W    = CELL_W * 16            # = 352
GRID_H    = CELL_H * 8             # = 192
LEN_X     = GRID_X + GRID_W + 6   # = 432
LEN_W     = 34
MUTE_X    = LEN_X + LEN_W + 4     # = 470
MUTE_W    = 20
MUTE_H    = 20
PAN_X     = MUTE_X + MUTE_W + 4   # = 494
PAN_W     = 40
FILE_X    = PAN_X + PAN_W + 4     # = 538
FILE_W    = 110
CTRL_H    = 16                     # uniform height for per-track controls
PH_Y      = GRID_Y + GRID_H + 6   # playhead strip  = 234
PH_H      = 10
CTL_Y     = PH_Y + PH_H + 10      # transport/audio controls row = 254
NUMBOX_H  = 18                     # integer numbox height
TOTAL_W   = FILE_X + FILE_W + 10  # ≈ 658
TOTAL_H   = CTL_Y + 52            # ≈ 306

TRACK_NAMES = ["Kick", "Snare", "Clap", "HH Cl", "HH Op", "Tom L", "Tom H", "Perc"]

# MIDI notes the engine assigns per track (C1=36 upward)
BASE_NOTE = 36

# ─── Patching Column Positions (non-visible engine objects) ───────────────────
# Laid out horizontally in rows below the presentation area in Max's editor.

EX      = 10            # engine base X
EY      = 20            # engine base Y (in patching view)
ECOL    = 150           # column width between engine object groups
EROW    = 45            # row height

# ─── Builder Helpers ──────────────────────────────────────────────────────────

boxes   = []
lines   = []
_ctr    = [1]

def _id():
    s = f"obj-{_ctr[0]}"
    _ctr[0] += 1
    return s

def native(maxclass, px, py, pw, ph,
           pres_x=None, pres_y=None, pres_w=None, pres_h=None, **attrs):
    """Native Max object with its own maxclass (matrixctrl, comment, number, etc.)"""
    id_ = _id()
    box = {
        "id":           id_,
        "maxclass":     maxclass,
        "numinlets":    attrs.pop("numinlets",  1),
        "numoutlets":   attrs.pop("numoutlets", 1),
        "patching_rect": [float(px), float(py), float(pw), float(ph)],
    }
    if pres_x is not None:
        box["presentation"]      = 1
        box["presentation_rect"] = [float(pres_x), float(pres_y),
                                     float(pres_w), float(pres_h)]
    box.update(attrs)
    boxes.append({"box": box})
    return id_

def typed(text, px, py, pw=120, ph=22,
          pres_x=None, pres_y=None, pres_w=None, pres_h=None, **attrs):
    """Text-based (typed) Max object — maxclass 'newobj'."""
    id_ = _id()
    box = {
        "id":           id_,
        "maxclass":     "newobj",
        "text":         text,
        "numinlets":    attrs.pop("numinlets",  1),
        "numoutlets":   attrs.pop("numoutlets", 1),
        "patching_rect": [float(px), float(py), float(pw), float(ph)],
    }
    if pres_x is not None:
        box["presentation"]      = 1
        box["presentation_rect"] = [float(pres_x), float(pres_y),
                                     float(pres_w), float(pres_h)]
    box.update(attrs)
    boxes.append({"box": box})
    return id_

def msg(text, px, py, pw=120, ph=22,
        pres_x=None, pres_y=None, pres_w=None, pres_h=None, **attrs):
    """Message box."""
    id_ = _id()
    box = {
        "id":           id_,
        "maxclass":     "message",
        "text":         text,
        "numinlets":    2,
        "numoutlets":   1,
        "patching_rect": [float(px), float(py), float(pw), float(ph)],
    }
    if pres_x is not None:
        box["presentation"]      = 1
        box["presentation_rect"] = [float(pres_x), float(pres_y),
                                     float(pres_w), float(pres_h)]
    box.update(attrs)
    boxes.append({"box": box})
    return id_

def link(src, src_out, dst, dst_in):
    lines.append({"patchline": {
        "source":      [src, src_out],
        "destination": [dst, dst_in],
    }})

# ─── Presentation Layer ───────────────────────────────────────────────────────

# Title
native("comment",
       px=EX, py=EY, pw=TOTAL_W, ph=18,
       pres_x=8, pres_y=6, pres_w=TOTAL_W - 16, pres_h=18,
       text="POLYRHYTHM SEQUENCER",
       fontsize=12.0, fontface=1,
       numinlets=1, numoutlets=0)

# Column number headers (1–16)
for col in range(16):
    native("comment",
           px=EX, py=EY, pw=CELL_W, ph=12,
           pres_x=GRID_X + col * CELL_W, pres_y=GRID_Y - 14,
           pres_w=CELL_W, pres_h=12,
           text=str(col + 1), fontsize=9.0, justification=2,
           numinlets=1, numoutlets=0)

# Column headers: LEN / MUTE / PAN / FILE
for label, x, w in [("LEN",  LEN_X,  LEN_W),
                     ("MUTE", MUTE_X, MUTE_W),
                     ("PAN",  PAN_X,  PAN_W),
                     ("FILE", FILE_X, FILE_W)]:
    native("comment",
           px=EX, py=EY, pw=w, ph=12,
           pres_x=x, pres_y=GRID_Y - 14, pres_w=w, pres_h=12,
           text=label, fontsize=9.0, justification=2,
           numinlets=1, numoutlets=0)

# Main step grid — matrixctrl 16 × 8
# cells auto-size to fill rect: 22 × 24 px each
grid_id = native("matrixctrl",
                 px=400, py=EY, pw=GRID_W, ph=GRID_H,
                 pres_x=GRID_X, pres_y=GRID_Y, pres_w=GRID_W, pres_h=GRID_H,
                 columns=16, rows=8,
                 numinlets=1, numoutlets=2)

# Playhead strip — 1 × 16 matrixctrl
ph_id = native("matrixctrl",
               px=400, py=EY + GRID_H + 30, pw=GRID_W, ph=PH_H,
               pres_x=GRID_X, pres_y=PH_Y, pres_w=GRID_W, pres_h=PH_H,
               columns=16, rows=1,
               numinlets=1, numoutlets=2)

native("comment",
       px=EX, py=EY, pw=LABEL_W, ph=PH_H,
       pres_x=8, pres_y=PH_Y, pres_w=LABEL_W - 4, pres_h=PH_H,
       text="playhead", fontsize=9.0,
       numinlets=1, numoutlets=0)

# ─── Per-Track Control Row Objects ────────────────────────────────────────────

len_ids  = []
mute_ids = []
pan_ids  = []
file_ids = []

for i, name in enumerate(TRACK_NAMES):
    row_y   = GRID_Y + i * CELL_H
    ctrl_cy = row_y + (CELL_H - CTRL_H) // 2   # vertically centred in row

    # Track name label
    native("comment",
           px=EX, py=EY + i * 20, pw=LABEL_W, ph=CELL_H,
           pres_x=8, pres_y=row_y + 4, pres_w=LABEL_W - 4, pres_h=CELL_H - 4,
           text=name, fontsize=11.0,
           numinlets=1, numoutlets=0)

    # Track length numbox (1–16)
    len_id = native("live.numbox",
                    px=600 + i * 55, py=EY + 20, pw=LEN_W, ph=CTRL_H,
                    pres_x=LEN_X, pres_y=ctrl_cy, pres_w=LEN_W, pres_h=CTRL_H,
                    minimum=1.0, maximum=16.0,
                    varname=f"track{i}_length",
                    hint=f"Track {i+1} loop length (1–16 steps)",
                    numinlets=2, numoutlets=2)
    len_ids.append(len_id)

    # Mute toggle
    mute_id = native("live.toggle",
                     px=600 + i * 55, py=EY + 50, pw=MUTE_W, ph=MUTE_H,
                     pres_x=MUTE_X + (MUTE_W - MUTE_H) // 2, pres_y=ctrl_cy,
                     pres_w=MUTE_H, pres_h=MUTE_H,
                     varname=f"track{i}_mute",
                     hint=f"Mute track {i+1}",
                     numinlets=2, numoutlets=1)
    mute_ids.append(mute_id)

    # Pan — float number box, -1.0 (left) to 1.0 (right), default 0.0 (centre)
    pan_id = native("flonum",
                    px=600 + i * 55, py=EY + 80, pw=PAN_W, ph=CTRL_H,
                    pres_x=PAN_X, pres_y=ctrl_cy, pres_w=PAN_W, pres_h=CTRL_H,
                    minimum=-1.0, maximum=1.0,
                    hint=f"Track {i+1} pan  -1=left  0=centre  1=right",
                    numinlets=1, numoutlets=1)
    pan_ids.append(pan_id)

    # Dropfile — drag a sample here or click to browse; displays loaded filename
    file_id = typed("dropfile @filterclass audiofile",
                    px=600 + i * 55, py=EY + 110, pw=FILE_W, ph=CTRL_H,
                    pres_x=FILE_X, pres_y=ctrl_cy, pres_w=FILE_W, pres_h=CTRL_H,
                    numinlets=1, numoutlets=1)
    file_ids.append(file_id)

# ─── Bottom Control Row: BPM | RUN | AUDIO ────────────────────────────────────

# BPM label
native("comment",
       px=EX, py=EY, pw=44, ph=12,
       pres_x=8, pres_y=CTL_Y, pres_w=44, pres_h=12,
       text="BPM", fontsize=9.0, justification=2,
       numinlets=1, numoutlets=0)

# BPM — plain Max integer number box; respects minimum/maximum in standalone Max
# (live.dial capped at 127 in standalone; plain number does not)
bpm_id = native("number",
                px=800, py=EY + 6 * EROW, pw=44, ph=NUMBOX_H,
                pres_x=8, pres_y=CTL_Y + 14, pres_w=44, pres_h=NUMBOX_H,
                minimum=40, maximum=240,
                hint="Tempo in BPM (40–240). Controls 16th-note clock.",
                numinlets=1, numoutlets=1)

# RUN label
native("comment",
       px=EX, py=EY, pw=40, ph=12,
       pres_x=62, pres_y=CTL_Y, pres_w=40, pres_h=12,
       text="RUN", fontsize=9.0, justification=2,
       numinlets=1, numoutlets=0)

# RUN toggle — starts/stops the metro clock
run_toggle_id = native("live.toggle",
                       px=800, py=EY + 7 * EROW, pw=22, ph=22,
                       pres_x=70, pres_y=CTL_Y + 14, pres_w=22, pres_h=22,
                       varname="run",
                       hint="Start / stop the sequencer clock",
                       numinlets=2, numoutlets=1)

# AUDIO label
native("comment",
       px=EX, py=EY, pw=50, ph=12,
       pres_x=MUTE_X, pres_y=CTL_Y, pres_w=50, pres_h=12,
       text="AUDIO", fontsize=9.0, justification=2,
       numinlets=1, numoutlets=0)

# ezdac~ — speaker icon; click to start/stop audio output
ezdac_id = typed("ezdac~",
                 px=EX, py=EY + 6 * EROW, pw=44, ph=44,
                 pres_x=MUTE_X, pres_y=CTL_Y + 14,
                 pres_w=44, pres_h=44,
                 numinlets=2, numoutlets=0)

# ─── Engine Layer (patching only) ────────────────────────────────────────────

# js engine — the sequencer brain
js_id = typed("js engine.js",
              px=EX, py=EY + 2 * EROW, pw=120, ph=22,
              numinlets=1, numoutlets=5)

# metro fires bangs at the 16th-note interval derived from BPM
#   Inlet 0 = on/off (from RUN toggle)
#   Inlet 1 = interval in ms (from expr 15000/$f1)
metro_id = typed("metro",
                 px=EX + ECOL, py=EY + 3 * EROW, pw=60, ph=22,
                 numinlets=2, numoutlets=1)

# BPM → interval converter: 15000 / BPM = 16th-note duration in ms
#   120 BPM → 125 ms  |  140 BPM → 107 ms  |  90 BPM → 167 ms
expr_id = typed("expr 15000.0 / $f1",
                px=EX + ECOL, py=EY + 2 * EROW, pw=140, ph=22,
                numinlets=1, numoutlets=1)

# Default BPM on load — sends 125 ms (= 120 BPM) to metro before numbox fires
msg_bpm_default_id = msg("125",
                         px=EX + ECOL + 150, py=EY + 3 * EROW, pw=50, ph=22)

# Also initialise the BPM number box display to 120 on load
msg_bpm_display_id = msg("120",
                         px=EX + ECOL + 210, py=EY + 3 * EROW, pw=50, ph=22)

# MIDI routing: js outlet 0 → unpack → route by note number → sfplay~ triggers
# unpack i i splits the [note velocity] list from js outlet 0
unpack_id = typed("unpack i i",
                  px=EX, py=EY + 3 * EROW, pw=80, ph=22,
                  numinlets=1, numoutlets=2)

# route 36 37 38... : 8 outlets (one per track), plus unmatched outlet at [8]
route_notes = " ".join(str(BASE_NOTE + i) for i in range(8))
route_id    = typed(f"route {route_notes}",
                    px=EX, py=EY + 4 * EROW, pw=200, ph=22,
                    numinlets=1, numoutlets=9)

# Grid input: matrixctrl → prepend grid → js
prepend_id = typed("prepend grid",
                   px=EX + 2 * ECOL, py=EY + 3 * EROW, pw=90, ph=22,
                   numinlets=2, numoutlets=1)

# Init: loadbang → getFullState → js (also seeds BPM display and metro interval)
loadbang_id = typed("loadbang",
                    px=EX + 3 * ECOL, py=EY + 2 * EROW, pw=70, ph=22,
                    numinlets=0, numoutlets=1)
msg_init_id = msg("getFullState",
                  px=EX + 3 * ECOL, py=EY + 3 * EROW, pw=90, ph=22)

# Playhead strip routing: js outlet 1 → route 0 → "$1 0 1" → playhead matrixctrl
# js sends [trackIdx stepIdx] for each track; we visualize track 0's position
route_ph_id = typed("route 0",
                    px=EX + 2 * ECOL, py=EY + 4 * EROW, pw=60, ph=22,
                    numinlets=1, numoutlets=2)
msg_ph_id   = msg("$1 0 1",
                  px=EX + 2 * ECOL, py=EY + 5 * EROW, pw=60, ph=22)

# ─── Per-Track Sample Engine ──────────────────────────────────────────────────
#
# Audio chain per track:
#
#   dropfile → prepend read → sfplay~ 2
#   route[i] → msg "1"     → sfplay~ 2
#
#   sfplay~ out0 (L) ──┐
#                      +~ → *~ 0.125 (L amp) → ezdac~ inlet 0
#   sfplay~ out1 (R) ──┘
#                        → *~ 0.125 (R amp) → ezdac~ inlet 1
#
#   pan flonum → expr (1.0 - pan) * 0.125 → L *~ inlet 1 (overrides default gain)
#             → expr (1.0 + pan) * 0.125 → R *~ inlet 1
#
# Result:
#   pan =  0  → L = 0.125, R = 0.125  (centred; same level as before)
#   pan = -1  → L = 0.250, R = 0.000  (hard left)
#   pan = +1  → L = 0.000, R = 0.250  (hard right)
#
# Max automatically sums multiple signal connections to the same ezdac~ inlet.

sfplay_ids = []

for i in range(8):
    track_x = EX + 4 * ECOL + i * 160
    track_y = EY

    # sfplay~ 2 = stereo one-shot player
    sfplay_id = typed("sfplay~ 2",
                      px=track_x, py=track_y + EROW, pw=80, ph=22,
                      numinlets=1, numoutlets=3)   # L, R, done-bang
    sfplay_ids.append(sfplay_id)

    # Load chain: dropfile outputs path → prepend read → sfplay~ reads file
    prepend_read_id = typed("prepend read",
                            px=track_x, py=track_y, pw=90, ph=22,
                            numinlets=2, numoutlets=1)
    link(file_ids[i],     0, prepend_read_id, 0)
    link(prepend_read_id, 0, sfplay_id,       0)

    # Trigger chain: route outlet i → integer 1 → sfplay~ (play)
    start_msg_id = msg("1",
                       px=track_x, py=track_y + 2 * EROW, pw=40, ph=22)
    link(route_id,     i, start_msg_id, 0)
    link(start_msg_id, 0, sfplay_id,   0)

    # Sum L + R to mono (works for both mono and stereo source files)
    sum_id = typed("+~",
                   px=track_x, py=track_y + 3 * EROW, pw=40, ph=22,
                   numinlets=2, numoutlets=1)
    link(sfplay_id, 0, sum_id, 0)   # sfplay~ L → +~ in0
    link(sfplay_id, 1, sum_id, 1)   # sfplay~ R → +~ in1

    # L pan multiplier — default 0.125 (centre), overridden by pan expr
    amp_l_id = typed("*~ 0.125",
                     px=track_x, py=track_y + 4 * EROW, pw=70, ph=22,
                     numinlets=2, numoutlets=1)
    link(sum_id,   0, amp_l_id, 0)
    link(amp_l_id, 0, ezdac_id, 0)

    # R pan multiplier — default 0.125 (centre), overridden by pan expr
    amp_r_id = typed("*~ 0.125",
                     px=track_x + 80, py=track_y + 4 * EROW, pw=70, ph=22,
                     numinlets=2, numoutlets=1)
    link(sum_id,   0, amp_r_id, 0)
    link(amp_r_id, 0, ezdac_id, 1)

    # Pan expressions: compute L and R gain from pan flonum value
    #   L = (1 - pan) × 0.125
    #   R = (1 + pan) × 0.125
    expr_l_id = typed("expr (1.0 - $f1) * 0.125",
                      px=track_x, py=track_y + 5 * EROW, pw=160, ph=22,
                      numinlets=1, numoutlets=1)
    expr_r_id = typed("expr (1.0 + $f1) * 0.125",
                      px=track_x + 80, py=track_y + 5 * EROW, pw=160, ph=22,
                      numinlets=1, numoutlets=1)

    link(pan_ids[i], 0, expr_l_id, 0)   # pan → L expr
    link(pan_ids[i], 0, expr_r_id, 0)   # pan → R expr
    link(expr_l_id,  0, amp_l_id,  1)   # L gain → *~ multiplier inlet
    link(expr_r_id,  0, amp_r_id,  1)   # R gain → *~ multiplier inlet

# ─── Track Length / Mute → js ────────────────────────────────────────────────

for i in range(8):
    ctrl_x = EX + 4 * ECOL + i * 160

    len_msg_id = msg(f"setTrackLength {i} $1",
                     px=ctrl_x, py=EY + 6 * EROW, pw=130, ph=22)
    link(len_ids[i], 0, len_msg_id, 0)
    link(len_msg_id, 0, js_id,      0)

    mute_msg_id = msg(f"setTrackMute {i} $1",
                      px=ctrl_x, py=EY + 7 * EROW, pw=130, ph=22)
    link(mute_ids[i], 0, mute_msg_id, 0)
    link(mute_msg_id, 0, js_id,       0)

# ─── Main Signal Chain Connections ───────────────────────────────────────────

# Clock chain
link(bpm_id,             0, expr_id,            0)   # BPM → interval converter
link(expr_id,            0, metro_id,            1)   # interval (ms) → metro
link(run_toggle_id,      0, metro_id,            0)   # RUN → metro on/off
link(loadbang_id,        0, msg_bpm_default_id,  0)   # load → default interval (125 ms)
link(msg_bpm_default_id, 0, metro_id,            1)   # → metro (sets interval before numbox fires)
link(loadbang_id,        0, msg_bpm_display_id,  0)   # load → initialise numbox display to 120
link(msg_bpm_display_id, 0, bpm_id,              0)   # → number box
link(metro_id,           0, js_id,               0)   # metro bang → js tick

# Note routing: js outlet 0 → unpack → route by note number
link(js_id,    0, unpack_id,  0)
link(unpack_id, 0, route_id,  0)   # note goes to inlet 0 (fires second in unpack)

# Step grid ↔ js
link(grid_id,    0, prepend_id, 0)
link(prepend_id, 0, js_id,      0)

# Init on load
link(loadbang_id, 0, msg_init_id, 0)
link(msg_init_id, 0, js_id,       0)

# Full state restore → matrixctrl (outlet 3 sends [col row val] directly)
link(js_id, 3, grid_id, 0)

# Playhead strip
link(js_id,       1, route_ph_id, 0)
link(route_ph_id, 0, msg_ph_id,   0)
link(msg_ph_id,   0, ph_id,       0)

# ─── Assemble and Write ───────────────────────────────────────────────────────

patch = {
    "patcher": {
        "fileversion": 1,
        "appversion": {
            "major": 8, "minor": 6, "revision": 0,
            "architecture": "x64", "modernui": 1
        },
        # No classnamespace = standalone Max patch.
        # For M4L instrument: set to "dsp.synth" and replace ezdac~ with out~ 1 2.
        "rect": [50.0, 50.0, 1800.0, 800.0],
        "bglocked": 0,
        "openinpresentation": 1,
        "default_fontsize": 12.0,
        "default_fontface": 0,
        "default_fontname": "Arial",
        "gridonopen": 1,
        "gridsize":   [15.0, 15.0],
        "gridsnaponopen":    1,
        "objectsnaponopen":  1,
        "statusbarvisible":  2,
        "toolbarvisible":    1,
        "lefttoolbarpinned": 0,
        "toptoolbarpinned":  0,
        "righttoolbarpinned": 0,
        "bottomtoolbarpinned": 0,
        "tallnewobj":       0,
        "boxanimationtime": 200,
        "legacycolorset":   0,
        "linkvisvervis":    0,
        "boxes":            boxes,
        "lines":            lines,
        "parameters":       {},
        "dependency_cache": [],
        "autosave":         0
    }
}

output_path = "polyrhythm-sequencer.maxpat"
with open(output_path, "w") as f:
    json.dump(patch, f, indent=2)

print(f"Generated: {output_path}")
print(f"  Objects:           {len(boxes)}")
print(f"  Connections:       {len(lines)}")
print(f"  Presentation size: {TOTAL_W} × {TOTAL_H} px")
print()
print("Patch layout:")
print("  Grid:  16 steps × 8 tracks  (matrixctrl)")
print("  Cols:  LEN | MUTE | PAN | FILE  per track")
print("  BPM:   plain number box, 40–240 (no M4L range cap)")
print()
print("Signal chain:")
print("  number(BPM) → expr(15000/BPM) → metro ← live.toggle(RUN)")
print("  metro → js engine.js → unpack → route[36-43] → msg '1' → sfplay~[0-7]")
print("  sfplay~.L + sfplay~.R → +~ (mono sum)")
print("     → *~(L amp) → ezdac~ in0   ← expr (1-pan)×0.125")
print("     → *~(R amp) → ezdac~ in1   ← expr (1+pan)×0.125")
print("  flonum(PAN -1..1) per track controls L/R gain split")
print()
print("Loading samples:")
print("  Drag audio files directly onto FILE widgets, or click to browse.")
print("  The widget displays the loaded filename.")

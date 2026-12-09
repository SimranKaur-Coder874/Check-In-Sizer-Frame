"""
Check-In Sizer Frame
====================
A standalone Pygame desktop application that simulates an airline baggage
check-in sizer gauge.  Adjust bag dimensions with sliders or preset buttons,
see a live 3-D wireframe of the bag inside the sizer frame, and export a log.

Requirements: Python 3.8+, pygame
"""

import pygame
import math
import datetime
import os

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
WINDOW_W, WINDOW_H = 1100, 720
FPS = 60
TITLE = "Check-In Sizer Frame"

# Sizer frame limits (cm) — typical airline carry-on gauge
FRAME_MAX_L = 56   # length
FRAME_MAX_W = 45   # width
FRAME_MAX_H = 25   # height

# Dimension slider ranges (cm)
DIM_MIN = 5
DIM_MAX_L = 80
DIM_MAX_W = 70
DIM_MAX_H = 50

# Colour palette
C_BG        = (18,  22,  34)
C_PANEL     = (28,  34,  52)
C_BORDER    = (55,  70, 110)
C_ACCENT    = (72, 140, 220)
C_PASS      = (60, 200, 100)
C_FAIL      = (220,  65,  65)
C_WHITE     = (240, 245, 255)
C_MUTED     = (140, 155, 185)
C_SLIDER_BG = (45,  52,  78)
C_SLIDER_FG = (72, 140, 220)
C_FRAME_BOX = (200, 170,  60)   # sizer frame colour (gold)
C_BAG_PASS  = ( 60, 200, 100)
C_BAG_FAIL  = (220,  65,  65)
C_SHADOW    = ( 10,  12,  20)

# Preset bag sizes (name, L, W, H) in cm
PRESETS = [
    ("Cabin S",  40, 30, 15),
    ("Cabin M",  50, 38, 20),
    ("Cabin L",  55, 43, 24),
    ("Oversized",62, 50, 30),
    ("Backpack", 45, 28, 18),
]

LOG_FILE = "sizer_log.txt"

# ---------------------------------------------------------------------------
# Utility helpers
# ---------------------------------------------------------------------------

def lerp(a, b, t):
    return a + (b - a) * t


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def draw_rounded_rect(surface, colour, rect, radius=10, border=0, border_colour=None):
    pygame.draw.rect(surface, colour, rect, border_radius=radius)
    if border and border_colour:
        pygame.draw.rect(surface, border_colour, rect, border, border_radius=radius)


# ---------------------------------------------------------------------------
# Slider widget
# ---------------------------------------------------------------------------

class Slider:
    HEIGHT = 18
    KNOB_R = 11

    def __init__(self, x, y, w, label, lo, hi, initial, unit="cm"):
        self.rect  = pygame.Rect(x, y, w, self.HEIGHT)
        self.label = label
        self.lo    = lo
        self.hi    = hi
        self.value = float(initial)
        self.unit  = unit
        self._dragging = False

    @property
    def normalised(self):
        return (self.value - self.lo) / (self.hi - self.lo)

    @normalised.setter
    def normalised(self, t):
        self.value = self.lo + clamp(t, 0, 1) * (self.hi - self.lo)

    def knob_x(self):
        return int(self.rect.x + self.normalised * self.rect.w)

    def handle_event(self, event):
        kx = self.knob_x()
        ky = self.rect.centery
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            dx = event.pos[0] - kx
            dy = event.pos[1] - ky
            if dx * dx + dy * dy <= (self.KNOB_R + 4) ** 2:
                self._dragging = True
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self._dragging = False
        elif event.type == pygame.MOUSEMOTION and self._dragging:
            t = (event.pos[0] - self.rect.x) / self.rect.w
            self.normalised = t

    def set_value(self, v):
        self.value = clamp(float(v), self.lo, self.hi)

    def draw(self, surface, font_sm, font_md, limit):
        rx, ry, rw, rh = self.rect
        cy = ry + rh // 2

        # Track background
        track_rect = pygame.Rect(rx, cy - 4, rw, 8)
        draw_rounded_rect(surface, C_SLIDER_BG, track_rect, radius=4)

        # Filled portion
        filled_w = int(self.normalised * rw)
        over_limit = self.value > limit
        fill_col = C_FAIL if over_limit else C_SLIDER_FG
        if filled_w > 0:
            fill_rect = pygame.Rect(rx, cy - 4, filled_w, 8)
            draw_rounded_rect(surface, fill_col, fill_rect, radius=4)

        # Limit marker
        lim_x = rx + int(((limit - self.lo) / (self.hi - self.lo)) * rw)
        pygame.draw.line(surface, C_FRAME_BOX, (lim_x, cy - 10), (lim_x, cy + 10), 2)

        # Knob
        kx = self.knob_x()
        pygame.draw.circle(surface, C_SHADOW, (kx, cy), self.KNOB_R + 2)
        pygame.draw.circle(surface, fill_col, (kx, cy), self.KNOB_R)
        pygame.draw.circle(surface, C_WHITE, (kx, cy), self.KNOB_R - 4)

        # Label left
        lbl = font_sm.render(self.label, True, C_MUTED)
        surface.blit(lbl, (rx - lbl.get_width() - 10, cy - lbl.get_height() // 2))

        # Value right
        val_str = f"{self.value:.1f} {self.unit}"
        val_surf = font_md.render(val_str, True, fill_col if over_limit else C_WHITE)
        surface.blit(val_surf, (rx + rw + 12, cy - val_surf.get_height() // 2))


# ---------------------------------------------------------------------------
# Button widget
# ---------------------------------------------------------------------------

class Button:
    def __init__(self, x, y, w, h, text, colour=C_ACCENT, text_colour=C_WHITE):
        self.rect        = pygame.Rect(x, y, w, h)
        self.text        = text
        self.colour      = colour
        self.text_colour = text_colour
        self._hover      = False
        self._pressed    = False

    def handle_event(self, event):
        if event.type == pygame.MOUSEMOTION:
            self._hover = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self._pressed = True
                return True
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self._pressed = False
        return False

    def draw(self, surface, font):
        col = tuple(clamp(c + 30, 0, 255) for c in self.colour) if self._hover else self.colour
        col = tuple(clamp(c - 20, 0, 255) for c in col) if self._pressed else col
        draw_rounded_rect(surface, col, self.rect, radius=8,
                          border=2, border_colour=C_BORDER)
        txt = font.render(self.text, True, self.text_colour)
        surface.blit(txt, txt.get_rect(center=self.rect.center))


# ---------------------------------------------------------------------------
# 3-D wireframe drawing helpers (simple oblique projection)
# ---------------------------------------------------------------------------

def project(px, py, pz, ox, oy, scale):
    """Oblique cabinet projection."""
    angle = math.radians(30)
    sx = ox + px * scale - pz * scale * 0.5 * math.cos(angle)
    sy = oy - py * scale + pz * scale * 0.5 * math.sin(angle)
    return (int(sx), int(sy))


def build_box_edges(w, h, d):
    """Return list of (p1_idx, p2_idx) edges for a box of given dims."""
    # 8 corners: front face (z=0), back face (z=d)
    corners = [
        (0, 0, 0), (w, 0, 0), (w, h, 0), (0, h, 0),
        (0, 0, d), (w, 0, d), (w, h, d), (0, h, d),
    ]
    edges = [
        (0,1),(1,2),(2,3),(3,0),   # front face
        (4,5),(5,6),(6,7),(7,4),   # back face
        (0,4),(1,5),(2,6),(3,7),   # connecting edges
    ]
    return corners, edges


def draw_wireframe(surface, corners, edges, ox, oy, scale, colour, linewidth=2):
    pts = [project(c[0], c[1], c[2], ox, oy, scale) for c in corners]
    for i, j in edges:
        pygame.draw.line(surface, colour, pts[i], pts[j], linewidth)


# ---------------------------------------------------------------------------
# App state / export
# ---------------------------------------------------------------------------

def export_log(bag_l, bag_w, bag_h, fits):
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    result = "PASS ✓" if fits else "FAIL ✗"
    entry = (
        f"[{ts}]  L={bag_l:.1f}cm  W={bag_w:.1f}cm  H={bag_h:.1f}cm  "
        f"Frame({FRAME_MAX_L}×{FRAME_MAX_W}×{FRAME_MAX_H})  Result: {result}\n"
    )
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(entry)
    return entry.strip()


# ---------------------------------------------------------------------------
# Main application
# ---------------------------------------------------------------------------

def main():
    pygame.init()
    pygame.display.set_caption(TITLE)
    screen = pygame.display.set_mode((WINDOW_W, WINDOW_H), pygame.RESIZABLE)
    clock  = pygame.time.Clock()

    # Fonts
    font_lg = pygame.font.SysFont("segoeui", 26, bold=True)
    font_md = pygame.font.SysFont("segoeui", 18)
    font_sm = pygame.font.SysFont("segoeui", 14)
    font_xs = pygame.font.SysFont("segoeui", 12)

    # --- Layout constants ---
    CTRL_X   = 30       # left panel x
    CTRL_W   = 360      # left panel width
    VIS_X    = CTRL_X + CTRL_W + 30  # visualiser area x
    VIS_W    = WINDOW_W - VIS_X - 30
    VIS_H    = WINDOW_H - 60
    VIS_CY   = WINDOW_H // 2 + 20

    # --- Sliders ---
    SL_X  = CTRL_X + 55
    SL_W  = CTRL_W - 110
    SL_Y0 = 115

    slider_l = Slider(SL_X, SL_Y0,       SL_W, "L", DIM_MIN, DIM_MAX_L, 45)
    slider_w = Slider(SL_X, SL_Y0 + 60,  SL_W, "W", DIM_MIN, DIM_MAX_W, 35)
    slider_h = Slider(SL_X, SL_Y0 + 120, SL_W, "H", DIM_MIN, DIM_MAX_H, 20)
    sliders  = [slider_l, slider_w, slider_h]
    limits   = [FRAME_MAX_L, FRAME_MAX_W, FRAME_MAX_H]

    # --- Preset buttons ---
    PRESET_Y = SL_Y0 + 190
    preset_buttons = []
    px_start = CTRL_X
    p_bw = (CTRL_W) // len(PRESETS) - 4
    for i, (name, pl, pw, ph) in enumerate(PRESETS):
        bx = px_start + i * (p_bw + 4)
        preset_buttons.append((Button(bx, PRESET_Y, p_bw, 30, name,
                                      colour=(45, 60, 100)), pl, pw, ph))

    # --- Action buttons ---
    BTN_Y  = PRESET_Y + 55
    BTN_W  = 110
    BTN_GAP = 10
    total_bw = 3 * BTN_W + 2 * BTN_GAP
    BTN_X0 = CTRL_X + (CTRL_W - total_bw) // 2

    btn_reset  = Button(BTN_X0,                   BTN_Y, BTN_W, 38, "↺ Reset",
                        colour=(55, 70, 110))
    btn_test   = Button(BTN_X0 + BTN_W + BTN_GAP, BTN_Y, BTN_W, 38, "✦ Test Bag",
                        colour=(40, 100, 170))
    btn_export = Button(BTN_X0 + 2*(BTN_W+BTN_GAP), BTN_Y, BTN_W, 38, "⬇ Export",
                        colour=(55, 100, 70))

    # --- State ---
    test_active      = False
    fits             = False
    flash_timer      = 0        # frames to show flash
    status_message   = ""
    export_message   = ""
    export_msg_timer = 0
    anim_scale       = 0.0      # for bounce-in on test

    def do_test():
        nonlocal test_active, fits, flash_timer, anim_scale, status_message
        bag_l = slider_l.value
        bag_w = slider_w.value
        bag_h = slider_h.value
        fits = (bag_l <= FRAME_MAX_L and bag_w <= FRAME_MAX_W and bag_h <= FRAME_MAX_H)
        test_active = True
        flash_timer = 90
        anim_scale  = 0.0
        status_message = ""

    def do_reset():
        nonlocal test_active, status_message
        slider_l.set_value(45)
        slider_w.set_value(35)
        slider_h.set_value(20)
        test_active    = False
        status_message = ""

    def do_export():
        nonlocal export_message, export_msg_timer
        entry = export_log(slider_l.value, slider_w.value, slider_h.value,
                           slider_l.value <= FRAME_MAX_L and
                           slider_w.value <= FRAME_MAX_W and
                           slider_h.value <= FRAME_MAX_H)
        export_message   = f"Saved → {LOG_FILE}"
        export_msg_timer = 180

    # -----------------------------------------------------------------------
    # Game loop
    # -----------------------------------------------------------------------
    running = True
    while running:
        dt = clock.tick(FPS)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                running = False

            for sl in sliders:
                sl.handle_event(event)
                if sl._dragging:
                    test_active = False   # reset visual on drag

            for btn_obj, pl, pw, ph in preset_buttons:
                if btn_obj.handle_event(event):
                    slider_l.set_value(pl)
                    slider_w.set_value(pw)
                    slider_h.set_value(ph)
                    test_active = False

            if btn_reset.handle_event(event):
                do_reset()
            if btn_test.handle_event(event):
                do_test()
            if btn_export.handle_event(event):
                do_export()

        # Timers
        if flash_timer > 0:
            flash_timer -= 1
        if export_msg_timer > 0:
            export_msg_timer -= 1

        # Animate bag scale on test
        if test_active:
            anim_scale = min(1.0, anim_scale + 0.05)

        # ---- Draw --------------------------------------------------------
        screen.fill(C_BG)

        # --- Left panel background ---
        panel_rect = pygame.Rect(CTRL_X - 10, 10, CTRL_W + 20, WINDOW_H - 20)
        draw_rounded_rect(screen, C_PANEL, panel_rect, radius=14,
                          border=1, border_colour=C_BORDER)

        # Title
        title_surf = font_lg.render("✈  Check-In Sizer Frame", True, C_WHITE)
        screen.blit(title_surf, (CTRL_X, 24))

        subtitle = font_xs.render(
            f"Frame limits: {FRAME_MAX_L} × {FRAME_MAX_W} × {FRAME_MAX_H} cm", True, C_MUTED)
        screen.blit(subtitle, (CTRL_X, 56))

        # Dimension section label
        dim_lbl = font_sm.render("BAG DIMENSIONS", True, C_ACCENT)
        screen.blit(dim_lbl, (CTRL_X, 85))

        # Sliders
        for sl, lim in zip(sliders, limits):
            sl.draw(screen, font_sm, font_md, lim)

        # Preset section label
        pre_lbl = font_sm.render("PRESETS", True, C_ACCENT)
        screen.blit(pre_lbl, (CTRL_X, PRESET_Y - 20))
        for btn_obj, *_ in preset_buttons:
            btn_obj.draw(screen, font_xs)

        # Action buttons
        btn_reset.draw(screen, font_sm)
        btn_test.draw(screen, font_sm)
        btn_export.draw(screen, font_sm)

        # Export feedback
        if export_msg_timer > 0:
            alpha = min(255, export_msg_timer * 3)
            exp_surf = font_sm.render(export_message, True, C_PASS)
            screen.blit(exp_surf, (CTRL_X, BTN_Y + 50))

        # --- Result badge ---
        result_y = BTN_Y + 95
        bag_l = slider_l.value
        bag_w = slider_w.value
        bag_h = slider_h.value
        instant_fits = (bag_l <= FRAME_MAX_L and bag_w <= FRAME_MAX_W and bag_h <= FRAME_MAX_H)

        badge_col  = C_PASS if instant_fits else C_FAIL
        badge_text = "✓  FITS IN FRAME" if instant_fits else "✗  DOES NOT FIT"
        badge_rect = pygame.Rect(CTRL_X, result_y, CTRL_W, 44)
        draw_rounded_rect(screen, badge_col, badge_rect, radius=10,
                          border=2, border_colour=C_WHITE)
        badge_surf = font_md.render(badge_text, True, C_WHITE)
        screen.blit(badge_surf, badge_surf.get_rect(center=badge_rect.center))

        # Over-limit breakdown
        over_lines = []
        if bag_l > FRAME_MAX_L:
            over_lines.append(f"  Length  {bag_l:.1f} > {FRAME_MAX_L} cm  (+{bag_l-FRAME_MAX_L:.1f})")
        if bag_w > FRAME_MAX_W:
            over_lines.append(f"  Width   {bag_w:.1f} > {FRAME_MAX_W} cm  (+{bag_w-FRAME_MAX_W:.1f})")
        if bag_h > FRAME_MAX_H:
            over_lines.append(f"  Height  {bag_h:.1f} > {FRAME_MAX_H} cm  (+{bag_h-FRAME_MAX_H:.1f})")
        for i, ol in enumerate(over_lines):
            ol_surf = font_xs.render(ol, True, C_FAIL)
            screen.blit(ol_surf, (CTRL_X + 4, result_y + 52 + i * 16))

        # --- RIGHT PANEL: Visualiser ---
        vis_rect = pygame.Rect(VIS_X - 10, 10, VIS_W + 10, WINDOW_H - 20)
        draw_rounded_rect(screen, C_PANEL, vis_rect, radius=14,
                          border=1, border_colour=C_BORDER)

        vis_lbl = font_sm.render("3D VISUALISER", True, C_ACCENT)
        screen.blit(vis_lbl, (VIS_X + 10, 26))

        # Determine scale so the frame fits nicely
        VIS_CX   = VIS_X + VIS_W // 2
        VIS_CY   = WINDOW_H // 2 + 10
        max_dim  = max(FRAME_MAX_L, FRAME_MAX_W, FRAME_MAX_H)
        scale    = min(VIS_W, VIS_H - 80) / (max_dim * 2.2)

        # Origin shifted so box sits centred
        ox = VIS_CX - (FRAME_MAX_L / 2 - FRAME_MAX_H * 0.5 * math.cos(math.radians(30)) / 2) * scale
        oy = VIS_CY + (FRAME_MAX_W / 2) * scale

        # Draw sizer FRAME box (gold, dashed feel with thicker lines)
        fc, fe = build_box_edges(FRAME_MAX_L, FRAME_MAX_W, FRAME_MAX_H)
        draw_wireframe(screen, fc, fe, ox, oy, scale, C_FRAME_BOX, linewidth=3)

        # Frame label
        flabel = font_xs.render(
            f"Frame  {FRAME_MAX_L}×{FRAME_MAX_W}×{FRAME_MAX_H} cm", True, C_FRAME_BOX)
        fp0 = project(0, 0, 0, ox, oy, scale)
        screen.blit(flabel, (fp0[0], fp0[1] + 6))

        # Draw BAG box (animated scale on test, always visible at real size)
        draw_bag = True
        if test_active:
            sc = anim_scale
        else:
            sc = 1.0

        if draw_bag and sc > 0:
            bl = bag_l * sc
            bw = bag_w * sc
            bh = bag_h * sc
            bag_col = C_BAG_PASS if instant_fits else C_BAG_FAIL
            # Offset bag slightly so it appears centred inside frame
            boff_x = (FRAME_MAX_L - bl) / 2
            boff_y = (FRAME_MAX_W - bw) / 2
            boff_z = (FRAME_MAX_H - bh) / 2

            bc_raw, be = build_box_edges(bl, bw, bh)
            # Apply offset to each corner
            bc = [(x + boff_x, y + boff_y, z + boff_z) for (x, y, z) in bc_raw]
            draw_wireframe(screen, bc, be, ox, oy, scale, bag_col, linewidth=2)

            # Bag dimension annotation arrows
            arrow_col = (bag_col[0]//2 + 60, bag_col[1]//2 + 60, bag_col[2]//2 + 60)
            # Length annotation (top edge)
            tl = project(boff_x,          boff_y, boff_z, ox, oy, scale)
            tr = project(boff_x + bl,     boff_y, boff_z, ox, oy, scale)
            mid_top = ((tl[0]+tr[0])//2, min(tl[1], tr[1]) - 14)
            ann_l = font_xs.render(f"L {bag_l:.1f}", True, bag_col)
            screen.blit(ann_l, (mid_top[0] - ann_l.get_width()//2, mid_top[1]))

            # Width annotation (left edge going back)
            bl_pt  = project(boff_x, boff_y,       boff_z, ox, oy, scale)
            bl_bk  = project(boff_x, boff_y + bw,  boff_z, ox, oy, scale)
            mid_w  = ((bl_pt[0]+bl_bk[0])//2 - 44, (bl_pt[1]+bl_bk[1])//2)
            ann_w  = font_xs.render(f"W {bag_w:.1f}", True, bag_col)
            screen.blit(ann_w, mid_w)

            # Height annotation (vertical left edge)
            bot_l  = project(boff_x, boff_y + bw, boff_z, ox, oy, scale)
            top_l2 = project(boff_x, boff_y + bw, boff_z + bh, ox, oy, scale)

        # Flash overlay on test
        if flash_timer > 0 and test_active:
            alpha = int((flash_timer / 90) * 80)
            overlay = pygame.Surface((VIS_W + 10, WINDOW_H - 20), pygame.SRCALPHA)
            flash_col = (*( C_PASS if fits else C_FAIL), alpha)
            overlay.fill(flash_col)
            screen.blit(overlay, (VIS_X - 10, 10))

        # Big result text in visualiser
        if test_active:
            res_text   = "FITS ✓" if fits else "DOES NOT FIT ✗"
            res_colour = C_PASS if fits else C_FAIL
            res_surf   = font_lg.render(res_text, True, res_colour)
            rx2 = VIS_X + (VIS_W - res_surf.get_width()) // 2
            screen.blit(res_surf, (rx2, 36))

        # Ruler / legend at bottom of visualiser
        legend_y = WINDOW_H - 48
        legend_items = [
            (C_FRAME_BOX, f"Sizer Frame ({FRAME_MAX_L}×{FRAME_MAX_W}×{FRAME_MAX_H} cm)"),
            (C_BAG_PASS,  "Bag — PASS"),
            (C_BAG_FAIL,  "Bag — FAIL"),
        ]
        lx = VIS_X + 10
        for lc, lt in legend_items:
            pygame.draw.rect(screen, lc, (lx, legend_y + 4, 16, 10))
            lt_s = font_xs.render(lt, True, C_MUTED)
            screen.blit(lt_s, (lx + 20, legend_y))
            lx += lt_s.get_width() + 44

        # Dimension readout strip
        readout_y = WINDOW_H - 80
        readout_txt = (f"Bag:  L {bag_l:.1f}  ×  W {bag_w:.1f}  ×  H {bag_h:.1f} cm    "
                       f"Volume: {bag_l*bag_w*bag_h/1000:.1f} L")
        ro_surf = font_sm.render(readout_txt, True, C_MUTED)
        screen.blit(ro_surf, (VIS_X + (VIS_W - ro_surf.get_width()) // 2, readout_y))

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()

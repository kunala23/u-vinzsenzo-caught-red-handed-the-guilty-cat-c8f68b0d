#!/usr/bin/env python3
"""Caught Red-Handed: The Guilty Cat.

A stdlib-only procedural cartoon.  The scene is rasterised at twice the
final resolution with simple scanline shapes, box-downsampled for smooth
edges, and written as a 1024x1024 PNG with a hand-rolled encoder.
No image assets, no fonts, no third-party packages: every shape below is
drawn from coordinates so the output is byte-for-byte deterministic.
"""

import binascii
import math
import os
import struct
import zlib

W = 1024
H = 1024
SS = 2                      # supersampling factor
RW = W * SS
RH = H * SS

# Palette -----------------------------------------------------------------
INK = (74, 40, 26)          # warm dark brown outline
WALL_TOP = (255, 240, 210)
WALL_BOT = (252, 214, 164)
LIGHT = (255, 247, 220)
TABLE = (178, 112, 63)
TABLE_DARK = (146, 86, 46)
TABLE_EDGE = (199, 133, 78)
SHADOW = (150, 90, 50)
CAT = (244, 145, 52)        # orange tabby
CAT_DARK = (205, 102, 32)
CAT_CREAM = (255, 231, 196)
PINK = (244, 130, 145)
PINK_DARK = (214, 92, 112)
EYE_WHITE = (255, 253, 248)
PUPIL = (38, 26, 22)
COFFEE = (74, 38, 20)
COFFEE_LIGHT = (122, 72, 38)
MUG = (214, 48, 49)         # loud red mug, easy to spot
MUG_DARK = (168, 32, 38)
MUG_CREAM = (255, 241, 220)
TEAL = (38, 140, 140)
GOLD = (250, 196, 58)
SWEAT = (96, 184, 232)
SWEAT_LIGHT = (196, 234, 252)


class Canvas:
    """An RGB framebuffer with scanline shape primitives (SS space)."""

    def __init__(self):
        self.px = bytearray(RW * RH * 3)

    def span(self, y, x0, x1, colour):
        if y < 0 or y >= RH:
            return
        x0 = max(0, int(x0))
        x1 = min(RW - 1, int(x1))
        if x1 < x0:
            return
        row = y * RW * 3
        self.px[row + x0 * 3: row + (x1 + 1) * 3] = bytes(colour) * (x1 - x0 + 1)

    def rect(self, x, y, w, h, colour):
        for yy in range(int(y * SS), int((y + h) * SS)):
            self.span(yy, x * SS, (x + w) * SS - 1, colour)

    def ellipse(self, cx, cy, rx, ry, colour):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            self.span(yy, cx - dx, cx + dx, colour)

    def ring(self, cx, cy, rx, ry, width, colour):
        """Ellipse outline of the given width, drawn as side spans."""
        cx, cy = cx * SS, cy * SS
        rx, ry, width = rx * SS, ry * SS, width * SS
        irx, iry = max(1.0, rx - width), max(1.0, ry - width)
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            ti = (yy - cy) / iry
            if abs(ti) >= 1:
                self.span(yy, cx - dx, cx + dx, colour)
            else:
                di = irx * math.sqrt(1.0 - ti * ti)
                self.span(yy, cx - dx, cx - di, colour)
                self.span(yy, cx + di, cx + dx, colour)

    def polygon(self, points, colour):
        pts = [(x * SS, y * SS) for x, y in points]
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                if (y0 <= yy < y1) or (y1 <= yy < y0):
                    nodes.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(yy, nodes[i], nodes[i + 1], colour)

    def disc(self, cx, cy, r, colour):
        self.ellipse(cx, cy, r, r, colour)

    def line(self, x0, y0, x1, y1, width, colour):
        """Thick round-capped line, stamped with discs along its length."""
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(dist / max(2.0, width / 3.0)))
        for i in range(steps + 1):
            t = i / steps
            self.disc(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                      width / 2.0, colour)

    def polyline(self, points, width, colour):
        for i in range(len(points) - 1):
            self.line(points[i][0], points[i][1],
                      points[i + 1][0], points[i + 1][1], width, colour)

    def arc(self, cx, cy, rx, ry, a0, a1, width, colour, tilt=0.0):
        """Elliptical arc (degrees), optionally tilted, stamped discs."""
        steps = max(8, int(abs(a1 - a0) / 3))
        ct, st = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            ex, ey = rx * math.cos(a), ry * math.sin(a)
            self.disc(cx + ex * ct - ey * st, cy + ex * st + ey * ct,
                      width / 2.0, colour)

    def outlined_ellipse(self, cx, cy, rx, ry, fill, width=7, outline=INK):
        self.ellipse(cx, cy, rx + width / 2, ry + width / 2, outline)
        self.ellipse(cx, cy, rx - width / 2, ry - width / 2, fill)

    def outlined_polygon(self, points, fill, width=7, outline=INK):
        self.polygon(points, fill)
        self.polyline(points + [points[0]], width, outline)

    def downsample(self):
        """Box-filter the supersampled buffer down to W x H."""
        out = bytearray(W * H * 3)
        src = self.px
        stride = RW * 3
        for y in range(H):
            r0 = (2 * y) * stride
            r1 = r0 + stride
            dst = y * W * 3
            for x in range(W):
                s = x * 6
                d = dst + x * 3
                out[d] = (src[r0 + s] + src[r0 + s + 3] +
                          src[r1 + s] + src[r1 + s + 3]) >> 2
                out[d + 1] = (src[r0 + s + 1] + src[r0 + s + 4] +
                              src[r1 + s + 1] + src[r1 + s + 4]) >> 2
                out[d + 2] = (src[r0 + s + 2] + src[r0 + s + 5] +
                              src[r1 + s + 2] + src[r1 + s + 5]) >> 2
        return bytes(out)


def write_png(path, rgb):
    """Minimal deterministic PNG encoder (filter 0, one IDAT)."""
    raw = bytearray()
    row = W * 3
    for y in range(H):
        raw.append(0)
        raw.extend(rgb[y * row:(y + 1) * row])

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", binascii.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)



# Scene pieces ------------------------------------------------------------

def paw_print(cv, cx, cy, scale, colour):
    """A little coffee paw print: one pad and three toes."""
    cv.ellipse(cx, cy, 17 * scale, 13 * scale, colour)
    for dx, dy in ((-19, -14), (0, -20), (19, -14)):
        cv.ellipse(cx + dx * scale, cy + dy * scale,
                   8 * scale, 10 * scale, colour)


def draw_room(cv):
    # Warm wall, gentle vertical gradient in strips.
    for y in range(0, 700, 10):
        t = y / 700.0
        colour = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                       for i in range(3))
        cv.rect(0, y, W, 10, colour)
    # A shaft of window light falling across the wall and table.
    cv.polygon([(640, 0), (900, 0), (760, 700), (470, 700)], LIGHT)
    # Crooked picture frame, knocked askew in the commotion.
    cv.outlined_polygon([(742, 84), (952, 58), (972, 252), (762, 278)],
                        TEAL, width=8)
    cv.polygon([(766, 108), (930, 86), (946, 232), (782, 254)], MUG_CREAM)
    # The fish in the picture looks just as startled.
    cv.ellipse(856, 172, 58, 30, CAT)
    cv.polygon([(902, 172), (938, 140), (938, 204)], CAT_DARK)
    cv.disc(828, 162, 8, EYE_WHITE)
    cv.disc(830, 162, 4, PUPIL)
    # Table: back edge, top surface, plank seams and grain.
    cv.rect(0, 682, W, 20, TABLE_EDGE)
    cv.rect(0, 702, W, H - 702, TABLE)
    cv.line(0, 682, W, 682, 6, INK)
    for y in (790, 878, 966):
        cv.line(0, y, W, y, 4, TABLE_DARK)
    for x, y, ln in ((90, 742, 150), (700, 742, 120), (150, 928, 170),
                     (820, 928, 130), (60, 1000, 200)):
        cv.line(x, y, x + ln, y, 4, TABLE_DARK)
    # Soft shadows grounding cat and mug.
    cv.ellipse(400, 896, 305, 52, SHADOW)
    cv.ellipse(822, 848, 185, 40, SHADOW)


def draw_spill(cv):
    # The puddle: overlapping blobs so its edge looks poured, not drawn.
    for cx, cy, rx, ry in ((800, 838, 185, 52), (680, 852, 110, 40),
                           (905, 812, 95, 36), (760, 884, 140, 38),
                           (615, 838, 58, 26)):
        cv.ellipse(cx, cy, rx, ry, COFFEE)
    # Glossy highlights on the coffee surface.
    cv.arc(790, 832, 130, 34, 195, 320, 9, COFFEE_LIGHT)
    cv.arc(700, 862, 70, 20, 200, 300, 7, COFFEE_LIGHT)
    # A drip escaping over the front edge of the table.
    cv.polygon([(742, 896), (778, 896), (770, 982), (750, 982)], COFFEE)
    cv.ellipse(760, 992, 15, 20, COFFEE)
    cv.disc(754, 984, 4, COFFEE_LIGHT)
    # Splash droplets flung from the mug's mouth.
    for cx, cy, r in ((648, 748, 11), (618, 792, 8), (664, 706, 7),
                      (700, 668, 6), (596, 748, 6), (958, 742, 8),
                      (972, 796, 6)):
        cv.disc(cx, cy, r, COFFEE)
    # The damning trail: coffee paw prints walking away from the puddle,
    # straight to the cat that "had nothing to do with it".
    paw_print(cv, 648, 918, 1.0, COFFEE)
    paw_print(cv, 562, 962, 0.92, COFFEE)
    paw_print(cv, 472, 956, 0.85, COFFEE)


def draw_saucer(cv):
    # Curved shards of the saucer that did not survive: arc segments with
    # a teal rim line, so they read as broken ceramic, not paper.
    def shard(cx, cy, rx, ry, a0, a1):
        pts = [(cx + rx * math.cos(math.radians(a)),
                cy + ry * math.sin(math.radians(a)))
               for a in range(a0, a1 + 1, 12)]
        cv.outlined_polygon(pts + [(cx, cy)], MUG_CREAM, width=6)
        cv.arc(cx, cy, rx - 13, ry - 8, a0 + 8, a1 - 8, 6, TEAL)

    shard(690, 934, 72, 34, 15, 175)
    shard(906, 926, 66, 32, 5, 165)
    shard(798, 954, 38, 20, 20, 170)



def draw_cat_body(cv):
    # Puffed tail, bottle-brush thick, curling up behind the body.
    tail = [(268, 848), (168, 792), (122, 660), (132, 512), (196, 408)]
    cv.polyline(tail, 116, INK)
    cv.polyline(tail, 100, CAT)
    # Spiky tufts along the tail's outer edge.
    for x, y, dx, dy in ((112, 700, -52, 10), (104, 590, -56, -6),
                         (118, 486, -48, -26), (158, 402, -34, -42)):
        cv.polygon([(x, y - 34), (x + dx, y + dy), (x + 16, y + 36)], CAT)
    # Tail stripes and a cream tip.
    for x, y in ((140, 640), (146, 540), (176, 452)):
        cv.line(x - 34, y + 18, x + 40, y - 22, 17, CAT_DARK)
    cv.disc(196, 408, 42, CAT_CREAM)
    # Sitting body: one big pear, haunches either side, cream belly.
    cv.outlined_ellipse(400, 700, 238, 238, CAT, width=8)
    cv.outlined_ellipse(232, 828, 104, 88, CAT, width=7)
    cv.outlined_ellipse(566, 828, 104, 88, CAT, width=7)
    cv.ellipse(400, 756, 138, 168, CAT_CREAM)
    # Body stripes peeking around the belly.
    for x, y, dx in ((212, 640, 46), (202, 716, 52), (588, 640, -46),
                     (598, 716, -52)):
        cv.line(x, y, x + dx, y + 22, 16, CAT_DARK)
    # A coffee splat on the belly, just to remove all doubt.
    cv.ellipse(492, 806, 30, 20, COFFEE)
    cv.disc(522, 782, 9, COFFEE)
    cv.disc(466, 836, 7, COFFEE)
    # Planted front leg and paw, standing in the evidence.
    cv.outlined_ellipse(322, 812, 56, 112, CAT, width=7)
    cv.outlined_ellipse(322, 916, 80, 40, CAT_CREAM, width=7)
    for dx in (-30, 0, 30):
        cv.line(322 + dx, 894, 322 + dx, 922, 5, INK)
    cv.ellipse(366, 922, 30, 17, COFFEE)       # coffee-soaked paw edge
    cv.disc(392, 946, 8, COFFEE)


def draw_raised_paw(cv):
    # The denial paw: raised mid-protest, pad out, "wasn't me".
    cv.line(536, 668, 648, 548, 92, INK)
    cv.line(536, 668, 648, 548, 78, CAT)
    cv.line(566, 624, 612, 580, 15, CAT_DARK)  # arm stripe
    cv.outlined_ellipse(668, 512, 64, 76, CAT_CREAM, width=7)
    # Toe beans and main pad, pink and emphatic.
    cv.ellipse(668, 540, 30, 24, PINK)
    for dx, dy in ((-38, -34), (-13, -48), (14, -48), (39, -32)):
        cv.ellipse(668 + dx, 512 + dy, 13, 17, PINK)
    # One incriminating droplet still clinging to the paw.
    cv.ellipse(716, 566, 10, 15, COFFEE)
    cv.disc(712, 558, 3, COFFEE_LIGHT)


def draw_cat_head(cv):
    # Ears flattened sideways in alarm, drawn before the head.
    cv.outlined_polygon([(238, 262), (66, 196), (92, 352), (214, 384)],
                        CAT, width=8)
    cv.polygon([(216, 284), (118, 240), (132, 332), (206, 354)], PINK)
    cv.outlined_polygon([(562, 262), (728, 192), (706, 352), (586, 384)],
                        CAT, width=8)
    cv.polygon([(584, 284), (678, 238), (666, 332), (594, 354)], PINK)
    # Head.
    cv.outlined_ellipse(400, 368, 248, 220, CAT, width=8)
    # Forehead tabby stripes.
    for dx in (-72, 0, 72):
        cv.line(400 + dx, 168, 400 + dx * 0.82, 226, 17, CAT_DARK)
    # Cheek stripes.
    cv.line(176, 420, 238, 438, 14, CAT_DARK)
    cv.line(182, 472, 240, 480, 14, CAT_DARK)
    cv.line(624, 420, 562, 438, 14, CAT_DARK)
    cv.line(618, 472, 560, 480, 14, CAT_DARK)
    # Cream muzzle.
    cv.ellipse(348, 492, 86, 62, CAT_CREAM)
    cv.ellipse(452, 492, 86, 62, CAT_CREAM)
    cv.ellipse(400, 462, 62, 48, CAT_CREAM)
    # Worried brows, inner ends hoisted high.
    cv.line(232, 292, 356, 240, 20, INK)
    cv.line(568, 292, 444, 240, 20, INK)
    # Huge eyes, pupils dragged hard sideways toward the mug.
    for cx in (302, 498):
        cv.outlined_ellipse(cx, 362, 64, 76, EYE_WHITE, width=7)
        cv.ellipse(cx + 36, 370, 27, 40, PUPIL)
        cv.disc(cx + 46, 350, 10, EYE_WHITE)
        cv.disc(cx + 24, 392, 5, EYE_WHITE)
        # Heavy lower lid: the look of a cat composing an alibi.
        cv.arc(cx, 362, 58, 70, 35, 145, 7, INK)
    # Nose and a tight, flat, definitely-innocent mouth.
    cv.outlined_polygon([(374, 452), (426, 452), (400, 484)], PINK,
                        width=6, outline=PINK_DARK)
    cv.line(400, 484, 400, 498, 6, INK)
    # Not a smile: a flat, wobbly line, pressed shut over the truth.
    cv.polyline([(344, 512), (372, 502), (400, 510), (428, 500),
                 (456, 510)], 8, INK)
    # Whiskers, one bent from the struggle, one dripping coffee.
    for x0, y0, x1, y1 in ((300, 478, 158, 452), (298, 502, 164, 510),
                           (304, 526, 188, 564), (500, 478, 642, 452),
                           (502, 502, 636, 510), (496, 526, 612, 564)):
        cv.line(x0, y0, x1, y1, 6, INK)
    cv.polyline([(500, 478), (586, 458), (640, 486)], 6, INK)
    cv.ellipse(640, 500, 8, 13, COFFEE)


def draw_halo_and_sweat(cv):
    # A halo, worn at a hopeful angle.  Nobody is fooled.
    cv.arc(400, 104, 128, 30, 0, 360, 26, INK, tilt=-9)
    cv.arc(400, 104, 128, 30, 0, 360, 17, GOLD, tilt=-9)
    cv.arc(400, 104, 128, 30, 200, 320, 6, MUG_CREAM, tilt=-9)
    # Sweat drops flying off in three directions.
    for cx, cy, s in ((150, 150, 1.15), (664, 138, 1.0), (596, 66, 0.8)):
        cv.polygon([(cx, cy - 42 * s), (cx - 24 * s, cy + 16 * s),
                    (cx + 24 * s, cy + 16 * s)], SWEAT)
        cv.ellipse(cx, cy + 14 * s, 24 * s, 22 * s, SWEAT)
        cv.disc(cx - 8 * s, cy + 6 * s, 6 * s, SWEAT_LIGHT)
    # Shiver marks beside the cheeks.
    for x, y in ((128, 430), (672, 430)):
        cv.polyline([(x, y - 44), (x - 18, y - 14), (x, y + 16),
                     (x - 18, y + 46)], 8, TEAL)



def draw_mug(cv):
    # Handle looped over the top, dark underlay first for the outline.
    cv.arc(848, 648, 76, 54, 180, 378, 34, INK)
    cv.arc(848, 648, 76, 54, 180, 378, 23, MUG)
    # Body: a cylinder lying on its side, mouth toward the cat.
    body = [(716, 664), (892, 618), (936, 776), (760, 824)]
    cv.outlined_polygon(body, MUG, width=8)
    # Cream band and a white paw-print emblem on the mug's flank.
    cv.polygon([(768, 652), (804, 642), (840, 798), (804, 808)], MUG_CREAM)
    paw_print(cv, 882, 716, 0.8, MUG_CREAM)
    # Shading along the underside and a highlight along the top.
    cv.polyline([(760, 824), (936, 776)], 16, MUG_DARK)
    cv.polyline([(726, 682), (884, 638)], 12, (240, 110, 105))
    # The mouth: cream rim, dark coffee still inside, tilted ellipse.
    cv.outlined_ellipse(738, 744, 42, 84, MUG_CREAM, width=7)
    cv.ellipse(734, 744, 30, 70, COFFEE)
    cv.arc(734, 744, 22, 58, 120, 300, 7, COFFEE_LIGHT)
    # Coffee still streaming from the mouth into the puddle.
    cv.polygon([(706, 786), (742, 800), (716, 856), (676, 848)], COFFEE)
    cv.line(700, 800, 692, 844, 7, COFFEE_LIGHT)


def render():
    cv = Canvas()
    draw_room(cv)
    draw_spill(cv)
    draw_cat_body(cv)
    draw_cat_head(cv)
    draw_halo_and_sweat(cv)
    draw_raised_paw(cv)
    draw_mug(cv)
    draw_saucer(cv)
    return cv.downsample()


def main():
    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    try:
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    except OSError:
        out = "entry.png"
    size = write_png(out, render())
    print(f"wrote {out} ({size} bytes, {W}x{H})")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Original procedural 80s New Age space-magic pilot generator.
Every visual and sound is synthesized here; no borrowed assets.
Writes frames + audio, then encodes video.mp4 with ffmpeg and
extracts keyframes.jpg with the competition's exact commands.
"""
import math, os, random, subprocess, wave, struct
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS, DUR = 540, 960, 12, 40
ROOT = os.path.dirname(os.path.abspath(__file__))
FRAMES = os.path.join(ROOT, "frames_tmp")
random.seed(1986)
STARS = [(random.random()*W, random.random()*H, random.random()*2.2+0.4, random.random()*6.28) for _ in range(420)]

def font(size):
    for p in ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def nebula(palette, t, seed=0):
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    v = (np.sin(x/140 + seed + t*0.15) + np.sin(y/190 - seed) +
         np.sin((x+y)/260 + t*0.1) + np.sin(np.hypot(x-W/2, y-H*0.42)/150 - t*0.2)) / 4
    v = (v + 1) / 2
    img = np.zeros((H, W, 3), np.float32)
    cols = [np.array(c, np.float32) for c in palette]
    for i in range(len(cols)-1):
        m = np.clip(v*(len(cols)-1)-i, 0, 1)[..., None]
        img = img*(1-m) + cols[i+1]*m if i else cols[0]*(1-m) + cols[1]*m
    # vignette
    d = np.hypot((x-W/2)/(W*0.75), (y-H/2)/(H*0.62))
    img *= np.clip(1.15-d*0.55, 0.35, 1)[..., None]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))

def stars(d, t, drift=0):
    for sx, sy, r, ph in STARS:
        a = 0.45 + 0.55*abs(math.sin(t*1.7+ph))
        c = tuple(int(255*a) for _ in range(3))
        x = (sx + drift*t) % W
        d.ellipse([x-r, sy-r, x+r, sy+r], fill=c)
        if r > 1.9:
            d.line([x-r*4, sy, x+r*4, sy], fill=(180, 220, 255))
            d.line([x, sy-r*4, x, sy+r*4], fill=(180, 220, 255))

def glow(draw_fn, base, blur=12):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(layer))
    base.alpha_composite(layer.filter(ImageFilter.GaussianBlur(blur)))
    draw_fn(ImageDraw.Draw(base))

def traveller(d, cx, base_y, s=1.0, robe=(38, 16, 74), trim=(255, 190, 80)):
    """Hooded traveller silhouette, consistent across shots."""
    # robe
    d.polygon([(cx-58*s, base_y), (cx-34*s, base_y-150*s), (cx, base_y-205*s),
               (cx+34*s, base_y-150*s), (cx+58*s, base_y)], fill=robe+(255,))
    d.polygon([(cx-58*s, base_y), (cx-34*s, base_y-150*s), (cx-6*s, base_y-195*s),
               (cx-14*s, base_y)], fill=(64, 28, 110, 255))
    # hood + shadowed face + glowing eyes
    d.ellipse([cx-34*s, base_y-248*s, cx+34*s, base_y-168*s], fill=(52, 22, 96, 255))
    d.ellipse([cx-22*s, base_y-236*s, cx+22*s, base_y-180*s], fill=(8, 4, 22, 255))
    for ex in (-9, 9):
        d.ellipse([cx+(ex-3)*s, base_y-214*s, cx+(ex+3)*s, base_y-206*s], fill=(120, 240, 255, 255))
    # gold trim, sash, crystal pendant
    d.line([cx-34*s, base_y-150*s, cx, base_y-96*s, cx+34*s, base_y-150*s], fill=trim+(255,), width=max(2, int(4*s)))
    d.line([cx-40*s, base_y-60*s, cx+40*s, base_y-60*s], fill=trim+(255,), width=max(2, int(3*s)))
    d.polygon([(cx, base_y-128*s), (cx+11*s, base_y-104*s), (cx, base_y-78*s), (cx-11*s, base_y-104*s)],
              fill=(90, 230, 255, 255), outline=(255, 255, 255, 255))
    # staff with orb
    sx = cx+72*s
    d.line([sx, base_y, sx-8*s, base_y-235*s], fill=(210, 180, 120, 255), width=max(2, int(5*s)))
    d.ellipse([sx-24*s, base_y-272*s, sx+8*s, base_y-240*s], fill=(255, 120, 220, 255), outline=(255, 255, 255, 255), width=2)

def sigil(d, cx, cy, r, t, color=(120, 240, 255)):
    for k, rr in enumerate([r, r*0.78, r*0.45]):
        d.ellipse([cx-rr, cy-rr, cx+rr, cy+rr], outline=color+(230,), width=3)
    pts = []
    for i in range(7):
        a = t*0.35 + i*2*math.pi/7
        pts.append((cx+r*0.78*math.cos(a), cy+r*0.78*math.sin(a)))
    d.line(pts+[pts[0]], fill=(255, 190, 80, 230), width=3)
    for i in range(12):
        a = -t*0.2 + i*math.pi/6
        d.line([cx+r*math.cos(a), cy+r*math.sin(a), cx+(r+18)*math.cos(a), cy+(r+18)*math.sin(a)],
               fill=color+(230,), width=3)

def crystals(d, base_y, seed=1):
    rnd = random.Random(seed)
    for i in range(14):
        x = 20 + i*38 + rnd.randint(-8, 8); h = rnd.randint(60, 210); w = rnd.randint(14, 30)
        col = [(70, 220, 255), (255, 110, 220), (150, 120, 255), (255, 190, 80)][i % 4]
        d.polygon([(x-w, base_y), (x, base_y-h), (x+w, base_y)], fill=col+(210,), outline=(255, 255, 255, 200))
        d.line([x, base_y-h, x, base_y], fill=(255, 255, 255, 160), width=2)

def chrome_ring(d, cx, cy, rx, ry, t):
    for k in range(5):
        off = k*7
        col = [(255, 255, 255), (170, 220, 255), (255, 150, 230), (255, 210, 120), (120, 160, 255)][k]
        d.ellipse([cx-rx+off, cy-ry+off//2, cx+rx-off, cy+ry-off//2], outline=col+(255,), width=4)

def title(d, text, y, size=44, color=(255, 240, 200)):
    f = font(size); bb = d.textbbox((0, 0), text, font=f)
    d.text(((W-(bb[2]-bb[0]))/2, y), text, font=f, fill=color+(255,),
           stroke_width=2, stroke_fill=(30, 0, 60, 255))

PALETTES = [
    [(8, 2, 36), (58, 10, 110), (190, 40, 160), (255, 150, 80)],
    [(2, 10, 44), (10, 70, 130), (30, 200, 220), (255, 220, 160)],
    [(20, 0, 50), (90, 20, 140), (255, 80, 180), (120, 240, 255)],
    [(4, 20, 40), (20, 110, 110), (120, 255, 190), (255, 240, 170)],
    [(30, 4, 60), (140, 30, 90), (255, 140, 60), (255, 240, 200)],
    [(6, 6, 54), (50, 40, 160), (90, 220, 255), (255, 160, 230)],
    [(16, 2, 44), (110, 30, 150), (255, 190, 80), (255, 255, 230)],
    [(8, 2, 36), (70, 16, 130), (220, 60, 180), (255, 210, 130)],
]

def frame(t):
    scene = min(7, int(t//5)); lt = t - scene*5; p = lt/5
    img = nebula(PALETTES[scene], t, seed=scene*1.7).convert("RGBA")
    d = ImageDraw.Draw(img)
    stars(d, t, drift=4+scene*2)
    # chrome horizon grid (80s)
    hy = int(H*0.78)
    for i in range(9):
        y = hy + int((i/8)**2 * H*0.22)
        d.line([0, y, W, y], fill=(255, 80, 200, 170), width=2)
    for i in range(-8, 9):
        d.line([W/2+i*22, hy, W/2+i*110, H], fill=(80, 220, 255, 150), width=2)
    d.line([0, hy, W, hy], fill=(255, 220, 140, 255), width=3)

    if scene == 0:  # opening: traveller + planet + title
        glow(lambda dd: dd.ellipse([W/2-150, 90, W/2+150, 390], fill=(255, 140, 90, 120)), img, 30)
        d = ImageDraw.Draw(img)
        for i, col in enumerate([(255, 190, 110), (255, 130, 130), (210, 90, 180), (140, 80, 200)]):
            d.chord([W/2-150, 90+i*8, W/2+150, 390-i*8], 0, 360, fill=col+(255,))
        chrome_ring(d, W/2, 250, 225, 52, t)
        traveller(d, W/2-30, 880, 1.25)
        title(d, "ASTRAL AGE", 430, 58)
        title(d, "one minute of star magic", 500, 27, (160, 240, 255))
    elif scene == 1:  # sigil gate
        glow(lambda dd: sigil(dd, W/2, 380, 165+10*math.sin(t*2), t), img, 16)
        d = ImageDraw.Draw(img); crystals(d, 900, 3); traveller(d, 150, 900, 0.95)
    elif scene == 2:  # crystal forest + companion sprite
        crystals(d, 920, 7)
        sx, sy = W/2+120*math.sin(t*1.3), 330+50*math.cos(t*1.7)
        glow(lambda dd: dd.ellipse([sx-42, sy-42, sx+42, sy+42], fill=(120, 255, 220, 140)), img, 22)
        d = ImageDraw.Draw(img)
        d.ellipse([sx-26, sy-26, sx+26, sy+26], fill=(190, 255, 240, 255))
        d.polygon([(sx-26, sy), (sx-95, sy-55), (sx-70, sy+25)], fill=(255, 170, 230, 220))
        d.polygon([(sx+26, sy), (sx+95, sy-55), (sx+70, sy+25)], fill=(255, 170, 230, 220))
        for ex in (-9, 9):
            d.ellipse([sx+ex-4, sy-6, sx+ex+4, sy+3], fill=(20, 10, 50, 255))
        traveller(d, W/2-60, 920, 1.05)
    elif scene == 3:  # chrome pyramid + moons
        for mx, my, r, col in [(110, 170, 52, (200, 240, 255)), (440, 130, 36, (255, 210, 160)), (390, 300, 24, (255, 170, 230))]:
            d.ellipse([mx-r, my-r, mx+r, my+r], fill=col+(255,), outline=(255, 255, 255, 255), width=2)
        d.polygon([(W/2, 300), (90, 760), (W/2, 760)], fill=(190, 220, 255, 255))
        d.polygon([(W/2, 300), (W/2, 760), (450, 760)], fill=(90, 110, 190, 255))
        for i in range(6):
            y = 380+i*62; d.line([W/2-(y-300)*0.39, y, W/2+(y-300)*0.39, y], fill=(255, 120, 220, 200), width=3)
        glow(lambda dd: dd.ellipse([W/2-34, 252, W/2+34, 320], fill=(255, 230, 140, 200)), img, 18)
        d = ImageDraw.Draw(img); traveller(d, W/2, 930, 0.9)
    elif scene == 4:  # spell casting, spiral
        for i in range(90):
            a = i*0.32 + t*1.4; r = 12+i*2.6
            x, y = W/2+r*math.cos(a), 400+r*0.72*math.sin(a)
            col = [(255, 210, 110), (255, 120, 220), (120, 240, 255)][i % 3]
            d.ellipse([x-5, y-5, x+5, y+5], fill=col+(255,))
        glow(lambda dd: sigil(dd, W/2, 400, 105, -t), img, 14)
        d = ImageDraw.Draw(img); traveller(d, W/2-40, 930, 1.15)
    elif scene == 5:  # starship / chrome geometry
        cx, cy = W/2, 380+18*math.sin(t*1.5)
        d.polygon([(cx, cy-190), (cx+95, cy+90), (cx+35, cy+55), (cx-35, cy+55), (cx-95, cy+90)],
                  fill=(220, 235, 255, 255), outline=(255, 150, 230, 255))
        d.polygon([(cx, cy-190), (cx+95, cy+90), (cx, cy+40)], fill=(130, 170, 235, 255))
        d.ellipse([cx-34, cy-95, cx+34, cy-27], fill=(90, 230, 255, 255), outline=(255, 255, 255, 255), width=3)
        d.polygon([(cx-95, cy+90), (cx-190, cy+165), (cx-60, cy+150)], fill=(255, 120, 200, 255))
        d.polygon([(cx+95, cy+90), (cx+190, cy+165), (cx+60, cy+150)], fill=(255, 120, 200, 255))
        glow(lambda dd: dd.polygon([(cx-26, cy+58), (cx+26, cy+58), (cx, cy+190+30*math.sin(t*9))],
                                   fill=(255, 190, 80, 190)), img, 16)
        d = ImageDraw.Draw(img); crystals(d, 940, 11); traveller(d, 130, 940, 0.8)
    elif scene == 6:  # aurora + floating islands
        for k in range(5):
            pts = [(x, 180+k*46+42*math.sin(x/90+t*1.2+k)) for x in range(0, W+1, 18)]
            d.line(pts, fill=[(90, 255, 200), (120, 220, 255), (255, 140, 230), (255, 220, 130), (170, 140, 255)][k]+(210,), width=9)
        for ix, iy, s in [(130, 560, 1.0), (400, 640, 0.8), (270, 730, 1.15)]:
            d.polygon([(ix-95*s, iy), (ix+95*s, iy), (ix, iy+105*s)], fill=(70, 40, 120, 255), outline=(255, 200, 120, 255))
            d.ellipse([ix-95*s, iy-20*s, ix+95*s, iy+20*s], fill=(60, 200, 170, 255))
            d.polygon([(ix, iy-105*s), (ix+18*s, iy-18*s), (ix-18*s, iy-18*s)], fill=(255, 150, 230, 255))
        traveller(d, 270, 730, 0.72)
    else:  # finale: traveller remembered, sunrise planet, title
        glow(lambda dd: dd.ellipse([W/2-185, 120, W/2+185, 490], fill=(255, 170, 100, 130)), img, 34)
        d = ImageDraw.Draw(img)
        d.ellipse([W/2-185, 120, W/2+185, 490], fill=(255, 175, 105, 255))
        for i in range(7):
            y = 190+i*42
            d.line([W/2-185, y, W/2+185, y], fill=(210, 80, 160, 190), width=7)
        chrome_ring(d, W/2, 315, 245, 58, t)
        sigil(d, W/2, 315, 120, t*0.6, (255, 240, 190))
        traveller(d, W/2-25, 915, 1.12)
        title(d, "ASTRAL AGE", 512, 52)
        title(d, "the traveller returns", 572, 28, (170, 245, 255))
    # gentle scene fade at edges (never blank: min alpha overlay only)
    if lt < 0.35 or lt > 4.65:
        a = int(70*(1-min(lt, 5-lt)/0.35))
        img.alpha_composite(Image.new("RGBA", (W, H), (10, 0, 30, max(0, a))))
    return img.convert("RGB")

def audio(path):
    sr, n = 44100, DUR*44100
    chords = [[110, 164.81, 220, 261.63], [87.31, 130.81, 174.61, 220],
              [98, 146.83, 196, 246.94], [110, 164.81, 220, 329.63]]
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(sr)
        frames = bytearray()
        for i in range(n):
            t = i/sr; chord = chords[int(t//10) % 4]
            env = min(1, t/2, (DUR-t)/2)
            v = sum(math.sin(2*math.pi*f*t + 0.4*math.sin(2*math.pi*0.25*t)) for f in chord)/len(chord)
            arp = [440, 523.25, 659.25, 783.99][int(t*2) % 4]
            v += 0.22*math.sin(2*math.pi*arp*t)*math.exp(-3*(t % 0.5))
            s = int(max(-1, min(1, v*0.55*env))*32767)
            frames += struct.pack("<hh", s, s)
        wf.writeframes(bytes(frames))

def main():
    os.makedirs(FRAMES, exist_ok=True)
    for i in range(FPS*DUR):
        frame(i/FPS).save(os.path.join(FRAMES, f"f{i:04d}.png"))
    wav = os.path.join(ROOT, "soundtrack_tmp.wav"); audio(wav)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS),
                    "-i", os.path.join(FRAMES, "f%04d.png"), "-i", wav,
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "24",
                    "-c:a", "aac", "-shortest", os.path.join(ROOT, "video.mp4")], check=True)
    # exact competition sheet commands
    dur = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
        "format=duration", "-of", "csv=p=0", os.path.join(ROOT, "video.mp4")]).decode().strip()
    for i in range(8):
        ts = f"{(i+0.5)*float(dur)/8:.3f}"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", ts, "-i",
                        os.path.join(ROOT, "video.mp4"), "-frames:v", "1", "-vf",
                        "scale=248:441:force_original_aspect_ratio=decrease,pad=248:441:(ow-iw)/2:(oh-ih)/2:black",
                        os.path.join(ROOT, f"still-{i}.png")], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(ROOT, "still-%d.png"),
                    "-vf", "tile=4x2:padding=4:color=black", "-frames:v", "1", "-q:v", "3",
                    os.path.join(ROOT, "keyframes.jpg")], check=True)
    for i in range(8):
        os.remove(os.path.join(ROOT, f"still-{i}.png"))
    print(os.path.join(ROOT, "video.mp4"))

if __name__ == "__main__":
    main()

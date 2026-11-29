"""materials/ の写真と文章から、縦型ショート動画（1080x1920）を作る。

- 写真：materials/photos/ の jpg / png（名前順）
- 文章：materials/script.txt（1行が1枚の写真の字幕。「/」で改行）
- 音楽：materials/music.mp3 があれば入れる（なくても可）
出力：video/latest.mp4
"""
import glob
import os
import subprocess
import textwrap

from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
SEC = 3.5      # 1枚の表示秒数
FADE = 0.6     # 切り替えの秒数
FONT_CANDIDATES = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc",
]


def font(size):
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            return ImageFont.truetype(path, size, index=0)
    return ImageFont.load_default()


def make_card(photo, caption, out):
    im = Image.open(photo).convert("RGB")
    scale = max(W / im.width, H / im.height)
    im = im.resize((int(im.width * scale) + 1, int(im.height * scale) + 1))
    left, top = (im.width - W) // 2, (im.height - H) // 2
    im = im.crop((left, top, left + W, top + H))

    d = ImageDraw.Draw(im, "RGBA")
    f = font(72)
    lines = [w for part in caption.split("/") for w in (textwrap.wrap(part, 12) or [""])]
    line_h = 104
    box_h = line_h * len(lines) + 96
    y0 = H - 420 - box_h
    d.rounded_rectangle([60, y0, W - 60, y0 + box_h], 40, fill=(20, 33, 30, 200))
    for i, line in enumerate(lines):
        tw = d.textlength(line, font=f)
        d.text(((W - tw) / 2, y0 + 48 + i * line_h), line, font=f, fill=(250, 247, 240))

    f2 = font(40)
    mark = "響の家 × GitHub"
    d.text(((W - d.textlength(mark, font=f2)) / 2, 160), mark, font=f2, fill=(250, 247, 240))
    im.save(out, quality=92)


def main():
    photos = sorted(glob.glob("materials/photos/*.jpg") + glob.glob("materials/photos/*.png"))
    with open("materials/script.txt", encoding="utf-8") as fp:
        captions = [l.strip() for l in fp if l.strip()]
    if not photos:
        raise SystemExit("materials/photos に写真がありません")
    os.makedirs("build", exist_ok=True)
    os.makedirs("video", exist_ok=True)

    cards = []
    for i, p in enumerate(photos):
        cap = captions[i] if i < len(captions) else ""
        out = f"build/card{i:02d}.jpg"
        make_card(p, cap, out)
        cards.append(out)

    cmd = ["ffmpeg", "-y"]
    for c in cards:
        cmd += ["-loop", "1", "-t", str(SEC), "-i", c]
    music = "materials/music.mp3"
    has_music = os.path.exists(music)
    if has_music:
        cmd += ["-i", music]

    # ゆっくりズーム＋クロスフェード
    parts = []
    for i in range(len(cards)):
        parts.append(
            f"[{i}:v]scale=1188:2112,zoompan=z='min(zoom+0.0008,1.1)':d={int(SEC*30)}:"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps=30,setsar=1[v{i}]"
        )
    last = "v0"
    for i in range(1, len(cards)):
        offset = i * (SEC - FADE)
        parts.append(f"[{last}][v{i}]xfade=transition=fade:duration={FADE}:offset={offset:.2f}[x{i}]")
        last = f"x{i}"
    total = len(cards) * SEC - (len(cards) - 1) * FADE
    parts.append(f"[{last}]fade=t=out:st={total-0.5:.2f}:d=0.5,format=yuv420p[out]")

    cmd += ["-filter_complex", ";".join(parts), "-map", "[out]"]
    if has_music:
        cmd += ["-map", f"{len(cards)}:a", "-c:a", "aac", "-shortest"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-movflags", "+faststart",
            "video/latest.mp4"]
    subprocess.run(cmd, check=True)
    print("できあがり: video/latest.mp4")


if __name__ == "__main__":
    main()

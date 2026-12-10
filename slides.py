import json
import os
import textwrap
from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

# ---------------------------------------------------------------- design
# One place for colors and sizes, so the .pptx and the images match.
WIDTH, HEIGHT = 1920, 1080          # Full HD video frame
BG = (20, 22, 27)                   # dark background
TEXT = (230, 232, 236)              # almost white
ACCENT = (245, 165, 36)             # orange
CODE_BG = (30, 33, 40)


def load_font(names: list[str], size: int):
    """Try each font file until one exists. Windows, Mac and Linux have different fonts."""
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


SANS = ["arial.ttf", "Arial.ttf", "DejaVuSans.ttf"]
BOLD = ["arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf"]
MONO = ["consola.ttf", "Menlo.ttc", "DejaVuSansMono.ttf"]


# ---------------------------------------------------------------- 1. the .pptx file
def build_pptx(plan: dict, out_path: str) -> None:
    """An editable PowerPoint deck: a deliverable you can open, tweak, and reuse."""
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)   # 16:9

    for section in plan["sections"]:
        slide = prs.slides.add_slide(prs.slide_layouts[6])   # layout 6 = blank
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = RGBColor(*BG)

        # title
        box = slide.shapes.add_textbox(Inches(0.8), Inches(0.6), Inches(11.7), Inches(1.2))
        p = box.text_frame.paragraphs[0]
        p.text = section["title"]
        p.font.size, p.font.bold = Pt(40), True
        p.font.color.rgb = RGBColor(*TEXT)

        # body: bullets for slides, the code itself for code sections
        body = slide.shapes.add_textbox(Inches(0.8), Inches(2.0), Inches(11.7), Inches(5))
        tf = body.text_frame
        tf.word_wrap = True
        if section["type"] == "slide":
            lines, size, font = [f"• {b}" for b in section.get("bullets", [])], 28, "Arial"
        else:
            lines, size, font = section["code"].splitlines(), 14, "Consolas"
        for i, line in enumerate(lines):
            para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            para.text = line or " "
            para.font.size, para.font.name = Pt(size), font
            para.font.color.rgb = RGBColor(*TEXT)

        # narration goes into the speaker notes, like a real presenter's script
        slide.notes_slide.notes_text_frame.text = section["narration"]

    prs.save(out_path)


# ---------------------------------------------------------------- 2. the images
def draw_slide(section: dict, out_path: str) -> None:
    img = Image.new("RGB", (WIDTH, HEIGHT), BG)
    draw = ImageDraw.Draw(img)
    x = 115

    # small orange bar + title
    draw.rectangle([x, 130, x + 90, 139], fill=ACCENT)
    title_font = load_font(BOLD, 72)
    y = 170
    for line in textwrap.wrap(section["title"], 34):       # wrap long titles
        draw.text((x, y), line, font=title_font, fill=TEXT)
        y += 90

    # bullets
    bullet_font = load_font(SANS, 50)
    y = max(y + 50, 400)
    for bullet in section.get("bullets", []):
        draw.text((x, y), "•", font=bullet_font, fill=ACCENT)
        for line in textwrap.wrap(bullet, 50):
            draw.text((x + 60, y), line, font=bullet_font, fill=TEXT)
            y += 65
        y += 25

    img.save(out_path)


def draw_code(section: dict, out_path: str) -> None:
    """A still picture of the code. In step 7 this becomes a typing animation."""
    img = Image.new("RGB", (WIDTH, HEIGHT), BG)
    draw = ImageDraw.Draw(img)
    draw.text((115, 60), section["title"], font=load_font(BOLD, 56), fill=TEXT)
    draw.rounded_rectangle([100, 170, WIDTH - 100, HEIGHT - 60], radius=16, fill=CODE_BG)

    lines = section["code"].splitlines()
    size = max(18, min(34, int(800 / max(len(lines), 1) / 1.4)))   # smaller font for longer code
    code_font = load_font(MONO, size)
    y = 200
    for number, line in enumerate(lines, start=1):
        draw.text((130, y), f"{number:>3}", font=code_font, fill=(90, 96, 110))   # line numbers
        draw.text((230, y), line, font=code_font, fill=TEXT)
        y += int(size * 1.4)

    img.save(out_path)


def render_images(plan: dict, out_dir: str) -> list[str]:
    os.makedirs(out_dir, exist_ok=True)
    paths = []
    for i, section in enumerate(plan["sections"], start=1):
        path = os.path.join(out_dir, f"{i:02d}_{section['type']}.png")
        if section["type"] == "slide":
            draw_slide(section, path)
        else:
            draw_code(section, path)
        paths.append(path)
    return paths


if __name__ == "__main__":
    with open("plan.json", encoding="utf-8") as f:
        plan = json.load(f)

    os.makedirs("output", exist_ok=True)
    build_pptx(plan, "output/slides.pptx")
    print("Saved output/slides.pptx")

    for path in render_images(plan, "output/images"):
        print("Saved", path)
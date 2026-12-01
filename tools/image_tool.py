from __future__ import annotations

import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_IMAGE_PATH = PROJECT_ROOT / "outputs" / "product_mockup.png"
INK = "#050814"
PANEL = "#121A31"
TEAL = "#00F5D4"
SAFFRON = "#FF9933"
WHITE = "#F2F6FC"
MUTED = "#A4B3C9"


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf"]
        if bold
        else [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"]
    )
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def _draw_wrapped(
    draw: ImageDraw.ImageDraw,
    text: str,
    position: tuple[int, int],
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    fill: str,
    max_width: int,
    line_gap: int = 8,
) -> int:
    x, y = position
    bounds = draw.textbbox((0, 0), "Ag", font=font)
    line_height = max(18, bounds[3] - bounds[1])
    words = text.split()
    line = ""
    for word in words:
        candidate = f"{line} {word}".strip()
        if line and draw.textbbox((0, 0), candidate, font=font)[2] > max_width:
            draw.text((x, y), line, font=font, fill=fill)
            y += line_height + line_gap
            line = word
        else:
            line = candidate
    if line:
        draw.text((x, y), line, font=font, fill=fill)
        y += line_height + line_gap
    return int(y)


def describe_visual_concept(idea: str, product_type: str) -> str:
    lowered = idea.casefold()
    if product_type == "agri" and any(term in lowered for term in ("cold", "storage", "cool")):
        return "Solar cold-chain storage for farm produce"
    if product_type == "outdoor" and "backpack" in lowered and any(
        term in lowered for term in ("solar", "power", "charge")
    ):
        return "Solar-charging hiking backpack"
    if product_type == "outdoor" and "backpack" in lowered:
        return "India-ready hiking backpack"
    if product_type == "education":
        return "Regional-language AI tutor for students"
    if product_type == "health" and any(
        term in lowered for term in ("ayurvedic", "posture", "band")
    ):
        return "Ayurvedic posture and wellness band"
    if product_type == "software":
        return "Mobile-first Indian business software"
    if product_type == "food":
        return "India-first food and nutrition product"
    if product_type == "home":
        return "Practical product for Indian homes"
    if product_type == "agri":
        return "Farm-ready product for Indian growers"
    return f"Product concept for {idea.strip().rstrip('.')}"


def _draw_product_illustration(
    draw: ImageDraw.ImageDraw,
    product_type: str,
    brand_name: str,
    idea: str,
) -> None:
    draw.rounded_rectangle(
        (572, 137, 948, 623),
        radius=36,
        fill="#101A2B",
        outline="#304863",
        width=2,
    )
    draw.ellipse((614, 183, 906, 475), fill="#1C3447")
    lowered = idea.casefold()
    accent = SAFFRON if product_type in ("agri", "food") else TEAL

    if product_type == "agri":
        if any(term in lowered for term in ("solar", "sun-powered", "sun powered")):
            draw.polygon(
                [(669, 213), (837, 213), (818, 241), (650, 241)],
                fill="#173650",
                outline=TEAL,
            )
            for offset in range(1, 4):
                x = 665 + offset * 37
                draw.line((x, 215, x - 14, 239), fill="#46758B", width=2)
            draw.line((658, 228, 827, 228), fill="#46758B", width=2)
        draw.rounded_rectangle((648, 243, 853, 438), radius=25, fill="#233A43", outline=accent, width=5)
        draw.rounded_rectangle((672, 266, 829, 407), radius=15, fill="#10212B")
        draw.rounded_rectangle((690, 287, 811, 303), radius=6, fill="#376A68")
        draw.line((699, 342, 739, 342), fill="#B7E4D8", width=5)
        draw.line((699, 359, 779, 359), fill="#B7E4D8", width=5)
        draw.ellipse((786, 331, 808, 353), fill=TEAL)
        if any(term in lowered for term in ("cold", "storage", "cool")):
            draw.line((762, 321, 762, 366), fill="#A5F3FC", width=3)
            draw.line((744, 332, 780, 354), fill="#A5F3FC", width=3)
            draw.line((744, 354, 780, 332), fill="#A5F3FC", width=3)
            for x, color in ((710, "#FF9933"), (729, "#10B981"), (748, "#E87955")):
                draw.ellipse((x, 377, x + 17, 394), fill=color)
        draw.rounded_rectangle((695, 421, 809, 453), radius=10, fill="#1C3442", outline=TEAL, width=3)
    elif product_type == "education":
        draw.rounded_rectangle((683, 206, 837, 467), radius=24, fill="#192B42", outline=accent, width=5)
        draw.rounded_rectangle((697, 226, 823, 444), radius=13, fill="#0B1428")
        draw.ellipse((724, 256, 796, 328), fill="#1D4B57")
        draw.text((744, 272), "AI", font=_font(28, True), fill=TEAL)
        draw.text((737, 306), "TUTOR", font=_font(11, True), fill=SAFFRON)
        for row, width in enumerate((91, 73, 103, 66)):
            draw.rounded_rectangle((711, 344 + row * 17, 711 + width, 350 + row * 17), radius=3, fill="#537087")
        draw.text((711, 417), "EN  +  LOCAL", font=_font(10, True), fill="#B7E4D8")
        draw.rounded_rectangle((711, 435, 802, 439), radius=2, fill=SAFFRON)
    elif product_type == "outdoor":
        draw.rounded_rectangle((690, 250, 830, 445), radius=38, fill="#345A65", outline=accent, width=5)
        draw.arc((716, 209, 805, 306), start=180, end=360, fill=accent, width=8)
        draw.rounded_rectangle((709, 342, 811, 408), radius=14, fill="#284955", outline="#80EAD6", width=3)
        draw.line((699, 279, 675, 382), fill="#80EAD6", width=9)
        draw.line((820, 279, 845, 382), fill="#80EAD6", width=9)
        draw.rounded_rectangle((716, 277, 805, 320), radius=12, fill="#7F9E64")
        for offset in range(3):
            draw.line((726 + offset * 25, 282, 743 + offset * 25, 312), fill="#D9E7AE", width=3)
        if any(term in lowered for term in ("solar", "power", "charge")):
            draw.rounded_rectangle((714, 346, 806, 400), radius=8, fill="#12364A", outline=TEAL, width=3)
            for offset in range(1, 4):
                x = 714 + offset * 23
                draw.line((x, 350, x, 396), fill="#40788C", width=2)
            draw.line((718, 373, 802, 373), fill="#40788C", width=2)
            draw.ellipse((816, 259, 850, 293), fill=SAFFRON, outline="#FFD28A", width=2)
    elif product_type == "software":
        draw.rounded_rectangle((630, 242, 890, 436), radius=22, fill="#1A2A41", outline=accent, width=5)
        draw.rounded_rectangle((649, 260, 711, 416), radius=12, fill="#263951")
        draw.ellipse((668, 277, 692, 301), fill=accent)
        for row in range(4):
            draw.rounded_rectangle((660, 319 + row * 22, 699, 325 + row * 22), radius=3, fill="#68829E")
        draw.rounded_rectangle((729, 268, 866, 292), radius=8, fill="#2B405A")
        draw.line([(738, 388), (767, 362), (797, 371), (829, 325), (860, 343)], fill=accent, width=7, joint="curve")
        draw.ellipse((851, 335, 869, 353), fill=accent)
    elif product_type == "food":
        draw.rounded_rectangle((692, 222, 828, 454), radius=23, fill="#C77B4B", outline="#F1C887", width=5)
        draw.rounded_rectangle((704, 243, 816, 261), radius=7, fill="#F1C887")
        draw.rounded_rectangle((706, 308, 814, 379), radius=14, fill="#F6E7C5")
        draw.ellipse((739, 324, 781, 364), fill="#79A16D")
        draw.text((733, 393), brand_name[:12], font=_font(17, True), fill=WHITE)
    elif product_type == "health":
        draw.rounded_rectangle((725, 209, 798, 464), radius=36, fill="#4B657E", outline="#8EB2C8", width=4)
        draw.rounded_rectangle((678, 280, 846, 401), radius=34, fill="#25394E", outline=accent, width=5)
        draw.rounded_rectangle((708, 301, 816, 378), radius=23, fill="#152538")
        if any(term in lowered for term in ("ayurvedic", "posture")):
            draw.arc((747, 310, 779, 369), start=200, end=340, fill="#A7F3D0", width=4)
            draw.arc((758, 310, 790, 369), start=20, end=160, fill="#A7F3D0", width=4)
            draw.line((769, 318, 769, 363), fill=SAFFRON, width=3)
            draw.ellipse((783, 316, 798, 331), fill="#10B981")
            draw.line((789, 328, 799, 316), fill="#D1FAE5", width=2)
            draw.text((719, 347), "ALIGN", font=_font(9, True), fill="#E8EEF8")
        else:
            draw.line([(735, 342), (753, 342), (765, 320), (781, 361), (795, 336), (808, 336)], fill=accent, width=5)
    elif product_type == "home":
        draw.rounded_rectangle((689, 238, 831, 436), radius=28, fill="#D2C7AD", outline="#F2E6C7", width=4)
        draw.rounded_rectangle((712, 257, 808, 302), radius=14, fill="#516E76")
        draw.ellipse((719, 321, 801, 404), fill="#F3C875")
        draw.ellipse((737, 339, 783, 385), fill="#FFF2C5")
    else:
        draw.rounded_rectangle((688, 257, 832, 425), radius=30, fill="#416578", outline=accent, width=5)
        draw.rounded_rectangle((714, 284, 806, 374), radius=19, fill="#1A2A3D")
        draw.ellipse((744, 313, 777, 346), fill=accent)
        draw.line((756, 345, 756, 366), fill="#8CEBDA", width=4)
        draw.line((756, 366, 779, 366), fill="#8CEBDA", width=4)

    draw.rounded_rectangle((648, 504, 871, 555), radius=18, fill="#1D3144")
    concept_label = describe_visual_concept(idea, product_type).upper()
    draw.text((660, 519), concept_label[:25], font=_font(13, True), fill=accent)


def generate_product_mockup(
    brand_name: str,
    tagline: str,
    feature_highlights: list[str],
    product_type: str,
    idea: str,
) -> Path:
    """Draw a tailored product concept card using only Pillow and local fonts."""
    DEFAULT_IMAGE_PATH.parent.mkdir(parents=True, exist_ok=True)
    gradient = Image.linear_gradient("L").rotate(90).resize((1024, 768))
    image = ImageOps.colorize(gradient, black=INK, white="#162A40")

    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((38, 38, 986, 730), radius=30, outline="#34475F", width=2)
    draw.rounded_rectangle((76, 80, 289, 119), radius=15, fill="#243247")
    draw.ellipse((91, 94, 103, 106), fill=TEAL)
    draw.text((116, 91), "INDIA-FIRST CONCEPT", font=_font(15, True), fill=TEAL)

    title_font = _font(51, True)
    brand_lines = textwrap.wrap(brand_name, width=16)[:2]
    title_y = 174
    for line in brand_lines:
        draw.text((76, title_y), line, font=title_font, fill=WHITE)
        title_y += 62
    _draw_wrapped(
        draw,
        tagline,
        (78, title_y + 5),
        _font(22),
        MUTED,
        max_width=435,
        line_gap=10,
    )

    draw.text((78, 368), "MVP SIGNALS", font=_font(15, True), fill=SAFFRON)
    y = 410
    for feature in feature_highlights[:3]:
        draw.ellipse((82, y + 7, 94, y + 19), fill=TEAL)
        y = _draw_wrapped(
            draw,
            feature,
            (111, y),
            _font(17),
            WHITE,
            max_width=398,
            line_gap=5,
        ) + 13

    _draw_product_illustration(draw, product_type, brand_name, idea)
    draw.text((648, 565), "IDEA MATCH", font=_font(11, True), fill=TEAL)
    idea_caption = textwrap.shorten(" ".join(idea.split()), width=48, placeholder="...")
    _draw_wrapped(
        draw,
        idea_caption,
        (648, 581),
        _font(13),
        WHITE,
        max_width=288,
        line_gap=2,
    )
    draw.text(
        (78, 680),
        "Concept visualization · validate specifications before production",
        font=_font(14),
        fill="#8294AC",
    )
    image.save(DEFAULT_IMAGE_PATH, format="PNG", optimize=True)
    return DEFAULT_IMAGE_PATH

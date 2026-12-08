from contextlib import redirect_stderr
from io import BytesIO, StringIO
import base64
import binascii
from html import escape, unescape
import os
import re
import shutil
import subprocess
import tempfile
import textwrap

import markdown
from config import (
    FOOTER,
    IMAGE_FORMATS,
    MARKDOWN_EXTENSIONS,
    MAX_CONTENT_LENGTH,
    MAX_IMAGE_PIXELS,
    MAX_MARKDOWN_LENGTH,
    MAX_UPLOAD_FILE_BYTES,
    MAX_WATERMARK_IMAGE_BYTES,
)
from flask import Flask, jsonify, render_template, request
from flask import send_file
from PIL import Image, ImageDraw, ImageFont, UnidentifiedImageError
from pypdf import PdfReader, PdfWriter
from werkzeug.utils import secure_filename

HTML = None
WEASYPRINT_ERROR = None
WEASYPRINT_CHECKED = False


app = Flask(
    __name__,
    static_folder="web",
    static_url_path="/web",
    template_folder="web",
)
app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH


def markdown_to_html(md_content):
    lines = md_content.splitlines(keepends=True)
    normalized_lines = []
    fence_character = None
    fence_length = 0
    has_top_level_list = False
    two_space_list = False

    for line in lines:
        fence_match = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if fence_character:
            if re.match(
                rf"^ {{0,3}}{re.escape(fence_character)}{{{fence_length},}}[ \t]*(?:\r?\n)?$",
                line,
            ):
                fence_character = None
                fence_length = 0
            normalized_lines.append(line)
            continue
        if fence_match:
            fence = fence_match.group(1)
            fence_character = fence[0]
            fence_length = len(fence)
            normalized_lines.append(line)
            continue

        list_match = re.match(r"^( *)(?:[-+*]|\d+[.)])[ \t]+", line)
        if list_match:
            indentation = len(list_match.group(1))
            if indentation == 0:
                has_top_level_list = True
                two_space_list = False
            elif indentation == 2 and has_top_level_list:
                two_space_list = True
            if two_space_list and indentation:
                line = " " * (indentation * 2) + line[indentation:]
        normalized_lines.append(line)

    return markdown.markdown(
        "".join(normalized_lines),
        extensions=MARKDOWN_EXTENSIONS,
    )


def css_string(value):
    printable_value = "".join(character for character in value if character.isprintable())
    escaped_value = printable_value.replace("\\", "\\\\").replace('"', '\\"')
    return '"' + escaped_value.replace("<", "\\3C ") + '"'


def build_css(
    page_size,
    orientation,
    margin,
    font_size,
    accent,
    custom_width=None,
    custom_height=None,
    custom_unit="mm",
    footer_text="",
    footer_page_number="page-of-pages",
    footer_alignment="right",
):
    if page_size == "Custom":
        size = f"{custom_width:g}{custom_unit} {custom_height:g}{custom_unit}"
    else:
        size = f"{page_size} {orientation}"

    footer_content = []
    if footer_text:
        footer_content.append(css_string(footer_text))
    if footer_page_number != "none":
        if footer_text:
            footer_content.append(css_string(" | "))
        if footer_page_number == "page":
            footer_content.extend((css_string("Page "), "counter(page)"))
        else:
            footer_content.extend((
                css_string("Page "),
                "counter(page)",
                css_string(" of "),
                "counter(pages)",
            ))
    footer_rule = ""
    if footer_content:
        footer_rule = f"""
            @bottom-{footer_alignment} {{
                content: {" ".join(footer_content)};
                color: #64748b;
                font-size: 9pt;
            }}
        """
    return f"""
    <style>
        @page {{
            size: {size};
            margin: {margin};
            {footer_rule}
        }}
        * {{ box-sizing: border-box; }}
        body {{
            font-family: Arial, "Segoe UI", sans-serif;
            font-size: {font_size}px;
            line-height: 1.55;
            color: #1f2937;
        }}
        h1, h2, h3, h4, h5, h6 {{
            color: {accent};
            break-after: avoid;
        }}
        h1 {{
            border-bottom: 2px solid {accent};
            padding-bottom: 10px;
        }}
        a {{ color: {accent}; }}
        code {{
            background-color: #f1f5f9;
            padding: 2px 4px;
            border-radius: 4px;
        }}
        pre {{
            background-color: #f8fafc;
            border: 1px solid #e2e8f0;
            border-radius: 6px;
            padding: 12px;
            white-space: pre-wrap;
            overflow-wrap: break-word;
        }}
        pre code {{ padding: 0; background: transparent; }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 1em 0;
        }}
        th, td {{
            border: 1px solid #cbd5e1;
            padding: 8px;
            text-align: left;
            vertical-align: top;
        }}
        th {{ background-color: #e2e8f0; }}
        blockquote {{
            border-left: 4px solid {accent};
            margin-left: 0;
            padding: 2px 12px;
            color: #475569;
        }}
        .watermark {{
            position: fixed;
            top: 50%;
            left: 50%;
            z-index: 2;
            width: 80%;
            transform: translate(-50%, -50%);
            opacity: 0.12;
            display: flex;
            align-items: center;
            justify-content: center;
            pointer-events: none;
        }}
        .watermark-image {{
            transform: translate(-50%, -50%) rotate(-35deg);
        }}
        .watermark img {{
            display: block;
            max-width: 100%;
            max-height: 70vh;
            margin: auto;
            object-fit: contain;
        }}
        .pdf-content {{
            position: relative;
            z-index: 1;
        }}
        img {{ max-width: 100%; height: auto; }}
        hr {{ border: none; border-top: 1px solid #cbd5e1; }}
    </style>
    """


def convert_markdown_to_pdf(
    md_content,
    title="document",
    page_size="A4",
    orientation="portrait",
    margin="20mm",
    font_size=12,
    accent="#1e3a8a",
    custom_width=None,
    custom_height=None,
    custom_unit="mm",
    footer_text="",
    footer_page_number="page-of-pages",
    footer_alignment="right",
    watermark_type="none",
    watermark_text="",
    watermark_image="",
):
    html_content = markdown_to_html(md_content)
    css = build_css(
        page_size,
        orientation,
        margin,
        font_size,
        accent,
        custom_width,
        custom_height,
        custom_unit,
        footer_text,
        footer_page_number,
        footer_alignment,
    )
    safe_title = safe_document_title(title)
    watermark_html = build_watermark_html(
        watermark_type,
        watermark_text,
        watermark_image,
    )
    full_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <title>{escape(safe_title)}</title>
        {css}
    </head>
    <body>
        {watermark_html}
        <div class="pdf-content">{html_content}</div>
    </body>
    </html>
    """

    browser = find_chromium_browser()
    chromium_error = None
    weasyprint_error = None
    if browser:
        try:
            return convert_with_chromium(full_html, browser)
        except Exception as exc:
            chromium_error = exc

    weasyprint = load_weasyprint()
    if weasyprint is not None:
        try:
            pdf_buffer = BytesIO()
            weasyprint(string=full_html).write_pdf(pdf_buffer)
            return pdf_buffer.getvalue()
        except Exception as exc:
            weasyprint_error = exc
    elif weasyprint_error is None:
        weasyprint_error = WEASYPRINT_ERROR

    raise RuntimeError(
        "PDF conversion failed with both available renderers. "
        f"WeasyPrint: {weasyprint_error or 'not available'}; "
        f"Chromium: {chromium_error or 'not available'}"
    )


def load_weasyprint():
    global HTML, WEASYPRINT_ERROR, WEASYPRINT_CHECKED
    if WEASYPRINT_CHECKED:
        return HTML

    WEASYPRINT_CHECKED = True
    try:
        with redirect_stderr(StringIO()):
            from weasyprint import HTML as weasyprint_html
        HTML = weasyprint_html
    except Exception as exc:
        WEASYPRINT_ERROR = exc
    return HTML


def find_chromium_browser():
    for executable in ("chromium", "chromium-browser", "google-chrome", "chrome", "msedge"):
        browser = shutil.which(executable)
        if browser:
            return browser

    program_files = [
        os.environ.get("PROGRAMFILES"),
        os.environ.get("PROGRAMFILES(X86)"),
        os.environ.get("LOCALAPPDATA"),
    ]
    candidate_paths = []
    for base in filter(None, program_files):
        candidate_paths.extend([
            os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe"),
            os.path.join(base, "Google", "Chrome", "Application", "chrome.exe"),
            os.path.join(base, "Chromium", "Application", "chrome.exe"),
        ])

    for candidate in candidate_paths:
        if os.path.isfile(candidate):
            return candidate
    return None


def convert_with_chromium(full_html, browser):
    with tempfile.TemporaryDirectory(prefix="markdown-pdf-") as temp_dir:
        html_path = os.path.join(temp_dir, "document.html")
        pdf_path = os.path.join(temp_dir, "document.pdf")
        with open(html_path, "w", encoding="utf-8") as html_file:
            html_file.write(full_html)

        command = [
            browser,
            "--headless",
            "--disable-gpu",
            "--no-sandbox",
            "--run-all-compositor-stages-before-draw",
            "--print-to-pdf-no-header",
            "--no-pdf-header-footer",
            f"--user-data-dir={os.path.join(temp_dir, 'chrome-profile')}",
            f"--print-to-pdf={pdf_path}",
            html_path,
        ]
        subprocess.run(
            command,
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            timeout=60,
        )

        if not os.path.isfile(pdf_path) or os.path.getsize(pdf_path) == 0:
            raise RuntimeError("The browser did not produce a PDF file.")
        with open(pdf_path, "rb") as pdf_file:
            return pdf_file.read()


def safe_pdf_name(filename):
    filename = secure_filename(filename or "document")
    filename = filename.rsplit(".", 1)[0]
    return f"{filename or 'document'}.pdf"


def safe_document_title(title):
    if not isinstance(title, str):
        return "document"
    title = "".join(character for character in title.strip() if character.isprintable())
    return title[:200] or "document"


def build_watermark_html(watermark_type, watermark_text="", watermark_image=""):
    if watermark_type == "text" and watermark_text:
        printable_text = "".join(
            character
            for character in watermark_text
            if character.isprintable() or character in "\r\n\t"
        )
        lines = textwrap.wrap(
            " ".join(printable_text.split()),
            width=24,
            break_long_words=True,
        ) or [""]
        font = load_watermark_font(80)
        measure = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
        line_bounds = [measure.textbbox((0, 0), line, font=font) for line in lines]
        padding = 48
        line_gap = 24
        image_width = max(bounds[2] - bounds[0] for bounds in line_bounds) + padding * 2
        image_height = (
            sum(bounds[3] - bounds[1] for bounds in line_bounds)
            + line_gap * (len(lines) - 1)
            + padding * 2
        )
        watermark_image = Image.new("RGBA", (image_width, image_height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(watermark_image)
        y = padding
        for line, bounds in zip(lines, line_bounds):
            line_width = bounds[2] - bounds[0]
            draw.text(
                ((image_width - line_width) / 2 - bounds[0], y - bounds[1]),
                line,
                font=font,
                fill=(100, 116, 139, 255),
            )
            y += bounds[3] - bounds[1] + line_gap
        rotated_image = watermark_image.rotate(
            -35,
            resample=Image.Resampling.BICUBIC,
            expand=True,
        )
        image_buffer = BytesIO()
        rotated_image.save(image_buffer, format="PNG")
        image_data = base64.b64encode(image_buffer.getvalue()).decode("ascii")
        return (
            '<div class="watermark" aria-hidden="true">'
            f'<img src="data:image/png;base64,{image_data}" alt=""></div>'
        )
    if watermark_type == "image" and watermark_image:
        return (
            '<div class="watermark watermark-image" aria-hidden="true">'
            f'<img src="{escape(watermark_image, quote=True)}" alt=""></div>'
        )
    return ""


def load_watermark_font(size):
    for font_path in ("arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf"):
        try:
            return ImageFont.truetype(font_path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def validate_watermark_image(data_url):
    if not isinstance(data_url, str):
        raise ValueError("Select a watermark image.")

    match = re.fullmatch(
        r"data:image/(png|jpeg|gif|webp);base64,([A-Za-z0-9+/]+={0,2})",
        data_url,
    )
    if not match:
        raise ValueError("Upload a PNG, JPEG, GIF, or WebP watermark image.")

    encoded_image = match.group(2)
    if len(encoded_image) > ((MAX_WATERMARK_IMAGE_BYTES + 2) // 3) * 4:
        raise ValueError("Watermark images must be 5 MB or smaller.")
    try:
        image_bytes = base64.b64decode(encoded_image, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Upload a valid watermark image.") from exc
    if not image_bytes:
        raise ValueError("The watermark image is empty.")
    if len(image_bytes) > MAX_WATERMARK_IMAGE_BYTES:
        raise ValueError("Watermark images must be 5 MB or smaller.")

    image_too_large = False
    try:
        with Image.open(BytesIO(image_bytes)) as image:
            image_format = image.format
            width, height = image.size
            image_too_large = width * height > MAX_IMAGE_PIXELS
            if not image_too_large:
                image.verify()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise ValueError("Upload a valid PNG, JPEG, GIF, or WebP watermark image.") from exc

    if image_too_large:
        raise ValueError("Watermark image dimensions exceed the supported limit.")
    if image_format not in IMAGE_FORMATS:
        raise ValueError("Upload a PNG, JPEG, GIF, or WebP watermark image.")

    mime_type = IMAGE_FORMATS[image_format][1]
    if mime_type != f"image/{match.group(1)}":
        raise ValueError("Watermark image type does not match its file contents.")
    return f"data:{mime_type};base64,{base64.b64encode(image_bytes).decode('ascii')}"


def extract_first_pdf_page(pdf_data):
    reader = PdfReader(BytesIO(pdf_data))
    if not reader.pages:
        raise ValueError("The generated PDF contains no pages.")

    writer = PdfWriter()
    writer.add_page(reader.pages[0])
    preview_buffer = BytesIO()
    writer.write(preview_buffer)
    return preview_buffer.getvalue()


@app.get("/")
@app.get("/web/index.html")
def index():
    return render_template("index.html", footer_text=unescape(FOOTER))


@app.get("/health")
def health():
    return jsonify({"status": "ok"})


@app.post("/api/preview")
def preview():
    data = request.get_json(silent=True) or {}
    markdown_text = data.get("markdown", "")
    if not isinstance(markdown_text, str):
        return jsonify({"error": "Markdown must be text."}), 400
    if len(markdown_text) > MAX_MARKDOWN_LENGTH:
        return jsonify({"error": "Markdown exceeds the 15 MB limit."}), 413
    return jsonify({"html": markdown_to_html(markdown_text)})


@app.post("/api/convert")
def convert():
    data = request.get_json(silent=True) or {}
    markdown_text = data.get("markdown", "")
    if not isinstance(markdown_text, str) or not markdown_text.strip():
        return jsonify({"error": "Add Markdown before converting."}), 400
    if len(markdown_text) > MAX_MARKDOWN_LENGTH:
        return jsonify({"error": "Markdown exceeds the 15 MB limit."}), 413

    page_size = data.get("pageSize", "A4")
    orientation = data.get("orientation", "portrait")
    margin = data.get("margin", "20mm")
    font_size = data.get("fontSize", 12)
    accent = data.get("accent", "#1e3a8a")
    title = data.get("title", "document")
    custom_width = data.get("customWidth")
    custom_height = data.get("customHeight")
    custom_unit = data.get("customUnit", "mm")
    footer_text = data.get("footerText", "")
    footer_page_number = data.get("footerPageNumber", "page-of-pages")
    footer_alignment = data.get("footerAlignment", "right")
    watermark_type = data.get("watermarkType", "none")
    watermark_text = data.get("watermarkText", "")
    watermark_image = data.get("watermarkImage", "")
    preview_first_page = data.get("previewFirstPage", False)

    if page_size not in {"A4", "Letter", "Legal", "Custom"}:
        return jsonify({"error": "Invalid page size."}), 400
    if page_size == "Custom":
        if not isinstance(custom_unit, str) or custom_unit not in {"mm", "in"}:
            return jsonify({"error": "Invalid custom page size unit."}), 400
        max_dimension = 2000 if custom_unit == "mm" else 78.74
        for dimension in (custom_width, custom_height):
            if (
                isinstance(dimension, bool)
                or not isinstance(dimension, (int, float))
                or not 0 < dimension <= max_dimension
            ):
                return jsonify({"error": "Custom page dimensions must be positive and within the supported range."}), 400
    if orientation not in {"portrait", "landscape"}:
        return jsonify({"error": "Invalid orientation."}), 400
    if margin not in {"10mm", "15mm", "20mm", "25mm", "30mm"}:
        return jsonify({"error": "Invalid margin."}), 400
    if not isinstance(font_size, (int, float)) or not 9 <= font_size <= 18:
        return jsonify({"error": "Invalid font size."}), 400
    if not isinstance(accent, str) or len(accent) != 7:
        return jsonify({"error": "Invalid accent color."}), 400
    if not isinstance(title, str):
        return jsonify({"error": "Invalid document title."}), 400
    if len(title) > 200:
        return jsonify({"error": "Document title exceeds 200 characters."}), 400
    if not isinstance(footer_text, str) or len(footer_text) > 200:
        return jsonify({"error": "Footer text must be 200 characters or fewer."}), 400
    if not isinstance(footer_page_number, str) or footer_page_number not in {
        "none",
        "page",
        "page-of-pages",
    }:
        return jsonify({"error": "Invalid footer page-number format."}), 400
    if not isinstance(footer_alignment, str) or footer_alignment not in {
        "left",
        "center",
        "right",
    }:
        return jsonify({"error": "Invalid footer alignment."}), 400
    if not isinstance(watermark_type, str) or watermark_type not in {
        "none",
        "text",
        "image",
    }:
        return jsonify({"error": "Invalid watermark type."}), 400
    if watermark_type == "text":
        if not isinstance(watermark_text, str) or len(watermark_text) > 200:
            return jsonify({"error": "Watermark text must be 200 characters or fewer."}), 400
        if not watermark_text.strip():
            return jsonify({"error": "Enter text for the watermark."}), 400
    elif watermark_type == "image":
        try:
            watermark_image = validate_watermark_image(watermark_image)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
    if not isinstance(preview_first_page, bool):
        return jsonify({"error": "Invalid PDF preview request."}), 400

    try:
        pdf_data = convert_markdown_to_pdf(
            markdown_text,
            title=title,
            page_size=page_size,
            orientation=orientation,
            margin=margin,
            font_size=int(font_size),
            accent=accent,
            custom_width=custom_width,
            custom_height=custom_height,
            custom_unit=custom_unit,
            footer_text=footer_text,
            footer_page_number=footer_page_number,
            footer_alignment=footer_alignment,
            watermark_type=watermark_type,
            watermark_text=watermark_text,
            watermark_image=watermark_image,
        )
        if preview_first_page:
            pdf_data = extract_first_pdf_page(pdf_data)
    except Exception as exc:
        app.logger.exception("PDF conversion failed")
        return jsonify({"error": f"PDF conversion failed: {exc}"}), 500

    pdf_name = safe_pdf_name(data.get("filename", "document"))
    return send_file(
        BytesIO(pdf_data),
        mimetype="application/pdf",
        as_attachment=not preview_first_page,
        download_name=pdf_name,
    )


@app.post("/api/upload")
def upload():
    uploaded_file = request.files.get("file")
    if uploaded_file is None:
        return jsonify({"error": "No file uploaded."}), 400
    if not uploaded_file.filename.lower().endswith(
        (".md", ".markdown", ".txt")
    ):
        return jsonify({"error": "Upload a Markdown or text file."}), 400

    content = uploaded_file.read()
    if len(content) > MAX_UPLOAD_FILE_BYTES:
        return jsonify({"error": "File exceeds the 10 MB limit."}), 413

    try:
        markdown_text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return jsonify({"error": "Save the file as UTF-8 and try again."}), 400

    filename = secure_filename(uploaded_file.filename)
    filename = filename.rsplit(".", 1)[0] or "document"
    return jsonify({"markdown": markdown_text, "filename": filename})


@app.post("/api/upload-image")
def upload_image():
    uploaded_file = request.files.get("image")
    if uploaded_file is None or not uploaded_file.filename:
        return jsonify({"error": "Select an image to upload."}), 400

    content = uploaded_file.read()
    if not content:
        return jsonify({"error": "The selected image is empty."}), 400
    if len(content) > MAX_UPLOAD_FILE_BYTES:
        return jsonify({"error": "Image exceeds the 10 MB limit."}), 413

    try:
        with Image.open(BytesIO(content)) as image:
            image_format = image.format
            width, height = image.size
            if width * height > MAX_IMAGE_PIXELS:
                return jsonify({"error": "Image dimensions exceed the supported limit."}), 400
            image.verify()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        return jsonify({"error": "Upload a valid PNG, JPEG, GIF, or WebP image."}), 400

    if image_format not in IMAGE_FORMATS:
        return jsonify({"error": "Upload a PNG, JPEG, GIF, or WebP image."}), 400

    mime_type = IMAGE_FORMATS[image_format][1]
    image_alt = secure_filename(os.path.splitext(uploaded_file.filename)[0]) or "image"
    encoded_image = base64.b64encode(content).decode("ascii")
    image_markdown = f"![{image_alt}](data:{mime_type};base64,{encoded_image})"
    return jsonify({"markdown": image_markdown})


@app.errorhandler(413)
def file_too_large(_error):
    return jsonify({"error": "The request exceeds the 20 MB limit."}), 413


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)

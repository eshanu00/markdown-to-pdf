MAX_CONTENT_LENGTH = 20 * 1024 * 1024
MAX_MARKDOWN_LENGTH = 15 * 1024 * 1024
MAX_UPLOAD_FILE_BYTES = 10 * 1024 * 1024
MAX_WATERMARK_IMAGE_BYTES = 5 * 1024 * 1024
MAX_IMAGE_PIXELS = 25_000_000

IMAGE_FORMATS = {
    "PNG": ("png", "image/png"),
    "JPEG": ("jpg", "image/jpeg"),
    "GIF": ("gif", "image/gif"),
    "WEBP": ("webp", "image/webp"),
}

MARKDOWN_EXTENSIONS = [
    "tables",
    "fenced_code",
    "codehilite",
    "toc",
    "sane_lists",
    "attr_list",
    "nl2br",
]

FOOTER = "&copy; 2026 eshanu00 &middot; Licensed under the MIT License."
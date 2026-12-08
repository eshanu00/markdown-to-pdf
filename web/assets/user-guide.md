# Markdown to PDF User Guide

Use this guide as a quick walkthrough of the editor and its PDF options.
You can edit it, preview the changes, and export it as a PDF.

## Create a document

1. Type or paste Markdown in the **Markdown** editor, or upload a `.md`,
   `.markdown`, or `.txt` file.
2. The **Preview** panel updates as you edit.
3. Set a document title and filename, then choose the PDF page size,
   orientation, margins, font size, and accent color.
4. Select **Convert to PDF** to download your document.

## Add images

Select **Upload images** and choose one or more PNG, JPEG, GIF, or WebP files.
The app validates each image in memory and embeds it in the Markdown editor.
Images appear in the preview and exported PDF, but are not saved to disk by
the app. Image data is sent to the server for preview and PDF processing.

The generated Markdown reference looks like this:

```markdown
![Description of the image](data:image/png;base64,...)
```

Uploaded Markdown files are also read only for processing and are not saved by
the app. Content remains in the editor until you replace it or reload the page.
Your hosting provider may have separate logging or retention policies.

## Markdown examples

### Text and lists

Write **bold text**, *italic text*, or a [link](https://example.com).

- List item
- Another item

### Table

| Format | Supported |
| --- | --- |
| Tables | Yes |
| Fenced code blocks | Yes |

### Code

```python
def greet(name):
    return f"Hello, {name}!"
```

## PDF settings

- **Reset settings:** Restore the default PDF options without changing the Markdown content
- **Page size:** A4, Letter, Legal, or custom width and height in millimeters or inches
- **Document title:** Sets the PDF HTML title and browser tab title
- **Filename:** Sets the downloaded PDF filename; defaults to `document`
- **Orientation:** Portrait or landscape
- **Margins:** Choose from 10 mm to 30 mm
- **Footer:** Add optional text, choose left/center/right alignment, and select
  no page number, `Page X`, or `Page X of Y`
- **Watermark:** Add a centered, translucent text or image watermark over the content
  on each PDF page. Text watermarks are rendered to PNG images and rotated.
- **Font size:** Adjust the document text size
- **Accent color:** Set the heading and link color

The original Markdown remains available in the editor until you replace it
or reload the page.

const markdownInput = document.querySelector("#markdown");
const preview = document.querySelector("#preview");
const previewStatus = document.querySelector("#previewStatus");
const characterCount = document.querySelector("#characterCount");
const fontSize = document.querySelector("#fontSize");
const fontSizeOutput = document.querySelector("#fontSizeOutput");
const status = document.querySelector("#status");
const convertButton = document.querySelector("#convertButton");
const previewPdfButton = document.querySelector("#previewPdfButton");
const pdfPreviewDialog = document.querySelector("#pdfPreviewDialog");
const pdfPreviewFrame = document.querySelector("#pdfPreviewFrame");
const closePdfPreview = document.querySelector("#closePdfPreview");
const resetSettingsButton = document.querySelector("#resetSettingsButton");
const themeStylesheet = document.querySelector("#themeStylesheet");
const themeToggleInput = document.querySelector("#themeToggleInput");
const systemThemePreference = window.matchMedia("(prefers-color-scheme: dark)");
const themeStorageKey = "markdown-to-pdf-theme";
const defaultSettings = window.DEFAULT_SETTINGS;
const documentTitleInput = document.querySelector("#documentTitle");
const pageSize = document.querySelector("#pageSize");
const orientation = document.querySelector("#orientation");
const customPageSizeFields = document.querySelector("#customPageSizeFields");
const customPageWidth = document.querySelector("#customPageWidth");
const customPageHeight = document.querySelector("#customPageHeight");
const customPageUnit = document.querySelector("#customPageUnit");
const watermarkType = document.querySelector("#watermarkType");
const watermarkTextField = document.querySelector("#watermarkTextField");
const watermarkText = document.querySelector("#watermarkText");
const watermarkImageField = document.querySelector("#watermarkImageField");
const watermarkImageInput = document.querySelector("#watermarkImage");
const replaceExampleDialog = document.querySelector("#replaceExampleDialog");
const confirmLoadExample = document.querySelector("#confirmLoadExample");
let previewTimer;
let markdownDirty = false;
let watermarkImageDataUrl = "";
let pdfPreviewObjectUrl = "";

function setStatus(message, kind = "") {
    status.textContent = message;
    status.className = `status${kind ? ` ${kind}` : ""}`;
}

async function responseError(response, fallback) {
    const body = await response.text();
    try {
        const payload = JSON.parse(body);
        if (typeof payload.error === "string") return payload.error;
    } catch (error) {
        if (!(error instanceof SyntaxError)) throw error;
    }
    return `${fallback} (HTTP ${response.status}).`;
}

function updateCharacterCount() {
    const count = markdownInput.value.length;
    characterCount.textContent = `${count.toLocaleString()} character${count === 1 ? "" : "s"}`;
}

async function updatePreview() {
    updateCharacterCount();
    const markdown = markdownInput.value;
    if (!markdown.trim()) {
        preview.innerHTML = '<p class="preview-placeholder">Start typing or upload a Markdown file.</p>';
        previewStatus.textContent = "Ready";
        return;
    }

    previewStatus.textContent = "Updating...";
    try {
        const response = await fetch("/api/preview", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ markdown })
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || "Preview failed.");
        preview.innerHTML = data.html;
        previewStatus.textContent = "Live";
    } catch (error) {
        previewStatus.textContent = "Preview error";
        setStatus(error.message, "error");
    }
}

function schedulePreview() {
    window.clearTimeout(previewTimer);
    previewTimer = window.setTimeout(updatePreview, 250);
}

async function loadExample() {
    const response = await fetch("/web/assets/user-guide.md", { cache: "no-store" });
    if (!response.ok) throw new Error("Could not load the example user guide.");
    markdownInput.value = await response.text();
    markdownDirty = false;
    document.querySelector("#filename").value = "markdown-to-pdf-user-guide";
    documentTitleInput.value = "Markdown to PDF User Guide";
    await updatePreview();
    setStatus("User guide loaded as the example document.", "success");
}

markdownInput.addEventListener("input", () => {
    markdownDirty = true;
    schedulePreview();
});
fontSize.addEventListener("input", () => {
    fontSizeOutput.value = fontSize.value;
});

function updateCustomPageSizeFields() {
    const isCustom = pageSize.value === "Custom";
    customPageSizeFields.hidden = !isCustom;
    orientation.disabled = isCustom;
}

function updateCustomPageUnit() {
    const previousUnit = customPageUnit.dataset.previousUnit || customPageUnit.value;
    const currentUnit = customPageUnit.value;
    if (previousUnit !== currentUnit) {
        const conversion = previousUnit === "mm" ? 1 / 25.4 : 25.4;
        const precision = currentUnit === "mm" ? 1 : 2;
        for (const input of [customPageWidth, customPageHeight]) {
            input.value = (Number(input.value) * conversion).toFixed(precision);
        }
    }

    customPageUnit.dataset.previousUnit = currentUnit;
    const max = currentUnit === "mm" ? "2000" : "78.74";
    const min = currentUnit === "mm" ? "1" : "0.04";
    const step = currentUnit === "mm" ? "0.1" : "0.01";
    for (const input of [customPageWidth, customPageHeight]) {
        input.min = min;
        input.max = max;
        input.step = step;
    }
}

function updateWatermarkFields() {
    watermarkTextField.hidden = watermarkType.value !== "text";
    watermarkImageField.hidden = watermarkType.value !== "image";
}

function applyDefaultSettings(showStatus = false) {
    const filenameInput = document.querySelector("#filename");
    filenameInput.value = defaultSettings.filename;
    documentTitleInput.value = defaultSettings.documentTitle;
    pageSize.value = defaultSettings.pageSize;
    orientation.value = defaultSettings.orientation;
    customPageWidth.value = defaultSettings.customPageWidth;
    customPageHeight.value = defaultSettings.customPageHeight;
    customPageUnit.value = defaultSettings.customPageUnit;
    customPageUnit.dataset.previousUnit = defaultSettings.customPageUnit;
    document.querySelector("#margin").value = defaultSettings.margin;
    document.querySelector("#footerText").value = defaultSettings.footerText;
    document.querySelector("#footerPageNumber").value = defaultSettings.footerPageNumber;
    document.querySelector("#footerAlignment").value = defaultSettings.footerAlignment;
    watermarkType.value = defaultSettings.watermarkType;
    watermarkText.value = defaultSettings.watermarkText;
    watermarkImageDataUrl = "";
    watermarkImageInput.value = "";
    fontSize.value = defaultSettings.fontSize;
    fontSizeOutput.value = fontSize.value;
    document.querySelector("#accent").value = defaultSettings.accent;

    updateCustomPageSizeFields();
    updateCustomPageUnit();
    updateWatermarkFields();
    if (showStatus) setStatus("Settings reset to defaults.", "success");
}

function readFileAsDataUrl(file) {
    return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.addEventListener("load", () => {
            if (typeof reader.result !== "string") {
                reject(new Error("Could not read the watermark image."));
                return;
            }
            resolve(reader.result);
        });
        reader.addEventListener("error", () => {
            reject(reader.error || new Error("Could not read the watermark image."));
        });
        reader.readAsDataURL(file);
    });
}

pageSize.addEventListener("change", updateCustomPageSizeFields);
customPageUnit.addEventListener("change", updateCustomPageUnit);
watermarkType.addEventListener("change", updateWatermarkFields);
resetSettingsButton.addEventListener("click", () => applyDefaultSettings(true));
applyDefaultSettings();

async function confirmAndLoadExample() {
    try {
        await loadExample();
    } catch (error) {
        setStatus(error.message, "error");
    }
}

document.querySelector("#exampleButton").addEventListener("click", () => {
    if (markdownDirty) {
        replaceExampleDialog.showModal();
    } else {
        confirmAndLoadExample();
    }
});

function applyTheme(isDark) {
    const theme = isDark ? "dark" : "light";
    themeStylesheet.href = `/web/css/${theme}.css`;
    themeToggleInput.checked = isDark;
}

const savedTheme = localStorage.getItem(themeStorageKey);
let hasManualThemeChoice = savedTheme === "dark" || savedTheme === "light";
applyTheme(hasManualThemeChoice ? savedTheme === "dark" : systemThemePreference.matches);
systemThemePreference.addEventListener("change", (event) => {
    if (!hasManualThemeChoice) applyTheme(event.matches);
});
themeToggleInput.addEventListener("change", () => {
    hasManualThemeChoice = true;
    const theme = themeToggleInput.checked ? "dark" : "light";
    applyTheme(themeToggleInput.checked);
    localStorage.setItem(themeStorageKey, theme);
});

confirmLoadExample.addEventListener("click", () => {
    confirmAndLoadExample();
});

document.querySelector("#fileInput").addEventListener("change", async (event) => {
    const file = event.target.files[0];
    if (!file) return;
    setStatus("Uploading...");
    const formData = new FormData();
    formData.append("file", file);

    try {
        const response = await fetch("/api/upload", {
            method: "POST",
            body: formData
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || "Upload failed.");
        markdownInput.value = data.markdown;
        markdownDirty = true;
        document.querySelector("#filename").value = data.filename;
        documentTitleInput.value = data.filename;
        setStatus(`Loaded ${file.name}`, "success");
        schedulePreview();
    } catch (error) {
        setStatus(error.message, "error");
    } finally {
        event.target.value = "";
    }
});

document.querySelector("#imageInput").addEventListener("change", async (event) => {
    const files = Array.from(event.target.files);
    if (!files.length) return;

    const snippets = [];
    try {
        for (const file of files) {
            setStatus(`Uploading ${file.name}...`);
            const formData = new FormData();
            formData.append("image", file);
            const response = await fetch("/api/upload-image", {
                method: "POST",
                body: formData
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || `Could not upload ${file.name}.`);
            snippets.push(data.markdown);
        }

        const insertion = `${markdownInput.value.trimEnd()}${markdownInput.value.trim() ? "\n\n" : ""}${snippets.join("\n\n")}\n`;
        markdownInput.value = insertion;
        markdownDirty = true;
        setStatus(`${files.length} image${files.length === 1 ? "" : "s"} uploaded.`, "success");
        schedulePreview();
    } catch (error) {
        setStatus(error.message, "error");
    } finally {
        event.target.value = "";
    }
});

watermarkImageInput.addEventListener("change", async (event) => {
    const file = event.target.files[0];
    watermarkImageDataUrl = "";
    if (!file) return;
    if (!file.size) {
        setStatus("The watermark image is empty.", "error");
        event.target.value = "";
        return;
    }
    if (file.size > 5 * 1024 * 1024) {
        setStatus("Watermark images must be 5 MB or smaller.", "error");
        event.target.value = "";
        return;
    }

    try {
        watermarkImageDataUrl = await readFileAsDataUrl(file);
        setStatus(`${file.name} selected as the watermark image.`, "success");
    } catch (error) {
        setStatus(error.message, "error");
        event.target.value = "";
    }
});

function validateConversionInputs() {
    const markdown = markdownInput.value;
    if (!markdown.trim()) {
        setStatus("Add Markdown before converting.", "error");
        markdownInput.focus();
        return null;
    }
    if (pageSize.value === "Custom" &&
        (!customPageWidth.reportValidity() || !customPageHeight.reportValidity())) {
        setStatus("Enter valid custom page dimensions.", "error");
        return null;
    }
    if (watermarkType.value === "text" && !watermarkText.value.trim()) {
        setStatus("Enter text for the watermark.", "error");
        watermarkText.focus();
        return null;
    }
    if (watermarkType.value === "image" && !watermarkImageDataUrl) {
        setStatus("Select an image for the watermark.", "error");
        watermarkImageInput.focus();
        return null;
    }

    return markdown;
}

function conversionPayload(markdown, previewFirstPage) {
    return {
        markdown,
        filename: document.querySelector("#filename").value,
        title: documentTitleInput.value,
        pageSize: pageSize.value,
        customWidth: pageSize.value === "Custom" ? Number(customPageWidth.value) : null,
        customHeight: pageSize.value === "Custom" ? Number(customPageHeight.value) : null,
        customUnit: customPageUnit.value,
        orientation: orientation.value,
        margin: document.querySelector("#margin").value,
        footerText: document.querySelector("#footerText").value,
        footerPageNumber: document.querySelector("#footerPageNumber").value,
        footerAlignment: document.querySelector("#footerAlignment").value,
        watermarkType: watermarkType.value,
        watermarkText: watermarkType.value === "text" ? watermarkText.value : "",
        watermarkImage: watermarkType.value === "image" ? watermarkImageDataUrl : "",
        previewFirstPage,
        fontSize: Number(fontSize.value),
        accent: document.querySelector("#accent").value
    };
}

async function requestPdf(markdown, previewFirstPage) {
    const response = await fetch("/api/convert", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(conversionPayload(markdown, previewFirstPage))
    });
    if (!response.ok) {
        throw new Error(await responseError(response, "PDF conversion failed."));
    }

    const contentType = (response.headers.get("Content-Type") || "")
        .split(";", 1)[0]
        .trim()
        .toLowerCase();
    if (contentType !== "application/pdf") {
        throw new Error("The server response was not a PDF file.");
    }

    const blob = await response.blob();
    if (blob.size === 0 || await blob.slice(0, 5).text() !== "%PDF-") {
        throw new Error("The downloaded file is empty or is not a valid PDF.");
    }

    const disposition = response.headers.get("Content-Disposition") || "";
    const filenameMatch = disposition.match(/filename="?([^"]+)"?/i);
    return {
        blob,
        filename: filenameMatch ? filenameMatch[1] : "document.pdf"
    };
}

function downloadPdf(blob, filename) {
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function generatePdf(previewOnly) {
    const markdown = validateConversionInputs();
    if (markdown === null) return;

    convertButton.disabled = true;
    previewPdfButton.disabled = true;
    setStatus(previewOnly ? "Generating PDF preview..." : "Generating PDF...");
    try {
        const { blob, filename } = await requestPdf(markdown, previewOnly);
        if (previewOnly) {
            pdfPreviewObjectUrl = URL.createObjectURL(blob);
            pdfPreviewFrame.src = `${pdfPreviewObjectUrl}#page=1&toolbar=0&navpanes=0`;
            pdfPreviewDialog.showModal();
            setStatus("PDF preview ready.", "success");
        } else {
            downloadPdf(blob, filename);
            setStatus("PDF generated successfully.", "success");
        }
    } catch (error) {
        setStatus(error.message, "error");
    } finally {
        convertButton.disabled = false;
        previewPdfButton.disabled = false;
    }
}

convertButton.addEventListener("click", () => generatePdf(false));
previewPdfButton.addEventListener("click", () => generatePdf(true));
closePdfPreview.addEventListener("click", () => pdfPreviewDialog.close());
pdfPreviewDialog.addEventListener("close", () => {
    pdfPreviewFrame.src = "about:blank";
    if (pdfPreviewObjectUrl) {
        URL.revokeObjectURL(pdfPreviewObjectUrl);
        pdfPreviewObjectUrl = "";
    }
});

loadExample().catch((error) => {
    setStatus(error.message, "error");
});

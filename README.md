# Markdown to PDF Converter

![Markdown to PDF application screenshot](Images/Screenshot.png)

Installation and deployment instructions only. For application instructions,
see the [User Guide](web/assets/user-guide.md); this same guide is loaded as the web
app's default example.

Application limits, supported image formats, and Markdown extensions are
configured in [config.py](config.py).

## Requirements

- Python 3.10 or newer
- `pip`
- For PDF generation, install either:
  - Chrome, Chromium, or Microsoft Edge; or
  - WeasyPrint's required native libraries for your operating system
- For production deployment on Linux: systemd and Gunicorn (included in
  `requirements.txt`)

## Local installation

Run these commands from the project directory.

### Windows (PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python app.py
```

Open <http://127.0.0.1:5000>. If PowerShell blocks virtual-environment
activation, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`
in the current PowerShell session, then activate again.

### Linux or macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python app.py
```

Open <http://127.0.0.1:5000>. The built-in Flask server is for local
development only.

## Linux production deployment (systemd)

The included [app.service](app.service) expects the project
at `/opt/markdown-to-pdf`, the service account `markdown-pdf`, and Gunicorn
to listen on `127.0.0.1:8000`.

1. Install the system packages required by Python, `venv`, and your chosen
   PDF renderer. If using WeasyPrint, install its GTK/Pango dependencies.
   If using the browser fallback, install Chrome/Chromium/Edge system-wide.
2. Copy the project source to `/opt/markdown-to-pdf`. Do not copy a Windows
   or development `.venv`; create a virtual environment on the target Linux
   host.
3. Create the service account and install Python dependencies:

   ```bash
   sudo useradd --system --no-create-home --shell /usr/sbin/nologin markdown-pdf
   sudo python3 -m venv /opt/markdown-to-pdf/.venv
   sudo /opt/markdown-to-pdf/.venv/bin/pip install --upgrade pip
   sudo /opt/markdown-to-pdf/.venv/bin/pip install -r /opt/markdown-to-pdf/requirements.txt
   ```

4. Grant the service account read access to application files:

   ```bash
   sudo chown -R root:markdown-pdf /opt/markdown-to-pdf
   sudo chmod -R g+rX /opt/markdown-to-pdf
   ```

5. Install and start the systemd unit:

   ```bash
   sudo cp /opt/markdown-to-pdf/app.service /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl enable --now app.service
   sudo systemctl status app.service
   ```

6. Configure a TLS-enabled reverse proxy to forward requests to
   `127.0.0.1:8000`. Do not expose the Gunicorn port directly to the internet.

Check logs with:

```bash
sudo journalctl -u app.service -f
```

Uploaded Markdown and image files are processed without being saved to
persistent storage by the app. The hosting provider may have its own logging
or retention policies. After updating the source or dependencies, restart the
service with `sudo systemctl restart app.service`.

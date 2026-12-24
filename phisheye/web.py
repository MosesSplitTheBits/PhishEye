"""The website. Run it with: uvicorn phisheye.web:app --reload"""

from pathlib import Path

from fastapi import FastAPI, Form, Request, UploadFile
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from phisheye.scanner import scan_email

MAX_EMAIL_BYTES = 10 * 1024 * 1024  # 10 MB

# The four layers, in the order the result page shows them.
LAYERS = {
    "identity": "Who sent it?",
    "links": "Where does it lead?",
    "attachments": "What does it carry?",
    "content": "What does it say?",
}

FOLDER = Path(__file__).parent
app = FastAPI(title="PhishEye")
app.mount("/static", StaticFiles(directory=FOLDER / "static"))
templates = Jinja2Templates(directory=FOLDER / "templates")


@app.get("/health")
def health():
    """The load balancer calls this to check that the server is alive."""
    return {"status": "ok"}


@app.get("/")
def scan_page(request: Request):
    return templates.TemplateResponse(request, "scan.html")


@app.post("/scan")
def scan(request: Request, file: UploadFile | None = None, source: str = Form("")):
    """Scan the uploaded file, or the pasted text if there is no file."""
    raw = file.file.read(MAX_EMAIL_BYTES + 1) if file else b""
    raw = raw or source.strip().encode()

    if not raw:
        return show_error(request, "Choose a file or paste an email first.", 400)
    if len(raw) > MAX_EMAIL_BYTES:
        return show_error(request, "This email is larger than 10 MB.", 413)

    return templates.TemplateResponse(request, "result.html", {"result": scan_email(raw), "layers": LAYERS})


def show_error(request: Request, message: str, status_code: int):
    """The scan page again, with a message above the form."""
    return templates.TemplateResponse(request, "scan.html", {"error": message}, status_code=status_code)

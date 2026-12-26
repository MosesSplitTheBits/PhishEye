"""The website. Run it with: uvicorn phisheye.web:app --reload --env-file .env"""

import logging
from pathlib import Path

from fastapi import FastAPI, Form, Request, UploadFile
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.exc import SQLAlchemyError

from phisheye.history import get_scan, latest_scans, save_scan
from phisheye.scanner import scan_email

MAX_EMAIL_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_SCAN_ID = 2**31 - 1  # the largest number the id column can hold

# The four categories, in the order the result page shows them.
CATEGORIES = {
    "identity": "Who sent it?",
    "links": "Where does it lead?",
    "attachments": "What does it carry?",
    "content": "What does it say?",
}

FOLDER = Path(__file__).parent
app = FastAPI(title="PhishEye")
app.mount("/static", StaticFiles(directory=FOLDER / "static"))
templates = Jinja2Templates(directory=FOLDER / "templates")
log = logging.getLogger("uvicorn.error")


@app.get("/health")
def health():
    """The load balancer calls this. It skips the database on purpose: if the database
    is down, both servers would look dead and the whole site would go offline."""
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

    result = scan_email(raw)
    if not result.sender:  # random text, or only part of an email
        return show_error(request, "This doesn't look like an email: it has no sender. Include the line that starts with From:", 400)
    log_findings(result)
    return show_result(request, result, saved=try_to_save(result))


def log_findings(result):
    """CloudWatch counts these lines per category, so keep the words in step with monitoring.tf.
    Only the names of the checks: nothing from the email goes to the logs."""
    found = sorted({f"{finding.category}/{finding.check}" for finding in result.findings})
    log.info("Scan finished: %s", ", ".join(found) or "nothing found")


def try_to_save(result) -> bool:
    """The user still gets the result when the database is down."""
    try:
        save_scan(result)
        return True
    except SQLAlchemyError as error:
        log.error("Could not save the scan: %s", error)
        return False


@app.get("/history")
def history_page(request: Request):
    return templates.TemplateResponse(request, "history.html", {"scans": latest_scans()})


@app.get("/history/{scan_id}")
def saved_scan_page(request: Request, scan_id: int):
    scan = get_scan(scan_id) if scan_id <= MAX_SCAN_ID else None
    if scan is None:
        return show_error(request, "This scan doesn't exist.", 404)
    return show_result(request, scan, saved=True)


@app.exception_handler(SQLAlchemyError)
def database_is_down(request: Request, error: SQLAlchemyError):
    """The history pages end up here when the database doesn't answer."""
    log.error("Database error: %s", error)
    return show_error(request, "The history isn't available right now. You can still scan emails.", 503)


def show_result(request: Request, result, saved: bool):
    """Works for a new scan and for a saved one, because both have the same field names."""
    return templates.TemplateResponse(request, "result.html", {"result": result, "categories": CATEGORIES, "saved": saved})


def show_error(request: Request, message: str, status_code: int):
    """The scan page again, with a message above the form."""
    return templates.TemplateResponse(request, "scan.html", {"error": message}, status_code=status_code)

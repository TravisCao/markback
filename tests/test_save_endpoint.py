import json
import re
import select
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from http.client import HTTPConnection
from pathlib import Path

from playwright.sync_api import Browser

from browser_helpers import select_text, write_review_page


SAVE_SERVER = Path(__file__).parents[1] / "assets" / "save-server.py"


@contextmanager
def running_save_endpoint(document: Path, *arguments: str) -> Iterator[dict]:
    process = start_save_endpoint(document, *arguments)
    try:
        yield read_readiness(process)
    finally:
        stop_endpoint(process)


def start_save_endpoint(document: Path, *arguments: str) -> subprocess.Popen[str]:
    return subprocess.Popen(
        [sys.executable, str(SAVE_SERVER), str(document), *arguments],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def read_readiness(process: subprocess.Popen[str]) -> dict:
    assert process.stdout is not None
    assert process.stderr is not None
    readable, _, _ = select.select([process.stdout], [], [], 2)
    if not readable:
        raise AssertionError("save endpoint did not report readiness")
    line = process.stdout.readline()
    if not line:
        raise AssertionError(process.stderr.read() or "save endpoint exited before readiness")
    return json.loads(line)


def stop_endpoint(process: subprocess.Popen[str]) -> None:
    if process.poll() is None:
        process.terminate()
        process.wait(timeout=2)


def available_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def post_sidecar(
    port: int, slug: str, body: bytes, document_identity: str | None
) -> tuple[int, dict]:
    connection = HTTPConnection("127.0.0.1", port, timeout=2)
    headers = {"content-type": "text/javascript"}
    if document_identity is not None:
        headers["x-markback-document-identity"] = document_identity
    connection.request("POST", f"/{slug}", body=body, headers=headers)
    response = connection.getresponse()
    payload = json.loads(response.read())
    connection.close()
    return response.status, payload


def test_concurrent_endpoints_bind_distinct_default_ports(tmp_path: Path) -> None:
    first_directory = tmp_path / "first"
    second_directory = tmp_path / "second"
    first_directory.mkdir()
    second_directory.mkdir()
    first_document = write_review_page(first_directory, slug="alpha")
    second_document = write_review_page(second_directory, slug="beta")

    first_process = start_save_endpoint(first_document)
    second_process = start_save_endpoint(second_document)
    try:
        first = read_readiness(first_process)
        second = read_readiness(second_process)
        assert first["port"] != second["port"]
        assert 8737 <= first["port"] <= 8836
        assert 8737 <= second["port"] <= 8836
        assert first["documentIdentity"] != second["documentIdentity"]
        assert first["sidecar"] == "alpha.annotations.js"
        assert second["sidecar"] == "beta.annotations.js"
        assert first["directory"] == str(first_document.parent.resolve())
        assert second["directory"] == str(second_document.parent.resolve())
        first_html = first_document.read_text(encoding="utf-8")
        second_html = second_document.read_text(encoding="utf-8")
        assert f'<meta name="save-port" content="{first["port"]}">' in first_html
        assert (
            f'<meta name="document-identity" content="{first["documentIdentity"]}">'
            in first_html
        )
        assert f'<meta name="save-port" content="{second["port"]}">' in second_html
        assert (
            f'<meta name="document-identity" content="{second["documentIdentity"]}">'
            in second_html
        )
    finally:
        stop_endpoint(first_process)
        stop_endpoint(second_process)


def test_endpoint_rejects_wrong_identity_and_writes_only_its_sidecar(
    tmp_path: Path,
) -> None:
    document = write_review_page(tmp_path, slug="alpha")
    sidecar = tmp_path / "alpha.annotations.js"
    unrelated = tmp_path / "beta.annotations.js"
    original_sidecar = sidecar.read_bytes()
    port = available_port()
    arguments = ("--port-start", str(port), "--port-end", str(port))
    body = b"window.__ANNOTATIONS__ = [];"

    with running_save_endpoint(document, *arguments) as endpoint:
        missing_status, _ = post_sidecar(port, "alpha", body, None)
        mismatch_status, _ = post_sidecar(port, "alpha", body, "wrong-identity")
        wrong_path_status, _ = post_sidecar(
            port, "beta", body, endpoint["documentIdentity"]
        )

        assert missing_status == 403
        assert mismatch_status == 403
        assert wrong_path_status == 404
        assert sidecar.read_bytes() == original_sidecar
        assert not unrelated.exists()

        valid_status, payload = post_sidecar(
            port, "alpha", body, endpoint["documentIdentity"]
        )

        assert valid_status == 200
        assert payload == {
            "sidecar": "alpha.annotations.js",
            "directory": str(tmp_path.resolve()),
        }
        assert sidecar.read_bytes() == body
        assert not unrelated.exists()


def test_two_review_documents_save_only_to_their_confirmed_destinations(
    browser: Browser, tmp_path: Path
) -> None:
    first_directory = tmp_path / "first"
    second_directory = tmp_path / "second"
    first_directory.mkdir()
    second_directory.mkdir()
    first_document = write_review_page(first_directory, slug="alpha")
    second_document = write_review_page(second_directory, slug="beta")

    with running_save_endpoint(first_document):
        with running_save_endpoint(second_document):
            first_page = browser.new_page()
            second_page = browser.new_page()
            try:
                first_page.goto(first_document.as_uri())
                second_page.goto(second_document.as_uri())

                select_text(first_page, "selected passage")
                first_page.locator("#selbtn").click()
                first_page.locator("#composerText").fill("Alpha document only.")
                first_page.locator("#composerSave").click()

                select_text(second_page, "selected passage")
                second_page.locator("#selbtn").click()
                second_page.locator("#composerText").fill("Beta document only.")
                second_page.locator("#composerSave").click()

                first_status = first_page.locator("#saveStatus")
                second_status = second_page.locator("#saveStatus")
                first_status.wait_for(state="visible")
                second_status.wait_for(state="visible")
                assert "alpha.annotations.js" in first_status.inner_text()
                assert "beta.annotations.js" in second_status.inner_text()
                assert re.search(r"\d{2}:\d{2}:\d{2}", first_status.inner_text())
                assert re.search(r"\d{2}:\d{2}:\d{2}", second_status.inner_text())
                assert first_status.get_attribute("title") == str(
                    first_directory.resolve()
                )
                assert second_status.get_attribute("title") == str(
                    second_directory.resolve()
                )
            finally:
                first_page.close()
                second_page.close()

    first_sidecar = (first_directory / "alpha.annotations.js").read_text(
        encoding="utf-8"
    )
    second_sidecar = (second_directory / "beta.annotations.js").read_text(
        encoding="utf-8"
    )
    assert "Alpha document only." in first_sidecar
    assert "Beta document only." not in first_sidecar
    assert "Beta document only." in second_sidecar
    assert "Alpha document only." not in second_sidecar


def test_mismatched_page_identity_never_reports_a_successful_save(
    browser: Browser, tmp_path: Path
) -> None:
    document = write_review_page(tmp_path, slug="identity-check")
    with running_save_endpoint(document) as endpoint:
        document = write_review_page(
            tmp_path,
            slug="identity-check",
            port=endpoint["port"],
            document_identity="wrong-identity",
        )
        sidecar = tmp_path / "identity-check.annotations.js"
        original_sidecar = sidecar.read_bytes()
        page = browser.new_page()
        try:
            page.goto(document.as_uri())
            select_text(page, "selected passage")
            page.locator("#selbtn").click()
            page.locator("#composerText").fill("Must not be written.")
            page.locator("#composerSave").click()

            status = page.locator("#saveStatus")
            status.wait_for(state="visible")
            assert status.inner_text() == "自动保存不可用——记得点 ⬇"
            assert not status.evaluate("element => element.classList.contains('ok')")
        finally:
            page.close()

    assert sidecar.read_bytes() == original_sidecar


def test_exhausted_port_range_fails_and_manual_fallback_remains_available(
    browser: Browser, tmp_path: Path
) -> None:
    document = write_review_page(tmp_path, slug="manual-fallback")
    with socket.socket() as occupied:
        occupied.bind(("127.0.0.1", 0))
        occupied.listen()
        port = occupied.getsockname()[1]
        result = subprocess.run(
            [
                sys.executable,
                str(SAVE_SERVER),
                str(document),
                "--port-start",
                str(port),
                "--port-end",
                str(port),
            ],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )

    assert result.returncode == 1
    assert f"no available port in range {port}-{port}" in result.stderr

    page = browser.new_page()
    try:
        page.goto(document.as_uri())
        assert page.locator("#exportBtn").is_visible()
        assert page.locator("#saveStatus").inner_text() == ""
        with page.expect_download() as download_info:
            page.locator("#exportBtn").click()
        assert download_info.value.suggested_filename == (
            "manual-fallback.annotations.js"
        )
    finally:
        page.close()


def test_inactive_endpoint_exits_releases_port_and_preserves_review_files(
    tmp_path: Path,
) -> None:
    document = write_review_page(tmp_path, slug="inactive")
    sidecar = tmp_path / "inactive.annotations.js"
    port = available_port()
    process = start_save_endpoint(
        document,
        "--port-start",
        str(port),
        "--port-end",
        str(port),
        "--inactivity-timeout",
        "0.1",
    )
    try:
        read_readiness(process)
        configured_document = document.read_bytes()
        original_sidecar = sidecar.read_bytes()

        assert process.wait(timeout=2) == 0
        assert document.read_bytes() == configured_document
        assert sidecar.read_bytes() == original_sidecar
        replacement_document = write_review_page(tmp_path, slug="replacement")
        with running_save_endpoint(
            replacement_document,
            "--port-start",
            str(port),
            "--port-end",
            str(port),
        ) as replacement:
            assert replacement["port"] == port
    finally:
        stop_endpoint(process)


def test_accepted_save_resets_inactivity_deadline(tmp_path: Path) -> None:
    document = write_review_page(tmp_path, slug="active")
    port = available_port()
    process = start_save_endpoint(
        document,
        "--port-start",
        str(port),
        "--port-end",
        str(port),
        "--inactivity-timeout",
        "0.6",
    )
    try:
        endpoint = read_readiness(process)
        time.sleep(0.4)

        status, _ = post_sidecar(
            port,
            "active",
            b"window.__ANNOTATIONS__ = [];",
            endpoint["documentIdentity"],
        )
        assert status == 200

        time.sleep(0.35)
        assert process.poll() is None
        assert process.wait(timeout=0.5) == 0
    finally:
        stop_endpoint(process)


def test_rejected_save_does_not_reset_inactivity_deadline(tmp_path: Path) -> None:
    document = write_review_page(tmp_path, slug="rejected")
    port = available_port()
    process = start_save_endpoint(
        document,
        "--port-start",
        str(port),
        "--port-end",
        str(port),
        "--inactivity-timeout",
        "0.6",
    )
    try:
        read_readiness(process)
        time.sleep(0.4)

        status, _ = post_sidecar(
            port,
            "rejected",
            b"window.__ANNOTATIONS__ = [];",
            "wrong-identity",
        )
        assert status == 403
        assert process.wait(timeout=0.35) == 0
    finally:
        stop_endpoint(process)


def test_page_retains_manual_fallback_after_endpoint_exits(
    browser: Browser, tmp_path: Path
) -> None:
    document = write_review_page(tmp_path, slug="expired")
    sidecar = tmp_path / "expired.annotations.js"
    original_sidecar = sidecar.read_bytes()
    process = start_save_endpoint(
        document,
        "--inactivity-timeout",
        "0.1",
    )
    try:
        read_readiness(process)
        assert process.wait(timeout=2) == 0
    finally:
        stop_endpoint(process)

    page = browser.new_page()
    try:
        page.goto(document.as_uri())
        select_text(page, "selected passage")
        page.locator("#selbtn").click()
        page.locator("#composerText").fill("Save after expiry.")
        page.locator("#composerSave").click()

        status = page.locator("#saveStatus")
        status.wait_for(state="visible")
        assert status.inner_text() == "自动保存不可用——记得点 ⬇"
        assert page.locator("#exportBtn").is_visible()
        with page.expect_download() as download_info:
            page.locator("#exportBtn").click()
        assert download_info.value.suggested_filename == "expired.annotations.js"
    finally:
        page.close()

    assert sidecar.read_bytes() == original_sidecar


def test_slow_save_request_cannot_prevent_endpoint_exit(tmp_path: Path) -> None:
    document = write_review_page(tmp_path, slug="stalled")
    sidecar = tmp_path / "stalled.annotations.js"
    original_sidecar = sidecar.read_bytes()
    port = available_port()
    process = start_save_endpoint(
        document,
        "--port-start",
        str(port),
        "--port-end",
        str(port),
        "--inactivity-timeout",
        "0.1",
    )
    try:
        endpoint = read_readiness(process)
        with socket.create_connection(("127.0.0.1", port), timeout=1) as client:
            client.sendall(
                (
                    "POST /stalled HTTP/1.1\r\n"
                    "Host: 127.0.0.1\r\n"
                    f"x-markback-document-identity: {endpoint['documentIdentity']}\r\n"
                    "Content-Length: 100000\r\n"
                    "\r\n"
                ).encode()
            )

            must_exit_by = time.monotonic() + 0.5
            while process.poll() is None and time.monotonic() < must_exit_by:
                client.sendall(b"x")
                time.sleep(0.02)

            assert process.poll() == 0
            assert process.stderr is not None
            assert process.stderr.read() == ""
            assert sidecar.read_bytes() == original_sidecar

        replacement_document = write_review_page(tmp_path, slug="replacement")
        with running_save_endpoint(
            replacement_document,
            "--port-start",
            str(port),
            "--port-end",
            str(port),
        ) as replacement:
            assert replacement["port"] == port
    finally:
        stop_endpoint(process)

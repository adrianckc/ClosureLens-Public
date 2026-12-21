"""Check the fixed, synthetic interview archive without needing the seven sibling checkouts."""

from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZipFile

KIT = Path(__file__).resolve().parent / "samples" / "SOC-Portfolio-v1.0.zip"
DIGEST = "4389d577a7d22f6ba837933c6a752a9c0013d207219ae8737087d8aaeef78b7d"


def verified_files():
    raw = KIT.read_bytes()
    if sha256(raw).hexdigest() != DIGEST:
        raise ValueError("The offline portfolio differs from the reviewed copy")
    with ZipFile(BytesIO(raw)) as z:
        members = z.infolist()
        if len(members) != 111 or sum(x.file_size for x in members) > 20_000_000:
            raise ValueError("Unexpected portfolio contents")
        files = {}
        for item in members:
            name = item.filename
            if (
                not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9._/-]*", name)
                or any(x in {"", ".", ".."} for x in name.split("/"))
                or item.external_attr >> 16 != 0o100644
                or name in files
            ):
                raise ValueError("Unexpected archive entry")
            files[name] = z.read(item)
    for prefix in ("", "replay/"):
        manifest = prefix + "SHA256SUMS"
        expected = "".join(
            f"{sha256(data).hexdigest()}  {path.removeprefix(prefix)}\n"
            for path, data in sorted(files.items())
            if path.startswith(prefix) and path != manifest
        )
        if files[manifest] != expected.encode("utf8"):
            raise ValueError("A portfolio manifest does not match the bundled files")
    for name in ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md"):
        if files.get(name) != (KIT.parents[1] / name).read_text(encoding="utf8").encode():
            raise ValueError(f"Missing or stale portfolio notice in {name}")
    return files


def exercise_portfolio(browser, case_review):
    """Check the extracted, offline presentation against live ClosureLens engine output."""
    files = verified_files()
    errors = []
    with TemporaryDirectory(prefix="soc portfolio ") as td:
        base = Path(td)
        for name, data in files.items():
            path = base / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(data)
        context = browser.new_context(offline=True, reduced_motion="reduce", service_workers="block")
        try:
            page = context.new_page()
            page.set_default_timeout(6000)
            page.on("pageerror", lambda error: errors.append(str(error)))
            context.on(
                "request",
                lambda req: (
                    errors.append("Unexpected request") if not req.url.startswith("file:") else None
                ),
            )
            page.goto((base / "index.html").as_uri())
            page.locator("#heading").get_by_text("ClosureLens", exact=True).wait_for()
            assert page.locator("#menu button").count() == 8
            views = 0
            for lang in ("zh-HK", "en"):
                if lang == "en":
                    page.locator("#language").click()
                assert page.locator("html").get_attribute("lang") == lang
                for entry in page.locator("#menu button").all():
                    entry.click()
                    project = page.locator("#heading").inner_text()
                    for index, choice in enumerate(page.locator(".choices button:visible").all()):
                        choice.click()
                        page.locator("#image").evaluate("im => im.decode()")
                        paths = page.locator("a").evaluate_all("a => a.map(e => e.getAttribute('href'))")
                        assert all(p in files for p in paths)
                        if project == "ClosureLens":
                            current = (case_review["previous"], case_review)[index]
                            assert page.locator("#metrics b").all_text_contents() == [
                                str(int(current["quality"])),
                                str(sum(not x for x in current["gates"].values())),
                                str(current["claims"][0]["observed"]),
                            ]
                            suffix = "-early" if index == 0 else ""
                            assert f"reports/ClosureLens{suffix}-{lang}.pdf" in paths
                        views += 1
            assert views == 34
            assert not errors, errors
        finally:
            context.close()
    print("Offline portfolio OK · 17 views in two languages · ClosureLens snapshots agree")


if __name__ == "__main__":
    print(len(verified_files()), "verified files", DIGEST)

"""pr_stack.py page draws the stack of pull requests of a spec directory."""

import json
import re

from stack_repo import SPEC, run
from support import write


def data_of(page: str) -> dict:
    found = re.search(r"const data=(\{.*?\});\n", page)
    assert found, "the page holds no data"
    return json.loads(found.group(1))


def test_writes_the_page_in_the_view_folder_of_the_runs(repo):
    result = run(repo, "page", SPEC)

    path = repo / ".specify/workflows/runs/opsmill-view/ifc-42-split-feature-stack.html"
    assert result.stdout.strip() == str(path.resolve())
    assert path.read_text().startswith("<title>IFC-42 delivery stack</title>")


def test_draws_one_stack_and_one_isolated_pull_request(repo, complete):
    write(repo / "dev/jira.yml", 'cloud: "https://example.atlassian.net/"\n')
    run(repo, "start", SPEC, "all")
    complete("A")
    out = repo.parent / "page.html"

    run(repo, "page", SPEC, str(out))

    data = data_of(out.read_text())
    assert data["key"] == "IFC-42"
    assert data["title"] == "Split feature"
    assert data["trunk"] == "develop"
    assert data["feature"] == "ifc-42-split-feature"
    assert [g["iso"] for g in data["groups"]] == [False, True]
    first, second = data["groups"][0]["prs"]
    assert first | {"lines": None} == {
        "l": "A",
        "n": "Storage layer",
        "j": "IFC-43",
        "ju": "https://example.atlassian.net/browse/IFC-43",
        "b": "ifc-42-a-storage-layer",
        "s": "implemented",
        "lines": None,
        "est": "300 changed lines",
        "open": [],
        "done": ["T001", "T002"],
        "cl": False,
        "pr": "",
        "pu": "",
    }
    assert first["lines"] > 0
    assert (second["s"], second["lines"], second["open"], second["cl"]) == (
        "next",
        None,
        ["T003", "T004"],
        True,
    )
    assert data["groups"][1]["prs"][0]["s"] == "to do"


def test_escapes_the_text_of_tasks_md_in_the_script(repo):
    text = (repo / SPEC / "tasks.md").read_text().replace("Callers", "</script><b>x")
    write(repo / SPEC / "tasks.md", text)
    out = repo.parent / "page.html"

    run(repo, "page", SPEC, str(out))

    page = out.read_text()
    assert "</script><b>" not in page
    assert data_of(page)["groups"][0]["prs"][1]["n"] == "</script><b>x"


def test_never_fails_the_run_that_asks_for_it(repo):
    result = run(repo, "page", "specs/missing")

    assert result.returncode == 0
    assert result.stderr.startswith("no tracking page: ")

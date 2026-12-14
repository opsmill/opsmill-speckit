#!/usr/bin/env python3
"""Draw where a feature is in the opsmill workflows, as one HTML page per feature.

Usage: workflow_view.py [RUN_ID]    (default: the most recent run of the project)

The page shows the phases of opsmill-prep and opsmill-implement as a graph:
what ran, what runs now, the transitions that can follow, each loop with its
pass count and its maximum, and the steps that stop a run. The graph comes
from the workflow files, and the state from the runs that worked on the
feature. The script prints the path of the page and the path of the file that
holds the URL of the page once it is published.

The page is a view: a failure of this script never changes a run.
"""

import html
import json
import re
import sys
from datetime import datetime
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from workflow_result import last_line, verdicts  # noqa: E402

RUNS = Path(".specify/workflows/runs")
WORKFLOWS = Path(".specify/workflows")
VIEWS = RUNS / "opsmill-view"
TEMPLATE = Path(__file__).resolve().parent / "workflow_view.html"
# The workflows drawn on a feature page, in order. opsmill-auto runs them one
# after the other, so its file links the two when it is installed.
FRAMES = ("opsmill-prep", "opsmill-implement")
AUTO = "opsmill-auto"
# The verdicts that the conditions of the workflows test, as the label of the
# transition they select. An unknown verdict keeps the text after its colon.
LABELS = {
    "CRITIQUE_VERDICT: RETHINK": "RETHINK",
    "ALIGNMENT: SIGNIFICANT_DRIFT": "DRIFT",
    "ALIGNMENT: UNREACHABLE": "PRD unreadable",
}
CONDITION = re.compile(
    r"(not\s*\(\s*)?steps\.([\w-]+)\.output\.stdout"
    r"(?:\s*\|\s*default\([^)]*\))?\s*\|\s*contains\('([^']*)'\)"
)
STOP = re.compile(r"\b(BLOCKED|INCOMPLETE): ")
# A shell step that ends the run with an error.
FAILS = re.compile(r"\bexit [1-9]")
SPEC_FILES = (
    "spec.md",
    "plan.md",
    "research.md",
    "data-model.md",
    "tasks.md",
    "alignment-check.md",
    "opsmill-implement-report.md",
)


def label_of(verdict: str) -> str:
    return LABELS.get(verdict, verdict.split(": ", 1)[-1])


def tested(condition: object) -> list[tuple[str, str]]:
    """The `(step, verdict)` pairs that a condition requires, negated ones left out."""
    return [
        (match.group(2), match.group(3))
        for match in CONDITION.finditer(str(condition or ""))
        if not match.group(1)
    ]


def negated(condition: object) -> bool:
    """Whether a condition requires that a verdict is absent."""
    return any(match.group(1) for match in CONDITION.finditer(str(condition or "")))


def stops(steps: list) -> bool:
    """Whether a list of steps only stops the run."""
    return bool(steps) and all(
        step.get("type") == "shell" and FAILS.search(str(step.get("run", "")))
        for step in steps
    )


def load(workflow_id: str) -> dict | None:
    path = WORKFLOWS / workflow_id / "workflow.yml"
    return yaml.safe_load(path.read_text()) if path.exists() else None


class Graph:
    """The phases of the workflows and the transitions between them."""

    def __init__(self) -> None:
        self.nodes: dict[str, dict] = {}
        self.edges: list[dict] = []
        self.frames: list[str] = []
        self.loops: list[dict] = []
        self.jumps: list[dict] = []
        self.by_step: dict[str, str] = {}
        self.stop_steps: dict[str, str] = {}
        self.pending_guards: dict[str, list[str]] = {}

    def node(self, frame: str, node_id: str, kind: str, label: str) -> str:
        key = f"{frame}/{node_id}"
        self.nodes.setdefault(
            key, {"id": key, "frame": frame, "kind": kind, "label": label}
        )
        return key

    def edge(self, source: str, target: str, kind: str, label: str = "") -> dict:
        edge = {"source": source, "target": target, "kind": kind, "label": label}
        if edge not in self.edges:
            self.edges.append(edge)
        return edge

    def join(self, tails: list, target: str) -> None:
        for source, key in tails:
            if isinstance(source, dict):
                source["target"] = target
                self.jumps.append(source)
            else:
                self.edge(source, target, "main" if key is None else "rework")

    def exit(self, frame: str, sources: list[str], step: dict, label: str) -> list[dict]:
        found = STOP.search(str(step.get("run", "")))
        kind = found.group(1) if found else "BLOCKED"
        exit_id = self.node(frame, f"exit-{kind.lower()}", "stop", kind)
        self.stop_steps[step["id"]] = exit_id
        return [self.edge(source, exit_id, "exit", label) for source in sources]

    def walk(self, steps: list, tails: list, frame: str, loop: dict | None) -> list:
        """Add the steps to the graph and return the ends that the next step follows."""
        for step in steps or []:
            kind = step.get("type", "command")
            if "command" in step:
                node = self.node(frame, step["id"], "agent", step["id"])
                self.by_step[step["id"]] = node
                main = all(key is None for _, key in tails)
                for check in self.pending_guards.pop(frame, []) if main else []:
                    self.nodes[node]["guard_before"] = True
                    self.stop_steps[check] = node
                if loop is not None:
                    loop["nodes"].append(node)
                self.join(tails, node)
                tails = [(node, None)]
            elif kind == "workflow":
                nested = load(str(step.get("workflow")))
                if nested is not None:
                    self.frames.append(step["workflow"])
                    tails = self.walk(nested.get("steps"), tails, step["workflow"], None)
            elif kind == "shell" and FAILS.search(str(step.get("run", ""))):
                self.check(frame, tails, step)
            elif kind == "if":
                tails = self.branch(step, tails, frame, loop)
            elif kind == "do-while":
                pairs = tested(step.get("condition"))
                inner = {
                    "id": step["id"],
                    "max": step.get("max_iterations"),
                    "key": pairs[0] if pairs else None,
                    "nodes": [],
                }
                self.loops.append(inner)
                tails = self.walk(step.get("steps"), tails, frame, inner)
                if inner["key"] is None and inner["nodes"]:
                    last = inner["nodes"][-1]
                    self.edge(last, inner["nodes"][0], "loop", "")["loop"] = inner["id"]
        return tails

    def check(self, frame: str, tails: list, step: dict) -> None:
        """A step that stops the run when a phase left something wrong.

        A check of the output of a phase is a transition to the stop. Any
        other check is a mark on the phase before it in the same workflow, or
        on the next one when it runs first.
        """
        read = [
            self.by_step[name]
            for name in re.findall(r"steps\.([\w-]+)\.output", json.dumps(step))
            if name in self.by_step
        ]
        if read:
            self.exit(frame, read, step, "")
            return
        before = [
            source
            for source, _ in tails
            if isinstance(source, str) and self.nodes[source]["frame"] == frame
        ]
        for source in before:
            self.nodes[source]["guard"] = True
            self.stop_steps[step["id"]] = source
        if not before:
            self.pending_guards.setdefault(frame, []).append(step["id"])

    def branch(self, step: dict, tails: list, frame: str, loop: dict | None) -> list:
        then, other = step.get("then") or [], step.get("else") or []
        pairs = tested(step.get("condition"))
        if stops(then):
            for check in then:
                if pairs:
                    for source, verdict in pairs:
                        jump = {"step": source, "frame": frame, "label": label_of(verdict),
                                "stop": check, "key": (source, verdict)}
                        self.jumps.append(jump)
                else:
                    self.check(frame, tails, check)
            return tails
        if stops(other):
            for check in other:
                self.check(frame, tails, check)
            return self.walk(then, tails, frame, loop)
        if not pairs and negated(step.get("condition")) and not other:
            # The other way leads to the stop step that tests the same verdict.
            return self.walk(then, tails, frame, loop)
        if not pairs:
            return self.walk(then, tails, frame, loop) + self.walk(other, tails, frame, loop)
        key = pairs[0]
        inside = [tail for tail in tails if tail[1] == key]
        if not inside:
            inside = [({"step": key[0], "frame": frame, "label": label_of(key[1]),
                        "key": key}, key)]
        taken = [(node, key) for node, _ in self.walk(then, inside, frame, loop)]
        rest = self.walk(other, [tail for tail in tails if tail[1] != key], frame, loop)
        return taken + rest

    def resolve(self) -> None:
        """Draw the transitions that leave a step defined later in its workflow."""
        for jump in self.jumps:
            source = self.by_step.get(jump["step"])
            if source is None:
                continue
            if "stop" in jump:
                found = self.exit(jump["frame"], [source], jump["stop"], jump["label"])
            elif "target" in jump:
                found = [self.edge(source, jump["target"], "loop", jump["label"])]
            else:
                continue
            for edge in found:
                for loop in self.loops:
                    if loop["key"] == jump.get("key"):
                        edge["loop"] = loop["id"]


def build() -> Graph:
    graph = Graph()
    auto = load(AUTO)
    start = graph.node("", "start", "start", "start")
    if auto is not None and all(load(frame) for frame in FRAMES):
        tails = graph.walk(auto.get("steps"), [(start, None)], AUTO, None)
    else:
        tails = [(start, None)]
        for frame in FRAMES:
            definition = load(frame)
            if definition is not None:
                graph.frames.append(frame)
                tails = graph.walk(definition.get("steps"), tails, frame, None)
    graph.join(tails, graph.node("", "done", "end", "done"))
    graph.resolve()
    return graph


def events(run: Path) -> list[dict]:
    log = run / "log.jsonl"
    found = []
    for line in log.read_text().splitlines() if log.exists() else []:
        try:
            found.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return found


def step_name(step_id: object) -> str:
    """`design:critique:1` and `prep:specify` name the steps critique and specify."""
    parts = [part for part in str(step_id).split(":") if not part.isdigit()]
    return parts[-1] if parts else ""


def seconds(start: str, end: str) -> float:
    return (datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds()


def feature_of(state: dict) -> str | None:
    """The spec directory that a run worked on, when the run recorded it."""
    spec_dir = (state.get("inputs") or {}).get("spec_dir")
    if not spec_dir:
        result = (state.get("step_results") or {}).get("spec_dir") or {}
        spec_dir = ((result.get("output") or {}).get("stdout") or "").strip()
    return spec_dir.rstrip("/") or None


def runs() -> list[tuple[Path, dict]]:
    found = []
    for path in RUNS.glob("*/state.json"):
        try:
            found.append((path.parent, json.loads(path.read_text())))
        except (OSError, json.JSONDecodeError):
            continue
    return sorted(found, key=lambda item: str(item[1].get("created_at") or ""))


def covers(workflow_id: str, frame: str) -> bool:
    return workflow_id == frame or workflow_id == AUTO


def apply(graph: Graph, frame: str, run: Path, state: dict) -> dict:
    """Set the state of the phases of a frame from one run, and return the frame."""
    names = {node["label"]: node for node in graph.nodes.values() if node["frame"] == frame}
    open_steps: dict[str, str] = {}
    first = last = None
    for event in events(run):
        node = names.get(step_name(event.get("step_id")))
        stamp = event.get("timestamp")
        if node is None or node["kind"] != "agent" or not stamp:
            continue
        first = first or stamp
        last = stamp
        if event.get("event") == "step_started":
            node["passes"] = node.get("passes", 0) + 1
            node["state"] = "running"
            open_steps[node["id"]] = stamp
        elif event.get("event") == "step_completed":
            started = open_steps.pop(node["id"], stamp)
            node["seconds"] = node.get("seconds", 0) + seconds(started, stamp)
            node["state"] = "failed" if event.get("status") == "failed" else "done"
    status = state.get("status")
    for node_id in open_steps:
        if status != "running":
            graph.nodes[node_id]["state"] = "failed" if status == "failed" else "done"
    for line in verdicts(state):
        name, _, verdict = line.partition(" -> ")
        node = names.get(name.split(".")[-1])
        if node is not None:
            node["verdict"] = label_of(verdict.split(" | ")[0])
    stop = graph.stop_steps.get(str(state.get("current_step_id")))
    if status == "failed" and stop and graph.nodes[stop]["frame"] in (frame, AUTO):
        graph.nodes[stop]["state"] = "failed"
    return {
        "id": frame,
        "run": state.get("run_id"),
        "status": status,
        "seconds": seconds(first, last) if first and last else 0,
    }


def tasks(spec_dir: Path) -> dict | None:
    path = spec_dir / "tasks.md"
    if not path.exists():
        return None
    text = path.read_text()
    left = len(re.findall(r"^\s*- \[ \]", text, re.MULTILINE))
    done = len(re.findall(r"^\s*- \[[xX]\]", text, re.MULTILINE))
    return {"done": done, "total": done + left}


def model(run_id: str | None) -> tuple[dict, str]:
    """The data of the page and the name of its file."""
    all_runs = runs()
    if not all_runs:
        raise SystemExit(f"no workflow run found in {RUNS}")
    current = next((item for item in all_runs if item[1].get("run_id") == run_id), None)
    current = current or max(all_runs, key=lambda item: item[0].joinpath("state.json").stat().st_mtime)
    feature = feature_of(current[1])
    if feature is None and current[1].get("status") != "running":
        feature_file = Path(".specify/feature.json")
        if feature_file.exists():
            feature = json.loads(feature_file.read_text()).get("feature_directory")
    graph = build()
    frames = []
    for frame in graph.frames:
        if frame not in FRAMES:
            continue
        chosen = None
        for run, state in all_runs:
            if covers(str(state.get("workflow_id")), frame) and (
                run == current[0] or (feature and feature_of(state) == feature)
            ):
                chosen = (run, state)
        if chosen is not None:
            frames.append(apply(graph, frame, *chosen))
        else:
            frames.append({"id": frame, "run": None, "status": None, "seconds": 0})
    if current[1].get("status") == "completed" and all(
        frame["status"] == "completed" for frame in frames
    ):
        graph.nodes["/done"]["state"] = "done"
    spec_dir = Path(feature) if feature else None
    progress = tasks(spec_dir) if spec_dir else None
    for node in graph.nodes.values():
        node.setdefault("state", "todo")
        if node["label"] == "chunk" and progress:
            node["progress"] = progress
    name = Path(feature).name if feature else f"run-{current[1].get('run_id')}"
    data = {
        "feature": name,
        "spec_dir": feature,
        "live": current[1].get("status") == "running",
        "updated": datetime.now().astimezone().isoformat(timespec="seconds"),
        "frames": frames,
        "nodes": list(graph.nodes.values()),
        "edges": [
            {**edge, "loop": loop_info(graph, edge.get("loop"))} for edge in graph.edges
        ],
        "files": [
            {"name": file, "present": bool(spec_dir and (spec_dir / file).exists())}
            for file in SPEC_FILES
        ],
    }
    return data, name


def loop_info(graph: Graph, loop_id: str | None) -> dict | None:
    loop = next((loop for loop in graph.loops if loop["id"] == loop_id), None)
    if loop is None:
        return None
    passes = [graph.nodes[node].get("passes", 0) for node in loop["nodes"]]
    return {"count": max(passes, default=0), "max": loop["max"]}


def main() -> int:
    data, name = model(sys.argv[1] if len(sys.argv) > 1 else None)
    VIEWS.mkdir(parents=True, exist_ok=True)
    page = VIEWS / f"{name}.html"
    url_file = VIEWS / f"{name}.url"
    # A page drawn before the run knew its feature keeps its URL afterwards.
    for frame in data["frames"]:
        early = VIEWS / f"run-{frame.get('run')}.url"
        if not url_file.exists() and early.exists() and early != url_file:
            url_file.write_text(early.read_text())
    payload = json.dumps(data).replace("</", "<\\/")
    title = html.escape(f"{name} · workflow")
    page.write_text(
        TEMPLATE.read_text()
        .replace("<title>Workflow view</title>", f"<title>{title}</title>")
        .replace("/*DATA*/null", payload)
    )
    print(f"page: {page}")
    print(f"url-file: {url_file}")
    url = url_file.read_text().strip() if url_file.exists() else ""
    print(f"url: {url or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

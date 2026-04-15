#!/usr/bin/env python

import logging
from pathlib import Path

import kdl
import typer
from kdl.types import Node
from rich.logging import RichHandler

app = typer.Typer()

logger = logging.getLogger(__name__)


def flatten(xss):
    return [x for xs in xss for x in xs]


def recurse_nodes(node: Node) -> list[Node]:
    if is_vertical_split_node(node):
        return [node]
    else:
        return flatten([recurse_nodes(x) for x in node.nodes])


def is_vertical_split_node(node: Node) -> bool:
    if node.name == "pane" and node.props.get("split_direction") == "vertical":
        for child_node in node.nodes:
            if is_size_node(child_node):
                return True
    return False


def is_size_node(node: Node) -> bool:
    if node.name == "pane" and node.props.get("size") is not None:
        for child_node in node.nodes:
            if is_plugin(child_node):
                return True
    return False


def is_plugin(node: Node) -> bool:
    if node.name == "plugin" and node.props.get("location") == "zellij:status-bar":
        return True
    else:
        return False


def get_tabs_without_bad_panes(nodes: list[Node]) -> list[Node]:
    new_nodes: list[Node] = []
    for node in nodes:
        nodes_without_bad_panes = [
            x for x in node.nodes if not is_vertical_split_node(x)
        ]
        new_status_plugin_node = Node(
            name="plugin", props={"location": "zellij:status-bar"}
        )
        new_status_plugin_pane_node = Node(
            name="pane",
            props={"size": 1, "borderless": True},
            nodes=[new_status_plugin_node],
        )
        new_node = Node(
            name=node.name,
            tag=node.tag,
            args=node.args,
            props=node.props,
            nodes=[*nodes_without_bad_panes, new_status_plugin_pane_node],
        )
        new_nodes.append(new_node)
    return new_nodes


@app.command()
def fix_file(path: Path):
    logging.basicConfig(
        level=logging.INFO,
        handlers=[RichHandler()],
        format="%(message)s",
        datefmt="[%X]",
    )
    logger.info("Attempting to fix provided file at %s", path)
    with open(path) as fd:
        content = fd.read()

    if not content:
        raise RuntimeError("Couldn't get file content")

    parsed = kdl.parse(content)  # pyright: ignore[reportPrivateImportUsage]
    layout = [x for x in parsed.nodes if x.name == "layout"][0]
    if not recurse_nodes(layout):
        logger.warning("Didn't find anything to fix, exiting.")
        return
    not_layouts = [x for x in parsed.nodes if x.name != "layout"]
    tabs = [x for x in layout.nodes if x.name == "tab"]
    not_tabs = [x for x in layout.nodes if x.name != "tab"]
    new_tabs = get_tabs_without_bad_panes(tabs)
    logger.info("Found %d tabs to fix...", len(new_tabs))
    new_layout = Node(
        name=layout.name,
        tag=layout.tag,
        args=layout.args,
        props=layout.props,
        nodes=[*not_tabs, *new_tabs],
    )
    new_document = kdl.Document(  # pyright: ignore[reportPrivateImportUsage]
        nodes=[
            new_layout,
            *not_layouts,
        ]
    )
    with open(path, "w") as fd:
        _ = fd.write(new_document.print())
    logger.info("Finished fixing file.")


if __name__ == "__main__":
    app()

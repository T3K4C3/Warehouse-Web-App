import base64
import tempfile
import uuid
from pathlib import Path

import streamlit as st

from engine.structure_builder import edit_structure, extract_parameters, next_count, save_excel


_component = st.components.v2.component(
    "warehouse_browser_folder",
    js=(Path(__file__).parent / "browser_folder.js").read_text(encoding="utf-8"),
)


def folder_access():
    pending = st.session_state.get("folder_pending")
    result = _component(
        data={"pending": pending, "folder_id": st.session_state.get("browser_folder", {}).get("id")},
        key="warehouse_folder_access",
        on_event_change=lambda: None,
    )
    event = result.event
    if event and event.get("action_id") and (not pending or event["action_id"] != pending["id"]):
        event = None
    if event:
        kind = event.get("kind")
        if kind == "selected":
            st.session_state["browser_folder"] = event["folder"]
            st.session_state.pop("folder_pending", None)
            st.session_state.pop("browser_structure", None)
        elif kind == "loaded":
            st.session_state["browser_structure"] = event
            st.session_state.pop("folder_pending", None)
        elif kind in {"saved", "deleted"}:
            if event.get("folder"):
                st.session_state["browser_folder"] = event["folder"]
            if kind == "saved" and pending and pending.get("message_key"):
                st.session_state[pending["message_key"]] = event["message"]
            else:
                st.session_state["folder_message"] = event["message"]
            if event.get("warning"):
                st.session_state["folder_warning"] = event["warning"]
            st.session_state.pop("folder_pending", None)
            if kind == "deleted":
                st.session_state.pop("browser_structure", None)
        elif kind == "error":
            st.error(event["message"])
        elif kind == "cancelled":
            st.session_state.pop("folder_pending", None)
        if kind != "error":
            st.rerun()

    if "folder_message" in st.session_state:
        st.success(st.session_state.pop("folder_message"))
    if "folder_warning" in st.session_state:
        st.warning(st.session_state.pop("folder_warning"))
    return st.session_state.get("browser_folder")


def queue_folder_action(action, **kwargs):
    folder = st.session_state["browser_folder"]
    st.session_state["folder_pending"] = {
        "id": uuid.uuid4().hex,
        "folder_id": folder["id"],
        "action": action,
        **kwargs,
    }


def valid_folder_name(name):
    return bool(name and name.strip() == name and name not in {".", ".."}
                and not any(char in name for char in '\\/:*?"<>|')
                and not name.endswith("."))


def _prepare_area(path, files):
    for name in files:
        if Path(name).name != name or name in {".", ".."}:
            raise ValueError(f"Nombre de archivo no válido: {name}")
        (path / name).touch()


def _file_payload(path):
    return {
        "name": path.name,
        "content": base64.b64encode(path.read_bytes()).decode("ascii"),
    }


def create_structure_files(df, area, structure_type, parameters, files):
    with tempfile.TemporaryDirectory() as temp_dir:
        path = Path(temp_dir)
        _prepare_area(path, files)
        count = next_count(str(path), area, structure_type)
        saved = Path(save_excel(df, str(path), area, structure_type, count, parameters=parameters))
        return [_file_payload(saved), _file_payload(saved.with_suffix(".json"))]


def _restore_structure(path, structure):
    name = structure["file"]
    if Path(name).name != name or not name.lower().endswith(".xlsx"):
        raise ValueError("Nombre de estructura no válido.")
    selected = path / name
    selected.write_bytes(base64.b64decode(structure["content"], validate=True))
    if structure.get("parameters") is not None:
        selected.with_suffix(".json").write_bytes(
            base64.b64decode(structure["parameters"], validate=True)
        )
    return selected


def read_structure_parameters(structure):
    with tempfile.TemporaryDirectory() as temp_dir:
        selected = _restore_structure(Path(temp_dir), structure)
        return extract_parameters(str(selected))


def edit_structure_files(structure, files, area, common, specific):
    with tempfile.TemporaryDirectory() as temp_dir:
        path = Path(temp_dir)
        _prepare_area(path, files)
        selected = _restore_structure(path, structure)
        result = edit_structure(area, str(path), selected.name, common, specific)
        saved = path / result["name"]
        return [_file_payload(saved), _file_payload(saved.with_suffix(".json"))]

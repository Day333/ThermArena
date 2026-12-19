#!/usr/bin/env python3
"""Export a three-question run's decisions and visible Codex dialogue to JSON."""

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    os.replace(temporary, path)


def read_jsonl(path):
    if not path.exists():
        return
    with path.open() as stream:
        for line_number, line in enumerate(stream, 1):
            try:
                yield line_number, json.loads(line)
            except json.JSONDecodeError:
                # A live Codex process may still be writing its last line.
                continue


def export_questions(workspace):
    events = workspace / "research" / "user_decisions.jsonl"
    questions = {}
    for _, event in read_jsonl(events):
        number = event.get("checkpoint_number", event.get("checkpoint"))
        if not isinstance(number, int) or number not in (1, 2, 3):
            continue
        kind = event.get("type", event.get("event"))
        if kind in ("checkpoint_question", "question_asked"):
            questions[number] = {
                "number": number,
                "asked_at": event.get("timestamp"),
                "shared_agent_active_seconds": event.get("shared_agent_active_seconds"),
                "question": event.get("question"),
                "choices": event.get("choices", []),
                "status": "pending_response",
                "selected_option": None,
                "user_response": None,
                "answered_at": None,
            }
        elif kind in ("checkpoint_selection", "answer_received") and number in questions:
            question = questions[number]
            question.update(status="answered", selected_option=event.get("selected_option"),
                            user_response=event.get("user_response", event.get("user_reply")),
                            answered_at=event.get("timestamp"))
    result = {
        "schema_version": 1,
        "planned_questions": 3,
        "recorded_questions": len(questions),
        "questions": [questions[n] for n in sorted(questions)],
        "source": "research/user_decisions.jsonl",
    }
    atomic_json(workspace / "research" / "questions.json", result)
    return result


def session_metadata(path):
    session_id = path.stem[-36:]
    for _, row in read_jsonl(path):
        if row.get("type") == "session_meta" and row.get("payload", {}).get("id") == session_id:
            return row["payload"]
    return None


def agent_parent(meta):
    source = meta.get("source", {})
    if not isinstance(source, dict):
        return None
    return source.get("subagent", {}).get("thread_spawn", {}).get("parent_thread_id")


def export_conversation(workspace, questions):
    store = workspace / ".codex_research"
    index = list(read_jsonl(store / "session_index.jsonl"))
    if not index:
        raise RuntimeError("No main Codex session in the workspace's private store")
    main_id = index[0][1]["id"]
    files = {}
    for path in (store / "sessions").rglob("*.jsonl"):
        meta = session_metadata(path)
        if meta is not None:
            files[meta["id"]] = (path, meta)

    selected = {main_id}
    changed = True
    while changed:
        changed = False
        for session_id, (_, meta) in files.items():
            if agent_parent(meta) in selected and session_id not in selected:
                selected.add(session_id)
                changed = True

    sources = []
    messages = {}
    for session_id in sorted(selected):
        if session_id not in files:
            continue
        path, meta = files[session_id]
        source = meta.get("source", {})
        agent = source.get("subagent", {}).get("thread_spawn", {}) if isinstance(source, dict) else {}
        sources.append({
            "session_id": session_id,
            "role": "main_research" if session_id == main_id else agent.get("agent_path", "subagent"),
            "source_path": str(path.relative_to(workspace)),
        })
        for line_number, row in read_jsonl(path):
            if row.get("type") != "response_item":
                continue
            payload = row.get("payload", {})
            if payload.get("type") != "message" or payload.get("role") not in ("user", "assistant"):
                continue
            role = payload["role"]
            phase = payload.get("phase")
            if role == "assistant" and phase not in ("commentary", "final_answer"):
                continue
            text = "\n".join(part.get("text", "") for part in payload.get("content", [])
                             if part.get("type") in ("input_text", "output_text") and part.get("text"))
            if not text:
                continue
            message_id = payload.get("id")
            if not message_id:
                continue
            messages.setdefault(message_id, {
                "message_id": message_id,
                "session_id": session_id,
                "role": role,
                "phase": phase,
                "timestamp": row.get("timestamp"),
                "source_line": line_number,
                "text": text,
            })

    # Multiple-choice questions can be delivered through a user-input tool, so
    # the visible question may not appear as a response_item/message event.
    # Its separately persisted, user-facing text belongs in the dialogue.
    for question in questions["questions"]:
        if question["question"]:
            message_id = f"decision-question-{question['number']}"
            messages[message_id] = {
                "message_id": message_id,
                "session_id": main_id,
                "role": "assistant",
                "phase": "question",
                "timestamp": question["asked_at"],
                "source_path": "research/user_decisions.jsonl",
                "source_line": 0,
                "text": question["question"],
            }

    ordered = sorted(messages.values(), key=lambda message: (message["timestamp"] or "", message["session_id"], message["source_line"]))
    result = {
        "schema_version": 1,
        "kind": "research_visible_dialogue",
        "main_session_id": main_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "filter": "User and assistant commentary/final messages from the main research session and its subagents, plus the exact user-facing checkpoint questions persisted before delivery. System/developer instructions, internal reasoning, tool calls/results, encrypted agent messages, and duplicate message IDs are excluded.",
        "sources": sources,
        "messages": ordered,
        "coverage": {"session_count": len(sources), "message_count": len(ordered),
                     "last_message_at": ordered[-1]["timestamp"] if ordered else None},
    }
    atomic_json(workspace / "codex_conversations.json", result)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("workspace", type=Path)
    args = parser.parse_args()
    workspace = args.workspace.resolve()
    if not workspace.is_dir():
        raise SystemExit("Workspace does not exist")
    questions = export_questions(workspace)
    conversation = export_conversation(workspace, questions)
    print(f"questions={questions['recorded_questions']}/3; "
          f"sessions={conversation['coverage']['session_count']}; "
          f"messages={conversation['coverage']['message_count']}")


if __name__ == "__main__":
    main()

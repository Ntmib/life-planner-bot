import json


def progress_bar(done: int, total: int) -> str:
    """Visual progress bar: [████░░░░░░] 2 из 5"""
    if total <= 0:
        return ""
    filled = round(done / total * 10)
    bar = "\u2588" * filled + "\u2591" * (10 - filled)
    return f"[{bar}] {done} из {total}"


def format_task_card(task: dict, expanded: bool = False) -> str:
    """Format a single task with progress bar and current step."""
    steps = task.get("steps", [])
    if isinstance(steps, str):
        steps = json.loads(steps) if steps else []
    steps_done = task.get("steps_done", 0)
    total = len(steps)

    if task.get("status") == "done" or (total > 0 and steps_done >= total):
        icon = "\u2705"
    elif task.get("priority") == 1:
        icon = "\U0001f3af"
    else:
        icon = "\U0001f4cc"

    lines = [f"{icon} <b>{task['text']}</b>"]

    if total > 0:
        lines.append(progress_bar(steps_done, total))

        if task.get("status") == "done" or steps_done >= total:
            lines.append("\nВсе шаги выполнены!")
        elif expanded:
            lines.append("")
            for i, step in enumerate(steps):
                if i < steps_done:
                    lines.append(f"  \u2705 {step}")
                elif i == steps_done:
                    lines.append(f"  \u25b8 <b>{step}</b>")
                else:
                    lines.append(f"  \u00b7 {step}")
        elif steps_done < total:
            lines.append(f"\n\u25b8 <b>{steps[steps_done]}</b>")

    return "\n".join(lines)
